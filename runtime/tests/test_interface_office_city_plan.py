"""Tests of the city's plan (CITY-WORLD, CW1): `office/city/plan.js` (a port of Habblaud's city geometry, faa1a01) and `office/city/sizes.js` (the one size
table of the decor). The licence notice and the `// Changes:` line of the port; the blocks' order; where each project's building stands (span, skipped lots as
gardens, wide projects, the footprint's offset); the extents and aspects of the spec's table; the decor `compose.js` composes (CITY-LOOK CL1) as the plan reads it
(no piece meets a footprint, for no dress and for every dress of the calendar, a row in `sizes.js` for every kind and variant, the garden cells, the plaza, the patio
and the patio hooks; the placer's own invariant is in test_interface_office_city_compose.py); the columns of a city project against `planBuilding`'s width.
Offline: Node only.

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
    assert lines[2].startswith("// Changes:") and "weighted rings" in lines[2] and "72 by 37 tiles" in lines[2] and "compose.js" in lines[2] and "SIGN_DX" in lines[2]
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

    assert imports(text) == {"../art/api.js", "../hash.js"}
    assert imports(sizes) == set()


# ---- 2. the plan

PLAN = r"""
import { cityPlan, blockOrder, spanOf, isWide, LOT, BLOCK_STRIDE, FOOT_OFFSET, SIDEWALK } from "@JS@/office/city/plan.js";
const out = {};
const mk = (n, cols = 4) => cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols })));
out.order = blockOrder(12).map((b) => [b.x, b.y]);
out.orderBig = blockOrder(300).slice(0, 12).map((b) => [b.x, b.y]);
out.lot = [LOT.w, LOT.h, BLOCK_STRIDE.x, BLOCK_STRIDE.y];
const empty = mk(0);
out.empty = { blocks: empty.blocks.length, lots: empty.lots.map((l) => [l.i, l.plaza, l.garden, l.project]), buildings: empty.buildings.length, extent: empty.extent };
out.sizes = {};
for (const n of [1, 3, 6, 10, 15, 20, 30, 60]) { const p = mk(n); out.sizes[n] = [p.blocks.length, p.extent.w, p.extent.h]; }
out.aspects = [];
for (let n = 3; n <= 60; n++) { const e = mk(n).extent; out.aspects.push(e.w / e.h); }
out.phone = [];
for (let n = 1; n <= 20; n++) { const e = mk(n).extent; out.phone.push([e.w / 16 <= 390, e.h / 16 <= 660]); }
out.span = [3, 4, 5, 8, 9, 13].map((c) => [c, spanOf(c), mk(1, c).buildings[0].span]);
out.wide = [13, 14, 30].map((c) => [c, isWide(c)]);
// a span-2 project cannot stand in block (0, 0): its lots are gardens; it takes lots 0 and 1 of the next block
{
  const p = cityPlan([{ id: "a", cols: 5 }, { id: "b", cols: 3 }]);
  out.skip = {
    buildings: p.buildings.map((f) => [f.id, f.b.x, f.b.y, f.i, f.span]),
    gardens: p.lots.filter((l) => l.garden).map((l) => [l.b.x, l.b.y, l.i]),
    plaza: p.lots.filter((l) => l.plaza).map((l) => [l.b.x, l.b.y, l.i]),
    lots: p.lots.map((l) => [l.b.x, l.b.y, l.i, l.project]),
  };
}
// a span-3 project after a span-1: the rest of the block is garden and it moves on
{
  const p = cityPlan([{ id: "a", cols: 3 }, { id: "b", cols: 3 }, { id: "c", cols: 3 }, { id: "d", cols: 9 }]);
  out.move = p.buildings.map((f) => [f.id, f.b.x, f.b.y, f.i, f.span]);
  out.moveGardens = p.lots.filter((l) => l.garden).map((l) => [l.b.x, l.b.y, l.i]);
}
// a wide project takes a block of its own
{
  const p = cityPlan([{ id: "a", cols: 3 }, { id: "w", cols: 14 }, { id: "b", cols: 3 }]);
  const wide = p.buildings.find((f) => f.id === "w");
  out.wide14 = { w: wide.w, h: wide.h, span: wide.span, wide: wide.wide, block: [wide.b.x, wide.b.y], i: wide.i,
    others: p.buildings.filter((f) => f.id !== "w").map((f) => [f.id, f.b.x, f.b.y, f.i, f.wide]),
    sameBlock: p.buildings.filter((f) => f.b.x === wide.b.x && f.b.y === wide.b.y).length,
    lots: p.lots.filter((l) => l.b.x === wide.b.x && l.b.y === wide.b.y).map((l) => l.project) };
  out.footOffset = p.buildings.map((f) => { const lot = p.lots.find((l) => l.b.x === f.b.x && l.b.y === f.b.y && l.i === f.i); return [f.x - lot.x, f.y - lot.y, f.w, f.h]; });
}
// the footprint's width is cols * 256; the extent is the blocks grown by the sidewalk
{
  const p = mk(5, 6);
  out.foot = p.buildings.map((f) => f.w);
  const x0 = Math.min(...p.blocks.map((b) => b.x)), y0 = Math.min(...p.blocks.map((b) => b.y));
  out.extentGrown = [p.extent.x === x0 - SIDEWALK, p.extent.y === y0 - SIDEWALK];
  out.keys = [p.key, mk(5, 6).key, mk(5, 7).key, mk(6, 6).key];
  out.same = JSON.stringify(p) === JSON.stringify(mk(5, 6));
  out.order = out.order;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_plan_places_the_projects_in_ring_order(tmp_path):
    o = run_node(tmp_path, PLAN)
    assert o["order"] == [[0, 0], [0, 1], [0, -1], [0, 2], [0, -2], [0, 3], [0, -3], [1, 0], [-1, 0], [1, 1], [-1, 1], [-1, -1]], "the first 12 blocks, literally (2.2)"
    assert o["orderBig"] == o["order"], "asking for more blocks keeps the order of the first ones"
    assert o["lot"] == [1152, 592, 3600, 736], "a lot is 72 by 37 tiles and a block's stride is 225 by 46"
    e = o["empty"]
    assert e["blocks"] == 1 and e["buildings"] == 0 and e["lots"] == [[0, False, True, None], [1, True, False, None], [2, False, True, None]], "no project: block (0, 0), the plaza is its middle lot"
    assert e["extent"] == {"x": -32, "y": -32, "w": 3520, "h": 656}
    s = o["sizes"]
    assert s == {"1": [1, 3520, 656], "3": [2, 3520, 1392], "6": [3, 3520, 2128], "10": [4, 3520, 2864], "15": [6, 3520, 4336], "20": [7, 3520, 5072],
                 "30": [11, 10720, 5072], "60": [21, 10720, 5072]}, "the blocks and extents of 2.2's table"
    assert all(0.65 <= a <= 2.6 for a in o["aspects"]), "the aspect stays in [0.65, 2.6] for 3 to 60 projects"
    assert round(s["20"][1] / s["20"][2], 2) == 0.69 and round(s["15"][1] / s["15"][2], 2) == 0.81 and round(s["30"][1] / s["30"][2], 2) == 2.11
    assert all(w and h for w, h in o["phone"]), "up to 20 projects fit whole on the phone at 1/16 (390 by 660)"
    assert o["span"] == [[3, 1, 1], [4, 1, 1], [5, 2, 2], [8, 2, 2], [9, 3, 3], [13, 3, 3]], "span 1, 2 and 3 at 4, 5, 8, 9 and 13 columns"
    assert o["wide"] == [[13, False], [14, True], [30, True]]
    k = o["skip"]
    assert k["buildings"] == [["a", 0, 1, 0, 2], ["b", 0, 1, 2, 1]], "the span-2 project takes lots 0 and 1 of block (0, 1); the next takes what is left"
    assert [0, 0, 0] in k["gardens"] and [0, 0, 2] in k["gardens"], "a span-2 project does not fit block (0, 0): the lots it skipped are gardens"
    assert k["plaza"] == [[0, 0, 1]]
    assert [0, 1, 2, "a"] not in k["lots"] and [0, 1, 0, "a"] in k["lots"] and [0, 1, 1, "a"] in k["lots"], "its two lots are both its own"
    assert o["move"][:3] == [["a", 0, 0, 0, 1], ["b", 0, 0, 2, 1], ["c", 0, 1, 0, 1]]
    assert o["move"][3] == ["d", 0, -1, 0, 3], "a span-3 project after what is left of block (0, 1) goes to the next block's first lot"
    assert [0, 1, 1] in o["moveGardens"] and [0, 1, 2] in o["moveGardens"], "the lots it skipped are gardens"
    w = o["wide14"]
    assert w["w"] == 3328 and w["h"] == 464 and w["span"] == 3 and w["wide"] is True and w["i"] == 0, "a wide footprint is clamped to 3328 by 464"
    assert w["block"] != [0, 0] and w["sameBlock"] == 1 and w["lots"] == ["w", "w", "w"], "a wide project is alone in a block of its own, never block (0, 0)"
    assert [x[0] for x in w["others"]] == ["a", "b"] and all(not x[4] for x in w["others"])
    assert all(f[0] == 64 and f[1] == 32 for f in o["footOffset"]), "the footprint stands at the lot's origin plus (64, 32)"
    assert o["foot"] == [1536] * 5
    assert o["extentGrown"] == [True, True], "the extent is the blocks' rect grown by the sidewalk"
    assert o["keys"][0] == o["keys"][1] and len(set(o["keys"])) == 3 and o["same"] is True, "the key hashes the plan: equal for equal input, different for another"


# ---- 3. the decor

DECOR = r"""
import { ROWS } from "@JS@/office/dress/calendar.js";
import { cityPlan, cellKind, cellSeed, cellGate, GARDEN_KINDS, CELL, LOT, MIN_COLS, SIGN_DX } from "@JS@/office/city/plan.js";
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
// every dress of the calendar is a key of the dress items, every variant a row of the table
out.dressKeys = ROWS.every((r) => Object.prototype.hasOwnProperty.call(DRESS_ITEMS, r.id));
out.variantRows = Object.entries(DRESS_VARIANTS).every(([dress, byKind]) => Object.entries(byKind).every(([kind, v]) => v === dress && sizeOf(kind, v) !== null));
out.itemRows = Object.values(DRESS_ITEMS).every((p) => [...p.door, ...(p.yard ? [p.yard] : []), ...p.lawn, ...p.patio].every((i) => sizeOf(i.kind, i.variant) !== null));
// the kit's sizes (M1, CITY-LOOK 4): the boxes of the pictures the kit draws
out.kit = { tree: SIZES.tree.h / 37, lamp: SIZES.lamp.h / 37 };
out.feet = Object.entries(SIZES).every(([, r]) => r.ax >= 0 && r.ax < r.w && r.ay >= 0 && r.ay < r.h);

// the east hooks stand only with a patio: cols 3 has 320 px free in a lot, cols 4 has 64
{
  const one = (c) => cityPlan([{ id: "x", cols: c }]);
  const hooks = (c, dress) => cityDecor(one(c), dress).filter((i) => ["bonfire", "patioLine", "towel", "patio"].includes(i.kind)).map((i) => i.kind).sort();
  out.hooks = { june3: hooks(3, "june"), june4: hooks(4, "june"), summer3: hooks(3, "summer"), summer4: hooks(4, "summer"), none3: hooks(3, null) };
}
// the garden lot: 15 cells, kinds, gates, tall decor
{
  const p = cityPlan([{ id: "x", cols: 3 }]);
  const lot = p.lots.find((l) => l.garden);
  const items = cityDecor(p, null).filter((i) => i.x >= lot.x && i.x < lot.x + LOT.w && i.y >= lot.y && i.y < lot.y + LOT.h);
  out.garden = { kinds: Array.from({ length: 15 }, (_, c) => cellKind(lot.seed, c)),
    gates: Array.from({ length: 15 }, (_, c) => cellGate(c)) };
  const tall = items.filter((i) => i.kind === "tree" || i.kind === "pine");
  out.tall = { n: tall.length, corners: tall.every((i) => (i.x - lot.x) % CELL.w === 0 && (i.y - lot.y) % CELL.h === 0 && i.x > lot.x && i.y > lot.y) };
  const edges = items.filter((i) => i.kind === "hedge" || (i.kind === "flowers" && [18, 564].includes(i.y - lot.y)));
  out.edgeYs = [...new Set(edges.map((i) => i.y - lot.y))].sort((a, b) => a - b);
  out.middleEdge = edges.filter((i) => i.y - lot.y > CELL.h - 40 && i.y - lot.y < CELL.h + 40).length;
  // gates: every cell on the top and the bottom rows has a gap in its edge row at x 80 to 144 of the cell, where no hedge or bed stands
  out.gateGap = edges.filter((i) => { const r = sizeOf(i.kind, i.variant); const x0 = (i.x - r.ax - lot.x) % CELL.w, x1 = x0 + r.w; return x0 < 144 && x1 > 80; }).length;
}
// the kinds: fixed seeds, lots that differ, and every kind in a city (M1)
{
  out.fixed = [1, 12345, 4000000000].map((s) => Array.from({ length: 15 }, (_, c) => cellKind(s, c)));
  out.cellSeed = [cellSeed(3, 4), cellSeed(0, 14)];
  const city = cityPlan(Array.from({ length: 12 }, (_, i) => ({ id: "p" + i, cols: i % 2 ? 7 : 4 })));
  const gardens = city.lots.filter((l) => l.garden);
  const seqs = gardens.map((l) => Array.from({ length: 15 }, (_, c) => cellKind(l.seed, c)));
  out.kindsOfCity = { lots: gardens.length, distinct: new Set(seqs.map((q) => q.join())).size, kinds: [...new Set(seqs.flat())].sort(), allKinds: [...GARDEN_KINDS].sort() };
}
// the plaza: the fountain at the lot's middle
{
  const p = cityPlan([]);
  const lot = p.lots.find((l) => l.plaza);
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
// a project whose columns are unknown or too few counts as 3 columns, and its door, path and sign lie inside its lot (M2)
{
  const bad = [{ id: "a" }, { id: "b", cols: 0 }, { id: "c", cols: NaN }, { id: "d", cols: 1 }, { id: "e", cols: "x" }];
  const q = cityPlan(bad);
  out.minCols = { min: MIN_COLS, widths: q.buildings.map((f) => f.w), spans: q.buildings.map((f) => f.span) };
  const one = cityPlan([{ id: "u" }]);
  const f = one.buildings[0];
  const lot = one.lots.find((l) => l.project === "u");
  const inside = (i) => i.x >= lot.x && i.x <= lot.x + LOT.w;
  const mine = cityDecor(one, null).filter((i) => i.y > f.y + f.h && inside(i));
  out.unknown = { w: f.w, span: f.span, door: f.x + 256 < f.x + f.w, path: mine.filter((i) => i.kind === "path").every((i) => i.x < f.x + f.w), sign: mine.filter((i) => i.kind === "sign").every(inside) };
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
    for kind in ("lamp", "tree", "pine", "bench", "bush", "flowers", "hedge", "rock", "parasol", "planter", "fountain", "path", "sign", "patio"):
        assert o["plain"].get(kind, 0) > 0, f"the undressed city has {kind}"
    assert o["plain"]["fountain"] == 1 and o["plain"]["path"] == o["plain"]["sign"] == o["built"][0] == o["built"][1] == o["built"][2], "one fountain, and a path and a sign for each building"
    assert "lamp:christmas" in o["christmas"] and "sign:christmas" in o["christmas"] and o["christmas"].get("snowman", 0) > 0 and "lamp" not in o["christmas"], "every lamp and sign takes the dress's variant"
    assert "lamp:halloween" in o["halloween"] and o["halloween"]["lantern"] > 0
    assert o["june"]["bonfire"] == o["june"]["patioLine"] > 0 and o["summer"]["towel"] > 0 and o["summer"]["sunflower"] > 0
    h = o["hooks"]
    assert h["june3"] == ["bonfire", "patio", "patioLine"] and h["summer3"] == ["patio", "towel"], "the east hooks stand with a patio"
    assert h["june4"] == [] and h["summer4"] == [] and h["none3"] == ["patio"], "and not without one (m5)"
    assert o["doorClear"] == 0, "no tree or lamp of a sidewalk within 3 tiles of a door"


@needs_node
def test_a_garden_lot_has_fifteen_cells_with_gates_on_the_sidewalk_rows_and_tall_decor_on_corners_only(tmp_path):
    o = run_node(tmp_path, DECOR)
    g = o["garden"]
    assert set(g["kinds"]) <= {"park", "pond", "orchard", "cafe"}
    assert o["fixed"][0] == ["pond", "cafe", "cafe", "pond", "orchard", "cafe", "orchard", "pond", "orchard", "orchard", "park", "orchard", "park", "cafe", "park"], "a cell's kind is fixed by its seed"
    assert o["fixed"][1][:4] == ["cafe", "park", "cafe", "park"] and o["fixed"][2][:4] == ["orchard", "pond", "orchard", "orchard"]
    assert o["cellSeed"] == [3 * 16 + 4, 14], "a cell's seed is lotSeed * 16 + cell"
    k = o["kindsOfCity"]
    assert k["lots"] >= 2 and k["distinct"] == k["lots"], "no two garden lots of a city have the same kinds (M1)"
    assert k["kinds"] == k["allKinds"], "all four kinds appear in a city"
    assert g["gates"] == ["n"] * 5 + [None] * 5 + ["s"] * 5, "gates north on the top row, south on the bottom row, none in the middle"
    assert o["tall"]["n"] == 4 and o["tall"]["corners"] is True, "round trees and pines only on interior cell corners, 4 for the lot (R3-M6)"
    assert o["edgeYs"] == [18, 564], "edge hedges on the top row's north edge and the bottom row's south edge only"
    assert o["middleEdge"] == 0, "the middle row has no edge hedge: it touches no sidewalk"
    assert o["gateGap"] == 0, "the gate leaves a gap in the hedge of the cell's edge"
    assert o["plaza"]["n"] == 1 and o["plaza"]["centre"] == [0, 0], "the fountain's box is centred on the plaza lot"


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
def test_a_project_with_unknown_columns_counts_as_three_and_its_yard_stays_in_its_lot(tmp_path):
    o = run_node(tmp_path, DECOR)
    m = o["minCols"]
    assert m["min"] == 3 and m["widths"] == [768] * 5 and m["spans"] == [1] * 5, "a missing, zero, invalid or too small cols is 3: 768 px, one lot"
    u = o["unknown"]
    assert u["w"] == 768 and u["span"] == 1 and u["door"] is True and u["path"] is True and u["sign"] is True, "the door, path and sign lie inside the building's lot"


@needs_node
def test_the_sign_stands_sixty_east_of_the_door_and_meets_no_hedge(tmp_path):
    o = run_node(tmp_path, DECOR)
    assert o["sign"] == {"dx": 60, "signDx": 60, "hedgeHits": 0}, "the sign stands 60 px east of the door, clear of the lanterns, and meets no hedge"
