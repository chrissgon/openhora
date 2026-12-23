#!/usr/bin/env python3
"""Checks of the world's picture (CITY-LOOK CL-P1 and CL4), run in the browser the measure harness uses.

  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check half-tile
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check bitmap-upload
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check no-outside

  half-tile        a 1/2 tile made on the main thread from its four 1:1 children (`drawImage` of each into a quarter, as Z6 does) is within a colour difference
                   (CIE76 delta E) of 6 of the Worker's `halve()` picture, on every 8 by 8 block of the tile.
  bitmap-upload    a ground tile the world uploaded is not blank and equals its job's pixels, by each path: the bitmap path (`createImageBitmap` then
                   `transferFromImageBitmap`) and, with `createImageBitmap` removed from the page, the strips of `putImageData`.
  no-outside       on a desk of 1440x900 and a phone of 375x760, at 9 pans of the overview: the world's bounds are the plan's extent and the view's rect is inside
                   them, and with the page's ground colour set to magenta no pixel of the world is magenta. The same count with the world hidden must find them.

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


CHECKS = {"half-tile": check_half, "bitmap-upload": check_upload, "no-outside": check_outside}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", required=True, type=Path, help="the built demo folder (the one holding index.html and js/)")
    ap.add_argument("--check", required=True, choices=list(CHECKS))
    args = ap.parse_args(argv)
    if not (args.demo / "index.html").is_file():
        print(f"checks.py: {args.demo} holds no index.html", file=sys.stderr)
        return 2
    B.ensure_playwright()
    try:
        ok = CHECKS[args.check](args.demo)
    except B.AnchorError as e:
        print(f"checks.py: {e}", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
