"""Tests of the calendar of the world's dress (DRESS-1): the pixels of the eight dresses, the calendar's rules, the hemisphere, the models that read the
one rule, the costumes, the mounts, a festivity added with one art module and one row, and the purity of the dress modules. Offline: Node and the
shared fake document.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_dress_calendar.py
"""
from __future__ import annotations

import datetime
import re
import shutil
from pathlib import Path

from test_interface_app_building import kit, node
from test_interface_blocks import INTERFACE, needs_node, run_node

# (width, height, hash) of outside(date) and sampleRoom(date), read on the base before the refactor
PIXELS = {
    "null": {"outside": [1344, 584, -1880417501], "room": [192, 160, 1481177900]},
    "christmas": {"outside": [1344, 584, -1620037075], "room": [192, 160, -780880368]},
    "halloween": {"outside": [1344, 584, 768889788], "room": [192, 160, -1050179800]},
    "carnival": {"outside": [1344, 584, -998500111], "room": [192, 160, -1632372076]},
    "june": {"outside": [1344, 584, -1862697015], "room": [192, 160, -1126959475]},
    "spring": {"outside": [1344, 584, 1407494948], "room": [192, 160, 1795159350]},
    "summer": {"outside": [1344, 584, -1447329477], "room": [192, 160, -1268147500]},
    "autumn": {"outside": [1344, 584, -1823909317], "room": [192, 160, 1302092725]},
    "winter": {"outside": [1344, 584, 1005477408], "room": [192, 160, 1507793195]},
}

PIXELS_RUN = r"""
import { outside, sampleRoom, DATES } from "@JS@/office/art/decor/scenes.js";
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
const out = {};
for (const date of [null, ...DATES]) {
  const o = outside(date), r = sampleRoom(date);
  out[String(date)] = { outside: [o.w, o.h, sum(o.data)], room: [r.w, r.h, sum(r.data)] };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_eight_dresses_keep_their_pixels(tmp_path):
    out = run_node(tmp_path, PIXELS_RUN)
    assert out == PIXELS


GEO_RUN = r"""
import { outsideWith, outsideGeo, DATES } from "@JS@/office/art/decor/scenes.js";
import { DRESSES } from "@JS@/office/art/decor/dresses.js";
const out = [];
for (const bw of [768, 1792]) {
  const geo = outsideGeo(bw, 464);
  const inside = (p) => p.x >= geo.BUILDING.x && p.x < geo.BUILDING.x + geo.BUILDING.w && p.y >= geo.BUILDING.y && p.y < geo.BUILDING.y + geo.BUILDING.h;
  const o = geo.OUTSIDE;
  const lists = [o.frontTrees, o.lowerTrees, o.pines, o.hedges, o.upperLamps, o.lowerLamps, o.beds, o.umbrellas, [o.sign]];
  const pieces = lists.flat();
  const inPicture = [...o.frontTrees, ...o.lowerTrees, ...o.upperLamps, ...o.lowerLamps, ...o.hedges].every((p) => p.x >= 0 && p.x < geo.W && p.y >= 0 && p.y < geo.H);
  const sizes = [];
  for (const date of [null, ...DATES]) { const b = outsideWith(date ? DRESSES[date] : null, geo); sizes.push([b.w, b.h]); }
  out.push({ W: geo.W, H: geo.H, sizes, insideCount: pieces.filter(inside).length, inPicture, trees: o.frontTrees.length, hedges: o.hedges.length });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_outside_surrounds_a_building_of_any_width(tmp_path):
    out = run_node(tmp_path, GEO_RUN)
    assert [g["W"] for g in out] == [768 + 640, 1792 + 640]
    for g in out:
        assert g["H"] == 464 + 640
        assert all(size == [g["W"], g["H"]] for size in g["sizes"]), "every date paints a picture of the geometry's size"
        assert len(g["sizes"]) == 9
        assert g["insideCount"] == 0, "no piece of the outside stands inside the building"
        assert g["inPicture"], "every tree, lamp and hedge is inside the picture"
        assert g["trees"] > 0 and g["hedges"] > 0
    assert out[1]["hedges"] > out[0]["hedges"], "a wider building has more hedges"


# --- the calendar's rules -------------------------------------------------------------------------------------------------------

RULES_RUN = r"""
import { rowOn, easter, ruleHolds, seasonOn } from "@JS@/office/dress/calendar.js";
const d = (y, m, dd) => ({ y, m, d: dd });
const id = (date, opts) => { const row = rowOn(date, opts); return row ? row.id : null; };
const at = [d(2027, 12, 20), d(2027, 12, 27), d(2027, 2, 6), d(2027, 6, 15), d(2027, 10, 15)];
const pt = at.map((x) => id(x, { lang: "pt-BR", hemisphere: null }));
const en = at.map((x) => id(x, { lang: "en", hemisphere: null }));
const carnival = [d(2027, 2, 5), d(2027, 2, 6), d(2027, 2, 9), d(2027, 2, 10), d(2027, 2, 11)].map((x) => id(x, { lang: "pt-BR", hemisphere: null }));
const july = ["south", "north", null].map((h) => id(d(2027, 7, 15), { lang: "fr", hemisphere: h }));
const edges = [d(2027, 2, 28), d(2027, 3, 1), d(2027, 5, 31), d(2027, 6, 1), d(2027, 8, 31), d(2027, 9, 1), d(2027, 11, 30), d(2027, 12, 1)]
  .map((x) => id(x, { lang: "fr", hemisphere: "north" }));
const junina = id(d(2027, 6, 15), { lang: "pt-BR", hemisphere: "south" });
const other = id(d(2027, 12, 20), { lang: "fr", hemisphere: "north" });
const tags = ["pt-BR", "pt-br", "PT-BR", "pt", "en", "en-US", "en-GB", "EN", "fr", "fr-CA", "ptx", ""];
const tagged = Object.fromEntries(tags.map((t) => [t, [id(d(2027, 6, 15), { lang: t, hemisphere: null }), id(d(2027, 10, 15), { lang: t, hemisphere: null }),
  id(d(2027, 12, 20), { lang: t, hemisphere: null })]]));
const wrap = [d(2027, 12, 30), d(2027, 12, 31), d(2028, 1, 1), d(2028, 1, 2)].map((x) => ruleHolds({ from: [12, 31], to: [1, 1] }, x));
const region = {
  junNull: id(d(2027, 6, 15), { lang: null, hemisphere: null }),
  junUs: id(d(2027, 6, 15), { lang: null, hemisphere: null, region: "US" }),
  octNull: id(d(2027, 10, 15), { lang: null, hemisphere: null }),
  octUs: id(d(2027, 10, 15), { lang: null, hemisphere: null, region: "US" }),
};
const around = [];
for (let n = 0; n < 9; n++) { const dt = new Date(Date.UTC(2027, 1, 1 + n)); around.push([dt.getUTCDate(), id(d(2027, 2, dt.getUTCDate()), { lang: "pt", hemisphere: null })]); }
console.log(JSON.stringify({ pt, en, carnival, july, edges, junina, other, tagged, wrap, region, around, easter: [easter(2027), easter(2024), easter(2025)],
  seasonDirect: [seasonOn(d(2027, 7, 15), "south"), seasonOn(d(2027, 7, 15), "north"), seasonOn(d(2027, 7, 15), null)] }));
"""


@needs_node
def test_the_calendar_gives_the_dates_as_the_old_rule_did(tmp_path):
    out = run_node(tmp_path, RULES_RUN)
    assert out["pt"] == ["christmas", None, "carnival", "june", None]
    assert out["en"] == ["christmas", None, None, None, "halloween"]
    assert out["carnival"] == [None, "carnival", "carnival", "carnival", None]
    assert out["july"] == ["winter", "summer", None]
    assert out["seasonDirect"] == ["winter", "summer", None]
    assert out["edges"] == ["winter", "spring", "spring", "summer", "summer", "autumn", "autumn", "winter"]
    assert out["junina"] == "june", "a festivity and a season never mix: Festa Junina in the southern winter draws no winter"
    assert out["other"] == "winter", "a language with no festivity keeps its season"
    pt, en, none = ["june", None, "christmas"], [None, "halloween", "christmas"], [None, None, None]
    assert out["tagged"] == {"pt-BR": pt, "pt-br": pt, "PT-BR": pt, "pt": pt, "en": en, "en-US": en, "en-GB": en, "EN": en,
                             "fr": none, "fr-CA": none, "ptx": none, "": none}, "a tag counts by its primary subtag, in any case; an empty tag is known and matches no row"
    assert out["easter"] == [{"y": 2027, "m": 3, "d": 28}, {"y": 2024, "m": 3, "d": 31}, {"y": 2025, "m": 4, "d": 20}]
    # Carnival 2027 runs from Easter minus 50 to Easter minus 46 days (computed here from the Easter date, not typed)
    easter = datetime.date(2027, 3, 28)
    first, last = easter - datetime.timedelta(days=50), easter - datetime.timedelta(days=46)
    assert (first, last) == (datetime.date(2027, 2, 6), datetime.date(2027, 2, 10))
    for day, row in out["around"]:
        assert row == ("carnival" if first.day <= day <= last.day else None), day
    assert out["wrap"] == [False, True, True, False], "a fixed rule across the year end holds its two ends"
    assert out["region"] == {"junNull": "june", "junUs": None, "octNull": None, "octUs": "halloween"}, "with no language, the region's festivities (Brazil by default)"


# --- the hemisphere and the dress of a clock -----------------------------------------------------------------------------------

ZONES_RUN = r"""
import { dressFor, hemisphereOfZone } from "@JS@/app/dress.js";
const clock = (zone, now) => ({ zone, offset_minutes: 0, now, approximate: false });
const july = "2027-07-15T12:00:00Z", june = "2027-06-15T12:00:00Z";
console.log(JSON.stringify({
  zones: ["America/Sao_Paulo", "America/Argentina/Cordoba", "America/Boa_Vista", "Brazil/East", "Europe/Lisbon", "America/New_York", "UTC", "Etc/GMT+3", null]
    .map((z) => hemisphereOfZone(z)),
  july: [dressFor({ clock: clock("America/Sao_Paulo", july), language: "fr" }), dressFor({ clock: clock("Europe/Lisbon", july), language: "fr" }),
    dressFor({ clock: clock("UTC", july), language: "fr" }), dressFor({ clock: clock("UTC", july), language: "fr", hemisphere: "south" })],
  june: [dressFor({ clock: clock("Europe/Lisbon", june), language: "pt-BR" }), dressFor({ clock: clock("America/Sao_Paulo", june), language: "pt-BR" }),
    dressFor({ clock: clock("UTC", june), language: null }), dressFor({ clock: clock("UTC", june), language: "" })],
  off: dressFor({ clock: clock("America/Sao_Paulo", july), language: "fr", seasons: false }),
  none: [dressFor({ clock: null, language: "fr" }), dressFor({ clock: { zone: "UTC", now: "not a date" }, language: "fr" })],
  offset: dressFor({ clock: { zone: "UTC", offset_minutes: -180, now: "2027-06-01T01:00:00Z" }, language: "fr", hemisphere: "north" }),
}));
"""


@needs_node
def test_the_hemisphere_comes_from_the_clock_zone(tmp_path):
    out = run_node(tmp_path, ZONES_RUN)
    assert out["zones"] == ["south", "south", "south", "south", "north", "north", None, None, None]
    assert out["july"] == ["winter", "summer", None, "winter"]
    assert out["june"] == ["june", "june", "june", "june"], "Festa Junina whatever the zone; no language is the default region's"
    assert out["off"] is None and out["none"] == [None, None]
    assert out["offset"] == "spring", "the local day is the clock's: 1 June 01:00 UTC at -3 hours is still 31 May"


# --- the models and the mounts read the one rule -------------------------------------------------------------------------------

MODELS_RUN = r"""
import { buildingOf } from "@JS@/app/models/building.js";
import { cityOf } from "@JS@/app/models/city.js";
import { browserClock } from "@JS@/app/mount/world.js";
const s = { state: "ready", command: null, message: null };
const entry = FIX.projects.projects[0];
const ctx = ctxOf(`#/p/${entry.id}`);
const clock = (now) => ({ zone: "America/Sao_Paulo", approximate: false, offset_minutes: -180, now });
const own = (now, language) => ({ status: FIX.status, agents: FIX.agents, pending: FIX.pending, configRead: { language }, ...(now ? { clock: clock(now) } : {}) });
const building = (reads, extra = {}) => buildingOf({ entry, reads, service: s, canvas: true, chrome: ctx.chrome, panel: ctx.panel, ...extra });
const city = (now, extra = {}) => cityOf({ projects: FIX.projects.projects, service: s, canvas: true, address: "a:1", chrome: ctx.chrome, panel: ctx.panel, clock: now ? clock(now) : null, ...extra });
const july = "2027-07-15T12:00:00Z", june = "2027-06-15T12:00:00Z";
const lisbon = { zone: "Europe/Lisbon", approximate: true, offset_minutes: 60, now: july };
const bc = browserClock(new Date(july));
console.log(JSON.stringify({
  building: building(own(july, "fr")).world.dress, city: city(july).dress, cityJune: city(june).dress,
  cityOff: city(july, { seasons: false }).dress, cityNone: city(null).dress,
  fallback: building(own(null, "fr"), { fallbackClock: lisbon }).world.dress,
  browser: { approximate: bc.approximate, now: bc.now, offset: typeof bc.offset_minutes },
}));
"""


@needs_node
def test_the_building_the_phone_and_the_city_read_the_one_rule(tmp_path):
    out = node(tmp_path, MODELS_RUN)
    assert out["building"] == "winter" and out["city"] == "winter", "one rule: the southern winter on 15 July in Sao Paulo"
    assert out["cityJune"] == "june", "the city has the default region's festivities (decision 9)"
    assert out["cityOff"] is None and out["cityNone"] is None
    assert out["fallback"] == "summer", "no clock from the service: the browser's day and zone (decision 10), here Lisbon in July"
    assert out["browser"] == {"approximate": True, "now": "2027-07-15T12:00:00.000Z", "offset": "number"}


# --- the costumes ------------------------------------------------------------------------------------------------------------------

COSTUMES_RUN = r"""
import { dressWorld, costumeFor } from "@JS@/app/dress.js";
const look = (n) => ({ skin: "#7a4a2b", hair: "#1d1d22", accessory: "glasses", accessoryColor: n });
const world = { project: "p", dress: null, rooms: [], figures: [
  { id: "ada", name: "Ada", state: "idle", room: "r", look: look("#2e7d6b") }, { id: "bruno", name: "Bruno", state: "idle", room: "r", look: look("#2e7d6b") },
  { id: "clara", name: "Clara", state: "idle", room: "r", look: look("#2e7d6b") },
  { id: "planning", name: "planning", state: "idle", room: "r", look: null }, { id: "reception", name: "Reception", state: "idle", room: "r" } ] };
const before = JSON.stringify(world);
const runs = (id) => [dressWorld(world, id), dressWorld(world, id)].map((w) => w.figures.map((f) => [f.costume ?? null, f.look ? f.look.accessory : null]));
console.log(JSON.stringify({ halloween: runs("halloween"), summer: runs("summer"), carnival: runs("carnival"), autumn: runs("autumn"), none: dressWorld(world, null) === world,
  unknown: dressWorld(world, "no-such-id") === world, untouched: JSON.stringify(world) === before, one: costumeFor("christmas", "Ada") }));
"""


@needs_node
def test_every_drawn_figure_wears_a_costume_of_the_day_the_renderer_draws(tmp_path):
    out = run_node(tmp_path, COSTUMES_RUN)
    first, second = out["halloween"]
    assert first == second, "the same name wears the same costume every time"
    assert [c for c, _ in first[:3]] and all(c in ("witch", "pumpkin", "vampire") for c, _ in first[:3])
    assert first[3:] == [[None, None], [None, None]], "the planning agent and the Reception get nothing"
    assert out["summer"][0][:3] == [[None, "sunglasses"]] * 3
    assert out["autumn"][0][:3] == [[None, "beanie"]] * 3
    assert out["carnival"][0][:3] == [[None, "glasses"]] * 3, "mask and frevo are drawn on a still figure only: the look is unchanged"
    assert out["none"] and out["unknown"] and out["untouched"]
    assert out["one"] == {"costume": "santa", "look": None}


# --- the mounts -----------------------------------------------------------------------------------------------------------------------

PAINT_RUN = r"""
import { paintDress } from "@JS@/app/dress.js";
import { outside } from "@JS@/office/art/decor/scenes.js";
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
console.log(JSON.stringify({ winter: [sum(paintDress("winter").data), sum(outside("winter").data)], plain: [sum(paintDress("no-such-id").data), sum(outside(null).data)],
  kept: paintDress("winter") === paintDress("winter") }));
"""


@needs_node
def test_the_mounts_paint_the_calendars_dress(tmp_path):
    mounts = INTERFACE / "js" / "app" / "mount"
    # the phone's mount is the world's mount with the phone's host (CW5b): it paints nothing of its own, so the one rule is the world's
    phone = (mounts / "phone.js").read_text(encoding="utf-8")
    assert "paintBuilding" not in phone and "mountWith(" in phone
    text = (mounts / "world.js").read_text(encoding="utf-8")
    assert "paintBuilding" not in text and "glass: paintPlan.glass" in text and "worldPainter(service)" in text and "browserClock(" in text
    city = (mounts / "world.js").read_text(encoding="utf-8")
    assert "browserClock(" in city and "clock.release()" in city
    out = run_node(tmp_path, PAINT_RUN)
    assert out["winter"][0] == out["winter"][1] and out["plain"][0] == out["plain"][1] and out["kept"]


# --- adding a festivity ---------------------------------------------------------------------------------------------------------------

TEST_DAY = """// @ts-check
// A fictional festivity of a test: its art, one module in the calendar's folder.
import * as O from "../art/decor/outdoor.js";
import * as H from "../art/decor/holidays.js";

/** @type {import("../art/decor/scenes.js").DressArt} */
export const art = { id: "test-day", outside: { lawn: "snow", sign: () => O.signWithWreath() }, room: { rug: () => H.christmasRug() }, costumes: ["witch"] };
"""

FESTIVITY_RUN = r"""
import { dressFor, paintDress, roomArtOf, dressWorld } from "@TREE@/app/dress.js";
import { outside, outsideWith } from "@TREE@/office/art/decor/scenes.js";
import { art } from "@TREE@/office/dress/test-day.js";
import { buildingOf } from "@TREE@/app/models/building.js";
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
const clock = (now) => ({ zone: "UTC", now, offset_minutes: 0, approximate: false });
const s = { state: "ready", command: null, message: null };
const entry = FIX.projects.projects[0];
const ctx = ctxOf(`#/p/${entry.id}`);
const day = dressFor({ clock: clock("2027-03-03T10:00:00Z"), language: "fr" });
const next = dressFor({ clock: clock("2027-03-04T10:00:00Z"), language: "fr" });
const world = { project: "p", dress: null, rooms: [], figures: [{ id: "ada", name: "Ada", state: "idle", room: "r", look: { accessory: "glasses" } }] };
const model = buildingOf({ entry, reads: { status: FIX.status, agents: FIX.agents, pending: FIX.pending, configRead: { language: "fr" }, clock: clock("2027-03-03T10:00:00Z") },
  service: s, canvas: true, chrome: ctx.chrome, panel: ctx.panel });
console.log(JSON.stringify({ day, next, differs: sum(paintDress("test-day").data) !== sum(outside(null).data),
  equals: sum(paintDress("test-day").data) === sum(outsideWith(art).data), rug: typeof roomArtOf("test-day").rug,
  costumes: dressWorld(world, "test-day").figures.map((f) => f.costume), building: model.world.dress }));
"""


def tree_files(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@needs_node
def test_adding_a_festivity_is_its_art_and_one_row(tmp_path):
    copy = tmp_path / "js"
    shutil.copytree(INTERFACE / "js", copy)
    (copy / "office" / "dress" / "test-day.js").write_text(TEST_DAY, encoding="utf-8")
    calendar = copy / "office" / "dress" / "calendar.js"
    text = calendar.read_text(encoding="utf-8")
    import_mark, row_mark = "// festivity modules: one import line each, above this line", "// rows: one per festivity, above this line"
    assert text.count(import_mark) == 1 and text.count(row_mark) == 1
    text = text.replace(import_mark, 'import { art as testDay } from "./test-day.js";\n' + import_mark)
    text = text.replace(row_mark, '{ id: "test-day", name: "Test day", kind: "festivity", langs: ["fr"], region: "FR", rule: { from: [3, 3], to: [3, 3] }, art: testDay },\n  ' + row_mark)
    calendar.write_text(text, encoding="utf-8")
    before, after = tree_files(INTERFACE / "js"), tree_files(copy)
    changed = sorted(name for name in after if before.get(name) != after[name])
    assert changed == ["office/dress/calendar.js", "office/dress/test-day.js"] and sorted(before) == sorted(n for n in after if n != "office/dress/test-day.js"), \
        "exactly one new file and one edited file"
    out = run_node(tmp_path, (kit() + FESTIVITY_RUN).replace("@JS@", copy.as_uri()).replace("@TREE@", copy.as_uri()))
    assert out["day"] == "test-day" and out["next"] is None
    assert out["differs"] and out["equals"] and out["rug"] == "function"
    assert out["costumes"] == ["witch"] and out["building"] == "test-day"


# --- purity ---------------------------------------------------------------------------------------------------------------------------

WORLD_FACADE_RUN = r"""
import { paintBuildingFacade } from "@JS@/office/art/city/facade.js";
import { DATES } from "@JS@/office/art/decor/scenes.js";
const fnv = (px) => { let h = 0x811c9dc5; for (const v of px.data) { h ^= v; h = Math.imul(h, 0x01000193); } return h >>> 0; };
const lum = (b, x0, y0, x1, y1) => { let s = 0, n = 0; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const k = (y * b.w + x) * 4; s += b.data[k] * 0.3 + b.data[k + 1] * 0.59 + b.data[k + 2] * 0.11; n++; } return s / n; };
const has = (b, x0, y0, x1, y1, hex) => { const [r, g, bl] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)); for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const k = (y * b.w + x) * 4; if (b.data[k] === r && b.data[k + 1] === g && b.data[k + 2] === bl) return true; } return false; };
const out = { widths: {}, winter: null, halloween: null };
for (const cols of [3, 5, 8, 13]) {
  const plain = paintBuildingFacade({ w: cols * 256, seed: 4, floors: 1, lit: [] });
  out.widths[cols] = DATES.map((d) => fnv(paintBuildingFacade({ w: cols * 256, seed: 4, floors: 1, lit: [], dress: d })) !== fnv(plain));
  if (cols === 5) {
    const w = (d) => paintBuildingFacade({ w: 1280, seed: 4, floors: 1, lit: [], dress: d });
    out.winter = [lum(plain, 0, 212, 1280, 252), lum(w("winter"), 0, 212, 1280, 252), lum(w("christmas"), 0, 212, 1280, 252)];
    out.halloween = [has(plain, 0, 0, 1280, 252, "#47344f"), has(w("halloween"), 0, 0, 1280, 252, "#47344f")];
  }
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_dresses_hook_a_world_facade_of_any_width_and_snow_lightens_the_roof_band_and_is_no_veil(tmp_path):
    out = run_node(tmp_path, WORLD_FACADE_RUN)
    for cols, changed in out["widths"].items():
        assert all(changed), (cols, changed)
    plain, winter, christmas = out["winter"]
    # the roof band (rows 212 to 252 of a one-floor facade) wears snow on its coping and in drifts, no veil (CITY-LOOK F1): lighter, but not white
    assert winter > plain + 4 and christmas > plain + 4, "a flat roof in snow is lighter"
    assert winter < plain + 30 and christmas < plain + 30, "but snow is no veil: it lies on the coping and in drifts, not over the whole roof"
    assert out["halloween"] == [False, True], "the bats are on the roof band, readable on its membrane"


def test_the_dress_modules_are_pure():
    files = sorted((INTERFACE / "js" / "office" / "dress").glob("*.js")) + [INTERFACE / "js" / "app" / "dress.js"]
    assert [f.name for f in files if f.parent.name == "dress" and f.parent.parent.name == "office"] == ["calendar.js"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), path.name
        assert not re.search(r"\bdocument\b|\bwindow\.|Math\.random|Date\.now|fetch\(|https?://|\.png|\.svg|url\(", text), f"{path.name}: pure code"
        assert not re.search(r"[\xe0-\xff]", text), f"{path.name}: English only"
    calendar = (INTERFACE / "js" / "office" / "dress" / "calendar.js").read_text(encoding="utf-8")
    for target in re.findall(r"""from\s+["']([^"']+)["']""", calendar):
        assert re.fullmatch(r"\.\./art/decor/dresses\.js|\./[a-z-]+\.js", target), target
