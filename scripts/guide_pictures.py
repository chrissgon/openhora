#!/usr/bin/env python3
"""Take the setup guide's pictures from the demo copy of the interface, and keep them in step with it.

Usage:
  uv run --with playwright==1.63.0 python3 scripts/guide_pictures.py --write [--only <id>]... [--jobs N] [--scratch <dir>]
  python3 scripts/guide_pictures.py --check     no browser: the files against the manifest, the table and the budget
  python3 scripts/guide_pictures.py --stale     no browser: exit 1 when the interface changed since the pictures were taken
  python3 scripts/guide_pictures.py --help

One picture per part of the guide and per theme (dark, light): interface/guide/<id>-<theme>.webp, 720 x 405, lossy WebP, opaque. The places come from
scripts/guide_pictures/places.json (the one table of what is captured). --write builds the demo copy into a temporary folder, serves it on 127.0.0.1,
drives Playwright's pinned Chromium headless shell under reduced motion, in UTC, English, at a fixed Date, and keeps a picture only when two shots in a
row are byte-equal. It never downloads anything: when Playwright 1.63.0 or its browser is missing it exits 2 and prints the commands to run once.
--scratch writes the pictures into <dir> and touches neither interface/guide/ nor the manifest (a trial).

Exit codes: 0 fine; 1 a fault (--write: a place did not become ready or stable, a request left the local origin, a file over budget, an untracked file
under interface/; --check: any fault; --stale: the set is stale); 2 a usage error, `--only` on a stale set, or Playwright or its browser missing.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
PLACES = HERE / "guide_pictures" / "places.json"
MANIFEST = HERE / "guide_pictures" / "manifest.json"
GUIDE_DIR = REPO / "interface" / "guide"
MODEL_JS = REPO / "interface" / "js" / "app" / "models" / "guide-pictures.js"
GUIDE_MODEL_JS = REPO / "interface" / "js" / "blocks" / "guide-model.js"
SERVICE = REPO / "runtime" / "service.py"

PLAYWRIGHT = "1.63.0"
INSTALL = [
    f"uv run --with playwright=={PLAYWRIGHT} python -m playwright install --only-shell chromium",
]
THEMES = ("dark", "light")
FIXED_TIME = "2026-05-12T13:30:00Z"
VIEWPORT = (1440, 810)
SCALE = 2
OUT_W, OUT_H = 720, 405
QUALITIES = (0.82, 0.72, 0.62)
FILE_BUDGET = 80 * 1024
FOLDER_BUDGET = 1536 * 1024
VERBS = {"click": {"do", "role", "name", "selector", "within"}, "scroll": {"do", "selector"}, "wait": {"do", "selector", "text"}}
ANCHORS = ("top-left", "right")
READY_KEYS = ("visible", "text", "present", "selected", "dialog", "code", "rows")
CENTER_ON = "center-on "
SKIP_FINGERPRINT = ("interface/guide/", "interface/README.md", "interface/demo/gallery", "interface/demo/screen")
SKIP_ANY = {"tests", "__pycache__", ".DS_Store"}


class Fault(Exception):
    """A fault the script reports on stderr with exit 1."""


class Usage(Exception):
    """A usage error: exit 2."""


# --- the table of places -----------------------------------------------------------------------------------------------------------------------------


def load_places(path: Path = PLACES) -> list:
    """The places of the table, checked against the closed lists of step verbs and anchors. Raises Fault naming the place."""
    data = json.loads(path.read_text(encoding="utf-8"))
    places = data.get("places")
    if not isinstance(places, list) or not places:
        raise Fault("places.json holds no places")
    for p in places:
        pid = p.get("id", "?")
        for key in ("id", "route", "steps", "ready", "crop"):
            if key not in p:
                raise Fault(f"place {pid}: the key {key!r} is missing")
        for step in p["steps"]:
            verb = step.get("do")
            if verb not in VERBS:
                raise Fault(f"place {pid}: the step verb {verb!r} is not in the closed list {sorted(VERBS)}")
            extra = set(step) - VERBS[verb]
            if extra:
                raise Fault(f"place {pid}: the step {verb} has keys outside its form: {sorted(extra)}")
            if verb == "click" and not (step.get("role") and step.get("name")) and not step.get("selector"):
                raise Fault(f"place {pid}: a click needs a role and a name, or a selector")
            if verb in ("scroll", "wait") and not step.get("selector"):
                raise Fault(f"place {pid}: a {verb} needs a selector")
        if not isinstance(p["ready"], dict) or not p["ready"]:
            raise Fault(f"place {pid}: the ready condition is empty")
        unknown = sorted(set(p["ready"]) - set(READY_KEYS))
        if unknown:
            raise Fault(f"place {pid}: the ready keys {unknown} are not in the closed list {list(READY_KEYS)}")
        if "text" in p["ready"] and "visible" not in p["ready"]:
            raise Fault(f"place {pid}: ready.text goes with ready.visible")
        if ("dialog" in p["ready"]) != ("code" in p["ready"]):
            raise Fault(f"place {pid}: ready.dialog and ready.code go together")
        crop = p["crop"]
        w = crop.get("width")
        if not isinstance(w, int) or w % 16 or not 720 <= w <= 1440:
            raise Fault(f"place {pid}: the crop width {w!r} is not a multiple of 16 from 720 to 1440")
        anchor = crop.get("anchor", "")
        if anchor not in ANCHORS and not (anchor.startswith(CENTER_ON) and anchor[len(CENTER_ON):].strip()):
            raise Fault(f"place {pid}: the anchor {anchor!r} is not in the closed list (top-left, right, center-on <selector>)")
    return places


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{" + k + "}", v)
    return text


def crop_box(width: int, anchor: str, ribbon_bottom: float, rect=None, page=(VIEWPORT[0], VIEWPORT[1])) -> tuple:
    """The crop (x, y, w, h) in CSS px: w x w*9/16. `rect` is the anchor element's (x, y, w, h) for center-on. Raises Fault when it cannot fit."""
    if width % 16 or not 720 <= width <= 1440:
        raise Fault(f"crop width {width} is not a multiple of 16 from 720 to 1440")
    pw, ph = page
    h = width * 9 // 16
    if width > pw or h > ph:
        raise Fault(f"a box of {width} x {h} does not fit the page area {pw} x {ph}")
    top = ribbon_bottom
    if anchor == "top-left":
        return (0, top, width, h)
    if anchor == "right":
        return (pw - width, top, width, h)
    if not anchor.startswith(CENTER_ON):
        raise Fault(f"unknown anchor {anchor!r}")
    if rect is None:
        raise Fault("center-on needs the element's rectangle")
    rx, ry, rw, rh = rect
    if rw <= 0 or rh <= 0:
        raise Fault("the anchor element has an empty rectangle")
    if rw > width or rh > h:
        raise Fault(f"the anchor element ({rw:g} x {rh:g}) does not fit inside a box of {width} x {h}")
    x = rx + rw / 2 - width / 2
    y = ry + rh / 2 - h / 2
    x = min(max(x, 0), pw - width)
    y = min(max(y, top), top + ph - h)
    # the element must lie inside the box after the move
    if rx < x - 0.01 or ry < y - 0.01 or rx + rw > x + width + 0.01 or ry + rh > y + h + 0.01:
        raise Fault("the anchor element does not fit inside the box once it is moved into the page area")
    return (x, y, width, h)


def allowed(url: str, origin: str) -> bool:
    """True only for a request to the served origin (same scheme, host and port)."""
    try:
        u, o = urlsplit(url), urlsplit(origin)
    except ValueError:
        return False
    return u.scheme == o.scheme == "http" and u.hostname == o.hostname == "127.0.0.1" and u.port == o.port and u.port is not None


# --- the served types --------------------------------------------------------------------------------------------------------------------------------


def served_types(service: Path = SERVICE) -> dict:
    """The service's TYPES map, read with ast (the service is never imported)."""
    tree = ast.parse(service.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TYPES" for t in node.targets):
            return ast.literal_eval(node.value)
    raise Fault("the service holds no TYPES map")


# --- the WebP reader ---------------------------------------------------------------------------------------------------------------------------------


def webp_info(data: bytes) -> dict:
    """{'width', 'height', 'alpha'} of a WebP file from its chunks; ValueError for anything else."""
    if len(data) < 20 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("not a WebP file")
    pos, size, alpha, found = 12, len(data), False, None
    while pos + 8 <= size:
        tag = data[pos:pos + 4]
        n = int.from_bytes(data[pos + 4:pos + 8], "little")
        body = data[pos + 8:pos + 8 + n]
        if len(body) < n:
            raise ValueError("truncated WebP chunk")
        if tag == b"VP8X":
            if n < 10:
                raise ValueError("short VP8X chunk")
            alpha = alpha or bool(body[0] & 0x10)
            found = (int.from_bytes(body[4:7], "little") + 1, int.from_bytes(body[7:10], "little") + 1)
        elif tag == b"ALPH":
            alpha = True
        elif tag == b"VP8 " and found is None:
            if n < 10 or body[3:6] != b"\x9d\x01\x2a":
                raise ValueError("bad VP8 header")
            found = (int.from_bytes(body[6:8], "little") & 0x3FFF, int.from_bytes(body[8:10], "little") & 0x3FFF)
        elif tag == b"VP8L" and found is None:
            if n < 5 or body[0] != 0x2F:
                raise ValueError("bad VP8L header")
            bits = int.from_bytes(body[1:5], "little")
            found = ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
            alpha = alpha or bool((bits >> 28) & 1)
        pos += 8 + n + (n & 1)
    if found is None:
        raise ValueError("no image chunk in the WebP file")
    return {"width": found[0], "height": found[1], "alpha": alpha}


# --- the fingerprint ---------------------------------------------------------------------------------------------------------------------------------


def _skipped(rel: str) -> bool:
    return rel.startswith(SKIP_FINGERPRINT)


def fingerprint(repo: Path = REPO, note=None) -> str:
    """sha256 over the sorted (path, sha256) of the tracked interface files (less the pictures, the README and the demo pages no picture is taken from) and of
    the script's own files. Outside a git checkout the folder is walked with the demo builder's skips, and `note` is told."""
    files = []
    tracked = None
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--", "interface"], cwd=str(repo), capture_output=True, check=True).stdout
        tracked = [s for s in out.decode("utf-8").split("\0") if s]
    except (OSError, subprocess.CalledProcessError):
        tracked = None
    if not tracked:
        tracked = None
    if tracked is None:
        if note:
            note("not a git checkout: the fingerprint walks interface/ with the demo builder's skips")
        tracked = []
        base = repo / "interface"
        for root, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SKIP_ANY and not d.startswith(".")]
            for n in names:
                if n in SKIP_ANY or n.startswith("."):
                    continue
                tracked.append(Path(root, n).relative_to(repo).as_posix())
    for rel in tracked:
        if _skipped(rel) or (repo / rel).is_file() is False:
            continue
        files.append(rel)
    files += ["scripts/build_demo.py", "scripts/guide_pictures.py", "scripts/guide_pictures/places.json"]
    h = hashlib.sha256()
    for rel in sorted(set(files)):
        p = repo / rel
        if not p.is_file():
            continue
        h.update(rel.encode() + b"\0" + hashlib.sha256(p.read_bytes()).hexdigest().encode() + b"\n")
    return h.hexdigest()


def untracked_interface(repo: Path = REPO) -> list:
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--others", "--exclude-standard", "--", "interface"], cwd=str(repo), capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [s for s in out.decode("utf-8").split("\0") if s and not s.startswith("interface/guide/")]


# --- the check ---------------------------------------------------------------------------------------------------------------------------------------


def js_pictures(path: Path = MODEL_JS) -> list:
    m = re.search(r"PICTURES\s*=\s*Object\.freeze\(\[(.*?)\]\)", path.read_text(encoding="utf-8"), re.S)
    return re.findall(r'"([a-z-]+)"', m.group(1)) if m else []


def guide_tab_ids(path: Path = GUIDE_MODEL_JS) -> list:
    text = path.read_text(encoding="utf-8")
    block = text[text.index("export const TABS"):]
    block = block[:block.index("]);\n") + 4] if "]);\n" in block else block
    out = []
    for m in re.finditer(r"ids:\s*Object\.freeze\(\[(.*?)\]\)", block, re.S):
        out += re.findall(r'"([a-z-]+)"', m.group(1))
    return out


def check(repo: Path = REPO, places_path: Path = PLACES, manifest_path: Path = MANIFEST, guide_dir: Path = None, model_js: Path = None) -> list:
    """The faults of the set, as sentences. Empty when the set is whole."""
    guide_dir = guide_dir or (repo / "interface" / "guide")
    model_js = model_js or (repo / "interface" / "js" / "app" / "models" / "guide-pictures.js")
    faults = []
    try:
        places = load_places(places_path)
    except (Fault, OSError, ValueError) as e:
        return [f"the table of places: {e}"]
    ids = [p["id"] for p in places]
    try:
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        man = None
        faults.append("the manifest is missing or unreadable")
    entries = {(e["id"], e["theme"]): e for e in (man or {}).get("files", [])}
    expected = {f"{i}-{t}.webp" for i in ids for t in THEMES}
    present = {p.name for p in guide_dir.glob("*") if p.is_file()} if guide_dir.is_dir() else set()
    for name in sorted(expected - present):
        faults.append(f"missing file: {name}")
    for name in sorted(present - expected):
        faults.append(f"file no place names: {name}")
    seen, total = {}, 0
    for i in ids:
        for t in THEMES:
            name = f"{i}-{t}.webp"
            if name not in present:
                continue
            data = (guide_dir / name).read_bytes()
            total += len(data)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                faults.append(f"two files with the same sha256: {seen[digest]} and {name}")
            seen[digest] = name
            if len(data) > FILE_BUDGET:
                faults.append(f"over budget: {name} is {len(data)} bytes (at most {FILE_BUDGET})")
            try:
                info = webp_info(data)
            except ValueError as e:
                faults.append(f"{name}: {e}")
                info = None
            if info:
                if info["alpha"]:
                    faults.append(f"{name} has an alpha channel")
                entry = entries.get((i, t))
                if entry and (info["width"], info["height"]) != (entry["width"], entry["height"]):
                    faults.append(f"{name}: header size {info['width']} x {info['height']} differs from the manifest's {entry['width']} x {entry['height']}")
            entry = entries.get((i, t))
            if man is not None and entry is None:
                faults.append(f"{name} is not in the manifest")
            elif entry and (entry["sha256"] != digest or entry["bytes"] != len(data)):
                faults.append(f"{name}: sha256 or bytes differ from the manifest")
    if total > FOLDER_BUDGET:
        faults.append(f"the folder is {total} bytes (at most {FOLDER_BUDGET})")
    try:
        if js_pictures(model_js) != ids:
            faults.append("PICTURES of guide-pictures.js is not the table's ids in order")
    except OSError:
        faults.append("guide-pictures.js is missing")
    return faults


def stale(repo: Path = REPO, manifest_path: Path = MANIFEST, note=None) -> bool:
    try:
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return man.get("fingerprint") != fingerprint(repo, note)


# --- the capture -------------------------------------------------------------------------------------------------------------------------------------

ENCODE_JS = """async ([b64, q]) => {
  const bin = atob(b64); const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const bmp = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
  const c = document.createElement("canvas"); c.width = %d; c.height = %d;
  const g = c.getContext("2d", { alpha: false }); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
  g.drawImage(bmp, 0, 0, %d, %d);
  const blob = await new Promise((r) => c.toBlob(r, "image/webp", q));
  const buf = new Uint8Array(await blob.arrayBuffer()); let s = "";
  for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
  return btoa(s);
}""" % (OUT_W, OUT_H, OUT_W, OUT_H)

READY_JS = """(r) => {
  const vis = (el) => { const b = el.getBoundingClientRect(); const cs = getComputedStyle(el); return b.width > 0 && b.height > 0 && cs.visibility !== "hidden"; };
  const q = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  if (r.visible) {
    const hit = q(r.visible).filter(vis).filter((el) => !r.text || (el.textContent || "").trim().toLowerCase().includes(r.text.toLowerCase()));
    if (!hit.length) return false;
  }
  if (r.present && !document.querySelector(r.present)) return false;
  if (r.selected) {
    const root = r.selected.within ? document.querySelector(r.selected.within) : document;
    if (!root) return false;
    const tab = q('[role="' + r.selected.role + '"]', root).find((el) => (el.textContent || "").trim() === r.selected.name);
    if (!tab || tab.getAttribute("aria-selected") !== "true") return false;
  }
  if (r.dialog) {
    const d = q("dialog.pui-modal[open]").find((el) => el.getAttribute("aria-label") === r.dialog || (el.textContent || "").includes(r.dialog));
    if (!d || !vis(d)) return false;
    const big = d.querySelector(".wb-blk-code-big"), mid = d.querySelector(".wb-blk-code-mid");
    if (!big || !/^[A-Z0-9]{6}$/.test((big.textContent || "").trim())) return false;
    if (!mid || (mid.textContent || "").trim() !== r.code) return false;
  }
  if (r.rows) {
    const t = document.querySelector("h2.wb-blk-pl-title");
    const panel = t ? t.closest("section, aside, div.wb-blk") : null;
    if (!panel || !panel.querySelector("tr, li, [role=row], [role=listitem]")) return false;
  }
  return true;
}"""


def _need_playwright():
    try:
        from playwright.async_api import async_playwright  # noqa: F401
        import playwright  # noqa: F401
    except ImportError:
        raise Usage("Playwright is not installed. Run once:\n  " + "\n  ".join(INSTALL) + f"\nand start this script with `uv run --with playwright=={PLAYWRIGHT} python3 scripts/guide_pictures.py --write`.")


def _missing_browser(e: Exception) -> Usage:
    return Usage("Playwright's browser is missing (" + str(e).splitlines()[0] + "). Run once:\n  " + "\n  ".join(INSTALL))


def _serve(folder: Path):
    import functools
    import http.server
    import threading

    types = served_types()

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = dict(types)

        def log_message(self, *a):
            pass

    class Server(http.server.ThreadingHTTPServer):
        request_queue_size = 256      # the default backlog of 5 resets connections when several pages load hundreds of modules at once
        daemon_threads = True

    srv = Server(("127.0.0.1", 0), functools.partial(Handler, directory=str(folder)))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


async def _capture_all(origin: str, places: list, values: dict, jobs: int, only: list, on_browser=None) -> tuple:
    import asyncio
    import base64
    from playwright.async_api import async_playwright

    results = {}
    errors = []
    async with async_playwright() as pw:
        try:
            browser = await pw.chromium.launch()
        except Exception as e:  # noqa: BLE001
            if "Executable doesn't exist" in str(e) or "Looks like Playwright" in str(e):
                raise _missing_browser(e)
            raise Fault("the browser could not be started : " + (str(e).splitlines() or [""])[0])
        info = {"browser": f"chromium {browser.version}", "playwright": PLAYWRIGHT}
        if on_browser:
            on_browser(info)

        def context_args(theme, ribbon=0):
            return dict(viewport={"width": VIEWPORT[0], "height": VIEWPORT[1] + ribbon}, device_scale_factor=SCALE, color_scheme=theme,
                        reduced_motion="reduce", timezone_id="UTC", locale="en-US", service_workers="block")

        async def new_context(theme, ribbon, bad):
            ctx = await browser.new_context(**context_args(theme, ribbon))
            await ctx.add_init_script("try{sessionStorage.setItem('openhora.pref.mode'," + json.dumps(theme)
                                      + ");sessionStorage.setItem('openhora.pref.daylight','day');}catch(e){}")

            async def route(r):
                if allowed(r.request.url, origin):
                    await r.continue_()
                else:
                    bad.append(r.request.url)
                    await r.abort()
            await ctx.route("**/*", route)
            return ctx

        async def open_page(ctx, hash_):
            page = await ctx.new_page()
            await page.clock.set_fixed_time(FIXED_TIME)
            seen = []
            page.on("console", lambda m: seen.append(m.text) if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e: seen.append("pageerror " + str(e)))
            page.on("requestfailed", lambda r: seen.append("failed " + r.url))
            await page.goto(f"{origin}/index.html{hash_}")
            try:
                await page.wait_for_selector(".wb-scr-desk", timeout=60000)
            except Exception:  # noqa: BLE001
                raise Fault(f"the page drew no base screen at {hash_!r}: {seen[:5]}")
            return page

        # the ribbon's height, read on a probe page and the same in both themes
        ribbon = None
        for theme in THEMES:
            bad = []
            ctx = await new_context(theme, 0, bad)
            page = await open_page(ctx, "")
            await page.wait_for_selector('[role="note"].wb-blk-dm-ribbon', timeout=15000)
            h = await page.evaluate("document.querySelector('[role=\"note\"].wb-blk-dm-ribbon').getBoundingClientRect().bottom")
            if ribbon is not None and abs(ribbon - h) > 0.01:
                raise Fault(f"the ribbon's height differs between themes ({ribbon} and {h})")
            ribbon = h
            if bad:
                raise Fault(f"a request left the local origin on the probe page: {sorted(set(bad))}")
            if theme == "dark":
                pid = await page.evaluate("(async () => (await import('./js/mocks/content.js')).PROJECTS.find((p) => p.name === 'northwind-site').id)()")
            await ctx.close()
        values["project"] = pid
        info["ribbon"] = ribbon

        enc_ctx = await browser.new_context()
        enc_page = await enc_ctx.new_page()
        await enc_page.goto("about:blank")
        enc_lock = asyncio.Lock()

        async def encode(png):
            b64 = base64.b64encode(png).decode()
            async with enc_lock:
                for q in QUALITIES:
                    out = base64.b64decode(await enc_page.evaluate(ENCODE_JS, [b64, q]))
                    if len(out) <= FILE_BUDGET:
                        return out, q
            raise Fault(f"a picture is over {FILE_BUDGET} bytes at the lowest quality")

        async def one(place, theme):
            pid_ = place["id"]
            bad = []
            ctx = await new_context(theme, ribbon, bad)
            try:
                route = fill(place["route"], values)
                page = await open_page(ctx, route)
                mode = await page.evaluate("document.documentElement.getAttribute('data-pui-mode')")
                if mode != theme:
                    raise Fault(f"{pid_}/{theme}: data-pui-mode is {mode!r}")
                for step in place["steps"]:
                    await _run_step(page, step, values)
                ready = json.loads(fill(json.dumps(place["ready"]), values))
                try:
                    await page.wait_for_function(READY_JS, arg=ready, timeout=15000)
                    await page.wait_for_function("document.fonts.ready.then(() => true)", timeout=15000)
                    await page.wait_for_function("Array.from(document.images).every((i) => i.complete)", timeout=15000)
                except Exception as e:  # noqa: BLE001
                    raise Fault(f"{pid_}/{theme}: did not become ready ({str(e).splitlines()[0]})")
                await page.mouse.move(8, max(2, ribbon / 2))
                hash_now = await page.evaluate("location.hash")
                if hash_now != route:
                    raise Fault(f"{pid_}/{theme}: the page left the route ({hash_now!r} instead of {route!r})")
                anchor = fill(place["crop"]["anchor"], values)
                rect = None
                if anchor.startswith(CENTER_ON):
                    r = await page.evaluate("(s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; }", anchor[len(CENTER_ON):])
                    if r is None:
                        raise Fault(f"{pid_}/{theme}: the anchor {anchor!r} is not on the page")
                    rect = tuple(r)
                    place_measure = {"anchor_rect": [round(v, 1) for v in rect]}
                else:
                    place_measure = {}
                rib = await page.evaluate("document.querySelector('[role=\"note\"].wb-blk-dm-ribbon').getBoundingClientRect().bottom")
                try:
                    box = crop_box(place["crop"]["width"], anchor, rib, rect)
                except Fault as e:
                    raise Fault(f"{pid_}/{theme}: {e}")
                clip = {"x": box[0], "y": box[1], "width": box[2], "height": box[3]}
                png = None
                for _ in range(10):
                    a = await page.screenshot(clip=clip, animations="disabled", caret="hide", type="png")
                    await page.wait_for_timeout(1000)
                    b = await page.screenshot(clip=clip, animations="disabled", caret="hide", type="png")
                    if a == b:
                        png = b
                        break
                if png is None:
                    raise Fault(f"{pid_}/{theme}: not stable (two shots in a row never matched)")
                if bad:
                    raise Fault(f"{pid_}/{theme}: a request left the local origin: {sorted(set(bad))}")
                data, q = await encode(png)
                results[(pid_, theme)] = {"data": data, "quality": q, "crop": [round(v, 2) for v in box], **place_measure}
            except Fault as e:
                errors.append(str(e))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{pid_}/{theme}: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}")
            finally:
                await ctx.close()

        sem = asyncio.Semaphore(max(1, jobs))

        async def guarded(place, theme):
            async with sem:
                await one(place, theme)

        todo = [p for p in places if not only or p["id"] in only]
        await asyncio.gather(*(guarded(p, t) for p in todo for t in THEMES))
        await browser.close()
    return results, errors, info


async def _run_step(page, step, values):
    verb = step["do"]
    if verb == "click":
        if step.get("selector"):
            loc = page.locator(fill(step["selector"], values)).first
        else:
            root = page.locator(fill(step["within"], values)) if step.get("within") else page
            loc = root.get_by_role(step["role"], name=step["name"], exact=True).first
        await loc.click(timeout=15000)
    elif verb == "scroll":
        loc = page.locator(fill(step["selector"], values)).first
        await loc.wait_for(state="visible", timeout=15000)
        await loc.evaluate("(e) => e.scrollIntoView({ block: 'start' })")
    else:
        loc = page.locator(fill(step["selector"], values)).first
        await loc.wait_for(state="visible", timeout=15000)


def write(only: list, jobs: int, scratch: Path = None) -> int:
    import asyncio
    sys.path.insert(0, str(HERE))
    places = load_places()
    ids = [p["id"] for p in places]
    for o in only:
        if o not in ids:
            raise Usage(f"--only {o!r}: not a place of the table ({', '.join(ids)})")
    if not scratch:
        left = untracked_interface()
        if left:
            print("untracked files under interface/ (git add them first):\n  " + "\n  ".join(left), file=sys.stderr)
            return 1
        if only and stale(note=lambda m: print(m, file=sys.stderr)):
            raise Usage("--only on a stale set would mark the whole set current: run --write without --only")
    _need_playwright()
    old = None
    try:
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    plat = f"{sys.platform} {platform.release()}"

    def warn(info):
        if old and not scratch and (old.get("browser") != info["browser"] or old.get("platform") != plat):
            print("note: the browser or platform differs from the manifest's: every picture will change", file=sys.stderr)

    import build_demo
    tmp = Path(tempfile.mkdtemp(prefix="guide-pictures-"))
    srv = None
    try:
        build_demo.build(tmp / "demo")
        srv, origin = _serve(tmp / "demo")
        values = {"agent": "ada"}
        results, errors, info = asyncio.run(_capture_all(origin, places, values, jobs, only, warn))
    finally:
        if srv:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)
    if errors:
        print("not written; nothing changed:\n  " + "\n  ".join(sorted(errors)), file=sys.stderr)
        return 1
    rects = {f"{k[0]}/{k[1]}": r["anchor_rect"] for k, r in sorted(results.items()) if "anchor_rect" in r}
    if scratch:
        scratch.mkdir(parents=True, exist_ok=True)
        changed = []
        for (pid_, theme), r in sorted(results.items()):
            f = scratch / f"{pid_}-{theme}.webp"
            if not f.exists() or f.read_bytes() != r["data"]:
                _atomic(f, r["data"])
                changed.append(f.name)
        print(json.dumps({"scratch": str(scratch), "files": len(results), "changed": changed, "ribbon": info["ribbon"], "values": values, "anchor_rects": rects}))
        return 0
    # everything the manifest needs is known before the first write (a place not retaken keeps its file and its entry)
    prev = {(e["id"], e["theme"]): e for e in (old or {}).get("files", [])}
    data_of, entries, missing = {}, [], []
    for p in places:
        for theme in THEMES:
            key = (p["id"], theme)
            f = GUIDE_DIR / f"{p['id']}-{theme}.webp"
            r = results.get(key)
            if r is None and (key not in prev or not f.is_file()):
                missing.append(f.name)
                continue
            data = r["data"] if r else f.read_bytes()
            data_of[f] = data
            entries.append({"id": p["id"], "theme": theme, "file": f"interface/guide/{f.name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                            "width": OUT_W, "height": OUT_H, "quality": r["quality"] if r else prev[key]["quality"], "crop": r["crop"] if r else prev[key]["crop"]})
    if missing:
        print("not written; a place that was not retaken has no file or no manifest entry: " + ", ".join(missing) + " (run --write without --only)", file=sys.stderr)
        return 1
    GUIDE_DIR.mkdir(parents=True, exist_ok=True)
    changed = []
    for f, data in data_of.items():
        if not f.exists() or f.read_bytes() != data:
            _atomic(f, data)
            changed.append(f.name)
    man = {"fingerprint": fingerprint(), "playwright": PLAYWRIGHT, "browser": info["browser"], "platform": plat, "fixed_time": FIXED_TIME,
           "viewport": list(VIEWPORT), "scale": SCALE, "places_sha256": hashlib.sha256(PLACES.read_bytes()).hexdigest(), "files": entries}
    _atomic(MANIFEST, (json.dumps(man, indent=2) + "\n").encode("utf-8"))    # last: a run cut short leaves a manifest that --check and --stale name
    print(json.dumps({"changed": sorted(changed), "files": len(results), "project": values.get("project"), "ribbon": info["ribbon"], "anchor_rects": rects}))
    return 0


def _atomic(path: Path, data: bytes) -> None:
    """Write to a temporary file beside the target, then replace it: an interruption never leaves half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(str(tmp), str(path))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="guide_pictures.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=True)
    ap.add_argument("--write", action="store_true", help="take the pictures (needs Playwright %s and its browser)" % PLAYWRIGHT)
    ap.add_argument("--check", action="store_true", help="the files against the manifest, the table and the budget (no browser)")
    ap.add_argument("--stale", action="store_true", help="exit 1 when the interface changed since the pictures were taken (no browser)")
    ap.add_argument("--only", action="append", default=[], help="retake only this place (a current set only); repeatable")
    ap.add_argument("--jobs", type=int, default=4, help="places taken at the same time (default 4)")
    ap.add_argument("--scratch", help="write the pictures into this folder and touch nothing else (a trial)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        modes = [m for m in ("write", "check", "stale") if getattr(args, m)]
        if len(modes) != 1:
            raise Usage("give exactly one of --write, --check, --stale")
        if args.jobs < 1:
            raise Usage("--jobs must be at least 1")
        if args.only and not args.write:
            raise Usage("--only goes with --write")
        if args.check:
            faults = check()
            for f in faults:
                print(f, file=sys.stderr)
            return 1 if faults else 0
        if args.stale:
            s = stale(note=lambda m: print(m, file=sys.stderr))
            if s:
                print("the guide's pictures are stale: the interface changed since they were taken; run --write (README, The guide's pictures)", file=sys.stderr)
            return 1 if s else 0
        if args.only:
            for o in args.only:
                if o not in [p["id"] for p in load_places()]:
                    raise Usage(f"--only {o!r}: not a place of the table")
        scratch = Path(args.scratch).resolve() if args.scratch else None
        if scratch and (scratch == REPO / "interface" or (REPO / "interface") in scratch.parents):
            raise Usage("--scratch must not be under interface/ (its files would block the next --write)")
        return write(args.only, args.jobs, scratch)
    except Usage as e:
        print(str(e), file=sys.stderr)
        return 2
    except Fault as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
