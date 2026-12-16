"""The render: check, draw the overlay frames, compose with ffmpeg, check the file against the platform, address it.

  1. the edit list, the beats and the platform file are read and checked, and the recording is probed and matched to the
     edit list by its sha256;
  2. the pinned blocks (staged per job), the allow-listed fonts and the person's image assets are loaded and served from memory; a clip
     (V9b-5a, a normalised MP4 from `asset-sheet`, told from a picture by its first bytes) is checked and probed, never served to a page;
  3. the HTML presets are drawn frame by frame on the output timeline by the pinned browser over the DevTools pipe (a clip cutaway's page draws
     only its label);
  4. a recording with sound first has its sound made (VQ-P5): pass A writes the whole mix (the voice cut as the picture is, and, when the edit list has an
     `audio` section, the bed ducked under it and the effects at their frames) as `mix.wav`, pass B measures it with loudnorm; both run while the frames are drawn;
  5. one ffmpeg command cuts the recording and composes everything (a clip cutaway included, under the beat layer): H.264 + AAC (the master: loudnorm in linear mode
     over `mix.wav`, -14 LUFS and -1 dBTP unless the project says otherwise), 1080x1920, faststart, bt709 tagged, capped by `-fs`;
  6. ffprobe checks the file against the platform's video spec; it is written as render-<sha12>.mp4, O_EXCL, mode 0400.

A render that goes past its time limit is stopped (the browser's process group and ffmpeg's are killed). Standard library.
"""
from __future__ import annotations

import hashlib
import math
import os
import shutil
import stat
import struct
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

import _advice
import _alpha_gate
import _assets
import _audio
import _blocks
import _cdp
import _edl
import _frames
import _hf_host
import _layout
import _lut_grade
import _media
from _output import (check_documents, check_recording, make_cover, make_still, png_size, read_platform, time_limit_for,  # noqa: F401  (moved: the render and its callers still find them here)
                     write_once)
from _text import Refusal
from _vocab import load_data, load_vocabulary, read_json

ENGINE = "ffmpeg"


def blank_png(w: int, h: int) -> bytes:
    raw = (b"\x00" + b"\x00" * (w * 4)) * h

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))


def load_documents(edl_path, beats_path, platform_path, vocabulary_path, fonts_directory=None):
    data = load_data()
    limits = data["limits"]
    edl = read_json(edl_path, limits["json_max_bytes"])
    beats = read_json(beats_path, limits["json_max_bytes"])
    platform = read_platform(platform_path) if platform_path is not None else None      # a draft has no platform (VQ-P11): None is what `check_documents` takes for "no platform on purpose"
    vocab = load_vocabulary(vocabulary_path)
    allow = _frames.font_allowlist(fonts_directory)
    return data, edl, beats, platform, vocab, allow


def scratch_estimate(job_count: int, limits: dict, max_bytes: int) -> int:
    """The scratch a render needs before its first frame: one PNG per frame job at `frame_bytes_estimate`, the work files, and the output at most `max_bytes`.
    A frame the page draws again (same page state) is a hard link and costs nothing, and the blank frames are links too, so this counts the most a render can store.
    The figure is measured (PF-b1): the distinct PNGs of a 1080x1920 transparent layer of the offline fixture are 50 kB on average and 73 kB at most, so 120000 keeps a
    margin over the largest; the earlier 250000 refused a 300 s post (7493 frame jobs, about 2.24 GB against the 2048 MiB default scratch) that renders in 906 s."""
    return job_count * limits["frame_bytes_estimate"] + 64 * 1024 * 1024 + max_bytes


def font_urls_of(data, edl, font_serve) -> dict:
    """The theme's fonts as the page's setup wants them: {role: {weight, fallback[, url]}}."""
    urls = {}
    for role, f in edl["theme"]["fonts"].items():
        entry = {"weight": f["weight"], "fallback": data["theme"]["system_fallback"][role]}
        for path in font_serve:
            if path.startswith("/fonts/%s." % role):
                entry["url"] = "https://render.invalid" + path
        urls[role] = entry
    return urls


def audio_plan(data, timeline, files) -> dict:
    """The compose plan's `audio` key (`_media.mix_argv`, `_media.compose_argv`) for a recording with sound: the mix file's name in the working folder, the master's
    loudness (the edit list's, else the data file's default) and, when the timeline has an `audio` section, its bed, effect rows, silences and the library's files
    (`files`, as `_audio.load_files` returns them: {item: {path, samples, ...}}). `measured` is None until pass B has run."""
    mix = timeline.get("audio")
    plan = {"mix_file": "mix.wav", "loudness": dict(mix["loudness"]) if mix else dict(data["audio"]["loudness"]), "measured": None}
    if mix:
        plan.update(bed=mix["bed"], sfx=mix["sfx"], dropouts=mix["dropouts"], ramp_seconds=data["audio"]["dropout"]["ramp_seconds"],
                    files={item: {"path": f["path"], "samples": f["samples"]} for item, f in (files or {}).items()})
    return plan


def compose_plan(data, edl, timeline, assets, platform, src, frames_rel="frames", audio_files=None, lut=None) -> dict:
    _layout.pip_cards(data, timeline, assets)      # a pip with no room is taken out of the timeline here, before any frame is drawn
    _layout.split_layouts(data, timeline)      # after the pips (pip_cards resets every caption's band); a split with no caption room is taken out here
    pips = []
    for e in timeline["beats"]:
        if e["preset"] == "pip":
            slot = e["params"]["asset"]
            card = _frames.pip_geometry(data, e)
            pips.append({"asset": "assets/%s.%s" % (slot, assets[slot]["kind"]), "kind": assets[slot]["kind"],
                         "start_frame": e["start_frame"], "end_frame": e["end_frame"], "x": card["x"], "y": card["y"], "w": card["w"], "h": card["h"],
                         "radius": data["presets"]["pip"]["looks"]["radius_px"]})
    layers = []
    if timeline["beats"]:
        layers.append("beat")
    if timeline["captions"]:
        layers.append("caption")
    face = edl["face_box"]
    plan = {"zoom": edl["zoom"], "face": {"cx": face["x"] + face["w"] // 2, "cy": face["y"] + face["h"] // 2, "w": face["w"], "h": face["h"]},
            "anchor": _media.anchor_point(face, edl["zoom"]["anchor_y"]),
            "fade": data["zoom"]["audio_fade_seconds"], "src": src, "fps": edl["fps"], "size": edl["size"], "has_audio": edl["source"]["has_audio"], "src_matrix": edl["source"]["color_matrix"],
            "kept": edl["kept"], "layers": layers, "frames_dir": frames_rel, "pips": pips,
            "splits": _layout.split_rows(timeline),
            "out_frames": edl["out_frames"], "max_bytes": _media.byte_limit(platform), "out_name": "out.mp4"}
    clips = clip_rows(data, timeline, assets, edl["theme"]["colors"], (lut or {}).get("looks"))
    if clips:
        plan["clips"] = clips                        # only a render that draws a clip cutaway has the key: any other plan is what it always was
    if timeline.get("lut_grades"):      # the speaker's looks (VQ-P10a), and the looks whose vignette mask is read: the plan of a render with none has no such keys
        plan["lut_grades"] = timeline["lut_grades"]
        plan["lut_masked"] = sorted({r["look"] for r in timeline["lut_grades"] if "vignette" in data["lut_grades"]["looks"][r["look"]]})
    effects = _edl.range_effects(edl, timeline)      # the punches and grades, by kept range (V9a-3): the plan of a render with none has no such key
    if effects:
        plan["effects"] = effects
    drawn = [t for t in timeline.get("transitions") or [] if t["kind"] in _edl.FFMPEG_TRANSITIONS]
    if drawn:       # the ffmpeg transitions (P1a), each with its kind's numbers: the plan of a render with none has no such key
        plan["transitions"] = [dict(t, params=data["transitions"]["kinds"][t["kind"]]) for t in drawn]
    if timeline.get("blurs"):      # the blurred shot under a beat (P4b), with the data file's numbers and the theme's bg: the plan of a render with none has no such key
        plan["blurs"] = [dict(r, params=data["backdrop"]["blur"], color=edl["theme"]["colors"]["bg"]) for r in timeline["blurs"]]
    if timeline.get("echoes") and plan["has_audio"]:
        plan["echoes"] = timeline["echoes"]          # an aside's echo, on the joined sound: the plan of a render with none has no such key
    if plan["has_audio"]:
        plan["audio"] = audio_plan(data, timeline, audio_files)      # every render with sound is mixed and mastered (decision 4 of VQ-P5); a recording with none has no such key
    return plan


def admit_blocks(catalogue, timeline, data, edl, font_serve, vendor, hf_registry, browser_path) -> dict:
    """`_hf_host.prepare` with the image's folders (or the test folders `_inner.py` was given): what the second contract needs from this render's beats,
    refused before any frame is drawn. `browser_path` None (a dry run) leaves the browser's version, and so the runtime's hash, out."""
    version = _cdp.browser_version(browser_path) if browser_path else None
    return _hf_host.prepare(catalogue=catalogue, engine=ENGINE, timeline=timeline, data=data, edl=edl, font_serve=font_serve,
                            vendor=vendor or os.path.join(_here(), "vendor"), registry=hf_registry or os.path.join(_here(), "hf-registry"),
                            shims=os.path.join(_hf_host.runtime_dir(_here()), "shims"), browser_version=version)


def _here() -> str:
    return os.path.dirname(os.path.abspath(__file__))


CAPTION_DRAWN_MIN_FRAMES = 6      # a caption chunk shorter than this may draw nothing: the old engine's own floor (PF-b retired it; git history)


def admitted_ranges(data, timeline, admitted, out_frames) -> list:
    """The runs of output frames each admitted entry owns, each with the line of its own entry: [{start, end, line_y, prefix, id, require_drawn}]. A beat's line is the top of the caption band, so a card that reaches the captions is advice
    (`drawn_below_line`), and so is a range that draws nothing (`block_not_drawn`). Nothing is refused for touching the face (2026-11-24);
    a caption chunk's line is the bottom of its own caption band (the pip's or the split's included), so rows from there down must be clear, and a chunk of
    CAPTION_DRAWN_MIN_FRAMES frames or more should draw at least one pixel (advice otherwise)."""
    _, jobs = _frames.frame_jobs(timeline, out_frames)
    wanted = {"caption": set(admitted["pages"].get("caption", {})),
              "beat": {k for key, pages in admitted["pages"].items() if key != "caption" for k in pages}}
    owned = {}
    for f, track, k in jobs:
        if k in wanted[track]:
            owned.setdefault((track, k), []).append(f)
    rows = []
    for track, k in sorted(owned, key=lambda tk: (tk[0] != "beat", tk[1])):
        entry = timeline["captions" if track == "caption" else "beats"][k]
        caption = track == "caption"
        line_y = _layout.entry_zones(data, entry)["caption"][1 if caption else 0]
        run = owned[(track, k)]
        start = prev = run[0]
        for f in run[1:] + [None]:
            if f is None or f != prev + 1:
                rows.append({"start": start, "end": prev + 1, "line_y": line_y, "prefix": "cap" if caption else "beat", "id": "c%d" % k if caption else entry["id"],
                             "require_drawn": (prev + 1 - start) >= CAPTION_DRAWN_MIN_FRAMES if caption else True})
                start = f
            prev = f
    return rows


def check_admitted_layer(data, edl, timeline, admitted, frames_dir, ffmpeg, scale=1) -> list:
    """The exact gates on every frame an admitted page drew. Returns the advice rows (`[]` for none). `scale`: the draft's device scale (the frames are that size, the lines are scaled by it)."""
    w, h = edl["size"]
    rows = admitted_ranges(data, timeline, admitted, edl["out_frames"])
    found = []
    for prefix in ("beat", "cap"):
        mine = [r for r in rows if r["prefix"] == prefix]
        if mine:
            found = _advice.merge(found, _alpha_gate.check_layer(frames_dir, mine, w, h, ffmpeg, prefix, *([scale] if scale != 1 else [])))
    return found


def load_clips(files: dict, sha256s: dict, limits: dict, ffmpeg: str, ffprobe: str) -> dict:
    """{slot: {kind: "clip", data, sha256, container, width, height, seconds, fps, tint}} of the clips of a render (`files` is `_assets.split_clips`'s). Each is
    read as the form `asset-sheet` writes (`_assets.read_clip`: an MP4, its sha256 matched when one is given) and probed against the same checks as that
    output (`_media.probe_clip`, output mode: H.264, yuv420p, constant frame rate, within the caps, no audio and no other stream, ten seconds at most);
    `tint` is the predominant colour of its first frame (`_media.predominant`) or None."""
    out = {}
    for slot, (path, _demuxer) in sorted(files.items()):
        clip = _assets.read_clip(slot, path, sha256s, limits)
        facts = _media.probe_clip(ffprobe, path, "mov", slot, output=True)
        try:
            tint = _media.predominant(_media.first_frame_rgb(ffmpeg, path, "mov"))
        except _media.ToolError:
            raise Refusal("asset_corrupt", slot) from None
        clip.update(width=facts["width"], height=facts["height"], seconds=facts["seconds"], fps=facts["fps"], tint=tint)
        out[slot] = clip
    return out


def settle_clips(vocab: dict, data: dict, timeline: dict, assets: dict) -> None:
    """Check where each clip is used, and mark the entries that draw one (`entry["params_kind"] = {"asset": "clip"}`, which the page is told). Only an `oh:cutaway`
    draws a clip: any other block with a clip slot (`oh:screenshot`, `oh:pip`, a keyword card) is `asset_type` naming the slot; a cutaway whose look is a slide or a zoom
    (the beat's own, from a transition row, else the theme's) is `clip_transition`: the page draws no motion for a clip, and ffmpeg draws the other kinds. Run after the blocks are resolved (`entry["block"]` is set)."""
    for e in timeline["beats"]:
        for name in _slot_names(vocab, e):
            slot = e["params"][name]
            if assets[slot]["kind"] != "clip":
                continue
            if e["block"] != "oh:cutaway" or name != "asset":
                raise Refusal("asset_type", slot)
            if (e.get("transition") or data["presets"][e["preset"]]["looks"].get("transition")) in _edl.PAGE_TRANSITIONS:      # the beat's own look, else the theme's
                raise Refusal("clip_transition", slot)
            e["params_kind"] = {name: "clip"}
            e["clip_size"] = {"w": assets[slot]["width"], "h": assets[slot]["height"]}      # the page reports the box the compose draws


def clip_rows(data: dict, timeline: dict, assets: dict, colors=None, looks_of=None) -> list:
    """The compose plan's `clips` rows (`_media.clip_filters`), one per clip cutaway of the timeline. The look is the page's: a clip whose ratio is at or under
    `glass_ratio_max` with `fit: cover` fills the frame (cover); any other is drawn whole over a blurred, tinted copy of itself (glass). The tint is the clip's
    predominant colour, else the theme's background colour (`colors`, the edit list's theme; the preset file's own when left out), as the page does. A clip whose slot is in
    `looks_of` (`_edl.cutaway_looks`, VQ-P10a) follows a look: its row holds `cube`, the name of the look's cube, which the clip's own chain draws."""
    rows = []
    for e in timeline["beats"]:
        if (e.get("params_kind") or {}).get("asset") != "clip":
            continue
        slot = e["params"]["asset"]
        a = assets[slot]
        looks = data["presets"][e["preset"]]["looks"]
        ratio = a["width"] / float(a["height"])
        ratio_max = float(looks.get("glass_ratio_max", 0.8))
        glass = ratio > 0 and not ((e["params"].get("fit") or "cover") == "cover" and ratio <= ratio_max) and looks.get("glass_blur_px") is not None
        row = {"asset": "assets/%s.%s" % (slot, _media.CLIP_EXT), "start_frame": e["start_frame"], "end_frame": e["end_frame"], "mode": "glass" if glass else "cover"}
        if glass:
            row.update(box=_media.glass_box(a["width"], a["height"]), radius=int(looks["glass_radius_px"]), blur=float(looks["glass_blur_px"]),
                       tint=a.get("tint") or (colors or data["theme"]["colors"])["bg"].lstrip("#").upper(), tint_alpha=float(looks["glass_tint_alpha"]))
        if looks_of and slot in looks_of:
            row["cube"] = _lut_grade.cube_name(looks_of[slot]["look"])
        rows.append(row)
    return rows


def lut_pictures_plan(beats: dict, timeline: dict, vocab: dict, assets: dict, advice: list) -> dict:
    """The looks of the cutaways that follow one (VQ-P10a), settled before any layout reads a picture's size: {looks: {slot: {look, entry, start_frame, end_frame}}, pictures:
    {slot: {look, source_kind, source_sha256, orientation, alpha}}}. A followed PICTURE (a png or a jpg) is replaced in `assets` by its graded form: the kind is `png` (so the page's
    URL and a pip's path are `<slot>.png`), the size is the upright one (an EXIF orientation of 5 to 8 swaps it), and `data` is still the source until `grade_pictures` has run.
    A picture with a colour profile the pass does not convert gets the advice row `lut_picture_profile` (never a refusal). A clip is graded in the compose, so it is left as it is."""
    looks = _edl.cutaway_looks(timeline, _edl.followed_slots(beats), vocab)
    pictures, originals = {}, {}
    for slot in sorted(looks):
        a = assets[slot]
        if a["kind"] == "clip":
            continue
        orientation = _assets.jpeg_orientation(a["data"]) if a["kind"] == "jpg" else 1
        w, h = (a["height"], a["width"]) if orientation >= 5 else (a["width"], a["height"])
        if _assets.picture_profile(a["data"]):
            _advice.add(advice, "lut_picture_profile", 1, 0, slot)
        pictures[slot] = {"look": looks[slot]["look"], "source_kind": a["kind"], "source_sha256": a["sha256"], "orientation": orientation,
                          "alpha": a["kind"] == "png" and _assets.png_has_alpha(a["data"])}
        assets[slot] = dict(a, kind="png", width=w, height=h, graded=pictures[slot])
        originals[slot] = a
    return {"looks": looks, "pictures": pictures, "originals": originals}


def lut_pictures_settle(beats: dict, timeline: dict, vocab: dict, assets: dict, lut: dict, advice=None) -> None:
    """After the pips and the splits have taken out what has no room (VQ-P10a): the looks are read again from the timeline that is left, in place. A slot no kept entry draws any more
    gets its source asset back, loses its `lut_picture_profile` row in `advice` and leaves `looks` and `pictures` (no pass grades it, no row names it); a slot a later entry still draws takes that entry's look."""
    now = _edl.cutaway_looks(timeline, _edl.followed_slots(beats), vocab)
    for slot in sorted(set(lut["looks"]) - set(now)):
        lut["looks"].pop(slot)
        if slot in lut["pictures"]:
            lut["pictures"].pop(slot)
            assets[slot] = lut["originals"][slot]
            for row in [r for r in advice or [] if r["code"] == "lut_picture_profile" and slot in r.get("ids", [])]:
                row["ids"].remove(slot)
                row["count"] -= 1
                if row["count"] <= 0:
                    advice.remove(row)
    for slot, v in now.items():
        if slot in lut["looks"]:
            lut["looks"][slot] = v
            if slot in lut["pictures"]:
                lut["pictures"][slot]["look"] = v["look"]


def grade_pictures(ffmpeg: str, work: str, cfg: dict, assets: dict, pictures: dict, jobs: int, deadline: float) -> None:
    """Grade each followed picture in the work folder (VQ-P10a): its source bytes are written to `lut_src/<slot>.<kind>`, `_media.picture_grade_argv` makes
    `assets/<slot>.png`, and the output is checked by this code before anything uses it: it exists and is not empty, it is within `picture.bytes_max` (`lut_picture_too_large`),
    it is a PNG that is not animated and has exactly the planned size (the upright one). Any other failure is `lut_picture_failed` naming the slot. On success `assets[slot]`
    holds the graded bytes and their sha256. The passes run at the same time, each on its own file, so the bytes do not depend on the order."""
    src_dir = os.path.join(work, "lut_src")
    os.mkdir(src_dir, 0o700)
    for slot, p in pictures.items():
        fd = os.open(os.path.join(src_dir, "%s.%s" % (slot, p["source_kind"])), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(_assets.jpeg_upright_copy(assets[slot]["data"]) if p["source_kind"] == "jpg" else assets[slot]["data"])      # the filters turn it upright: the copy asks for no turn

    def one(slot):
        p, a = pictures[slot], assets[slot]
        out = os.path.join(work, "assets", "%s.png" % slot)
        argv = _media.picture_grade_argv(ffmpeg, "lut_src/%s.%s" % (slot, p["source_kind"]), p["source_kind"], _lut_grade.cube_name(p["look"]), "assets/%s.png" % slot,
                                         alpha=p["alpha"], orientation=p["orientation"])
        try:
            left = deadline - time.time()
            if left <= 0:
                raise Refusal("lut_picture_failed", slot)      # the render's time is gone: no pass is given a second it does not have
            _media.run(argv, min(cfg["picture"]["seconds_max"], left), cwd=work)
        except Refusal:
            raise Refusal("lut_picture_failed", slot) from None
        try:
            size = os.stat(out).st_size
        except OSError:
            raise Refusal("lut_picture_failed", slot) from None
        if size == 0:
            raise Refusal("lut_picture_failed", slot)
        if size > cfg["picture"]["bytes_max"]:
            raise Refusal("lut_picture_too_large", slot)
        try:
            data = _assets.read_regular(out, cfg["picture"]["bytes_max"], "lut_picture_failed", slot)
        except Refusal:
            raise Refusal("lut_picture_failed", slot) from None
        if _assets.image_facts(data) != ("png", a["width"], a["height"]):
            raise Refusal("lut_picture_failed", slot)
        return data

    slots = sorted(pictures)
    with ThreadPoolExecutor(max_workers=max(1, min(jobs, 4))) as pool:
        futures = [pool.submit(one, slot) for slot in slots]
        results = []
        for f in futures:      # the first failure in the order of the slots, whatever order they finished in
            results.append(f.result())
    for slot, data in zip(slots, results):
        assets[slot] = dict(assets[slot], data=data, sha256=hashlib.sha256(data).hexdigest())


def _lut_summary(timeline: dict, lut: dict, assets: dict, drawn: bool) -> dict:
    """`lut_grades_drawn` for the render's answer (VQ-P10a): one row for each span of the speaker's shot ({id, look, start_frame, end_frame}, the id `g<n>` or `video`) and one
    for each graded cutaway ({id: the entry's id, look, start_frame, end_frame, slot, kind}); a picture's row holds `sha256` (the graded file) and `source_sha256`, only once the
    pass has run (`drawn`). Only a render with a look has the key (any other answer is what it always was)."""
    rows = [dict(r) for r in timeline.get("lut_grades") or []]
    for slot, v in sorted(lut["looks"].items(), key=lambda kv: (kv[1]["start_frame"], kv[0])):
        row = {"id": v["entry"], "look": v["look"], "start_frame": v["start_frame"], "end_frame": v["end_frame"], "slot": slot,
               "kind": "picture" if slot in lut["pictures"] else "clip"}
        if drawn and slot in lut["pictures"]:
            row.update(sha256=assets[slot]["sha256"], source_sha256=lut["pictures"][slot]["source_sha256"])
        rows.append(row)
    return {"lut_grades_drawn": rows} if rows else {}


EVIDENCE_TIMEOUT = 60      # seconds for each ffprobe of the evidence step, whatever is left of the render's limit: a render that ends near its limit still gets its evidence


def stage_digests(ffprobe, work, frames_dir, out_frames, layers, plan, part, timeout) -> dict:
    """The evidence of each stage of a render or a draft (VQ-P11-fix), read in the work folder before it is removed: the overlay frames
    (`_frames.frames_digests`: the plan's tracks, whether or not a frame of each was drawn), the mix (`mix.wav`, after the last pass), and the video and audio streams of the finished file
    (`_media.packet_hashes`). Changes no byte of the output."""
    stages = {"frames": _frames.frames_digests(frames_dir, out_frames, plan.get("layers", layers), layers), "video": _media.packet_hashes(ffprobe, part, "v:0", timeout)}
    if plan.get("audio"):
        stages["mix"] = _media.sha256_file(os.path.join(work, plan["audio"]["mix_file"]))
        stages["audio"] = _media.packet_hashes(ffprobe, part, "a:0", timeout)
    return stages


def cpus_seen() -> dict:
    """What the container saw of the machine: the CPUs it may run on (its affinity, the `--cpuset`) and the CPUs the kernel lists."""
    online = os.cpu_count() or 0
    return {"affinity": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else online, "online": online}


def render(*, edl_path, beats_path, src, out, platform_path, vocabulary_path, asset_files, asset_sha256s, ffmpeg, ffprobe, browser,
           audio_files=None, audio_sha256s=None, jobs=3, dry_run=False, time_limit=None, cover_out=None, cover_offset_ms=None, blocks_dir=None, blocks_sha256=None, fonts_directory=None,
           scratch=None, vendor=None, hf_registry=None, log=lambda m: None, profile="render") -> dict:
    """The render, or, with `profile="draft"` (VQ-P11), its draft: the same documents, checks, timeline, sound and answer, drawn at the `draft` block of renderer-presets.json (a smaller file, half-scale
    overlay frames drawn on every other frame, a cheaper encode), written as `draft-<sha12>.mp4` after a check against the draft profile instead of a platform's spec. A draft takes no
    cover. A platform file, when given, is used only by the render's own document checks (`platform_has_no_video`, `longer_than_platform`, `fps_outside_platform`) and never for the output, which is
    checked against the draft profile alone; the answer says `platform_checked`. Every other check of the render runs and refuses with the render's own code. The default is every byte of the render as it was."""
    if profile not in ("render", "draft"):
        raise ValueError("unknown profile")
    draft = profile == "draft"
    if not draft and platform_path is None:
        raise Refusal("bad_platform", "platform")      # a render needs its platform file
    if draft and cover_out is not None:
        raise Refusal("draft_takes_no_cover", "cover")      # a draft has no cover; a platform file, when the caller gives one, is used only by `check_documents` (the render's own document checks)
    started = time.time()
    data, edl, beats, platform, vocab, allow = load_documents(edl_path, beats_path, platform_path, vocabulary_path, fonts_directory)
    spec = _media.draft_settings(data) if draft else None
    docs = check_documents(data, edl, beats, platform, vocab, allow)
    limits = data["limits"]
    timeline = _edl.resolve_timeline(edl, beats, vocab, data)
    advice = []                                          # what this render does past a default, reported and never refused (video P0b); the gates add theirs below

    # the recording is the one the edit list was made from
    facts = check_recording(ffprobe, src, edl, limits)

    # assets: every slot a beat uses has a file, and every file is used
    # (a slot used only by beats the timeline dropped is not loaded and not drawn: it is `assets_dropped`, V9b-3d)
    used, dropped_only = _edl.classify_slots(beats, timeline, vocab, asset_files)
    missing = sorted(used - set(asset_files))
    if missing:
        raise Refusal("asset_missing", missing[0])
    extra = sorted(set(asset_files) - used - dropped_only)
    if extra:
        raise Refusal("asset_unused", extra[0])
    picture_files, clip_files = _assets.split_clips({s: asset_files[s] for s in sorted(used)})
    assets = _frames.load_assets(picture_files, asset_sha256s, limits)
    assets.update(load_clips(clip_files, asset_sha256s, limits, ffmpeg, ffprobe))

    # the sound library: every item the edit list's `audio` section names has a file, every file is named, each is the library's form and the digest the caller gave
    audio_loaded = _audio.load_files(edl.get("audio"), audio_files or {}, audio_sha256s or {}, limits["audio_max_bytes"])

    catalogue = _blocks.load_catalogue(blocks_dir or _blocks.BLOCKS_DIR, blocks_sha256)
    block_advice = []
    templates, names = _blocks.templates_for(catalogue, ENGINE, timeline, vocab, with_caption=bool(timeline["captions"]), advice=block_advice,
                                          caption_block=edl["captions"].get("block"))
    settle_clips(vocab, data, timeline, assets)
    lut = lut_pictures_plan(beats, timeline, vocab, assets, advice)      # before any layout reads a picture: a graded picture's name is `<slot>.png` and its size the upright one
    tpl_serve, tpl_hashes = _frames.load_templates(names, catalogue["dir"]) if names else ({}, {})
    font_serve, fonts_used = _frames.load_fonts(edl["theme"]["fonts"], allow, limits["font_max_bytes"], fonts_directory)
    # the pips and splits settled now, so that the caption pieces and the bands the second contract's pages are built for are the ones the frames are drawn with
    # (`compose_plan` settles them again: the arithmetic is the same and changes nothing)
    _layout.pip_cards(data, timeline, assets, advice=advice)
    _layout.split_layouts(data, timeline, advice=advice)
    lut_pictures_settle(beats, timeline, vocab, assets, lut, advice)      # a pip or a split that was dropped draws nothing: its picture is not graded and its row is not listed
    # the entries whose block runs on the second contract: their files read, edited, linted and proven before any frame is drawn
    admitted = admit_blocks(catalogue, timeline, data, edl, font_serve, vendor, hf_registry, None if dry_run else browser["path"])
    asset_serve = {"/assets/%s.%s" % (s, a["kind"]): (a["data"], _frames.ASSET_MIME[a["kind"]]) for s, a in assets.items() if a["kind"] != "clip" and s not in lut["pictures"]}
    serve = {}
    serve.update(tpl_serve)
    serve.update(font_serve)
    serve.update(asset_serve)
    serve.update(admitted["serve"])

    out_seconds = edl["out_frames"] / edl["fps"]
    limit = time_limit_for(data, out_seconds, time_limit if time_limit is not None or not draft else spec["time_limit_seconds"])
    plan = compose_plan(data, edl, timeline, assets, {} if draft else platform, os.path.abspath(src), audio_files=audio_loaded, lut=lut)
    if draft:
        plan["draft"] = _media.draft_plan(spec)
    argv = _media.compose_argv(ffmpeg, plan)
    if plan["has_audio"]:
        _media.mix_argv(ffmpeg, plan)      # built once here, before anything is drawn, so that its refusals (graph_too_long, a file the plan lacks) come first and a dry run sees them
    outdir = os.path.abspath(os.path.dirname(out) if out.endswith(".mp4") else out)
    _, jobs_list = _frames.frame_jobs(timeline, edl["out_frames"])
    estimate = scratch_estimate(len(jobs_list), limits, plan["max_bytes"])
    advice = _advice.merge(advice, docs.get("advice"), timeline.get("advice"), block_advice)
    summary = {"ok": True, "dry_run": bool(dry_run), "out_dir": outdir, "out_seconds": round(out_seconds, 3), "out_frames": edl["out_frames"],
               "frame_jobs": len(jobs_list), "jobs": jobs, "time_limit_seconds": limit, "layers": plan["layers"],
               "beats_drawn": [{"id": e["id"], "preset": e["preset"], "block": e["block"], "start_frame": e["start_frame"], "end_frame": e["end_frame"]} for e in timeline["beats"]],
               "beats_dropped": timeline["dropped"], **({"assets_dropped": sorted(dropped_only)} if dropped_only else {}), **({"beats_dropped_reasons": timeline["dropped_reasons"]} if timeline.get("dropped_reasons") else {}), "effects_dropped": timeline["effects_dropped"], **_transition_summary(timeline), **_blur_summary(timeline), **_lut_summary(timeline, lut, assets, False), **_audio_summary(timeline, edl["fps"]), "unmatched_beats": beats["unmatched"], "mentions": docs["mentions"],
               "fonts": fonts_used, "blocks": {**tpl_hashes, **{n: p["served_sha256"] for n, p in admitted["proofs"].items()}}, "blocks_sha256": catalogue["sha256"],
               "ffmpeg_argv": argv, "estimated_bytes": estimate, **({"hf_proofs": admitted["proofs"]} if admitted["proofs"] else {}), **({"profile": "draft", "platform_checked": platform_path is not None} if draft else {})}
    if advice:
        summary["advice"] = advice
    if dry_run:
        return summary
    os.makedirs(outdir, mode=0o700, exist_ok=True)
    if shutil.disk_usage(scratch if scratch else outdir).free < estimate:
        raise Refusal("no_space", "output")
    scratch = os.path.abspath(scratch) if scratch else outdir        # the frames and the work files go here (memory-backed in the container)
    work = tempfile.mkdtemp(prefix=".render-", dir=scratch)
    os.chmod(work, 0o700)
    deadline = started + limit
    timings = {}
    pool, cancel = ThreadPoolExecutor(max_workers=1), _media.Cancel()
    sound = None
    try:
        if plan["has_audio"]:      # the sound's passes (one thread each) run while the frames are drawn: they depend on nothing the page makes
            sound = pool.submit(_media.sound_passes, ffmpeg, plan, work, lambda: max(1.0, deadline - time.time()), cancel)
        t0 = time.time()
        os.mkdir(os.path.join(work, "assets"), 0o700)
        for slot, a in assets.items():
            if slot in lut["pictures"]:      # a graded picture is written by its pass, as `assets/<slot>.png`
                continue
            fd = os.open(os.path.join(work, "assets", "%s.%s" % (slot, _media.CLIP_EXT if a["kind"] == "clip" else a["kind"])), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(a["data"])
        lut_files = None
        looks_used = sorted({r["look"] for r in timeline.get("lut_grades") or []} | {v["look"] for v in lut["looks"].values()})
        if looks_used:      # the cubes and the masks of every look the render uses, and the graded pictures, in the work folder before anything is drawn
            t1 = time.time()
            size = _media.draft_geometry(plan)["size"] if draft else plan["size"]
            lut_files = _lut_grade.write_files(work, data["lut_grades"], looks_used, size, plan.get("lut_masked") or [])
            if lut["pictures"]:
                grade_pictures(ffmpeg, work, data["lut_grades"], assets, lut["pictures"], jobs, deadline)
                for slot in sorted(lut["pictures"]):
                    serve["/assets/%s.png" % slot] = (assets[slot]["data"], "image/png")
                timings["lut_pictures"] = round(time.time() - t1, 2)
        font_urls = font_urls_of(data, edl, font_serve)
        frames_dir = os.path.join(work, "frames")
        layers, ffacts = _frames.draw_frames(
            data=data, edl=edl, timeline=timeline, serve=serve, theme_fonts_urls=font_urls, assets=assets, browser=browser["path"],
            jobs_n=max(1, min(jobs, 8)), frames_dir=frames_dir, workdir=work, time_limit=max(5, int(deadline - time.time())),
            templates=templates, png_blank=blank_png, admitted=admitted if admitted["pages"] else None,
            **({"scale": spec["device_scale"], "hold": spec["overlay_every"]} if draft else {}))
        timings["frames"] = round(time.time() - t0, 2)
        advice = _advice.merge(advice, ffacts.get("advice"))
        if admitted["pages"]:                      # the exact gates on every frame an admitted page drew, before anything is composed
            t0 = time.time()
            advice = _advice.merge(advice, check_admitted_layer(data, edl, timeline, admitted, frames_dir, ffmpeg, spec["device_scale"] if draft else 1))
            timings["gates"] = round(time.time() - t0, 2)
        passes = None
        if sound is not None:
            passes = sound.result()
            timings.update(passes["seconds"])
            argv = _media.compose_argv(ffmpeg, plan)      # the measurement (plan["audio"]["measured"]) goes into the master: the argv is made again with it
        t0 = time.time()
        _media.run(argv, deadline - time.time(), cwd=work)
        timings["compose"] = round(time.time() - t0, 2)
        part = os.path.join(work, "out.mp4")
        if draft:      # the draft profile's own check, never a platform's spec
            verdict = _media.check_draft(ffprobe, part, spec, frames=edl["out_frames"], fps=edl["fps"], has_audio=plan["has_audio"])
            if verdict["failures"]:
                raise Refusal("draft_spec", ",".join(verdict["failures"]))
        else:
            verdict = _media.check_output(ffprobe, part, platform)
            if verdict["failures"]:
                raise Refusal("platform_spec", ",".join(verdict["failures"]))
        digest = _media.sha256_file(part)
        t0 = time.time()
        stages = stage_digests(ffprobe, work, frames_dir, edl["out_frames"], layers, plan, part, EVIDENCE_TIMEOUT)
        timings["evidence"] = round(time.time() - t0, 2)
        final = os.path.join(outdir, "%s-%s.mp4" % (profile, digest[:12]))
        replayed = write_once(part, final, digest)
        cover = None
        if cover_out is not None:
            cover = make_cover(ffmpeg, final, cover_out, cover_offset_ms or 0, verdict["facts"]["duration"])
    finally:
        cancel.stop()      # a failure stops the sound's passes at once (their process groups are killed, a pass not yet started is not started), then the folder goes
        pool.shutdown(wait=True)
        shutil.rmtree(work, ignore_errors=True)
    timings["total"] = round(time.time() - started, 2)
    summary.update({"dry_run": False, "path": final, "sha256": digest, "bytes": verdict["facts"]["bytes"], "replayed": replayed,
                    "output": verdict["facts"], "seconds": timings, "browser": ffacts.get("browser"), "browser_sandbox": ffacts.get("browser_sandbox"),
                    "frames_rendered": ffacts["frames_rendered"], "frames_reused": ffacts["frames_reused"],
                    "stage_sha256": stages, "cpus_seen": cpus_seen()})
    if lut_files:      # the files the looks wrote, and each graded picture's two hashes: only a render with a look has these keys
        summary["lut_files"] = lut_files
        summary.update(_lut_summary(timeline, lut, assets, True))
    if not draft:
        summary["cover"] = cover
    summary.pop("ffmpeg_argv")
    if passes:      # what pass B first read of the mix, and how the master was made (`_media.sound_passes`): linear, limited, dynamic or silent
        summary["loudness_measured"] = loudness_summary(passes)
    if advice:       # only a render that went past a default has the key: any other answer is what it always was
        summary["advice"] = advice
    return summary


def loudness_summary(passes: dict) -> dict:
    """`loudness_measured` for the render's answer: the first measurement of the mix (`input_i`, `input_tp`, omitted for a mix with no sound), the master's `mode` (`linear`,
    `limited`: a constant gain and a peak limiter went into the mix first, `dynamic`: limited and still not linear, `silent`: nothing was scaled) and, when limited, the
    limiter's settings."""
    first, out = passes["first"], {"mode": passes["mode"]}
    if not first["silent"]:
        out.update(input_i=first["input_i"], input_tp=first["input_tp"])
    if passes["limiter"]:
        out["limiter"] = dict(passes["limiter"])
    return out


def _audio_summary(timeline: dict, fps) -> dict:
    """`audio_drawn` for the render's answer (VQ-P5): each effect with its event and frame, each silence of the bed as frames, and the loudness asked; only a render whose
    edit list has an `audio` section has the key (any other answer is what it always was)."""
    mix = timeline.get("audio")
    if not mix:
        return {}
    return {"audio_drawn": {"sfx": [{"id": r["id"], "event": r["event"], "item": r["item"], "frame": r["frame"]} for r in mix["sfx"]],
                            "dropouts": [[int(round(d["start"] * fps)), int(round(d["end"] * fps))] for d in mix["dropouts"]],
                            "loudness": {"integrated_lufs": mix["loudness"]["integrated_lufs"], "true_peak_db": mix["loudness"]["true_peak_db"]}}}


def _blur_summary(timeline: dict) -> dict:
    """`blurs_drawn` for the render's answer (P4b): each span of the speaker's shot drawn blurred; only a render with one has the key (any other answer is what it always was)."""
    if not timeline.get("blurs"):
        return {}
    return {"blurs_drawn": [{"id": b["id"], "start_frame": b["start_frame"], "end_frame": b["end_frame"]} for b in timeline["blurs"]]}


def _transition_summary(timeline: dict) -> dict:
    """`transitions_drawn` for the render's answer: only a render with a transition has the key (any other answer is what it always was)."""
    if not timeline.get("transitions"):
        return {}
    return {"transitions_drawn": [{"id": t["id"], "kind": t["kind"], "start_frame": t["start_frame"], "end_frame": t["end_frame"]} for t in timeline["transitions"]]}


def _slot_names(vocab, entry):
    from _vocab import slot_params
    return [n for n in slot_params(vocab, entry["preset"]) if n in entry["params"]]


# ---------------------------------------------------------------- the declared file of a render's scan (package VQ-P9b)

def declared_document(edl: dict, beats: dict, vocab: dict, data: dict, media_scan=None) -> dict:
    """What a render draws, for its scan (`_scan.Declared` reads it in the container): {schema: 1, fps, frames, width, height, beat_starts, range_starts, texts, qr}. `texts` are the
    caption chunks (their live words, joined), every text-typed parameter of every beat the timeline keeps (a parameter of several items gives one text each) and,
    for a beat that shows a picture or a clip, the lines P9-a read in that picture (`media_scan`, the host's `scan` answer of the media set, by slot), each with the
    frames the timeline draws it on; `qr` are that picture's codes, with the same frames; `beat_starts` are frame 0 and the first frame of every beat, `range_starts`
    the first frame of every kept range. A row that repeats another (the same item on the same frames) is kept once.
    The timeline is the render's own (`_edl.resolve_timeline`), so the frames are the ones drawn."""
    timeline = _edl.resolve_timeline(edl, beats, vocab, data)
    frames = edl["out_frames"]
    import _scan
    cut = lambda text: text[:_scan.DECLARED_TEXT_CHARS]
    position = {w["index"]: k for k, w in enumerate(edl["words"])}
    texts = []
    for c in timeline["captions"]:
        a, b = position.get(c["word_from"]), position.get(c["word_to"])
        if a is None or b is None:
            continue
        texts.append({"from": c["start_frame"], "to": c["end_frame"], "text": cut(" ".join(w["text"] for w in edl["words"][a:b + 1]))})
    pictures = {}
    for asset in (media_scan or {}).get("assets") or []:
        pictures[str(asset["slot"])] = {"lines": list((asset.get("text") or {}).get("lines") or []), "qr": list(asset.get("qr") or [])}
    qr, starts = [], set()
    pos = 0
    for a, b in edl["kept"]:
        if pos < frames:
            starts.add(pos)
        pos += b - a
    for e in timeline["beats"]:
        span = {"from": e["start_frame"], "to": e["end_frame"]}
        params = vocab["presets"][e["preset"]]["params"]
        for name, spec in params.items():
            value = e["params"].get(name)
            if isinstance(spec, dict) and spec.get("type") == "text" and isinstance(value, str):
                parts = value.split(" | ") if spec.get("max_items", 1) > 1 else [value]
                texts += [dict(span, text=cut(part)) for part in parts if part.strip()]
        for name in _slot_names(vocab, e):
            seen = pictures.get(str(e["params"][name]))
            if not seen:
                continue
            texts += [dict(span, text=cut(line)) for line in seen["lines"] if isinstance(line, str)]
            qr += [dict(span, kind=q["kind"], host=q.get("host"), scheme=q.get("scheme"), text=q.get("text")) for q in seen["qr"]]
    unique = lambda rows: [dict(r) for r in dict.fromkeys(tuple(sorted(r.items(), key=lambda kv: kv[0])) for r in rows)]       # one row per drawn item and span, in order
    beat_starts = {e["start_frame"] for e in timeline["beats"]}
    return {"schema": 1, "fps": edl["fps"], "frames": frames, "width": data["frame"]["width"], "height": data["frame"]["height"],
            "beat_starts": sorted(f for f in beat_starts | {0} if 0 <= f < frames), "range_starts": sorted(f for f in starts if 0 <= f < frames),
            "texts": unique(texts), "qr": unique(qr)}
