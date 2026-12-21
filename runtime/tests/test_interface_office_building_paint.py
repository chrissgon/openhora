"""Tests of the interior's painter (WP-1d): `paintInterior(plan, roomArt)` paints the plan of the building in Habblaud's order and leaves no hole, a room with its
lights off is darker than the same room lit, the dress reaches the area rooms and no other, `paintPlan` paints the interior over the outside's plain stand-in
of a building of any width, and no date of the calendar changes the building's rectangle of the outside picture except a dress that grades the whole picture
(Halloween's dusk). The pure modules run under node (the harness of the office's tests).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_building_paint.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node

PAINT = INTERFACE / "js" / "office" / "building" / "paint.js"

# the hash (the `sum` of test_interface_dress_calendar.py) of the plain building of three areas with 1, 2 and 4 desks, recorded by WP-1d on its first green run
PLAIN_THREE_AREAS = 1338219424  # WP-1e: the unused slot is an unlit empty room (it was 1339719791: the outside's grey stand-in)

PREAMBLE = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { paintInterior } from "@JS@/office/building/paint.js";
import { paintPlan } from "@JS@/app/dress.js";
import { rowOf, ROWS } from "@JS@/office/dress/calendar.js";
import { outsideGeo, outsideWith } from "@JS@/office/art/decor/scenes.js";
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
const three = () => planBuilding([{ key: "design", desks: 1 }, { key: "engineering", desks: 2 }, { key: "marketing", desks: 4 }]);
const luminance = (buf, r) => {
  let total = 0, n = 0;
  for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) { const i = (y * buf.w + x) * 4; total += 0.2126 * buf.data[i] + 0.7152 * buf.data[i + 1] + 0.0722 * buf.data[i + 2]; n++; }
  return total / n;
};
const out = {};
"""


def run(tmp_path, body: str):
    return run_node(tmp_path, PREAMBLE + body + "\nconsole.log(JSON.stringify(out));\n")


@needs_node
def test_the_interior_paints_every_room_and_leaves_no_hole(tmp_path):
    out = run(tmp_path, """
const plan = three();
const buf = paintInterior(plan, null);
out.size = [buf.w, buf.h];
out.holes = plan.rooms.map((r) => {
  let holes = 0;
  for (let y = r.px.y + 32; y < r.px.y + r.px.h; y++) for (let x = r.px.x; x < r.px.x + r.px.w; x++) if (buf.data[(y * buf.w + x) * 4 + 3] !== 255) holes++;
  return [r.role, holes];
});
""")
    assert out["size"] == [1024, 464]
    assert [h for _, h in out["holes"]] == [0] * len(out["holes"]), out["holes"]


@needs_node
def test_a_dark_room_is_darker_than_a_lit_one(tmp_path):
    out = run(tmp_path, """
const rect = (plan, key) => plan.rooms.find((r) => r.key === key).px;
const dark = planBuilding([{ key: "design", desks: 0 }]);
const lit = planBuilding([{ key: "design", desks: 1 }]);
out.dark = luminance(paintInterior(dark, null), rect(dark, "design"));
out.lit = luminance(paintInterior(lit, null), rect(lit, "design"));
""")
    assert out["dark"] < out["lit"] * 0.85, "the lights-off colour lies over the room"


@needs_node
def test_the_dress_reaches_the_area_rooms_only(tmp_path):
    out = run(tmp_path, """
const plan = three();
const plain = paintInterior(plan, null);
const dressed = paintInterior(plan, rowOf("halloween").art.room);
const same = (r) => { for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) for (let c = 0; c < 4; c++) if (plain.data[(y * plain.w + x) * 4 + c] !== dressed.data[(y * plain.w + x) * 4 + c]) return false; return true; };
out.same = plan.rooms.map((r) => [r.role, same(r.px)]);
""")
    assert [(role, same) for role, same in out["same"] if role != "area"] == [(role, True) for role, _ in out["same"] if role != "area"], "no dress outside an area room"
    assert [same for role, same in out["same"] if role == "area"] == [False, False, False, False], "every area room, the unused slot too, is dressed"


@needs_node
def test_the_plain_building_keeps_its_pixels(tmp_path):
    out = run(tmp_path, "const a = paintPlan(null, three()); out.hash = sum(a.data); out.size = [a.w, a.h];")
    assert out["size"] == [1664, 1104]
    assert out["hash"] == PLAIN_THREE_AREAS, out["hash"]


@needs_node
def test_no_date_changes_the_building_rectangle_of_the_outside_but_a_grade_of_the_whole_picture(tmp_path):
    out = run(tmp_path, """
const geo = outsideGeo(1024, 464);
const rect = (b) => { const o = []; for (let y = geo.BUILDING.y; y < geo.BUILDING.y + geo.BUILDING.h; y++) for (let x = geo.BUILDING.x; x < geo.BUILDING.x + geo.BUILDING.w; x++) {
  const i = (y * b.w + x) * 4; o.push(b.data[i], b.data[i + 1], b.data[i + 2], b.data[i + 3]); } return o; };
const plain = rect(outsideWith(null, geo));
out.rows = ROWS.map((row) => {
  const here = rect(outsideWith(row.art, geo));
  let changed = 0, alpha = 0;
  for (let i = 0; i < here.length; i++) if (here[i] !== plain[i]) { changed++; if (i % 4 === 3) alpha++; }
  return [row.id, changed, alpha];
});
""")
    ids = [row[0] for row in out["rows"]]
    assert len(ids) == 8, "every row of the calendar is tried"
    for row_id, changed, alpha in out["rows"]:
        if row_id == "halloween":
            assert changed > 0 and alpha == 0, "the dusk grades the colour of the whole picture, the stand-in's included, and makes nothing transparent"
        else:
            assert changed == 0, f"{row_id} leaves the building's rectangle as the plain picture has it"


@needs_node
def test_the_interior_is_painted_over_the_plain_stand_in_of_a_building_of_any_width(tmp_path):
    out = run(tmp_path, """
const plan = three();
const geo = outsideGeo(plan.w, plan.h);
const interior = paintInterior(plan, null);
const whole = paintPlan(null, plan);
const bare = outsideWith(null, geo);
const stand = [140, 133, 120, 255];
let wrongInterior = 0, wrongStand = 0, empty = 0;
for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) {
  const i = (y * plan.w + x) * 4, j = ((geo.BUILDING.y + y) * whole.w + geo.BUILDING.x + x) * 4;
  const px = (b, k) => [b.data[k], b.data[k + 1], b.data[k + 2], b.data[k + 3]];
  if (interior.data[i + 3] === 255) { if (px(whole, j).join() !== px(interior, i).join()) wrongInterior++; }
  else { empty++; if (px(whole, j).join() !== stand.join()) wrongStand++; }
}
out.counts = [wrongInterior, wrongStand, empty > 0];
let outer = 0;
for (let y = 0; y < whole.h; y++) for (let x = 0; x < whole.w; x++) {
  const inB = x >= geo.BUILDING.x && x < geo.BUILDING.x + geo.BUILDING.w && y >= geo.BUILDING.y && y < geo.BUILDING.y + geo.BUILDING.h;
  const i = (y * whole.w + x) * 4;
  if (!inB && [0, 1, 2, 3].some((c) => whole.data[i + c] !== bare.data[i + c])) outer++;
}
out.outer = outer;
""")
    assert out["counts"] == [0, 0, False], "the interior everywhere: the unused slot is an unlit empty room (WP-1e), no grey stand-in left"
    assert out["outer"] == 0, "the outside around the building is the geometry's own"


def test_the_painter_is_type_checked_and_pure():
    text = PAINT.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    for word in ("document", "window", "localStorage", "fetch(", "setTimeout", "Math.random"):
        assert word not in code, f"the painter is pure: `{word}`"
    imports = re.findall(r'^import\b.*?from\s+"([^"]+)"', code, re.M)
    assert all(i.startswith("../art/") or i == "./constants.js" for i in imports), imports


@needs_node
def test_the_unused_slot_of_an_odd_count_is_an_unlit_empty_room_not_the_outsides_stand_in(tmp_path):
    out = run(tmp_path, """
const plan = three();
const empty = plan.rooms.filter((r) => r.role === "area" && r.key === null);
const buf = paintPlan(null, plan);
const slot = empty[0].px;
const geo = outsideGeo(plan.w, plan.h);
const ox = Math.round(geo.BUILDING.x), oy = Math.round(geo.BUILDING.y);
let grey = 0;
for (let y = slot.y; y < slot.y + slot.h; y++) for (let x = slot.x; x < slot.x + slot.w; x++) {
  const i = ((oy + y) * buf.w + ox + x) * 4;
  if (buf.data[i] === 140 && buf.data[i + 1] === 133 && buf.data[i + 2] === 120) grey++;
}
const inside = paintInterior(plan, null);
out.count = empty.length;
out.grey = grey;
out.slotLum = luminance(inside, slot);
out.litLum = luminance(inside, plan.rooms.find((r) => r.key === "engineering").px);
out.bare = [empty[0].layout.furniture.length, empty[0].layout.wallItems.length, empty[0].desks.length, empty[0].marker, empty[0].lit];
out.even = planBuilding([{ key: "a", desks: 1 }, { key: "b", desks: 1 }]).rooms.filter((r) => r.role === "area").length;
""")
    assert out["count"] == 1 and out["even"] == 2
    assert out["bare"] == [0, 0, 0, None, False]
    assert out["grey"] == 0, "no pixel of the plain stand-in colour in the unused slot"
    assert out["slotLum"] < out["litLum"], "darker than a lit room"
