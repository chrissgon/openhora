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
PLAIN_THREE_AREAS = 1383182117  # WP-9: each window's glass is clear (alpha 0) for the sky of the hour, so the picture changed (it was 1338219424, after WP-1e's unlit empty room, 1339719791 before)

PREAMBLE = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { floorPieces, glassOf, paintInterior, wallItemOrigin } from "@JS@/office/building/paint.js";
import { renderFurniture } from "@JS@/office/art/furniture/index.js";
import { hash32 } from "@JS@/office/art/core/rng.js";
import { ramp } from "@JS@/office/art/core/color.js";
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
const glass = glassOf(plan);
const inGlass = (x, y) => glass.some((g) => x >= g.x && y >= g.y && x < g.x + g.w && y < g.y + g.h);
let wrongInterior = 0, wrongStand = 0, empty = 0, glassKept = 0;
for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) {
  const i = (y * plan.w + x) * 4, j = ((geo.BUILDING.y + y) * whole.w + geo.BUILDING.x + x) * 4;
  const px = (b, k) => [b.data[k], b.data[k + 1], b.data[k + 2], b.data[k + 3]];
  if (inGlass(x, y)) { if (px(whole, j).join() === px(interior, i).join()) glassKept++; else wrongInterior++; }
  else if (interior.data[i + 3] === 255) { if (px(whole, j).join() !== px(interior, i).join()) wrongInterior++; }
  else { empty++; if (px(whole, j).join() !== stand.join()) wrongStand++; }
}
out.counts = [wrongInterior, wrongStand, empty > 0];
out.glassKept = glassKept;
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
    assert out["glassKept"] > 0, "a window's glass is the interior's own raw pixels, not the outside's stand-in"


def test_the_painter_is_type_checked_and_pure():
    text = PAINT.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    for word in ("document", "window", "localStorage", "fetch(", "setTimeout", "Math.random"):
        # `window` is also a kind of wall item (a string of the painter): only the browser's global counts, with the pattern of the walk and idle tests
        found = re.search(r"(?<![\w\"'])window(?![\w\"':])", code) if word == "window" else word in code
        assert not found, f"the painter is pure: `{word}`"
    imports = re.findall(r'^import\b.*?from\s+"([^"]+)"', code, re.M)
    assert all(i.startswith("../art/") or i in ("./constants.js", "./depth.js") for i in imports), imports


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


DEPTH_PREAMBLE = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { floorPieces } from "@JS@/office/building/paint.js";
import { compareDepth, figureCovers, footTiles, sortByFoot } from "@JS@/office/building/depth.js";
import { ROWS } from "@JS@/office/dress/calendar.js";
import { FURNITURE } from "@JS@/office/art/api.js";
const out = {};
"""


def run_depth(tmp_path, body: str):
    return run_node(tmp_path, DEPTH_PREAMBLE + body + "\nconsole.log(JSON.stringify(out));\n")


@needs_node
def test_pieces_are_sorted_by_foot_line_then_x_then_id(tmp_path):
    out = run_depth(tmp_path, """
const a = { id: "b", ay: 100, ax: 40 }, b = { id: "a", ay: 100, ax: 40 }, c = { id: "z", ay: 100, ax: 10 }, d = { id: "q", ay: 90, ax: 200 };
out.order = sortByFoot([a, b, c, d]).map((p) => p.id);
out.covers = [figureCovers(120, 100), figureCovers(100, 100), figureCovers(99, 100)];
""")
    assert out["order"] == ["q", "z", "a", "b"]
    assert out["covers"] == [True, True, False], "a figure standing lower than a desk covers it, one standing higher is covered"


@needs_node
def test_the_christmas_gifts_and_the_plant_are_drawn_by_their_foot_line(tmp_path):
    out = run_depth(tmp_path, """
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "eng", desks: 2 }, { key: "mkt", desks: 4 }, { key: "ops", desks: 3 }]);
const pieces = floorPieces(plan, ROWS.find((r) => r.id === "christmas").art.room);
const rooms = plan.rooms.filter((r) => r.role === "area");
out.rooms = rooms.map((room) => {
  const inside = pieces.filter((p) => p.x >= room.px.x && p.x < room.px.x + room.px.w && p.y >= room.px.y && p.y < room.px.y + room.px.h);
  const feet = inside.map((p) => p.ay);
  const gifts = inside.filter((p) => p.kind === "prop");
  // every other piece whose sprite overlaps one of the dress's props (the gifts, the tree, the snow pile): the one with the lower foot line comes later in the list (is drawn over)
  const overlaps = (p, g) => { const a = p.base.buf.bounds(), b = g.base.buf.bounds(); const ax = p.x - p.base.ax + a.x, ay = p.y - p.base.ay + a.y, bx = g.x - g.base.ax + b.x, by = g.y - g.base.ay + b.y; return ax < bx + b.w && bx < ax + a.w && ay < by + b.h && by < ay + a.h; };
  const pairs = [];
  for (const g of gifts) for (const p of inside) if (p !== g && overlaps(p, g)) pairs.push([(p.ay > g.ay), pieces.indexOf(p) > pieces.indexOf(g)]);
  return { sorted: feet.every((v, i) => i === 0 || feet[i - 1] <= v), gifts: gifts.length, pairs };
});
""")
    assert all(r["sorted"] for r in out["rooms"]), "every piece of a room comes after the ones with a higher foot line"
    assert all(r["gifts"] == 3 for r in out["rooms"]), "the tree, the gifts and the snow pile"
    pairs = [pair for r in out["rooms"] for pair in r["pairs"]]
    assert pairs, "some piece overlaps a prop's sprite (the potted plants, the lamp)"
    assert all(lower == later for lower, later in pairs), "what stands lower is painted later, so it covers the prop (a plant covers the gifts behind it); what stands higher is covered by it"


@needs_node
def test_decor_never_shares_a_footprint_tile_with_furniture_in_any_dress(tmp_path):
    out = run_depth(tmp_path, """
const keys = []; for (let i = 0; i < 48; i++) keys.push("room-" + i);
let props = 0; const bad = [];
for (let n = 0; n < keys.length; n += 2) {
  const plan = planBuilding(keys.slice(n, n + 2).map((key) => ({ key, desks: 4 })));
  const furniture = plan.rooms.flatMap((r) => r.layout.furniture.filter((f) => FURNITURE[f.kind].mount === "floor").map((f) => [f, FURNITURE[f.kind].footprint]));
  for (const row of ROWS) {
    if (!row.art.room || !row.art.room.props) continue;
    for (const p of floorPieces(plan, row.art.room).filter((q) => q.kind === "prop")) {
      props++;
      const b = p.base.buf.bounds();
      const t = footTiles({ x: p.x + b.x, y: p.y + b.y, w: b.w, h: b.h });
      for (const [f, fp] of furniture) if (t.x1 >= f.tx && t.x0 < f.tx + fp.w && t.y1 >= f.ty && t.y0 < f.ty + fp.h) bad.push([row.id, f.kind, f.tx, f.ty]);
    }
  }
}
out.props = props; out.bad = bad;
""")
    assert out["props"] > 100
    assert out["bad"] == [], out["bad"]


@needs_node
def test_the_occluders_are_the_pieces_of_the_floor_as_pictures_of_their_own(tmp_path):
    out = run_depth(tmp_path, """
import { paintOccluders, paintInterior } from "@JS@/office/building/paint.js";
import { zOf } from "@JS@/blocks/world-marks.js";
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "eng", desks: 4 }]);
const result = { dresses: {} };
for (const id of ["winter", "carnival", "christmas"]) {
  const art = ROWS.find((r) => r.id === id).art.room;
  const pieces = floorPieces(plan, art);
  const list = paintOccluders(plan, art);
  const inside = paintInterior(plan, art);
  // the pixels a later piece (any pixel of its sprite, a shadow too) lies over are the interior's own mix, not the copy's
  const later = (index) => {
    const covered = new Set();
    for (const q of pieces.slice(index + 1)) for (const s of [q.base, q.front]) {
      if (!s) continue;
      for (let y = 0; y < s.buf.h; y++) for (let x = 0; x < s.buf.w; x++) if (s.buf.data[(y * s.buf.w + x) * 4 + 3]) covered.add((q.y - s.ay + y) * inside.w + (q.x - s.ax + x));
    }
    return covered;
  };
  let opaque = 0, differ = 0, hanging = 0;
  const hangs = plan.rooms.filter((r) => r.role === "area").flatMap((r) => art.props().filter((p) => p.kind !== "prop").map((p) => ({ x: r.px.x + 32 + p.x, y: r.px.y + p.y, w: p.buf.w, h: p.buf.h })));
  for (const o of list) {
    const covered = later(pieces.findIndex((q) => q.id === o.id));
    for (let y = 0; y < o.buf.h; y++) for (let x = 0; x < o.buf.w; x++) {
      const i = (y * o.buf.w + x) * 4;
      if (o.buf.data[i + 3] !== 255) continue;
      const ax = o.x + x, ay = o.y + y;
      if (covered.has(ay * inside.w + ax)) continue;
      opaque++;
      if (hangs.some((h) => ax >= h.x && ax < h.x + h.w && ay >= h.y && ay < h.y + h.h)) hanging++;
      const j = (ay * inside.w + ax) * 4;
      if (inside.data[j] !== o.buf.data[i] || inside.data[j + 1] !== o.buf.data[i + 1] || inside.data[j + 2] !== o.buf.data[i + 2]) differ++;
    }
  }
  result.dresses[id] = { pieces: pieces.length, copies: list.length, opaque, differ, hanging };
}
out.result = result;
out.z = [zOf(100, false), zOf(100, true), zOf(99.5, true)];
""")
    for name, r in out["result"]["dresses"].items():
        assert r["copies"] > 20 and r["copies"] <= r["pieces"], (name, r)
        assert r["differ"] == 0, f"{name}: a copy shows against the interior where nothing covers it: {r}"
    assert out["result"]["dresses"]["carnival"]["hanging"] > 0, "the carnival's hanging pieces lie over some copies (they are in them)"
    assert out["z"] == [200, 201, 199], "a figure on a piece's foot line is over it; one a half pixel above is not"


@needs_node
def test_a_piece_no_figure_can_stand_behind_has_no_copy(tmp_path):
    out = run_depth(tmp_path, """
import { paintOccluders } from "@JS@/office/building/paint.js";
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "eng", desks: 4 }]);
const all = floorPieces(plan, null), copies = paintOccluders(plan, null);
out.all = all.length; out.copies = copies.length;
out.ids = new Set(copies.map((c) => c.id)).size;
""")
    assert 0 < out["copies"] < out["all"], "the pieces that stand against a wall, with nothing walkable above them, have no copy"
    assert out["ids"] == out["copies"]


@needs_node
def test_a_windows_glass_is_clear_for_the_sky(tmp_path):
    """Report 2: the window showed the garland behind it. The painter leaves the glass clear and the view lays the hour's sky under it."""
    out = run(tmp_path, """
const plan = three();
const art = rowOf("christmas").art.room;
const interior = paintInterior(plan, art);
const whole = paintPlan("christmas", plan);
const geo = outsideGeo(plan.w, plan.h);
const B = geo.BUILDING;
const glass = glassOf(plan);
const items = new Map(plan.rooms.flatMap((r) => r.layout.wallItems.map((it) => [it.id, it])));
// the pixels a piece of the floor paints over the glass on purpose (a tall plant stands in front of the wall)
const mask = new Set();
for (const p of floorPieces(plan, art)) for (const s of [p.base, p.front]) {
  if (!s) continue;
  for (let y = 0; y < s.buf.h; y++) for (let x = 0; x < s.buf.w; x++) if (s.buf.data[(y * s.buf.w + x) * 4 + 3] === 255) mask.add((p.y - s.ay + y) * plan.w + (p.x - s.ax + x));
}
const pine = new Set(Object.values(ramp("#2e6e45", 0.07)).filter((v) => typeof v === "string").map((v) => v.toLowerCase()));
const hex = (b, x, y) => { const i = (y * b.w + x) * 4; return "#" + [0, 1, 2].map((c) => b.data[i + c].toString(16).padStart(2, "0")).join(""); };
let checked = 0, opaqueInterior = 0, opaqueWhole = 0, pineSeen = 0;
for (const g of glass) {
  const it = items.get(g.id);
  const s = renderFurniture(it.kind, it.variant === "wide" ? undefined : it.variant, 0, hash32(it.id)).base;
  const o = wallItemOrigin(it, s);
  for (let y = g.y; y < g.y + g.h; y++) for (let x = g.x; x < g.x + g.w; x++) {
    if (mask.has(y * plan.w + x)) continue;
    if (pine.has(hex(interior, x, y)) && interior.data[(y * plan.w + x) * 4 + 3] === 255) pineSeen++;
    if (pine.has(hex(whole, x + B.x, y + B.y)) && whole.data[((y + B.y) * whole.w + x + B.x) * 4 + 3] === 255) pineSeen++;
    const own = s.buf.data[((y - o.y) * s.buf.w + (x - o.x)) * 4 + 3];
    if (own === 255) continue;
    checked++;
    if (interior.data[(y * plan.w + x) * 4 + 3] === 255) opaqueInterior++;
    if (whole.data[((y + B.y) * whole.w + x + B.x) * 4 + 3] === 255) opaqueWhole++;
  }
}
out.glass = glass.length;
out.rooms = glass.map((g) => g.room);
out.checked = checked; out.opaque = [opaqueInterior, opaqueWhole]; out.pine = pineSeen;
""")
    assert out["glass"] >= 2 and "design" in out["rooms"] and "marketing" in out["rooms"], out["rooms"]
    assert out["checked"] > 100, "the glass has pixels that are the sprite's own reflections or nothing"
    assert out["opaque"] == [0, 0], "where the window's sprite is not opaque, the building's picture is not opaque either: the sky shows through"
    assert out["pine"] == 0, "the garland's pine is not seen through a pane"


@needs_node
def test_the_glass_rectangle_is_the_sprites_own(tmp_path):
    out = run(tmp_path, """
const plan = three();
const g = glassOf(plan)[0];
const item = plan.rooms.flatMap((r) => r.layout.wallItems).find((it) => it.id === g.id);
const s = renderFurniture("window", item.variant === "wide" ? undefined : item.variant, 0, hash32(item.id)).base;
const o = wallItemOrigin(item, s);
out.same = [g.x, g.y, g.w, g.h];
out.expected = [o.x + s.rects.glass.x, o.y + s.rects.glass.y, s.rects.glass.w, s.rects.glass.h];
out.seed = [g.seed, hash32(item.id)];
""")
    assert out["same"] == out["expected"] and out["same"][2:] == [24, 15]
    assert out["seed"][0] == out["seed"][1]
