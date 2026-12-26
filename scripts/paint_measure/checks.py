#!/usr/bin/env python3
"""Checks of the world's picture (CITY-LOOK CL-P1, CL4 and CL5), run in the browser the measure harness uses.

  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check half-tile
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check bitmap-upload
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check no-outside
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check night-flash [--shots <folder>]
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check bmark-outside
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check world-scroll
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check no-blink
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check figure-press

  half-tile        a 1/2 tile made on the main thread from its four 1:1 children (`drawImage` of each into a quarter, as Z6 does) is within a colour difference
                   (CIE76 delta E) of 6 of the Worker's `halve()` picture, on every 8 by 8 block of the tile.
  bitmap-upload    a ground tile the world uploaded is not blank and equals its job's pixels, by each path: the bitmap path (`createImageBitmap` then
                   `transferFromImageBitmap`) and, with `createImageBitmap` removed from the page, the strips of `putImageData`.
  bmark-outside    the brackets of a marked building (CL5) stand outside it by the gap an agent's have (read from the block's ring), whole and over everything of the world: on the desk and the
                   phone, by day and at night, at the level of the outsides and, for buildings that are not ready, one level in. Each corner that the view holds and no panel covers is read
                   from a screenshot: its blue at the two ends and the vertex, and its halo. On the desk the painted frames of one mouse drag are read too: the mark stays on its building. The same reading must fail with a planted fault: the mark clipped to the building's box.
  no-outside       on a desk of 1440x900 and a phone of 375x760, at 9 pans of the overview: the world's bounds are the reach around the buildings (CITY-LOOK L), inside the plan's
                   extent, the view's rect is inside them, and with everything outside the extent covered in magenta, in the camera's own layer, no pixel of the world is magenta. The same count with the
                   camera's clamp removed and the view outside the city must find it.
  night-flash      no frame shows a day-coloured area at night, nor a dark one by day. The art is replaced by white and the lamps, lit windows and interiors are left out, so every pixel of
                   the world must be the hour's own colour, in every frame: the page's frames are held and run one at a time, each read from a screenshot, over the first opening, zooms
                   by button, wheel and pinch, a pan, a flight into a building and back, and the switch of the light, on the desk and the phone. A second pass keeps the art and holds the
                   painter's answers back: no pixel may be brighter than the hour's colour, nor be that bare colour (a hole with nothing under the light). Both passes empty the model of
                   interiors, lit windows and street lamps (the second also hides the names). A third pass, on the desk and the phone, keeps the real model (lit windows, lamps, interiors,
                   names), with the painter held; it opens by day and turns to the night first, so that the facades shown at the switch are the day's: no bare colour, and every hole the night tint leaves over a facade must show a window the picture has lit (the picture there differs
                   from the same facade painted unlit). Left out: the brightness of the interiors, the names and the halos themselves (the real pass does not judge day-coloured
                   pixels), lamps lit at a low light (no mode of the check paints a light tile there), reduced motion. `--shots` keeps the worst frames.
  world-scroll     a figure is pressed, its drawer closed by its button and the next project asked by the arrow, in every building of the demo: the world's own box is
                   never scrolled (a plain `focus()` scrolls a box with hidden overflow), and each building stands where the camera says, centred in the free area.
                   Then Tab is pressed through the world's list at 1024x640 and 760x390: no box round the world is scrolled and every focused row is in view.
  no-blink         inside a building at rest, the page's clock is put past the 30 s safety reload (the same day: the world is not set again), then to a day with another
                   dress, then the building's world comes under another key: no frame shows the building's outside (the fade from it belongs to the first time an interior is shown).
  figure-press     inside a building, a 100 ms press on the owl and on an agent while their pictures change every 120 ms opens its drawer, six times out of six (the browser
                   sends no click when the node pressed leaves the page before the release, so a figure's picture is painted on one canvas).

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


# before the page's own scripts: the world's `set` is told what the check needs, the light and (`bare`) that no interior is ready; from the first model on, as a mounted interior stays
MARK_INIT = r"""
globalThis.__wbOver = { night: false, bare: %s };
let world = null;
Object.defineProperty(globalThis, "__wbWorld", { configurable: true, get: () => world, set: (w) => {
  const set = w.set, over = (m) => ({ ...m, light: { mode: globalThis.__wbOver.night ? "night" : "day", offset: 0 }, ...(globalThis.__wbOver.bare ? { interiors: {} } : {}) });
  w.set = (m) => { w.markModel = m; set(over(m)); };
  world = w;
} });
"""

MARK_LIGHT = r"""
async (night) => { const w = globalThis.__wbWorld; globalThis.__wbOver.night = night; w.set(w.markModel); await __waitIdle(20000); }
"""

# out to the highest level that draws the outsides (1/2 on the desk, 1/4 on the phone) with the first building in the middle; `into`: one level in, about its top left corner
MARK_LEVEL = r"""
async (into) => {
  const w = globalThis.__wbWorld, desk = w.el.classList.contains("is-desk"), out = desk ? 0.5 : 0.25;
  const first = w.markModel.plan.buildings[0].id;
  w.flyTo({ kind: "building", id: first }, { animate: false });
  await __waitIdle(20000);
  for (let i = 0; i < 8 && w.stats().zoom > out; i++) { w.control.zoomStep(-1); await __waitIdle(20000); }
  const box = () => w.el.querySelector(`.wb-scr-02-bld[data-project="${CSS.escape(first)}"]`).getBoundingClientRect();
  if (into) { const r = box(), v = w.el.getBoundingClientRect(); w.control.zoomStep(1, Math.max(r.left, v.left + 20) - v.left, r.top + r.height / 2 - v.top); await __waitIdle(20000); }
  // the page reads the camera's rest a while later, and its panels may move the frame
  for (let was = ""; ;) { await new Promise((r) => setTimeout(r, 1200)); await __waitIdle(20000); const c = w.stats(), now = `${c.x}|${c.y}|${c.zoom}`; if (now === was) break; was = now; }
  return { zoom: w.stats().zoom, buildings: [...w.el.querySelectorAll(".wb-scr-02-bld")].map((b) => {
    const r = b.getBoundingClientRect(), v = w.el.getBoundingClientRect();
    // a point of the facade that the view holds and nothing covers, for the mouse
    for (const fx of [0.5, 0.2, 0.05, 0.8, 0.95]) for (const fy of [0.8, 0.6, 0.95]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy, top = x > v.left && x < v.right && y > v.top && y < v.bottom ? document.elementFromPoint(x, y) : null;
      if (top && w.el.contains(top) && !top.closest(".wb-scr-02-blabel")) return { id: b.dataset.project, x, y };
    }
    return { id: b.dataset.project, x: null, y: null };
  }) };
}
"""

# the marks of the page, each corner with its distance from the building's sides, and the points of it to read
MARK_READ = r"""
() => {
  const w = globalThis.__wbWorld, view = w.el.getBoundingClientRect();
  const rgb = (name) => { const i = document.createElement("i"); i.style.color = `var(${name})`; document.body.append(i); const c = getComputedStyle(i).color; i.remove(); return c.match(/\d+/g).slice(0, 3).map(Number); };
  // the gap an agent's brackets have: the block's ring, put in a box of its own
  const agent = document.createElement("div"); agent.style.cssText = "position:fixed;left:50px;top:50px;width:40px;height:40px";
  agent.innerHTML = `<span class="wb-blk-wp-ring"></span>`; document.body.append(agent);
  const gap = 50 - agent.firstChild.getBoundingClientRect().left; agent.remove();
  return { gap, blue: rgb("--wb-select"), halo: rgb("--wb-select-halo"), marks: [...document.querySelectorAll(".wb-scr-02-bmark")].map((m) => {
    const b = w.el.querySelector(`.wb-scr-02-bld[data-project="${CSS.escape(m.dataset.project)}"]`).getBoundingClientRect();
    const whole = b.left >= view.left && b.right <= view.right && b.top >= view.top && b.bottom <= view.bottom;
    return { id: m.dataset.project, corners: [...m.querySelectorAll(".wb-blk-wp-br")].map((e) => {
      const q = e.getBoundingClientRect(), left = /is-(tl|bl)/.test(e.className), up = /is-(tl|tr)/.test(e.className);
      // the sides and the bottom are the container's; the north side is the container's top plus the yard rows it still holds, at the zoom
      const north = b.top + w.markModel.facades[m.dataset.project].geo.yard * w.control.camera.zoom;
      const off = [left ? b.left - q.left : q.right - b.right, up ? north - q.top : q.bottom - b.bottom];
      const X = (d) => (left ? q.left + d : q.right - d), Y = (d) => (up ? q.top + d : q.bottom - d);
      const blue = [[X(1.5), Y(1.5)], [X(10.5), Y(1.5)], [X(1.5), Y(10.5)]], halo = [[X(6), Y(-0.5)], [X(-0.5), Y(6)]];
      const inView = q.left - 1 >= view.left && q.right + 1 <= view.right && q.top - 1 >= view.top && q.bottom + 1 <= view.bottom;
      const tops = [...blue, ...halo].map(([x, y]) => document.elementFromPoint(x, y));
      const panel = tops.some((t) => !t || !w.el.contains(t)), name = tops.some((t) => t && t.closest(".wb-scr-02-blabel"));
      return { at: e.className.slice(-2), off, blue, halo, under: !inView ? "view" : panel ? "panel" : name ? (whole ? "name" : "name of a cut building") : "" };
    }) };
  }) };
}
"""

# one record per painted frame (read after the paint): how far the mark's box stands from its building's, and where the building is
MARK_RECORD = r"""
() => {
  const w = globalThis.__wbWorld, rows = [];
  globalThis.__wbMarkRows = rows;
  globalThis.__wbMarkOn = true;
  const read = () => {
    const m = w.el.querySelector(".wb-scr-02-bmark");
    const e = m && w.el.querySelector(`.wb-scr-02-bld[data-project="${CSS.escape(m.dataset.project)}"]`);
    if (!e) { rows.push(null); return; }
    const q = m.getBoundingClientRect(), b = e.getBoundingClientRect(), north = b.top + w.markModel.facades[m.dataset.project].geo.yard * w.control.camera.zoom;
    rows.push({ off: Math.max(...[q.left - b.left, q.right - b.right, q.top - north, q.bottom - b.bottom].map(Math.abs)), at: `${b.left}|${b.top}` });
  };
  const step = () => { if (!globalThis.__wbMarkOn) return; const c = new MessageChannel(); c.port1.onmessage = read; c.port2.postMessage(0); requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
"""

#: the mouse's moves of the drag, one way and back, and the CSS px of each
DRAG_MOVES, DRAG_STEP = 30, 12


#: the fault the check must see: what the building's container does to a child of it
MARK_CLIPPED = ".wb-scr-02-bmark { clip-path: inset(0); }"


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

#: magenta over everything outside the plan's extent: a clear box on the extent, in the camera's own layer (so it moves and scales as the picture does), with a
#: shadow that reaches past any view, over the tiles (which the painter paints outside the city too, so that no colour under them could tell)
OUTSIDE_MAGENTA = r"""() => {
  const world = __wbWorld, cam = world.el.querySelector(".wb-scr-03-cam"), e = __wbPlan.extent, p = world.stats().p;
  let box = cam.querySelector("[data-outside]");
  if (!box) { box = document.createElement("div"); box.setAttribute("data-outside", ""); cam.append(box); }
  Object.assign(box.style, { position: "absolute", left: `${e.x * p}px`, top: `${e.y * p}px`, width: `${e.w * p}px`, height: `${e.h * p}px`, boxShadow: "0 0 0 1000000px #ff00ff", zIndex: "1000" });
}"""

#: How far, in CSS pixels, the view's rect leaves the world's bounds, and whether those are the reach (`reachOf`) and lie inside the plan's extent.
GEOMETRY = r"""async (layout) => {
  const { levelsOf, reachOf } = await import(new URL("js/office/world-lod.js", document.baseURI).href);
  const c = __wbWorld.control.camera, b = __wbWorld.control.bounds(), e = __wbPlan.extent, r = reachOf(__wbPlan, { w: c.viewW, h: c.viewH }, levelsOf(layout));
  const w = c.viewW / 2 / c.zoom, h = c.viewH / 2 / c.zoom;
  return { out: Math.max(0, b.x - (c.x - w), b.y - (c.y - h), c.x + w - (b.x + b.w), c.y + h - (b.y + b.h)) * c.zoom,
    bounds: b.x === r.x && b.y === r.y && b.w === r.w && b.h === r.h && b.x >= e.x && b.y >= e.y && b.x + b.w <= e.x + e.w && b.y + b.h <= e.y + e.h, zoom: c.zoom };
}"""


def check_outside(demo: Path) -> bool:
    ok = True
    for config in OUTSIDE_CONFIGS:
        with city_page(demo, config, KEEP_PLAN) as pg:
            pg.evaluate("__wbWorld.fit()")
            pg.evaluate("__waitIdle(60000)")
            clip = pg.evaluate("(() => { const r = __wbWorld.el.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; })()")

            def magenta() -> int:
                return pg.evaluate(MAGENTA, base64.b64encode(pg.screenshot(clip=clip)).decode())

            rows = []
            for ux in (-1, 0, 1):
                for uy in (-1, 0, 1):
                    pg.evaluate(f"() => {{ const w = __wbWorld; w.fit(); w.control.interact(); w.control.input.panBy({ux} * -50000, {uy} * -50000); w.reframe(); }}")
                    pg.wait_for_timeout(120)
                    pg.evaluate(OUTSIDE_MAGENTA)
                    rows.append({**pg.evaluate(GEOMETRY, "phone" if config.startswith("phone") else "desk"), "magenta": magenta()})
            # the control: with the camera's clamp taken away and the view far outside the city, the same count must find magenta
            pg.evaluate("() => { const w = __wbWorld, c = w.control.camera; c.clamp = () => {}; c.clampedAt = (x, y) => ({ x, y }); w.fit(); w.control.interact(); w.control.input.panBy(50000, 50000); }")
            pg.wait_for_timeout(120)
            pg.evaluate(OUTSIDE_MAGENTA)
            planted = magenta()
        worst = max(r["out"] for r in rows)
        bounds = all(r["bounds"] for r in rows)
        found = max(r["magenta"] for r in rows)
        good = planted > 0 and bounds and worst <= 1e-6 and found == 0
        print(f"no-outside ({config}): bounds are the reach inside the extent {bounds}, view out of it {worst:.6f} px, magenta {found} px (clamp removed: {planted} px), "
              f"zoom {rows[0]['zoom']} -> {'pass' if good else 'FAIL'}")
        ok = ok and good
    return ok


# before the page's own scripts: frames and the clock that the check runs by hand, and the world given the light and the content the check asks for
NIGHT_INIT = r"""
(() => {
  const REAL = false;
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
    const over = (m) => REAL ? { ...m, light: { mode: N.mode, offset: 0 } } : ({ ...m, interiors: {}, light: { mode: N.mode, offset: 0 }, facades: Object.fromEntries(Object.entries(m.facades).map(([id, f]) => [id, { ...f, nightBays: [] }])) });
    w.set = (m) => { N.model = m; set(over(m)); };
    N.turn = (mode) => { N.mode = mode; set(over(N.model)); };
    world = w;
  } });
  Object.defineProperty(globalThis, "__wbPaint", { configurable: true, get: () => paint, set: (p) => {
    paint = p;
    N.painter = p.painter;
    if (!REAL) p.painter.lamps = () => [];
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

#: the real model's pass: the whole world is seen, names included
NIGHT_REAL = """
body * { visibility: hidden !important; }
.wb-scr-02-city, .wb-scr-02-world, .wb-scr-02-world * { visibility: visible !important; }
"""

# the holes of the shown night tints that show no lit window: each connected clear area of a tint must lie over a part of the facade's picture that differs from the same facade painted unlit
NIGHT_HOLES = r"""
async () => {
  const N = globalThis.__nf, w = globalThis.__wbWorld, model = N.model;
  const dark = N.unlit || (N.unlit = new Map());
  const read = (source, width, height) => {
    const c = document.createElement("canvas"); c.width = width; c.height = height;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(source, 0, 0, width, height);
    return g.getImageData(0, 0, width, height).data;
  };
  let wrong = 0, seen = 0;
  for (const box of w.el.querySelectorAll(".wb-scr-02-bld")) {
    const tint = box.querySelector(".wb-scr-02-tint"), facade = box.querySelector(".wb-scr-02-facade");
    if (!tint || !facade || tint.hidden || facade.hidden || !box.isConnected || !tint.width) continue;
    const id = box.getAttribute("data-project"), f = model.plan.buildings.find((b) => b.id === id), data = model.facades[id];
    const W = tint.width, H = tint.height, mask = read(tint, W, H), done = new Uint8Array(W * H), holes = [];
    for (let at = 0; at < W * H; at++) {
      if (done[at] || mask[4 * at + 3] !== 0) continue;
      const hole = [at]; done[at] = 1;
      for (let i = 0; i < hole.length; i++) {
        const k = hole[i];
        for (const n of [k % W ? k - 1 : -1, k % W < W - 1 ? k + 1 : -1, k - W, k + W]) if (n >= 0 && n < W * H && !done[n] && mask[4 * n + 3] === 0) { done[n] = 1; hole.push(n); }
      }
      holes.push(hole);
    }
    if (!holes.length) continue;
    seen += holes.length;
    const canvas = facade.querySelector("canvas");
    if (!canvas || !canvas.width) { wrong += holes.length; continue; }
    const m = canvas.width / f.w, key = `${id}|${m}|${model.dress}`;
    if (!dark.has(key)) {
      const gate = N.gate; N.gate = null;
      const job = N.painter.facade({ dress: model.dress, id, seed: data.seed, lit: [], w: f.w, floors: data.floors, m, x: f.x, y: f.y }, 0);
      N.gate = gate;
      const px = await job;
      dark.set(key, px);
    }
    const unlit = dark.get(key), shown = read(canvas, canvas.width, canvas.height);
    for (const hole of holes) {
      let differ = 0;
      for (const k of hole) {
        const x = Math.min(canvas.width - 1, Math.floor(((k % W) + 0.5) * canvas.width / W)), y = Math.min(canvas.height - 1, Math.floor((Math.floor(k / W) + 0.5) * canvas.height / H));
        const a = 4 * (y * canvas.width + x), b = 4 * (Math.min(unlit.h - 1, y) * unlit.w + Math.min(unlit.w - 1, x));
        if (Math.abs(shown[a] - unlit.data[b]) + Math.abs(shown[a + 1] - unlit.data[b + 1]) + Math.abs(shown[a + 2] - unlit.data[b + 2]) > 24) differ += 1;
      }
      if (differ < hole.length * HOLE_LIT) wrong += 1;
    }
  }
  return { wrong, seen };
}
"""
#: the least share of a tint's hole that must differ from the unlit picture: a ground storey's hole holds frames and awnings beside its lit glass
HOLE_LIT = 0.15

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
#: the passes: the view, what is seen (the flat light, the art with the painter held, the real model) and the light
NIGHT_CONFIGS = (("desk1", "flat", "night"), ("desk1", "art", "night"), ("desk1", "flat", "day"), ("phone", "flat", "night"), ("desk1", "real", "night"), ("phone", "real", "night"))


class NightPage:
    """The city opened with its frames held: `frame` runs one, takes its picture and reads it."""

    def __init__(self, b, port: int, cfg: str, kind: str, mode: str, shots: Path | None):
        css = {"flat": NIGHT_FLAT, "art": NIGHT_BARE, "real": NIGHT_REAL}[kind]
        self.ctx = B.new_context(b, cfg)
        init = NIGHT_INIT.replace('mode: "night"', f'mode: "{mode}"')
        self.ctx.add_init_script(init.replace("const REAL = false;", "const REAL = true;") if kind == "real" else init)
        self.reader = b.new_page()
        self.pg = self.ctx.new_page()
        self.pg.goto(f"http://127.0.0.1:{port}/index.html#/city")
        self.pg.add_style_tag(content=css)
        self.cdp = self.ctx.new_cdp_session(self.pg)
        self.cfg, self.shots, self.kind, self.rows, self.want = cfg, shots, kind, {}, None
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
        bare = r["bare"] if want[0] < 200 and r["bare"] > NIGHT_WHITE else 0
        # with the real model a bright pixel may be a lit window, a lamp or a room: the tint's holes are judged instead
        holes = self.pg.evaluate(NIGHT_HOLES.replace("HOLE_LIT", str(HOLE_LIT))) if self.kind == "real" and want[0] < 200 else {"wrong": 0, "seen": 0}
        if self.kind == "real":
            wrong = bare + holes["wrong"]
        else:
            wrong = r["day"] + (r["dark"] if self.kind == "flat" else bare)
        row = self.rows.setdefault(name, {"frames": 0, "wrong": 0, "day": 0.0, "dark": 0.0, "bare": 0.0, "worst": 0.0, "holes": 0, "bad_holes": 0})
        row["holes"] = max(row["holes"], holes["seen"])
        row["bad_holes"] = max(row["bad_holes"], holes["wrong"])
        row["frames"] += 1
        row["wrong"] += wrong > NIGHT_SHARE
        for k in ("day", "dark", "bare"):
            row[k] = max(row[k], r[k])
        if self.shots and wrong > max(NIGHT_SHARE, row["worst"]):
            (self.shots / f"{self.cfg}-{self.kind}-{name}.png").write_bytes(base64.b64decode(shot))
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
        # the hour moved on with the real time that ran: the next frame's "last hour" is the one shown now, not the last one read
        self.want = self.pg.evaluate("() => globalThis.__wbWorld.light().ambient.outside.map(Math.round)")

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


def night_turns(q: NightPage, held: bool = False) -> None:
    """The switch of the light, at rest and during a flight. With `held` the page is the real model's, opened by day: it turns to the night first, at a level where the facades show, the
    painter held through each switch to the night and released only once the light is the day's again. So no night facade is ever painted, the pictures shown are the day's, and no hole
    may be cut in their tint. It ends at night."""
    pg = q.pg
    far = 0.25 if q.cfg == "phone" else 0.5

    def turn(to: str, zoom: float, flight: bool) -> None:
        # a held night is left before the painter is released: a release at night would paint the night's facades
        if not (held and to == "day"):
            q.settle(zoom)
        if held and to == "night":
            pg.evaluate("() => __nf.stall()")

        def act(i):
            if flight and i == 0:
                pg.evaluate("() => __wbWorld.flyTo({ kind: 'building', id: __nf.model.plan.buildings[0].id })")
            if i == (6 if flight else 0):
                pg.evaluate("(m) => __nf.turn(m)", to)

        # at rest every frame of the light's change is read, to its end
        q.frames(f"turn-to-{to}{'-in-flight' if flight else ''}", 7 if flight else 80, act, most=120 if flight else 90)

    order = ("night", "day") if held else ("day", "night")
    for flight in (False, True):
        for to in order:
            turn(to, far if held else 0.5 if flight else 1, flight)
    if held:
        pg.evaluate("() => __nf.turn('night')")


def check_night(demo: Path, shots: Path | None = None) -> bool:
    ok = True
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wb-checks-") as tmp:
        copy = B.prepared_copy(demo, Path(tmp) / "demo")
        with B.serve(copy) as port, B.browser() as (_pw, b):
            for cfg, kind, mode in NIGHT_CONFIGS:
                # the real model's pass opens by day: a page that opens at night keeps the night's facades, and a switch back to the night shows them at once
                q = NightPage(b, port, cfg, kind, "day" if kind == "real" else mode, shots)
                if kind == "real":
                    night_turns(q, held=True)
                night_walk(q, cfg == "phone", kind != "flat")
                if kind == "flat" and mode == "night":
                    night_turns(q)
                for name, r in q.rows.items():
                    good = not r["wrong"]
                    ok = ok and good
                    detail = {"flat": f"worst share day-coloured {r['day']:.1%}, too dark {r['dark']:.1%}", "art": f"worst share day-coloured {r['day']:.1%}, bare {r['bare']:.1%}",
                              "real": f"worst share bare {r['bare']:.1%}, tint holes with no lit window {r['bad_holes']} (most holes in a frame {r['holes']})"}[kind]
                    label = {"flat": "flat", "art": "art, painter held", "real": "real model, painter held"}[kind]
                    print(f"night-flash ({cfg}, {mode}, {label}) {name}: {r['wrong']} of {r['frames']} frames wrong; {detail} -> {'pass' if good else 'FAIL'}", flush=True)
                q.ctx.close()
                q.reader.close()
    return ok


def mark_faults(pg, building: str) -> tuple[list[str], int]:
    """What is wrong with the mark of `building` as the page shows it, and how many corners were read."""
    r = pg.evaluate(MARK_READ)
    if [m["id"] for m in r["marks"]] != [building]:
        return [f"marked: {[m['id'] for m in r['marks']]}"], 0
    faults, seen = [], 0
    for c in r["marks"][0]["corners"]:
        if max(abs(v - r["gap"]) for v in c["off"]) > 0.51:
            faults.append(f"{c['at']} stands {c['off']} px out, an agent's {r['gap']}")
        if c["under"] == "name":
            faults.append(f"{c['at']} is under a name")
        if c["under"]:
            continue
        seen += 1
        for want, points in ((r["blue"], c["blue"]), (r["halo"], c["halo"])):
            for x, y in points:
                got = B.pixel(pg, x, y)
                # (within 12: a panel's shadow may fall on a corner)
                if max(abs(g - v) for g, v in zip(got, want)) > 12:
                    faults.append(f"{c['at']} shows {got} at {x:.1f},{y:.1f}, not {want}")
    return faults, seen


def mark_drag(pg, at: dict) -> tuple[list[str], int]:
    """Drag the world with the mouse on a marked building: what is wrong in the painted frames, and how many of them held the mark."""
    pg.mouse.move(at["x"], at["y"])
    pg.wait_for_timeout(400)
    pg.evaluate(MARK_RECORD)
    pg.mouse.down()
    for i in [*range(1, DRAG_MOVES + 1), *range(DRAG_MOVES - 1, -1, -1)]:
        pg.mouse.move(at["x"] + i * DRAG_STEP, at["y"])
    pg.mouse.up()
    rows = pg.evaluate("() => { globalThis.__wbMarkOn = false; return globalThis.__wbMarkRows; }")
    marked = [r for r in rows if r]
    off = [r["off"] for r in marked if r["off"] > 0.51]
    faults = [f"in a drag {len(off)} of {len(marked)} painted frames have the mark off its building, by up to {max(off):.1f} px"] if off else []
    if len({r["at"] for r in marked}) < 5:
        faults.append(f"the drag showed the marked building in {len({r['at'] for r in marked})} places only")
    return faults, len(marked)


def check_mark(demo: Path) -> bool:
    ok = True
    for cfg, bare in (("desk1", False), ("desk1", True), ("phone", False), ("phone", True)):
        with tempfile.TemporaryDirectory(prefix="wb-checks-") as tmp:
            copy = B.prepared_copy(demo, Path(tmp) / "demo")
            with B.serve(copy) as port, B.browser() as (_pw, b):
                ctx = B.new_context(b, cfg)
                ctx.add_init_script(MARK_INIT % ("true" if bare else "false"))
                pg = B.open_city(ctx, port)
                for night in (False, True):
                    pg.evaluate(MARK_LIGHT, night)
                    found = pg.evaluate(MARK_LEVEL, bare)
                    faults, seen, planted = [], 0, 0
                    for q in found["buildings"]:
                        if q["x"] is None:
                            continue
                        if cfg == "phone":
                            pg.evaluate("(id) => globalThis.__wbWorld.point(id)", q["id"])
                        else:
                            pg.mouse.move(q["x"], q["y"])
                        pg.wait_for_timeout(200)
                        wrong, read = mark_faults(pg, q["id"])
                        faults += [f"{q['id']}: {w}" for w in wrong]
                        seen += read
                        style = pg.add_style_tag(content=MARK_CLIPPED)
                        planted += len(mark_faults(pg, q["id"])[0]) if read else 0
                        style.evaluate("(e) => e.remove()")
                    dragged = ""
                    if cfg != "phone":   # a finger never points, so only a mouse carries a mark through a drag
                        hit = next((q for q in found["buildings"] if q["x"] is not None), None)
                        wrong, frames = mark_drag(pg, hit) if hit else (["no building to drag from"], 0)
                        faults += wrong
                        dragged = f", {frames} painted frames of a drag read"
                    good = not faults and seen >= 1 and planted >= 1
                    where = f"{cfg}, zoom {found['zoom']}, {'night' if night else 'day'}{', not ready' if bare else ''}"
                    print(f"bmark-outside ({where}): {seen} corners read, faults {json.dumps(faults)}, the planted clip gives {planted}{dragged} -> {'pass' if good else 'FAIL'}")
                    ok = ok and good
                ctx.close()
    return ok


# what the world shows of its first building after a figure's drawer closed and the arrow was pressed: the box's own scroll, and the building's place on the page against the
# camera's (a scrolled box draws everything that much away from where the camera says it is)
SCROLL_READ = r"""
() => {
  const w = globalThis.__wbWorld, c = w.control.camera, i = c.insets, view = w.el.getBoundingClientRect();
  const id = w.focus(), f = globalThis.__wbPlan.buildings.find((b) => b.id === id);
  const q = [...document.querySelectorAll(".wb-scr-02-bld")].find((n) => n.getAttribute("data-project") === id).getBoundingClientRect();
  const x = (f.x + f.w / 2 - c.x) * c.zoom + c.viewW / 2, foot = (f.y + f.h - c.y) * c.zoom + c.viewH / 2;
  return { id, scroll: [w.el.scrollTop, w.el.scrollLeft], off: [q.x - view.x + q.width / 2 - x, q.bottom - view.y - foot], centred: x - (i.left + c.viewW - i.right) / 2 };
}
"""
SCROLL_REST = "() => { const w = globalThis.__wbWorld; return !w.control.camera.animating && w.flyingTo() === undefined; }"
# after a press of Tab: whether the focus is in the world's list, the boxes round the world that are scrolled, and whether the focused row is what is drawn at its middle
TAB_READ = r"""
() => {
  const a = document.activeElement, twin = document.querySelector(".wb-scr-02-twin"), scrolled = [];
  for (let e = globalThis.__wbWorld.el; e; e = e.parentElement) if (e.scrollTop || e.scrollLeft) scrolled.push([e.className, e.scrollTop, e.scrollLeft]);
  const q = a.getBoundingClientRect(), hit = document.elementFromPoint(q.x + q.width / 2, q.y + q.height / 2);
  return { inList: twin.contains(a), row: a.textContent, scrolled, seen: Boolean(hit) && a.contains(hit) };
}
"""


def tab_through_list(demo: Path, config: str, width: int, height: int) -> bool:
    """Real presses of Tab through the world's list inside a building, on a screen shorter than the list: no box round the world is scrolled and every focused row is in view."""
    with city_page(demo, config, KEEP_PLAN) as pg:
        pg.set_viewport_size({"width": width, "height": height})
        project = pg.evaluate("() => globalThis.__wbPlan.buildings[0].id")
        pg.evaluate("(h) => { location.hash = h; }", f"#/p/{project}")
        pg.wait_for_timeout(300)
        pg.wait_for_function(SCROLL_REST, timeout=15000)
        pg.wait_for_timeout(900)
        rows, faults = 0, []
        for _ in range(120):
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(40)
            at = pg.evaluate(TAB_READ)
            if at["inList"]:
                rows += 1
                if at["scrolled"] or not at["seen"]:
                    faults.append(at)
            elif rows:
                break
        ok = rows > 3 and not faults
        print(f"world-scroll (Tab through the list, {width}x{height}): {rows} rows, faults {json.dumps(faults[:3])} ({len(faults)}) -> {'pass' if ok else 'FAIL'}", flush=True)
        return ok


def check_scroll(demo: Path) -> bool:
    """A figure pressed, its drawer closed by its button, the next project by the arrow: the world's box is never scrolled and the building is where the camera says."""
    ok = True
    with city_page(demo, "desk1", KEEP_PLAN) as pg:
        def rest() -> None:
            pg.wait_for_function(SCROLL_REST, timeout=15000)
            pg.wait_for_timeout(900)

        projects = pg.evaluate("() => globalThis.__wbPlan.buildings.map((b) => b.id)")
        for project in projects:
            pg.evaluate("(h) => { location.hash = h; }", f"#/p/{project}")
            pg.wait_for_timeout(300)
            rest()
            at = pg.evaluate("""() => { const v = globalThis.__wbWorld.el.getBoundingClientRect();
              for (const n of document.querySelectorAll(".wb-scr-02-world [data-agent]")) { const q = n.getBoundingClientRect(), x = q.x + q.width / 2, y = q.y + q.height / 2;
                if (q.width && q.top > v.top && q.bottom < v.bottom && n.contains(document.elementFromPoint(x, y))) return { x, y }; }
              return null; }""")
            if at is None:
                continue
            pg.mouse.click(at["x"], at["y"])
            pg.wait_for_timeout(600)
            rest()
            pg.locator("button[aria-label=Close]:visible").first.click()
            pg.wait_for_timeout(600)
            rest()
            closed = pg.evaluate(SCROLL_READ)
            pg.locator("button[title='Go to the next project']:visible").first.click()
            pg.wait_for_timeout(300)
            rest()
            after = pg.evaluate(SCROLL_READ)
            faults = [f"{when}: {r}" for when, r in (("closed", closed), ("arrow", after)) if r["scroll"] != [0, 0] or max(abs(v) for v in r["off"]) > 1 or (when == "arrow" and abs(r["centred"]) > 2)]
            print(f"world-scroll ({project}, then {after['id']}): faults {json.dumps(faults)} -> {'pass' if not faults else 'FAIL'}", flush=True)
            ok = ok and not faults
    for config, width, height in (("desk1", 1024, 640), ("phone", 760, 390)):
        ok = tab_through_list(demo, config, width, height) and ok
    return ok


# a page clock the check can put forward (the watcher's 30 s safety reload reads `Date.now()`), and the world's last model, kept
BLINK_INIT = r"""
(() => {
  const D = Date, now = D.now.bind(D), noon = D.UTC(2026, 0, 5, 12) - now();   // a plain day at noon: no dusk turns the lights in the run
  globalThis.__wbLater = 0;
  globalThis.Date = class extends D { constructor(...a) { if (a.length) super(...a); else super(now() + noon + globalThis.__wbLater); } static now() { return now() + noon + globalThis.__wbLater; } };
  let world = null;
  globalThis.__wbSets = 0;
  Object.defineProperty(globalThis, "__wbWorld", { configurable: true, get: () => world, set: (w) => {
    world = w;
    if (!w) return;
    const set = w.set.bind(w);
    w.set = (model) => { globalThis.__wbSets += 1; w.lastModel = model; return set(model); };
  } });
})();
"""
# every frame from now on: whether the focused building's facade is on the page
BLINK_RECORD = r"""
(id) => {
  const box = () => [...document.querySelectorAll(".wb-scr-02-bld")].find((n) => n.getAttribute("data-project") === id);
  globalThis.__wbFrames = { read: 0, shown: 0 };
  const read = () => { const f = globalThis.__wbFrames; f.read += 1; if (!box().querySelector(".wb-scr-02-facade").hidden) f.shown += 1; requestAnimationFrame(read); };
  requestAnimationFrame(read);
}
"""
# the same interior under another key: what any answer of the project that changed does
BLINK_CHANGE = r"""
(id) => {
  const w = globalThis.__wbWorld, m = w.lastModel, e = m.interiors[id];
  w.set({ ...m, interiors: { ...m.interiors, [id]: { ...e, key: `${e.key}+changed` } } });
}
"""


def check_blink(demo: Path) -> bool:
    """Inside a building at rest, the page's clock put past the safety reload twice and then an answer that changed: no frame shows the building's outside."""
    with city_page(demo, "desk1", BLINK_INIT) as pg:
        project = pg.evaluate("() => globalThis.__wbWorld.lastModel.plan.buildings[0].id")
        pg.evaluate("(h) => { location.hash = h; }", f"#/p/{project}")
        pg.wait_for_function("(id) => { const n = [...document.querySelectorAll('.wb-scr-02-bld')].find((b) => b.getAttribute('data-project') === id); return n && n.querySelector('.wb-scr-02-facade').hidden; }",
                             arg=project, timeout=15000)
        pg.wait_for_timeout(1500)
        pg.evaluate(BLINK_RECORD, project)
        sets = pg.evaluate("globalThis.__wbSets")
        pg.evaluate("globalThis.__wbLater += 31000")               # the same day: only the clock's `now` moved
        pg.wait_for_timeout(4000)
        quiet = pg.evaluate("globalThis.__wbSets") - sets
        pg.evaluate("globalThis.__wbLater += 353 * 86400000")      # 24 December: the reload's clock brings another dress, so the world is set, and it shows the reload ran
        pg.wait_for_timeout(5000)
        dressed = pg.evaluate("globalThis.__wbSets") - sets - quiet
        after_reloads = pg.evaluate("globalThis.__wbFrames.shown")
        pg.evaluate(BLINK_CHANGE, project)
        pg.wait_for_timeout(1000)
        frames = pg.evaluate("globalThis.__wbFrames")
    ok = frames["shown"] == 0 and frames["read"] > 60 and quiet == 0 and dressed > 0
    print(f"no-blink ({project}): {frames['read']} frames read, {after_reloads} with the outside after two safety reloads (the world set {quiet} times on the same day, {dressed} with another dress), "
          f"{frames['shown'] - after_reloads} after an answer changed -> {'pass' if ok else 'FAIL'}", flush=True)
    return ok


# a figure whose picture changes every 120 ms, as a typing one does, and that the idle life leaves where it is (a read gives `wander` back, so it is held); null until it
# rests at its own place, else the point of the screen where it is what the mouse hits
PRESS_TARGET = r"""
([project, id]) => {
  const stage = globalThis.__wbWorld.interiorOf(project).stage, actor = stage.actors.get(id);
  actor.pose = "type"; Object.defineProperty(actor, "wander", { configurable: true, get: () => false, set: () => {} });
  if (actor.walk || actor.at.x !== actor.castAt.x || actor.at.y !== actor.castAt.y) return null;
  const el = actor.figure.el, q = el.getBoundingClientRect();
  for (const fy of [0.5, 0.35, 0.65]) { const x = q.x + q.width / 2, y = q.y + q.height * fy; if (el.contains(document.elementFromPoint(x, y))) return { x, y }; }
  return null;
}
"""
PRESS_MS, PRESS_TRIES = 100, 6


def check_press(demo: Path) -> bool:
    """A press of 100 ms on the owl and on an agent while their pictures change opens the drawer every time (a picture taken out of the page under the pointer gets no click)."""
    ok = True
    for kind in ("owl", "agent"):                      # a page each: a drawer opened on one figure leaves the camera on it
        with city_page(demo, "desk1", KEEP_PLAN) as pg:
            project = pg.evaluate("() => globalThis.__wbPlan.buildings[0].id")

            def rest() -> None:
                pg.evaluate("(h) => { location.hash = h; }", f"#/p/{project}")
                pg.wait_for_timeout(400)
                pg.wait_for_function(SCROLL_REST, timeout=15000)
                pg.wait_for_timeout(500)

            rest()
            ids = pg.evaluate("([p, k]) => [...globalThis.__wbWorld.interiorOf(p).stage.actors.values()].filter((a) => a.kind === k).map((a) => a.id)", [project, kind])
            who = next((i for i in ids if pg.evaluate(PRESS_TARGET, [project, i])), None)
            opened = tried = 0
            for turn in range(PRESS_TRIES):
                rest()
                if not who:
                    break
                at = pg.wait_for_function(PRESS_TARGET, arg=[project, who], timeout=20000).json_value()
                tried += 1
                pg.mouse.move(at["x"], at["y"])
                pg.wait_for_timeout(200 + 31 * turn)      # the press falls at another moment of the beat each time
                pg.mouse.down()
                pg.wait_for_timeout(PRESS_MS)
                pg.mouse.up()
                pg.wait_for_timeout(500)
                opened += "/agent/" in pg.evaluate("location.hash")
            good = tried == PRESS_TRIES and opened == tried
            print(f"press ({who}): {opened} of {tried} presses of {PRESS_MS} ms opened the drawer -> {'pass' if good else 'FAIL'}", flush=True)
            ok = ok and good
    return ok


CHECKS = {"half-tile": check_half, "bitmap-upload": check_upload, "no-outside": check_outside, "night-flash": check_night, "bmark-outside": check_mark, "world-scroll": check_scroll, "no-blink": check_blink, "figure-press": check_press}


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
