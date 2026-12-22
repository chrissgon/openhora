#!/usr/bin/env python3
"""Pixel checks of the world's tile paths (CITY-LOOK CL-P1), run in the browser the measure harness uses.

  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check half-tile
  python3 scripts/paint_measure/checks.py --demo <built demo folder> --check bitmap-upload

  half-tile        a 1/2 tile made on the main thread from its four 1:1 children (`drawImage` of each into a quarter, as Z6 does) is within a colour difference
                   (CIE76 delta E) of 6 of the Worker's `halve()` picture, on every 8 by 8 block of the tile.
  bitmap-upload    a ground tile the world uploaded is not blank and equals its job's pixels, by each path: the bitmap path (`createImageBitmap` then
                   `transferFromImageBitmap`) and, with `createImageBitmap` removed from the page, the strips of `putImageData`.

Exit code 0 when the check passes, 1 when it fails, 2 on a usage error. The pinned Playwright is run through `uv`; the demo is copied and the world file
given the harness's one-line hook (never the repository)."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser as B  # noqa: E402

DELTA_E_MAX = 6.0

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


def run_page(demo: Path, script: str, strip_bitmaps: bool):
    """Open the city in a fresh context, run `script` in the page and return its result."""
    with tempfile.TemporaryDirectory(prefix="wb-checks-") as tmp:
        copy = B.prepared_copy(demo, Path(tmp) / "demo")
        with B.serve(copy) as port, B.browser() as (_pw, b):
            ctx = B.new_context(b, "desk1")
            if strip_bitmaps:
                ctx.add_init_script("delete globalThis.createImageBitmap;")
            pg = B.open_city(ctx, port)
            pg.wait_for_function("() => globalThis.__wbWorld.stats().keptTiles > 0", timeout=20000)
            out = pg.evaluate(script)
            ctx.close()
            return out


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", required=True, type=Path, help="the built demo folder (the one holding index.html and js/)")
    ap.add_argument("--check", required=True, choices=["half-tile", "bitmap-upload"])
    args = ap.parse_args(argv)
    if not (args.demo / "index.html").is_file():
        print(f"checks.py: {args.demo} holds no index.html", file=sys.stderr)
        return 2
    B.ensure_playwright()
    try:
        ok = check_half(args.demo) if args.check == "half-tile" else check_upload(args.demo)
    except B.AnchorError as e:
        print(f"checks.py: {e}", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
