"""Tests of the city's art (interface/js/office/art/city/facade.js, ground.js and dresses.js, and interface/js/app/city-art.js, ART-CITY): the facade of a
building ported from Habblaud's procedural city facade and drawn at 72 art px; the lots and the ground (one street west to east, lots on both sides, the lawn,
the trees, the lamps, the pines); the city decor of each date of the calendar; the painter that keeps each picture once. No browser and no service: the pure
modules run under Node.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
CITY = OFFICE / "art" / "city"
APP = st.REPO / "interface" / "js" / "app"

HEAD = r"""
import { cityPainter, clearCityArt } from "@JS@/app/city-art.js";
import { FACADE, FACADE_STYLES, drawnOf, facadeHeight, facadeSpec, paintFacade, windowOrder, windowRect } from "@JS@/office/art/city/facade.js";
import { CITY, cityGeo, groundSize, lotOf, paintGround } from "@JS@/office/art/city/ground.js";
import { CITY_DRESSES, cityDressOf } from "@JS@/office/art/city/dresses.js";
import { DATES } from "@JS@/office/art/decor/scenes.js";
import { ROWS, rowOf } from "@JS@/office/dress/calendar.js";
import { hash32 } from "@JS@/office/art/core/rng.js";
import { parseColor } from "@JS@/office/art/core/color.js";
import * as O from "@JS@/office/art/decor/outdoor.js";
import { LAWN, PAVE, flowerBed, pine } from "@JS@/office/art/decor/kit.js";
const fnv = (px) => { let h = 0x811c9dc5; for (const v of px.data) { h ^= v; h = Math.imul(h, 0x01000193); } return h >>> 0; };
const same = (a, b) => a.w === b.w && a.h === b.h && fnv(a) === fnv(b);
const P = (id, floors = 2) => ({ id, name: id, floors });
const px = (b, x, y) => Array.from(b.data.slice((y * b.w + x) * 4, (y * b.w + x) * 4 + 4));
const hexOf = (b, x, y) => "#" + px(b, x, y).slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("");
const tones = (ramp) => Object.values(ramp).filter((v) => typeof v === "string").map((v) => "#" + parseColor(v).slice(0, 3).map((n) => n.toString(16).padStart(2, "0")).join(""));
// every opaque pixel of `piece` drawn at (x, y) is what `ground` holds there
const covers = (ground, piece, x, y) => {
  for (let j = 0; j < piece.h; j++) for (let i = 0; i < piece.w; i++) {
    if (piece.data[(j * piece.w + i) * 4 + 3] !== 255) continue;
    if (px(ground, x + i, y + j).join() !== px(piece, i, j).join()) return false;
  }
  return true;
};
"""


# ---- 1 to 5: the facade


@needs_node
def test_the_same_project_paints_the_same_pixels(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const painter = cityPainter("desk");
clearCityArt();
const a = fnv(painter.building(0, P("northwind-site"), "christmas"));
clearCityArt();
const b = fnv(painter.building(0, P("northwind-site"), "christmas"));
console.log(JSON.stringify({ a, b, raw: fnv(paintFacade(facadeSpec({ floors: 2 }, "front", 7))) === fnv(paintFacade(facadeSpec({ floors: 2 }, "front", 7))) }));
""")
    assert out["a"] == out["b"] and out["raw"], "a facade is a pure function of the project, its floors, its side and its dress"


@needs_node
def test_the_style_follows_the_id(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const ids = ["northwind-site", "harbor-app", "atlas-docs"];
const models = ids.map((id) => facadeSpec({ floors: 2 }, "front", hash32(id)));
console.log(JSON.stringify({ variants: models.map((m) => m.variant), styles: models.map((m) => m.style), names: models.map((m) => FACADE_STYLES[m.style].name),
  hashes: models.map((m) => fnv(paintFacade(m))) }));
""")
    assert out["variants"] == [14, 1, 20] and out["styles"] == [4, 1, 0]
    assert out["names"] == ["glass", "light brick", "brick"]
    assert len(set(out["hashes"])) == 3, "three projects, three different facades"


@needs_node
def test_the_height_follows_the_floors(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const asked = [undefined, 0, 1, 2, 3, 4, 9, NaN];
const sprites = [1, 2, 3, 4].map((f) => paintFacade(facadeSpec({ floors: f }, "front", 3)));
const alley = sprites.map((s) => {
  const seen = new Set();
  for (let y = 0; y < s.h; y++) for (let x = 72; x < 75; x++) { const p = px(s, x, y); if (p[3]) seen.add(p.join()); }
  return { w: s.w, h: s.h, tones: [...seen].map((k) => k.split(",").map(Number)) };
});
console.log(JSON.stringify({ heights: asked.map(facadeHeight), drawn: asked.map(drawnOf), alley }));
""")
    assert out["heights"] == [35, 35, 35, 44, 53, 62, 62, 35] and out["drawn"] == [1, 1, 1, 2, 3, 4, 4, 1]
    assert [(a["w"], a["h"]) for a in out["alley"]] == [(75, 35), (75, 44), (75, 53), (75, 62)], "every sprite is 75 wide"
    for a in out["alley"]:
        assert 1 <= len(a["tones"]) <= 2, "columns 72 to 74 hold only the shadow's two tones: the wall's highlights are clipped"
        assert all(abs(t[0] - 28) <= 1 and abs(t[1] - 36) <= 1 and abs(t[2] - 52) <= 1 for t in a["tones"])


@needs_node
def test_window_order_is_a_seeded_permutation(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const ok = [], again = [];
for (let v = 0; v < 40; v++) { const a = windowOrder(v, 16); ok.push([...a].sort((p, q) => p - q).join() === Array.from({ length: 16 }, (_, i) => i).join()); again.push(a.join() === windowOrder(v, 16).join()); }
console.log(JSON.stringify({ ok: ok.every(Boolean), again: again.every(Boolean), differ: new Set(Array.from({ length: 40 }, (_, v) => windowOrder(v, 16).join())).size > 20 }));
""")
    assert out["ok"] and out["again"] and out["differ"]


@needs_node
def test_lit_changes_only_the_windows_the_ground_floor_and_the_roof(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const bad = []; let changed = 0;
for (const side of ["front", "back"]) for (let v = 0; v < 40; v++) {
  const dark = paintFacade(facadeSpec({ floors: 3, lit: 0 }, side, v));
  const lit = paintFacade(facadeSpec({ floors: 3, lit: 8 }, side, v));
  const H = dark.h, gt = H - 16;
  const rects = Array.from({ length: 12 }, (_, i) => windowRect(3, i));
  for (let y = 0; y < H; y++) for (let x = 0; x < dark.w; x++) {
    if (px(dark, x, y).join() === px(lit, x, y).join()) continue;
    changed++;
    const inWindow = rects.some((r) => x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h);
    if (!(inWindow || y >= gt || y <= 4)) bad.push([side, v, x, y]);
  }
}
console.log(JSON.stringify({ bad: bad.slice(0, 5), changed: changed > 0 }));
""")
    assert out["bad"] == [] and out["changed"], "a lit facade differs from a dark one only in a window, the ground floor or the roof's top rows"


# ---- 6 and 7: the city decor


@needs_node
def test_every_dress_changes_a_facade_and_an_unknown_one_does_not(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const painter = cityPainter("desk");
const plain = painter.building(0, P("atlas-docs"), null);
const plainBack = painter.building(1, P("atlas-docs"), null);
console.log(JSON.stringify({ keys: Object.keys(CITY_DRESSES).sort(), dates: [...DATES].sort(), rows: Object.keys(CITY_DRESSES).map((k) => rowOf(k) !== null),
  differ: DATES.map((d) => [d, !same(painter.building(0, P("atlas-docs"), d), plain), !same(painter.building(1, P("atlas-docs"), d), plainBack)]),
  unknown: same(painter.building(0, P("atlas-docs"), "diwali"), plain), nothing: same(painter.building(0, P("atlas-docs"), null), plain) }));
""")
    assert out["keys"] == out["dates"], "the table's keys are the dates of the calendar's art"
    assert all(out["rows"]), "each key is the id of a row of the calendar"
    assert all(front and back for _, front, back in out["differ"]), out["differ"]
    assert out["unknown"] and out["nothing"], "an unknown dress paints the plain city"


@needs_node
def test_a_row_art_with_its_own_city_overrides_the_table(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const X = { facade: () => {} };
console.log(JSON.stringify({ own: cityDressOf({ id: "christmas", city: X }) === X, table: cityDressOf({ id: "christmas" }) === CITY_DRESSES.christmas,
  none: cityDressOf(null), unknown: cityDressOf({ id: "diwali" }), proto: cityDressOf({ id: "constructor" }) }));
""")
    assert out == {"own": True, "table": True, "none": None, "unknown": None, "proto": None}


# ---- 8 to 10, 13: the ground


@needs_node
def test_the_ground_draws_the_street_where_the_boards_do(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const T = CITY.desk.streetTop;
const g = paintGround("desk", 3, {}, null);
const pave = new Set(tones(PAVE)), lawn = new Set(tones(LAWN));
// columns 80 to 95 are clear of the lamps (x 65 and 312), the trees and the lots, so a row there is the pavement alone
const rowTones = (y) => new Set(Array.from({ length: 16 }, (_, k) => hexOf(g, 80 + k, y)));
const winter = paintGround("desk", 3, rowOf("winter").art.outside, null);
console.log(JSON.stringify({
  size: [groundSize("desk", 3), groundSize("phone", 3), groundSize("desk", 40), groundSize("desk", 16), groundSize("desk", 0)], gsize: [g.w, g.h],
  pavement: Array.from({ length: 16 }, (_, k) => [...rowTones(T + k)].every((c) => pave.has(c))).every(Boolean),
  dashes: Array.from({ length: 16 }, (_, k) => hexOf(g, 8 + k, T + 55)), gap: hexOf(g, 30, T + 55),
  lawn: lawn.has(hexOf(g, 0, 0)), phone: [paintGround("phone", 3, {}, null).w, paintGround("phone", 3, {}, null).h],
  winter: !same(g, winter), lowerPave: [...rowTones(T + 100)].every((c) => pave.has(c)), road: [...rowTones(T + 30)].length <= 2,
}));
""")
    assert out["size"] == [{"w": 864, "h": 360}, {"w": 249, "h": 460}, {"w": 1809, "h": 360}, {"w": 1809, "h": 360}, {"w": 864, "h": 360}]
    assert out["gsize"] == [864, 360] and out["phone"] == [249, 460]
    assert out["pavement"] and out["lowerPave"], "rows T to T+15 and T+96 to T+111 are pavement tones"
    assert out["dashes"] == ["#e9e4d6"] * 16 and out["gap"] != "#e9e4d6", "the centre line's dashes"
    assert out["lawn"] and out["winter"] and out["road"]


@needs_node
def test_the_lots_and_the_decor_stand_where_section_3_says(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const overlap = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const lots = {};
for (const layout of ["desk", "phone"]) {
  const T = CITY[layout].streetTop;
  lots[layout] = [];
  for (let n = 1; n <= 9; n++) {
    const boxes = Array.from({ length: n }, (_, i) => lotOf(layout, i, 1 + (i % 4)));
    const rows = [boxes.filter((b) => b.i % 2 === 0), boxes.filter((b) => b.i % 2 === 1)];
    const clear = rows.every((row) => row.every((a, i) => row.every((b, j) => i === j || !overlap(a, b))));
    lots[layout].push({ n, sides: boxes.every((b) => b.side === (b.i % 2 === 0 ? "front" : "back")), clear,
      fronts: rows[0].every((b) => b.y + b.h === T), backs: rows[1].every((b) => b.y === T + 112) });
  }
}
const demo = (layout, floors) => floors.map((f, i) => { const l = lotOf(layout, i, f), s = CITY[layout].scale; return [l.x * s, l.y * s, l.w * s, l.h * s]; });
const geos = {};
for (const layout of ["desk", "phone"]) {
  const g = cityGeo(layout, 3);
  const box = (o, w, h) => ({ x: o.x, y: o.y, w, h });
  const overlaps = [];
  for (const l of g.lamps) for (const t of g.trees) if (overlap(box(l, 10, 36), box(t, 36, 48))) overlaps.push(["tree", l, t]);
  for (const l of g.lamps) for (const e of g.hedges) if (overlap(box(l, 10, 36), box(e, 34, 16))) overlaps.push(["hedge", l, e]);
  geos[layout] = { W: g.W, H: g.H, T: g.T, trees: g.trees, hedges: g.hedges.map((e) => [e.x, e.y]), lamps: g.lamps.map((e) => [e.x, e.y]), pines: g.pines.map((e) => [e.x, e.y]),
    beds: g.beds.map((e) => [e.x, e.y]), overlaps };
}
console.log(JSON.stringify({ lots, desk: demo("desk", [3, 2, 2]), phone: demo("phone", [3, 2, 2]), geos }));
""")
    for layout in ("desk", "phone"):
        for row in out["lots"][layout]:
            assert row["sides"] and row["clear"] and row["fronts"] and row["backs"], (layout, row)
    assert out["desk"] == [[510, 141, 225, 159], [810, 636, 225, 132], [1110, 168, 225, 132]]
    assert out["phone"] == [[28, 214, 150, 106], [124, 544, 150, 88], [220, 232, 150, 88]]
    desk, phone = out["geos"]["desk"], out["geos"]["phone"]
    assert (desk["W"], desk["H"], desk["T"]) == (864, 360, 100) and (phone["W"], phone["H"], phone["T"]) == (249, 460, 160)
    assert [(t["x"], t["nearest"]) for t in desk["trees"]] == [(4, False), (100, True), (251, True), (451, True), (499, False), (547, False), (595, False), (691, False),
                                                              (739, False), (787, False)]
    assert {t["y"] for t in desk["trees"]} == {48}
    assert desk["hedges"] == [[t["x"] + 1, 84] for t in desk["trees"]]
    assert desk["lamps"] == [[65, 78], [312, 78], [656, 78]]
    assert desk["pines"] == [[x, 214] for x in (4, 52, 100, 148, 196, 351, 399, 447, 495, 543, 591, 639, 687, 735, 783, 831)]
    assert desk["beds"] == [[x - 1, 264] for x, _ in desk["pines"]]
    assert phone["trees"] == [{"x": 191, "y": 108, "nearest": True}] and phone["hedges"] == [[192, 144]]
    assert phone["lamps"] == [[94, 138], [229, 138]]
    assert phone["pines"] == [[4, 274], [143, 274], [191, 274]] and phone["beds"] == [[3, 324], [142, 324], [190, 324]]
    assert desk["overlaps"] == [] and phone["overlaps"] == [], "a lamp never overlaps a tree or a hedge"


@needs_node
def test_the_painter_caches(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
clearCityArt();
const painter = cityPainter("desk");
const first = painter.building(0, P("p0"), null);
const sameB = painter.building(0, P("p0"), null) === first;
const g = painter.ground(3, null);
const sameG = painter.ground(3, null) === g;
const past = painter.ground(40, null) === painter.ground(16, null);
for (let i = 1; i < 48; i++) painter.building(0, P(`p${i}`), null);
const kept = painter.building(0, P("p0"), null) === first;
painter.building(0, P("p48"), null);
const evicted = painter.building(0, P("p0"), null) !== first;
const lot = painter.lot(0, P("p0", 3));
console.log(JSON.stringify({ sameB, sameG, past, kept, evicted, lot, scale: [painter.scale, cityPainter("phone").scale] }));
""")
    assert out["sameB"] and out["sameG"] and out["past"], "the same arguments give the same object"
    assert out["kept"], "the 48th distinct building still holds the first"
    assert out["evicted"], "the 49th distinct building evicts the first"
    assert out["lot"] == {"x": 510, "y": 141, "w": 225, "h": 159} and out["scale"] == [3, 2]


@needs_node
def test_a_pine_swap_stands_on_its_pine_foot(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const T = CITY.desk.streetTop;
const art = (id) => rowOf(id).art.outside;
const xmas = paintGround("desk", 3, art("christmas"), CITY_DRESSES.christmas);
const man = O.snowman();
const swapped = covers(xmas, man, 52 + 14 - Math.floor(man.w / 2), T + 162 - man.h);
const bed = covers(xmas, flowerBed(false), 51, 264);
const pineHook = art("christmas").pine;
const evenPine = covers(xmas, (pineHook && pineHook()) || pine(), 4, T + 114);
// the winter ground: the pine stands over the snow bank
const winter = paintGround("desk", 3, art("winter"), CITY_DRESSES.winter);
const winterPine = covers(winter, (art("winter").pine && art("winter").pine()) || pine(), 4, T + 114);
const bankRows = Array.from({ length: 11 }, (_, k) => hexOf(winter, 20, T + 114 + k));
// the pumpkin and the bonfire, the other two swaps, stand on their pine feet too
const pump = paintGround("desk", 3, art("halloween"), CITY_DRESSES.halloween), pm = O.pumpkin();
const fire = paintGround("desk", 3, art("june"), CITY_DRESSES.june), fm = O.bonfire(0);
console.log(JSON.stringify({ swapped, bed, evenPine, winterPine, bankRows: bankRows.length,
  pumpkin: covers(pump, pm, 52 + 14 - Math.floor(pm.w / 2), T + 162 - pm.h), bonfire: covers(fire, fm, 52 + 14 - Math.floor(fm.w / 2), T + 162 - fm.h) }));
""")
    assert out["swapped"], "the odd pine's place holds the snowman, its foot on the pine's foot"
    assert out["bed"] and out["evenPine"], "the bed below stays, and the even pines stay"
    assert out["winterPine"], "the pine is drawn over the snow bank, never under it"
    assert out["pumpkin"] and out["bonfire"]


# ---- 11 and 12: the ports and the rules of the app modules


def test_the_ports_keep_their_licence_notice():
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    for name in ("facade.js", "dresses.js"):
        text = (CITY / name).read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1, name
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/facade.ts")
        assert "MIT License, Copyright (c) 2026" in lines[1] and "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
        assert lines[2].startswith("// Changes: "), name
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), (name, needle)
        assert not re.search(r"https?://", text), "the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(portuguese.search(line) for line in body), f"{name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), "an accented letter outside the copyright holder's name"
    ground = (CITY / "ground.js").read_text(encoding="utf-8")
    assert "Ported from" not in ground and "MIT License" not in ground, "ground.js is new code and carries no notice"
    assert (APP / "city-art.js").read_text(encoding="utf-8").startswith("// @ts-check\n")


def test_the_city_art_holds_no_clock_and_no_random():
    files = [*sorted(CITY.glob("*.js")), APP / "city-art.js"]
    assert len(files) == 4
    for path in files:
        code = strip_js(path.read_text(encoding="utf-8"))
        for word in ("Math.random", "Date", "setTimeout", "setInterval", "requestAnimationFrame", "fetch", "document", "performance"):
            assert not re.search(rf"\b{re.escape(word)}\b", code), f"{path.name} uses {word}"
    code = "\n".join(line for line in (APP / "city-art.js").read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", code), "an app module holds no colour literal"
