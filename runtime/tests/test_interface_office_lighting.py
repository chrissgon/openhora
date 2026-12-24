"""Tests of the day and night light (WP-9): the daylight port and the cases of its source, the light of a room (Habblaud's flicker and fade), the light map, the
controller that lights a room by who is in it and fades the ambient, the window's sky, and the files' rules. Offline: Node and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_lighting.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
PORTED = ("daylight.js", "lighting.js")

# What each ported file's line 3 says (its `// Changes:` line): the test holds the words, so a file cannot drop one of them.
CHANGES = {
    "daylight.js": "TypeScript types moved into JSDoc, comments and phase names translated to English; effectiveHour takes the local hour as a number, not a Date; parseHourParam (the hour parameter of the address) and daylightModeOf are not ported; localHourOf is added: the local hour of an instant in a zone given by its offset in minutes; approachAmbient lerps the colours as floats, not rounded, so that a slow fade reaches its target (rgbCss rounds).",
    "lighting.js": "TypeScript types moved into JSDoc, comments translated to English; the light map is a list of operations that a block paints, not a canvas; it is one multiply layer over the art, the pieces and the figures, and the dark of a room whose light is off is folded into it as a multiply by the shade colour, not laid over; lightLevel comes from sim/behavior.ts; a room is lit while a figure's feet are in it (no light switch, claims, shells or build animation); the break room is the presence-lit area, the Reception, the Archive and the control room are always lit; the street lamps are given by the top left of their picture and anchored at their foot; the time is checked when the wall minute changes, not every 4 s; drawGlows and the sunbeams are not ported; the frame loop is the interface's and the clock is given.",
}

PORTUGUESE = re.compile("[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + "ra|est\u00e1|tamb\u00e9m)(?!\\w)", re.IGNORECASE)

# ---- 1. the daylight port

DAYLIGHT = r"""
import { ambientAt, ambientDistance, approachAmbient, effectiveHour, FIXED_DAY_HOUR, FIXED_NIGHT_HOUR, isNeutral, localHourOf, mixRgb, phaseOf, sunbeamAt, wrapHour } from "@JS@/office/daylight.js";
const lum = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
const out = {};
out.phases = [0, 4 + 59 / 60, 5, 6.5, 7, 16.99, 17, 18 + 59 / 60, 19, 23.99, -0.5, 28].map(phaseOf);
out.wrap = [wrapHour(24), wrapHour(25.5), wrapHour(-1), wrapHour(Number.NaN)];
const noon = ambientAt(12), late = ambientAt(22.5);
out.noon = { night: noon.night, outside: noon.outside, inside: noon.inside, neutral: isNeutral(noon) };
out.late = { night: late.night, neutral: isNeutral(late), outsideLum: lum(late.outside), blue: late.outside[2] - late.outside[0], insideLum: lum(late.inside), warm: late.inside[0] - late.inside[2],
  dimBetween: lum(late.dim) < lum(late.inside) && lum(late.dim) > lum(late.outside) };
out.warm = [6.5, 18].map((h) => { const a = ambientAt(h); return [a.warm, a.outside[0] - a.outside[2]]; });
out.noWarm = [ambientAt(12).warm, ambientAt(23).warm];
{
  let prev = ambientAt(17).night, up = true, jump = 0;
  for (let m = 1; m <= 180; m++) { const a = ambientAt(17 + m / 60); if (a.night < prev - 1e-9) up = false; jump = Math.max(jump, a.night - prev); prev = a.night; }
  out.dusk = { up, jump, end: prev, mid: [ambientAt(18).night, ambientAt(18.3).night, ambientAt(18.6).night] };
}
{
  let prev = ambientAt(5).night, down = true;
  for (let m = 1; m <= 180; m++) { const a = ambientAt(5 + m / 60); if (a.night > prev + 1e-9) down = false; prev = a.night; }
  out.dawn = { down, end: prev };
}
out.midnight = { before: ambientDistance(ambientAt(23 + 59 / 60), ambientAt(0)), after: ambientDistance(ambientAt(0), ambientAt(1 / 60)), same: JSON.stringify(ambientAt(24)) === JSON.stringify(ambientAt(0)),
  darker: lum(ambientAt(2).outside) < lum(ambientAt(20).outside) };
out.mix = [mixRgb([0, 0, 0], [255, 255, 255], 0.5), mixRgb([10, 20, 30], [200, 200, 200], -1), mixRgb([10, 20, 30], [200, 200, 200], 2)];
{
  const day = ambientAt(12), night = ambientAt(23), half = approachAmbient(day, night, 0.5);
  out.half = { night: half.night, closer: ambientDistance(half, night) < ambientDistance(day, night), whole: approachAmbient(day, night, 1) === night };
}
out.sun = { none: [sunbeamAt(3), sunbeamAt(6), sunbeamAt(21)], longer: sunbeamAt(17.5).len > sunbeamAt(12).len, flat: Math.abs(sunbeamAt(12).skew) < 0.05,
  skew: [sunbeamAt(8).skew, sunbeamAt(16).skew], golden: sunbeamAt(17.2).alpha > sunbeamAt(12).alpha, soft: sunbeamAt(6.2).alpha < sunbeamAt(7.2).alpha };
out.effective = [effectiveHour("auto", null, 14.75), effectiveHour("day", null, 3), effectiveHour("night", null, 3), effectiveHour("day", 21.5, 3), effectiveHour("auto", 26, 3)];
out.fixed = [FIXED_DAY_HOUR, FIXED_NIGHT_HOUR, ambientAt(FIXED_NIGHT_HOUR).night, isNeutral(ambientAt(FIXED_DAY_HOUR))];
out.local = [localHourOf(Date.UTC(2026, 11, 21, 15), -180), localHourOf(Date.UTC(2026, 11, 21, 2), -180), localHourOf(Date.UTC(2026, 11, 21, 23, 30), 90)];
// B1: the fade reaches its target (the source's rounding stalled it)
const reach = (from, to, k) => { let cur = ambientAt(from); const target = ambientAt(to); let n = 0; while (ambientDistance(cur, target) >= 3 && n < 1000) { cur = approachAmbient(cur, target, k); n++; } return n; };
out.fade = [reach(12, 22.5, 0.04), reach(22.5, 12, 0.04)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_daylight_port_passes_the_cases_of_its_source(tmp_path):
    o = run_node(tmp_path, DAYLIGHT)
    assert o["phases"] == ["late-night", "late-night", "dawn", "dawn", "day", "day", "dusk", "dusk", "night", "night", "night", "late-night"]
    assert o["wrap"] == [0, 1.5, 23, 0]
    assert o["noon"] == {"night": 0, "outside": [255, 255, 255], "inside": [255, 255, 255], "neutral": True}
    late = o["late"]
    assert late["night"] == 1 and late["neutral"] is False and late["outsideLum"] < 110 and late["blue"] > 40, "the night is dark and blue"
    assert late["insideLum"] > 200 and late["warm"] > 0 and late["dimBetween"] is True, "a lit interior stays light and warm; an empty common room is between"
    for warm, red_over_blue in o["warm"]:
        assert warm > 0.9 and red_over_blue > 60, "dawn and dusk are warm"
    assert o["noWarm"] == [0, 0]
    assert o["dusk"]["up"] is True and o["dusk"]["jump"] < 0.02 and o["dusk"]["end"] == 1, "the night grows continuously at dusk"
    assert o["dusk"]["mid"][0] < o["dusk"]["mid"][1] < o["dusk"]["mid"][2]
    assert o["dawn"] == {"down": True, "end": 0}
    assert o["midnight"]["before"] < 3 and o["midnight"]["after"] < 3 and o["midnight"]["same"] and o["midnight"]["darker"], "the wrap at midnight is continuous"
    assert o["mix"] == [[128, 128, 128], [10, 20, 30], [200, 200, 200]]
    assert abs(o["half"]["night"] - 0.5) < 0.01 and o["half"]["closer"] and o["half"]["whole"], "approachAmbient: half way, closer than before, k = 1 is the target itself"
    assert o["sun"]["none"] == [None, None, None] and o["sun"]["longer"] and o["sun"]["flat"] and o["sun"]["golden"] and o["sun"]["soft"]
    assert o["sun"]["skew"][0] < 0 < o["sun"]["skew"][1]
    assert o["effective"][0] == 14.75 and o["effective"][1:4] == [13.5, 22.5, 21.5] and o["effective"][4] == 2
    assert o["fixed"] == [13.5, 22.5, 1, True]
    assert o["local"] == [12, 23, 1], "the local hour of an instant in a zone given by its offset (and the day wraps)"
    assert all(n < 150 for n in o["fade"]), f"a slow fade reaches its target in both directions: {o['fade']}"


# ---- 2. the light of a room

LEVEL = r"""
import { lightLevel } from "@JS@/office/lighting.js";
console.log(JSON.stringify({ on: [0, 100, 200, 300, 400, 494, 495, 600].map((e) => lightLevel(true, e)), off: [0, 100, 360, 600, 700].map((e) => lightLevel(false, e)) }));
"""


@needs_node
def test_the_room_light_is_the_sources_flicker_and_fade(tmp_path):
    o = run_node(tmp_path, LEVEL)
    on, off = o["on"], o["off"]
    assert on[:4] == [0.75, 0.1, 0.9, 0.25]
    assert abs(on[4] - (0.25 + 70 / 220)) < 1e-9 and on[5] < 1 and on[6] == 1 and on[7] == 1
    assert off[:2] == [0.55, 0.95] and abs(off[2] - 0.475) < 1e-9 and off[3] == 0 and off[4] == 0


# ---- 3. the files

def test_the_ports_keep_their_licence_notice():
    for name in PORTED:
        text = (OFFICE / name).read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, ") and "MIT License, Copyright (c) 2026" in lines[1], name
        assert "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
        assert lines[2].startswith("// Changes: "), f"{name}: line 3 is the changes line"
        assert CHANGES[name] in lines[2], f"{name}: line 3 holds every word of its changes line"
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), f"{name}: {needle}"
        assert not re.search(r"https?://", text), "the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(PORTUGUESE.search(line) for line in body), f"{name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), f"{name}: an accented letter outside the copyright holder's name"


# ---- 4. the light map

RIG = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { outsideGeo } from "@JS@/office/art/decor/scenes.js";
import { ambientAt, mixRgb, WHITE } from "@JS@/office/daylight.js";
import { createLighting, lightKeyOf, lightMapOf, lightSceneOf, LAMP_WARM } from "@JS@/office/lighting.js";
const ORIGIN = { x: 320, y: 256 };
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "marketing", desks: 1 }]);
const geo = outsideGeo(plan.w, plan.h);
const scene = lightSceneOf({ plan, origin: ORIGIN, size: { w: geo.W, h: geo.H } });
const room = (id) => scene.rooms.find((r) => r.id === id);
const same = (a, b) => a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h;
const rgbOf = (map, rect) => { const r = map.rects.filter((q) => same(q, rect)); return r.length ? r[r.length - 1].rgb : null; };
const mid = (r) => ({ x: r.x + Math.floor(r.w / 2), y: r.y + Math.floor(r.h / 2) });
// a fake loop clock: the frames the controller asks for run when the test calls `tick`
let T = 1000; const frames = []; let asked = 0;
const raf = (fn) => { asked++; frames.push(fn); return asked; }; const caf = () => {};
const tick = (ms = 16) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const make = ({ reduced = false } = {}) => {
  const log = [];
  const lt = createLighting({ raf, caf, now: () => T, reduced: () => reduced, footOf: (a) => a.p, changed: (w) => log.push(w) });
  return { lt, log };
};
const out = {};
"""

MAP = RIG + r"""
const day = ambientAt(12), night = ambientAt(22.5);
const all1 = { design: 1, marketing: 1 };
const dayMap = lightMapOf(scene, day, all1);
out.dayNeutral = dayMap.neutral; out.dayHalos = dayMap.halos.length;
out.dayEmpty = lightMapOf(scene, day, { design: 1, marketing: 0 }).neutral;
const m = lightMapOf(scene, night, { design: 1, marketing: 0 });
out.fill = [m.fill, night.outside];
out.reception = [rgbOf(m, room("reception").rect), night.inside];
out.breakRoom = [rgbOf(m, room("break").shade), night.dim];
out.corridor = [rgbOf(m, room("corridor").rect), mixRgb(night.inside, night.dim, 0.18)];
out.design = [rgbOf(m, room("design").shade), night.inside];
const dark = rgbOf(m, room("marketing").shade);
out.marketingDarker = dark.every((v, i) => v < night.dim[i]);
out.vignettes = { design: m.vignettes.some((v) => same(v, room("design").shade)), reception: m.vignettes.some((v) => same(v, room("reception").shade)),
  marketing: m.vignettes.some((v) => same(v, room("marketing").shade)), breakRoom: m.vignettes.some((v) => same(v, room("break").shade)) };
out.lampHalos = m.halos.filter((h) => h.rgb === LAMP_WARM).length;
out.lampsInScene = scene.rooms.reduce((n, r) => n + r.floorLamps.length, 0);
out.designLamps = room("design").floorLamps.length;
out.lamps = geo.OUTSIDE.upperLamps.map((l) => [m.halos.some((h) => h.w === 120 && h.cx === l.x + 5 && h.cy === l.y + 40), m.halos.some((h) => h.w === 30 && h.cx === l.x + 5 && h.cy === l.y + 4)]);
out.inside = m.rects.every((r) => r.x >= 0 && r.y >= 0 && r.x + r.w <= scene.w && r.y + r.h <= scene.h);
out.rooms = scene.rooms.map((r) => [r.id, r.kind]);
out.key = [lightKeyOf(scene, night, { design: 1 }) === lightKeyOf(scene, night, { design: 1 }), lightKeyOf(scene, night, { design: 1 }) !== lightKeyOf(scene, night, { design: 0 })];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_map_tints_the_outside_and_lights_the_rooms(tmp_path):
    o = run_node(tmp_path, MAP)
    assert o["dayNeutral"] is True and o["dayHalos"] == 0, "by full day with every area room lit nothing is drawn"
    assert o["dayEmpty"] is False, "an empty area room is dark by day too"
    assert o["fill"][0] == o["fill"][1], "the outside is the ambient's outside colour"
    assert o["reception"][0] == o["reception"][1], "the Reception is always lit"
    assert o["breakRoom"][0] == o["breakRoom"][1], "an empty break room is dim"
    assert o["corridor"][0] == o["corridor"][1]
    assert o["design"][0] == o["design"][1], "a lit area room is the inside colour"
    assert o["marketingDarker"] is True, "an area room whose light is off is darker than the dim light of an empty common room"
    assert o["vignettes"] == {"design": True, "reception": True, "marketing": False, "breakRoom": False}
    assert o["lampsInScene"] >= 1 and o["lampHalos"] >= 1, "the floor lamps glow at night"
    assert o["lamps"] and all(both == [True, True] for both in o["lamps"]), "the street lamps' halos stand at the lamp's foot, not at its head"
    assert o["inside"] is True, "no rectangle leaves the picture"
    kinds = dict(o["rooms"])
    assert kinds["design"] == "area" and kinds["marketing"] == "area" and kinds["break"] == "presence" and kinds["reception"] == "lit" and kinds["corridor"] == "corridor"
    assert kinds["archive"] == "lit" and kinds["control"] == "lit"
    assert o["key"] == [True, True]


# ---- 4b. an interior drawn alone (CW3): the scene without the outside, the spill apart, the start ambient, the one drawing

INTERIOR_LIGHT = RIG + r"""
import { spillOf, STREET_WARM } from "@JS@/office/lighting.js";
const night = ambientAt(22.5), day = ambientAt(12);
const levels = { design: 1, marketing: 1, break: 1 };
const inner = lightSceneOf({ plan, origin: { x: 0, y: 0 }, size: { w: 9999, h: 9999 }, outside: false });
const whole = lightSceneOf({ plan, origin: ORIGIN, size: { w: geo.W, h: geo.H }, outside: true });
out.shape = { outside: inner.outside, lamps: [inner.lamps.length, whole.lamps.length > 0], wholeOutside: whole.outside === undefined, size: [inner.w, inner.h, plan.w, plan.h],
  windows: inner.windows.length === whole.windows.length && inner.windows.length > 0, rooms: inner.rooms.length === whole.rooms.length,
  asDefault: JSON.stringify(lightSceneOf({ plan, origin: ORIGIN, size: { w: geo.W, h: geo.H } })) === JSON.stringify(whole) };
const spill = spillOf(whole, { ambient: night, levels });
const map = lightMapOf(whole, night, levels);
const tail = map.halos.slice(map.halos.length - spill.length);
out.spill = { n: spill.length, tailIsSpill: JSON.stringify(tail) === JSON.stringify(spill), warm: spill.every((h) => h.rgb === STREET_WARM), day: spillOf(whole, { ambient: day, levels }).length,
  dark: spillOf(whole, { ambient: night, levels: { design: 0, marketing: 0, break: 0 } }).length < spill.length };
const innerMap = lightMapOf(inner, night, levels);
const innerSpill = spillOf(inner, { ambient: night, levels });
out.inner = { lampHalos: innerMap.halos.filter((h) => h.rgb === STREET_WARM).length, spillN: innerSpill.length, local: innerSpill.every((h) => h.cx >= 0 && h.cx < plan.w), rects: innerMap.rects.every((r) => r.x >= 0 && r.x + r.w <= plan.w && r.y >= 0 && r.y + r.h <= plan.h) };
{
  const { lt, log } = make();
  const first = lt.state().ambient;
  const { lt: lt2 } = (() => { const lt = createLighting({ raf, caf, now: () => T, reduced: () => false, footOf: (a) => a.p, changed: () => {}, start: night }); return { lt }; })();
  lt2.setClock({ mode: "day", offset: null }, null);
  const kept = lt2.state().ambient.night === night.night;
  lt2.setScene(inner);
  const sameBefore = lt2.state().ambient.night === night.night;
  T += 600; tick(0); tick(0);
  const moved = lt2.state().ambient.night < night.night;
  lt.setClock({ mode: "day", offset: null }, null);
  out.start = { noStart: lt.state().ambient.night === 0, kept, sameBefore, moved, reducedJumps: (() => { const r = createLighting({ raf, caf, now: () => T, reduced: () => true, footOf: () => ({ x: 0, y: 0 }), changed: () => {}, start: night }); r.setClock({ mode: "day", offset: null }, null); return r.state().ambient.night; })() };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_an_interior_drawn_alone_has_no_lamps_no_spill_and_a_footprint_sized_scene(tmp_path):
    o = run_node(tmp_path, INTERIOR_LIGHT)
    assert o["shape"]["outside"] is False and o["shape"]["lamps"] == [0, True], "no street lamps inside"
    assert o["shape"]["wholeOutside"] and o["shape"]["asDefault"], "a scene made with no `outside` is the whole picture's, as before"
    assert o["shape"]["size"] == [o["shape"]["size"][2], o["shape"]["size"][3], o["shape"]["size"][2], o["shape"]["size"][3]], "sized to the footprint, whatever size was asked"
    assert o["shape"]["windows"] and o["shape"]["rooms"], "the rooms and the windows are kept: the spill is listed from them"
    assert o["inner"]["lampHalos"] == 0 and o["inner"]["rects"], "its map holds no street halo and no spill, and stays inside the footprint"
    assert o["inner"]["spillN"] > 0 and o["inner"]["local"], "`spillOf` lists the window spill of an interior in its own pixels, for the outside light"


@needs_node
def test_the_spill_is_what_the_whole_pictures_map_adds_after_its_lamps(tmp_path):
    o = run_node(tmp_path, INTERIOR_LIGHT)
    assert o["spill"]["n"] > 0, "lit windows throw light at night"
    assert o["spill"]["tailIsSpill"] and o["spill"]["warm"], "the map's last halos are the spill, split out unchanged"
    assert o["spill"]["day"] == 0 and o["spill"]["dark"], "none by day, and less when the area rooms' light is off"


@needs_node
def test_a_light_made_with_a_start_begins_at_it_and_fades_from_it(tmp_path):
    o = run_node(tmp_path, INTERIOR_LIGHT)["start"]
    assert o["noStart"], "with no start the first clock sets the ambient at once, as before"
    assert o["kept"] and o["sameBefore"], "with a start the first clock does not jump to the target"
    assert o["moved"], "it fades toward its own target from the start"
    assert o["reducedJumps"] == 0, "reduced motion still lands at once"


DRAW_LIGHT_MAP = RIG + r"""
import "@FAKE@";
import { drawLightMap } from "@JS@/blocks/world-light.js";
import { MAP_SCALE } from "@JS@/office/lighting.js";
let sprites = 0;
const record = (log) => new Proxy({}, {
  get: (t, k) => (k === "createRadialGradient" ? () => ({ addColorStop: () => {} }) : (...a) => { log.push([k, ...a.map((v) => (v && typeof v === "object" && v.isSprite ? "sprite" : v))]); }),
  set: (t, k, v) => { log.push(["set", k, String(v)]); return true; },
});
document.createElement = () => ({ isSprite: true, width: 0, height: 0, getContext: () => record([]) });
// what the building's map drew before it was one function: the same calls on the same context
const REFERENCE = (ctx, m, rgbCss) => {
  const w = Math.ceil(m.w / MAP_SCALE), hh = Math.ceil(m.h / MAP_SCALE);
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1; ctx.fillStyle = rgbCss(m.fill); ctx.fillRect(0, 0, w, hh);
  ctx.setTransform(1 / MAP_SCALE, 0, 0, 1 / MAP_SCALE, 0, 0);
  for (const r of m.rects) { ctx.fillStyle = rgbCss(r.rgb); ctx.fillRect(r.x, r.y, r.w, r.h); }
  if (m.vignettes.length) { ctx.globalCompositeOperation = "multiply"; for (const r of m.vignettes) { ctx.globalAlpha = r.alpha; ctx.drawImage({ isSprite: true }, r.x, r.y, r.w, r.h); } }
  ctx.globalCompositeOperation = "lighten";
  for (const hl of m.halos) { ctx.globalAlpha = hl.alpha; ctx.drawImage({ isSprite: true }, hl.cx - hl.w / 2, hl.cy - hl.h / 2, hl.w, hl.h); }
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over"; ctx.setTransform(1, 0, 0, 1, 0, 0);
};
const { rgbCss } = await import("@JS@/office/lighting.js");
const night = ambientAt(22.5);
const m = lightMapOf(scene, night, { design: 1, marketing: 0, break: 1 });
const a = [], b = [];
drawLightMap(record(a), m, 1 / MAP_SCALE);
REFERENCE(record(b), m, rgbCss);
const day = lightMapOf(scene, ambientAt(12), { design: 1, marketing: 1, break: 1 });
const c = [], d = [];
drawLightMap(record(c), day, 1 / MAP_SCALE);
REFERENCE(record(d), day, rgbCss);
out.night = { multiply: a.some((x) => x[0] === "set" && x[2] === "multiply"), same: JSON.stringify(a) === JSON.stringify(b), n: a.length, kinds: [...new Set(a.map((x) => x[0]))].sort(), drawImages: a.filter((x) => x[0] === "drawImage").length, halos: m.halos.length, vignettes: m.vignettes.length };
out.day = { multiply: c.some((x) => x[0] === "set" && x[2] === "multiply"), vignettes: day.vignettes.length, same: JSON.stringify(c) === JSON.stringify(d), n: c.length };
console.log(JSON.stringify(out));
"""


@needs_node
def test_drawing_a_light_map_makes_the_same_calls_on_the_context_as_the_buildings_map_did(tmp_path):
    o = run_node(tmp_path, DRAW_LIGHT_MAP)
    assert o["night"]["same"] and o["day"]["same"], "the one function draws what the map's own code drew, call for call"
    assert o["night"]["drawImages"] == o["night"]["halos"] + o["night"]["vignettes"] > 2, "the check holds halos and vignettes"
    assert o["night"]["multiply"] and o["night"]["vignettes"] > 0, "a lit room's vignette is drawn with multiply"
    assert not o["day"]["multiply"] and o["day"]["vignettes"] == 0 and o["night"]["n"] > 10


# ---- 5 to 8. the controller

OCCUPANCY = RIG + r"""
const near = (a, b) => Math.abs(a - b) < 1e-9;
const design = mid(room("design").shade), corridor = mid(room("corridor").rect);
{
  const { lt } = make();
  lt.setClock({ mode: "day", offset: null }, null);
  lt.setScene(scene);
  lt.see([{ p: design }]);
  out.first = [lt.state().levels.design, lt.state().levels.marketing, lt.state().busy];
  const t0 = T;
  T = t0 + 100; lt.see([{ p: corridor }]);
  out.offAt0 = lt.state().levels.design;
  out.offSteps = [];
  for (const e of [60, 300, 600]) { T = t0 + 100 + e; tick(0); out.offSteps.push(lt.state().levels.design); }
  tick(0); tick(0);
  out.stopped = [lt.state().busy, frames.length];
  const t1 = T + 5000; T = t1; lt.see([{ p: design }]);
  out.on = [lt.state().levels.design];
  T = t1 + 30; tick(0); out.on.push(lt.state().levels.design);
  T = t1 + 494; tick(0); out.on.push(lt.state().levels.design);
  T = t1 + 495; tick(0); out.on.push(lt.state().levels.design);
  T = t1 + 600; tick(0); out.on.push(lt.state().levels.design, lt.state().levels.marketing);
}
out.expect = null;
{
  // two steps in one frame move the ambient once
  const { lt } = make();
  lt.setClock({ mode: "day", offset: null }, null);
  lt.setScene(scene);
  lt.see([{ p: design }]);
  lt.setClock({ mode: "night", offset: null }, null);
  T += 16; lt.see([{ p: design }]);
  const a = lt.state().ambient.night;
  tick(0);
  const b = lt.state().ambient.night;
  T += 16; tick(0);
  out.once = [a > 0, b === a, lt.state().ambient.night > a];
}
{
  const before = asked;
  const { lt } = make({ reduced: true });
  lt.setClock({ mode: "day", offset: null }, null);
  lt.setScene(scene);
  lt.see([{ p: design }]);
  T += 100; lt.see([{ p: corridor }]);
  out.reduced = [lt.state().levels.design, asked - before, lt.state().busy];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_room_lights_by_occupancy_with_the_sources_fade(tmp_path):
    o = run_node(tmp_path, OCCUPANCY)
    assert o["first"] == [1, 0, False], "a room seen the first time takes its state at once, with no fade"
    assert o["offAt0"] == 0.55
    assert o["offSteps"][0] == 0.95 and abs(o["offSteps"][1] - 0.95 * (1 - 180 / 480)) < 1e-9 and o["offSteps"][2] == 0
    assert o["stopped"] == [False, 0], "the loop stops when the light has settled"
    assert o["on"][0] == 0.75 and o["on"][1] == 0.75 and o["on"][2] < 1 and o["on"][3] == 1 and o["on"][4] == 1 and o["on"][5] == 0, "a flicker, then full by 495 ms; the empty room stays dark"
    assert o["once"] == [True, True, True], "two steps in one frame move the ambient once"
    assert o["reduced"] == [0, 0, False], "under reduced motion the light jumps and no frame is asked"


BREAK = RIG + r"""
const inBreak = mid(room("break").shade), elsewhere = mid(room("corridor").rect);
const { lt } = make();
lt.setClock({ mode: "night", offset: null }, null);
lt.setScene(scene);
lt.see([{ p: elsewhere }]);
out.start = lt.state().levels.break;
lt.see([{ p: inBreak }]);
out.entered = lt.state().levels.break;
T += 16; tick(0); out.step = lt.state().levels.break;
T += 2000; tick(0); const late = lt.state().levels.break;
out.late = late - out.step;
for (let i = 0; i < 400 && lt.state().busy; i++) tick(16);
out.full = [lt.state().levels.break, lt.state().busy];
const m = lightMapOf(scene, ambientAt(12), { break: 0.5 });
out.byDay = rgbOf(m, room("break").shade);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_break_room_lights_by_presence_at_night(tmp_path):
    o = run_node(tmp_path, BREAK)
    assert o["start"] == 0 and o["entered"] == 0
    assert abs(o["step"] - 16 / 1000 * 3.5) < 1e-9, "a step moves it by dt / 1000 * 3.5"
    assert abs(o["late"] - (1 - o["step"]) * 0.875) < 1e-9, "a frame 2 s late moves it by 0.875 of the way, not all of it: dt is capped at 250 ms"
    assert o["full"] == [1, False]
    assert o["byDay"] == [255, 255, 255], "by day the break room is white whatever the level"


FADE = RIG + r"""
import { ambientDistance, isNeutral } from "@JS@/office/daylight.js";
const run = (from, to) => {
  const { lt, log } = make();
  lt.setClock({ mode: from, offset: null }, null);
  lt.setScene(scene);
  lt.setClock({ mode: to, offset: null }, null);
  const goal = ambientAt(to === "night" ? 22.5 : 13.5);
  const nights = []; let at1200 = null, settled = null;
  for (let i = 1; i <= 300; i++) {
    tick(16);
    nights.push(lt.state().ambient.night);
    if (i * 16 === 1200 || (at1200 === null && i * 16 > 1200)) at1200 = lt.state().ambient.night;
    if (settled === null && ambientDistance(lt.state().ambient, goal) === 0) settled = i * 16;
  }
  const grows = nights.every((v, i) => i === 0 || (to === "night" ? v >= nights[i - 1] : v <= nights[i - 1]));
  return { at1200, settled, busy: lt.state().busy, left: frames.length, grows, neutral: isNeutral(lt.state().ambient), maps: log.filter((l) => l.map).length };
};
out.toNight = run("day", "night");
out.toDay = run("night", "day");
{
  const before = asked;
  const { lt } = make();
  lt.setClock({ mode: "night", offset: null }, null);
  out.first = [lt.state().ambient.night, asked - before];
}
{
  const before = asked;
  const { lt } = make({ reduced: true });
  lt.setClock({ mode: "day", offset: null }, null);
  lt.setClock({ mode: "night", offset: null }, null);
  out.reduced = [lt.state().ambient.night, asked - before, lt.state().busy];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_ambient_fades_and_jumps_under_reduced_motion(tmp_path):
    o = run_node(tmp_path, FADE)
    night = o["toNight"]
    assert night["grows"] is True and night["at1200"] > 0.9, "by 1,200 ms the outside is nearly night"
    assert night["settled"] is not None and night["settled"] <= 3000, "it reaches the target within 3,000 ms (about 2.3 s)"
    assert night["busy"] is False and night["left"] == 0, "then the controller is not busy and asks for no more frames"
    assert night["maps"] > 5, "the map is made again as the key changes during the fade"
    day = o["toDay"]
    assert day["grows"] is True and day["settled"] is not None and day["settled"] <= 3000 and day["neutral"] is True and day["busy"] is False
    assert o["first"] == [1, 0], "the controller's first target applies at once"
    assert o["reduced"] == [1, 0, False], "under reduced motion the night target applies at once and no frame is asked"


ZONE = RIG + r"""
const { lt, log } = make();
lt.setClock({ mode: "auto", offset: -180 }, Date.UTC(2026, 11, 21, 15));
out.noon = [lt.state().hour, lt.state().ambient.night, log.filter((l) => l.sky).length];
lt.minute(Date.UTC(2026, 11, 22, 2));
for (let i = 0; i < 400 && lt.state().busy; i++) tick(16);
out.late = [lt.state().hour, lt.state().ambient.night];
const none = make();
none.lt.setClock({ mode: "auto", offset: null }, Date.UTC(2026, 11, 22, 2));
out.noOffset = none.lt.state().hour;
const noWall = make();
noWall.lt.setClock({ mode: "auto", offset: -180 }, null);
out.noWall = noWall.lt.state().hour;
console.log(JSON.stringify(out));
"""


@needs_node
def test_automatic_follows_the_given_offset(tmp_path):
    o = run_node(tmp_path, ZONE)
    assert o["noon"][0] == 12 and o["noon"][1] == 0
    assert o["late"] == [23, 1]
    assert o["noOffset"] == 12 and o["noWall"] == 12, "with no zone or no wall clock, Automatic reads a full day"


# ---- 9. the window's sky

VIEW = r"""
import { windowView, skyAt } from "@JS@/office/art/window-view.js";
import { toHex } from "@JS@/office/art/core/color.js";
const hex = (b, x, y) => { const i = (y * b.w + x) * 4; return toHex(b.data[i], b.data[i + 1], b.data[i + 2]); };
const opaque = (b) => { for (let i = 3; i < b.data.length; i += 4) if (b.data[i] !== 255) return false; return true; };
const same = (a, b) => a.data.every((v, i) => v === b.data[i]);
const sum = (b, y) => { let s = 0; for (let x = 0; x < b.w; x++) { const i = (y * b.w + x) * 4; s += b.data[i] + b.data[i + 1] + b.data[i + 2]; } return s; };
const out = {};
const noon = windowView(24, 15, 12, 7, null), late = windowView(24, 15, 23, 7, null);
out.size = [noon.w, noon.h];
out.opaque = [opaque(noon), opaque(late)];
out.noonTop = Array.from({ length: 24 }, (_, x) => hex(noon, x, 0)).filter((c) => c === skyAt(12).top).length;
out.lateTop = Array.from({ length: 24 }, (_, x) => hex(late, x, 0)).filter((c) => c === skyAt(23).top).length;
const count = (b, c) => { let n = 0; for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) if (hex(b, x, y) === c) n++; return n; };
out.stars = [count(noon, "#f2f4ff"), count(late, "#f2f4ff")];
out.same = same(noon, windowView(24, 15, 12, 7, null));
const xmas = windowView(24, 15, 12, 7, "christmas");
out.xmas = [sum(xmas, 14) > sum(noon, 14), sum(xmas, 13) > sum(noon, 13), sum(xmas, 5) >= 0];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_window_view_shows_the_hours_sky(tmp_path):
    o = run_node(tmp_path, VIEW)
    assert o["size"] == [24, 15] and o["opaque"] == [True, True], "every pixel of the view is opaque"
    assert o["noonTop"] == 24, "where no cloud or sun lies, the top row is the sky's top colour"
    assert o["lateTop"] >= 20, "a star or two may lie on the top row"
    assert o["stars"][0] == 0 and o["stars"][1] >= 1, "stars at night, none by day"
    assert o["same"] is True, "the same arguments give the same pixels"
    assert o["xmas"][:2] == [True, True], "Christmas lays snow on the ledge: the bottom two rows are lighter"


# ---- 10. the files' rules

def test_the_new_office_files_keep_no_clock_and_no_timer():
    for name in ("daylight.js", "lighting.js", "art/window-view.js"):
        raw = (OFFICE / name).read_text(encoding="utf-8")
        text = strip_js(raw)
        for word in ("setTimeout", "setInterval", "requestAnimationFrame", "Date", "performance", "Math.random", "document"):
            assert not re.search(rf"(?<![\w\"']){re.escape(word)}(?![\w\"':])", text) if word == "Date" else word not in text, f"{name} holds {word}"
        assert raw.startswith("// @ts-check")
