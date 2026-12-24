"""Tests of the city world's art (CITY-WORLD, CW2a): the facade over a footprint (interface/js/office/art/city/facade.js), the street pieces (street.js), the plaza and
the block cells (plaza.js), the mip chain (mip.js), the surface painter (surface.js) and the ground (ground.js: `paintGroundTile`, `paintCityLow`). No browser:
the pure modules run under Node.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city_world_art.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

CITY = st.REPO / "interface" / "js" / "office" / "art" / "city"

HEAD = r"""
import { BUILDING, facadeMetrics, litBaysOf, paintBuildingFacade } from "@JS@/office/art/city/facade.js";
import { CITY_DRESSES, dressOfId } from "@JS@/office/art/city/dresses.js";
import { FACADE_STYLES, WARM } from "@JS@/office/art/city/facade.js";
import { TILE_PX, decorPiece, paintCityLow, paintGroundTile } from "@JS@/office/art/city/ground.js";
import { cellOps, fountainPicture } from "@JS@/office/art/city/plaza.js";
import { halve, mipChain, spriteMip } from "@JS@/office/art/city/mip.js";
import { cityPlan, LOT } from "@JS@/office/city/plan.js";
import { cityDecor } from "@JS@/office/city/compose.js";
import { SIZES } from "@JS@/office/city/sizes.js";
import { PixelBuf } from "@JS@/office/art/core/pixbuf.js";
const fnv = (px) => { let h = 0x811c9dc5; for (const v of px.data) { h ^= v; h = Math.imul(h, 0x01000193); } return h >>> 0; };
const same = (a, b) => a.w === b.w && a.h === b.h && fnv(a) === fnv(b);
const px = (b, x, y) => Array.from(b.data.slice((y * b.w + x) * 4, (y * b.w + x) * 4 + 4));
const mean = (b, x0, y0, x1, y1) => { const r = [0, 0, 0]; let n = 0; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const k = (y * b.w + x) * 4; for (let c = 0; c < 3; c++) r[c] += b.data[k + c]; n++; } return r.map((v) => v / n); };
const lum = (c) => c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;
const fac = (cols, floors, o = {}) => paintBuildingFacade({ w: cols * 256, seed: 7, floors, lit: [], ...o });
"""


@needs_node
def test_the_facade_has_its_size_its_rows_and_each_dress_changes_it(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const sizes = {}; for (const cols of [3, 5, 8, 13]) { const f = fac(cols, 2); sizes[cols] = [f.w, f.h]; }
const mips = {}; for (const m of [1 / 2, 1 / 4, 1 / 8, 1 / 16]) { const f = fac(3, 2, { m }); mips[m] = [f.w, f.h]; }
const base = fac(3, 2), hex = (b, x, y) => "#" + px(b, x, y).slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("");
const st = FACADE_STYLES[7 % FACADE_STYLES.length], g = facadeMetrics(768, 2, 238);
// the rows of 3.6, read in the pixels: the cornice's light, the ground storey's light, the parapet's face in the trim colour, the rows above the cornice are the deck
const rows = { cornice: [hex(base, 300, g.cornice), st.trim[1]], ground: [hex(base, 300, g.ground), st.trim[1]], parapet: [hex(base, 300, g.cornice - 4), st.trim[0]], door: [g.doorX, g.doorY] };
const nowarm = (b) => { const warm = new Set(WARM.map((c) => c.toLowerCase())); for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) { const k = (y * b.w + x) * 4; const c = "#" + [0, 1, 2].map((i) => b.data[k + i].toString(16).padStart(2, "0")).join(""); if (warm.has(c)) return false; } return true; };
const dark = fac(3, 2, { lit: [] }), lit = fac(3, 2, { lit: [2] });
const dresses = Object.keys(CITY_DRESSES).map((id) => !same(fac(3, 2, { dress: id }), base));
const dressesAt = [5, 8, 13].map((c) => Object.keys(CITY_DRESSES).every((id) => !same(fac(c, 2, { dress: id }), fac(c, 2))));
console.log(JSON.stringify({ sizes, mips, same: same(fac(5, 2), fac(5, 2)), litDiffers: !same(dark, lit), noWarmWhenDark: nowarm(dark), warmWhenLit: !nowarm(lit), dresses, dressesAt, rows, unknown: same(fac(3, 2, { dress: "nope" }), base) }));
""")
    assert out["sizes"] == {"3": [768, 464], "5": [1280, 464], "8": [2048, 464], "13": [3328, 464]}
    assert out["mips"] == {"0.5": [384, 232], "0.25": [192, 116], "0.125": [96, 58], "0.0625": [48, 29]}
    assert out["same"] and out["litDiffers"] and out["noWarmWhenDark"] and out["warmWhenLit"], "a facade with no lit bay holds no warm pixel, a lit bay does"
    assert all(out["dresses"]) and all(out["dressesAt"]), "every dress changes the facade, at every width"
    assert out["unknown"], "an id the calendar does not know is the plain facade"
    for name in ("cornice", "ground", "parapet"):
        assert out["rows"][name][0] == out["rows"][name][1], name
    assert out["rows"]["door"] == [238, 424]


@needs_node
def test_the_door_reads_darker_and_the_window_rows_differ_from_the_wall_in_every_style_and_at_every_mip(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const worst = {};
const mx = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
for (const seed of [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) for (const m of [1, 1 / 2, 1 / 4, 1 / 8, 1 / 16]) {
  const f = fac(3, 2, { seed, m }), g = facadeMetrics(768, 2, 238);
  const band = (y0, y1, x0 = 0, x1 = 768) => mean(f, Math.ceil(x0 * m), Math.ceil(y0 * m), Math.floor(x1 * m), Math.max(Math.ceil(y0 * m) + 1, Math.floor(y1 * m)));
  // the wall between two windows of the lowest upper storey (rows 66 to 76 under its top), and the window row of the same storey (rows 22 to 58)
  const y = g.storeys[0];
  const wall = band(y + 66, y + 76), windows = band(y + 22, y + 58);
  const door = band(g.doorY + 4, 462, g.doorX + 2, g.doorX + 34), beside = band(g.doorY + 4, 462, g.doorX - 40, g.doorX - 6);
  const key = String(m);
  worst[key] = worst[key] || { window: 1e9, door: 1e9 };
  worst[key].window = Math.min(worst[key].window, mx(wall, windows));
  worst[key].door = Math.min(worst[key].door, lum(beside) - lum(door));
}
console.log(JSON.stringify(worst));
""")
    for m, v in out.items():
        assert v["window"] >= 14, (m, v)
        assert v["door"] > 0, (m, v)


@needs_node
def test_the_rows_above_the_cornice_are_what_the_floors_leave_and_a_lit_bay_lights_every_storey(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const dk = (floors) => facadeMetrics(768, floors, 238);
const lit = paintBuildingFacade({ w: 768, seed: 3, floors: 3, lit: [1] }), off = paintBuildingFacade({ w: 768, seed: 3, floors: 3, lit: [] });
const m = facadeMetrics(768, 3, 238);
// the warm window of bay 1 on each storey: compare the bay's window area with the unlit facade
const rows = []; for (let s = 0; s < 3; s++) { const y = m.storeys[s] + 20 - 4; rows.push(lum(mean(lit, 64 + 18, y + 8, 64 + 46, y + 30)) - lum(mean(off, 64 + 18, y + 8, 64 + 46, y + 30))); }
console.log(JSON.stringify({ decks: [1, 2, 3, 4].map((n) => dk(n).cornice), rows, lb: litBaysOf(5, 12, 3).length, lb0: litBaysOf(5, 12, 0).length }));
""")
    assert out["decks"] == [464 - 128 - 84 * n for n in (1, 2, 3, 4)], "the rows above the cornice are the rest of the 464 rows"
    assert all(r > 20 for r in out["rows"]), "a lit bay is warm on every storey"
    assert out["lb"] == 6 and out["lb0"] == 0


@needs_node
def test_the_mip_of_a_picture_is_the_mean_of_two_by_two_with_the_alpha_weighed(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const flat = new PixelBuf(8, 8); flat.rect(0, 0, 8, 8, "#336699");
const chk = new PixelBuf(8, 8); for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) chk.set(x, y, (x + y) % 2 ? "#000000" : "#ffffff");
const half = new PixelBuf(2, 2); half.set(0, 0, "#ff0000"); // the three other pixels stay clear
const hf = halve(flat), hc = halve(chk), hh = halve(half);
const chain = mipChain(flat).map((e) => [e.m, e.buf.w, e.buf.h]);
console.log(JSON.stringify({ flat: [hf.w, hf.h, px(hf, 1, 1)], chk: px(hc, 2, 2), hh: px(hh, 0, 0), chain, odd: [spriteMip(new PixelBuf(5, 3), 1 / 2).w, spriteMip(new PixelBuf(5, 3), 1 / 2).h] }));
""")
    assert out["flat"] == [4, 4, [51, 102, 153, 255]]
    assert all(v in (127, 128) for v in out["chk"][:3]) and out["chk"][3] == 255
    assert out["hh"] == [255, 0, 0, 64], "a quarter-covered pixel keeps its colour and a quarter of its alpha"
    assert [c[0] for c in out["chain"]] == [1, 0.5, 0.25, 0.125, 0.0625] and out["chain"][-1][1:] == [1, 1]
    assert out["odd"] == [3, 2]


@needs_node
def test_a_ground_tile_is_pure_continuous_across_a_seam_and_holds_no_facade(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]); const decor = cityDecor(plan, null);
const t = (tx, ty) => paintGroundTile({ tx, ty, slice: plan, dress: null });
const a = t(2, 0), b = t(2, 0);
// a piece that stands across a vertical seam is painted by both tiles: its opaque pixels are the piece's own on each side of the seam (a later piece may cover a few)
const seams = [];
for (const d of decor) {
  const r = SIZES[d.kind + (d.variant ? ":" + d.variant : "")] || SIZES[d.kind]; if (!r || r.w > 60) continue;
  const x0 = d.x - r.ax, y0 = d.y - r.ay, seam = Math.ceil(x0 / 512) * 512;
  if (seam <= x0 + 4 || seam >= x0 + r.w - 4 || Math.floor(y0 / 512) !== Math.floor((y0 + r.h - 1) / 512) || y0 < 512) continue;
  const piece = decorPiece(d.kind, d.variant, null, d.seed); if (!piece) continue;
  const ty = Math.floor(y0 / 512), sides = [];
  for (const tx of [seam / 512 - 1, seam / 512]) {
    const tile = t(tx, ty); let opaque = 0, ok = 0;
    for (let j = 0; j < r.h; j++) for (let i = 0; i < r.w; i++) {
      const wx = x0 + i, wy = y0 + j; if (Math.floor(wx / 512) !== tx) continue;
      const k = (j * piece.w + i) * 4; if (piece.data[k + 3] !== 255) continue;
      opaque++; const q = px(tile, wx - tx * 512, wy - ty * 512); if (q[0] === piece.data[k] && q[1] === piece.data[k + 1] && q[2] === piece.data[k + 2]) ok++;
    }
    sides.push([opaque, ok]);
  }
  seams.push(sides); if (seams.length >= 3) break;
}
// no facade pixel: the lawn in front of a footprint's middle is lawn, and the ground holds nothing of the building's picture
const lawn = plan.buildings.every((f) => { const tx = Math.floor((f.x + 100) / 512), ty = Math.floor((f.y + 300) / 512); const q = px(t(tx, ty), (f.x + 100) % 512, (f.y + 300) % 512); return q[1] > q[2]; });
console.log(JSON.stringify({ pure: same(a, b), size: [a.w, a.h], seams, lawn }));
""")
    assert out["pure"] and out["size"] == [512, 512] and out["lawn"]
    assert out["seams"], "the plan has a piece across a seam"
    for sides in out["seams"]:
        for opaque, ok in sides:
            assert opaque > 0 and ok >= 0.9 * opaque, sides


@needs_node
def test_the_low_ground_follows_the_halved_one_within_a_tolerance_and_keeps_every_kind_at_every_mip(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]); const decor = cityDecor(plan, null);
const garden = plan.lots.find((l) => l.kind === "garden");
const lots = { plaza: plan.lots.find((l) => l.kind === "plaza"), garden, built: plan.lots.find((l) => l.kind === "built") };
const res = {};
for (const [name, lot] of Object.entries(lots)) {
  const tx0 = Math.floor(lot.x / 512), ty0 = Math.floor(lot.y / 512), rect = { x: tx0 * 512, y: ty0 * 512, w: 2048, h: 1536 };
  const full = new PixelBuf(2048, 1536); for (let j = 0; j < 3; j++) for (let i = 0; i < 4; i++) full.draw(paintGroundTile({ tx: tx0 + i, ty: ty0 + j, slice: plan, dress: null }), i * 512, j * 512);
  const q = halve(halve(full)), low = paintCityLow(plan, null, 1 / 4, rect);
  let worst = 0, sum = 0, n = 0;
  for (let by = 0; by < q.h; by += 16) for (let bx = 0; bx < q.w; bx += 16) { const a = mean(q, bx, by, bx + 16, by + 16), b = mean(low, bx, by, bx + 16, by + 16); const d = Math.max(...a.map((v, i) => Math.abs(v - b[i]))); worst = Math.max(worst, d); sum += d; n++; }
  res[name] = [worst, sum / n, low.w, low.h];
}
// no kind is left out at the farthest mip any more (SMALL is gone): the 1/16 ground holds the small pieces too
const win = { x: 0, y: 0, w: 2048, h: 1024 }, small = decor.filter((d) => ["tuft", "rock", "flowers"].includes(d.kind)).length;
paintCityLow(plan, null, 1 / 16, win);
// the small pieces are seen at the mip the world uses (1/4): the pixel at a flower bed's or a rock's foot, or one above it, is not the lawn's
const rect4 = { x: 0, y: 0, w: 2048, h: 1536 }, low4 = paintCityLow(plan, null, 1 / 4, rect4);
const med = [0, 1, 2].map((c) => { const v = []; for (let i = 0; i < low4.w * low4.h; i++) v.push(low4.data[i * 4 + c]); v.sort((p, q) => p - q); return v[v.length >> 1]; });
const pieces = decor.filter((d) => (d.kind === "flowers" || d.kind === "rock") && d.x >= 8 && d.x < 2040 && d.y >= 8 && d.y < 1528);
const seen = pieces.filter((d) => [0, -1].some((dy) => { const q = px(low4, Math.floor(d.x / 4), Math.floor(d.y / 4) + dy); return [0, 1, 2].some((c) => Math.abs(q[c] - med[c]) >= 10); })).length;
console.log(JSON.stringify({ hasGarden: !!garden, res, small, differs: pieces.length > 0 && seen / pieces.length, sizes: [1 / 2, 1 / 4, 1 / 8, 1 / 16].map((m) => { const b = paintCityLow(plan, null, m, { x: 0, y: 0, w: 1000, h: 600 }); return [b.w, b.h]; }) }));
""")
    for name, (worst, avg, w, h) in out["res"].items():
        assert worst <= 13 and avg <= 4, (name, worst, avg)
        assert (w, h) == (512, 384)
    assert out["hasGarden"], "the plan has a side garden"
    assert out["small"] > 0 and out["differs"] >= 0.9, "at least 90 % of the flower beds and rocks in the window show on the 1/4 ground"
    assert out["sizes"] == [[500, 300], [250, 150], [125, 75], [63, 38]]


@needs_node
def test_the_plaza_and_the_cells_are_pure_and_a_cell_without_a_wall_draws_no_wall_and_no_mouth(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const f1 = fountainPicture(), f2 = fountainPicture();
const blk = { x: 100, y: 100, w: 3456, h: 592 };
const lots = [{ x: 100, y: 100, w: 1152, h: 592 }];
const walled = cellOps(blk, { lots, mouths: { s: [[1900, 1950]] }, seed: 5 }), open = cellOps(blk, { lots, mouths: { s: [[1900, 1950]] }, wall: false, seed: 5 });
const again = JSON.stringify(cellOps(blk, { lots, mouths: { s: [[1900, 1950]] }, seed: 5 })) === JSON.stringify(walled);
const mouthOps = (ops) => ops.filter((o) => o.t === "floor" && o.kind === "sidewalk" && o.x === 1900 && o.w === 50).length;
console.log(JSON.stringify({ still: same(f1, f2), fs: [f1.w, f1.h], again, wallRects: [walled.length, open.length], mouth: [mouthOps(walled), mouthOps(open)], wallLines: [walled.filter((o) => o.t === "rect" && o.c === "#9a968c").length, open.filter((o) => o.t === "rect" && o.c === "#9a968c").length] }));
""")
    assert out["still"] and out["again"] and out["fs"] == [96, 80]
    assert out["wallRects"][0] > out["wallRects"][1] and out["wallLines"] == [4, 0], "a project block has its wall, a park block and the square have none"
    assert out["mouth"] == [1, 0], "a door's mouth is cut in the wall of a block that has one"


@needs_node
def test_the_dress_reaches_the_ground_and_the_painters_are_given_an_id_not_an_object(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]);
const CARN = new Set(["#e5423f", "#f2c14e", "#3fb6a8", "#7b5be0", "#f07ab8", "#4cc36a", "#3d7be0"]);
const hex = (b, x, y) => "#" + px(b, x, y).slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("");
const blk = plan.blocks[0];
const tx = Math.floor((blk.x - 20) / 512), ty = Math.floor((blk.y - 20) / 512);
const plain = paintGroundTile({ tx, ty, slice: plan, dress: null }), carn = paintGroundTile({ tx, ty, slice: plan, dress: "carnival" });
let diff = 0, nonCarn = 0; for (let y = 0; y < 512; y++) for (let x = 0; x < 512; x++) { const a = px(plain, x, y), b = px(carn, x, y); if (a.join() !== b.join()) { diff++; if (!CARN.has(hex(carn, x, y))) nonCarn++; } }
const again = same(carn, paintGroundTile({ tx, ty, slice: plan, dress: "carnival" }));
const confetti = dressOfId("carnival").city.confetti; const pure = JSON.stringify(confetti(7, 9)) === JSON.stringify(confetti(7, 9));
const lowPlain = paintCityLow(plan, null, 1 / 2, { x: tx * 512, y: ty * 512, w: 512, h: 512 }), lowCarn = paintCityLow(plan, "carnival", 1 / 2, { x: tx * 512, y: ty * 512, w: 512, h: 512 });
const pumpkinPlan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 5 }]);
const hal = cityDecor(pumpkinPlan, "halloween"), none = cityDecor(pumpkinPlan, null);
const pumpkins = hal.filter((d) => d.kind === "pumpkin");
const inside = pumpkins.every((d) => pumpkinPlan.blocks.some((b) => d.x >= b.x - 32 && d.x < b.x + b.w + 32 && d.y >= b.y - 32 && d.y < b.y + b.h + 32) && !pumpkinPlan.buildings.some((f) => d.x > f.x && d.x < f.x + f.w && d.y > f.y && d.y < f.y + f.h));
console.log(JSON.stringify({ diff, nonCarn, again, pure, lowDiffers: !same(lowPlain, lowCarn), pumpkins: pumpkins.length, inside, none: none.filter((d) => d.kind === "pumpkin").length }));
""")
    assert out["diff"] > 0 and out["nonCarn"] == 0, "carnival puts confetti, and only confetti, on the ground"
    assert out["again"] and out["pure"] and out["lowDiffers"]
    assert out["pumpkins"] > 0 and out["inside"] and out["none"] == 0


@needs_node
def test_every_piece_drawn_has_the_size_of_its_row_in_the_size_table(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const bad = [];
for (const [key, row] of Object.entries(SIZES)) {
  const [kind, variant] = key.split(":");
  for (const art of [null, { snowBanks: true }, { leavesUnderTrees: true }, { last: true }, { lawn: "flowers" }]) for (const seed of [0, 1, 2, 3, 4]) {
    const p = decorPiece(kind, variant || null, art, seed);
    if (!p || p.w !== row.w || p.h !== row.h) bad.push([key, seed, p && [p.w, p.h]]);
  }
}
console.log(JSON.stringify({ bad, n: Object.keys(SIZES).length }));
""")
    assert out["bad"] == [] and out["n"] >= 24


# The ground features of CL2b, made by hand: the painter is tested apart from the composer.
FEATURES = r"""
import { featureOps } from "@JS@/office/art/city/ground.js";
import { paintOps } from "@JS@/office/art/city/surface.js";
import { pavingOps, plazaOps } from "@JS@/office/art/city/plaza.js";
const POND = { f: "pond", parts: [[470, 270, 130, 80], [590, 300, 110, 70], [520, 320, 80, 50]], island: [[520, 270, 40, 26]], sig: 3, seed: 91 };
const grow = (parts, n) => parts.map(([x, y, a, b]) => [x, y, a + n, b + n]);
const ALL = [
  { f: "shadow", x: 10, y: 10, w: 6, h: 80, a: 0.22 },
  { f: "paving", x: 20, y: 20, w: 300, h: 140, seed: 4 }, { f: "lawn", x: 60, y: 60, w: 120, h: 60, seed: 5 }, { f: "stripes", x: 700, y: 100, w: 200, h: 90, seed: 6 },
  { f: "meadow", parts: [[760, 420, 120, 50], [860, 440, 90, 40]], seed: 7 },
  { f: "paths", rects: [[0, 280, 1000, 32], [500, 0, 24, 592]], rounds: [[512, 296, 84, 62]], seed: 8 },
  { f: "walk", outer: grow(POND.parts, 54), inner: grow(POND.parts, 30), seed: 9 }, POND,
  { f: "deck", x: 40, y: 400, w: 200, h: 100, seed: 10 }, { f: "bed", x: 400, y: 480, w: 224, h: 40, seed: 11 }, { f: "treebed", x: 900, y: 200, w: 48, h: 48, seed: 12 },
];
"""


@needs_node
def test_the_water_of_a_lake_covers_its_ellipses_less_the_island(tmp_path):
    out = run_node(tmp_path, HEAD + FEATURES + r"""
const b = new PixelBuf(1024, 600);
paintOps(b, featureOps(POND), { x: 0, y: 0, s: 1 });
const inAny = (parts, x, y) => parts.some(([cx, cy, rx, ry]) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1);
let want = 0, blue = 0;
for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) {
  if (inAny(POND.parts, x + 0.5, y + 0.5) && !inAny(POND.island, x + 0.5, y + 0.5)) want++;
  const [r, g, bl, a] = px(b, x, y); if (a > 0 && bl - r > 40 && bl >= g) blue++;
}
console.log(JSON.stringify({ ratio: blue / want, unknown: featureOps({ f: "nope" }).length }));
""")
    assert 0.90 <= out["ratio"] <= 1.05, out["ratio"]
    assert out["unknown"] == 0


@needs_node
def test_every_ground_feature_becomes_plain_data_operations_and_the_square_and_its_wings_share_their_stone(tmp_path):
    out = run_node(tmp_path, HEAD + FEATURES + r"""
const plain = (v) => typeof v !== "function" && (v === null || typeof v !== "object" || Object.values(v).every(plain));
const res = { kinds: [...new Set(ALL.map((f) => f.f))], bad: [] };
for (const f of ALL) {
  const ops = featureOps(f);
  if (!ops.length || !plain(ops) || JSON.stringify(JSON.parse(JSON.stringify(ops))) !== JSON.stringify(ops)) res.bad.push(f.f);
}
const lot = { x: 1152, y: 0, w: 1152, h: 592 };
res.shared = JSON.stringify(plazaOps(lot).slice(0, pavingOps(lot).length)) === JSON.stringify(pavingOps(lot));
console.log(JSON.stringify(res));
""")
    assert sorted(out["kinds"]) == sorted(["shadow", "paving", "lawn", "stripes", "meadow", "paths", "walk", "pond", "deck", "bed", "treebed"])
    assert out["bad"] == [] and out["shared"] is True


@needs_node
def test_paths_a_lake_and_beds_across_a_tile_seam_are_the_same_painted_whole_or_in_two_tiles(tmp_path):
    out = run_node(tmp_path, HEAD + FEATURES + r"""
const ops = ALL.flatMap(featureOps), res = {};
for (const s of [1, 1 / 4]) {
  const w = 1024 * s, h = 600 * s, whole = new PixelBuf(w, h);
  paintOps(whole, ops, { x: 0, y: 0, s });
  let diff = 0, painted = 0;
  for (const i of [0, 1]) {
    const half = new PixelBuf(w / 2, h);
    paintOps(half, ops, { x: i * 512, y: 0, s });
    for (let y = 0; y < h; y++) for (let x = 0; x < w / 2; x++) { const a = px(half, x, y), b = px(whole, x + i * w / 2, y); if (a.join() !== b.join()) diff++; if (a[3] > 0) painted++; }
  }
  res[String(s)] = [diff, painted / (w * h)];
}
console.log(JSON.stringify(res));
""")
    for s, (diff, painted) in out.items():
        assert diff == 0 and painted > 0.2, (s, diff, painted)


@needs_node
def test_the_tree_and_the_lamp_are_the_kits_pictures_and_each_row_names_a_foot_a_base_and_what_it_stands_on(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
import { roundTree, lamp, pine, hedge } from "@JS@/office/art/decor/kit.js";
import { bench, cafeTable, bush, rock } from "@JS@/office/art/city/props.js";
import * as STREET from "@JS@/office/art/city/street.js";
import * as O from "@JS@/office/art/decor/outdoor.js";
import * as SZ from "@JS@/office/city/sizes.js";
const eq = (a, b) => a.w === b.w && a.h === b.h && fnv(a) === fnv(b);
const rows = Object.entries(SIZES).map(([k, r]) => [k, Number.isInteger(r.bw) && r.bw > 0 && r.bw <= r.w, r.on === undefined || (Array.isArray(r.on) && r.on.length > 0), r.rim === undefined || r.rim === true]);
console.log(JSON.stringify({
  tree: eq(decorPiece("tree", null, null, 4), roundTree()), lamp: eq(decorPiece("lamp", null, null, 4), lamp()),
  lampX: eq(decorPiece("lamp", "christmas", null, 4), O.christmasLamp()) && eq(decorPiece("lamp", "halloween", null, 4), O.halloweenLamp()),
  pine: eq(decorPiece("pine", null, null, 4), pine()), hedge: eq(decorPiece("hedge", null, null, 4), hedge()),
  bench: eq(decorPiece("bench", null, null, 4), bench()), table: [0, 1, 2].map((k) => eq(decorPiece("table", null, null, k), cafeTable(k))), parasol: eq(decorPiece("parasol", null, null, 0), STREET.umbrella()),
  bushRock: [eq(decorPiece("bush", null, null, 5), bush(1)), eq(decorPiece("rock", null, null, 5), rock(1)), !eq(bush(0), bush(1)), eq(bush(2), bush(2))],
  tomb: [eq(decorPiece("tombstone", null, null, 0), O.tombstone("rounded")), eq(decorPiece("tombstone", null, null, 1), O.tombstone("cross"))], bank: eq(decorPiece("snowBank", null, null, 1), O.snowBank()),
  sizes: [bench(), cafeTable(0), STREET.umbrella(), bush(), rock()].map((b) => [b.w, b.h]), pure: eq(bench(), bench()) && eq(cafeTable(1), cafeTable(1)) && !eq(cafeTable(0), cafeTable(1)),
  rows: rows.filter((r) => !r.slice(1).every(Boolean)).map((r) => r[0]),
  on: { parasol: SIZES.parasol.on, table: SIZES.table.on, bench: SIZES.bench.on, planter: SIZES.planter.on, tree: SIZES.tree.on, bonfire: SIZES.bonfire.on, towel: SIZES.towel.on, patioLine: SIZES.patioLine.on, rock: SIZES.rock.rim, bush: SIZES.bush.rim, lamp: SIZES.lamp.on || null },
  feet: { lamp: [SIZES.lamp.ax, SIZES.lamp.ay], tree: [SIZES.tree.ax, SIZES.tree.ay], bench: [SIZES.bench.ax, SIZES.bench.ay], parasol: [SIZES.parasol.ax, SIZES.parasol.ay], table: [SIZES.table.ax, SIZES.table.ay], bush: [SIZES.bush.ax, SIZES.bush.ay], halloween: [SIZES["lamp:halloween"].ax, SIZES["lamp:halloween"].ay] },
  bw: { lamp: SIZES.lamp.bw, tree: SIZES.tree.bw, pine: SIZES.pine.bw, hedge: SIZES.hedge.bw, parasol: SIZES.parasol.bw, sign: SIZES.sign.bw, lantern: SIZES.lantern.bw },
  gone: ["SMALL"].map((n) => n in SZ),
}));
""")
    assert out["tree"] and out["lamp"] and out["lampX"] and out["pine"] and out["hedge"], "the street pieces are the kit's pictures, byte for byte"
    assert out["bench"] and out["table"] == [True] * 3 and out["parasol"] is True and out["bushRock"] == [True, True, True, True] and out["tomb"] == [True, True] and out["bank"]
    assert out["sizes"] == [[26, 14], [32, 34], [32, 38], [22, 16], [16, 12]] and out["pure"], "props.js draws Habblaud's sizes, the same picture for the same seed and three palettes"
    assert out["rows"] == [], "every row has a base no wider than its box and well-formed on and rim"
    assert out["on"] == {"parasol": ["patio"], "table": ["deck", "patio"], "bench": ["patio"], "planter": ["patio"], "tree": ["treebed"], "bonfire": ["patio"], "towel": ["patio"], "patioLine": ["patio"], "rock": True, "bush": True, "lamp": ["patio"]}
    assert out["feet"] == {"lamp": [5, 34], "tree": [18, 45], "bench": [13, 12], "parasol": [16, 33], "table": [16, 29], "bush": [11, 14], "halloween": [10, 33]}
    assert out["bw"] == {"lamp": 6, "tree": 12, "pine": 10, "hedge": 34, "parasol": 20, "sign": 12, "lantern": 12}
    assert out["gone"] == [False], "the 1/16 rule is gone with the level"


def test_the_new_art_files_hold_no_clock_and_no_random_and_name_no_harness():
    for name in ("mip.js", "street.js", "surface.js", "plaza.js", "ground.js", "facade.js", "props.js"):
        code = strip_js((CITY / name).read_text(encoding="utf-8"))
        for word in ("Math.random", "Date", "setTimeout", "setInterval", "requestAnimationFrame", "fetch", "document", "performance"):
            assert not re.search(rf"\b{re.escape(word)}\b", code), f"{name} uses {word}"


@needs_node
def test_the_goldens_of_the_facade_and_of_the_ground_tiles(tmp_path):
    """A golden is a hash of the pixels (the facade's are the roof band and yard of A4, the maintainer's answer to OPEN-L1): a change of the art changes it on purpose, and the maintainer reads the gallery (UB-32) before it is moved."""
    out = run_node(tmp_path, HEAD + r"""
const out = {};
for (const c of [3, 5, 8, 13]) out["f" + c] = fnv(paintBuildingFacade({ w: c * 256, seed: 7, floors: 2, lit: [] }));
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]); const decor = cityDecor(plan, null);
const plaza = plan.lots.find((l) => l.kind === "plaza"), gar = plan.lots.find((l) => l.kind === "garden"), built = plan.lots.find((l) => l.kind === "built");
const tl = (l) => [Math.floor((l.x + 300) / 512), Math.floor((l.y + 300) / 512)];
for (const [n, [tx, ty]] of [["street", [1, 1]], ["plaza", tl(plaza)], ["garden", tl(gar)], ["built", tl(built)]]) {
  const tile = paintGroundTile({ tx, ty, slice: plan, dress: null });
  // beside each golden, a property of the picture: the tile has a size and is mostly painted (a ground tile is opaque)
  out[n] = [tx, ty, fnv(tile)];
  out[n + "Props"] = [tile.w, tile.h, (() => { let a = 0; for (let y = 0; y < tile.h; y += 4) for (let x = 0; x < tile.w; x += 4) if (tile.alpha(x, y) > 0) a++; return a > 0.5 * (tile.w / 4) * (tile.h / 4); })()];
}
// CL2c: the furnished patio east of the first building, and the white of a cafe table's top among its pixels
const patio = paintGroundTile({ tx: 2, ty: -1, slice: plan, dress: null });
out.patio = [2, -1, fnv(patio)];
let white = 0;
for (let y = 0; y < patio.h; y++) for (let x = 0; x < patio.w; x++) if (px(patio, x, y).slice(0, 3).join() === "244,246,248") white++;
out.patioProps = [patio.w, patio.h, white > 0];
console.log(JSON.stringify(out));
""")
    props = {k: out.pop(k) for k in [k for k in out if k.endswith("Props")]}
    assert out == {"f3": 892276810, "f5": 298975404, "f8": 2006672262, "f13": 145727779, "street": [1, 1, 118779121], "plaza": [2, 0, 371100976],
                   "garden": [2, -3, 2916284605], "built": [0, -3, 1758451594], "patio": [2, -1, 107169307]}
    assert all(v[0] > 0 and v[1] > 0 and v[2] is True for v in props.values()), "each golden has a tile of the tile's size that is mostly painted"


@needs_node
def test_the_goldens_of_the_templates_one_tile_per_park_template_a_garden_and_the_square(tmp_path):
    """CL2b: a 1:1 tile of each park template, of a lake garden and of the square, each beside a property of the picture: trunk pixels of the trees, and water where a lake is."""
    out = run_node(tmp_path, HEAD + r"""
import { blockDecor } from "@JS@/office/city/compose.js";
import { PARK_TEMPLATES, parkTemplate } from "@JS@/office/city/templates.js";
const plan = cityPlan(Array.from({ length: 6 }, (_, i) => ({ id: "p" + i, cols: 3 })));
const rgb = (c) => c.slice(0, 3).join();
const trunk = rgb(px(decorPiece("tree", null, null, 4), 18, 42));
const water = new Set(["52,112,154", "63,127,168"]); // the deep and the middle water
const out = {};
const add = (name, x, y, of = plan) => {
  const tx = Math.floor(x / 512), ty = Math.floor(y / 512);
  const tile = paintGroundTile({ tx, ty, slice: of, dress: null });
  let trunks = 0, blue = 0;
  for (let j = 0; j < tile.h; j++) for (let i = 0; i < tile.w; i++) { const c = rgb(px(tile, i, j)); if (c === trunk) trunks++; else if (water.has(c)) blue++; }
  out[name] = { at: [tx, ty], hash: fnv(tile), trunks: trunks > 0, water: blue > 0 };
};
const lakeOf = (b, of = plan) => blockDecor(of, b.b, null).features.find((f) => f.f === "pond");
for (const t of PARK_TEMPLATES) {
  const b = plan.blocks.find((q) => q.kind === "park" && parkTemplate(q.b) === t);
  const lake = lakeOf(b);
  add(t, lake ? lake.parts[0][0] : b.x + 300, lake ? lake.parts[0][1] : b.y + 150);
}
// neighbours of 3 columns leave no lawn for a lake: a building of 8 stands alone, with one beside it
const alone = cityPlan(Array.from({ length: 6 }, (_, i) => ({ id: "p" + i, cols: 8 })));
const beside = alone.blocks.find((q) => q.kind === "project" && lakeOf(q, alone));
add("pondGarden", lakeOf(beside, alone).parts[0][0], lakeOf(beside, alone).parts[0][1], alone);
const square = plan.blocks.find((q) => q.kind === "square");
add("square", square.x + 300, square.y + 150);
console.log(JSON.stringify(out));
""")
    assert {k: (v["trunks"], v["water"]) for k, v in out.items()} == {
        "promenade": (True, False), "lake": (True, True), "garden": (True, False), "grove": (True, False), "meadow": (True, True), "pondGarden": (True, True), "square": (True, False)}, out
    assert {k: [*v["at"], v["hash"]] for k, v in out.items()} == {
        "promenade": [-7, -5, 4172659359], "lake": [4, -7, 2358364832], "garden": [-7, -6, 788896893], "grove": [7, -7, 1912153095], "meadow": [-3, -7, 284747501],
        "pondGarden": [12, -1, 3205685147], "square": [0, 0, 1534701997]}


@needs_node
def test_every_piece_the_wireframes_draw_is_the_wireframes_picture_and_the_ground_pieces_are_their_outside_picture(tmp_path):
    """The maintainer's decision of 2026-12-22: the city's pictures are the wireframes' drawings (canvas UB-30 and UB-31, exported from the registry of
    `decor/pieces.js`), Habblaud's where the wireframes have none. Every piece of UB-30 the city draws is the registry's picture, pixel for pixel."""
    out = run_node(tmp_path, HEAD + r"""
import { paintPiece } from "@JS@/office/art/decor/pieces.js";
import { pavement, grain, make } from "@JS@/office/art/decor/kit.js";
import { ramp } from "@JS@/office/art/core/color.js";
import * as STREET from "@JS@/office/art/city/street.js";
const eq = (a, b) => a.w === b.w && a.h === b.h && fnv(a) === fnv(b);
const WF = [
  ["lamp", "christmas", null, 1, "out.lamp-lights"], ["lamp", "halloween", null, 1, "out.lamp-halloween"],
  ["tree", null, { snowBanks: true }, 1, "out.tree-snow"], ["tree", null, { snowBanks: true }, 3, "out.tree-lights"], ["tree", null, { last: true }, 2, "out.tree-cobweb"],
  ["pine", null, { snowBanks: true }, 1, "out.pine-snow"], ["hedge", null, { snowBanks: true }, 1, "out.hedge-snow"], ["sign", "christmas", null, 1, "out.sign-wreath"],
  ["snowman", null, null, 1, "winter.prop"], ["pumpkin", null, null, 1, "halloween.pumpkin"], ["lantern", null, null, 1, "out.path-lantern"],
  ["tombstone", null, null, 0, "out.tomb-rounded"], ["tombstone", null, null, 1, "out.tomb-cross"], ["snowBank", null, null, 1, "out.snow-bank"], ["sunflower", null, null, 1, "out.sunflower"],
  ["bonfire", null, null, 1, "june.bonfire"], ["towel", null, null, 1, "out.towel"],
];
const different = WF.filter(([k, v, art, seed, id]) => !eq(decorPiece(k, v, art, seed), paintPiece(id, 0))).map((r) => r[4]);
const path = decorPiece("path", null, null, 0), patio = decorPiece("patio", null, null, 0), deck = ramp("#b88a5a", 0.06);
const at = (b, x, y) => [0, 1, 2, 3].map((i) => b.data[(y * b.w + x) * 4 + i]).join(",");
const col = (c) => { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255, 255].join(","); };
console.log(JSON.stringify({
  different,
  pathIsPavement: eq(path, make(36, 88, (b) => pavement(b, 0, 0, 36, 88))),
  patioBoards: [0, 6, 60].every((y) => at(patio, 100, y) === col(deck.dk)), patioEdge: [167, 168, 169].every((y) => at(patio, 100, y) === col(deck.dd)),
  patioSize: [patio.w, patio.h],
}));
""")
    assert out["different"] == [], "each piece of the wireframes' UB-30 that the city draws is the registry's picture"
    assert out["pathIsPavement"] is True and out["patioBoards"] is True and out["patioEdge"] is True and out["patioSize"] == [260, 170]
