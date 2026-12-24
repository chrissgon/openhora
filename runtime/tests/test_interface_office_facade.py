"""Tests of the facade's top and its improvements (CITY-LOOK, CL3; spec 8; A4: the maintainer chose A2 for OPEN-L1): `interface/js/office/art/city/facade.js`, `dresses.js`
and the two exports of `interface/js/office/city/sizes.js` (`yardRows`, `buildingBox`). The properties tested are the picture's (opaque, the door, the windows, the lit
bays), the units' contrast, the snow without a veil, the roof band and the yard, the cornice, the plinth and the kinds of ground storey and cornice. No browser: the pure
modules run under Node.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_facade.py
"""
from __future__ import annotations

from interface_kit import needs_node, run_lobby_node as run_node

HEAD = r"""
import { BUILDING, FACADE_STYLES, FACADE_VARIANTS, GLASS, OUTLINE, ROOF_BAND, WARM, facadeMetrics, kindsOf, lumOf, paintBuildingFacade, roofUnits, yardBushes } from "@JS@/office/art/city/facade.js";
import { buildingBox, yardRows } from "@JS@/office/city/sizes.js";
import { paintGroundTile } from "@JS@/office/art/city/ground.js";
import { paintOps } from "@JS@/office/art/city/surface.js";
import { cityPlan } from "@JS@/office/city/plan.js";
import { cityDecor } from "@JS@/office/city/compose.js";
import { PixelBuf } from "@JS@/office/art/core/pixbuf.js";
const fnv = (px) => { let h = 0x811c9dc5; for (const v of px.data) { h ^= v; h = Math.imul(h, 0x01000193); } return h >>> 0; };
const px = (b, x, y) => Array.from(b.data.slice((y * b.w + x) * 4, (y * b.w + x) * 4 + 4));
const hex = (c) => "#" + c.slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("");
const lum = (c) => c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;
const meanRect = (b, x0, y0, x1, y1, skip = () => false) => { let s = 0, n = 0; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { if (skip(x, y)) continue; const k = (y * b.w + x) * 4; s += lum([b.data[k], b.data[k + 1], b.data[k + 2]]); n++; } return s / n; };
const fac = (o) => paintBuildingFacade({ w: 768, seed: 7, floors: 2, lit: [], ...o });
"""


@needs_node
def test_the_yard_the_box_and_the_metrics_follow_the_floors(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const rows = [1, 2, 3, 4].map((n) => yardRows(n));
const metrics = [1, 2, 3, 4].map((n) => { const g = facadeMetrics(768, n, 238); return [g.n, g.cornice, g.yard, g.roof, g.coping, g.membrane]; });
const boxes = [1, 4].map((n) => buildingBox({ x: 64, y: 32, w: 768 }, n));
console.log(JSON.stringify({ rows, metrics, boxes, odd: [yardRows(0), yardRows(9), yardRows(NaN), yardRows(2.7)], band: ROOF_BAND }));
""")
    assert out["rows"] == [212, 128, 44, 0] and out["band"] == {"coping": 3, "membrane": 26, "shadow": 3, "face": 8, "total": 40}
    assert out["odd"] == [212, 0, 212, 128], "a count that is not a whole number of floors from 1 to 4 is clamped as the facade clamps it"
    # the facade's own metrics agree with the size module: the yard is what `yardRows` says, and the roof band starts under it
    m = out["metrics"]
    assert [g[2] for g in m] == out["rows"] and [g[3] for g in m] == [212, 128, 44, 0] and [g[0] for g in m] == [1, 2, 3, 4]
    assert m[0][5] == [215, 241] and m[3][5] is None, "a four-floor building has no band"
    assert out["boxes"] == [{"x": 64, "y": 244, "w": 768, "h": 252}, {"x": 64, "y": 32, "w": 768, "h": 464}], "a one-floor building's box leaves its yard rows out"


@needs_node
def test_the_picture_is_opaque_and_the_door_the_windows_and_the_lit_bays_are_where_they_were(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const opaque = {}, door = {}, win = {}, lit = {};
for (const dress of [null, "christmas"]) for (const floors of [1, 2, 3, 4]) {
  const key = `${dress}|${floors}`;
  const b = fac({ floors, dress, x: 64, y: 32 });
  let min = 255; for (let i = 3; i < b.data.length; i += 4) min = Math.min(min, b.data[i]);
  opaque[key] = [b.w, b.h, min];
  door[key] = [hex(px(b, 238, 424)), hex(px(b, 273, 460)), hex(px(b, 237, 440)) !== OUTLINE, hex(px(b, 274, 440)) !== OUTLINE, hex(px(b, 255, 423)) !== OUTLINE];
  // the window glass of every bay of every storey: the dark glass, or the warm one when the bay is lit
  const g = facadeMetrics(768, floors, 238);
  const l = fac({ floors, dress, lit: [1, 4] });
  win[key] = [];
  for (const y of g.storeys) for (let bay = 0; bay < g.bays; bay++) { const c = hex(px(l, bay * 64 + 18 + 20, y + 20 + 30)); win[key].push([bay, c === WARM[2] ? "lit" : c === GLASS[1] ? "dark" : c]); }
}
console.log(JSON.stringify({ opaque, door, win }));
""")
    for key, (w, h, alpha) in out["opaque"].items():
        assert (w, h, alpha) == (768, 464, 255), f"{key}: the picture is the footprint's size and fully opaque, so no colour can show through it"
    for key, d in out["door"].items():
        assert d == ["#2e3648", "#2e3648", True, True, True], f"{key}: the door is 36 by 40 at x 238, on the bottom row, and its canopy does not touch it"
    for key, rows in out["win"].items():
        assert rows and all(c == ("lit" if bay in (1, 4) else "dark") for bay, c in rows), f"{key}: a lit bay is warm on every storey, the others are not"


@needs_node
def test_a_unit_stands_out_of_the_roof_by_forty_and_christmas_snow_is_drifts_and_caps_not_a_veil(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const worst = { A2: 1e9 }, veil = { A2: 0 }, bad = [], counts = { A2: 0 };
const SNOW = "#f4f8fb";
for (const name of ["A2"]) for (let seed = 0; seed < 40; seed++) for (const floors of [seed % 2 ? 1 : 3]) {
  const w = 768, g = facadeMetrics(w, floors, 238), v = seed % FACADE_VARIANTS, st = FACADE_STYLES[v % FACADE_STYLES.length];
  const plain = paintBuildingFacade({ w, seed, floors }), xmas = paintBuildingFacade({ w, seed, floors, dress: "christmas" });
  const units = roofUnits(w, g, st, v), [m0, m1] = g.membrane;
  counts[name] += units.length;
  const near = (x, y) => units.some((u) => x >= u.x - 4 && x < u.x + u.w + 4 && y >= u.y - 4 && y < u.y + u.h + 6);
  const membrane = meanRect(plain, 6, m0, w - 6, m1, near);
  for (const u of units) worst[name] = Math.min(worst[name], Math.abs(meanRect(xmas, u.face.x, u.face.y, u.face.x + u.face.w, u.face.y + u.face.h) - membrane));
  // no veil: the membrane's mean luminance, units apart, moves by little when it snows (the old veil moved it by most of the way to white)
  veil[name] = Math.max(veil[name], Math.abs(meanRect(xmas, 6, m0, w - 6, m1, near) - membrane));
  // the snow's own colour on the membrane lies only in drifts (rx <= 24, ry <= 3) and on unit caps: bound its row by row and as a whole
  let total = 0; const nd = Math.round(w / 96);
  for (let y = m0; y < m1; y++) { let row = 0; for (let x = 6; x < w - 6; x++) if (!units.some((u) => x >= u.x && x < u.x + u.w && y >= u.y && y < u.y + u.h) && hex(px(xmas, x, y)) === SNOW) row++; total += row; if (row > nd * 49) bad.push(["row", seed, floors, y, row]); }
  if (total > nd * 230) bad.push(["total", seed, floors, total]);
}
console.log(JSON.stringify({ worst, veil, bad, counts }));
""")
    assert out["worst"]["A2"] >= 40, f"a unit's front face differs from the membrane by at least 40 in luminance: {out['worst']}"
    assert out["veil"]["A2"] < 30, f"snow is no veil over the roof: {out['veil']}"
    assert not out["bad"], out["bad"]
    assert out["counts"]["A2"] > 0


@needs_node
def test_the_units_follow_the_rules_of_8_2_and_never_run_into_the_yard_or_each_other(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const res = { crowd: 0, rise: 0, perUnit: 1e9, overlap: 0, outside: 0, kinds: new Set(), widths: {} };
for (let seed = 0; seed < 40; seed++) for (const w of [768, 1280, 2048, 3328]) {
  const v = seed % FACADE_VARIANTS, st = FACADE_STYLES[v % FACADE_STYLES.length];
  for (const floors of [1, 2, 3]) {
    const g = facadeMetrics(w, floors, 238), us = roofUnits(w, g, st, v), [m0, m1] = g.membrane;
    // at most 3 whose boxes start in any 256 px window; each stands on the membrane and rises at most 28 rows above the roof's first row
    for (let x0 = 0; x0 < w; x0 += 32) res.crowd = Math.max(res.crowd, us.filter((u) => u.x >= x0 && u.x < x0 + 256).length);
    for (const u of us) { res.rise = Math.max(res.rise, g.roof - u.y); res.kinds.add(u.kind); if (u.y + u.h > m1 || u.y + u.h < m0 + 8 || u.x < 0 || u.x + u.w > w) res.outside++; if (u.kind === 3 && u.y < m0) res.outside++; }
    for (let i = 0; i < us.length; i++) for (let j = i + 1; j < us.length; j++) { const a = us[i], c = us[j]; if (a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h) res.overlap++; }
  }
}
console.log(JSON.stringify({ ...res, kinds: [...res.kinds].sort(), none: roofUnits(768, facadeMetrics(768, 4, 238), FACADE_STYLES[0], 0).length }));
""")
    assert out["crowd"] <= 3, "at most 3 units per 256 px"
    assert out["rise"] <= 28, "a unit rises at most 28 rows into the yard rows"
    assert out["outside"] == 0 and out["overlap"] == 0
    assert out["kinds"] == [0, 1, 2, 3], "air-conditioning boxes, the bulkhead, tanks and skylight rows all appear"
    assert out["none"] == 0, "a four-floor roof has no band: no units"


@needs_node
def test_the_cornice_shadow_the_plinth_and_the_side_depth_read_in_every_style(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const shadow = [], plinth = [], sides = [];
for (let seed = 0; seed < 40; seed++) for (const floors of [1, 2]) {
  const g = facadeMetrics(768, floors, 238), b = fac({ seed, floors });
  const wall = meanRect(b, 8, g.cornice + 22, 760, g.cornice + 35), sh = meanRect(b, 8, g.cornice + 16, 760, g.cornice + 20);
  shadow.push(wall - sh);
  // the plinth's ten bottom rows against the trim band above them, at the left edge, where every kind of ground storey has its pier
  plinth.push(meanRect(b, 0, 449, 4, 453) - meanRect(b, 0, 457, 4, 463));
  // F8: the last six columns are darker than the wall beside them, and the first two lighter (the wall's own pattern varies, so the right side is read in its last two wall columns, before the 4 column trim)
  const y0 = g.cornice + 24, y1 = g.cornice + 30;
  sides.push([meanRect(b, 756, y0, 760, y1) - meanRect(b, 762, y0, 764, y1), meanRect(b, 1, y0, 2, y1) - meanRect(b, 6, y0, 8, y1)]);
}
console.log(JSON.stringify({ shadow: Math.min(...shadow), plinth: Math.min(...plinth), right: sides.reduce((a, s) => a + s[0], 0) / sides.length, left: sides.reduce((a, s) => a + s[1], 0) / sides.length }));
""")
    assert out["shadow"] >= 15, f"the cornice's shadow is at least 15 darker than the wall under it: {out['shadow']}"
    assert out["plinth"] > 0, f"the plinth is darker than the band above it: {out['plinth']}"
    assert out["right"] > 0, f"the last six columns are darker than the wall beside them, on average over the 80 buildings (F8): {out['right']}"
    assert out["left"] > 0, f"the first two columns are lighter than the wall beside them, on average (F8): {out['left']}"


@needs_node
def test_every_ground_kind_and_every_cornice_kind_appears_and_each_kind_draws_its_own_picture(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const ground = new Set(), cornice = new Set();
for (let seed = 0; seed < 40; seed++) { const k = kindsOf(seed % FACADE_VARIANTS); ground.add(k.ground); cornice.add(k.cornice); }
// the nine pairs of kinds on one seed (the gallery's way): nine pictures, and the variant's own kinds are the ones `kindsOf` says
const seeds = []; for (const g of [0, 1, 2]) for (const c of [0, 1, 2]) seeds.push({ seed: 7, k: { ground: g, cornice: c } });
const hashes = new Set(seeds.map((s) => fnv(fac({ seed: 7, floors: 2, kinds: s.k }))));
const own = fnv(fac({ seed: 7, floors: 2 })) === fnv(fac({ seed: 7, floors: 2, kinds: kindsOf(7) }));
// the ground kinds, read in the pixels: the lobby's column, the arcade's pier and the shopfront's awning, at the first bay
const g = facadeMetrics(768, 2, 238);
const bay = (kinds) => { const b = fac({ seed: 7, floors: 2, kinds }); let s = []; for (let y = 380; y < 454; y += 12) for (let x = 2; x < 62; x += 12) s.push(hex(px(b, x, y))); return s.join(","); };
const cornices = [0, 1, 2].map((kind) => { const b = fac({ seed: 7, floors: 2, kinds: { ground: 0, cornice: kind } }), y = g.cornice; return [hex(px(b, 2, y + 10)), hex(px(b, 3, y + 10)), hex(px(b, 100, y + 3))]; });
console.log(JSON.stringify({ ground: [...ground].sort(), cornice: [...cornice].sort(), own, distinct: hashes.size, bays: [0, 1, 2].map((k) => bay({ ground: k, cornice: 0 })), cornices }));
""")
    assert out["ground"] == [0, 1, 2] and out["cornice"] == [0, 1, 2] and out["own"], "the 3 ground kinds and the 3 cornice kinds all appear over the 40 variants"
    assert out["distinct"] == 9, "nine looks, nine pictures"
    assert len({str(b) for b in out["bays"]}) == 3, "a shopfront, a lobby and an arcade differ at their first bay"
    assert len({str(c) for c in out["cornices"]}) == 3, "a flat, a dentil and a stepped cornice differ"


@needs_node
def test_the_roof_band_is_an_opaque_40_rows_and_a_four_floor_building_ends_at_its_cornice(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const st = FACADE_STYLES[7 % 10];
const g1 = facadeMetrics(768, 1), g3 = facadeMetrics(768, 3);
const b1 = fac({ floors: 1 }), b3 = fac({ floors: 3 }), b4 = fac({ floors: 4 });
// the parapet's face (the 8 rows under the shadow) is in the trim colour and the coping's last rows too
const face = (b, g) => hex(px(b, 300, g.roof + 3 + 26 + 3 + 3)), coping = (b, g) => [hex(px(b, 300, g.roof)), hex(px(b, 300, g.roof + 1))];
const rows = { c1: coping(b1, g1), f1: face(b1, g1), c3: coping(b3, g3), f3: face(b3, g3) };
// four floors have no band: the picture starts with the cornice's own light
const c4 = hex(px(b4, 300, 0));
console.log(JSON.stringify({ rows, trim: st.trim, c4, cornTop: st.trim[1], size: [b1.w, b1.h] }));
""")
    assert out["rows"]["c1"][0] == out["trim"][1] and out["rows"]["c1"][1] == out["trim"][0] and out["rows"]["f1"] == out["trim"][0]
    assert out["rows"]["c3"] == out["rows"]["c1"] and out["rows"]["f3"] == out["trim"][0]
    assert out["c4"] == out["cornTop"], "four floors: no band, the picture starts with the cornice's light"


@needs_node
def test_the_yard_is_the_grounds_own_lawn_painted_at_the_world_origin_and_meets_the_ground_at_its_seam(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const res = { diff: [], seam: [], keysDiffer: false, tops: [] };
// two plans: the same two projects, and the same two moved (a replan puts each building at another origin, with another width)
for (const plan of [cityPlan([{ id: "harbor-app", cols: 3 }, { id: "atlas-docs", cols: 3 }]), cityPlan([{ id: "atlas-docs", cols: 5 }, { id: "harbor-app", cols: 3 }])]) {
const pics = plan.buildings.map((f, i) => ({ f, pic: paintBuildingFacade({ w: f.w, seed: 5 + i, floors: 1, x: f.x, y: f.y }), pic2: paintBuildingFacade({ w: f.w, seed: 5 + i, floors: 1, x: f.x + 1152, y: f.y }) }));
for (const { f, pic, pic2 } of pics) {
  const yard = yardRows(1);
  // every yard pixel is the ground's lawn operation's pixel at the same world point, but the hedge line and the bushes
  const ref = new PixelBuf(f.w, yard);
  paintOps(ref, [{ t: "floor", kind: "grass", x: f.x, y: f.y, w: f.w, h: yard, seed: 11, desat: 0.16 }], { x: f.x, y: f.y, s: 1 });
  const variant = (5 + plan.buildings.indexOf(f)) % FACADE_VARIANTS;
  const bushes = yardBushes(f.w, yard, variant);
  const units = roofUnits(f.w, facadeMetrics(f.w, 1), FACADE_STYLES[variant % FACADE_STYLES.length], variant);
  let wrong = 0;
  for (let y = 2; y < yard; y++) for (let x = 0; x < f.w; x++) { if (bushes.some((b) => x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h + 3)) continue; if (units.some((u) => x >= u.x && x < u.x + u.w + 3 && y >= u.y && y < u.y + u.h + 3)) continue; const k = (y * f.w + x) * 4; for (let c = 0; c < 4; c++) if (pic.data[k + c] !== ref.data[k + c]) { wrong++; break; } }
  res.diff.push(wrong);
  // the seam: the rows of lawn just above the footprint in the ground tile, and the first yard rows under the hedge line
  const tx = Math.floor(f.x / 512), ty = Math.floor((f.y - 2) / 512), tile = paintGroundTile({ tx, ty, slice: plan, dress: null });
  const groundRow = (y) => { const r = [0, 0, 0]; let n = 0; for (let x = f.x + 20; x < f.x + f.w - 20 && x - tx * 512 < 512; x++) { const k = ((y - ty * 512) * 512 + (x - tx * 512)) * 4; for (let c = 0; c < 3; c++) r[c] += tile.data[k + c]; n++; } return r.map((v) => v / n); };
  const yardRow = (b, y) => { const r = [0, 0, 0]; for (let x = 20; x < f.w - 20; x++) { const k = (y * f.w + x) * 4; for (let c = 0; c < 3; c++) r[c] += b.data[k + c]; } return r.map((v) => v / (f.w - 40)); };
  for (const [g0, y0] of [[f.y - 2, 2], [f.y - 1, 3]]) res.seam.push(groundRow(g0).reduce((s, v, c) => s + Math.abs(v - yardRow(pic, y0)[c]), 0) / 3);
  // the same building a block over paints another lawn (the picture differs); the moved plan's own buildings are checked against their own ground
  res.keysDiffer = res.keysDiffer || fnv(pic) !== fnv(pic2);
}
}
console.log(JSON.stringify(res));
""")
    assert out["diff"] == [0, 0, 0, 0], "the yard is the ground's own lawn at the same world point (the hedge line and the bushes apart)"
    assert len(out["seam"]) == 8 and max(out["seam"]) <= 6, f"the mean seam difference against the ground tile at the footprint's top edge, in the plan and in the replanned one: {out['seam']}"
    assert out["keysDiffer"], "a building painted at another origin gets another lawn: its picture has to be painted again"


@needs_node
def test_a_dress_hook_is_given_the_roof_the_yard_and_the_units_and_never_paints_over_a_unit(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
import { CITY_DRESSES } from "@JS@/office/art/city/dresses.js";
const res = { overUnit: 0, g: null, hooks: Object.keys(CITY_DRESSES).length };
// a unit's top-left pixel, and a pixel of its front face, are the same with and without any dress that does not dress the unit itself
for (const id of Object.keys(CITY_DRESSES)) {
  for (let seed = 0; seed < 6; seed++) {
    const g = facadeMetrics(768, 1, 238), v = seed % FACADE_VARIANTS, st = FACADE_STYLES[v % 10], us = roofUnits(768, g, st, v);
    const plain = paintBuildingFacade({ w: 768, seed, floors: 1 }), dressed = paintBuildingFacade({ w: 768, seed, floors: 1, dress: id });
    for (const u of us) for (let y = u.face.y; y < u.face.y + u.face.h; y++) for (let x = u.face.x; x < u.face.x + u.face.w; x++) { if (hex(px(plain, x, y)) !== hex(px(dressed, x, y))) res.overUnit++; }
  }
}
const g = facadeMetrics(768, 2);
res.g = ["roof", "yard", "coping", "membrane"].map((k) => k in g);
console.log(JSON.stringify(res));
""")
    assert out["overUnit"] == 0, "no dress paints over a unit's front face"
    assert out["g"] == [True] * 4 and out["hooks"] == 8


GOLDEN_FACADES = {
    "3|1|plain": 2653429474, "3|1|christmas": 1586783339, "3|2|plain": 949867999,
    "3|2|christmas": 1182541027, "3|3|plain": 587421049, "3|3|christmas": 1611186278,
    "3|4|plain": 2440822235, "3|4|christmas": 2347135062, "5|1|plain": 1541440569,
    "5|1|christmas": 3989851809, "5|2|plain": 2236351180, "5|2|christmas": 1435042358,
    "5|3|plain": 2665683438, "5|3|christmas": 2057460484, "5|4|plain": 1593688730,
    "5|4|christmas": 1210484079, "8|1|plain": 55559552, "8|1|christmas": 1846599825,
    "8|2|plain": 1155079066, "8|2|christmas": 1897342463, "8|3|plain": 1886264031,
    "8|3|christmas": 286056226, "8|4|plain": 3902231752, "8|4|christmas": 3616813721,
    "13|1|plain": 2658432073, "13|1|christmas": 625651547, "13|2|plain": 2464014681,
    "13|2|christmas": 3774230987, "13|3|plain": 2059606266, "13|3|christmas": 3492684884,
    "13|4|plain": 2236884274, "13|4|christmas": 867006415,
}


@needs_node
def test_the_goldens_of_the_facade_for_3_5_8_and_13_columns_floors_1_to_4_plain_and_in_the_december_dress(tmp_path):
    """A golden is a hash of the pixels: a change of the art changes it on purpose, and the new value is written here with the change (the compact grid of the spec, 11)."""
    out = run_node(tmp_path, HEAD + r"""
const out = {};
for (const cols of [3, 5, 8, 13]) for (const floors of [1, 2, 3, 4]) for (const dress of [null, "christmas"]) {
  out[`${cols}|${floors}|${dress || "plain"}`] = fnv(paintBuildingFacade({ w: cols * 256, seed: 4, floors, lit: [1, 3], dress, x: 512, y: 1024 }));
}
console.log(JSON.stringify(out));
""")
    assert len(out) == 32
    assert out == GOLDEN_FACADES


GOLDEN_DRESSES = {
    "christmas": 1894610739, "carnival": 2891924159, "june": 3845828475, "halloween": 1668582382,
    "spring": 2497492471, "summer": 3730949223, "autumn": 2516256435, "winter": 3282627290,
}


@needs_node
def test_the_golden_of_the_facade_in_each_dress(tmp_path):
    """What each date of the calendar puts on a facade, piece for piece: 768 px and 2 floors."""
    out = run_node(tmp_path, HEAD + r"""
import { CITY_DRESSES } from "@JS@/office/art/city/dresses.js";
console.log(JSON.stringify(Object.fromEntries(Object.keys(CITY_DRESSES).map((dress) => [dress, fnv(paintBuildingFacade({ w: 768, seed: 4, floors: 2, lit: [1], dress, x: 512, y: 1024 }))]))));
""")
    assert out == GOLDEN_DRESSES


@needs_node
def test_the_ground_storeys_lit_glass_lies_in_the_rects_the_night_tint_leaves_out(tmp_path):
    out = run_node(tmp_path, r"""
import { facadeMetrics, groundGlassOf, kindsOf, paintBuildingFacade } from "@JS@/office/art/city/facade.js";
const w = 1024, bay = 8, rows = [];
for (const seed of [0, 16, 32]) {
  const kind = kindsOf(seed).ground, g = facadeMetrics(w, 2), cuts = groundGlassOf(kind);
  const on = paintBuildingFacade({ w, seed, floors: 2, lit: [bay] }), off = paintBuildingFacade({ w, seed, floors: 2, lit: [0] });
  // the rows of a cut with bright pixels the lamp does not change: a sill or a valance drawn over the glass would stay in daylight colours at night (the dark outline does no harm)
  const unlit = cuts.flatMap((r) => Array.from({ length: r.h }, (_, i) => r.y + i).filter((y) => {
    let n = 0;
    for (let x = bay * 64 + r.x; x < bay * 64 + r.x + r.w; x++) { const q = ((g.ground + y) * w + x) * 4; if (on.data[q] === off.data[q] && on.data[q + 1] === off.data[q + 1] && on.data[q] + on.data[q + 1] + on.data[q + 2] > 240) n++; }
    return n > 0.2 * r.w;
  }));
  let held = 0, dark = 0, other = 0;
  for (let y = g.ground; y < on.h; y++) for (let x = bay * 64; x < (bay + 1) * 64; x++) {
    const q = (y * w + x) * 4;
    const warm = on.data[q] !== off.data[q] || on.data[q + 1] !== off.data[q + 1];
    const cut = cuts.some((r) => x - bay * 64 >= r.x && x - bay * 64 < r.x + r.w && y - g.ground >= r.y && y - g.ground < r.y + r.h);
    if (warm && cut) held++; else if (warm) dark++; else if (cut) other++;
  }
  rows.push({ kind, unlit, held: held / (held + dark), other: other / (held + other) });
}
console.log(JSON.stringify(rows));
""")
    assert [r["kind"] for r in out] == [0, 1, 2]
    for r in out:
        assert r["unlit"] == [], f"no row of a cut stays bright beside the lit glass: {r}"
        assert r["held"] >= 0.97, f"the lit glass stays warm: {r}"
        assert r["other"] <= 0.09, f"little but the mullions is left bright beside it: {r}"
