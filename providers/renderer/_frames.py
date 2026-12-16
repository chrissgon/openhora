"""Inputs served to the page, and the frame loop.

What the browser may load is decided here and nowhere else: the blocks' pages (each pinned by sha256 in blocks/pins.json and
linted for the determinism contract), the fonts (from the allow-list, checked by hash), and the person's image assets (checked by their
header bytes), all served from memory by the CDP driver under one synthetic origin. Nothing is navigated to file://, and
every other request fails the render. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time

import _advice
import _blocks
import _cdp
import _layout
import _redact
from _assets import (FONT_ID, FONT_MAGIC, font_allowlist, fonts_dir, image_facts, load_assets, load_fonts, read_regular)  # noqa: F401  (moved: the callers and tests still find them here)
from _layout import caption_hit  # noqa: F401
from _lint import lint
from _payload import beat_data, caption_data, pip_geometry, split_geometry_of  # noqa: F401  (moved: the callers and tests still find them here)
from _text import Refusal

ASSET_MIME = {"png": "image/png", "jpg": "image/jpeg"}
BLOCKS_DIR = _blocks.BLOCKS_DIR


# ---------------------------------------------------------------- templates

def template_pins(blocks_dir: str = BLOCKS_DIR) -> dict:
    """{path inside blocks/: sha256} of the pinned pages of the blocks."""
    return {rel: digest for rel, digest in _blocks.read_pins(blocks_dir)[1].items() if _blocks.IMPLEMENTATION.fullmatch(rel)}


def load_templates(names: list, blocks_dir: str = BLOCKS_DIR) -> tuple:
    """Serve the named pages (paths inside blocks/, "oh/keyword/renderat.html") from memory: only from the pinned files of the
    folder, each with the pinned hash, each clean under the determinism lint. Returns (serve table, sha256 by block name)."""
    pins = template_pins(blocks_dir)
    serve, hashes = {}, {}
    for name in sorted(set(names)):
        if name not in pins:
            raise Refusal("template_not_pinned", name.replace("/", ":")[:60])
        raw = read_regular(os.path.join(blocks_dir, name), 1 << 20, "template_unreadable", name.replace("/", ":")[:60])
        digest = hashlib.sha256(raw).hexdigest()
        if digest != pins[name]:
            raise Refusal("template_hash", name.replace("/", ":")[:60])
        try:
            broken = lint(raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise Refusal("template_unreadable", name.replace("/", ":")[:60]) from None
        if broken:
            raise Refusal("template_lint", "%s:%s" % (name.replace("/", ":"), ",".join(broken)))
        serve["/t/" + name] = (raw, "text/html; charset=utf-8")
        hashes[_blocks.block_of(name)] = digest
    return serve, hashes


# ---------------------------------------------------------------- fonts

# ---------------------------------------------------------------- assets

# ---------------------------------------------------------------- the frame data of each page (moved to _payload.py)

REASON_LINES = 4
REASON_MAX = 200


def browser_reason(exc, log_path) -> str:
    """Why the browser did not start, in one short line: the kind of error and the first lines of what the browser wrote to its own
    log. Each line is redacted (credential formats, hidden characters), control characters become spaces, the whole is cut to
    REASON_MAX characters. The browser reads no transcript word, so its log carries none."""
    lines = []
    try:
        with open(log_path, "rb") as fh:
            raw = fh.read(4096)
        for line in raw.decode("utf-8", "replace").splitlines():
            line = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", line).strip()
            if line:
                lines.append(_redact.redact(line, limit=120))
            if len(lines) >= REASON_LINES:
                break
    except OSError:
        pass
    text = type(exc).__name__ + (": " + " | ".join(lines) if lines else "")
    text = re.sub(r"[^\x20-\x7e]", "?", text)
    return text[:REASON_MAX]


def frame_jobs(timeline: dict, out_frames: int) -> tuple:
    """Frame jobs on the OUTPUT timeline: ({track: entries}, [(frame, track, entry index)]). A frame belongs to one entry."""
    tracks = {"caption": timeline["captions"], "beat": timeline["beats"]}
    owner = {t: {} for t in tracks}
    for track, entries in tracks.items():
        for k, e in enumerate(entries):
            for f in range(max(0, e["start_frame"]), min(out_frames, e["end_frame"])):
                owner[track][f] = k
    jobs = sorted((f, track, k) for track in tracks for f, k in owner[track].items())
    return tracks, jobs


# ---------------------------------------------------------------- the frame loop

BACKDROP_JS = r"""
window.__backdrop = (geom, fill, bubble) => {
  // the storyboard's stand-in under the pip's page: the asset's slot as a flat-colour card at the computed box
  let a = document.getElementById('__pipfill');
  if (!a) {
    a = document.createElement('div'); a.id = '__pipfill';
    document.body.insertBefore(a, document.body.firstChild);
  }
  a.style.cssText = 'position:absolute;border-radius:' + geom.radius + 'px;left:' + geom.x + 'px;top:' + geom.y + 'px;width:' + geom.w + 'px;height:' + geom.h + 'px;background:' + fill;
  return true;
};
"""


def admitted_call(fn, *args):
    """Run one call on an admitted page and map what it raises to the closed codes of the second contract: a font the host did not declare is
    `font_not_allowed` (the page's own check says so), a request or policy violation is `blocked_request` (raised as is), everything else the
    page does wrong (an exception, a timeout, a runtime that never became ready) is `block_failed`."""
    try:
        return fn(*args)
    except _cdp.RenderBlocked:
        raise
    except (_cdp.BlockFailed, _cdp.CDPError) as exc:
        if "font_not_allowed" in str(exc):
            raise Refusal("font_not_allowed", "frames") from None
        err = Refusal("block_failed", "frames")
        err.detail = str(exc)[:300]
        raise err from None


def with_shared_design(data: dict, entry: dict, payload: dict) -> dict:
    """A beat's page data with the design more than one preset shares (`success_check` of the data file, used by the sticker's check and cross and by the picture card's stamps), for the presets
    it names in `used_by`; every other beat's data is returned as it is."""
    shared = data.get("success_check")
    if shared is not None and entry["preset"] in shared["used_by"]:
        payload["success_check"] = shared
    return payload


def frame_path(frames_dir: str, track: str, f: int) -> str:
    """The file of frame `f` of a track in the frames folder: `cap_<n>.png` or `beat_<n>.png`, the names the compose reads."""
    return os.path.join(frames_dir, "%s_%06d.png" % ("cap" if track == "caption" else "beat", f))


TILE_MIN = 2048          # the least side of the browser's raster tile in a draft (VQ-P11-fix), in device pixels


def tile_flags(w: int, h: int, scale) -> list:
    """The browser's flags for a page captured at `scale` (VQ-P11-fix). At the render's scale (1): none, and every render byte is as it was. Below it (the draft's
    0.5): one raster tile as large as the page. With the browser's default tiles (256 texels, one of them a border on each side), the tiles of a 540-pixel-wide
    layer meet at device column 255 and 509, and the pixels of the column where they meet depended on how far the compositor's work on the frame before had got
    when the page was changed: two drafts of one edit list differed in column 509 of `oh:list`'s chips (F16). A tile that covers the whole page has no seam."""
    if scale == 1:
        return []
    side = max(TILE_MIN, -(-(max(round(w * scale), round(h * scale)) + 2) // 64) * 64)
    return ["--default-tile-width=%d" % side, "--default-tile-height=%d" % side]


DIGEST_WINDOWS = 64      # the most windows `frames_digests` cuts the output into (the host's check holds the same figure)
DIGEST_SHORT = 12        # the hex characters kept of a window's hash


def digest_window(out_frames: int) -> int:
    """The frames of one window of `frames_digests` and of the host's check: at most DIGEST_WINDOWS windows over the output."""
    return max(1, -(-out_frames // DIGEST_WINDOWS))


def frames_digests(frames_dir: str, out_frames: int, layers, drawn=None) -> dict:
    """The evidence of the overlay frames (VQ-P11-fix): for each drawn track, the sha256 over the lines "<sha256 of frame f's file>\\n" for f in
    range(out_frames), and the same over each window of `digest_window` frames, cut to 12 hex. A frame file is hashed once per inode (a held, reused
    or blank frame is a hard link). A frame that is missing is `frame_failed`: every frame of a drawn track exists once `draw_frames` has returned.
    `layers` is the plan's tracks (the host expects exactly these); `drawn` (default: all of them) is the tracks `draw_frames` drew: a track of the plan with no
    drawn frame (a beat or caption entry that covers none) is the hash of no lines and an empty window list."""
    window = digest_window(out_frames)
    out, by_inode = {"window": window}, {}
    for track in ("beat", "caption"):
        if track not in layers:
            continue
        lines = []
        for f in range(out_frames if drawn is None or track in drawn else 0):
            path = frame_path(frames_dir, track, f)
            try:
                st = os.stat(path)
            except OSError:
                raise Refusal("frame_failed", "frames") from None
            key = (st.st_dev, st.st_ino)
            if key not in by_inode:
                h = hashlib.sha256()
                with open(path, "rb") as fh:
                    for block in iter(lambda: fh.read(1 << 20), b""):
                        h.update(block)
                by_inode[key] = h.hexdigest()
            lines.append(by_inode[key] + "\n")
        out[track] = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
        out[track + "_windows"] = [hashlib.sha256("".join(lines[i:i + window]).encode("ascii")).hexdigest()[:DIGEST_SHORT]
                                   for i in range(0, len(lines), window)]
    return out


def draw_frames(*, data, edl, timeline, serve, theme_fonts_urls, assets, browser, jobs_n, frames_dir, workdir, time_limit,
                templates, png_blank, only=None, backdrop=None, check_all=False, admitted=None, reverse=False, scale=1, hold=1):
    """Draw every frame of both tracks with `jobs_n` pages at the same time, into `frames_dir`.

    `only` (the storyboard's one use): a set of (track, frame) pairs; just those frames of the jobs are drawn and nothing else is
    written (no blank frame, no filler). `backdrop` (the same): {color, slot_fill}, the opaque colour the page is drawn over, so the
    PNG is a picture to look at; a pip beat also gets its asset slot as a flat-colour card. A split beat gets its halves (`_layout.split_layouts`). With both left out the
    loop is the render's, unchanged.

    `admitted` (the second contract, `_hf_host.prepare`'s result, or None): the beats whose block runs on it, and the caption chunks when the caption block does
    (PF-a4), are drawn from their own page, one per entry per worker (the track's previous page is closed when the next opens), sought with the runtime's seek, every frame written (no link of a frame to the one before it, but under `hold` above 1 the same hold as the first contract's) and no box reported: the render
    checks the pixels of those frames afterwards (`_alpha_gate`). The first contract's path is untouched.
    `reverse` (the admission test's one use): the jobs are taken last frame first.
    `scale`, `hold` (the draft profile's, VQ-P11; the defaults are the render's): `scale` is the device scale the pages are captured at (the pages are laid out at the frame's size as
    always, so a PNG is `scale` times the frame's size, and the blank frame is made that size), `hold` is the interval of the frames that are drawn: a frame is drawn when its number is
    a multiple of `hold` or when it is its entry's first frame, and every other frame of an entry is a hard link of the drawn frame before it (counted as reused, linked once every
    page is done, so that the choice never depends on which worker took which frame). The page is still asked for every frame, so the caption advice is the render's. An entry's first frame is
    never held, so no beat starts later than the render starts it. Below scale 1 the browser rasters each page as one tile (`tile_flags`, VQ-P11-fix).

    A page is opened once per block per worker, with the theme's colours and fonts set through CSSOM and every font
    and image awaited before frame 0. A frame whose DOM did not change since the previous frame of the same entry is
    a hard link of it. The sandbox is on; a browser that does not start is a render failure, with no second attempt.
    Returns (layers, facts)."""
    fps = edl["fps"]
    w, h = edl["size"]
    by_index = {x["index"]: x for x in edl["words"]}
    if any(e["preset"] == "pip" and "card" not in e for e in timeline["beats"]):      # the render settled them in `compose_plan`; the storyboard's call has not
        _layout.pip_cards(data, timeline, assets, drop=backdrop is None)
    if any(e["preset"] == "split" and "split" not in e for e in timeline["beats"]):   # as for the pips: settled in `compose_plan`, after them
        _layout.split_layouts(data, timeline, drop=backdrop is None)
    tracks, jobs = frame_jobs(timeline, edl["out_frames"])
    if only is not None and not check_all:
        jobs = [j for j in jobs if (j[1], j[0]) in only]
    owner_of = {(track, f): k for f, track, k in jobs}      # who draws each frame: the held frame's source must be the same entry's
    holds = []      # [(held frame's file, the drawn frame's file)], linked after every page is done
    shot = {"scale": scale} if scale != 1 else {}
    if reverse:
        jobs = list(reversed(jobs))              # the admission test seeks the last frame first (with one page, so that the order is the whole order)
    os.makedirs(frames_dir, exist_ok=True)
    blank = os.path.join(frames_dir, "blank.png")
    if only is None:
        with open(blank, "wb") as fh:
            fh.write(png_blank(round(w * scale), round(h * scale)))
    stats = {"rendered": 0, "reused": 0}
    low = {}          # (track, entry number) -> (the lowest bottom of a caption box over its frames, the band's bottom): advice `caption_below_line`, never a refusal
    lock = threading.Lock()
    errors = []
    colors = edl["theme"]["colors"]
    if not jobs:
        return set(), {"browser": None, "browser_sandbox": None, "frames_rendered": 0, "frames_reused": 0, "frame_jobs": 0, "layers": []}
    flags = tile_flags(w, h, scale)
    chrome = _cdp.Chrome(browser, serve, os.path.join(workdir, "chrome"), time_limit=time_limit, **({"extra_flags": flags} if flags else {}))
    try:
        info = chrome.start()
    except (_cdp.CDPError, OSError) as exc:
        chrome.close()
        err = Refusal("browser_failed", "browser")
        err.reason = browser_reason(exc, chrome.log_path)
        raise err from None
    try:
        facts = {"browser": info.get("product") or chrome.send("Browser.getVersion").get("product"), "browser_pid": chrome.proc.pid,
                 "browser_sandbox": chrome.sandbox}

        def setup_cfg(preset, key):
            images = {}
            if data["presets"].get(preset, {}).get("page_images"):
                for e in timeline["beats"]:
                    if e["preset"] == preset and e.get("block", e["preset"]) == key:
                        for name, value in e["params"].items():
                            if value in assets and assets[value]["kind"] != "clip":      # a clip is drawn by the compose, never by the page (V9b-5a)
                                images[value] = _cdp.ORIGIN + "/assets/%s.%s" % (value, assets[value]["kind"])
            return {"colors": colors, "fonts": theme_fonts_urls, "images": images}

        def worker(chunk):
            pages, last, open_track = {}, {}, {}
            try:
                for f, track, k in chunk:
                    entry = tracks[track][k]
                    preset = "caption" if track == "caption" else entry["preset"]
                    key = "caption" if track == "caption" else entry.get("block", preset)
                    if admitted and key in admitted["pages"] and k in admitted["pages"][key]:
                        pkey = (key, k)
                        if pkey not in pages:
                            before = open_track.pop(track, None)          # an entry's frames are contiguous: the track's previous page is done with
                            if before is not None:
                                pages.pop(before).close()
                            page = chrome.new_page(w, h, contract="admitted", **shot)
                            admitted_call(page.open_admitted, admitted["pages"][key][k], admitted["ready"], admitted["fonts"])
                            pages[pkey] = page
                            open_track[track] = pkey
                        if only is not None and (track, f) not in only:
                            continue                                       # a storyboard draws its rest frame only
                        source = f - f % hold
                        if hold > 1 and source != f and owner_of.get((track, source)) == k:
                            holds.append((frame_path(frames_dir, track, f), frame_path(frames_dir, track, source)))      # the draft holds an admitted page's odd frames too: no seek
                            continue
                        png = admitted_call(pages[pkey].seek_admitted, (f - entry["start_frame"]) / fps)
                        with open(frame_path(frames_dir, track, f), "wb") as fh:
                            fh.write(png)
                        with lock:
                            stats["rendered"] += 1
                        continue
                    template = templates[key]
                    if key not in pages:
                        page = chrome.new_page(w, h, **shot)
                        page.open("/t/" + template, setup_cfg(preset, key))
                        if backdrop:
                            page.set_backdrop(backdrop["color"])
                            page.evaluate(BACKDROP_JS)
                        pages[key] = page
                    page = pages[key]
                    payload = caption_data(data, edl, entry, by_index, fps) if track == "caption" else with_shared_design(data, entry, beat_data(data, entry, fps, edl))
                    if track != "caption" and entry["preset"] == "split":
                        payload["geom"] = split_geometry_of(entry)
                    if track != "caption" and entry.get("params_kind"):
                        payload["params_kind"] = entry["params_kind"]
                        payload["clip_size"] = entry["clip_size"]      # {"asset": "clip"}: the page draws the label only; the compose draws the clip (V9b-5a)
                    result = page.frame((f - entry["start_frame"]) / fps, payload)
                    sig = result["html"]
                    band = _layout.entry_zones(data, entry)
                    for box in result["boxes"]:
                        if box["zone"] == "caption" and box["w"] > 0 and box["h"] > 0 and caption_hit(box, band):
                            with lock:
                                bottom = box["y"] + box["h"]
                                if (track, k) not in low or bottom > low[(track, k)][0]:
                                    low[(track, k)] = (bottom, band["caption"][1])
                    if only is not None and (track, f) not in only:
                        continue                                           # checked, not drawn
                    if backdrop and preset == "pip":
                        page.evaluate("window.__backdrop(%s, %s, %s)" % (json.dumps(dict(payload["geom"], radius=payload["look"]["radius_px"])), json.dumps(backdrop["slot_fill"]), json.dumps(backdrop["color"])))
                    dest = frame_path(frames_dir, track, f)
                    source = f - f % hold
                    if hold > 1 and source != f and owner_of.get((track, source)) == k:
                        holds.append((dest, frame_path(frames_dir, track, source)))      # held: the drawn frame before it, linked at the end
                        continue
                    prev = last.get(key)
                    if prev and prev[0] == k and prev[1] == sig:
                        os.link(prev[2], dest)
                        with lock:
                            stats["reused"] += 1
                    else:
                        png = page.screenshot()
                        with open(dest, "wb") as fh:
                            fh.write(png)
                        last[key] = (k, sig, dest)
                        with lock:
                            stats["rendered"] += 1
            except Exception as exc:     # collected, raised once every worker has stopped
                errors.append(exc)

        per = max(1, -(-len(jobs) // jobs_n))
        threads = [threading.Thread(target=worker, args=(jobs[i:i + per],)) for i in range(0, len(jobs), per)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        if errors:
            for e in errors:
                if isinstance(e, Refusal):
                    raise e
            blocked = any(isinstance(e, _cdp.RenderBlocked) for e in errors)
            for e in errors:
                if isinstance(e, _cdp.BlockFailed):
                    err = Refusal("block_failed", "frames")
                    err.detail = str(e)[:300]
                    raise err
            err = Refusal("blocked_request" if blocked else "frame_failed", "frames")
            err.detail = str(errors[0])[:300]
            raise err
        for dest, source in holds:      # every drawn frame is written now: a held frame is a link of the drawn one (the same entry's, a multiple of `hold`)
            os.link(source, dest)
        stats["reused"] += len(holds)
        time.sleep(0.2)                  # a refusal the browser logs arrives a moment after the frame that caused it
        if chrome.blocked or chrome.page_errors:
            raise Refusal("blocked_request", "frames")
    finally:
        chrome.close()
    present = {t: set() for t in tracks}
    for f, track, _ in jobs:
        present[track].add(f)
    for track, prefix in (("caption", "cap"), ("beat", "beat")):
        if present[track] and only is None:
            for f in range(edl["out_frames"]):
                if f not in present[track]:
                    os.link(blank, os.path.join(frames_dir, "%s_%06d.png" % (prefix, f)))
    layers = {t for t in tracks if present[t]}
    facts.update({"frames_rendered": stats["rendered"], "frames_reused": stats["reused"], "frame_jobs": len(jobs), "layers": sorted(layers)})
    found = []
    for (track, k), (bottom, line) in sorted(low.items()):
        _advice.add(found, "caption_below_line", bottom, line, "c%d" % k if track == "caption" else tracks[track][k]["id"])
    if found:
        facts["advice"] = found
    return layers, facts
