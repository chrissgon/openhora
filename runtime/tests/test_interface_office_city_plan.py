"""Tests of the city's plan v2 (CITY-LOOK, CL2a): `office/city/plan.js` (a port of Habblaud's city geometry, faa1a01, with the plan of neighbours in a block, in row
pairs; CITY-LOOK CC) and `office/city/sizes.js` (the one size table of the decor). The licence notice and the `// Changes:` line of the port; where each project's building stands
(rows 1 and 2 modulo 3, the order of the pairs, the buildings of a row 384 px apart, the lots that tile each block, that adding a project moves none, the fill around them, the extents of the table of CC, `home`); `blocksIn` against a
brute-force scan, on plans and on slices; the key's reading of floors; the decor `compose.js` composes as the plan reads it (no piece meets a footprint, for no dress and
for every dress of the calendar, a row in `sizes.js` for every kind and variant, the plaza, the patio and the patio hooks; the placer's own invariant is in
test_interface_office_city_compose.py); the columns of a city project against `planBuilding`'s width. Offline: Node only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city_plan.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

CITY = st.REPO / "interface" / "js" / "office" / "city"

# ---- 1. the port's notice, and the purity of both files


def test_the_plan_keeps_the_licence_notice_and_both_files_are_pure():
    text = (CITY / "plan.js").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1
    assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, ")
    assert "shared/world/city.ts" in lines[1] and "client/src/world/city/layout.ts" in lines[1] and "MIT License, Copyright (c) 2026" in lines[1]
    assert "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
    assert lines[2].startswith("// Changes:") and "come in pairs (rows 3k + 1 and 3k + 2)" in lines[2] and "`pairOrder`" in lines[2] and "`placesOf`" in lines[2] and "`blocksIn`" in lines[2] and "compose.js" in lines[2] and "SIGN_DX" in lines[2]
    for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                   'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
        assert any(needle in line for line in lines), needle
    assert not re.search(r"https?://", text), "the source is named, never linked"
    body = [line for line in lines if "validate: allow english-only" not in line]
    assert not re.search(r"[\xe0-\xff]", "\n".join(body)), "an accented letter outside the copyright holder's name"
    sizes = (CITY / "sizes.js").read_text(encoding="utf-8")
    assert not sizes.startswith("// Ported") and "// Ported" not in sizes, "sizes.js is new code, not a port"
    for name, source in (("plan.js", text), ("sizes.js", sizes)):
        code = strip_js(source)
        for word in ("Math.random", "Date", "setTimeout", "setInterval", "document", "window", "performance", "localStorage"):
            assert word not in code, f"{name} holds {word}"

    def imports(source: str) -> set[str]:
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
        return set(re.findall(r"""(?:\bfrom\s*|^import\s+)["']([^"']+)["']""", code, flags=re.M))

    assert imports(text) == {"../art/api.js", "../hash.js"}, "office/city imports nothing from office/art/city"
    assert imports(sizes) == set()
    gone = ("blockOrder", "cellKind", "cellGate", "cellSeed", "GARDEN_KINDS", "export const CELL")
    for word in gone:
        assert word not in text, f"{word} is gone with the garden cells"


# ---- 2. the plan

PLAN = r"""
import { cityPlan, pairOrder, placesOf, blocksIn, sliceOf, paintReachOf, isWide, FILL, LOT, BLOCK_SIZE, BLOCK_STRIDE, SIDEWALK, PARCEL_MARGIN, NEIGHBOUR, GARDEN_MAX, PATIO_PART, PATIO_NEED } from "@JS@/office/city/plan.js";
const out = {};
const mk = (n, cols = 3, floors) => cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: typeof cols === "function" ? cols(i) : cols, floors: floors && floors(i) })));
const local = (f) => f.x - f.b.x * BLOCK_STRIDE.x;
const tally = (list) => list.map((f) => [f.b.x, f.b.y, local(f), f.w]);
out.first = pairOrder(12).map((p) => [p.bx, p.k]);
out.again = JSON.stringify(pairOrder(200).slice(0, 12)) === JSON.stringify(pairOrder(12)) && pairOrder(0).length === 0;
out.places = tally(cityPlan([4, 3, 3, 5, 3, 4].map((c, i) => ({ id: "p" + i, cols: c }))).buildings);
out.sizes = {};
for (const n of [0, 1, 2, 3, 6, 12, 20, 60]) { const p = mk(n); out.sizes[n] = [p.blocks.length, p.extent.w, p.extent.h]; }
out.stride = [BLOCK_SIZE.w, BLOCK_SIZE.h, BLOCK_STRIDE.x, BLOCK_STRIDE.y, FILL.x, FILL.y, LOT.w];
out.parts = [PARCEL_MARGIN, NEIGHBOUR, GARDEN_MAX, PATIO_PART, PATIO_NEED];
// the mixes of widths every property below is read over
const MIXES = [[3], [4], [5], [6], [7], [8], [9], [10], [11], [12], [3, 4, 5, 6, 7, 8, 9, 10, 11, 12], [4, 3, 3, 5, 3, 4], [3, 4, 5, 8, 9, 13, 14]];
const mixed = (mix, n) => mk(n, (i) => mix[i % mix.length]);
// adding a project at the end moves no building
out.moved = [];
for (const mix of MIXES) {
  let prev = [];
  for (let n = 0; n <= 60; n++) {
    const now = tally(mixed(mix, n).buildings);
    if (JSON.stringify(now.slice(0, prev.length)) !== JSON.stringify(prev)) out.moved.push([mix, n]);
    prev = now;
  }
}
// rows, gaps, lots and patios
out.bad = [];
let rows = 0, gaps = 0, gardens = 0, patios = 0, lone = 0;
for (const mix of MIXES) for (const n of [1, 2, 3, 6, 20, 60]) {
  const p = mixed(mix, n), note = (what, ...v) => out.bad.push([what, mix.join(), n, ...v]);
  const kinds = { project: 0, park: 0, square: 0 };
  for (const b of p.blocks) kinds[b.kind]++;
  for (const f of p.buildings) {
    if (![1, 2].includes(((f.b.y % 3) + 3) % 3) || f.b.x < 0 || (f.b.x === 0 && f.b.y === 0)) note("row", f.b);
    if (f.y !== f.b.y * BLOCK_STRIDE.y + 32 || f.h !== 464 || local(f) < 32 || local(f) + f.w + 32 > BLOCK_SIZE.w) note("foot", f.id);
    if (!(p.range.bx0 <= f.b.x - 1 && p.range.bx1 >= f.b.x + 1 && p.range.by0 <= f.b.y - 3 && p.range.by1 >= f.b.y + 3)) note("around", f.id);
    const mine = p.lots.filter((l) => l.patio === f.id);
    const wants = f.w / 256 <= 12 ? 1 : 0;
    if (mine.length !== wants || mine.some((l) => l.w < PATIO_NEED || l.x !== f.x + f.w + PARCEL_MARGIN || l.b.x !== f.b.x || l.b.y !== f.b.y)) note("patio", f.id, mine.length);
    patios += mine.length;
    if (!wants) { lone++; if (local(f) !== (BLOCK_SIZE.w - f.w) / 2 || p.buildings.some((g) => g !== f && g.b.x === f.b.x && g.b.y === f.b.y)) note("wide alone", f.id); }
  }
  if (!(p.range.bx0 <= -1 && p.range.bx1 >= 1 && p.range.by0 <= -3 && p.range.by1 >= 3)) note("square around");
  const project = new Set(p.buildings.map((f) => f.b.x + "," + f.b.y));
  if (kinds.square !== 1 || kinds.project !== project.size) note("kinds", kinds);
  if (p.blocks.length !== (p.range.bx1 - p.range.bx0 + 1) * (p.range.by1 - p.range.by0 + 1) || !p.blocks.every((b, i) => p.index.get(b.b.x + "," + b.b.y) === i)) note("index");
  if (p.extent.x !== p.blocks[0].x - SIDEWALK || p.extent.y !== p.blocks[0].y - SIDEWALK) note("extent");
  for (const blk of p.blocks) {
    const lots = p.lots.filter((l) => l.b.x === blk.b.x && l.b.y === blk.b.y);
    if (!lots.every((l, i) => l.y === blk.y && l.h === blk.h && l.w > 0 && l.x === (i ? lots[i - 1].x + lots[i - 1].w : blk.x)) || lots.reduce((s, l) => s + l.w, 0) !== blk.w) note("tile", blk.b);
    if (new Set(lots.map((l) => l.seed)).size !== lots.length) note("seeds", blk.b);
    if (blk.kind !== "project") continue;
    rows++;
    const here = p.buildings.filter((f) => f.b.x === blk.b.x && f.b.y === blk.b.y);
    if (here.length > 3 || !here.every((f, i) => i === 0 || (gaps++, f.x - (here[i - 1].x + here[i - 1].w) === 384))) note("gap", blk.b, here.map((f) => f.x));
    if (here[0] && here[0].w < 3328 && here[0].x !== blk.x + 32) note("west edge", blk.b);
    const built = lots.filter((l) => l.kind === "built");
    if (JSON.stringify(built.map((l) => l.project)) !== JSON.stringify(here.map((f) => f.id))) note("built", blk.b);
    for (const l of lots.filter((l) => l.kind === "garden")) {
      gardens++;
      if (l.w < 320 || l.w > GARDEN_MAX + PATIO_PART + 16 || !(l.nth >= 0 && l.nth < here.length) || (l.patio !== undefined && l.patio !== here[l.nth].id)) note("garden", blk.b, l);
      // only a garden with a patio is under 640 px
      if (l.w < 640 && l.patio === undefined) note("narrow", blk.b, l);
    }
  }
}
out.counts = { rows, gaps, gardens, patios, lone };
// the maintainer's request as a number (2026-12-24): buildings close together. At 3 columns every building has a neighbour within 384 px wall to wall, but for the
// first of a new pair of rows
const gapOf = (a, b) => Math.hypot(Math.max(0, a.x - b.x - b.w, b.x - a.x - a.w), Math.max(0, a.y - b.y - b.h, b.y - a.y - a.h));
out.apart = [];
for (let n = 2; n <= 20; n++) { const p = mk(n); const far = p.buildings.filter((f) => !p.buildings.some((g) => g !== f && gapOf(f, g) <= 384)); if (far.length) out.apart.push([n, far.map((f) => f.id)]); }
out.box3 = [mk(3).home.w, mk(3).home.h];
// home is the box of all buildings
{
  out.home = [1, 2, 6, 20].every((n) => { const p = mk(n, (i) => 3 + (i % 4)), f = p.buildings, x = Math.min(...f.map((g) => g.x)), y = Math.min(...f.map((g) => g.y));
    return JSON.stringify(p.home) === JSON.stringify({ x, y, w: Math.max(...f.map((g) => g.x + g.w)) - x, h: Math.max(...f.map((g) => g.y + g.h)) - y }); });
  out.noHome = mk(0).home;
}
// lots: the built parcel, the patio's garden and the gardens after it, by columns, for one building
out.lots = {};
for (const c of [3, 4, 8, 9, 10, 11, 12, 13, 14, 30]) {
  const p = cityPlan([{ id: "x", cols: c }]);
  const f = p.buildings[0], here = p.lots.filter((l) => l.b.x === f.b.x && l.b.y === f.b.y);
  out.lots[c] = { kinds: here.map((l) => l.kind[0]).join(""), widths: here.map((l) => l.w), patio: here.map((l) => l.patio || null), w: f.w, wide: f.wide };
}
{
  const p = mk(0), sq = p.lots.filter((l) => l.b.x === 0 && l.b.y === 0);
  out.square = sq.map((l) => [l.kind, l.x, l.w]);
  out.parkLot = mk(3).lots.filter((l) => l.kind === "park").every((l) => l.w === 3456 && l.h === 592);
}
// blocksIn against a brute-force scan, on plans and on slices
{
  const p = mk(30, (i) => [3, 5, 9, 14][i % 4]);
  let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  const ext = p.extent, bad = [];
  const key = (list) => list.map((b) => b.b.x + "," + b.b.y).sort().join(";");
  const brute = (src, rect) => src.blocks.filter((b) => { const r = paintReachOf(b); return r.x < rect.x + rect.w && rect.x < r.x + r.w && r.y < rect.y + rect.h && rect.y < r.y + r.h; });
  for (let i = 0; i < 200; i++) {
    const rect = { x: ext.x - 500 + rnd() * (ext.w + 1000), y: ext.y - 500 + rnd() * (ext.h + 1000), w: 1 + rnd() * (i % 5 === 0 ? 9000 : 1200), h: 1 + rnd() * (i % 5 === 0 ? 6000 : 900) };
    if (key(blocksIn(p, rect)) !== key(brute(p, rect))) bad.push(["plan", rect]);
    const s = sliceOf(p, { x: rect.x - 3000, y: rect.y - 2000, w: rect.w + 6000, h: rect.h + 4000 });
    if (key(blocksIn(s, rect)) !== key(brute(s, rect))) bad.push(["slice", rect]);
    if (s.key !== p.key) bad.push(["key"]);
    if (!s.blocks.every((b, k) => s.index.get(b.b.x + "," + b.b.y) === k) || s.lots.some((l) => !s.index.has(l.b.x + "," + l.b.y)) || s.buildings.some((f) => !s.index.has(f.b.x + "," + f.b.y))) bad.push(["index", rect]);
  }
  out.blocksIn = bad.length;
  const probe = { x: 0, y: -1000, w: 300, h: 300 };
  const s = sliceOf(p, probe);
  out.slice = { n: s.blocks.length, small: s.blocks.length < p.blocks.length, range: s.range, same: key(blocksIn(p, probe)) === key(s.blocks) };
  out.empty = blocksIn(p, { x: ext.x - 9000, y: ext.y - 9000, w: 100, h: 100 }).length;
}
// floors: the key reads them, the plan carries them clamped, the extent and the places do not
{
  const a = mk(3, 3, () => 1), b = mk(3, 3, () => 2);
  out.floors = { keys: a.key !== b.key, same: mk(3, 3, () => 2).key === b.key, clamp: cityPlan([{ id: "a", floors: 9 }, { id: "b", floors: 0 }, { id: "c" }, { id: "d", floors: 2.7 }]).buildings.map((f) => f.floors),
    places: JSON.stringify(a.buildings.map((f) => [f.x, f.y])) === JSON.stringify(b.buildings.map((f) => [f.x, f.y])) };
}
out.row = placesOf([768, 768, 768, 768]).map((q) => [q.b.x, q.b.y, q.x]);
out.wide = [13, 14, 30].map((c) => [c, isWide(c)]);
out.wide14 = (() => { const w = cityPlan([{ id: "w", cols: 14 }]).buildings[0]; return [w.w, w.h, w.wide]; })();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_plan_places_neighbours_in_a_block_in_row_pairs_and_the_city_fills_around_them(tmp_path):
    o = run_node(tmp_path, PLAN)
    assert o["first"] == [[0, -1], [0, 0], [1, -1], [1, 0], [0, -2], [0, 1], [1, -2], [1, 1], [2, -1], [2, 0], [2, -2], [2, 1]], "the first 12 pairs of rows, literally: none west of the square"
    assert o["again"] is True, "asking for more pairs keeps the order of the first ones"
    assert o["places"] == [[0, -1, 32, 1024], [0, -2, 32, 768], [0, -2, 1184, 768], [0, -1, 1440, 1280], [0, -2, 2336, 768], [0, 1, 32, 1024]], "[block, x in the block, width] of 4, 3, 3, 5, 3 and 4 columns"
    assert o["row"] == [[0, -1, 32], [0, -2, 32], [0, -2, 1184], [0, -1, 1184]], "the third of three equal projects is the second's neighbour, and the fourth goes to the row with less built"
    assert o["stride"] == [3456, 592, 3600, 736, 1, 3, 1152]
    assert o["parts"] == [32, 384, 1280, 290, 320]
    assert o["sizes"] == {"0": [21, 10720, 5072], "1": [24, 10720, 5808], "2": [27, 10720, 6544], "3": [27, 10720, 6544], "6": [27, 10720, 6544], "12": [33, 10720, 8016],
                          "20": [44, 14320, 8016], "60": [85, 17920, 12432]}, "the blocks and extents at 3 columns"
    assert o["moved"] == [], "adding a project at the end moves no building"
    assert o["bad"] == [], "project rows are 1 or 2 modulo 3, a row's buildings 384 px apart, the lots tile each block, every building up to 12 columns has one patio garden"
    c = o["counts"]
    assert c["rows"] > 500 and c["gaps"] > 200 and c["gardens"] > 500 and c["patios"] > 500 and c["lone"] > 10, "the properties are read over every kind of row"
    assert o["apart"] == [[7, ["p6"]], [13, ["p12"]], [19, ["p18"]]], "only the first of a new pair of rows stands farther than 384 px from every other"
    assert o["box3"][0] <= 2100 and o["box3"][1] <= 1210, "three projects stand close together"
    assert o["home"] is True and o["noHome"] == {"x": 0, "y": 0, "w": 3456, "h": 592}, "home is the box of every building, block (0, 0) with none"
    want = {"3": ("bgg", [832, 1472, 1152]), "4": ("bgg", [1088, 1344, 1024]), "8": ("bg", [2112, 1344]), "9": ("bg", [2368, 1088]), "10": ("bg", [2624, 832]),
            "11": ("bg", [2880, 576]), "12": ("bg", [3136, 320]), "13": ("b", [3456]), "14": ("b", [3456]), "30": ("b", [3456])}
    for cols, (kinds, widths) in want.items():
        r = o["lots"][cols]
        assert (r["kinds"], r["widths"]) == (kinds, widths), f"{cols} columns"
        assert r["patio"] == ([None, "x", None][: len(kinds)] if len(kinds) > 1 else [None]), f"{cols} columns: the patio stands in the first garden"
    assert o["lots"]["13"]["wide"] is False and o["lots"]["14"]["wide"] is True and o["lots"]["30"]["w"] == 3328 and o["wide14"] == [3328, 464, True]
    assert o["square"] == [["wing", 0, 1152], ["plaza", 1152, 1152], ["wing", 2304, 1152]], "the square: a wing, the plaza, a wing"
    assert o["parkLot"] is True
    assert o["blocksIn"] == 0, "blocksIn equals a brute-force scan for 200 random rects, on plans and on slices"
    s = o["slice"]
    assert s["small"] and s["same"] and 0 < s["n"] <= 4, "a slice holds only the blocks its window reaches"
    assert o["empty"] == 0
    f = o["floors"]
    assert f["keys"] and f["same"] and f["places"], "the key changes with floors and no place does"
    assert f["clamp"] == [4, 1, 1, 2], "floors are 1 to 4"
    assert o["wide"] == [[13, False], [14, True], [30, True]]


# ---- 3. the decor

DECOR = r"""
import { ROWS } from "@JS@/office/dress/calendar.js";
import { cityPlan, LOT, MIN_COLS, SIGN_DX } from "@JS@/office/city/plan.js";
import { cityDecor } from "@JS@/office/city/compose.js";
import { sizeOf, SIZES, DRESS_ITEMS, DRESS_VARIANTS } from "@JS@/office/city/sizes.js";
const out = {};
const cols = [3, 4, 5, 8, 9, 13, 14, 3, 4, 6, 7, 4, 4, 3];
const plan = cityPlan(cols.map((c, i) => ({ id: "p" + i, cols: c })));
const ids = [null, ...ROWS.map((r) => r.id)];
out.ids = ids;
const meets = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
out.checks = {};
for (const id of ids) {
  const items = cityDecor(plan, id);
  let hits = 0, missing = 0, variants = 0;
  for (const it of items) {
    const s = sizeOf(it.kind, it.variant);
    if (!s) { missing++; continue; }
    if (it.variant) variants++;
    const r = { x: it.x - s.ax, y: it.y - s.ay, w: s.w, h: s.h };
    if (plan.buildings.some((f) => meets(r, f))) hits++;
  }
  out.checks[String(id)] = { n: items.length, hits, missing, variants, again: JSON.stringify(items) === JSON.stringify(cityDecor(plan, id)) };
}
const kinds = (id) => { const k = {}; for (const it of cityDecor(plan, id)) { const key = it.kind + (it.variant ? ":" + it.variant : ""); k[key] = (k[key] || 0) + 1; } return k; };
out.plain = kinds(null);
out.christmas = kinds("christmas");
out.june = kinds("june");
out.halloween = kinds("halloween");
out.summer = kinds("summer");
out.dressKeys = ROWS.every((r) => Object.prototype.hasOwnProperty.call(DRESS_ITEMS, r.id));
out.variantRows = Object.entries(DRESS_VARIANTS).every(([dress, byKind]) => Object.entries(byKind).every(([kind, v]) => v === dress && sizeOf(kind, v) !== null));
out.itemRows = Object.values(DRESS_ITEMS).every((p) => [...p.door, ...(p.yard ? [p.yard] : []), ...p.lawn, ...p.patio].every((i) => sizeOf(i.kind, i.variant) !== null));
out.kit = { tree: SIZES.tree.h / 37, lamp: SIZES.lamp.h / 37 };
out.feet = Object.entries(SIZES).every(([, r]) => r.ax >= 0 && r.ax < r.w && r.ay >= 0 && r.ay < r.h);
// the patio stands in the garden east of its building: 3 to 12 columns have one, 13 and more leave no lawn
{
  const one = (c) => cityPlan([{ id: "x", cols: c }]);
  const hooks = (c, dress) => cityDecor(one(c), dress).filter((i) => ["bonfire", "patioLine", "towel", "patio"].includes(i.kind)).map((i) => i.kind).sort();
  out.hooks = { june3: hooks(3, "june"), june12: hooks(12, "june"), june13: hooks(13, "june"), summer3: hooks(3, "summer"), summer13: hooks(13, "summer"), none3: hooks(3, null), none14: hooks(14, null) };
  const f = one(3).buildings[0], east = one(3).lots.find((l) => l.patio === f.id), patio = cityDecor(one(3), null).find((i) => i.kind === "patio");
  out.patioAt = [patio.x - 130 - east.x, patio.y - (f.y + f.h - 3)];
}
// the plaza: the fountain at the plaza lot's middle
{
  const p = cityPlan([]);
  const lot = p.lots.find((l) => l.kind === "plaza");
  const f = cityDecor(p, null).filter((i) => i.kind === "fountain");
  const s = SIZES.fountain;
  out.plaza = { n: f.length, centre: f.length ? [f[0].x - s.ax + s.w / 2 - (lot.x + LOT.w / 2), f[0].y - s.ay + s.h / 2 - (lot.y + LOT.h / 2)] : null };
}
// every building has its path and sign, and the sidewalks' trees and lamps keep 3 tiles from every door
{
  out.built = [plan.buildings.length, cityDecor(plan, null).filter((i) => i.kind === "path").length, cityDecor(plan, null).filter((i) => i.kind === "sign").length];
  const ring = (i) => plan.blocks.find((b) => i.x >= b.x - 32 && i.x < b.x + b.w + 32 && i.y >= b.y - 32 && i.y < b.y + b.h + 32);
  const doorsOf = (b) => plan.buildings.filter((f) => f.b.x === b.b.x && f.b.y === b.b.y).map((f) => f.x + 256);
  const sidewalk = cityDecor(plan, null).filter((i) => (i.kind === "lamp" || i.kind === "tree" || i.kind === "pine") && (i.y < ring(i).y || i.y >= ring(i).y + ring(i).h));
  out.doorClear = sidewalk.filter((i) => doorsOf(ring(i)).some((d) => Math.abs(i.x - d) < 48)).length;
}
// a project whose columns are unknown or too few counts as 3 columns, and its door, path and sign lie inside its built parcel
{
  const bad = [{ id: "a" }, { id: "b", cols: 0 }, { id: "c", cols: NaN }, { id: "d", cols: 1 }, { id: "e", cols: "x" }];
  const q = cityPlan(bad);
  out.minCols = { min: MIN_COLS, widths: q.buildings.map((f) => f.w) };
  const one = cityPlan([{ id: "u" }]);
  const f = one.buildings[0];
  const lot = one.lots.find((l) => l.project === "u");
  const inside = (i) => i.x >= lot.x && i.x <= lot.x + lot.w;
  const mine = cityDecor(one, null).filter((i) => i.y > f.y + f.h && inside(i));
  out.unknown = { w: f.w, door: f.x + 256 < f.x + f.w, path: mine.filter((i) => i.kind === "path").every((i) => i.x < f.x + f.w), sign: mine.filter((i) => i.kind === "sign").every(inside) };
}
// the sign stands 60 px east of the door and meets no hedge (m8)
{
  const one = cityPlan([{ id: "u", cols: 4 }]);
  const f = one.buildings[0];
  const items = cityDecor(one, null);
  const box = (i) => { const s = sizeOf(i.kind, i.variant); return { x: i.x - s.ax, y: i.y - s.ay, w: s.w, h: s.h }; };
  const sign = items.find((i) => i.kind === "sign");
  out.sign = { dx: sign.x - (f.x + 256), signDx: SIGN_DX, hedgeHits: items.filter((i) => i.kind === "hedge" && meets(box(i), box(sign))).length };
}
console.log(JSON.stringify(out));
"""

CALENDAR = ["christmas", "carnival", "june", "halloween", "spring", "summer", "autumn", "winter"]


@needs_node
def test_the_decor_never_meets_a_footprint_and_every_piece_has_a_size_row(tmp_path):
    o = run_node(tmp_path, DECOR)
    assert o["ids"] == [None] + CALENDAR, "the calendar's dress ids"
    for dress, c in o["checks"].items():
        assert c["n"] > 500 and c["hits"] == 0 and c["missing"] == 0, f"{dress}: no decor rect meets a footprint and every piece has a row in sizes.js"
        assert c["again"] is True, f"{dress}: the same input gives the same output"
    assert o["checks"]["christmas"]["variants"] > 0 and o["checks"]["halloween"]["variants"] > 0 and o["checks"]["null"]["variants"] == 0
    assert o["dressKeys"] is True and o["variantRows"] is True and o["itemRows"] is True, "every dress has its items, every variant and item has a row"
    assert abs(o["kit"]["tree"] - 1.3) < 0.02 and abs(o["kit"]["lamp"] - 0.97) < 0.02, "against the 37 px figure the tree is 1.3 figures tall and the lamp 0.97 (the boxes themselves are the kit's pictures: test_interface_office_city_world_art)"
    assert o["feet"] is True
    for kind in ("lamp", "tree", "pine", "bench", "bush", "flowers", "hedge", "rock", "parasol", "fountain", "path", "sign", "patio"):
        assert o["plain"].get(kind, 0) > 0, f"the undressed city has {kind}"
    assert o["plain"]["fountain"] == 1 and o["plain"]["path"] == o["plain"]["sign"] == o["built"][0] == o["built"][1] == o["built"][2], "one fountain, and a path and a sign for each building"
    assert "lamp:christmas" in o["christmas"] and "sign:christmas" in o["christmas"] and o["christmas"].get("snowman", 0) > 0 and "lamp" not in o["christmas"], "every lamp and sign takes the dress's variant"
    assert "lamp:halloween" in o["halloween"] and o["halloween"]["lantern"] > 0 and o["halloween"].get("tombstone", 0) > 0, "Halloween's tombstones stand on the park lawns (W2-57)"
    assert o["june"]["bonfire"] == o["june"]["patioLine"] > 0 and o["summer"]["towel"] > 0 and o["summer"]["sunflower"] > 0
    h = o["hooks"]
    assert h["june3"] == ["bonfire", "patio", "patioLine"] and h["june12"] == ["bonfire", "patio", "patioLine"] and h["summer3"] == ["patio", "towel"], "the east hooks stand with a patio"
    assert h["june13"] == [] and h["summer13"] == [] and h["none14"] == [] and h["none3"] == ["patio"], "and not without one: a building of 13 columns or more takes its row (m5)"
    assert o["patioAt"] == [0, 0], "the patio stands at the west edge of the garden east of its building, 3 px above the building's south edge"
    assert o["plaza"]["n"] == 1 and o["plaza"]["centre"] == [0, 0], "the fountain's box is centred on the plaza lot"
    assert o["doorClear"] == 0, "no tree or lamp of a sidewalk within 3 tiles of a door"


@needs_node
def test_a_project_with_unknown_columns_counts_as_three_and_its_yard_stays_in_its_parcel(tmp_path):
    o = run_node(tmp_path, DECOR)
    m = o["minCols"]
    assert m["min"] == 3 and m["widths"] == [768] * 5, "a missing, zero, invalid or too small cols is 3: 768 px"
    u = o["unknown"]
    assert u["w"] == 768 and u["door"] is True and u["path"] is True and u["sign"] is True, "the door, path and sign lie inside the building's parcel"


@needs_node
def test_the_sign_stands_sixty_east_of_the_door_and_meets_no_hedge(tmp_path):
    o = run_node(tmp_path, DECOR)
    assert o["sign"] == {"dx": 60, "signDx": 60, "hedgeHits": 0}, "the sign stands 60 px east of the door, clear of the lanterns, and meets no hedge"


# ---- 4. the columns of a city project against planBuilding's width

COLS = r"""
import { cityProjects } from "@JS@/app/models/city.js";
import { planBuilding } from "@JS@/office/building/plan.js";
import { cityPlan } from "@JS@/office/city/plan.js";
const out = { rows: [] };
for (let n = 0; n <= 26; n++) {
  const agents = [{ name: "planning" }, ...Array.from({ length: n }, (_, i) => ({ name: "agent" + i, pack: "area" + i }))];
  const entry = { id: "p", name: "P", config: { accepted: true } };
  const [project] = cityProjects([entry], { p: { agents: { agents } } });
  const plan = planBuilding(Array.from({ length: n }, (_, i) => ({ key: "area" + i, desks: 1 })));
  out.rows.push([n, project.cols, plan.w, project.cols * 256]);
}
const [unread] = cityProjects([{ id: "q", name: "Q", config: { accepted: true } }], {});
const [refused] = cityProjects([{ id: "r", name: "R", config: { accepted: false } }], { r: { agents: { agents: [{ name: "x" }] } } });
out.unread = unread.cols === undefined;
out.refused = refused.cols === undefined;
out.planCols = cityPlan([{ id: "a", cols: out.rows[5][1] }]).buildings[0].w;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_city_projects_columns_make_the_interiors_width(tmp_path):
    constants = (st.REPO / "interface" / "js" / "office" / "building" / "constants.js").read_text(encoding="utf-8")
    model = (st.REPO / "interface" / "js" / "app" / "models" / "city.js").read_text(encoding="utf-8")
    core = re.search(r"export const CORE_COLS = (\d+);", constants)
    assert core and f"const CORE_COLS = {core.group(1)};" in model, "the model's copy of the core's columns is the building's"
    o = run_node(tmp_path, COLS)
    assert [r[0] for r in o["rows"]] == list(range(27))
    for n, cols, width, px in o["rows"]:
        assert cols == 2 + max(1, -(-n // 2)) and px == width, f"{n} areas: cols * 256 is planBuilding's width"
    assert o["unread"] is True and o["refused"] is True, "a project whose agents are not read has no cols: the plan counts it as 3"
    assert o["planCols"] == o["rows"][5][1] * 256, "the footprint of the plan is that width"


@needs_node
def test_the_pairs_of_rows_are_the_lightest_ones_however_few_were_asked_before(tmp_path):
    """The order is kept between calls: a small city asked first must not leave a later, larger one with pairs out of order, or with a lighter pair skipped."""
    out = run_node(tmp_path, r"""
import { pairOrder, BLOCK_STRIDE, RING_A } from "@JS@/office/city/plan.js";
const weigh = (bx, k) => { const a = (bx * BLOCK_STRIDE.x) / RING_A, c = Math.abs((3 * k + 1.5) * BLOCK_STRIDE.y); return [Math.max(a, c), Math.hypot(a, c)]; };
const all = [];
for (let bx = 0; bx <= 200; bx++) for (let k = -200; k <= 200; k++) { const [w, d] = weigh(bx, k); all.push({ bx, k, w, d }); }
all.sort((p, q) => p.w - q.w || p.d - q.d || p.bx - q.bx || p.k - q.k);
const lightest = all.slice(0, 200).map((p) => p.bx + "," + p.k);
const bad = [];
// the smaller number first, in this module's first calls
for (const n of [1, 2, 7, 12, 40, 200]) {
  const got = pairOrder(n), w = got.map((p) => weigh(p.bx, p.k)[0]);
  if (got.length !== n || w.some((v, i) => i && v < w[i - 1])) bad.push(["a weight decreases", n]);
  if (got.some((p, i) => p.bx + "," + p.k !== lightest[i])) bad.push(["not the lightest", n]);
}
console.log(JSON.stringify(bad));
""")
    assert out == [], out
