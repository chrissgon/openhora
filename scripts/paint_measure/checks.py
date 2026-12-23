#!/usr/bin/env python3
"""Checks of the world's picture (CITY-LOOK CL-P1 and CL4), run in the browser the measure harness uses.

  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check half-tile
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check bitmap-upload
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check no-outside
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check night-flash [--shots <folder>]

  half-tile        a 1/2 tile made on the main thread from its four 1:1 children (`drawImage` of each into a quarter, as Z6 does) is within a colour difference
                   (CIE76 delta E) of 6 of the Worker's `halve()` picture, on every 8 by 8 block of the tile.
  bitmap-upload    a ground tile the world uploaded is not blank and equals its job's pixels, by each path: the bitmap path (`createImageBitmap` then
                   `transferFromImageBitmap`) and, with `createImageBitmap` removed from the page, the strips of `putImageData`.
  no-outside       on a desk of 1440x900 and a phone of 375x760, at 9 pans of the overview: the world's bounds are the plan's extent and the view's rect is inside
                   them, and with the page's ground colour set to magenta no pixel of the world is magenta. The same count with the world hidden must find them.
  night-flash      no frame shows a day-coloured area at night, nor a dark one by day. The art is replaced by white and the lamps, lit windows and interiors are left out, so every pixel of
                   the world must be the hour's own colour, in every frame: the page's frames are held and run one at a time, each read from a screenshot, over the first opening, zooms
                   by button, wheel and pinch, a pan, a flight into a building and back, and the switch of the light, on the desk and the phone. A second pass keeps the art and holds the
                   painter's answers back: no pixel may be brighter than the hour's colour, nor be that bare colour (a hole with nothing under the light). `--shots` keeps the worst frames.

Exit code 0 when the check passes, 1 when it fails, 2 on a usage error. The pinned Playwright is run through `uv`; the demo is copied and the world file
given the harness's one-line hook (never the repository)."""
from __future__ import annotations

import argparse
import base64
import contextlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser as B  # noqa: E402

DELTA_E_MAX = 6.0
#: The views `no-outside` opens: the harness's desk, and its phone at the narrow width the check asks for.
OUTSIDE_CONFIGS = ("desk1", "phone375")
B.CONFIGS.setdefault("phone375", {**B.CONFIGS["phone"], "viewport": {"width": 375, "height": 760}})

#: Keep the plan the mount gives the world: the injected line assigns `__wbWorld` before the first `set`.
KEEP_PLAN = r"""
(() => {
  let world = null;
  Object.defineProperty(globalThis, "__wbWorld", { configurable: true, get: () => world, set: (w) => {
    world = w;
    if (!w) return;
    const set = w.set.bind(w);
    w.set = (model) => { if (model.plan) globalThis.__wbPlan = model.plan; return set(model); };
  } });
})();
"""

COMMON = r"""
const lab = (r, g, b) => {
  const f = (c) => { c /= 255; return c > 0.04045 ? ((c + 0.055) / 1.055) ** 2.4 : c / 12.92; };
  const R = f(r), G = f(g), Bc = f(b);
  const X = (0.4124 * R + 0.3576 * G + 0.1805 * Bc) / 0.95047, Y = 0.2126 * R + 0.7152 * G + 0.0722 * Bc, Z = (0.0193 * R + 0.1192 * G + 0.9505 * Bc) / 1.08883;
  const g2 = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  return [116 * g2(Y) - 16, 500 * (g2(X) - g2(Y)), 200 * (g2(Y) - g2(Z))];
};
const blockMeans = (data, w, h, size) => {
  const out = [];
  for (let by = 0; by < h; by += size) for (let bx = 0; bx < w; bx += size) {
    let r = 0, g = 0, b = 0, n = 0;
    for (let y = by; y < Math.min(h, by + size); y++) for (let x = bx; x < Math.min(w, bx + size); x++) { const k = (y * w + x) * 4; r += data[k]; g += data[k + 1]; b += data[k + 2]; n++; }
    out.push(lab(r / n, g / n, b / n));
  }
  return out;
};
const deltaMax = (a, b) => { let m = 0; for (let i = 0; i < a.length; i++) m = Math.max(m, Math.hypot(a[i][0] - b[i][0], a[i][1] - b[i][1], a[i][2] - b[i][2])); return m; };
const toCanvas = (px) => { const c = document.createElement("canvas"); c.width = px.w; c.height = px.h; c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(px.data), px.w, px.h), 0, 0); return c; };
const readBack = (canvas) => { const c = document.createElement("canvas"); c.width = canvas.width; c.height = canvas.height; const g = c.getContext("2d"); g.drawImage(canvas, 0, 0); return g.getImageData(0, 0, c.width, c.height).data; };
"""

HALF = COMMON + r"""
async () => {
  const w = globalThis.__wbWorld;
  const S = globalThis.__wbPaint.service;
  const g = w.groundOf();
  const t = g.tiles.find((q) => q.m === 1) || g.tiles[0];
  const tx = Math.floor(t.tx / 2), ty = Math.floor(t.ty / 2);
  const half = await S.paint(g.job(tx, ty, 0.5), 0);
  const kids = [];
  for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) kids.push(await S.paint(g.job(2 * tx + i, 2 * ty + j, 1), 0));
  const out = document.createElement("canvas"); out.width = 512; out.height = 512;
  const ctx = out.getContext("2d"); ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
  kids.forEach((k, n) => ctx.drawImage(toCanvas(k), 0, 0, 512, 512, 256 * (n % 2), 256 * Math.floor(n / 2), 256, 256));
  const mine = ctx.getImageData(0, 0, 512, 512).data;
  const d = deltaMax(blockMeans(mine, 512, 512, 8), blockMeans(half.data, half.w, half.h, 8));
  return { tile: [tx, ty], deltaMax: d, size: [half.w, half.h] };
}
"""

UPLOAD = COMMON + r"""
async () => {
  const w = globalThis.__wbWorld;
  const S = globalThis.__wbPaint.service;
  // wait for the opening flight to land (the camera is at rest), then zoom in step by step, each step to rest, until the level whose tiles are ground tiles (1/2 and 1:1)
  await __waitIdle(20000);
  for (let i = 0; i < 6 && w.stats().mip < 0.5; i++) { w.control.zoomStep(1); await new Promise((r) => setTimeout(r, 50)); await __waitIdle(20000); }
  const t0 = performance.now();
  while (performance.now() - t0 < 15000) {
    const s = w.stats();
    if (s.uploads === 0 && s.unpainted === 0 && s.jobs === 0 && s.keptTiles > 0 && !S.busy && !w.control.camera.animating) break;
    await new Promise((r) => setTimeout(r, 100));
  }
  const g = w.groundOf();
  const painted = g.tiles.filter((t) => t.canvas && t.m >= 0.5);
  const rows = [];
  for (const t of painted.slice(0, 4)) {
    const px = await S.paint(g.job(t.tx, t.ty, t.m), 0);
    const mine = readBack(t.canvas);
    let blank = true, diff = 0;
    for (let i = 0; i < px.data.length; i += 4) {
      if (mine[i + 3] !== 0) blank = false;
      diff = Math.max(diff, Math.abs(mine[i] - px.data[i]), Math.abs(mine[i + 1] - px.data[i + 1]), Math.abs(mine[i + 2] - px.data[i + 2]));
    }
    rows.push({ tx: t.tx, ty: t.ty, m: t.m, blank, diff, kind: t.canvas.getContext ? "canvas" : "?" });
  }
  const C = globalThis.__perfC || {};
  return { bitmaps: w.stats().bitmaps, tiles: painted.length, rows, mip: w.stats().mip, created: C.bitmaps || 0, transfers: C.transfers || 0 };
}
"""


@contextlib.contextmanager
def city_page(demo: Path, config: str = "desk1", init: str | None = None):
    """The city open in a fresh context of one view, with its first tiles; `init` is a script the page runs before its own."""
    with tempfile.TemporaryDirectory(prefix="wb-checks-") as tmp:
        copy = B.prepared_copy(demo, Path(tmp) / "demo")
        with B.serve(copy) as port, B.browser() as (_pw, b):
            ctx = B.new_context(b, config)
            if init:
                ctx.add_init_script(init)
            pg = B.open_city(ctx, port)
            pg.wait_for_function("() => globalThis.__wbWorld.stats().keptTiles > 0", timeout=20000)
            yield pg
            ctx.close()


def run_page(demo: Path, script: str, strip_bitmaps: bool, config: str = "desk1"):
    """Open the city in a fresh context, run `script` in the page and return its result."""
    with city_page(demo, config, "delete globalThis.createImageBitmap;" if strip_bitmaps else None) as pg:
        return pg.evaluate(script)


def check_half(demo: Path) -> bool:
    r = run_page(demo, HALF, False)
    print(json.dumps(r))
    ok = r["size"] == [512, 512] and r["deltaMax"] <= DELTA_E_MAX
    print(f"half-tile: max block delta E {r['deltaMax']:.2f} (limit {DELTA_E_MAX}) -> {'pass' if ok else 'FAIL'}")
    return ok


def check_upload(demo: Path) -> bool:
    ok = True
    for strip, expect_bitmaps in ((False, True), (True, False)):
        r = run_page(demo, UPLOAD, strip)
        print(json.dumps(r))
        name = "strips" if strip else "bitmap"
        # the path used is asserted too: transfers happened in the bitmap run, and neither a bitmap nor a transfer in the strip run
        path_ok = (r["transfers"] > 0 and r["created"] > 0) if expect_bitmaps else (r["transfers"] == 0 and r["created"] == 0)
        good = len(r["rows"]) >= 1 and r["mip"] >= 0.5 and path_ok and r["bitmaps"] is expect_bitmaps and all(not row["blank"] and row["diff"] <= 1 for row in r["rows"])
        print(f"bitmap-upload ({name}): bitmaps flag {r['bitmaps']}, bitmaps created {r['created']}, transfers {r['transfers']}, {len(r['rows'])} tiles compared -> {'pass' if good else 'FAIL'}")
        ok = ok and good
    return ok


#: The pixels of magenta in a PNG given in base64.
MAGENTA = r"""async (b64) => {
  const image = new Image();
  image.src = "data:image/png;base64," + b64;
  await image.decode();
  const c = document.createElement("canvas"); c.width = image.width; c.height = image.height;
  const g = c.getContext("2d"); g.drawImage(image, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data;
  let n = 0;
  for (let k = 0; k < d.length; k += 4) if (d[k] > 240 && d[k + 1] < 16 && d[k + 2] > 240) n += 1;
  return n;
}"""

#: How far, in CSS pixels, the view's rect leaves the plan's extent, and whether the world's bounds are that extent.
GEOMETRY = r"""() => {
  const c = __wbWorld.control.camera, b = __wbWorld.control.bounds(), e = __wbPlan.extent;
  const w = c.viewW / 2 / c.zoom, h = c.viewH / 2 / c.zoom;
  return { out: Math.max(0, b.x - (c.x - w), b.y - (c.y - h), c.x + w - (b.x + b.w), c.y + h - (b.y + b.h)) * c.zoom,
    bounds: b.x === e.x && b.y === e.y && b.w === e.w && b.h === e.h, zoom: c.zoom };
}"""


def check_outside(demo: Path) -> bool:
    ok = True
    for config in OUTSIDE_CONFIGS:
        with city_page(demo, config, KEEP_PLAN) as pg:
            pg.evaluate("__wbWorld.fit()")
            pg.evaluate("__waitIdle(60000)")
            pg.evaluate("document.querySelector('.wb-scr-02-city').style.setProperty('--wb-ground', '#ff00ff')")
            clip = pg.evaluate("(() => { const r = __wbWorld.el.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; })()")

            def magenta() -> int:
                return pg.evaluate(MAGENTA, base64.b64encode(pg.screenshot(clip=clip)).decode())

            pg.evaluate("__wbWorld.el.style.visibility = 'hidden'")
            planted = magenta()
            pg.evaluate("__wbWorld.el.style.visibility = ''")
            rows = []
            for ux in (-1, 0, 1):
                for uy in (-1, 0, 1):
                    pg.evaluate(f"() => {{ const w = __wbWorld; w.fit(); w.control.interact(); w.control.input.panBy({ux} * -50000, {uy} * -50000); w.reframe(); }}")
                    pg.wait_for_timeout(120)
                    rows.append({**pg.evaluate(GEOMETRY), "magenta": magenta()})
        worst = max(r["out"] for r in rows)
        bounds = all(r["bounds"] for r in rows)
        found = max(r["magenta"] for r in rows)
        good = planted > 0 and bounds and worst <= 1e-6 and found == 0
        print(f"no-outside ({config}): bounds are the extent {bounds}, view out of it {worst:.6f} px, magenta {found} px (world hidden: {planted} px), "
              f"zoom {rows[0]['zoom']} -> {'pass' if good else 'FAIL'}")
        ok = ok and good
    return ok


# before the page's own scripts: frames and the clock that the check runs by hand, and the world given the light and the content the check asks for
NIGHT_INIT = r"""
(() => {
  const N = globalThis.__nf = { mode: "night", held: true, t: 0, off: 0, id: 0, wait: new Map(), gate: null, open: null };
  const raf = globalThis.requestAnimationFrame.bind(globalThis), now = performance.now.bind(performance);
  performance.now = () => (N.held ? N.t : now() + N.off);
  N.t = now();
  const ask = (id) => raf((t) => { const fn = N.wait.get(id); if (!fn || N.held) return; N.wait.delete(id); fn(t + N.off); });
  globalThis.requestAnimationFrame = (fn) => { const id = ++N.id; N.wait.set(id, fn); if (!N.held) ask(id); return id; };
  globalThis.cancelAnimationFrame = (id) => { N.wait.delete(id); };
  N.hold = () => { N.t = performance.now(); N.held = true; };
  N.run = () => { N.off = N.t - now(); N.held = false; for (const id of [...N.wait.keys()]) ask(id); };
  N.frame = () => { N.t += 1000 / 60; for (const [id, fn] of [...N.wait]) if (N.wait.delete(id)) fn(N.t); };
  // the painter's answers held back until `release` (`hold` is for the second pass)
  N.stall = () => { if (!N.gate) N.gate = new Promise((r) => { N.open = r; }); };
  N.release = () => { if (N.open) N.open(); N.gate = N.open = null; };
  let world = null, paint = null;
  Object.defineProperty(globalThis, "__wbWorld", { configurable: true, get: () => world, set: (w) => {
    const set = w.set;
    const over = (m) => ({ ...m, interiors: {}, light: { mode: N.mode, offset: 0 }, facades: Object.fromEntries(Object.entries(m.facades).map(([id, f]) => [id, { ...f, nightBays: [] }])) });
    w.set = (m) => { N.model = m; set(over(m)); };
    N.turn = (mode) => { N.mode = mode; set(over(N.model)); };
    world = w;
  } });
  Object.defineProperty(globalThis, "__wbPaint", { configurable: true, get: () => paint, set: (p) => {
    paint = p;
    p.painter.lamps = () => [];
    const ask2 = p.service.paint.bind(p.service);
    p.service.paint = (job, priority) => { const answer = ask2(job, priority); if (!N.gate) return answer; return Object.assign(N.gate.then(() => answer), { id: answer.id }); };
  } });
})();
"""

#: only the world is seen, without its names; `flat` also makes every piece of art white, so that what is left is the light alone
NIGHT_BARE = """
body * { visibility: hidden !important; }
.wb-scr-02-city, .wb-scr-02-world, .wb-scr-02-world > .wb-scr-03-cam, .wb-scr-02-world > .wb-scr-03-cam * { visibility: visible !important; }
"""
NIGHT_FLAT = NIGHT_BARE + """
.wb-scr-02-tile > canvas, .wb-scr-02-facade > canvas { opacity: 0 !important; }
.wb-scr-02-city, .wb-scr-02-world, .wb-scr-02-tile, .wb-scr-02-facade, .wb-scr-02-back:not(.wb-scr-02-lights > *) { background: #fff !important; }
"""

# run in a page of its own: how far the pixels of a screenshot are from the hour's colour, as shares of the picture
NIGHT_READ = r"""
async ([b64, was, now, tol]) => {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
  const c = document.createElement("canvas"); c.width = bitmap.width; c.height = bitmap.height;
  const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(bitmap, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data, n = d.length / 4, kind = new Uint8Array(n);
  for (let i = 0; i < d.length; i += 4) {
    let over = false, under = false;
    for (let k = 0; k < 3; k++) { if (d[i + k] > Math.max(was[k], now[k]) + tol) over = true; else if (d[i + k] < Math.min(was[k], now[k]) - tol) under = true; }
    kind[i / 4] = over ? 1 : under ? 2 : 0;
  }
  // an area, not a hairline: a pixel counts when the three by three block it begins is all of its kind (the edges of pieces drawn at a scale between two levels blend with what is under them)
  const count = [0, 0, 0];
  for (let y = 0; y < c.height - 2; y++) for (let x = 0; x < c.width - 2; x++) { const k = y * c.width + x, v = kind[k]; let all = true; for (let j = 0; j < 9 && all; j++) all = kind[k + (j % 3) + c.width * ((j / 3) | 0)] === v; if (all) count[v]++; }
  return { day: count[1] / n, dark: count[2] / n, bare: count[0] / n };
}
"""

#: a frame's share of wrong pixels over this is a flash; how far a channel may be from the hour's colour (rounding, and the small steps of a changing light)
NIGHT_SHARE = 0.001
NIGHT_TOL = 4
#: the share of bare light allowed with the art in place: white art (a snowman) is exactly the hour's colour too
NIGHT_WHITE = 0.01
#: the passes: the view, whether the art is kept (and the painter held), and the light
NIGHT_CONFIGS = (("desk1", False, "night"), ("desk1", True, "night"), ("desk1", False, "day"), ("phone", False, "night"))


class NightPage:
    """The city opened with its frames held: `frame` runs one, takes its picture and reads it."""

    def __init__(self, b, port: int, cfg: str, css: str, mode: str, shots: Path | None):
        self.ctx = B.new_context(b, cfg)
        self.ctx.add_init_script(NIGHT_INIT.replace('mode: "night"', f'mode: "{mode}"'))
        self.reader = b.new_page()
        self.pg = self.ctx.new_page()
        self.pg.goto(f"http://127.0.0.1:{port}/index.html#/city")
        self.pg.add_style_tag(content=css)
        self.cdp = self.ctx.new_cdp_session(self.pg)
        self.cfg, self.shots, self.flat, self.rows, self.want = cfg, shots, css is NIGHT_FLAT, {}, None
        for _ in range(600):
            if self.pg.evaluate("() => { __nf.frame(); return Boolean(globalThis.__wbWorld && globalThis.__wbWorld.stats().tiles > 0); }"):
                break
            self.pg.wait_for_timeout(20)
        else:
            raise RuntimeError("the city did not open")
        self.clip = self.pg.evaluate("() => { const r = globalThis.__wbWorld.el.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; }")
        self.look("open")
        self.frames("open", 12)
        self.pg.evaluate("() => __nf.run()")
        self.pg.keyboard.press("Shift")
        self.pg.wait_for_timeout(300)
        self.pg.evaluate("() => { location.hash = '#/city'; __nf.hold(); }")

    def look(self, name: str) -> None:
        shot = self.cdp.send("Page.captureScreenshot", {"format": "png", "clip": {**self.clip, "scale": 0.25}})["data"]
        want = self.pg.evaluate("() => globalThis.__wbWorld.light().ambient.outside.map(Math.round)")
        # a changing light is drawn one frame after it is set: the hour's colour of the last frame is right too
        r = self.reader.evaluate(NIGHT_READ, [shot, self.want or want, want, NIGHT_TOL])
        self.want = want
        # with the art in place a dark pixel is art; a bare one is the light on nothing
        wrong = r["day"] + (r["dark"] if self.flat else r["bare"] if want[0] < 200 and r["bare"] > NIGHT_WHITE else 0)
        row = self.rows.setdefault(name, {"frames": 0, "wrong": 0, "day": 0.0, "dark": 0.0, "bare": 0.0, "worst": 0.0})
        row["frames"] += 1
        row["wrong"] += wrong > NIGHT_SHARE
        for k in ("day", "dark", "bare"):
            row[k] = max(row[k], r[k])
        if self.shots and wrong > max(NIGHT_SHARE, row["worst"]):
            (self.shots / f"{self.cfg}-{'flat' if self.flat else 'art'}-{name}.png").write_bytes(base64.b64decode(shot))
        row["worst"] = max(row["worst"], wrong)

    def frames(self, name: str, steps: int, act=None, most: int = 90) -> None:
        """Run `act(i)` and a frame for each of `steps`, then frames until the camera has rested for 12 of them (`most` at the most); each frame is read."""
        rested = 0
        for i in range(most):
            if act and i < steps:
                act(i)
            moving = self.pg.evaluate("() => { __nf.frame(); const c = globalThis.__wbWorld.control.camera; return c.animating || c.freeZoom; }")
            self.look(name)
            rested = 0 if moving or i < steps else rested + 1
            if rested > 12:
                return

    def settle(self, zoom: float | None = None) -> None:
        """Real time until the world is idle, at `zoom` when one is given; nothing is read."""
        self.pg.evaluate("() => { __nf.release(); __nf.run(); }")
        self.pg.evaluate("__waitIdle(20000)")
        if zoom is not None:
            self.pg.evaluate("""async (z) => { const w = globalThis.__wbWorld; for (let i = 0; i < 12 && Math.abs(w.stats().zoom - z) > 1e-6; i++) { w.zoomBy(w.stats().zoom < z ? 1 : -1); await __waitIdle(20000); } }""", zoom)
        self.pg.wait_for_timeout(600)
        self.pg.evaluate("__waitIdle(20000)")
        self.pg.evaluate("() => __nf.hold()")

    def wheel(self, dy: float, ctrl: bool) -> None:
        self.pg.evaluate("""([dy, ctrlKey]) => { const el = globalThis.__wbWorld.el, r = el.getBoundingClientRect(); el.dispatchEvent(new WheelEvent("wheel", { deltaY: dy, ctrlKey,
          clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, bubbles: true, cancelable: true })); }""", [dy, ctrl])


def night_walk(q: NightPage, phone: bool, stall: bool) -> None:
    """The gestures, each from a settled world. With `stall` the painter answers nothing while a gesture runs."""
    pg = q.pg

    def go(name, steps, act, zoom=None):
        q.settle(zoom)
        if stall:
            pg.evaluate("() => __nf.stall()")
        q.frames(name, steps, act)

    def script(js):
        return lambda _i: pg.evaluate(js)

    go("button-out", 1, script("() => __wbWorld.zoomBy(-1)"), 1)
    go("button-in", 1, script("() => __wbWorld.zoomBy(1)"), 0.5)
    go("wheel-out", 6, lambda _i: q.wheel(60, False), 3)
    go("pinch-out", 20, lambda _i: q.wheel(24, True), 3)
    go("pinch-in", 20, lambda _i: q.wheel(-24, True), 0.5)
    go("pan", 24, script("() => { __wbWorld.control.interact(); __wbWorld.control.input.panBy(-90, -40); }"), 1)
    go("fly-in", 1, script("() => __wbWorld.flyTo({ kind: 'building', id: __nf.model.plan.buildings.at(-1).id })"), 0.25 if phone else 0.5)
    go("fly-out", 1, script("() => __wbWorld.fit()"))


def check_night(demo: Path, shots: Path | None = None) -> bool:
    ok = True
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wb-checks-") as tmp:
        copy = B.prepared_copy(demo, Path(tmp) / "demo")
        with B.serve(copy) as port, B.browser() as (_pw, b):
            for cfg, art, mode in NIGHT_CONFIGS:
                q = NightPage(b, port, cfg, NIGHT_BARE if art else NIGHT_FLAT, mode, shots)
                night_walk(q, cfg == "phone", art)
                if not art and mode == "night":
                    for to in ("day", "night"):
                        q.settle(1)
                        q.pg.evaluate("(m) => __nf.turn(m)", to)
                        q.frames(f"turn-to-{to}", 80)
                for name, r in q.rows.items():
                    good = not r["wrong"]
                    ok = ok and good
                    print(f"night-flash ({cfg}, {mode}, {'art, painter held' if art else 'flat'}) {name}: {r['wrong']} of {r['frames']} frames wrong; worst share day-coloured {r['day']:.1%}, "
                          f"{'bare ' + format(r['bare'], '.1%') if art else 'too dark ' + format(r['dark'], '.1%')} -> {'pass' if good else 'FAIL'}", flush=True)
                q.ctx.close()
                q.reader.close()
    return ok


CHECKS = {"half-tile": check_half, "bitmap-upload": check_upload, "no-outside": check_outside, "night-flash": check_night}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", required=True, type=Path, help="the built demo folder (the one holding index.html and js/)")
    ap.add_argument("--check", required=True, choices=list(CHECKS))
    ap.add_argument("--shots", type=Path, help="night-flash: keep the worst frame of each gesture that fails in this folder")
    args = ap.parse_args(argv)
    if not (args.demo / "index.html").is_file():
        print(f"checks.py: {args.demo} holds no index.html", file=sys.stderr)
        return 2
    B.ensure_playwright()
    try:
        ok = check_night(args.demo, args.shots) if args.check == "night-flash" else CHECKS[args.check](args.demo)
    except B.AnchorError as e:
        print(f"checks.py: {e}", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
