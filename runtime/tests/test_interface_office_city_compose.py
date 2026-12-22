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
  const items = cityDecor(plan, dress), bad = [];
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
  return { n: items.length, bad };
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
SIZES_OF_PLANS = {"small": [0, 1, 3, 6], "20": [20], "60": [60]}


@needs_node
@pytest.mark.parametrize("third", [0, 1, 2])
@pytest.mark.parametrize("group", list(SIZES_OF_PLANS))
def test_no_two_pieces_meet_and_no_piece_stands_where_it_is_not_owed_for_no_dress_and_every_dress(tmp_path, group, third):
    out = run_node(tmp_path, CHECK + r"""
const sizes = @SIZES@, mine = IDS.slice(@THIRD@ * 3, @THIRD@ * 3 + 3);
const res = { ids: IDS, mine: mine.length, runs: 0, bad: [], minItems: 1e9 };
for (const n of sizes) for (const shift of [0, 1, 2]) {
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
""".replace("@SIZES@", str(SIZES_OF_PLANS[group])).replace("@THIRD@", str(third)))
    assert out["ids"] == [None, "christmas", "carnival", "june", "halloween", "spring", "summer", "autumn", "winter"], "9 dresses, in thirds of 3"
    plans = sum(1 if n == 0 else 3 for n in SIZES_OF_PLANS[group])
    assert out["mine"] == 3 and out["runs"] == 3 * plans, f"{plans} plans and 3 dresses"
    assert out["bad"] == [], "no keep-out is met by a piece that does not own it, no two pieces meet, no foot is in a street"
    assert out["own"] == [0] * 3, "and the step's own layout is clean for every dress"
    assert out["minItems"] > 100


@needs_node
def test_the_same_plan_and_dress_give_the_same_list_and_every_piece_has_a_row(tmp_path):
    out = run_node(tmp_path, CHECK + r"""
const plan = cityPlan([3, 4, 5, 3, 8, 4].map((c, i) => ({ id: "p" + i, cols: c })));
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
res.share = alone.items.every(inRing) && alone.features.every((f) => f.f === "shadow") && sliceEqual;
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
    assert out["parasolOnPatio"] is True and out["lampOnPatio"] is False, "a parasol is on the patio's list, a lamp is not"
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
def test_every_side_garden_of_nine_ten_and_eleven_columns_holds_at_least_six_trees_with_and_without_a_dress(tmp_path):
    """CL2a (spec 11, 3.5 minima): a 10-column building's east garden holds exactly 6 trees (the patio takes 4), the least any garden may hold."""
    out = run_node(tmp_path, CHECK + r"""
const plan = cityPlan([9, 10, 11].map((c, i) => ({ id: "p" + i, cols: c })));
const rows = [];
for (const dress of [null, "christmas", "halloween"]) {
  const items = cityDecor(plan, dress);
  for (const lot of plan.lots.filter((l) => l.kind === "garden")) {
    const n = items.filter((it) => (it.kind === "tree" || it.kind === "pine") && it.x >= lot.x && it.x <= lot.x + lot.w && it.y >= lot.y + 28 && it.y <= lot.y + 568).length;
    rows.push([String(dress), lot.project || lot.b.x + "," + lot.b.y, lot.side, lot.w, n]);
  }
}
console.log(JSON.stringify({ rows }));
""")
    assert len(out["rows"]) >= 12, "gardens of 9, 10 and 11 columns, on both sides, for three dresses"
    assert all(n >= 6 for *_, n in out["rows"]), f"every garden holds at least 6 trees: {[r for r in out['rows'] if r[-1] < 6]}"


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
let edge = 0, same = 0; const used = new Set(), gardens = new Set();
for (let x = -4; x <= 4; x++) for (let y = -4; y <= 4; y++) {
  const b = { x, y }; used.add(T.parkTemplate(b));
  if (T.parkTemplate(b) === T.parkTemplate({ x: x + 1, y }) || T.parkTemplate(b) === T.parkTemplate({ x, y: y + 1 })) edge++;
  if (T.gardenTemplate(b, -1) === T.gardenTemplate(b, 1)) same++;
  gardens.add(T.gardenTemplate(b, -1)); gardens.add(T.gardenTemplate(b, 1));
}
console.log(JSON.stringify({ edge, same, used: [...used].sort(), gardens: [...gardens].sort(), parks: Object.keys(T.PARKS).sort(), all: Object.keys(T.GARDENS).sort() }));
""")
    assert out["edge"] == 0 and out["same"] == 0
    assert out["used"] == out["parks"] and len(out["used"]) == 5 and out["gardens"] == out["all"] and len(out["all"]) == 4


@needs_node
def test_no_two_lakes_of_a_window_of_five_by_five_blocks_look_alike(tmp_path):
    out = run_node(tmp_path, CHECK + TEMPLATES + r"""
let repeats = 0;
for (let x0 = -7; x0 <= 3; x0++) for (let y0 = -7; y0 <= 3; y0++) {
  const seen = new Set();
  for (let x = x0; x < x0 + 5; x++) for (let y = y0; y < y0 + 5; y++) seen.add(T.lakeSig({ x, y }));
  if (seen.size !== 25) repeats++;
}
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
