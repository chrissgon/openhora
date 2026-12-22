"""Tests of the city world's art (CITY-WORLD, CW2a): the facade over a footprint (interface/js/office/art/city/facade.js), the street pieces (street.js), the plaza and
the garden lots (plaza.js), the mip chain (mip.js), the surface painter (surface.js) and the ground (ground.js: `paintGroundTile`, `paintCityLow`). No browser:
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
import { facadeMetrics, litBaysOf, paintBuildingFacade } from "@JS@/office/art/city/facade.js";
import { CITY_DRESSES } from "@JS@/office/art/city/dresses.js";
import { TILE_PX, decorPiece, paintCityLow, paintGroundTile } from "@JS@/office/art/city/ground.js";
import { fountainPicture, gardenPicture } from "@JS@/office/art/city/plaza.js";
import { halve, mipChain, spriteMip } from "@JS@/office/art/city/mip.js";
import { cityDecor, cityPlan, LOT } from "@JS@/office/city/plan.js";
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
def test_the_facade_has_its_size_its_door_its_deck_and_its_lit_bays(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const sizes = {}; for (const cols of [3, 5, 8, 13]) { const f = fac(cols, 2); sizes[cols] = [f.w, f.h]; }
const mips = {}; for (const m of [1 / 2, 1 / 4, 1 / 8, 1 / 16]) { const f = fac(3, 2, { m }); mips[m] = [f.w, f.h]; }
const g = facadeMetrics(768, 2, 238);
const f1 = fac(3, 1), f3 = fac(3, 3);
const dark = fac(3, 2, { lit: [] }), lit = fac(3, 2, { lit: [2] });
const base = fac(3, 2);
const dresses = Object.keys(CITY_DRESSES).map((id) => !same(fac(3, 2, { dress: CITY_DRESSES[id] }), base));
const wall = mean(base, 20, 200, 40, 210), row = mean(base, 0, 352 - 84 + 20, 768, 352 - 84 + 60);
const doorCol = mean(base, 256 + 238 + 2, 380, 256 + 238 + 34, 460), besideDoor = mean(base, 256 + 200, 380, 256 + 230, 460);
console.log(JSON.stringify({ sizes, mips, g, f1: [f1.w, f1.h], same13: same(fac(5, 2), fac(5, 2)), litDiffers: !same(dark, lit), emptyLit: same(dark, fac(3, 2)), dresses, rowVsWall: Math.abs(lum(wall) - lum(row)), door: lum(doorCol) - lum(besideDoor) }));
""")
    assert out["sizes"] == {"3": [768, 464], "5": [1280, 464], "8": [2048, 464], "13": [3328, 464]}
    assert out["mips"] == {"0.5": [384, 232], "0.25": [192, 116], "0.125": [96, 58], "0.0625": [48, 29]}
    assert out["same13"] is True and out["litDiffers"] is True and out["emptyLit"] is True
    assert all(out["dresses"]), "every dress changes the facade"
    assert out["rowVsWall"] > 3, "the window row is not the wall's colour"


@needs_node
def test_the_roof_deck_is_what_the_floors_leave_and_a_lit_bay_lights_every_storey(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const dk = (floors) => facadeMetrics(768, floors, 238);
const lit = paintBuildingFacade({ w: 768, seed: 3, floors: 3, lit: [1] }), off = paintBuildingFacade({ w: 768, seed: 3, floors: 3, lit: [] });
const m = facadeMetrics(768, 3, 238);
// the warm window of bay 1 on each storey: compare the bay's window area with the unlit facade
const rows = []; for (let s = 0; s < 3; s++) { const y = m.storeys[s] + 20 - 4; rows.push(lum(mean(lit, 64 + 18, y + 8, 64 + 46, y + 30)) - lum(mean(off, 64 + 18, y + 8, 64 + 46, y + 30))); }
console.log(JSON.stringify({ decks: [1, 2, 3, 4].map((n) => dk(n).cornice), rows, lb: litBaysOf(5, 12, 3).length, lb0: litBaysOf(5, 12, 0).length }));
""")
    assert out["decks"] == [464 - 128 - 84 * n for n in (1, 2, 3, 4)], "the deck is the rest of the 464 rows"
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
const t = (tx, ty) => paintGroundTile({ tx, ty, plan, decor, art: null });
const a = t(2, 0), b = t(2, 0), left = t(1, 1), right = t(2, 1);
const wide = new PixelBuf(1024, 512); wide.draw(left, 0, 0); wide.draw(right, 512, 0);
// the same area painted by one tile origin shifted: the column 511 of the left tile and 0 of the right are neighbours, both opaque
let opaque = true; for (let y = 0; y < 512; y++) if (wide.data[(y * 1024 + 511) * 4 + 3] !== 255 || wide.data[(y * 1024 + 512) * 4 + 3] !== 255) opaque = false;
// an item standing across the seam is painted by both tiles
const crossing = decor.find((d) => { const r = SIZES[d.kind] || SIZES[d.kind + ":" + d.variant]; return r && Math.floor((d.x - r.ax) / 512) !== Math.floor((d.x - r.ax + r.w - 1) / 512) && d.y > 512 && d.y < 1024; });
let seam = null; if (crossing) { const r = SIZES[crossing.kind] || SIZES[crossing.kind + ":" + crossing.variant]; seam = [crossing.kind, r.w]; }
const noFacade = plan.buildings.every((f) => { const tile = t(Math.floor((f.x + 100) / 512), Math.floor((f.y + 300) / 512)); const lawn = px(tile, (f.x + 100) % 512, (f.y + 300) % 512); return lawn[1] > lawn[2]; });
console.log(JSON.stringify({ pure: same(a, b), size: [a.w, a.h], opaque, seam, noFacade, golden: fnv(t(0, 0)) }));
""")
    assert out["pure"] and out["size"] == [512, 512] and out["opaque"] and out["noFacade"]


@needs_node
def test_the_low_ground_follows_the_halved_one_within_a_tolerance_and_leaves_small_things_out_at_one_sixteenth(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]); const decor = cityDecor(plan, null);
const lots = { plaza: plan.lots.find((l) => l.plaza), pond: plan.lots.find((l) => l.garden), built: plan.lots.find((l) => l.project) };
const res = {};
for (const [name, lot] of Object.entries(lots)) {
  const tx0 = Math.floor(lot.x / 512), ty0 = Math.floor(lot.y / 512), rect = { x: tx0 * 512, y: ty0 * 512, w: 1536, h: 1024 };
  const full = new PixelBuf(1536, 1024); for (let j = 0; j < 2; j++) for (let i = 0; i < 3; i++) full.draw(paintGroundTile({ tx: tx0 + i, ty: ty0 + j, plan, decor, art: null }), i * 512, j * 512);
  const q = halve(halve(full)), low = paintCityLow(plan, decor, null, 1 / 4, rect);
  let worst = 0, sum = 0, n = 0;
  for (let by = 0; by < q.h; by += 16) for (let bx = 0; bx < q.w; bx += 16) { const a = mean(q, bx, by, bx + 16, by + 16), b = mean(low, bx, by, bx + 16, by + 16); const d = Math.max(...a.map((v, i) => Math.abs(v - b[i]))); worst = Math.max(worst, d); sum += d; n++; }
  res[name] = [worst, sum / n, low.w, low.h];
}
const small = decor.filter((d) => ["tuft", "rock", "flowers"].includes(d.kind)).length;
const win = { x: 0, y: 0, w: 2048, h: 1024 };
const a = paintCityLow(plan, decor, null, 1 / 16, win), noSmall = paintCityLow(plan, decor.filter((d) => !["tuft", "rock", "flowers"].includes(d.kind)), null, 1 / 16, win);
console.log(JSON.stringify({ res, small, noSmall: same(a, noSmall), sizes: [1 / 2, 1 / 4, 1 / 8, 1 / 16].map((m) => { const b = paintCityLow(plan, decor, null, m, { x: 0, y: 0, w: 1000, h: 600 }); return [b.w, b.h]; }) }));
""")
    for name, (worst, avg, w, h) in out["res"].items():
        assert worst <= 12 and avg <= 4, (name, worst, avg)
        assert (w, h) == (384, 256)
    assert out["small"] > 0 and out["noSmall"] is True
    assert out["sizes"] == [[500, 300], [250, 150], [125, 75], [63, 38]]


@needs_node
def test_the_plaza_and_the_gardens_are_pure_and_a_garden_without_a_gate_draws_no_gate_path(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const g1 = gardenPicture("park", "north", 5), g2 = gardenPicture("park", "north", 5), none = gardenPicture("park", false, 5), south = gardenPicture("park", "south", 5);
const f1 = fountainPicture(), f2 = fountainPicture();
const kinds = ["park", "pond", "orchard", "cafe"].map((k) => { const g = gardenPicture(k, false, 3); return [g.w, g.h]; });
console.log(JSON.stringify({ pure: same(g1, g2), still: same(f1, f2), differs: !same(g1, none) && !same(south, none) && !same(south, g1), kinds, fs: [f1.w, f1.h] }));
""")
    assert out["pure"] and out["still"] and out["differs"]
    assert out["kinds"] == [[224, 192]] * 4 and out["fs"] == [96, 80]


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


def test_the_new_art_files_hold_no_clock_and_no_random_and_name_no_harness():
    for name in ("mip.js", "street.js", "surface.js", "plaza.js", "ground.js", "facade.js"):
        code = strip_js((CITY / name).read_text(encoding="utf-8"))
        for word in ("Math.random", "Date", "setTimeout", "setInterval", "requestAnimationFrame", "fetch", "document", "performance"):
            assert not re.search(rf"\b{re.escape(word)}\b", code), f"{name} uses {word}"


@needs_node
def test_the_goldens_of_the_facade_and_of_the_ground_tiles(tmp_path):
    """A golden is a hash of the pixels: a change of the art changes it on purpose, and the maintainer reads the gallery (UB-32) before it is moved."""
    out = run_node(tmp_path, HEAD + r"""
const out = {};
for (const c of [3, 5, 8, 13]) out["f" + c] = fnv(paintBuildingFacade({ w: c * 256, seed: 7, floors: 2, lit: [] }));
const plan = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]); const decor = cityDecor(plan, null);
const plaza = plan.lots.find((l) => l.plaza), gar = plan.lots.find((l) => l.garden), built = plan.lots.find((l) => l.project);
const tl = (l) => [Math.floor((l.x + 300) / 512), Math.floor((l.y + 300) / 512)];
for (const [n, [tx, ty]] of [["street", [1, 1]], ["plaza", tl(plaza)], ["garden", tl(gar)], ["built", tl(built)]]) out[n] = [tx, ty, fnv(paintGroundTile({ tx, ty, plan, decor, art: null }))];
console.log(JSON.stringify(out));
""")
    assert out == {"f3": 1268239057, "f5": 543040739, "f8": 3478426811, "f13": 564301320, "street": [1, 1, 2254490823], "plaza": [2, 0, 3286406275],
                   "garden": [0, 0, 1315305315], "built": [0, 2, 1943618232]}
