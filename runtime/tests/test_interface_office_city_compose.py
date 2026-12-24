"""Tests of the city's composer (CITY-LOOK, CL1 and CL2a): `interface/js/office/city/compose.js` (the placer, and the decor of a block composed from a slice of the
plan: the sidewalks, the plaza, the park lawns, the side gardens and the built parcel). The invariant of the no-overlap rule (3.6) for no dress and for every dress of the calendar, on plans of 0, 1, 3, 6, 20 and 60
projects with columns 3, 4, 5, 8, 9, 13 and 14: the keep-outs and their owners, no two pieces meeting, the tree exception, the foot inside the block's ring, a row in
`sizes.js` for every piece, the same plan and dress giving the same list; the sign at the door + 60; the six Halloween lanterns and the two Christmas snowmen of a
3-column building all placed; an owner meeting its own keep-out and a non-owner never. The pairs the maintainer saw overlap (a snowman on the path, a lantern on the
sign, the lamp, the tree and the bench across the street) are absent. Offline: Node only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city_compose.py
"""
from __future__ import annotations

import re

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

CITY = st.REPO / "interface" / "js" / "office" / "city"

# The checker is written apart from the composer: it recomputes the keep-outs from the plan and the items, and reads the rows of the size table.
CHECK = r"""
import { ROWS } from "@JS@/office/dress/calendar.js";
import { cityPlan, SIDEWALK, LOT } from "@JS@/office/city/plan.js";
import { blockDecor, cityDecor, createPlacer } from "@JS@/office/city/compose.js";
import { sizeOf, SIZES, DRESS_ITEMS } from "@JS@/office/city/sizes.js";
const IDS = [null, ...ROWS.map((r) => r.id)];
const grow = (r, n) => ({ x: r.x - n, y: r.y - n, w: r.w + 2 * n, h: r.h + 2 * n });
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const gap = (a, b) => Math.max(a.x - (b.x + b.w), b.x - (a.x + a.w), a.y - (b.y + b.h), b.y - (a.y + a.h));
const area = (r) => r.w * r.h;
const inter = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
const isTree = (k) => k === "tree" || k === "pine";
const rectOf = (it) => { const r = sizeOf(it.kind, it.variant); return { x: it.x - r.ax, y: it.y - r.ay, w: r.w, h: r.h }; };
const baseOf = (it) => { const r = sizeOf(it.kind, it.variant); return { x: it.x - r.bw / 2, y: it.y - 3, w: r.bw, h: 6 }; };

/** every violation of rules 1 to 3 in a plan's decor for a dress */
function violations(plan, dress) {
  // the plan's decor block by block, composed once: the memo does not hold a plan of 60 projects, so asking again would compose it again
  const decor = plan.blocks.map((b) => blockDecor(plan, b.b, dress)), items = decor.flatMap((d) => d.items), bad = [];
  const keeps = [];
  for (const f of plan.buildings) {
    const blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y), door = f.x + 256, bottom = f.y + f.h;
    keeps.push({ cls: "building", rect: { x: f.x, y: f.y, w: f.w, h: f.h } });
    keeps.push({ cls: "approach", door, rect: { x: door - 20, y: bottom, w: 40, h: blk.y + blk.h + SIDEWALK - bottom } });
  }
  for (const it of items) if (it.kind === "patio" || it.kind === "fountain") keeps.push({ cls: it.kind, self: it, rect: rectOf(it) });
  const solid = [];
  for (const it of items) {
    const row = sizeOf(it.kind, it.variant);
    if (!row) { bad.push(["norow", it]); continue; }
    const near = grow(rectOf(it), 2);
    for (const k of keeps) {
      if (k.self === it) continue;
      if (k.cls === "approach" && it.kind === "path" && it.x === k.door) continue;
      if (row.on && row.on.includes(k.cls)) continue;
      if (meets(near, k.rect)) bad.push(["keepout:" + k.cls, it]);
    }
    if (!plan.blocks.some((b) => it.x >= b.x - SIDEWALK && it.x < b.x + b.w + SIDEWALK && it.y >= b.y - SIDEWALK && it.y < b.y + b.h + SIDEWALK)) bad.push(["foot", it]);
    if (it.kind !== "path" && it.kind !== "patio") solid.push(it);
  }
  solid.sort((a, b) => rectOf(a).x - rectOf(b).x);
  for (let i = 0; i < solid.length; i++) {
    const a = solid[i], ra = rectOf(a);
    for (let j = i + 1; j < solid.length && rectOf(solid[j]).x < ra.x + ra.w + 2; j++) {
      const b = solid[j], rb = rectOf(b);
      if (gap(ra, rb) >= 2) continue;
      if (isTree(a.kind) && isTree(b.kind) && gap(baseOf(a), baseOf(b)) >= 4 && Math.abs(a.y - b.y) >= 8 && inter(ra, rb) <= 0.4 * Math.min(area(ra), area(rb))) continue;
      bad.push(["pair", a, b]);
    }
  }
  bad.push(...onTheGround(decor));
  return { n: items.length, bad };
}
/** pieces on a path, a round plaza, a lake's walk or water, a bed, a deck or a tree bed, without a row that says they may (`on`, `rim`) */
function onTheGround(decor) {
  const bad = [];
  const inAny = (parts, x, y, m = 0) => parts.some(([cx, cy, rx, ry]) => ((x - cx) / (rx + m)) ** 2 + ((y - cy) / (ry + m)) ** 2 < 1);
  const samples = (r) => { const out = []; for (let i = 0; i <= 4; i++) for (let j = 0; j <= 4; j++) out.push([r.x + 0.01 + (r.w - 0.02) * i / 4, r.y + 0.01 + (r.h - 0.02) * j / 4]); return out; };
  const nearOf = (parts, r) => parts.some(([cx, cy, rx, ry]) => cx + rx + 6 > r.x && cx - rx - 6 < r.x + r.w && cy + ry + 6 > r.y && cy - ry - 6 < r.y + r.h);
  for (const { features, items } of decor) {
    const rects = [], rings = [], waters = [], rounds = [];
    for (const f of features) {
      if (f.f === "paths") { for (const [x, y, w, h] of f.rects) rects.push(["path", { x, y, w, h }]); rounds.push(...f.rounds); }
      else if (f.f === "bed" || f.f === "deck" || f.f === "treebed") rects.push([f.f, f]);
      else if (f.f === "walk") rings.push(f);
      else if (f.f === "pond") waters.push(f);
    }
    for (const it of items) {
      if (it.kind === "path" || it.kind === "patio") continue;
      const row = sizeOf(it.kind, it.variant), near = grow(rectOf(it), 2), may = (cls) => row.on && row.on.includes(cls);
      for (const [cls, r] of rects) if (!may(cls) && meets(near, r)) bad.push(["ground:" + cls, it]);
      if (!nearOf(rounds, near) && !rings.some((f) => nearOf(f.outer, near)) && !waters.some((f) => nearOf(f.parts, near))) continue;
      const pts = samples(near);
      if (!may("path") && pts.some(([x, y]) => inAny(rounds, x, y))) bad.push(["ground:round", it]);
      if (!may("path")) for (const f of rings) if (pts.some(([x, y]) => inAny(f.outer, x, y) && !inAny(f.inner, x, y))) bad.push(["ground:walk", it]);
      if (!may("pond")) for (const f of waters) if (pts.some(([x, y]) => inAny(f.parts, x, y, row.rim ? 0 : 6) && !inAny(f.island, x, y))) bad.push(["ground:water", it]);
    }
  }
  return bad;
}
const colsOf = (n, shift) => { const c = [3, 4, 5, 8, 9, 13, 14]; return Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: c[(i + shift) % c.length] })); };
const one = (cols) => cityPlan([{ id: "x", cols }]);
"""


def test_the_composer_is_a_ported_file_with_its_notice_and_is_pure():
    text = (CITY / "compose.js").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1
    assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, ") and "client/src/world/city/layout.ts" in lines[1]
    assert "MIT License, Copyright (c) 2026" in lines[1] and "validate: allow english-only" in lines[1]
    assert lines[2].startswith("// Changes: per-block composition with features and a placer; park and garden templates, the square's wings, dress slots and tree rows are new")
    assert "`blockDecor` (layout.ts:418) is a different function of the same name" in lines[2]
    for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                   'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
        assert any(needle in line for line in lines), needle
    assert not re.search(r"https?://", text)
    body = [line for line in lines if "validate: allow english-only" not in line]
    assert not re.search(r"[\xe0-\xff]", "\n".join(body)), "an accented letter outside the copyright holder's name"
    code = strip_js(text)
    for word in ("Math.random", "Date", "setTimeout", "setInterval", "document", "window", "performance", "localStorage", "requestAnimationFrame", "fetch"):
        assert not re.search(rf"\b{re.escape(word)}\b", code), f"compose.js uses {word}"
    imports = set(re.findall(r"""\bfrom\s*["']([^"']+)["']""", re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)))
    assert imports == {"../art/api.js", "../art/core/rng.js", "../hash.js", "./plan.js", "./sizes.js", "./templates.js"}
    # props.js carries its own notice and the line the spec gives
    props = (st.REPO / "interface" / "js" / "office" / "art" / "city" / "props.js").read_text(encoding="utf-8").splitlines()
    assert props[1].startswith("// Ported from habblaud") and "client/src/world/render/props.ts" in props[1]
    assert props[2].startswith("// Changes: benchSprite, parasolSprite (as `cafeTable`), bushSprite and rockSprite re-expressed on PixelBuf (aliased; the shadow ellipse by rows; the canopy's `Painter` is the PixelBuf itself); one still picture each, so a bench has no facing")


# The invariant over every plan and dress is one long Node run (a minute and more), past the runner's limit: it is split by plan size and by thirds of the dresses.
# The plans of 20 and of 60 projects are a run for each shift of their column widths: each entry holds its sizes and shifts.
SIZES_OF_PLANS = {"small": ([0, 1, 3, 6], [0, 1, 2]), "20a": ([20], [0]), "20b": ([20], [1]), "20c": ([20], [2]), "60a": ([60], [0]), "60b": ([60], [1]), "60c": ([60], [2])}


@needs_node
@pytest.mark.parametrize("third", [0, 1, 2])
@pytest.mark.parametrize("group", list(SIZES_OF_PLANS))
def test_no_two_pieces_meet_and_no_piece_stands_where_it_is_not_owed_for_no_dress_and_every_dress(tmp_path, group, third):
    out = run_node(tmp_path, CHECK + r"""
const sizes = @SIZES@, shifts = @SHIFTS@, mine = IDS.slice(@THIRD@ * 3, @THIRD@ * 3 + 3);
const res = { ids: IDS, mine: mine.length, runs: 0, bad: [], minItems: 1e9 };
for (const n of sizes) for (const shift of shifts) {
  if (n === 0 && shift > 0) continue;
  const plan = cityPlan(colsOf(n, shift));
  for (const id of mine) {
    const r = violations(plan, id);
    res.runs++; res.minItems = Math.min(res.minItems, r.n);
    for (const b of r.bad.slice(0, 2)) res.bad.push([n, shift, id, b[0], b[1], b[2] || null]);
  }
}
// the layout of the step's own spec: cols 3, 4, 5, 3, 8, 4
const own = cityPlan([3, 4, 5, 3, 8, 4].map((c, i) => ({ id: "p" + i, cols: c })));
res.own = mine.map((id) => violations(own, id).bad.length);
console.log(JSON.stringify(res));
""".replace("@SIZES@", str(SIZES_OF_PLANS[group][0])).replace("@SHIFTS@", str(SIZES_OF_PLANS[group][1])).replace("@THIRD@", str(third)))
    assert out["ids"] == [None, "christmas", "carnival", "june", "halloween", "spring", "summer", "autumn", "winter"], "9 dresses, in thirds of 3"
    sizes, shifts = SIZES_OF_PLANS[group]
    plans = sum(1 if n == 0 else len(shifts) for n in sizes)
    assert out["mine"] == 3 and out["runs"] == 3 * plans, f"{plans} plans and 3 dresses"
    assert out["bad"] == [], "no keep-out is met by a piece that does not own it, no two pieces meet, no foot is in a street"
    assert out["own"] == [0] * 3, "and the step's own layout is clean for every dress"
    assert out["minItems"] > 100


@needs_node
def test_the_same_plan_and_dress_give_the_same_list_and_every_piece_has_a_row(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = cityPlan([3, 4, 5, 3, 8, 4].map((c, i) => ({ id: "p" + i, cols: c })));
const { sliceOf } = await import("@JS@/office/city/plan.js");
const res = {};
for (const id of IDS) {
  const a = cityDecor(plan, id), b = cityDecor(plan, id);
  res[String(id)] = { same: JSON.stringify(a) === JSON.stringify(b), rows: a.every((it) => sizeOf(it.kind, it.variant) !== null), ints: a.every((it) => Number.isInteger(it.x) && Number.isInteger(it.y) && Number.isInteger(it.seed) && it.seed >= 0), n: a.length };
}
// an unknown dress is the plain one
res.unknown = JSON.stringify(cityDecor(plan, "nope")) === JSON.stringify(cityDecor(plan, null));
// a block alone is its share of the whole
const blk = plan.blocks.find((b) => b.kind === "project"), alone = blockDecor(plan, blk, "halloween");
const inRing = (it) => it.x >= blk.x - SIDEWALK && it.x < blk.x + blk.w + SIDEWALK && it.y >= blk.y - SIDEWALK && it.y < blk.y + blk.h + SIDEWALK;
const whole = cityDecor(plan, "halloween");
let sliceEqual = false;
// the block's items, in the order cityDecor lists them, are the block's own slice of the whole
let from = 0; for (const b of plan.blocks) { const n = blockDecor(plan, b, "halloween").items.length; if (b === blk) { sliceEqual = JSON.stringify(whole.slice(from, from + n)) === JSON.stringify(alone.items); } from += n; }
const sliced = blockDecor(sliceOf(plan, { x: blk.x, y: blk.y, w: blk.w, h: blk.h }), blk, "halloween");
res.share = alone.items.every(inRing) && alone.features.some((f) => f.f !== "shadow") && JSON.stringify(sliced.features) === JSON.stringify(alone.features) && sliceEqual;
console.log(JSON.stringify(res));
""")
    for key, v in out.items():
        if key in ("unknown", "share"):
            assert v is True, key
        else:
            assert v["same"] and v["rows"] and v["ints"] and v["n"] > 100, key


@needs_node
def test_the_pairs_the_maintainer_saw_overlap_are_gone(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = cityPlan([3, 4, 5, 3, 8, 4].map((c, i) => ({ id: "p" + i, cols: c })));
const hits = (items, ka, kb, g = 0) => { let n = 0; const A = items.filter((i) => i.kind === ka), B = items.filter((i) => i.kind === kb); for (const a of A) for (const b of B) if (a !== b && gap(rectOf(a), rectOf(b)) < g) n++; return n; };
const xmas = cityDecor(plan, "christmas"), hal = cityDecor(plan, "halloween"), plain = cityDecor(plan, null), summer = cityDecor(plan, "summer");
console.log(JSON.stringify({
  snowmanPath: hits(xmas, "snowman", "path"), snowmanSign: hits(xmas, "snowman", "sign"), snowmen: xmas.filter((i) => i.kind === "snowman" && plan.buildings.some((f) => i.y === f.y + f.h + 84 && i.x >= f.x - 256 && i.x <= f.x + f.w)).length,
  lanternSign: hits(hal, "lantern", "sign"), lanternPath: hits(hal, "lantern", "path"), lanterns: hal.filter((i) => i.kind === "lantern").length,
  lampPath: hits(plain, "lamp", "path"), benchTree: hits(plain, "bench", "tree"), benchLamp: hits(plain, "bench", "lamp"), hedgeTree: hits(plain, "hedge", "tree"),
  pumpkinFlowers: hits(hal, "pumpkin", "flowers"), sunflowerHedge: hits(summer, "sunflower", "hedge"), snowmanPathGrown: hits(xmas, "snowman", "path", 2),
}));
""")
    for key in ("snowmanPath", "snowmanSign", "lanternSign", "lanternPath", "lampPath", "benchTree", "benchLamp", "hedgeTree", "pumpkinFlowers", "sunflowerHedge", "snowmanPathGrown"):
        assert out[key] == 0, key
    assert out["snowmen"] == 12 and out["lanterns"] == 36, "two snowmen and six lanterns for each of the six buildings"


@needs_node
def test_the_sign_stands_at_door_plus_sixty_and_the_dress_items_of_a_three_column_building_are_all_placed(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = one(3), f = plan.buildings[0], blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y), door = f.x + 256;
const res = { f: [f.w, f.floors], door };
for (const id of IDS) {
  const r = blockDecor(plan, blk, id), items = r.items;
  const dressKinds = new Set(["lantern", "snowman", "pumpkin", "sunflower"]);
  res[String(id)] = {
    sign: items.filter((i) => i.kind === "sign").map((i) => i.x - door),
    dressed: items.filter((i) => dressKinds.has(i.kind)).length,
    droppedDress: r.dropped.filter((i) => dressKinds.has(i.kind)).length,
    lanternsAt: items.filter((i) => i.kind === "lantern").map((i) => [i.x - door, i.y - (f.y + f.h)]).sort((a, b) => a[0] - b[0] || a[1] - b[1]),
    snowmenAt: items.filter((i) => i.kind === "snowman" && i.y === f.y + f.h + 84).map((i) => i.x - door).sort((a, b) => a - b),
    pumpkinsAt: items.filter((i) => i.kind === "pumpkin" && i.y === f.y + f.h + 84).map((i) => i.x - door).sort((a, b) => a - b),
    sunflowersY: [...new Set(items.filter((i) => i.kind === "sunflower").map((i) => i.y - (f.y + f.h)))],
    pathAt: items.filter((i) => i.kind === "path").map((i) => i.x - door),
    frontHedges: items.filter((i) => i.kind === "hedge" && i.y === f.y + f.h + 30).length,
    droppedHedges: r.dropped.filter((i) => i.kind === "hedge").length,
  };
}
console.log(JSON.stringify(res));
""")
    assert out["f"] == [768, 1]
    for dress, r in ((k, v) for k, v in out.items() if k not in ("f", "door")):
        assert r["sign"] == [60], f"{dress}: the sign stands at door + 60"
        assert r["pathAt"] == [0], dress
        assert r["droppedDress"] == 0, f"{dress}: every dress item of a 3-column building is placed"
    assert out["halloween"]["lanternsAt"] == [[-35, 24], [-35, 54], [-35, 84], [35, 24], [35, 54], [35, 84]], "six lanterns, door ± 35, 24, 54 and 84 under the south edge"
    assert out["christmas"]["snowmenAt"] == [-96, 96], "the two snowmen stand in the yard slots nearest the door, west and east, never on the path"
    assert out["halloween"]["pumpkinsAt"] == [-160, -96, 96, 160], "four pumpkins in the yard slots, door outwards, west then east"
    assert out["summer"]["dressed"] == 5 and out["summer"]["sunflowersY"] == [52]
    assert out["summer"]["frontHedges"] == out["null"]["frontHedges"] > 0 and out["summer"]["droppedHedges"] == out["null"]["droppedHedges"], "the sunflowers stand under the front hedge row and take none of its hedges"
    for dress in ("christmas", "halloween", "june"):
        assert out[dress]["frontHedges"] >= out["null"]["frontHedges"] - 1, f"{dress}: the sign at door + 60 may take one front hedge, no dress item takes another"
    assert out["null"]["dressed"] == 0 and out["june"]["dressed"] == 0


@needs_node
def test_a_planted_tenth_snowman_is_dropped_and_never_overlapped(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const placer = createPlacer({ keepouts: [] });
const at = (i) => ({ kind: "snowman", variant: null, x: 100 + 64 * i, y: 200, seed: i });
const nine = Array.from({ length: 9 }, (_, i) => placer.place(at(i)));
const tenth = placer.place({ kind: "snowman", variant: null, x: 100 + 64 * 4 + 10, y: 203, seed: 9 });
const tenthAlt = placer.place({ kind: "snowman", variant: null, x: 100 + 64 * 4, y: 200, seed: 10 }, { alternatives: [{ x: 100 + 64 * 9, y: 200 }] });
const rects = placer.items.map(rectOf);
let touching = 0; for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) if (gap(rects[i], rects[j]) < 2) touching++;
console.log(JSON.stringify({ nine, tenth, tenthAlt, items: placer.items.length, dropped: placer.dropped.map((d) => [d.x, d.y]), touching, last: placer.items[placer.items.length - 1].x }));
""")
    assert out["nine"] == [True] * 9
    assert out["tenth"] is False, "a snowman on top of another is dropped"
    assert out["tenthAlt"] is True and out["last"] == 100 + 64 * 9, "or takes its next listed spot"
    assert out["dropped"] == [[100 + 64 * 4 + 10, 203]] and out["touching"] == 0 and out["items"] == 10


@needs_node
def test_a_snowman_planted_in_a_real_yard_is_dropped_and_the_dropped_list_holds_only_what_is_finally_missing(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = one(3), f = plan.buildings[0], blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y);
const real = blockDecor(plan, blk, "christmas");
const placer = createPlacer({ keepouts: [] });
const standing = real.items.filter((i) => i.kind !== "path" && i.kind !== "patio");
for (const it of standing) placer.place(it);
const snow = real.items.filter((i) => i.kind === "snowman" && i.y === f.y + f.h + 84);
const planted = [];
for (const s of snow) for (const [dx, dy] of [[0, 0], [6, 3], [-10, -2], [20, 0]]) planted.push(placer.place({ kind: "snowman", variant: null, x: s.x + dx, y: s.y + dy, seed: 1 }));
const rects = placer.items.map(rectOf);
let touching = 0; for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) if (gap(rects[i], rects[j]) < 2 && !(isTree(placer.items[i].kind) && isTree(placer.items[j].kind))) touching++;
// the pool: a refused slot is made up by the next one, and the dropped list holds only the places never filled
const open = blockDecor(plan, blk, "christmas");
const droppedSnow = open.dropped.filter((i) => i.kind === "snowman" && i.y === f.y + f.h + 84).length;
console.log(JSON.stringify({ snow: snow.length, planted, items: placer.items.length, standing: standing.length, touching, droppedSnow, realDropped: real.dropped.length }));
""")
    assert out["snow"] == 2 and out["planted"] == [False] * 8, "a snowman on, beside or over a real yard's snowman is refused"
    assert out["items"] == out["standing"] and out["touching"] == 0
    assert out["droppedSnow"] == 0, "both yard places are filled, so no snowman is reported dropped"


@needs_node
def test_a_yard_slot_the_placer_refuses_is_made_up_by_the_next_and_is_not_counted_dropped(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = one(8), f = plan.buildings[0], blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y);
const r = blockDecor(plan, blk, "summer");
const sun = r.items.filter((i) => i.kind === "sunflower").length;
console.log(JSON.stringify({ sun, droppedSun: r.dropped.filter((i) => i.kind === "sunflower").length, bad: violations(plan, "summer").bad.length }));
""")
    assert out["sun"] == 5 and out["droppedSun"] == 0 and out["bad"] == 0


@needs_node
def test_an_owner_meets_its_own_keepout_and_a_non_owner_never(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const ko = (rect, owner, parts) => ({ rect, owner, ...(parts ? { parts, margin: 6 } : {}) });
const approach = ko({ x: 100, y: 300, w: 40, h: 100 }, "approach:b1");
const patio = ko({ x: 400, y: 100, w: 260, h: 170 }, "patio:b1");
const treebed = ko({ x: 800, y: 100, w: 48, h: 48 }, "treebed:t1");
const pond = ko({ x: 1000, y: 100, w: 100, h: 60 }, "pond:q1", [[1050, 130, 30, 10]]);
const P = () => createPlacer({ keepouts: [approach, patio, treebed, pond] });
const at = (kind, x, y, variant = null) => ({ kind, variant, x, y, seed: 1 });
const res = {};
let p = P(); res.pathOwner = p.place(at("path", 120, 380), { owner: "approach:b1" });
p = P(); res.pathNone = p.place(at("path", 120, 380));
p = P(); res.pathOther = p.place(at("path", 120, 380), { owner: "approach:b2" });
p = P(); res.lampOnApproach = p.place(at("lamp", 120, 380), { owner: "approach:b1" }) ;
p = P(); res.lampOnApproachBare = p.place(at("lamp", 120, 380));
p = P(); res.parasolOnPatio = p.place(at("parasol", 500, 200)); res.lampOnPatio = p.place(at("lamp", 600, 200));
p = P(); res.bonfireOnPatio = p.place(at("bonfire", 520, 220)); res.towelOnApproach = p.place(at("towel", 120, 380));
p = P(); res.treeOnTreebed = p.place(at("tree", 824, 140)); res.pineOnTreebed = p.place(at("pine", 824, 140));
p = P(); res.bushRimOutsideWater = p.place(at("bush", 1030, 160)); res.bushInWater = p.place(at("bush", 1050, 135)); res.benchOnPondRect = p.place(at("bench", 1030, 160));
p = P(); res.rockInWater = p.place(at("rock", 1040, 140));
p = P(); res.nearApproach = p.place(at("flowers", 150, 380)); res.clearOfApproach = p.place(at("flowers", 190, 380));
// the owner's exemption is for its own keep-out only
p = P(); res.ownerOtherKeepout = p.place(at("path", 500, 200), { owner: "approach:b1" });
// a foot outside the bounds is refused
const q = createPlacer({ bounds: { x: 0, y: 0, w: 100, h: 100 } }); res.inBounds = q.place(at("lamp", 50, 50)); res.outBounds = q.place(at("lamp", 100, 50)); res.outBoundsY = q.place(at("lamp", 50, -1));
console.log(JSON.stringify(res));
""")
    assert out["pathOwner"] is True and out["pathNone"] is False and out["pathOther"] is False, "the path stands on its own approach and on no other keep-out"
    assert out["lampOnApproach"] is True and out["lampOnApproachBare"] is False, "an owner is exempt from its own keep-out whatever the kind"
    assert out["parasolOnPatio"] is True and out["lampOnPatio"] is True, "a parasol and a lamp are on the patio's list (CW7: the patio's two posts)"
    assert out["bonfireOnPatio"] is True and out["towelOnApproach"] is False, "the patio hooks stand on the patio only"
    assert out["treeOnTreebed"] is True and out["pineOnTreebed"] is False, "a tree may stand on a tree bed, a pine may not"
    assert out["bushRimOutsideWater"] is True and out["bushInWater"] is False and out["benchOnPondRect"] is False, "a rim kind may touch a pond's margin but not its water"
    assert out["rockInWater"] is False
    assert out["nearApproach"] is False and out["clearOfApproach"] is True, "a piece within 2 px of a keep-out is refused (half-open rects, grown by 2)"
    assert out["ownerOtherKeepout"] is False
    assert out["inBounds"] is True and out["outBounds"] is False and out["outBoundsY"] is False, "the foot is inside the block's ring, half-open"


@needs_node
def test_two_trees_may_overlap_a_little_when_their_bases_and_feet_are_apart_and_nothing_else_may(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const at = (kind, x, y) => ({ kind, variant: null, x, y, seed: 1 });
const pair = (a, b) => { const p = createPlacer(); p.place(a); return p.place(b); };
console.log(JSON.stringify({
  // 36 by 48 trees: bases 12 wide; 20 px apart and 9 px up: base gap 8, sprites overlap by 16 * 39 of 1728 (36 %)
  apart: pair(at("tree", 100, 200), at("tree", 120, 209)),
  // the same feet in y (|dy| < 8): refused
  sameRow: pair(at("tree", 100, 200), at("tree", 120, 204)),
  // bases closer than 4: refused
  bases: pair(at("tree", 100, 200), at("tree", 109, 209)),
  // overlap above 40 %: refused (a pine over a tree 10 px away and 9 up)
  deep: pair(at("tree", 100, 200), at("tree", 112, 209)),
  pineTree: pair(at("tree", 100, 200), at("pine", 126, 209)),
  // anything else keeps 2 px
  benchTree: pair(at("tree", 100, 200), at("bench", 118, 209)),
  clear: pair(at("tree", 100, 200), at("tree", 138, 200)),
  touching: pair(at("tree", 100, 200), at("tree", 137, 200)),
}));
""")
    assert out["apart"] is True and out["sameRow"] is False and out["bases"] is False and out["deep"] is False
    assert out["pineTree"] is True and out["benchTree"] is False
    assert out["clear"] is True and out["touching"] is False, "36 + 2 apart is clear, 36 + 1 is not"


@needs_node
def test_the_plaza_and_built_parcels_hold_what_they_should_and_the_yard_is_taken_door_outwards(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = one(5);
const kinds = {}; for (const it of cityDecor(plan, null)) kinds[it.kind] = (kinds[it.kind] || 0) + 1;
const f = plan.buildings[0], door = f.x + 256;
const xmas = cityDecor(plan, "christmas").filter((i) => i.kind === "snowman" && i.y === f.y + f.h + 84).map((i) => i.x - door);
const patio = cityDecor(plan, null).filter((i) => i.kind === "patio");
const solo = cityPlan([]);
const sd = cityDecor(solo, null); const fountain = sd.filter((i) => i.kind === "fountain");
// the sidewalks: slots every 96 from x = 48, a lamp where k mod 4 = 2, no slot within 48 of a door
const blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y), items = cityDecor(plan, null);
const north = items.filter((i) => i.x >= blk.x && i.x < blk.x + blk.w && i.y < blk.y && i.y >= blk.y - 32 && (i.kind === "lamp" || i.kind === "tree" || i.kind === "pine")).sort((a, b) => a.x - b.x);
const slots = north.map((i) => (i.x - blk.x - 48) / 96);
console.log(JSON.stringify({ kinds, xmas, patioN: patio.length, fountain: fountain.length, slotsInt: slots.every(Number.isInteger), lampSlots: north.filter((i) => i.kind === "lamp").every((i) => ((i.x - blk.x - 48) / 96) % 4 === 2), lampsAreLamps: north.filter((i) => ((i.x - blk.x - 48) / 96) % 4 === 2).every((i) => i.kind === "lamp"), nearDoor: north.filter((i) => Math.abs(i.x - door) < 48).length, northN: north.length }));
""")
    k = out["kinds"]
    for kind in ("lamp", "tree", "pine", "bench", "hedge", "flowers", "path", "sign", "fountain", "parasol"):
        assert k.get(kind, 0) > 0, kind
    assert out["xmas"] == [-96, 96] and out["fountain"] == 1
    assert out["slotsInt"] and out["lampSlots"] and out["lampsAreLamps"] and out["nearDoor"] == 0, "sidewalk slots every 96 px, lamps at k mod 4 = 2, none within 48 of a door"
    assert out["northN"] >= 28, "a north sidewalk has a piece in nearly every one of its 36 slots"


@needs_node
def test_the_night_halos_of_a_street_lamp_sit_on_its_head_and_at_its_foot_for_all_three_lamps(tmp_path):
    """M1 of the review: the halos of `paintLightTile` were tuned to the old 80 px lamp and floated above the kit's 36 px lamp."""
    out = run_node(tmp_path, CHECK + r"""
import { paintLightTile } from "@JS@/office/lighting.js";
import { ambientAt } from "@JS@/office/daylight.js";
const res = {};
for (const v of [null, "christmas", "halloween"]) {
  const row = sizeOf("lamp", v), foot = { x: 300, y: 300 };
  const tile = paintLightTile({ ambient: ambientAt(23), lamps: [foot], spill: [], glows: [] }, { x: 0, y: 0, w: 2048, h: 2048 });
  const [pool, head] = tile.halos.slice().sort((a, b) => b.w - a.w);
  const rect = { x: foot.x - row.ax, y: foot.y - row.ay, w: row.w, h: row.h };
  res[String(v)] = {
    n: tile.halos.length,
    headInside: head.cx >= rect.x && head.cx < rect.x + rect.w && head.cy >= rect.y && head.cy < rect.y + rect.h,
    poolFromFoot: Math.abs(pool.cy - foot.y),
    poolX: pool.cx - foot.x,
  };
}
console.log(JSON.stringify(res));
""")
    for v, r in out.items():
        assert r["n"] == 2 and r["headInside"] is True, f"{v}: the head glow's centre lies inside the lamp's sprite"
        assert r["poolFromFoot"] <= 8 and r["poolX"] == 0, f"{v}: the pool is centred at the lamp's foot"


@needs_node
def test_a_blocks_decor_is_the_same_from_a_slice_of_one_a_slice_of_nine_and_the_whole_plan_and_stays_in_its_reach(tmp_path):
    """CL2a: `blockDecor(slice, b, dress)` is a pure function of its block; every item lies in the block's reach rect (the block grown by 72) and the reach rects never meet."""
    out = run_node(tmp_path, CHECK + r"""
import { sliceOf, blocksIn } from "@JS@/office/city/plan.js";
const plan = cityPlan([3, 4, 5, 8, 9, 13, 14, 3].map((c, i) => ({ id: "p" + i, cols: c })));
const res = { equal: [], outside: 0, meet: 0, again: true, nonProject: 0 };
const inside = (it, b) => it.x >= b.x - 72 && it.x < b.x + b.w + 72 && it.y >= b.y - 72 && it.y < b.y + b.h + 72;
for (const dress of [null, "christmas", "halloween"]) {
  const whole = new Map(plan.blocks.map((b) => [b.b.x + "," + b.b.y, JSON.stringify(blockDecor(plan, b.b, dress))]));
  for (const size of [1, 3, 9]) {
    let bad = 0;
    for (const centre of plan.blocks.slice(0, 40)) {
      const rect = { x: centre.x - (size - 1) * 1800, y: centre.y - (size - 1) * 368, w: centre.w + (size - 1) * 3600, h: centre.h + (size - 1) * 736 };
      const slice = sliceOf(plan, rect);
      for (const b of blocksIn(slice, rect)) if (JSON.stringify(blockDecor(slice, b.b, dress)) !== whole.get(b.b.x + "," + b.b.y)) bad++;
    }
    res.equal.push([String(dress), size, bad]);
  }
  for (const b of plan.blocks) { const d = blockDecor(plan, b.b, dress); for (const it of d.items) if (!inside(it, b)) res.outside++; if (JSON.stringify(blockDecor(plan, b, dress)) !== JSON.stringify(d)) res.again = false; }
}
const reach = (b) => ({ x: b.x - 72, y: b.y - 72, w: b.w + 144, h: b.h + 144 });
for (let i = 0; i < plan.blocks.length; i++) for (let j = i + 1; j < plan.blocks.length; j++) if (meets(reach(plan.blocks[i]), reach(plan.blocks[j]))) res.meet++;
console.log(JSON.stringify(res));
""")
    assert all(bad == 0 for _, _, bad in out["equal"]) and len(out["equal"]) == 9, "a block's decor does not depend on the slice it is asked from"
    assert out["outside"] == 0 and out["meet"] == 0 and out["again"] is True


@needs_node
def test_every_garden_of_every_width_holds_at_least_six_trees_with_and_without_a_dress(tmp_path):
    """CL2a (spec 11, 3.5 minima): 6 trees is the least any garden may hold. The narrowest is now the 320 px one that only the patio's lawn stands in."""
    out = run_node(tmp_path, CHECK + r"""
const rows = [];
for (const cols of [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]) for (const n of [1, 7]) {
  const plan = cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols })));
  for (const dress of [null, "christmas", "halloween"]) {
    const items = cityDecor(plan, dress);
    for (const lot of plan.lots.filter((l) => l.kind === "garden")) {
      const trees = items.filter((it) => (it.kind === "tree" || it.kind === "pine") && it.x >= lot.x && it.x < lot.x + lot.w && it.y >= lot.y + 28 && it.y <= lot.y + 568).length;
      rows.push([cols, String(dress), lot.w, trees]);
    }
  }
}
console.log(JSON.stringify({ rows }));
""")
    assert {w for _, _, w, _ in out["rows"]} >= {320, 1152, 1472}, "the narrowest and the widest gardens are read"
    assert all(n >= 6 for *_, n in out["rows"]), f"every garden holds at least 6 trees: {[r for r in out['rows'] if r[-1] < 6][:5]}"


@needs_node
def test_a_block_the_slice_does_not_hold_is_not_remembered_as_empty(tmp_path):
    """CL2a minor 1: a miss is answered empty and never kept, so the plan's answer for the same block later is whole."""
    out = run_node(tmp_path, CHECK + r"""
import { sliceOf, blocksIn } from "@JS@/office/city/plan.js";
const plan = cityPlan([4, 5, 8, 3, 9, 4].map((c, i) => ({ id: "p" + i, cols: c })));
const far = plan.blocks[plan.blocks.length - 1];
const cut = sliceOf(plan, { x: plan.blocks[0].x, y: plan.blocks[0].y, w: 10, h: 10 });
const miss = blockDecor(cut, far.b, null);
const whole = blockDecor(plan, far.b, null);
console.log(JSON.stringify({ missEmpty: miss.items.length === 0, whole: whole.items.length }));
""")
    assert out["missEmpty"] is True and out["whole"] > 0


def test_the_templates_are_pure_data_with_no_import():
    text = (CITY / "templates.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    code = strip_js(text)
    for word in ("Math.random", "Date", "setTimeout", "setInterval", "document", "window", "performance", "localStorage", "requestAnimationFrame", "fetch"):
        assert not re.search(rf"\b{re.escape(word)}\b", code), f"templates.js uses {word}"
    assert not re.search(r"(?m)^\s*import\b|\brequire\(", code)


TEMPLATES = r"""
import * as T from "@JS@/office/city/templates.js";
"""


@needs_node
def test_blocks_that_share_an_edge_differ_and_so_do_the_two_gardens_of_a_block(tmp_path):
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
let edge = 0, same = 0, lakes = 0, near = 0; const used = new Set(), gardens = new Set();
for (let x = -4; x <= 4; x++) for (let y = -4; y <= 4; y++) {
  const b = { x, y }; used.add(T.parkTemplate(b));
  if (T.parkTemplate(b) === T.parkTemplate({ x: x + 1, y }) || T.parkTemplate(b) === T.parkTemplate({ x, y: y + 1 })) edge++;
}
for (let x = -20; x <= 20; x++) for (let y = -20; y <= 20; y++) {
  const b = { x, y }, street = T.gardenTemplate(b, true), before = T.gardenTemplate(b, false);
  gardens.add(street); gardens.add(before);
  // the two kinds of garden of one block: never alike, never two lakes
  if (street === before) same++;
  if (street === "pondGarden" && before === "pondGarden") lakes++;
  // the garden at the street of the next block along a row, and of the other row of the pair (rows 3k + 1 and 3k + 2)
  if (street === T.gardenTemplate({ x: x + 1, y }, true) || (((y % 3) + 3) % 3 === 1 && street === T.gardenTemplate({ x, y: y + 1 }, true))) near++;
}
console.log(JSON.stringify({ edge, same, lakes, near, used: [...used].sort(), gardens: [...gardens].sort(), parks: Object.keys(T.PARKS).sort(), all: Object.keys(T.GARDENS).sort() }));
""")
    assert out["edge"] == 0 and out["same"] == 0 and out["lakes"] == 0
    assert out["near"] == 0, "a garden differs from a neighbour's"
    assert out["used"] == out["parks"] and len(out["used"]) == 5 and out["gardens"] == out["all"] and len(out["all"]) == 4


@needs_node
def test_the_patio_lawns_of_two_neighbours_differ(tmp_path):
    """Under 640 px of lawn a garden is not one of the four templates: it is the patio's lawn, in one of two looks, which neighbours of a row do not share."""
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
const same = [320, 448, 576].filter((W) => JSON.stringify(T.PATIO_LAWN(W, 0)) === JSON.stringify(T.PATIO_LAWN(W, 1)));
const plan = cityPlan([3, 3, 3, 3, 3].map((c, i) => ({ id: "p" + i, cols: c }))), home = plan.blocks.find((b) => b.kind === "project" && plan.lots.filter((l) => l.kind === "garden" && l.b.x === b.b.x && l.b.y === b.b.y).length === 3);
const lots = plan.lots.filter((l) => l.kind === "garden" && l.b.x === home.b.x && l.b.y === home.b.y);
const { features } = blockDecor(plan, home.b, null);
// what each lawn has of its own: the long bed of the second look
const beds = lots.map((l) => features.filter((f) => f.f === "bed" && f.x >= l.x && f.x < l.x + l.w).length);
console.log(JSON.stringify({ same, widths: lots.map((l) => l.w), beds }));
""")
    assert out["same"] == [] and out["widths"] == [320, 320, 320] and out["beds"] in ([0, 1, 0], [1, 0, 1]), out


@needs_node
def test_no_two_lakes_of_a_window_of_five_by_five_blocks_look_alike(tmp_path):
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
let repeats = 0;
for (let x0 = -7; x0 <= 3; x0++) for (let y0 = -7; y0 <= 3; y0++) {
  const seen = new Set();
  for (let x = x0; x < x0 + 5; x++) for (let y = y0; y < y0 + 5; y++) seen.add(T.lakeSig({ x, y }));
  if (seen.size !== 25) repeats++;
}
// and no outline comes back five rows down a column, the step at which a park template repeats
for (let x = -9; x <= 9; x++) for (let y = -9; y <= 9; y++) if (T.lakeSig({ x, y }) === T.lakeSig({ x, y: y + 5 })) repeats++;
const N = 60, raster = (parts) => Array.from({ length: N * N }, (_, i) => { const x = ((i % N) + 0.5) / N * 2 - 1, y = (Math.floor(i / N) + 0.5) / N * 2 - 1; return parts.some(([cx, cy, rx, ry]) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1); });
const shapes = Array.from({ length: 25 }, (_, s) => T.lakeShape(s));
const pics = shapes.map(raster);
let worst = 1;
for (let i = 0; i < 25; i++) for (let j = i + 1; j < 25; j++) {
  let diff = 0, union = 0;
  for (let k = 0; k < N * N; k++) { if (pics[i][k] || pics[j][k]) union++; if (pics[i][k] !== pics[j][k]) diff++; }
  worst = Math.min(worst, diff / union);
}
const inBox = shapes.every((parts) => parts.every(([cx, cy, rx, ry]) => cx - rx >= -1.001 && cx + rx <= 1.001 && cy - ry >= -1.001 && cy + ry <= 1.001));
console.log(JSON.stringify({ repeats, worst, inBox }));
""")
    assert out["repeats"] == 0 and out["inBox"] is True
    assert out["worst"] >= 0.06, out["worst"]


@needs_node
def test_every_pair_of_a_cluster_and_of_a_copses_lattice_is_taken_by_a_real_placer(tmp_path):
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
const kinds = ["tree", "pine"], jit = [-4, 0, 4];
const takes = (a, b) => { const p = createPlacer(); return p.place(a) && p.place(b); };
const at = (kind, x, y) => ({ kind, variant: null, x, y, seed: 1 });
const res = { cluster: 0, clusterRefused: 0, lattice: 0, latticeRefused: 0 };
const pairs = (offsets, key, mirrors) => {
  for (const m of mirrors) for (let i = 0; i < offsets.length; i++) for (let j = i + 1; j < offsets.length; j++) {
    const [ax, ay] = offsets[i], [bx, by] = offsets[j];
    if (Math.abs(ax - bx) > 100 || Math.abs(ay - by) > 60) continue;
    for (const ja of jit) for (const jb of jit) for (const ka of kinds) for (const kb of kinds) {
      res[key]++;
      if (!takes(at(ka, 500 + m * ax + ja, 500 + ay), at(kb, 500 + m * bx + jb, 500 + by))) res[key + "Refused"]++;
    }
  }
};
pairs(T.CLUSTER, "cluster", [1, -1]);
pairs(T.copseLattice(120, 60).filter((p) => p.inside).map((p) => [p.x, p.y]), "lattice", [1]);
console.log(JSON.stringify(res));
""")
    assert out["cluster"] >= 700 and out["lattice"] >= 700
    assert out["clusterRefused"] == 0 and out["latticeRefused"] == 0, out


@needs_node
def test_a_group_that_ends_below_its_minimum_keeps_nothing_and_leaves_its_places_free(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const at = (kind, x, y) => ({ kind, variant: null, x, y, seed: 1 });
const p = createPlacer();
p.place(at("bench", 100, 200));
const group = [at("tree", 100, 202), at("tree", 200, 200), at("tree", 260, 200)];
const few = p.placeGroup(group, 3), afterFew = p.items.length;
const later = p.place(at("tree", 200, 200));
const q = createPlacer(); q.place(at("bench", 100, 200));
const enough = q.placeGroup(group, 2), afterEnough = q.items.length, taken = q.place(at("tree", 200, 200));
console.log(JSON.stringify({ few, afterFew, later, enough, afterEnough, taken, dropped: p.dropped.length + q.dropped.length - (taken ? 0 : 1) }));
""")
    assert out["few"] == 0 and out["afterFew"] == 1 and out["later"] is True
    assert out["enough"] == 2 and out["afterEnough"] == 3 and out["taken"] is False and out["dropped"] == 0


@needs_node
def test_reeds_stand_on_a_lakes_verge_and_nothing_stands_on_its_water_or_over_its_walk(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
import { lakeKeepouts } from "@JS@/office/city/compose.js";
const keepouts = lakeKeepouts("t", { cx: 500, cy: 300, rx: 100, ry: 60 }, [[500, 300, 100, 60]], [[500, 300, 30, 24]]);
const P = () => createPlacer({ keepouts });
const at = (kind, x, y) => ({ kind, variant: null, x, y, seed: 1 });
console.log(JSON.stringify({
  verge: P().place(at("bush", 500, 230)), water: P().place(at("bush", 450, 300)), edge: P().place(at("bench", 500, 220)), walk: P().place(at("bush", 500, 200)),
  island: P().place(at("rock", 500, 306)), beyond: P().place(at("bench", 500, 170)),
}));
""")
    assert out == {"verge": True, "water": False, "edge": False, "walk": False, "island": True, "beyond": True}, out


# Plans that between them hold every park template in both mirrors, every garden template with and without a patio beside it, and every small lawn and patio lawn at
# every width a garden has: the 704 px one with a patio stands only in mixes, of 4 and 5 columns and of 3 and 6.
PLANS = r"""
import * as T from "@JS@/office/city/templates.js";
import { partsOf } from "@JS@/office/city/plan.js";
const PLANS = [[3, [3]], [12, [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]], ...[3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((c) => [30, [c]]), [30, [4, 5]], [30, [3, 6]]]
  .map(([n, cols]) => cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: cols[i % cols.length] }))));
// the garden at the street is the one that ends at its block's east edge
const atStreet = (l) => l.x + l.w === l.b.x * 3600 + 3456;
// what the composer stamps a garden with, beside the patio's part of it: one of the four templates, a patio's lawn or a small lawn beside a patio
const stamped = (l) => (l.patio !== undefined && l.w >= 640 ? l.w - 290 : l.w) >= 640 ? "wide:" + T.gardenTemplate(l.b, atStreet(l))
  : l.w < 640 ? "patio:" + T.eastLawn(l.b, l.nth) : "side:" + T.lawnLook(l.b, l.nth);
const keyOf = (l) => l.kind === "park" ? "park:" + T.parkTemplate(l.b) + ":" + !!(l.seed & 64)
  : l.kind === "garden" ? "garden:" + stamped(l) + ":" + (l.patio !== undefined) + ":" + l.w
  : l.kind === "wing" ? "wing:" + l.x % 2 : l.kind === "plaza" ? "plaza" : null;
/** one lot of each kind, template, mirror and width, with its plan and block */
const cases = new Map();
for (const plan of PLANS) for (const blk of plan.blocks) for (const lot of partsOf(plan, blk.b).lots) {
  const key = keyOf(lot);
  if (key && !cases.has(key)) cases.set(key, { plan, blk, lot });
}
const inLot = (lot) => (it) => it.x >= lot.x && it.x < lot.x + lot.w && it.y >= lot.y && it.y < lot.y + lot.h;
const isPatio = (c) => c.lot.kind === "garden" && c.lot.patio !== undefined;
"""


@needs_node
def test_the_plans_of_these_tests_hold_every_template_mirror_and_garden_width(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const gardens = [...cases.keys()].filter((k) => k.startsWith("garden:")).map((k) => k.split(":"));
const kinds = [...new Set(gardens.map((k) => k[1] + ":" + k[2] + ":" + k[3]))].sort();
const widths = (kind) => [...new Set(gardens.filter((k) => k[1] === kind).map((k) => +k[4]))].sort((a, b) => a - b);
console.log(JSON.stringify({ parks: [...cases.keys()].filter((k) => k.startsWith("park:")).length, kinds, patio: widths("patio"), side: widths("side"), gardens: gardens.length }));
""")
    templates = [f"wide:{t}:{patio}" for t in ("cafe", "flowerGarden", "grove", "pondGarden") for patio in ("false", "true")]
    assert out["parks"] == 10
    assert out["kinds"] == sorted(templates + ["patio:0:true", "patio:1:true", "side:0:true", "side:1:true", "side:2:true"]), "every template with and without a patio, every lawn"
    assert out["patio"] == [320, 448, 576] and out["side"] == [704, 832] and out["gardens"] == 42, out


@needs_node
def test_no_block_has_two_lakes_and_a_lake_lies_inside_its_block(tmp_path):
    """CC: neighbours share a lawn, so not every project has a lake of its own; a block never holds two."""
    out = run_node(tmp_path, CHECK + PLANS + r"""
let most = 0, outside = 0, lakes = 0, beside = 0;
for (const plan of PLANS) for (const blk of plan.blocks) {
  const { features } = blockDecor(plan, blk.b, null);
  most = Math.max(most, features.filter((f) => f.f === "pond").length);
  if (blk.kind === "project") beside += features.filter((f) => f.f === "pond").length;
  for (const f of features) if (f.f === "walk") { lakes++; for (const [cx, cy, rx, ry] of f.outer) if (cx - rx < blk.x || cx + rx > blk.x + blk.w || cy - ry < blk.y || cy + ry > blk.y + blk.h) outside++; }
}
// a building of 8 columns stands alone, with a lawn wide enough for a lake: the lakes beside such neighbours differ
const eight = cityPlan(Array.from({ length: 8 }, (_, i) => ({ id: "p" + i, cols: 8 })));
const sigs = eight.blocks.filter((b) => b.kind === "project").flatMap((b) => blockDecor(eight, b.b, null).features.filter((f) => f.f === "pond").map((f) => f.sig));
console.log(JSON.stringify({ most, outside, lakes, beside, sigs: [sigs.length, new Set(sigs).size] }));
""")
    assert out["most"] == 1 and out["lakes"] > 50 and out["beside"] > 10 and out["outside"] == 0, f"a lake, its verge and its walk lie inside their block: {out}"
    assert out["sigs"][0] >= 2 and out["sigs"][0] == out["sigs"][1], out


@needs_node
def test_the_parks_gardens_wings_and_sidewalks_hold_their_trees_and_no_park_has_a_large_bare_disc(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const low = {}, note = (k, v) => { low[k] = Math.min(low[k] ?? 1e9, v); };
const trees = (items, lot) => items.filter((it) => isTree(it.kind) && inLot(lot)(it)).length;
for (const dress of IDS) for (const c of cases.values()) {
  const { items } = blockDecor(c.plan, c.blk.b, dress), lot = c.lot, W = lot.w;
  if (lot.kind === "park") note("park", trees(items, lot));
  else if (lot.kind === "wing") note("wing", trees(items, lot));
  else if (lot.kind === "garden") note(W >= 640 ? "wide" : "lawn", trees(items, lot));
  const blk = c.blk, street = (top) => items.filter((it) => (isTree(it.kind) || it.kind === "lamp") && it.x >= blk.x && it.x < blk.x + blk.w && (top ? it.y < blk.y : it.y >= blk.y + blk.h)).length;
  note("sidewalk", Math.min(street(true), street(false)) / (blk.w / 128));
}
// the greatest distance from a 16 px grid over a park block to a piece or a ground feature
let disc = 0, worst = "";
for (const [key, c] of cases) {
  if (!key.startsWith("park:")) continue;
  const { items, features } = blockDecor(c.plan, c.blk.b, null), rects = items.map(rectOf);
  const box = ([cx, cy, rx, ry]) => ({ x: cx - rx, y: cy - ry, w: 2 * rx, h: 2 * ry });
  for (const f of features) {
    if (f.f === "paths") rects.push(...f.rects.map(([x, y, w, h]) => ({ x, y, w, h })), ...f.rounds.map(box));
    else if (f.f === "pond" || f.f === "meadow") rects.push(...f.parts.map(box));
    else if (f.f !== "walk" && f.f !== "shadow" && f.f !== "stripes") rects.push(f);
  }
  for (let y = c.blk.y; y <= c.blk.y + c.blk.h; y += 16) for (let x = c.blk.x; x <= c.blk.x + c.blk.w; x += 16) {
    let near = 1e9;
    for (const r of rects) { const d = Math.hypot(Math.max(r.x - x, 0, x - r.x - r.w), Math.max(r.y - y, 0, y - r.y - r.h)); if (d < near) near = d; if (near <= disc) break; }
    if (near > disc) { disc = near; worst = key; }
  }
}
console.log(JSON.stringify({ low, disc, worst }));
""")
    least = {"park": 150, "wide": 20, "lawn": 8, "wing": 16, "sidewalk": 1}
    assert set(out["low"]) == set(least)
    for key, n in least.items():
        assert out["low"][key] >= n, (key, out["low"])
    assert out["disc"] <= 130, (out["disc"], out["worst"])


@needs_node
def test_no_lamp_bench_planter_table_or_lawn_piece_of_a_park_garden_wing_or_square_is_lost(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const kinds = new Set(["lamp", "bench", "planter", "table", "snowman", "tombstone", "pumpkin", "snowBank"]);
const lost = [], tombs = { lots: 0, odd: 0 };
// every garden lot of every plan, not one of each kind: a lake's shape comes from its block, and larger cities have shapes the small ones lack
const every = [...cases];
const larger = [[60, [3, 4, 5, 6, 7, 8]], [60, [3, 4, 5]]].map(([n, cols]) => cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: cols[i % cols.length] }))));
for (const plan of [...PLANS, ...larger]) for (const blk of plan.blocks) for (const lot of partsOf(plan, blk.b).lots) if (lot.kind === "garden") every.push([keyOf(lot) + "@" + blk.b.x + "," + blk.b.y, { plan, blk, lot }]);
for (const dress of IDS) for (const [key, c] of every) {
  const { items, dropped } = blockDecor(c.plan, c.blk.b, dress);
  for (const it of dropped) if (kinds.has(it.kind) && inLot(c.lot)(it)) lost.push([key, dress, it.kind, it.x - c.lot.x, it.y - c.lot.y]);
  if (dress === "halloween") { const n = items.filter((it) => it.kind === "tombstone" && inLot(c.lot)(it)).length; if (n) tombs.lots++; if (n % 3) tombs.odd++; }
}
// every spot of every template, mirrored or not, lies in its lot
const spots = [...Object.values(T.PARKS).flatMap((t) => t.spots.map((s) => [s, T.PARK_W])), ...T.WING.spots.map((s) => [s, 1152])];
// and the lawns' spots about the axis each garden really has
for (const c of cases.values()) {
  if (c.lot.kind !== "garden") continue;
  const patio = isPatio(c), l = c.lot, W = patio && l.w >= 640 ? l.w - 290 : l.w, x = l.x + l.w - W;
  const axis = Math.round((x + W / 2 - c.blk.x) / 96) * 96 + c.blk.x - x;
  const t = W < 640 ? (patio && l.w < 640 ? T.PATIO_LAWN(W, T.eastLawn(l.b, l.nth)) : T.SIDE_LAWN(W, axis, T.lawnLook(l.b, l.nth))) : T.GARDENS[T.gardenTemplate(l.b, atStreet(l))](W, axis);
  spots.push(...t.spots.map((s) => [s, W]));
}
console.log(JSON.stringify({ lost: lost.slice(0, 12), n: lost.length, tombs, out: spots.filter(([[x, y, w, h], W]) => x < 0 || y < 0 || x + w > W || y + h > 592), spots: spots.length }));
""")
    assert out["n"] == 0, out["lost"]
    assert out["tombs"]["lots"] > 20 and out["tombs"]["odd"] == 0, "tombstones come in threes"
    assert out["spots"] > 30 and out["out"] == []


@needs_node
def test_every_path_leads_somewhere_and_no_sidewalk_piece_stands_before_a_mouth(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
let mouths = 0, dead = [], blocked = [];
for (const [key, c] of cases) {
  const { features, items } = blockDecor(c.plan, c.blk.b, null), blk = c.blk;
  const paths = features.filter((f) => f.f === "paths");
  const rects = paths.flatMap((f) => f.rects).filter(([x]) => x >= c.lot.x && x < c.lot.x + c.lot.w);
  const rounds = paths.flatMap((f) => f.rounds), decks = features.filter((f) => f.f === "deck"), walks = features.filter((f) => f.f === "walk");
  for (const p of items) if (p.kind === "patio") decks.push(rectOf(p));
  const beds = features.filter((f) => f.f === "bed");
  for (const [x, y, w, h] of rects) {
    // both ends of a path, along its length: the block's edge, a round plaza, another path, a deck, a bed or a lake's walk
    const across = w > h;
    const ends = across ? [[x, y + h / 2, x === blk.x, { x: blk.x - SIDEWALK, y, w: SIDEWALK, h }], [x + w, y + h / 2, x + w === blk.x + blk.w, { x: x + w, y, w: SIDEWALK, h }]]
      : [[x + w / 2, y, y === blk.y, { x, y: y - SIDEWALK, w, h: SIDEWALK }], [x + w / 2, y + h, y + h === blk.y + blk.h, { x, y: y + h, w, h: SIDEWALK }]];
    for (const [ex, ey, atEdge, before] of ends) {
      if (atEdge) {
        mouths++;
        for (const it of items) if (it.kind !== "path" && meets(rectOf(it), before)) blocked.push([key, it.kind, it.x - x, it.y - y]);
      }
      const on = atEdge || rounds.some(([cx, cy, rx, ry]) => ((ex - cx) / rx) ** 2 + ((ey - cy) / ry) ** 2 <= 1)
        || rects.some((r) => !(r[0] === x && r[1] === y) && ex >= r[0] && ex <= r[0] + r[2] && ey >= r[1] && ey <= r[1] + r[3])
        || [...decks, ...beds].some((d) => ex >= d.x - 2 && ex <= d.x + d.w + 2 && ey >= d.y - 2 && ey <= d.y + d.h + 2)
        || walks.some((f) => f.outer.some(([cx, cy, rx, ry]) => ((ex - cx) / rx) ** 2 + ((ey - cy) / ry) ** 2 <= 1));
      if (!on) dead.push([key, x - c.lot.x, y - c.lot.y, w, h, ex - c.lot.x, ey - c.lot.y]);
    }
  }
}
console.log(JSON.stringify({ mouths, dead: dead.slice(0, 8), blocked: blocked.slice(0, 8) }));
""")
    assert out["mouths"] > 60 and out["dead"] == [] and out["blocked"] == [], out


@needs_node
def test_the_south_tree_row_stands_behind_the_patio(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const bare = [];
let patios = 0;
for (const plan of PLANS) for (const blk of plan.blocks) for (const lot of partsOf(plan, blk.b).lots) {
  if (lot.patio === undefined) continue;
  const c = { plan, blk, lot }, key = keyOf(lot);
  patios++;
  for (const dress of IDS) {
    const n = blockDecor(c.plan, c.blk.b, dress).items.filter((it) => isTree(it.kind) && it.y - c.lot.y === 544 && it.x >= c.lot.x && it.x <= c.lot.x + 260).length;
    if (n < 2) bare.push([key, dress, n]);
  }
}
console.log(JSON.stringify({ patios, bare: bare.slice(0, 8) }));
""")
    assert out["patios"] >= 300 and out["bare"] == []


@needs_node
def test_the_island_of_a_large_lake_holds_its_pine_its_bush_and_its_rock(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
let islands = 0;
const bare = [];
for (const plan of PLANS) for (const blk of plan.blocks) {
  const { features, items } = blockDecor(plan, blk.b, null);
  for (const f of features) {
    if (f.f !== "pond" || !f.island.length) continue;
    islands++;
    const [cx, cy, rx, ry] = f.island[0];
    const on = items.filter((it) => ((it.x - cx) / rx) ** 2 + ((it.y - cy) / ry) ** 2 < 1).map((it) => it.kind).sort().join();
    if (on !== "bush,pine,rock") bare.push([blk.b.x, blk.b.y, on]);
  }
}
console.log(JSON.stringify({ islands, bare: bare.slice(0, 5) }));
""")
    assert out["islands"] > 5 and out["bare"] == [], out


@needs_node
@pytest.mark.parametrize("half", [0, 1])
def test_the_lamps_of_a_block_are_the_lamps_of_the_composed_block(tmp_path, half):
    """A light tile places only what decides a lamp (`lightsOf`): over plans of 0 to 60 projects, both width mixes and all 9 dresses, the lamps are the composed block's.

    A block is a pure function of its place, lots and buildings, so each distinct one is compared once; the two halves split the dresses.
    """
    out = run_node(tmp_path, CHECK + r"""
import { lightsOf } from "@JS@/office/city/compose.js";
import { partsOf } from "@JS@/office/city/plan.js";
const dresses = [null, ...ROWS.map((r) => r.id)].filter((_, i) => i % 2 === @HALF@);
const seen = new Set();
let plans = 0, blocks = 0, lamps = 0, compared = 0;
const bad = [];
for (const mix of [[3], [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]]) for (let n = 0; n <= 60; n++) {
  const p = cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: mix[i % mix.length], floors: 1 + i % 4 })));
  plans++;
  for (const blk of p.blocks) {
    const parts = partsOf(p, blk.b);
    const key = JSON.stringify([blk.b, blk.kind, parts.lots, parts.buildings]);
    if (seen.has(key)) continue;
    seen.add(key);
    blocks++;
    for (const dress of dresses) {
      const full = blockDecor(p, blk.b, dress).items.filter((it) => it.kind === "lamp");
      const only = lightsOf(p, blk.b, dress).lamps;
      compared++;
      lamps += full.length;
      if (JSON.stringify(only) !== JSON.stringify(full.map((it) => ({ x: it.x, y: it.y })))) bad.push([n, blk.b, dress]);
    }
  }
}
console.log(JSON.stringify({ plans, blocks, dresses: dresses.length, compared, lamps, bad: bad.slice(0, 5), nbad: bad.length }));
""".replace("@HALF@", str(half)))
    print(out)
    assert out["plans"] == 122 and out["blocks"] > 250 and out["compared"] == out["blocks"] * out["dresses"] and out["lamps"] > 10000, out
    assert out["nbad"] == 0, out


@needs_node
def test_a_mirrored_template_is_the_template_reflected_in_every_list(tmp_path):
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
import { mirrored } from "@JS@/office/city/compose.js";
const W = 5000;
// how each key of a template reflects, written apart from the code it checks; a key with no rule here fails
const rect = ([x, y, w, h]) => [W - x - w, y, w, h], centre = ([x, ...rest]) => [W - x, ...rest], piece = ([k, x, y]) => [k, W - x, y];
const rules = { paths: rect, paving: rect, lawns: rect, stripes: rect, decks: rect, beds: rect, spots: rect, rounds: centre, copses: centre, clusters: centre, treebeds: centre,
  rows: ([a, b, y, step]) => [W - b, W - a, y, step], hedges: ([a, b, y]) => [W - b, W - a, y], items: piece, singles: piece, fill: piece };
const bad = [], seen = new Set();
const all = [...Object.entries(T.PARKS), ["plaza", T.PLAZA], ["wing", T.WING]];
for (const [name, t] of all) {
  const m = mirrored(t, W);
  for (const key of Object.keys(t)) {
    seen.add(key);
    const want = key === "meadows" ? t[key].map((l) => l.map(centre)) : key === "lake" ? { ...t[key], x: W - t[key].x } : rules[key] ? t[key].map(rules[key]) : "no rule for " + key;
    if (JSON.stringify(m[key]) !== JSON.stringify(want)) bad.push([name, key]);
  }
}
console.log(JSON.stringify({ bad: bad.slice(0, 8), seen: seen.size }));
""")
    assert out["bad"] == [] and out["seen"] >= 14, out


@needs_node
def test_no_copse_or_cluster_stands_with_one_or_two_trees(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
import { placeRequests, requestsOf } from "@JS@/office/city/compose.js";
const few = [];
let groups = 0, none = 0, thin = 0;
for (const plan of PLANS) for (const blk of plan.blocks) {
  const asked = requestsOf(plan, blk.b, null, 7);
  const stands = new Set(placeRequests(asked, 7).items.map((i) => `${i.kind}|${i.x}|${i.y}|${i.seed}`));
  for (const r of asked.requests) {
    if (!("group" in r)) continue;
    groups++;
    // the rule as asked too: in these plans no copse is thinned as far as two trees, so only a cluster shows it on the ground
    if (r.min < 3) few.push(["asked", blk.b.x, blk.b.y, r.min]);
    const n = r.group.filter((i) => stands.has(`${i.kind}|${Math.round(i.x)}|${Math.round(i.y)}|${i.seed >>> 0}`)).length;
    if (n === 0) none++;
    else if (n < 3) few.push([blk.b.x, blk.b.y, n, r.group[0].x, r.group[0].y]);
    else if (n < 5) thin++;
  }
}
console.log(JSON.stringify({ groups, none, thin, few: few.slice(0, 6), n: few.length }));
""")
    assert out["groups"] > 500 and out["n"] == 0, out


@needs_node
def test_two_lakes_of_one_size_differ_in_width(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const widths = {};
for (const plan of PLANS) for (const blk of plan.blocks) for (const f of blockDecor(plan, blk.b, null).features) {
  if (f.f !== "pond") continue;
  const lot = partsOf(plan, blk.b).lots.find((l) => f.parts[0][0] >= l.x && f.parts[0][0] < l.x + l.w);
  // outside the parks, only the pond garden has a lake
  const tpl = lot.kind === "park" ? T.PARKS[T.parkTemplate(lot.b)] : T.GARDENS.pondGarden(1024, 512);
  const w = Math.max(...f.parts.map((p) => p[0] + p[2])) - Math.min(...f.parts.map((p) => p[0] - p[2]));
  (widths[tpl.lake.size] ||= []).push(w);
}
console.log(JSON.stringify(Object.fromEntries(Object.entries(widths).map(([k, v]) => [k, [v.length, Math.min(...v), Math.max(...v)]]))));
""")
    assert set(out) == {"large", "medium"}
    for size, (n, least, most) in out.items():
        assert n > 20 and most - least >= 40, (size, n, least, most)


@needs_node
def test_lawn_lies_between_the_water_of_a_lake_and_its_walk(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
import { featureOps } from "@JS@/office/art/city/ground.js";
import { paintOps, boxOf } from "@JS@/office/art/city/surface.js";
import { PixelBuf } from "@JS@/office/art/core/pixbuf.js";
const inAny = (parts, x, y) => parts.some(([cx, cy, rx, ry]) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1);
let lakes = 0, points = 0, bad = 0;
for (const blk of PLANS[1].blocks) {
  const { features } = blockDecor(PLANS[1], blk.b, null);
  const walk = features.find((f) => f.f === "walk"), pond = features.find((f) => f.f === "pond");
  if (!walk) continue;
  lakes++;
  const [x0, y0, x1, y1] = boxOf(walk.outer), view = { x: x0, y: y0, s: 1 };
  const lawn = new PixelBuf(x1 - x0, y1 - y0), got = new PixelBuf(x1 - x0, y1 - y0);
  paintOps(lawn, [{ t: "floor", kind: "grass", x: x0, y: y0, w: x1 - x0, h: y1 - y0, seed: 11, desat: 0.16 }], view);
  // gravel everywhere first: what the walk's own operations leave as lawn inside the walk is the verge
  paintOps(got, [{ t: "rect", x: x0, y: y0, w: x1 - x0, h: y1 - y0, c: "#c8b48c" }, ...featureOps(walk)], view);
  for (let y = y0; y < y1; y += 3) for (let x = x0; x < x1; x += 3) {
    const wx = x + 0.5, wy = y + 0.5;
    if (!inAny(walk.inner.map(([a, b, c, d]) => [a, b, c - 3, d - 3]), wx, wy) || inAny(pond.parts.map(([a, b, c, d]) => [a, b, c + 8, d + 8]), wx, wy)) continue;
    points++;
    const k = ((y - y0) * (x1 - x0) + (x - x0)) * 4;
    if ([0, 1, 2].some((c) => Math.abs(got.data[k + c] - lawn.data[k + c]) > 2)) bad++;
  }
}
console.log(JSON.stringify({ lakes, points, bad }));
""")
    assert out["lakes"] >= 3 and out["points"] > 500 and out["bad"] == 0, out


@needs_node
def test_two_parks_of_one_template_differ_in_their_tree_rows(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const plan = PLANS[PLANS.length - 1], seen = {};
const same = [];
for (const blk of plan.blocks) {
  if (blk.kind !== "park") continue;
  const lot = partsOf(plan, blk.b).lots[0];
  // the kinds of the north and south perimeter rows, east to west for a mirrored park
  const row = blockDecor(plan, blk.b, null).items.filter((i) => (i.kind === "tree" || i.kind === "pine") && (i.y === blk.y + 96 || i.y === blk.y + 544))
    .map((i) => [lot.seed & 64 ? blk.x + blk.w - i.x : i.x - blk.x, i.y, i.kind]).sort((a, b) => a[1] - b[1] || a[0] - b[0]).map((i) => i[2][0]).join("");
  const name = T.parkTemplate(blk.b);
  if ((seen[name] ||= []).includes(row)) same.push([name, blk.b.x, blk.b.y]);
  seen[name].push(row);
}
console.log(JSON.stringify({ parks: Object.values(seen).map((v) => v.length), rows: Math.min(...Object.values(seen).flat().map((r) => r.length)), same: same.slice(0, 5) }));
""")
    assert len(out["parks"]) == 5 and min(out["parks"]) >= 2 and out["rows"] >= 20 and out["same"] == [], out


# The decor of a fixed small city, hashed: every feature and piece of its blocks, plain and for two dresses. When this changes, what the templates put on the ground
# has changed, and a tile painted before the change must not be reused: raise COMPOSE_VERSION in compose.js and add the new version's hash here. Only while a
# version has never been shipped may its hash be replaced instead.
PINNED = {2: "597013357", 3: "856546412", 4: "1424853312", 5: "4216941706"}


@needs_node
def test_the_decor_of_a_small_city_is_the_one_recorded_for_the_compose_version(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
import { COMPOSE_VERSION } from "@JS@/office/city/compose.js";
import { fnv1a32 } from "@JS@/office/hash.js";
const plan = cityPlan([3, 5, 8, 11, 4, 12].map((c, i) => ({ id: "p" + i, cols: c })));
const all = [null, "christmas", "halloween"].map((d) => plan.blocks.map((b) => { const r = blockDecor(plan, b.b, d); return [r.features, r.items]; }));
console.log(JSON.stringify({ version: COMPOSE_VERSION, hash: String(fnv1a32(JSON.stringify(all))) }));
""")
    assert PINNED.get(out["version"]) == out["hash"], out


@needs_node
def test_no_street_tree_or_bench_is_asked_within_the_mouths_clearance(tmp_path):
    """On each side of a block: a gravel path that reaches the edge is a mouth. No mouth of today's templates falls this near a slot, so the test brings its own."""
    out = run_node(tmp_path, CHECK + r"""
import { sidewalkRequests } from "@JS@/office/city/compose.js";
const blk = { x: 0, y: 0, w: 960, h: 592, b: { x: 1, y: 1 } };
// a mouth 10 px past a slot, on each side: slots at x = 48 + 96 k and y = 48 + 96 j
const rects = [[154, 0, 24, 50], [250, 542, 24, 50], [0, 154, 50, 24], [910, 250, 50, 24]];
const asked = [];
sidewalkRequests((layer, kind, variant, x, y, seed, options) => asked.push({ kind, x, y, options }), blk, [], [{ f: "paths", rects, rounds: [], seed: 1 }], () => null);
const near = [];
for (const [x, y, w, h] of rects) {
  const side = y === 0 ? "n" : y + h === blk.h ? "s" : x === 0 ? "w" : "e";
  for (const i of asked) {
    if (i.kind === "lamp") continue;
    for (const p of [i, ...((i.options || {}).alternatives || [])]) {
      const on = side === "n" ? p.y < 0 : side === "s" ? p.y > blk.h : side === "w" ? p.x < 0 : p.x > blk.w;
      const v = side === "n" || side === "s" ? p.x : p.y, [a, b] = side === "n" || side === "s" ? [x, x + w] : [y, y + h];
      if (on && v >= a - 24 && v <= b + 24) near.push([side, i.kind, v - a]);
    }
  }
}
console.log(JSON.stringify({ asked: asked.length, near }));
""")
    assert out["asked"] > 20 and out["near"] == [], out

@needs_node
def test_the_squares_corner_plantings_stand_on_its_lawns_and_the_meadows_walk_leaves_the_main_path_whole(tmp_path):
    out = run_node(tmp_path, CHECK + PLANS + r"""
const plan = PLANS[0], square = plan.blocks.find((b) => b.kind === "square");
const { features, items } = blockDecor(plan, square.b, null);
const lot = partsOf(plan, square.b).lots.find((l) => l.kind === "plaza");
// the four lawns of the plaza lot's corners, as the painter draws them (10 by 6 tiles, 2 tiles in)
const lawns = [[32, 32], [lot.w - 192, 32], [32, lot.h - 128], [lot.w - 192, lot.h - 128]].map(([x, y]) => ({ x: lot.x + x, y: lot.y + y, w: 160, h: 96 }));
const own = items.filter((i) => ["tree", "pine", "bush", "flowers"].includes(i.kind) && i.x >= lot.x && i.x < lot.x + lot.w && i.y >= lot.y && i.y < lot.y + lot.h
  // (the trees of the tree beds are another planting)
  && !features.some((f) => f.f === "treebed" && i.x >= f.x && i.x < f.x + f.w && i.y >= f.y && i.y < f.y + f.h + 8));
const off = own.filter((i) => !lawns.some((l) => i.x >= l.x && i.x <= l.x + l.w && i.y >= l.y && i.y <= l.y + l.h - 2)).map((i) => [i.kind, i.x - lot.x, i.y - lot.y]);
let meadows = 0, over = 0;
for (const p of PLANS) for (const blk of p.blocks) {
  if (blk.kind !== "park" || T.parkTemplate(blk.b) !== "meadow") continue;
  meadows++;
  const walk = blockDecor(p, blk.b, null).features.find((f) => f.f === "walk");
  if (walk.outer.some(([, cy, , ry]) => cy + ry + 2 > blk.y + 380)) over++;
}
console.log(JSON.stringify({ pieces: own.length, off: off.slice(0, 8), meadows, over }));
""")
    # in each corner two trees, the flower bed and a bush
    assert out["pieces"] == 16 and out["off"] == [], out
    assert out["meadows"] > 20 and out["over"] == 0, out


# CITY-LOOK CL2c: the furnished patio. The terrace as the plan's table draws it, from the deck's north-west corner (y is the foot), written apart from templates.js.
# `seen` is every patio of seven projects of each width that has one (3 to 12 columns), for no dress and every dress.
PATIOS = r"""
import { partsOf } from "@JS@/office/city/plan.js";
const WANT = [...[26, 52, 78, 104, 130, 156, 182, 208, 234].map((x) => ["planter", x, 24]), ...[36, 80, 180, 224].map((x) => ["table", x, 72]),
  ["parasol", 60, 130], ["parasol", 190, 130], ["bench", 29, 134], ["bench", 221, 134], ...[26, 52, 78, 182, 208, 234].map((x) => ["planter", x, 163]),
  ["lamp", 88, 113], ["lamp", 162, 113]];
const seen = [];
for (const cols of [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]) {
  const plan = cityPlan(Array.from({ length: 7 }, (_, i) => ({ id: "p" + i, cols })));
  for (const f of plan.buildings) {
    const east = partsOf(plan, f.b).lots.find((l) => l.patio === f.id), x = east.x, y = f.y + f.h - 172;
    for (const dress of IDS) {
      const { items, dropped } = blockDecor(plan, f.b, dress);
      const on = (it) => it.kind !== "patio" && it.x >= x && it.x < x + 260 && it.y >= y && it.y < y + 170;
      const local = (it) => ({ ...it, x: it.x - x, y: it.y - y });
      seen.push({ cols, dress, items: items.filter(on).map(local), dropped: dropped.filter(on).map(local) });
    }
  }
}
const where = (p) => [p.cols, p.dress];
"""


@needs_node
def test_the_whole_terrace_stands_on_every_patio_in_every_dress(tmp_path):
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const bad = [];
for (const p of seen) {
  const missing = WANT.filter(([k, x, y]) => !p.items.some((i) => i.kind === k && i.x === x && i.y === y));
  if (missing.length || p.dropped.length) bad.push([...where(p), missing.slice(0, 3), p.dropped.slice(0, 3)]);
}
console.log(JSON.stringify({ patios: seen.length, want: WANT.length, bad: bad.slice(0, 5), n: bad.length }));
""")
    assert out["patios"] == 10 * 7 * 9 and out["want"] == 25
    assert out["n"] == 0, out["bad"]


@needs_node
def test_every_piece_of_a_patio_stays_on_its_boards(tmp_path):
    """The deck is 260 by 170; its last 3 rows are the edge. June's flag line hangs over the back edge and is left out."""
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const off = [];
let fewest = 1e9;
for (const p of seen) {
  const mine = p.items.filter((i) => i.kind !== "patioLine");
  fewest = Math.min(fewest, mine.length);
  for (const it of mine) { const r = rectOf(it); if (r.x < 0 || r.y < 0 || r.x + r.w > 260 || r.y + r.h > 167) off.push([...where(p), it.kind, it.x, it.y]); }
}
console.log(JSON.stringify({ fewest, off: off.slice(0, 5) }));
""")
    assert out["fewest"] >= 25 and out["off"] == [], out


@needs_node
def test_the_dress_pieces_keep_their_places_among_the_furniture(tmp_path):
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const bad = [];
let june = 0, summer = 0;
const has = (p, k, x, y) => p.items.some((i) => i.kind === k && i.x === x && i.y === y);
for (const p of seen) {
  if (p.dress === "june") {
    june++;
    if (!(has(p, "bonfire", 128, 73) && has(p, "patioLine", 130, 6) && has(p, "table", 80, 72) && has(p, "table", 180, 72))) bad.push(where(p));
  }
  if (p.dress === "summer") {
    summer++;
    if (!(has(p, "towel", 103, 143) && has(p, "bench", 29, 134) && has(p, "parasol", 60, 130))) bad.push(where(p));
  }
}
console.log(JSON.stringify({ june, summer, bad: bad.slice(0, 5) }));
""")
    assert out["june"] == 70 and out["summer"] == 70 and out["bad"] == [], out


@needs_node
def test_a_lane_through_the_middle_of_the_patio_is_open_from_the_front(tmp_path):
    """In the plain dress nothing meets x 96 to 156 (between the two lamp posts) from y 30 to 170; the tables stand on both sides of x 96 to 164."""
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const lane = { x: 96, y: 30, w: 60, h: 140 }, blocked = [];
let narrow = 0;
for (const p of seen) {
  if (p.dress !== null) continue;
  for (const it of p.items) if (meets(rectOf(it), lane)) blocked.push([p.cols, it.kind, it.x, it.y]);
  const tables = p.items.filter((i) => i.kind === "table").map(rectOf);
  if (tables.some((r) => r.x + r.w === 96) && tables.some((r) => r.x === 164)) narrow++;
}
console.log(JSON.stringify({ narrow, blocked: blocked.slice(0, 5) }));
""")
    assert out["narrow"] == 70 and out["blocked"] == [], out


@needs_node
def test_a_patio_holds_the_terrace_and_no_piece_of_a_garden_and_a_wide_building_has_none(tmp_path):
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const count = (items) => ["table", "planter", "bench", "parasol"].map((k) => items.filter((i) => i.kind === k).length);
const odd = seen.filter((p) => String(count(p.items)) !== "4,15,2,2").map((p) => [...where(p), count(p.items)]);
const wide = [];
for (const cols of [13, 14, 30]) {
  const plan = cityPlan([{ id: "x", cols }]), f = plan.buildings[0];
  const lot = partsOf(plan, f.b).lots.find((l) => l.kind === "built");
  for (const dress of IDS) {
    const { items } = blockDecor(plan, f.b, dress);
    const n = count(items.filter((i) => i.x >= lot.x && i.x < lot.x + lot.w && i.y >= lot.y && i.y < lot.y + lot.h));
    if (String(n) !== "0,0,0,0" || items.some((i) => i.kind === "patio")) wide.push([cols, dress, n]);
  }
}
console.log(JSON.stringify({ odd: odd.slice(0, 5), wide: wide.slice(0, 5) }));
""")
    assert out["odd"] == [] and out["wide"] == [], out


@needs_node
def test_a_patio_has_two_lamps_a_wide_building_none_and_no_other_piece_moves_for_them(tmp_path):
    """CW7: in every dress, two lamp posts stand on each patio of 3 to 12 columns and there is none from 13; placing the block without them leaves every other piece
    where it was."""
    out = run_node(tmp_path, CHECK + PATIOS + r"""
import { requestsOf, placeRequests } from "@JS@/office/city/compose.js";
const bad = [], wide = [];
let blocks = 0;
for (const cols of [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]) {
  const plan = cityPlan(Array.from({ length: 7 }, (_, i) => ({ id: "p" + i, cols })));
  for (const f of plan.buildings) {
    const east = partsOf(plan, f.b).lots.find((l) => l.patio === f.id), x = east ? east.x : 0, y = f.y + f.h - 172;
    for (const dress of IDS) {
      const asked = requestsOf(plan, f.b, dress, 7);
      const own = (r) => !("group" in r) && r.item.kind === "lamp" && r.item.x >= x && r.item.x < x + 260 && r.item.y >= y && r.item.y < y + 170;
      const posts = cols <= 12 ? asked.requests.filter(own) : [];
      if (cols > 12) { if (asked.requests.some((r) => !("group" in r) && r.item.kind === "patio")) wide.push([cols, dress]); continue; }
      blocks++;
      const variant = dress === "christmas" || dress === "halloween" ? dress : null;
      const items = placeRequests(asked, 7).items, without = placeRequests({ ...asked, requests: asked.requests.filter((r) => !own(r)) }, 7).items;
      const stand = items.filter((i) => i.kind === "lamp" && i.x >= x && i.x < x + 260 && i.y >= y && i.y < y + 170);
      const key = (i) => [i.kind, i.variant, i.x, i.y, i.seed].join();
      const added = items.map(key).filter((k) => !without.map(key).includes(k));
      if (posts.length !== 2 || stand.length !== 2 || String(stand.map((i) => [i.x - x, i.y - y, i.variant])) !== String([[88, 113, variant], [162, 113, variant]])
        || added.length !== 2 || without.length !== items.length - 2) bad.push([cols, dress, stand.length, added]);
    }
  }
}
console.log(JSON.stringify({ blocks, bad: bad.slice(0, 5), wide: wide.slice(0, 5) }));
""")
    assert out["blocks"] == 10 * 7 * 9 and out["bad"] == [] and out["wide"] == [], out


@needs_node
def test_a_patios_two_lamps_are_lit_at_night_and_not_by_day(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
import { partsOf } from "@JS@/office/city/plan.js";
import { lightsOf } from "@JS@/office/city/compose.js";
import { paintLightTile } from "@JS@/office/lighting.js";
import { ambientAt } from "@JS@/office/daylight.js";
const plan = cityPlan([{ id: "x", cols: 5 }]), f = plan.buildings[0];
const east = partsOf(plan, f.b).lots.find((l) => l.patio === f.id), y = f.y + f.h - 172;
const tile = { x: east.x, y, w: 260, h: 170 };
const lamps = lightsOf(plan, f.b, null).lamps;
const pools = (hour) => paintLightTile({ ambient: ambientAt(hour), lamps, spill: [], glows: [] }, tile).halos;
const night = pools(23);
console.log(JSON.stringify({ day: pools(13).length, feet: [88, 162].map((x) => night.filter((h) => h.w === 120 && h.cx === x && h.cy === 115).length) }));
""")
    assert out == {"day": 0, "feet": [1, 1]}, out


@needs_node
def test_the_fires_of_a_block_are_the_composed_bonfires_and_only_june_has_any(tmp_path):
    """CW7: `lightsOf` places only as far as a light needs; in every dress its two lists are the composed block's lamps and bonfires."""
    out = run_node(tmp_path, CHECK + r"""
import { lightsOf } from "@JS@/office/city/compose.js";
const bad = [];
let fires = 0, other = 0;
for (const cols of [3, 6, 10, 12]) {
  const plan = cityPlan(Array.from({ length: 7 }, (_, i) => ({ id: "p" + i, cols })));
  for (const blk of plan.blocks) for (const dress of IDS) {
    const { items } = blockDecor(plan, blk.b, dress);
    const got = lightsOf(plan, blk.b, dress);
    const want = (kind) => JSON.stringify(items.filter((i) => i.kind === kind).map((i) => ({ x: i.x, y: i.y })));
    if (JSON.stringify(got.fires) !== want("bonfire") || JSON.stringify(got.lamps) !== want("lamp")) bad.push([cols, dress, blk.b.x, blk.b.y]);
    if (dress === "june") fires += got.fires.length; else other += got.fires.length;
  }
}
console.log(JSON.stringify({ fires, other, bad: bad.slice(0, 5) }));
""")
    assert out["bad"] == [] and out["fires"] > 0 and out["other"] == 0, out


@needs_node
def test_under_june_only_a_block_with_a_patio_is_placed_past_the_structure_layer(tmp_path):
    """CW7: the dress layer costs time on the main thread, and only a patio has a bonfire: parks, squares, wings and projects too wide for a patio stop at the lamps."""
    out = run_node(tmp_path, CHECK + r"""
import { carriedPlacings, lightsOf } from "@JS@/office/city/compose.js";
const bad = [];
let patios = 0, others = 0;
for (const cols of [3, 6, 10, 11, 13]) {
  const plan = cityPlan(Array.from({ length: 7 }, (_, i) => ({ id: "p" + i, cols })));
  for (const blk of plan.blocks) for (const dress of IDS) {
    const patio = blockDecor(plan, blk.b, dress).items.some((i) => i.kind === "patio");
    const before = carriedPlacings();
    lightsOf(plan, blk.b, dress);
    const past = carriedPlacings() - before;
    if (past !== (dress === "june" && patio ? 1 : 0)) bad.push([cols, dress, blk.kind, blk.b.x, blk.b.y, past]);
    if (dress === "june") patio ? patios++ : others++;
  }
}
console.log(JSON.stringify({ patios, others, n: bad.length, bad: bad.slice(0, 5) }));
""")
    assert out["patios"] > 0 and out["others"] > 0 and out["n"] == 0, out


@needs_node
def test_a_bonfire_glows_at_night_warmer_than_a_lamp_and_apart_from_the_patios_two(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
import { partsOf } from "@JS@/office/city/plan.js";
import { lightsOf } from "@JS@/office/city/compose.js";
import { FIRE_WARM, STREET_WARM, paintLightTile } from "@JS@/office/lighting.js";
import { ambientAt } from "@JS@/office/daylight.js";
const plan = cityPlan([{ id: "x", cols: 5 }]), f = plan.buildings[0];
const east = partsOf(plan, f.b).lots.find((l) => l.patio === f.id), y = f.y + f.h - 172;
const tile = { x: east.x, y, w: 260, h: 170 };
const { lamps, fires } = lightsOf(plan, f.b, "june");
const halos = (hour, extra) => paintLightTile({ ambient: ambientAt(hour), lamps, spill: [], glows: [], ...extra }, tile).halos;
const night = halos(23, { fires }), without = halos(23, {});
const mine = night.filter((h) => h.rgb === FIRE_WARM), posts = night.filter((h) => h.w === 120 && h.cy === 115);
// whether a halo's centre is inside another's ellipse
const reaches = (a, b) => ((b.cx - a.cx) / (a.w / 2)) ** 2 + ((b.cy - a.cy) / (a.h / 2)) ** 2 < 1;
console.log(JSON.stringify({
  day: halos(13, { fires }).length, mine: mine.length, added: night.length - without.length, posts: posts.length,
  apart: mine.every((m) => posts.every((p) => !reaches(m, p) && !reaches(p, m))),
  atTheFire: mine.every((h) => h.cx === 128 && h.cy < 73 && h.cy > 49),
  strength: mine.every((h) => h.alpha === posts[0].alpha),
  warmer: FIRE_WARM[1] < STREET_WARM[1] && FIRE_WARM[2] < STREET_WARM[2],
  // lit at the same moment as the lamps: at every quarter hour, both or neither
  sameMoment: Array.from({ length: 96 }, (_, i) => i / 4).every((hour) => halos(hour, { fires }).some((h) => h.rgb === FIRE_WARM) === halos(hour, {}).length > 0),
}));
""")
    assert out == {"day": 0, "mine": 2, "added": 2, "posts": 2, "apart": True, "atTheFire": True, "strength": True, "warmer": True, "sameMoment": True}, out


@needs_node
def test_the_tables_of_one_patio_share_a_palette(tmp_path):
    """`props.js` draws a table in one of three palettes, by `seed % 3`: one patio is one cafe, and projects may differ."""
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const mixed = [], all = new Set();
for (const p of seen) {
  const tables = p.items.filter((i) => i.kind === "table"), palettes = new Set(tables.map((i) => i.seed % 3));
  if (tables.length !== 4 || palettes.size !== 1) mixed.push([...where(p), tables.length, [...palettes]]);
  palettes.forEach((k) => all.add(k));
}
console.log(JSON.stringify({ mixed: mixed.slice(0, 5), palettes: all.size }));
""")
    assert out["mixed"] == [] and out["palettes"] == 3, out


@needs_node
def test_the_patios_garden_differs_from_the_one_three_rows_away_at_six_to_ten_columns(tmp_path):
    """CL2b review round 2, finding 4: what stands beside and behind the patio is chosen by block and place, so two projects one above the other differ (the pair
    above, 3 rows away, across the park rows), and so do the two gardens of one block. From 8 columns the patio's garden is the one at the street; at 6 and 7 it
    stands before the street's one, takes the pond garden or the cafe only (CC) and may be the same 3 rows away, so there the pair above is not asked. Their ground (paths, plazas, beds) is not the same, and of the pieces between the perimeter rows at
    least 0.15 have no twin: a twin is a piece of the other garden of the same class (a pine and a tree are one) within 12 px, more than the jitter of a copse. With
    one look for all, the lowest pair of a width is 0.10 or less. The ground of the neighbours along a row and in the two rows of a pair differs too."""
    out = run_node(tmp_path, CHECK + PATIOS + r"""
const cls = (k) => (isTree(k) ? "tree" : k);
const res = {};
for (const cols of [6, 7, 8, 9, 10]) {
  const plan = cityPlan(Array.from({ length: 20 }, (_, i) => ({ id: "p" + i, cols })));
  // the perimeter hedges and tree rows are the same in every garden of a width, so only what stands between them is compared
  const edge = (f, i) => [28, 96, 544, 568].includes(i.y - (f.y - 32));
  const pieces = (f, lot) =>
    // the patio's own ground is the same terrace everywhere and is left out
    blockDecor(plan, f.b, null).items.filter((i) => i.x >= lot.x && i.x < lot.x + lot.w && i.y >= lot.y && i.y < lot.y + lot.h
      && !edge(f, i) && !(lot.patio !== undefined && i.x < lot.x + 260 && i.y >= f.y + f.h - 172 && i.y < f.y + f.h)).map((i) => ({ k: cls(i.kind), x: i.x - lot.x, y: i.y - f.y }));
  const patioOf = (f) => partsOf(plan, f.b).lots.find((l) => l.patio === f.id);
  const ground = (f) => {
    const lot = patioOf(f);
    const at = ([x, y, ...rest]) => [x - lot.x, y - f.y, ...rest];
    const mine = (x) => x >= lot.x && x < lot.x + lot.w;
    return JSON.stringify(blockDecor(plan, f.b, null).features.filter((g) => (g.f === "bed" && mine(g.x)) || g.f === "paths").map((g) => g.f === "bed"
      ? ["bed", ...at([g.x, g.y, g.w, g.h])] : ["paths", g.rects.filter(([x]) => mine(x)).map(at), g.rounds.filter(([x]) => mine(x)).map(at)]));
  };
  const alone = (a, b) => a.filter((p) => !b.some((q) => q.k === p.k && Math.abs(q.x - p.x) <= 12 && Math.abs(q.y - p.y) <= 12)).length / a.length;
  let pairs = 0, least = 1, sides = 1, blocks = 0, sameGround = 0;
  const near = { along: [0, 0], pair: [0, 0] };
  for (const f of plan.buildings) {
    // the same place in the next block along the row, and in the other row of the pair
    for (const [name, dx, dy] of [["along", 1, 0], ["pair", 0, 1]]) {
      const g = plan.buildings.find((o) => o.b.x === f.b.x + dx && o.b.y === f.b.y + dy && o.x - o.b.x * 3600 === f.x - f.b.x * 3600);
      if (g) { near[name][0]++; if (ground(f) === ground(g)) near[name][1]++; }
    }
    // the two gardens of a block that has two
    const lots = partsOf(plan, f.b).lots.filter((l) => l.kind === "garden");
    if (lots.length === 2) { blocks++; sides = Math.min(sides, alone(pieces(f, lots[0]), pieces(f, lots[1]))); }
    const below = plan.buildings.find((g) => g.b.x === f.b.x && g.b.y === f.b.y + 3 && g.x - g.b.x * 3600 === f.x - f.b.x * 3600);
    if (!below) continue;
    pairs++;
    if (ground(f) === ground(below)) sameGround++;
    const a = pieces(f, patioOf(f)), b = pieces(below, patioOf(below));
    least = Math.min(least, Math.max(alone(a, b), alone(b, a)));
  }
  res[cols] = { pairs, least, sides, blocks, sameGround, near };
}
console.log(JSON.stringify(res));
""")
    assert set(out) == {"6", "7", "8", "9", "10"}
    assert out["6"]["blocks"] > 0 and out["7"]["blocks"] > 0, "a lawn long enough for two gardens is read"
    for cols, r in out.items():
        assert r["pairs"] >= 4 and r["sides"] >= 0.25, (cols, out)
        if int(cols) >= 8:
            assert r["sameGround"] == 0 and r["least"] >= 0.15, (cols, out)
        for count, same in r["near"].values():
            assert count >= 4 and same == 0, (cols, out)


@needs_node
def test_the_small_lawns_have_three_looks_and_one_choice_between_them(tmp_path):
    """One function chooses a small lawn's look. Gardens that stand near each other differ, at every block."""
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
const mod = (a, n) => ((a % n) + n) % n;
const bad = { row: 0, along: 0, facing: 0, twoApart: 0, above: 0, patioRow: 0, patioAlong: 0, patioFacing: 0 }, used = new Set();
for (let x = -20; x <= 20; x++) for (let y = -20; y <= 20; y++) for (const nth of [0, 1, 2]) {
  const look = (n = nth, dx = 0, dy = 0) => T.lawnLook({ x: x + dx, y: y + dy }, n), patio = (n = nth, dx = 0, dy = 0) => T.eastLawn({ x: x + dx, y: y + dy }, n);
  used.add(look());
  // the neighbour in the row, the same place in the next block, in the other row of the pair and in the pair above
  if (nth < 2 && look() === look(nth + 1)) bad.row++;
  if (look() === look(nth, 1)) bad.along++;
  if (mod(y, 3) === 1 && look() === look(nth, 0, 1)) bad.facing++;
  // the two project rows with one row of parks, or of the square, between them
  if (mod(y, 3) && mod(y + 2, 3) && look() === look(nth, 0, 2)) bad.twoApart++;
  if (look() === look(nth, 0, 3)) bad.above++;
  if (nth < 2 && patio() === patio(nth + 1)) bad.patioRow++;
  if (patio() === patio(nth, 1)) bad.patioAlong++;
  if (mod(y, 3) === 1 && patio() === patio(nth, 0, 1)) bad.patioFacing++;
}
// three looks of different ground, about the axis: paths, rounds and beds
const shapes = [256, 350, 480, 640].map((W) => [W, new Set([0, 1, 2].map((k) => { const t = T.SIDE_LAWN(W, W / 2, k); return [t.paths.length, t.rounds.length].join(); })).size]);
console.log(JSON.stringify({ bad, used: [...used].sort(), shapes }));
""")
    assert set(out["bad"].values()) == {0}, out
    assert out["used"] == [0, 1, 2] and all(n == 3 for _, n in out["shapes"]), out


@needs_node
def test_a_street_gardens_template_does_not_repeat_within_five_rows(tmp_path):
    """The garden at the street differs from the one of every project row within 5 rows of blocks (rows 3k + 1 and 3k + 2): the next repeat is two pairs down."""
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
const mod = (a, n) => ((a % n) + n) % n;
const near = [];
let compared = 0, far = 0;
for (let x = -20; x <= 20; x++) for (let y = -20; y <= 20; y++) {
  if (!mod(y, 3)) continue;   // no project stands there
  for (let d = 1; d <= 6; d++) {
    if (!mod(y + d, 3)) continue;
    const same = T.gardenTemplate({ x, y }, true) === T.gardenTemplate({ x, y: y + d }, true);
    if (d <= 5) { compared++; if (same) near.push([x, y, d]); }
    else if (same) far++;
  }
}
console.log(JSON.stringify({ near: near.slice(0, 5), compared, far }));
""")
    assert out["near"] == [] and out["compared"] > 3000 and out["far"] > 0, out


@needs_node
def test_in_a_city_of_mixed_widths_no_two_gardens_that_face_or_stand_near_each_other_are_one_composition(tmp_path):
    """Plans of 3 to 40 projects over many mixes of widths. A composition is read from the block's ground: paths, rounds, beds, tree beds and a lake. What a person
    sees together differs: neighbours in a row, gardens that overlap by 200 px or more across one street, the gardens at the street of the next block along a row and
    of the pair above. One case is left, by its rule: a garden that is not at the street takes the pond garden or the cafe only, so across the street from the other
    row's garden at the street it may be the same cafe."""
    out = run_node(tmp_path, CHECK + r"""
import { partsOf } from "@JS@/office/city/plan.js";
import * as T from "@JS@/office/city/templates.js";
const mod = (a, n) => ((a % n) + n) % n;
const CAFE = "1,0,0,1,0";
function gardensOf(plan, blk) {
  const { features } = blockDecor(plan, blk.b, null);
  return partsOf(plan, blk.b).lots.filter((l) => l.kind === "garden").map((lot) => {
    const patio = lot.patio !== undefined, cut = patio && lot.w >= 640 ? 290 : 0;
    // the way to the terrace is the patio's, not the garden's
    const mine = (x) => x >= lot.x + cut && x < lot.x + lot.w, way = (r) => patio && r[0] === lot.x + 118;
    const c = { paths: 0, rounds: 0, beds: 0, decks: 0, treebeds: 0 };
    let lake = null;
    for (const g of features) {
      if (g.f === "paths") { c.paths += g.rects.filter((r) => mine(r[0]) && !way(r)).length; c.rounds += g.rounds.filter((r) => mine(r[0])).length; }
      else if ((g.f === "bed" || g.f === "deck" || g.f === "treebed") && mine(g.x)) c[g.f + "s"]++;
      else if (g.f === "pond" && mine(g.parts[0][0])) lake = JSON.stringify(T.lakeShape(g.sig));
    }
    // a flower garden lays more beds on a wider lot
    c.beds = Math.min(c.beds, 3);
    const k = (patio && lot.w < 640 ? "patio " : "") + Object.values(c).join() + (lake ? " lake" : "");
    return { k, lake, x: lot.x - blk.x, w: lot.w, street: lot.x + lot.w === blk.x + blk.w };
  });
}
const alike = (a, b) => a.k === b.k && (a.lake === null || a.lake === b.lake);
const MIXES = [[3], [4], [5], [6], [7], [8], [9], [10], [11], [12], [3, 4, 5, 6, 7, 8, 9, 10, 11, 12], [4, 3, 3, 5, 3, 4], [3, 4, 5, 8, 9, 13, 14], [3, 6, 4, 7], [8, 3, 3, 3, 5]];
const bad = [], kinds = new Set(), seen = { row: 0, street: 0, along: 0, above: 0 };
let excepted = 0;
for (const mix of MIXES) for (const n of [3, 6, 12, 24, 40]) {
  const plan = cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: mix[i % mix.length] })));
  const at = new Map(plan.blocks.filter((b) => b.kind === "project").map((b) => [b.b.x + "," + b.b.y, gardensOf(plan, b)]));
  const judge = (name, a, b) => { seen[name]++; if (alike(a, b)) bad.push([name, mix.join(), n, a, b]); };
  for (const [key, here] of at) {
    const [x, y] = key.split(",").map(Number);
    here.forEach((a) => kinds.add(a.k));
    for (let i = 1; i < here.length; i++) judge("row", here[i - 1], here[i]);
    if (mod(y, 3) === 1) for (const a of here) for (const b of at.get(x + "," + (y + 1)) || []) {
      if (Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) < 200) continue;
      if (a.street !== b.street && a.k === CAFE && b.k === CAFE) { excepted++; continue; }
      judge("street", a, b);
    }
    const street = here.find((g) => g.street);
    for (const [name, dx, dy] of [["along", 1, 0], ["above", 0, 3]]) {
      const other = (at.get((x + dx) + "," + (y + dy)) || []).find((g) => g.street);
      // a patio's lawn has two looks only, chosen by its place in the row, which two blocks need not share
      if (street && other && !(street.k.startsWith("patio") && name === "along")) judge(name, street, other);
    }
  }
}
console.log(JSON.stringify({ n: bad.length, bad: bad.slice(0, 4), seen, excepted, kinds: [...kinds].sort() }));
""")
    print(out)
    assert out["n"] == 0, out
    assert min(out["seen"].values()) > 300, out
    assert out["excepted"] < out["seen"]["street"] / 50, "the case left is rare"
    assert len(out["kinds"]) == 9, "4 templates, 3 small lawns and 2 patio lawns, each read apart from the others"


# CL2c: the way in. Every building in a block with x and y from -3 to 3 of a city of one width, with and without the ways' keep-outs ("without" is the same block
# with nothing to step aside for).
WAYS = r"""
import { partsOf } from "@JS@/office/city/plan.js";
import { lightsOf, requestsOf, placeRequests } from "@JS@/office/city/compose.js";
const walk = function* () {
  for (const cols of [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]) {
    const plan = cityPlan(Array.from({ length: 120 }, (_, i) => ({ id: "p" + i, cols })));
    for (const f of plan.buildings) {
      if (Math.abs(f.b.x) > 3 || Math.abs(f.b.y) > 3) continue;
      const blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y);
      const lot = partsOf(plan, f.b).lots.find((l) => l.patio === f.id);
      for (const dress of IDS) yield { cols, plan, f, blk, lot, dress };
    }
  }
};
"""


@needs_node
def test_a_path_leads_from_the_sidewalk_to_the_terrace_and_the_sidewalk_loses_nothing(tmp_path):
    out = run_node(tmp_path, CHECK + WAYS + r"""
let blocks = 0, other = 0;
const noPath = [], on = [], counts = [], steps = [], lamps = [], garden = [], moved = {}, mouth = {};
for (const { cols, plan, f, blk, lot, dress } of walk()) {
  blocks++;
  const where = [cols, dress, blk.b.x, blk.b.y];
  const { features, items } = blockDecor(plan, blk.b, dress);
  const deck = f.y + f.h - 2, edge = blk.y + blk.h;
  const rects = features.filter((g) => g.f === "paths").flatMap((g) => g.rects).filter(([x, y, w, h]) => w === 24 && y <= deck && y >= deck - 2 && y + h === edge);
  const way = rects.find(([x]) => x === lot.x + 118);
  if (!way) { noPath.push(where); continue; }
  // the ways of every patio of the block: a neighbour's way displaces pieces too
  const ways = partsOf(plan, blk.b).lots.filter((l) => l.patio !== undefined).map((l) => rects.find(([x]) => x === l.x + 118));
  const stands = (r) => ways.find((w) => r.x - 2 < w[0] + 24 && r.x + r.w + 2 > w[0]);
  const strip = { x: way[0], y: deck, w: 24, h: edge + SIDEWALK - deck };
  for (const it of items) if (it.kind !== "patio" && meets(rectOf(it), strip)) on.push([...where, it.kind, it.x - lot.x, it.y - blk.y]);
  const asked = requestsOf(plan, blk.b, dress, 7);
  const free = placeRequests({ ...asked, keepouts: asked.keepouts.filter((k) => !k.owner.startsWith("path:patio")) }, 7).items;
  const south = (list) => list.filter((i) => i.y >= edge);
  const a = south(free), b = south(items);
  const tally = (list) => ["lamp", "tree", "pine", "bench"].map((k) => list.filter((i) => i.kind === k).length).join();
  if (tally(a) !== tally(b)) counts.push([...where, tally(a), tally(b)]);
  const same = (p, q) => p.kind === q.kind && p.x === q.x && p.y === q.y && p.seed === q.seed;
  for (const p of a.filter((p) => !b.some((q) => same(p, q)))) {
    const q = b.find((q) => q.kind === p.kind && q.seed === p.seed);
    moved[cols] = (moved[cols] || 0) + 1;
    if (!q) { steps.push([...where, p.kind, "lost"]); continue; }
    const r = rectOf(p), s = rectOf(q);
    // it stood in a way; it steps to the nearer side, 2 px clear of the stone and not a px further
    const hit = stands(r);
    if (!hit) { steps.push([...where, p.kind, "moved without standing in a way", p.x - blk.x]); continue; }
    const west = hit[0] - 2 - (r.x + r.w), east = hit[0] + 24 + 2 - r.x;
    const least = -west <= east ? west : east;
    const door = f.x + 256;
    // a bench whose step would take a tree's room takes another tree gap instead, clear of the way
    const crowded = p.kind === "bench" && b.some((t) => isTree(t.kind) && gap(rectOf({ ...p, x: p.x + least }), rectOf(t)) < 2);
    const landed = crowded ? (q.x - blk.x) % 96 === 0 && !stands(s) : q.x - p.x === least;
    if (crowded) other++;
    if (!(q.y === p.y && landed && s.x >= blk.x && s.x + s.w <= blk.x + blk.w && Math.abs(q.x - door) >= 48)) steps.push([...where, p.kind, p.x - hit[0], q.x - p.x, least]);
  }
  // off the sidewalk the way only takes what stands in its mouth, a hedge, a flower box or a tree; everything else stays where it was
  const inner = (list) => list.filter((i) => i.y < edge);
  const before = inner(free), after = inner(items);
  for (const p of after) if (!before.some((q) => same(p, q))) garden.push([...where, "new", p.kind, p.x - lot.x, p.y - blk.y]);
  for (const p of before.filter((p) => !after.some((q) => same(p, q)))) {
    const r = rectOf(p);
    mouth[p.kind] = (mouth[p.kind] || 0) + 1;
    if (!(["hedge", "flowers", "tree", "pine"].includes(p.kind) && stands(r) && r.y + r.h + 2 > deck)) garden.push([...where, "lost", p.kind, p.x - lot.x, p.y - blk.y]);
  }
  const composed = items.filter((i) => i.kind === "lamp").map((i) => ({ x: i.x, y: i.y }));
  if (JSON.stringify(lightsOf(plan, blk.b, dress).lamps) !== JSON.stringify(composed)) lamps.push(where);
}
console.log(JSON.stringify({ blocks, other, noPath: noPath.slice(0, 3), on: on.slice(0, 5), counts: counts.slice(0, 5), steps: steps.slice(0, 5), lamps: lamps.slice(0, 3), garden: garden.slice(0, 5), moved, mouth }));
""")
    assert out["blocks"] >= 8 * 9 * 20, out
    assert out["noPath"] == [] and out["on"] == [] and out["counts"] == [] and out["steps"] == [] and out["lamps"] == [], out
    assert sorted(out["moved"]) == ["10", "11", "4", "5", "6", "7", "8"], "only where a piece stood in the way"
    assert out["other"] > 0, "the case of a crowded bench is real"
    assert out["garden"] == [] and out["mouth"]["hedge"] > 0 and out["mouth"]["tree"] > 0, out


@needs_node
def test_a_block_with_three_patios_has_three_ways_in_and_each_keeps_the_sidewalks_pieces(tmp_path):
    """Neighbours of a row each have a patio: three decks, three ways, two lamps and, in June, one fire each; no way shares an owner with another, the sidewalk
    loses nothing to any of them and `lightsOf` equals the composed block. The slice is written by hand: three buildings of 3 columns, 384 px wall to wall."""
    out = run_node(tmp_path, CHECK + r"""
import { lightsOf, requestsOf, placeRequests } from "@JS@/office/city/compose.js";
const blk = { b: { x: 1, y: 1 }, x: 3600, y: 736, w: 3456, h: 592, kind: "project" };
const lots = [], buildings = [];
["a", "b", "c"].forEach((id, i) => {
  const x = blk.x + i * 1152;
  buildings.push({ id, x: x + 32, y: blk.y + 32, w: 768, h: 464, b: blk.b, wide: false, floors: 1 });
  lots.push({ b: blk.b, x, y: blk.y, w: 832, h: 592, seed: 11 + i, project: id, kind: "built" });
  lots.push({ b: blk.b, nth: i, patio: id, x: x + 832, y: blk.y, w: 320, h: 592, seed: 21 + i, kind: "garden" });
});
const slice = { key: "hand", range: { bx0: 1, bx1: 1, by0: 1, by1: 1 }, index: new Map([["1,1", 0]]), blocks: [blk], lots, buildings };
const res = {};
const patios = lots.filter((l) => l.patio !== undefined), edge = blk.y + blk.h;
for (const dress of IDS) {
  const { items, features } = blockDecor(slice, blk.b, dress);
  const ways = features.filter((g) => g.f === "paths").flatMap((g) => g.rects).filter(([x, y, w, h]) => w === 24 && y + h === edge && patios.some((l) => x === l.x + 118));
  const on = [];
  for (const [x, y] of ways) { const strip = { x, y, w: 24, h: edge + SIDEWALK - y }; for (const it of items) if (it.kind !== "patio" && meets(rectOf(it), strip)) on.push([it.kind, it.x, it.y]); }
  const posts = patios.map((l) => items.filter((i) => i.kind === "lamp" && i.x >= l.x && i.x < l.x + 260 && i.y >= blk.y + 32 + 464 - 172 && i.y < blk.y + 32 + 464).length);
  const asked = requestsOf(slice, blk.b, dress, 7);
  const free = placeRequests({ ...asked, keepouts: asked.keepouts.filter((k) => !k.owner.startsWith("path:patio")) }, 7).items;
  const south = (list) => ["lamp", "tree", "pine", "bench"].map((k) => list.filter((i) => i.y >= edge && i.kind === k).length).join();
  const owners = asked.keepouts.filter((k) => k.owner.startsWith("path:patio")).map((k) => k.owner);
  const lit = lightsOf(slice, blk.b, dress);
  const at = (kind) => JSON.stringify(items.filter((i) => i.kind === kind).map((i) => ({ x: i.x, y: i.y })));
  res[String(dress)] = { patios: items.filter((i) => i.kind === "patio").length, ways: ways.length, owners: new Set(owners).size, on, posts, south: [south(free), south(items)],
    fires: items.filter((i) => i.kind === "bonfire").length, lit: JSON.stringify(lit.lamps) === at("lamp") && JSON.stringify(lit.fires) === at("bonfire") };
}
console.log(JSON.stringify(res));
""")
    assert len(out) == 9
    for dress, r in out.items():
        assert r["patios"] == 3 and r["ways"] == 3 and r["owners"] == 3 and r["on"] == [], (dress, r)
        assert r["posts"] == [2, 2, 2] and r["south"][0] == r["south"][1] and r["lit"] is True, (dress, r)
        assert r["fires"] == (3 if dress == "june" else 0), (dress, r)


@needs_node
def test_the_back_hedge_of_a_parcel_at_its_blocks_west_edge_starts_past_the_sidewalks_corner_tree(tmp_path):
    """The west sidewalk's first tree reaches the block's corner: the hedge row of the parcel there starts clear of it, so no hedge is asked only to be dropped."""
    out = run_node(tmp_path, CHECK + PLANS + r"""
const gaps = [];
let west = 0;
for (const plan of PLANS) for (const blk of plan.blocks) {
  if (blk.kind !== "project") continue;
  const { items } = blockDecor(plan, blk.b, null);
  for (const lot of partsOf(plan, blk.b).lots) {
    if (lot.kind !== "built" || lot.x !== blk.x) continue;
    west++;
    const row = items.filter((i) => i.kind === "hedge" && i.y === lot.y + 28 && i.x >= lot.x && i.x < lot.x + lot.w).map((i) => i.x - lot.x);
    if (Math.min(...row) !== 22 || !items.some((i) => i.kind !== "hedge" && i.x === blk.x - 16 && i.y === blk.y + 48)) gaps.push([blk.b.x, blk.b.y, Math.min(...row)]);
  }
}
console.log(JSON.stringify({ west, gaps: gaps.slice(0, 5) }));
""")
    assert out["west"] > 50 and out["gaps"] == [], out
