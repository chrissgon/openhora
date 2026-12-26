"""Tests of the city's world (CITY-WORLD, CW4): `interface/js/screens/city_view-world.js` (one scene and one camera for the whole city and for every building in it),
`paintLightTile` of `interface/js/office/lighting.js`, the model's plan and facades, and the stylesheet's rules for the layers. In Node with the shared fake
document, a fake animation clock pumped by hand, the page's own painter over the paint service (inline, no Worker) and the demo's fictional city: the layer order,
the facade and the interior's composite and its readiness ramp, the mounted interiors, the tiles' count, the labels, the twin list in both modes, the light tiles
drawn on the main thread, the pick, and the interior level at any device pixel ratio.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_city_world.py
"""
from __future__ import annotations

import re

import pytest
from test_interface_blocks import INTERFACE, needs_node, run_node, rule as css_rule
from test_interface_files import strip_js
from test_interface_screens import DEMO

WORLD = INTERFACE / "js" / "screens" / "city_view-world.js"
SCREENS_CSS = (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")


def rule(selector: str) -> dict:
    return css_rule(selector, SCREENS_CSS)


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


RIG = r"""
import "@FAKE@";
import { createWorld, createStore } from "@JS@/screens/city_view-world.js";
import { levelsOf, mipOf } from "@JS@/office/world-lod.js";
import { worldPainter } from "@JS@/app/city-art.js";
import { createPaintService } from "@JS@/app/paint-service.js";
import { paintPlan } from "@JS@/app/dress.js";
import { worldView, DESK_MEASURE, PHONE_MEASURE } from "@DEMO@/screen-city_view-data.js";
const q = [];
let T = 1000;
const RED = { v: false };
const DPR = { v: 1 };
const clock = { raf: (fn) => { q.push(fn); return q.length; }, caf: () => {}, now: () => T, reduced: () => RED.v, hidden: () => false, wall: () => Date.UTC(2026, 0, 5, 12) };
/** n frames of `step` ms; each waits a little, so that the paint service (inline, asynchronous) answers */
const run = async (n = 10, step = 16, wait = 3) => { for (let i = 0; i < n; i++) { T += step; for (const f of q.splice(0)) f(T); await new Promise((r) => setTimeout(r, wait)); } };
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
const service = createPaintService({ worker: false });
const painter = worldPainter(service);
const measureOf = (layout) => { const m = layout === "phone" ? PHONE_MEASURE : DESK_MEASURE; return () => ({ ...m, insets: { ...m.insets } }); };
async function make(view, { layout = "desk", given, ticks = 0, hooks = {}, svc = service, prep = (m) => m, zoom = null, store = undefined, frames = 40, pt = painter } = {}) {
  const made = worldView(view, layout, null, 3, zoom);
  const world = createWorld({ layout, painter: pt, service: svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks, given: given === undefined ? made.given : given, measure: measureOf(layout), ...(store ? { store } : {}) });
  world.set(prep(made.model));
  await run(frames, 16, 4);
  return { world, model: made.model };
}
const stats = (w) => w.stats();
const ints = (w) => all(w.el, ".wb-scr-02-int");
const boxes = (w) => all(w.el, ".wb-scr-02-bld");
"""


@needs_node
def test_the_layers_stand_in_the_order_of_the_scene_and_the_labels_after_the_camera(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world } = await make("s3-c-world");
const cam = world.el.children.find((c) => c.attrs.class === "wb-scr-03-cam");
const lights = cam.children.find((c) => c.attrs.class === "wb-scr-02-lights");
console.log(JSON.stringify({
  top: world.el.children.map((c) => c.attrs.class), cam: cam.children.map((c) => c.attrs.class), lights: lights.children.map((c) => c.attrs.class),
  inLabels: all(cam, ".wb-scr-02-labels").length, labels: all(world.el.querySelector(".wb-scr-02-labels"), ".wb-blk-wp-blabel").length,
  projects: boxes(world).map((b) => b.attrs["data-project"]), tiles: all(cam, ".wb-scr-02-tile").length,
  facade: boxes(world).map((b) => b.children.map((c) => c.attrs.class)),
}));
""")
    assert out["top"] == ["wb-scr-03-cam", "wb-scr-02-labels"], "the labels layer is a sibling after the camera layer, not inside it"
    assert out["cam"] == ["wb-scr-02-back", "wb-scr-02-ground", "wb-scr-02-lights", "wb-scr-02-blds"], "the lawn's back, ground tiles over it, the light layer, every building's container"
    assert out["lights"][0] == "wb-scr-02-back" and set(out["lights"][1:]) <= {"wb-scr-02-light"}, "the hour's back under every light tile"
    assert out["inLabels"] == 0 and out["labels"] >= 1
    assert out["projects"] and all(p for p in out["projects"]), "each container carries data-project"
    assert out["tiles"] > 0
    assert all(kids[:2] == ["wb-scr-02-facade", "wb-scr-02-tint"] for kids in out["facade"]), "the facade under its tint in each container"


@needs_node
def test_the_composite_is_the_facade_under_the_interior_at_a_times_r_and_the_ramp_takes_150_ms(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world } = await make("s2-c-fade");
const w = ints(world)[0];
const a = stats(world).a;
const readAt = Number(w.style.props["--wb-int-a"]);
// an interior that becomes ready: a new world made for the building restarts its ramp
const first = world.interiorOf(boxes(world)[0].attrs["data-project"]) ? true : false;
const facade = boxes(world).map((b) => b.querySelector(".wb-scr-02-facade").hidden);
const reducedOut = {};
RED.v = true;
console.log(JSON.stringify({ a, readAt, first, facade, mounted: stats(world).mounted, hidden: ints(world).map((n) => n.hidden) }));
""")
    assert 0.4 < out["a"] < 0.6, "the fade at 0.7 is about half"
    assert abs(out["readAt"] - out["a"]) < 0.02, "the interior's opacity is a (r = 1 once ready): the composite is (1 - a r) facade + a r interior"
    assert all(h is False for h in out["facade"]), "the facade stays shown while the interior does not cover it"
    assert out["mounted"] == 1 and out["hidden"] == [False]

    ramp = node(tmp_path, RIG + r"""
const { world, model } = await make("s2-c-fade", { prep: (m) => ({ ...m, interiors: {} }) });
const none = { ints: ints(world).length, facade: boxes(world).map((b) => b.querySelector(".wb-scr-02-facade").hidden) };
// the interior becomes ready now
world.set(model);
for (let i = 0; i < 60 && !ints(world).length; i++) await run(1, 1, 8);
const early = ints(world).map((n) => n.style.props["--wb-int-a"]);
await run(1, 75, 1);
const mid = ints(world).map((n) => Number(n.style.props["--wb-int-a"]));
await run(1, 100, 1);
const late = ints(world).map((n) => Number(n.style.props["--wb-int-a"]));
console.log(JSON.stringify({ none, early, mid, late, a: stats(world).a }));
""")
    assert ramp["none"]["ints"] == 0 and ramp["none"]["facade"] and not any(ramp["none"]["facade"]), "a building with no interior shows its facade at every zoom"
    assert ramp["mid"][0] < ramp["a"] - 0.05, "halfway through the ramp the interior is not yet at a"
    assert abs(ramp["late"][0] - ramp["a"]) < 0.02, "150 ms after it became ready it is at a"

    reduced = node(tmp_path, RIG + r"""
RED.v = true;
const { world, model } = await make("s2-c-fade", { prep: (m) => ({ ...m, interiors: {} }) });
world.set(model);
await run(3, 16, 30);
console.log(JSON.stringify({ a: stats(world).a, at: ints(world).map((n) => Number(n.style.props["--wb-int-a"])) }));
""")
    assert abs(reduced["at"][0] - reduced["a"]) < 0.02, "under reduced motion the interior is at a at once"


@needs_node
def test_an_interior_already_shown_changes_in_place_and_only_a_new_mount_fades_in(tmp_path):
    """The fade from the outside belongs to the first time an interior is shown (W2-145): a new world of the same building, which any answer that changed makes, never shows the facade again."""
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("s3-c-world");
const box = () => boxes(world).find((b) => b.querySelector(".wb-scr-02-int"));
const id = box().attrs["data-project"];
const seen = () => ({ a: Number(ints(world)[0].style.props["--wb-int-a"]), facade: !box().querySelector(".wb-scr-02-facade").hidden });
let at = 0;
const again = (m) => ({ ...m, interiors: { ...m.interiors, [id]: { ...m.interiors[id], key: `${m.interiors[id].key}+${++at}` } } });
const before = seen();
world.set(again(model)); await run(1, 16, 0);
const changed = seen();
/* a plan without the building takes its box and its interior away; with it back, the interior is a new one */
const without = { ...model, plan: { ...model.plan, buildings: model.plan.buildings.filter((f) => f.id !== id) } };
world.set(without); await run(3, 16, 4);
world.set(model);
for (let i = 0; i < 60 && !ints(world).length; i++) await run(1, 1, 8);
await run(1, 50, 1);
const early = seen();
world.set(again(model)); await run(1, 16, 0);
const mid = seen();
await run(1, 200, 1);
console.log(JSON.stringify({ before, changed, early, mid, late: seen() }));
""")
    assert out["before"] == {"a": 1, "facade": False}, out
    assert out["changed"] == {"a": 1, "facade": False}, "another key, the same interior: it stays covered"
    assert out["early"]["a"] < 0.6 and out["early"]["facade"], "a new mount fades in from the outside"
    assert out["mid"]["a"] >= out["early"]["a"], "and another key in the fade does not start it again"
    assert out["late"] == {"a": 1, "facade": False}, out


@needs_node
def test_a_not_ready_facade_is_opaque_and_the_interior_hides_it_only_when_it_covers_it(tmp_path):
    out = node(tmp_path, RIG + r"""
const none = await make("s3-c-world", { prep: (m) => ({ ...m, interiors: {} }) });
const ready = await make("s3-c-world");
const pick = (w) => { const f = w.pick(w.el, { x: 881, y: 377 }); return f; };
console.log(JSON.stringify({
  noneFacade: boxes(none.world).map((b) => b.querySelector(".wb-scr-02-facade").hidden), noneInts: ints(none.world).length, nonePick: pick(none.world),
  readyFacade: boxes(ready.world).map((b) => [b.attrs["data-project"], b.querySelector(".wb-scr-02-facade").hidden]), readyInts: ints(ready.world).map((n) => n.hidden),
  readyPick: pick(ready.world), a: stats(ready.world).a,
}));
""")
    assert out["noneInts"] == 0 and not any(out["noneFacade"]), "no interior: every facade is opaque at the interior level"
    assert out["nonePick"]["type"] == "building" and out["nonePick"]["id"], "a not-ready building at interior level picks as a building"
    assert out["a"] == 1 and out["readyInts"] == [False]
    assert any(hidden for _, hidden in out["readyFacade"]), "the facade of a covered building is out of the composite"
    assert out["readyPick"]["type"] in ("agent", "room", "building")


@needs_node
def test_an_interior_is_mounted_where_the_view_meets_a_footprint_and_never_past_the_cap(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const seen = [];
const fit = await make("s2-c-overview", { hooks: { onInteriors: (c) => seen.push(c.wanted.length) } });
const world1 = await make("s3-c-world", { hooks: { onInteriors: (c) => seen.push(c.wanted.length) } });
// a phone with eight projects at its interior level: at most four interiors, and every other building stays a facade
const ids = Array.from({ length: 8 }, (_, i) => `p${i}`);
const entries = ids.map((id) => ({ id, name: id, config: { accepted: true } }));
const reads = Object.fromEntries(ids.map((id) => [id, { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }] } }]));
const list = cityProjects(entries, reads);
const plan = planOf(list);
const { interiorOf } = await import("@JS@/app/models/city.js");
const interiors = Object.fromEntries(entries.map((e) => [e.id, { ...interiorOf({ entry: e, reads: reads[e.id], setting: "important", daylight: "day" }), ahead: false }]));
const base = worldView("fit", "phone").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors };
const phone = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 0.5, ox: 195 - plan.extent.x * 0.5 - plan.extent.w * 0.25, oy: 300 - plan.extent.y * 0.5 - plan.extent.h * 0.25 },
  measure: measureOf("phone") });
phone.set(model);
await run(40, 16, 4);
const covered = all(phone.el, ".wb-scr-02-bld").filter((b) => b.querySelector(".wb-scr-02-facade").hidden).length;
console.log(JSON.stringify({ fitMounted: stats(fit.world).mounted, deskMounted: stats(world1.world).mounted, seen, phoneMounted: stats(phone).mounted, covered,
  phoneBoxes: all(phone.el, ".wb-scr-02-bld").length }));
""")
    assert out["fitMounted"] == 0, "no interior while the fade is 0"
    assert out["deskMounted"] >= 1
    assert out["phoneMounted"] <= 3, "at most three interiors on the phone"
    assert out["covered"] <= out["phoneMounted"], "a building past the cap stays a facade: the ground never shows inside a footprint"


@needs_node
def test_a_phone_mid_fade_over_buildings_close_together_sees_more_than_three_and_mounts_three(tmp_path):
    """CL2a minor 4: plan v2 stands the blocks 3600 px apart, so the world's cap of 3 is exercised on a planted plan whose buildings stand 200 px apart in one row."""
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf, interiorOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 8 }, (_, i) => `p${i}`);
const entries = ids.map((id) => ({ id, name: id, config: { accepted: true } }));
const reads = Object.fromEntries(ids.map((id) => [id, { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }] } }]));
const list = cityProjects(entries, reads);
const real = planOf(list);
const b0 = real.buildings[0];
const plan = { ...real, buildings: real.buildings.map((f, i) => ({ ...f, x: b0.x + i * 200, y: b0.y })) };
const interiors = Object.fromEntries(entries.map((e) => [e.id, { ...interiorOf({ entry: e, reads: reads[e.id], setting: "important", daylight: "day" }), ahead: false }]));
const base = worldView("fit", "phone").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors };
const cx = b0.x + 700, cy = b0.y + 200;
const phone = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 0.3, ox: 195 - cx * 0.3, oy: 300 - cy * 0.3 }, measure: measureOf("phone") });
phone.set(model);
await run(40, 16, 4);
const c = phone.control.camera, z = c.zoom;
const inView = plan.buildings.filter((f) => (f.x - c.x) * z + c.viewW / 2 < c.viewW && (f.x + f.w - c.x) * z + c.viewW / 2 > 0 && (f.y - c.y) * z + c.viewH / 2 < c.viewH && (f.y + f.h - c.y) * z + c.viewH / 2 > 0).length;
console.log(JSON.stringify({ inView, mounted: stats(phone).mounted }));
""")
    assert out["inView"] > 3 and out["mounted"] == 3, "a phone mid-fade sees more than 3 buildings and mounts 3 (R2-M6)"


@needs_node
def test_the_tiles_attached_stay_within_the_view_plus_a_ring_and_the_mip_follows_the_zoom(tmp_path):
    out = node(tmp_path, RIG + r"""
const res = {};
for (const view of ["s2-c-overview", "s2-c-half", "s3-c-world"]) {
  const { world } = await make(view);
  const tiles = all(world.el, ".wb-scr-02-tile");
  const side = DESK_MEASURE.w;
  const mips = [...new Set(tiles.map((t) => t.attrs["data-mip"]))];
  const zoom = world.control.camera.zoom;
  const side512 = 512 / Number(mips[0]);
  res[view] = { n: tiles.length, mips, zoom, limit: (Math.ceil(DESK_MEASURE.w / zoom / side512) + 2) * (Math.ceil(DESK_MEASURE.h / zoom / side512) + 2) };
}
const low = await make("s2-c-overview", { layout: "phone" });
res.phone = { mips: [...new Set(all(low.world.el, ".wb-scr-02-tile").map((t) => t.attrs["data-mip"]))], zoom: low.world.control.camera.zoom };
DPR.v = 2;
const sharp = await make("s2-c-half");
res.dpr2 = [...new Set(all(sharp.world.el, ".wb-scr-02-tile").map((t) => t.attrs["data-mip"]))];
console.log(JSON.stringify(res));
""")
    for view in ("s2-c-overview", "s2-c-half", "s3-c-world"):
        assert out[view]["n"] <= out[view]["limit"], f"{view}: the attached tiles are at most (view / 512 + 2) squared for the mip"
        assert len(out[view]["mips"]) == 1, f"{view}: one mip at a time"
    assert out["s2-c-overview"]["zoom"] == 0.5 and out["s2-c-overview"]["mips"] == ["0.5"], "the desk's overview is at 1/2, painted at mip 1/2"
    assert out["phone"] == {"mips": ["0.25"], "zoom": 0.25}, "the phone's overview is at 1/4, painted at mip 1/4"
    assert out["s3-c-world"]["mips"] == ["1"]
    assert out["dpr2"] == ["1"], "on a screen of twice the density the half level's tiles are painted at mip 1"


@needs_node
def test_the_labels_are_culled_by_collision_in_the_plans_order_and_stand_under_the_south_edge_in_interior_mode(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 10 }, (_, i) => `project-${i}`);
const entries = ids.map((id) => ({ id, name: `Project number ${i0(id)}`, config: { accepted: true } }));
function i0(id) { return id.split("-")[1]; }
const list = cityProjects(entries, {}).map((p) => ({ ...p, floors: 4 })); // four floors: the box is the footprint, so the labels meet as they did before the yard rows
const plan = planOf(list);
const base = worldView("fit", "phone").model;
const model = { ...base, projects: list.map((p) => ({ ...p, name: `Project number ${i0(p.id)}` })), plan, facades: facadesOf(plan, list), interiors: {} };
const w = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: null, measure: measureOf("phone") });
w.set(model);
await run(20, 16, 3);
const far = all(w.el, ".wb-blk-wp-blabel").length;
const cam = w.control.camera, z = cam.zoom, ins = cam.insets;
// the buildings that reach the area no panel covers: a name stands only there (W2-146), and in the compact city some buildings lie wholly under the panels
const inView = plan.buildings.filter((f) => (f.x - cam.x) * z + cam.viewW / 2 < cam.viewW - ins.right && (f.x + f.w - cam.x) * z + cam.viewW / 2 > ins.left && (f.y - cam.y) * z + cam.viewH / 2 < cam.viewH - ins.bottom && (f.y + f.h - cam.y) * z + cam.viewH / 2 > ins.top).length;
const farMode = w.stats().mode;
const below = (await make("s3-c-world")).world;
const nearLabels = all(below.el, ".wb-blk-wp-blabel").map((n) => n.attrs.class);
console.log(JSON.stringify({ inView, far, farMode, zoom: z, mode: below.stats().mode, nearLabels }));
""")
    assert out["zoom"] == 0.25 and out["farMode"] == "city" and out["inView"] >= 2 and out["far"] == out["inView"], "at the phone's overview every building in the free area has its label: none meets another, so none is culled (the planted plan below culls)"
    assert out["mode"] == "interior" and all("is-below" in c for c in out["nearLabels"]), "in interior mode each name sits under its building's south edge"


@needs_node
def test_the_twin_list_names_the_projects_in_the_city_and_the_focused_building_in_the_interior_mode(tmp_path):
    out = node(tmp_path, RIG + r"""
const names = (w) => all(w.twinPlace, "button").map((b) => b.textContent);
const title = (w) => w.twinPlace.querySelector(".wb-blk-wp-twin").attrs["aria-label"];
const city = (await make("s2-c-overview")).world;
const inside = await make("s3-c-world");
// the focus is read once the camera has rested and moved: a fly to the building
inside.world.flyTo({ kind: "building", id: inside.model.plan.buildings[0].id });
await run(80, 16, 2);
await run(40, 100, 1);
console.log(JSON.stringify({ city: { title: title(city), names: names(city) }, inside: { focus: inside.world.focus(), title: title(inside.world), names: names(inside.world) } }));
""")
    assert out["city"]["title"] == "Projects" and out["city"]["names"] == ["Northwind site", "Harbor app", "Atlas docs"], "the projects in the plan's order"
    assert out["inside"]["focus"] and out["inside"]["title"] != "Projects", "interior mode with a focus names the focused building"
    names = out["inside"]["names"]
    assert names[-3:] == ["Other projects", "Harbor app", "Atlas docs"], "the building's entries, then the heading, then the other projects (never the focused one again)"
    assert "Northwind site" not in names[-3:] and len(names) > 3, "the focused building's own rooms and figures come first"


@needs_node
def test_a_light_tile_is_drawn_by_drawlightmap_on_the_main_thread_and_only_at_night_does_it_hold_halos(tmp_path):
    out = node(tmp_path, RIG + r"""
import { paintLightTile } from "@JS@/office/lighting.js";
import { ambientAt } from "@JS@/office/daylight.js";
const calls = [];
const create = document.createElement;
document.createElement = (tag) => {
  const n = create(tag);
  if (tag === "canvas") n.getContext = () => new Proxy({}, { get: (_, k) => (k === "canvas" ? n : (...a) => { calls.push(String(k)); return { addColorStop() {} }; }), set: (_, k) => { calls.push(`set:${String(k)}`); return true; } });
  return n;
};
const night = await make("s2-c-night");
const day = await make("s2-c-overview");
document.createElement = create;
const dayTile = paintLightTile({ ambient: ambientAt(13), lamps: [{ x: 100, y: 100 }], spill: [], glows: [] }, { x: 0, y: 0, w: 2048, h: 2048 });
const nightTile = paintLightTile({ ambient: ambientAt(23), lamps: [{ x: 100, y: 100 }, { x: 5000, y: 5000 }], spill: [], glows: [] }, { x: 0, y: 0, w: 2048, h: 2048 });
console.log(JSON.stringify({ lights: all(night.world.el, ".wb-scr-02-light").length, fills: calls.filter((c) => c === "fillRect").length, halos: calls.filter((c) => c === "drawImage").length,
  dayHalos: dayTile.halos.length, nightHalos: nightTile.halos.length, keys: Object.keys(nightTile), size: [nightTile.w, nightTile.h] }));
""")
    assert out["lights"] >= 1 and out["fills"] >= 1, "the light tile is filled by drawLightMap on the main thread"
    assert out["dayHalos"] == 0, "no halo by day"
    assert out["nightHalos"] >= 1, "a street lamp's halos at night, only those meeting the tile"
    assert out["keys"] == ["w", "h", "fill", "rects", "vignettes", "halos"] and out["size"] == [2048, 2048]


@needs_node
def test_the_phones_interior_wrapper_is_the_footprint_times_the_level_and_a_pick_at_a_figure_returns_it(tmp_path):
    out = node(tmp_path, RIG + r"""
const centre = { zoom: 0.5 };
const { world, model } = await make("fit", { layout: "phone", given: null });
const f = model.plan.buildings[0];
const target = { kind: "building", id: f.id };
world.flyTo(target);
await run(80, 16, 2);
await run(30, 100, 2);
const m = boxes(world).find((b) => b.attrs["data-project"] === f.id);
const wrap = m && m.querySelector(".wb-scr-02-int");
const p = world.stats().p;
const cam = world.control.camera;
let pick = null;
let figure = null;
const interior = world.interiorOf(f.id);
if (interior) {
  const actors = [...interior.stage.actors.values()];
  figure = actors.length ? actors[0].id : null;
  var figureEl = actors.length ? actors[0].figure.el : null;
  const at = figure ? interior.figurePoint(figure, true) : null;
  if (at) { const s = cam.worldToScreen(f.x + at.x / p, f.y + at.y / p); pick = world.pick(figureEl, { x: s.x, y: s.y - 1 }); }
}
console.log(JSON.stringify({ p, zoom: cam.zoom, w: m ? Number(m.style.props.width.replace("px", "")) : null, fw: f.w * p, int: wrap ? Number(m.style.props["--wb-int-w"].replace("px", "")) : null, fiw: f.w * Math.max(p, 0.5), figure, pick }));
""")
    assert out["w"] is not None and abs(out["w"] - out["fw"]) <= 1, "the box is the footprint times the placed level, within a pixel"
    assert out["int"] is not None and abs(out["int"] - out["fiw"]) <= 1, "the wrapper's own box is the footprint times the larger of p and 1/2"
    if out["figure"]:
        assert out["pick"] and out["pick"]["type"] == "agent" and out["pick"]["id"] == out["figure"], "a pick at a figure's screen point returns that figure"


@needs_node
def test_the_interior_level_is_one_on_the_desk_at_any_pixel_ratio_and_a_ratio_change_at_rest_changes_nothing(tmp_path):
    out = node(tmp_path, RIG + r"""
const res = {};
for (const dpr of [1, 1.5, 2, 3]) {
  DPR.v = dpr;
  const { world } = await make("s3-c-world");
  res[dpr] = { a: world.stats().a, mounted: world.stats().mounted };
}
DPR.v = 2;
const { world } = await make("s3-c-world");
const before = { mounted: world.stats().mounted, ids: boxes(world).filter((b) => !b.querySelector(".wb-scr-02-facade").hidden).length, focus: world.focus() };
DPR.v = 1;
await run(10, 16, 2);
const after = { mounted: world.stats().mounted, ids: boxes(world).filter((b) => !b.querySelector(".wb-scr-02-facade").hidden).length, focus: world.focus() };
console.log(JSON.stringify({ res, before, after }));
""")
    assert all(v["a"] == 1 and v["mounted"] >= 1 for v in out["res"].values()), "the interior level is 1 at dpr 1, 1.5, 2 and 3"
    assert out["before"] == out["after"], "a dpr change at rest changes neither the mounted set nor the focus"


@needs_node
def test_the_paint_services_tick_runs_from_the_world_while_it_is_busy(tmp_path):
    out = node(tmp_path, RIG + r"""
let ticks = 0;
const svc = { busy: true, tick() { ticks += 1; } };
const { world } = await make("s2-c-overview", { svc });
const first = ticks;
svc.busy = false;
await run(10, 16, 1);
const after = ticks;
console.log(JSON.stringify({ first, after, grew: after - first }));
""")
    assert out["first"] > 0, "a busy service is ticked by the world's frames"
    assert out["grew"] <= 1, "and left alone once it is not busy"


# --- the model's plan and the light's tile, pure --------------------------------------------------------------------------------------------------


@needs_node
def test_the_model_holds_the_plan_once_every_footprint_read_settled_and_keeps_its_identity(tmp_path):
    out = run_node(tmp_path, r"""
import { cityOf, planOf } from "@JS@/app/models/city.js";
const chrome = { top: {}, list: {}, toasts: {}, controls: {}, phone: {} };
const L = [{ id: "a", name: "A", config: { accepted: true } }, { id: "b", name: "B", config: { accepted: true } }];
const reads = { a: { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "x", pack: "eng" }] } }, b: {} };
const open = (settled) => cityOf({ projects: L, reads, service: { state: "ready" }, canvas: true, chrome, panel: {}, settled });
const loading = open(false);
const first = open(true), second = open(true);
console.log(JSON.stringify({ loading: loading.plan, same: first.plan === second.plan, ids: first.plan.buildings.map((f) => f.id),
  facade: Object.keys(first.facades), seed: typeof first.facades.a.seed, nightBays: Array.isArray(first.facades.a.nightBays), interiors: Object.keys(first.interiors) }));
""")
    assert out["loading"] is None, "no plan until every Footprint read answered or failed"
    assert out["same"], "the plan is the same object while their inputs stay"
    assert out["ids"] == ["a", "b"] and out["facade"] == ["a", "b"] and out["seed"] == "number" and out["nightBays"] and out["interiors"] == []


# --- the stylesheet ---------------------------------------------------------------------------------------------------------------------------------


def test_the_stylesheet_isolates_each_building_and_stacks_the_facade_under_the_interior():
    bld = rule(".wb-scr-02-bld")
    assert bld["isolation"] == "isolate" and bld["position"] == "absolute"
    assert rule(".wb-scr-02-facade")["z-index"] == "0"
    wrapper = rule(".wb-scr-02-bld > .wb-scr-02-int")
    assert wrapper["z-index"] == "1" and wrapper["width"] == "var(--wb-int-w)" and wrapper["height"] == "var(--wb-int-h)", "the interior's pre-scale box is the footprint times max(p, 1/2)"
    assert rule(".wb-scr-02-lights")["mix-blend-mode"] == "multiply", "the layer multiplies the ground once"
    assert rule(".wb-scr-02-light")["opacity"] == "0" and rule(".wb-scr-02-light.is-lit")["opacity"] == "1", "a light tile is seen only once it is painted"
    text = (WORLD.parent.parent.parent / "css" / "screens.css").read_text(encoding="utf-8")
    blended = [sel.strip() for sel, body in re.findall(r"([^{}]+)\{([^}]*mix-blend-mode[^}]*)\}", re.sub(r"/\*.*?\*/", "", text, flags=re.S)) if "wb-scr-02-light" in sel or "wb-scr-02-back" in sel]
    assert blended == [".wb-scr-02-lights"], "no light tile and no back blends by itself: over the back, a tile covers it rather than darkening twice"
    assert rule(".wb-scr-02-world")["background-color"] == "var(--wb-world-lawn, transparent)"
    assert rule(".wb-scr-02-labels")["z-index"] == "2"


def test_the_world_file_holds_no_timer_no_art_and_no_office_art_import():
    text = WORLD.read_text(encoding="utf-8")
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert "setInterval" not in code and "setTimeout" not in code, "the world is driven by the loop, never a timer"
    assert not re.search(r"from \"\.\./(app|office/art)/", code), "a screen imports no app module and none of the office's art"


# --- the review's rows (CW4 fixes): late plan, levels, light tiles, budget, busy, pinch, store, labels, tint ------------------------------------------


@needs_node
def test_an_interior_mounts_when_the_plan_comes_after_the_first_frame(tmp_path):
    out = node(tmp_path, RIG + r"""
const made = worldView("s3-c-world", "desk");
const told = [];
let world;
const hooks = { onInteriors: (c) => { told.push(c.wanted.slice()); } };
world = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, hooks, given: made.given, measure: measureOf("desk") });
// the first frame: the reads are pending, so there is no plan, no facade and no interior
world.set({ ...made.model, plan: null, facades: {}, interiors: {} });
await run(6, 16, 3);
const beforePlan = told.length;
// the plan comes; the model holds no interior yet (the mount holds the reads of the ids it is told)
world.set({ ...made.model, interiors: {} });
await run(10, 16, 3);
const wanted = told.length ? told[told.length - 1] : [];
// the mount answers with the worlds
world.set(made.model);
await run(40, 16, 4);
console.log(JSON.stringify({ beforePlan, told, wanted, mounted: world.stats().mounted, interiors: ints(world).length }));
""")
    assert out["beforePlan"] == 0 or out["told"][0] == [], "nothing is wanted without a plan"
    assert out["wanted"], "the plan came after the first frame: the world still tells the mount which interiors it wants"
    assert out["mounted"] >= 1 and out["interiors"] >= 1, "and the interior mounts once the mount gave its world"


@needs_node
def test_the_ground_keeps_the_previous_levels_picture_until_the_new_tiles_are_painted(tmp_path):
    out = node(tmp_path, RIG + r"""
RED.v = true;
const { world } = await make("s2-c-overview");
const before = { mip: world.stats().mip, painted: all(world.el, ".wb-scr-02-tile").filter((t) => t.querySelector("canvas")).length };
world.zoomBy(1);
// one frame after the level changed: the new tiles are asked for, not painted
for (const f of q.splice(0)) f(T += 16);
const mid = { mip: world.stats().mip, under: world.stats().under, painted: all(world.el, ".wb-scr-02-tile").filter((t) => t.querySelector("canvas")).length, tiles: world.stats().tiles };
await run(60, 16, 4);
const after = { under: world.stats().under, painted: all(world.el, ".wb-scr-02-tile").filter((t) => t.querySelector("canvas")).length, tiles: all(world.el, ".wb-scr-02-tile").length };
console.log(JSON.stringify({ before, mid, after }));
""")
    assert out["mid"]["mip"] != out["before"]["mip"], "the level changed: another mip"
    assert out["mid"]["under"] >= 1 and out["mid"]["painted"] >= 1, "the previous level's canvases stay, scaled, under the new tiles: no blank ground"
    assert out["after"]["under"] == 0 and out["after"]["painted"] == out["after"]["tiles"], "they go once the new tiles are painted"


@needs_node
def test_the_stores_pictures_outlive_a_world_so_a_return_repaints_nothing(tmp_path):
    out = node(tmp_path, RIG + r"""
const store = createStore();
let asks = 0;
for (const k of ["ground", "low", "facade"]) { const orig = painter[k]; painter[k] = (...a) => { asks += 1; return orig(...a); }; }
const first = await make("s2-c-overview", { store });
first.world.dispose();
const asked = asks;
const again = await make("s2-c-overview", { store });
console.log(JSON.stringify({ asked, again: asks - asked, painted: all(again.world.el, ".wb-scr-02-tile").filter((t) => t.querySelector("canvas")).length, tiles: stats(again.world).tiles,
  facades: all(again.world.el, ".wb-scr-02-facade canvas").length }));
""")
    assert out["asked"] > 0
    assert out["again"] == 0, "a second world over the same store asks for no picture"
    assert out["painted"] == out["tiles"] and out["facades"] >= 1, "and shows them at once"


@needs_node
def test_the_light_tiles_follow_the_mip_are_placed_while_moving_and_are_hidden_by_day(tmp_path):
    out = node(tmp_path, RIG + r"""
const night = await make("s2-c-night");
const sideAt = (w) => w.stats().lightSide;
const far = { side: sideAt(night.world), lights: night.world.stats().lights, size: all(night.world.el, ".wb-scr-02-light canvas").map((c) => [c.width, c.height]) };
const low = await make("s2-c-night", { layout: "phone" });
const day = await make("s2-c-overview");
// a level change while the camera is moving: the light tiles are placed at the new level in the frame, before the camera rests
RED.v = false;
const dark = await make("s3-c-night");
const t0 = dark.world.stats();
dark.world.zoomBy(-1);
for (let i = 0; i < 3; i++) for (const f of q.splice(0)) f(T += 16);
const placed = all(dark.world.el, ".wb-scr-02-light").map((n) => n.attrs["data-p"]);
const p = String(dark.world.stats().p);
const held = dark.world.stats().lightSide;
await run(60, 16, 3);
console.log(JSON.stringify({ held, far, lowSide: sideAt(low.world), lowLights: low.world.stats().lights, dayHidden: day.world.stats().lightsHidden, dayLights: day.world.stats().lights, nightHidden: night.world.stats().lightsHidden, t0side: t0.lightSide, placed, p, nowSide: dark.world.stats().lightSide }));
""")
    assert out["far"]["side"] == 4096 and out["lowSide"] == 8192 and out["lowLights"] <= 9, "a light tile covers 2048 world px over the mip: the desk's overview at 1/2, the phone's at 1/4"
    assert out["far"]["lights"] <= 9 and all(size == [512, 512] for size in out["far"]["size"]), "the canvas stays 512 px, so the count at the far levels is small"
    assert out["dayHidden"] and out["dayLights"] == 0, "the light layer is hidden, and holds no tile, while the ambient is neutral"
    assert not out["nightHidden"]
    assert out["placed"] and all(v == out["p"] for v in out["placed"]), "light tiles are placed at the live level in the frames of the move"
    assert out["held"] == out["t0side"] and out["nowSide"] != out["t0side"], "the light tile's window is held during the move and follows the mip at rest"


@needs_node
def test_new_interiors_are_mounted_one_a_frame_and_not_past_the_budget(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf, interiorOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 6 }, (_, i) => `p${i}`);
const entries = ids.map((id) => ({ id, name: id, config: { accepted: true } }));
const reads = Object.fromEntries(ids.map((id) => [id, { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }] } }]));
const list = cityProjects(entries, reads);
const plan = planOf(list);
const interiors = Object.fromEntries(entries.map((e) => [e.id, { ...interiorOf({ entry: e, reads: reads[e.id], setting: "important", daylight: "day" }), ahead: false }]));
const base = worldView("fit").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors };
// plan v2: one project to a block, so two interiors share a view where a pair of rows meets (the first pair of the order)
const [f0, f1] = plan.buildings, cx = (f0.x + f0.w / 2 + f1.x + f1.w / 2) / 2, cy = (f0.y + f0.h / 2 + f1.y + f1.h / 2) / 2;
const w = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 0.55, ox: 881 - cx * 0.55, oy: 377 - cy * 0.55 }, measure: measureOf("desk") });
w.set(model);
const counts = [];
for (let i = 0; i < 60; i++) { await run(1, 16, 4); counts.push(w.stats().mounted); }
const steps = counts.slice(1).map((c, i) => c - counts[i]);
console.log(JSON.stringify({ max: Math.max(...steps), final: counts[counts.length - 1] }));
""")
    assert out["final"] >= 2, "several interiors are in view at 0.55"
    assert out["max"] <= 1, "a new interior mounts at most one in a frame"


@needs_node
def test_the_busy_flag_is_read_after_the_frames_work_so_a_job_posted_in_it_holds_the_loop(tmp_path):
    out = node(tmp_path, RIG + r"""
let reads = 0;
let flip = false;
const svc = { tick() {}, get busy() { reads += 1; return flip && reads % 2 === 0; } };
const { world } = await make("s2-c-overview", { svc });
await run(30, 16, 2);
const idle = q.length;
flip = true;
world.reframe();
for (const f of q.splice(0)) f(T += 16);
// the first read of the frame says idle, the second (after the work) says busy: the loop goes on
console.log(JSON.stringify({ idle, queued: q.length }));
""")
    assert out["idle"] == 0, "the world is idle when nothing is posted"
    assert out["queued"] > 0, "a service that turned busy within the frame keeps the loop's entries"


@needs_node
def test_a_pinch_keeps_the_placed_level_to_four_times_and_the_tile_count_stays_within_the_ring(tmp_path):
    out = node(tmp_path, RIG + r"""
RED.v = false;
const { world } = await make("s2-c-half", { layout: "phone", zoom: 0.25 });
const input = world.control.input;
const seenP = [];
const over = [];
for (const z of [0.28, 0.36, 0.44, 0.6, 0.8, 1.0, 1.1, 1.4, 1.8, 2.0]) {
  input.zoomAt(z, 195, 380, T, false);
  await run(1, 16, 2);
  const s = world.stats();
  seenP.push([z, s.p]);
  const side = 512 / s.mip;
  const limit = (Math.ceil(PHONE_MEASURE.w / s.zoom / side) + 2) * (Math.ceil(PHONE_MEASURE.h / s.zoom / side) + 2);
  over.push([s.p, s.tiles, limit]);
}
console.log(JSON.stringify({ seen: seenP, over }));
""")
    assert all(p == (0.25 if z <= 1.0 else 1) for z, p in out["seen"]), f"placed at 1/4 up to four times it, then once at 1: {out['seen']}"
    assert all(tiles <= limit for _, tiles, limit in out["over"]), "the attached tile count stays within (view / side + 2) squared during the pinch"


@needs_node
def test_the_phone_at_a_zoom_below_the_half_level_places_the_interior_at_the_level_and_a_pick_finds_the_figure(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("fit", { layout: "phone", given: null });
const f = model.plan.buildings[0];
world.flyTo({ kind: "building", id: f.id });
await run(80, 16, 2);
await run(30, 100, 2);
// a pinch to 0.3: below the half level, the interior is still there
world.control.input.zoomAt(0.3, 195, 380, T, false);
await run(8, 16, 3);
const cam = world.control.camera;
const s = world.stats();
const m = boxes(world).find((b) => b.attrs["data-project"] === f.id);
const interior = world.interiorOf(f.id);
const actors = interior ? [...interior.stage.actors.values()] : [];
const actor = actors.find((x) => x.id !== "planning") || actors[0];
const at = actor ? interior.figurePoint(actor.id, true) : null;
const screenAt = at ? cam.worldToScreen(f.x + at.x / s.p, f.y + at.y / s.p) : null;
const pick = at ? world.pick(actor.figure.el, { x: screenAt.x, y: screenAt.y - 1 }) : null;
console.log(JSON.stringify({ zoom: cam.zoom, p: s.p, a: s.a, mounted: s.mounted, w: Number(m.style.props.width.replace("px", "")), fw: f.w * s.p, actor: actor ? actor.id : null, pick }));
""")
    assert abs(out["zoom"] - 0.3) < 0.02 and out["p"] == 0.5, "the camera really stands at 0.3, the pieces held at the level 1/2 the pinch started from (Z12)"
    assert 0 < out["a"] < 1 and out["mounted"] >= 1, "the interior fades in below the half level on the phone"
    assert abs(out["w"] - out["fw"]) <= 1, "the box is the footprint times the placed level"
    assert out["actor"] and out["pick"] and out["pick"]["type"] == "agent" and out["pick"]["id"] == out["actor"], "a pick at the figure's point finds that figure, unconditionally"


@needs_node
def test_the_overview_on_the_phone_centres_its_run_at_a_quarter_the_first_alone_when_the_free_area_is_low_inside_the_reach(tmp_path):
    """CC: the overview is at the lowest level, the free area centred on the box of `overviewOf`'s run of first projects (the first alone in a free area too low for more),
    and the world's bounds are the reach around the buildings, not the plan's extent."""
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
import { overviewOf, reachOf } from "@JS@/office/world-lod.js";
const read = async (n, bottom, layout = "phone", sides = null) => {
  const list = cityProjects(Array.from({ length: n }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {});
  const plan = planOf(list);
  const base = worldView("fit", layout).model;
  const size = layout === "phone" ? PHONE_MEASURE : DESK_MEASURE;
  const insets = { ...size.insets, bottom, ...sides };
  const w = createWorld({ layout, painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: null, measure: () => ({ ...size, insets: { ...insets } }) });
  w.set({ ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} });
  await run(10, 16, 2);
  const c = w.control.camera;
  const centre = { x: c.x + (insets.left - insets.right) / 2 / c.zoom, y: c.y + (insets.top - insets.bottom) / 2 / c.zoom };
  const mid = (r) => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });
  const free = { w: (size.w - insets.left - insets.right) / c.zoom, h: Math.max(80, size.h - insets.top - insets.bottom) / c.zoom };
  return { z: c.zoom, centre, run: mid(overviewOf(plan, free)), whole: mid(overviewOf(plan, { w: size.w / c.zoom, h: free.h })), home: mid(plan.home), first: mid(plan.buildings[0]),
    bounds: w.control.bounds(), reach: reachOf(plan, { w: c.viewW, h: c.viewH }, levelsOf(layout)), extent: plan.extent };
};
console.log(JSON.stringify({ three: await read(3, 200), many: await read(20, 200), low: await read(20, 550), sides: await read(20, 218, "desk", { left: 500, right: 400 }) }));
""")
    assert out["sides"]["run"] != out["sides"]["whole"], f"the side panels change which projects the free width holds: {out}"
    for name, want in (("three", "run"), ("many", "run"), ("low", "first"), ("sides", "run")):
        r = out[name]
        assert r["z"] == (0.5 if name == "sides" else 0.25), f"{name}: the layout's lowest level"
        assert abs(r["centre"]["x"] - r[want]["x"]) < 1 and abs(r["centre"]["y"] - r[want]["y"]) < 1, f"{name}: the free area is centred on the {want}: {r}"
    assert out["low"]["home"] != out["low"]["first"] and out["many"]["run"] != out["many"]["home"], "the cases tell the three points apart"
    for r in out.values():
        assert r["bounds"] == r["reach"] != r["extent"], f"the camera's bounds are the reach: {r}"



@needs_node
def test_labels_are_culled_with_the_pills_real_size_capped_by_the_building_and_never_cover_another_facade(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 12 }, (_, i) => `project-${i}`);
const entries = ids.map((id, i) => ({ id, name: `A long project name number ${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {}).map((p) => ({ ...p, floors: 4 })); // four floors: the box is the footprint, so the labels meet as they did before the yard rows
const real = planOf(list);
// the phone's overview level, on a planted plan whose buildings stand 225 px apart there, so that several are in view and their pills are near each other's facades
const b0 = real.buildings[0];
const plan = { ...real, buildings: real.buildings.map((f, i) => ({ ...f, x: b0.x, y: b0.y + i * 900 })) };
const base = worldView("fit", "phone").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} };
const w = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 1 / 4, ox: 195 - (b0.x + b0.w / 2) / 4, oy: 80 - b0.y / 4 }, measure: measureOf("phone") });
w.set(model);
await run(20, 16, 3);
const cam = w.control.camera;
const z = cam.zoom;
const feet = Object.fromEntries(plan.buildings.map((f) => [f.id, { x: (f.x - cam.x) * z + cam.viewW / 2, y: (f.y - cam.y) * z + cam.viewH / 2, w: f.w * z, h: f.h * z }]));
const labels = all(w.el, ".wb-blk-wp-blabel").map((n) => ({ id: n.attrs["data-project"], x: Number(n.style.props["--wb-x"].replace("px", "")), y: Number(n.style.props["--wb-y"].replace("px", "")), max: Number(n.style.props["max-width"].replace("px", "")) }));
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const covered = labels.filter((l) => plan.buildings.some((g) => g.id !== l.id && meets({ x: l.x - l.max / 2, y: l.y - 30, w: l.max, h: 30 }, feet[g.id])));
const clash = labels.filter((l, i) => labels.some((o, j) => j !== i && meets({ x: l.x - l.max / 2, y: l.y - 30, w: l.max, h: 30 }, { x: o.x - o.max / 2, y: o.y - 30, w: o.max, h: 30 })));
const inView = Object.values(feet).filter((f) => f.x < cam.viewW && f.x + f.w > 0 && f.y < cam.viewH && f.y + f.h > 0).length;
// those with a place for the name in what the panels leave free: over the roof or under the foot (W2-146); four floors, so the roof is the footprint's top
const y0 = cam.insets.top - 8, y1 = cam.viewH - cam.insets.bottom + 8;
const placed = Object.values(feet).filter((f) => f.x < cam.viewW && f.x + f.w > 0 && [f.y - 30, f.y + f.h + 8].some((y) => y >= y0 && y + 30 <= y1)).length;
console.log(JSON.stringify({ placed, n: labels.length, inView, covered: covered.length, clash: clash.length, caps: labels.map((l) => [l.max, feet[l.id].w]) }));
""")
    assert out["placed"] >= 3 and out["n"] == out["placed"], f"225 px apart, every building with a place for its name in the free area keeps it: {out}"
    assert out["covered"] == 0, "no label covers another building's facade"
    assert out["clash"] == 0, "and none covers another label, by the pill's own 30 px height"
    assert all(cap <= max(72, width) + 1 for cap, width in out["caps"]), "each width is capped by its building's width on the screen (72 at the least)"


@needs_node
def test_labels_that_would_meet_are_culled_in_the_plans_order_on_a_planted_plan_and_never_overlap(tmp_path):
    """CL2a M2: plan v2 stands the labels too far apart to meet, so the culling is tested on a copy of the plan whose buildings stand 200 px apart in one row."""
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 8 }, (_, i) => `project-${i}`);
const entries = ids.map((id, i) => ({ id, name: `A long project name number ${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {}).map((p) => ({ ...p, floors: 4 }));
const real = planOf(list);
const b0 = real.buildings[0];
const plan = { ...real, buildings: real.buildings.map((f, i) => ({ ...f, x: b0.x + i * 200, y: b0.y })) };
const base = worldView("fit").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} };
const cx = b0.x + 700, cy = b0.y + 200;
const w = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 1 / 4, ox: 881 - cx / 4, oy: 377 - cy / 4 }, measure: measureOf("desk") });
w.set(model);
await run(20, 16, 3);
const labels = all(w.el, ".wb-blk-wp-blabel").map((n) => ({ id: n.attrs["data-project"], x: Number(n.style.props["--wb-x"].replace("px", "")), y: Number(n.style.props["--wb-y"].replace("px", "")), max: Number(n.style.props["max-width"].replace("px", "")) }));
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const pill = (l) => ({ x: l.x - l.max / 2, y: l.y - 30, w: l.max, h: 30 });
const clash = labels.filter((l, i) => labels.some((o, j) => j !== i && meets(pill(l), pill(o)))).length;
const cam = w.control.camera, z = cam.zoom;
const seen = plan.buildings.filter((f) => (f.x - cam.x) * z + cam.viewW / 2 < cam.viewW && (f.x + f.w - cam.x) * z + cam.viewW / 2 > 0).map((f) => f.id);
console.log(JSON.stringify({ shown: labels.length, of: seen.length, clash, first: labels.length ? plan.buildings.findIndex((f) => f.id === labels[0].id) : -1, ids: labels.map((l) => plan.buildings.findIndex((f) => f.id === l.id)) }));
""")
    assert 0 < out["shown"] < out["of"], "labels that would meet are culled"
    assert out["clash"] == 0, "and none covers another label"
    assert out["ids"] == sorted(out["ids"]) and out["ids"][0] == min(out["ids"]), "the culling goes in the plan's order: the first in the order that is in view is shown"


@needs_node
def test_a_building_cut_by_the_screens_edge_keeps_a_readable_label_inside_the_edge_on_the_phone(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const entries = Array.from({ length: 4 }, (_, i) => ({ id: `project-${i}`, name: i === 0 ? "A project with a very long name indeed" : `Shop ${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {});
const plan = planOf(list);
const base = worldView("fit", "phone").model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} };
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const rows = [];
for (const dx of [-700, -500, -300, -100, 0, 100, 300, 500, 700]) {
  const w = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 1 / 4, ox: 195 + dx, oy: 380 }, measure: measureOf("phone") });
  w.set(model);
  await run(12, 16, 3);
  const cam = w.control.camera;
  const z = cam.zoom;
  const view = { x: 0, y: 0, w: cam.viewW, h: cam.viewH };
  const feet = Object.fromEntries(plan.buildings.map((f) => [f.id, { x: (f.x - cam.x) * z + cam.viewW / 2, y: (f.y - cam.y) * z + cam.viewH / 2, w: f.w * z, h: f.h * z }]));
  const labels = Object.fromEntries(all(w.el, ".wb-blk-wp-blabel").map((n) => [n.attrs["data-project"], { cx: Number(n.style.props["--wb-x"].replace("px", "")), max: Number(n.style.props["max-width"].replace("px", "")) }]));
  for (const f of plan.buildings) {
    const foot = feet[f.id];
    if (!meets(foot, view)) { if (labels[f.id]) rows.push({ bad: "off", id: f.id }); continue; }
    const cut = foot.x < 0 || foot.x + foot.w > cam.viewW;
    const l = labels[f.id];
    rows.push({ dx, id: f.id, cut, label: Boolean(l), inside: l ? l.cx - l.max / 2 >= 0 && l.cx + l.max / 2 <= cam.viewW : null, width: l ? l.max : null });
  }
  w.dispose();
}
console.log(JSON.stringify({ rows, view: PHONE_MEASURE.w }));
""")
    rows = out["rows"]
    assert not [r for r in rows if r.get("bad")], "a building wholly off the screen has no label"
    cut = [r for r in rows if r.get("cut") and r["label"]]
    assert cut, "a building cut by the screen's edge keeps its label (the camera was moved across the plan to find one)"
    assert all(r["inside"] for r in rows if r.get("label")), "every label stands wholly inside the screen's edges"
    assert all(r["width"] >= 72 or r["width"] <= out["view"] for r in cut), "and is wide enough to read, or as wide as the screen allows"


@needs_node
def test_each_rooms_tab_carries_the_rooms_size_at_two_zooms_in_every_mounted_building(tmp_path):
    # the tour lights the box under the tab (the tab hangs above the room's top edge) at this size, in the interior's pixels, so it follows the zoom
    out = node(tmp_path, RIG + r"""
const rows = [];
for (const zoom of [1, 2]) {
  const { world } = await make("s3-c-world", { zoom });
  for (const int of ints(world).filter((n) => !n.hidden)) {
    const project = int.parentElement.attrs["data-project"];
    for (const tab of all(int, "[data-room]")) rows.push({ zoom, project, room: tab.attrs["data-room"], size: tab.roomSize || null });
  }
}
console.log(JSON.stringify(rows));
""")
    assert {r["zoom"] for r in out} == {1, 2}
    sized = [r for r in out if r["size"]]
    assert sized, "rooms carry their size"
    by = {(r["project"], r["room"], r["zoom"]): r["size"] for r in sized}
    pairs = [(k, v) for k, v in by.items() if k[2] == 1 and (k[0], k[1], 2) in by]
    assert pairs, "the same room is read at both zooms"
    for (project, room, _), one in pairs:
        two = by[(project, room, 2)]
        assert one["w"] > 0 and one["h"] > 0
        assert abs(two["w"] - 2 * one["w"]) <= 2 and abs(two["h"] - 2 * one["h"]) <= 2, f"{project}/{room}: the size follows the zoom"


@needs_node
def test_the_facades_are_tinted_with_the_ambient_colour_with_the_lit_windows_cut_out_and_glow_on_the_pavement(tmp_path):
    out = node(tmp_path, RIG + r"""
const log = [];
const create = document.createElement;
document.createElement = (tag) => {
  const n = create(tag);
  if (tag === "canvas") n.getContext = () => new Proxy({}, { get: (_, k) => (k === "canvas" ? n : (...a) => { log.push([String(k), ...a]); return { addColorStop() {} }; }), set: (_, k, v) => { if (k === "fillStyle") log.push(["fillStyle", v]); return true; } });
  return n;
};
// every building wears a lobby's glass here: what is cut is the building's own glass, not a shop window's
const night = await make("s2-c-night", { prep: (m) => ({ ...m, facades: Object.fromEntries(Object.entries(m.facades).map(([id, f]) => [id, { ...f, geo: { ...f.geo, glass: [{ x: 13, y: 37, w: 38, h: 64 }] } }])) }) });
const tints = all(night.world.el, ".wb-scr-02-tint");
const cuts = log.filter((c) => c[0] === "clearRect" && c.length === 5 && c[3] === 28 && c[4] === 40).length;
const fills = log.filter((c) => c[0] === "fillStyle" && String(c[1]).startsWith("rgb(")).map((c) => c[1]);
document.createElement = create;
const day = await make("s2-c-overview");
const own = (r) => log.filter((c) => c[0] === "clearRect" && c[3] === r[0] && c[4] === r[1]).length;
const glass = { own: own([38, 64]), shop: own([52, 48]) };
console.log(JSON.stringify({ glass, tints: tints.length, shown: tints.filter((t) => !t.hidden).length, cuts, fills: fills.length, glows: night.world.stats().glows, dayGlows: day.world.stats().glows,
  dayHidden: all(day.world.el, ".wb-scr-02-tint").every((t) => t.hidden) }));
""")
    assert out["tints"] >= 1 and out["shown"] >= 1, "a facade wears the tint at night"
    assert out["fills"] >= 1, "it is filled with the ambient's own colour (rgb), as the ground's light tiles are"
    assert out["cuts"] >= 1, "the lit windows' rects are cut out of it, so they stay warm"
    assert out["glass"]["own"] >= 1 and out["glass"]["shop"] == 0, f"the ground storey is cut where its own kind has glass: {out['glass']}"
    assert out["glows"] >= 1 and out["dayGlows"] == 0, "the pavement glows under the lit windows of the facades shown, at night only"
    assert out["dayHidden"], "no tint while the ambient is neutral"


@needs_node
def test_dispose_frees_the_light_tiles_and_a_worlds_own_facade_canvases(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world } = await make("s2-c-night");
const lights = all(world.el, ".wb-scr-02-light canvas");
const facades = all(world.el, ".wb-scr-02-facade canvas");
const before = [lights.length, facades.length, lights.every((c) => c.width > 0), facades.every((c) => c.width > 0)];
world.dispose();
console.log(JSON.stringify({ before, lights: lights.map((c) => c.width), facades: facades.map((c) => c.width) }));
""")
    assert out["before"][0] >= 1 and out["before"][1] >= 1 and out["before"][2] and out["before"][3]
    assert all(w == 0 for w in out["lights"]) and all(w == 0 for w in out["facades"]), "their memory is freed on dispose"


@needs_node
def test_the_facade_door_is_at_238_in_the_art_and_in_the_model(tmp_path):
    out = run_node(tmp_path, r"""
import { BUILDING, facadeMetrics } from "@JS@/office/art/city/facade.js";
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const list = cityProjects([{ id: "a", name: "A", config: { accepted: true } }], {});
const plan = planOf(list);
console.log(JSON.stringify({ door: BUILDING.doorX, metrics: facadeMetrics(1024, 2).doorX, model: facadesOf(plan, list).a.geo.doorX }));
""")
    assert out == {"door": 238, "metrics": 238, "model": 238}, "the world's door is footprint.x + 238, so the facade's default entrance is the right one"


@needs_node
def test_the_unpainted_facade_shows_the_lawn_over_the_yard_and_the_wall_under_it_and_the_picture_clears_it(tmp_path):
    """CL3, 8.2: a two stop gradient until the picture is attached, and cleared then, so that no colour can show through the opaque picture."""
    out = node(tmp_path, RIG + r"""
const stuck = { busy: false, tick() {}, paint: () => new Promise(() => {}), cancel() {} };
const early = await make("fit", { frames: 3, svc: stuck, pt: worldPainter(stuck) });
const late = await make("fit");
const bg = (w) => boxes(w.world).map((b) => { const f = b.querySelector(".wb-scr-02-facade"); return { id: b.attrs["data-project"], bg: f.style.props.background, yard: f.style.props["--wb-yard"], wall: f.style.props["--wb-wall"], kids: f.children.length, floors: b.attrs["data-floors"] }; });
console.log(JSON.stringify({ early: bg(early), late: bg(late), p: early.world.stats().p, yards: Object.fromEntries(early.model.plan.buildings.map((f) => [f.id, early.model.facades[f.id].geo.yard])) }));
""")
    assert out["early"] and all(b["kids"] == 0 and b["bg"].startswith("linear-gradient(") and b["bg"].count("var(") == 2 and b["bg"].startswith("linear-gradient(rgb(") for b in out["early"]), "before the picture: the gradient of two stops, the yard's grass colour over the wall"
    assert all(b["bg"].endswith("var(--wb-wall) 0)") and "0 var(--wb-yard)" in b["bg"] for b in out["early"])
    assert len(out["early"]) >= 2 and [float(b["yard"][:-2]) for b in out["early"]] == [out["yards"][b["id"]] * out["p"] for b in out["early"]], "the yard's rows are in the custom property, in container px"
    assert out["late"] and all(b["kids"] == 1 and b["bg"] == "" for b in out["late"]), "after the picture is attached the background is cleared"


@needs_node
def test_at_the_city_level_a_point_in_the_yard_rows_does_not_pick_the_building_and_one_in_its_box_does(tmp_path):
    """CL3, 8.2: the pick is the building's box without its yard rows at the city level."""
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("fit");
const cam = world.control.camera;
const res = [];
for (const f of model.plan.buildings) {
  const data = model.facades[f.id], yard = data.geo.yard;
  const at = (dx, dy) => { const s = cam.worldToScreen(f.x + dx, f.y + dy); return world.pick(world.el, { x: s.x, y: s.y }); };
  res.push({ id: f.id, floors: data.floors, yard, inYard: yard > 0 ? at(f.w / 2, yard / 2) : "none", justAbove: yard > 0 ? at(f.w / 2, yard - 2) : "none", inBox: at(f.w / 2, yard + 6), bottom: at(f.w / 2, f.h - 6) });
}
console.log(JSON.stringify({ a: world.stats().a, res }));
""")
    assert out["a"] == 0, "the city level: no interior fades in"
    assert out["res"]
    for r in out["res"]:
        assert r["inBox"] == {"type": "building", "id": r["id"]} and r["bottom"] == {"type": "building", "id": r["id"]}, "a point in the box picks the building"
        if r["yard"] > 0:
            assert r["inYard"] is None and r["justAbove"] is None, f"{r['id']}: a point in the yard rows picks nothing"


@needs_node
def test_a_label_stands_over_the_buildings_box_not_over_its_yard_and_a_building_without_facade_data_keeps_its_footprint(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
import { buildingBox } from "@JS@/office/city/sizes.js";
const entries = Array.from({ length: 3 }, (_, i) => ({ id: `project-${i}`, name: `Project ${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {});
const plan = planOf(list);
const base = worldView("fit", "phone").model;
const facades = facadesOf(plan, list);
const bare = plan.buildings[1].id;
const model = { ...base, projects: list, plan, facades: { ...facades, [bare]: undefined }, interiors: {} };
const w = createWorld({ layout: "phone", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: null, measure: measureOf("phone") });
w.set(model);
await run(20, 16, 3);
const cam = w.control.camera, z = cam.zoom;
const rows = all(w.el, ".wb-blk-wp-blabel").filter((n) => !n.attrs.class.includes("is-below")).map((n) => {
  const f = plan.buildings.find((q) => q.id === n.attrs["data-project"]);
  const box = f.id === bare ? f : buildingBox(f, facades[f.id].floors);
  return { id: f.id, y: Number(n.style.props["--wb-y"].replace("px", "")), want: (box.y - cam.y) * z + cam.viewH / 2, yard: f.id === bare ? 0 : facades[f.id].geo.yard * z };
});
console.log(JSON.stringify({ rows, bare }));
""")
    assert out["rows"], "some label stands above its building"
    for r in out["rows"]:
        assert abs(r["y"] - r["want"]) <= 1 or r["y"] == 0 or r["want"] < 0 or r["want"] > 700, f"a label's foot is the top of its building's box (the yard rows are left out): {r}"
    assert any(r["yard"] > 0 for r in out["rows"]), "a building with yard rows is among them"


def test_no_focus_or_search_can_scroll_the_worlds_box():
    """The camera alone moves the world (W2-144): a box with hidden overflow is still scrolled by the browser to bring a focused element into view; a clipped one is no scroll container."""
    for selector in (".wb-scr-02-city", ".wb-scr-02-world", ".wb-scr-03-world"):
        line = next(x for x in SCREENS_CSS.splitlines() if x.startswith(selector + " {"))
        assert re.findall(r"overflow:\s*([a-z]+)", line) == ["hidden", "clip"], f"{selector}: clip where it is known, hidden before it: {line}"
    card = next(x for x in SCREENS_CSS.splitlines() if x.startswith(".wb-scr-02-twin > * {"))
    assert "max-height: 100%" in card and "overflow-y: auto" in card, f"and the world's list scrolls in its own card, so that every row can be reached: {card}"


@needs_node
def test_the_focus_the_owls_wing_loses_goes_to_the_interior_without_scrolling(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("s3-c-world");
const int = ints(world)[0];
const id = int.parentElement.attrs["data-project"];
const entry = model.interiors[id];
let at = 0;
/* the Reception with `n` decisions waiting: its owl raises a wing, a button, while there is one */
const waiting = async (n) => {
  const figures = (entry.world.figures || []).map((f) => (f.id === "planning" ? { ...f, decisions: n } : f));
  world.set({ ...model, interiors: { ...model.interiors, [id]: { key: `${entry.key}+${++at}`, world: { ...entry.world, figures } } } });
  await run(20, 16, 4);
};
await waiting(1);
const wing = int.querySelector(".wb-blk-wp-owl-wing");
const asked = [];
const plain = int.focus.bind(int);
int.focus = (opts) => { asked.push(opts || null); plain(); };
if (wing) wing.focus();
await waiting(0);
console.log(JSON.stringify({ had: Boolean(wing), gone: !int.querySelector(".wb-blk-wp-owl-wing"), asked }));
""")
    assert out["had"] and out["gone"], out
    assert out["asked"] == [{"preventScroll": True}], out


# --- where a building's name stands (W2-146) --------------------------------------------------------------------------------------------------------------------
NAMES = r"""
import { buildingBox } from "@JS@/office/city/sizes.js";
const H = 30;
/** the camera put so that a point of the world stands at a point of the screen, at a level, with margins of the panels; then the frames that draw it */
const place = async (w, { zoom, wx, wy, sx, sy, insets = null }) => {
  const c = w.control.camera;
  // new margins frame the home target again: the move is let end before the camera is put
  if (insets) { w.setMeasure(() => ({ w: c.viewW, h: c.viewH, insets: { ...insets } })); await run(60, 16, 1); }
  c.zoom = zoom; c.x = wx - (sx - c.viewW / 2) / zoom; c.y = wy - (sy - c.viewH / 2) / zoom;
  w.reframe();
  await run(20, 16, 2);
};
/** each name the page shows, as its box on the screen, and its building's picture there: the box in the city mode, the whole footprint inside */
const rows = (w, model) => {
  const c = w.control.camera, z = c.zoom;
  return all(w.el, ".wb-scr-02-blabel").filter((n) => n.style.props["visibility"] !== "hidden").map((n) => {
    const f = model.plan.buildings.find((q) => q.id === n.attrs["data-project"]), below = n.attrs.class.includes("is-below");
    const width = parseFloat(n.style.props["max-width"]), x = parseFloat(n.style.props["--wb-x"]) - width / 2, foot = parseFloat(n.style.props["--wb-y"]);
    const picture = w.stats().mode === "city" ? buildingBox(f, model.facades[f.id].floors) : f;
    return { id: f.id, below, x, y: below ? foot : foot - H, w: width, h: H, top: (picture.y - c.y) * z + c.viewH / 2, bottom: (picture.y + picture.h - c.y) * z + c.viewH / 2,
      left: (picture.x - c.x) * z + c.viewW / 2, right: (picture.x + picture.w - c.x) * z + c.viewW / 2 };
  });
};
/** the view less what the panels cover, with the gap the margins hold given back above and below, and the edge kept at the sides */
const free = (w) => { const c = w.control.camera, i = c.insets; return { x0: i.left + 6, x1: c.viewW - i.right - 6, y0: Math.max(0, i.top - 8), y1: Math.min(c.viewH, c.viewH - i.bottom + 8) }; };
"""


@needs_node
def test_a_name_whose_place_is_under_the_view_is_hidden_and_never_pushed_over_its_building(tmp_path):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { given: null });
const c = world.control.camera, f = model.plan.buildings[0];
await place(world, { zoom: 3, wx: f.x + f.w / 2, wy: f.y + f.h, sx: c.viewW / 2, sy: c.viewH + 100 });
const top = (f.y - c.y) * c.zoom + c.viewH / 2;
console.log(JSON.stringify({ top, mode: world.stats().mode, shown: rows(world, model).map((r) => r.id), id: f.id }));
""")
    assert out["mode"] == "interior" and out["top"] < 0, f"the building fills the view from above to below: {out}"
    assert out["id"] not in out["shown"], "no name at the bottom edge, over its own rooms"


@needs_node
def test_in_the_city_a_name_with_no_room_over_the_roof_under_the_top_bar_goes_below_and_with_none_there_either_is_hidden(tmp_path):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { given: null });
const c = world.control.camera, f = model.plan.buildings[0], b = buildingBox(f, model.facades[f.id].floors);
const insets = { top: 80, right: 0, bottom: 60, left: 0 };
const mine = () => rows(world, model).filter((r) => r.id === f.id)[0] || null;
await place(world, { zoom: 0.5, wx: b.x + b.w / 2, wy: b.y, sx: c.viewW / 2, sy: 100, insets });
// the camera's reach may hold the building lower than asked: the bar's edge goes to 10 px over its top, wherever that is
insets.top = Math.round((b.y - c.y) * c.zoom + c.viewH / 2) - 10;
await place(world, { zoom: 0.5, wx: b.x + b.w / 2, wy: b.y, sx: c.viewW / 2, sy: 100, insets });
const under = { mode: world.stats().mode, name: mine() };
const foot = (b.y + b.h - c.y) * c.zoom + c.viewH / 2;
await place(world, { zoom: 0.5, wx: b.x + b.w / 2, wy: b.y, sx: c.viewW / 2, sy: 100, insets: { ...insets, bottom: c.viewH - foot - 10 } });
console.log(JSON.stringify({ under, none: mine() }));
""")
    assert out["under"]["mode"] == "city" and out["under"]["name"] and out["under"]["name"]["below"], out
    assert out["under"]["name"]["y"] >= out["under"]["name"]["bottom"] + 7, "8 px under the foot"
    assert out["none"] is None, "no good place: hidden"


@needs_node
def test_inside_a_name_with_no_room_below_stands_over_the_whole_footprint_and_not_over_the_back_yard(tmp_path):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { given: null });
const c = world.control.camera, f = model.plan.buildings[0];
const zoom = 1, top = 250, bottom = c.viewH - (top + f.h * zoom) - 10;
await place(world, { zoom, wx: f.x + f.w / 2, wy: f.y, sx: c.viewW / 2, sy: top, insets: { top: 80, right: 0, bottom, left: 0 } });
console.log(JSON.stringify({ mode: world.stats().mode, bottom, name: rows(world, model).filter((r) => r.id === f.id)[0] || null, yard: model.facades[f.id].geo.yard }));
""")
    assert out["mode"] == "interior" and out["bottom"] > 0 and out["yard"] > 0, out
    assert out["name"] and not out["name"]["below"], out
    assert out["name"]["y"] + out["name"]["h"] <= out["name"]["top"] + 1, "over the footprint's top, where the rooms start: not over the roof's line"


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
def test_no_shown_name_ever_meets_its_own_building_or_leaves_the_free_area(tmp_path, layout):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { layout: "LAYOUT", given: null });
const c = world.control.camera, f = model.plan.buildings[0];
const bad = []; let shown = 0, hidden = 0;
for (const zoom of c.levels()) for (const fx of [0.05, 0.5, 0.95]) for (const fy of [-0.3, 0, 0.3, 0.6, 1, 1.3]) {
  await place(world, { zoom, wx: f.x + f.w / 2, wy: f.y + f.h * fy, sx: c.viewW * fx, sy: c.viewH / 2 });
  const a = free(world), got = rows(world, model);
  if (got.some((r) => r.id === f.id)) shown += 1; else hidden += 1;
  for (const r of got) {
    const own = r.x < r.right && r.left < r.x + r.w && r.y < r.bottom - 1 && r.top + 1 < r.y + r.h;
    const out = r.x < a.x0 - 1 || r.x + r.w > a.x1 + 1 || r.y < a.y0 - 1 || r.y + r.h > a.y1 + 1;
    if (own || out) bad.push({ zoom, fx, fy, own, out, r, a });
  }
}
console.log(JSON.stringify({ bad: bad.slice(0, 4), n: bad.length, shown, hidden }));
""".replace("LAYOUT", layout))
    assert out["n"] == 0, out["bad"]
    assert out["shown"] and out["hidden"], out


@needs_node
def test_a_name_with_no_place_at_its_width_takes_one_at_the_narrowest_width_before_it_is_hidden(tmp_path):
    """CC: neighbours stand 384 world px apart. A building cut by the left of the free area has its name kept inside that area, so at its whole width the name reaches over the
    neighbour; at 72 px it does not, and it stands there, over no other building, before it is given up."""
    out = node(tmp_path, RIG + NAMES + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const list = cityProjects(["Atlas documents", "Northwind site", "Atlas handbook"].map((name, i) => ({ id: `p${i}`, name, config: { accepted: true } })), {});
const plan = planOf(list);
const { world, model } = await make("s2-c-overview", { layout: "phone", given: null, prep: (m) => ({ ...m, projects: list, plan, facades: facadesOf(plan, list), interiors: {} }) });
Object.assign(model, { projects: list, plan, facades: facadesOf(plan, list) });
const c = world.control.camera, a = free(world);
// the first pair of the list that stands side by side: the west one is the earlier, so its name is chosen first
const [f, g] = plan.buildings.flatMap((p) => plan.buildings.filter((q) => q.y === p.y && q.x > p.x).map((q) => [p, q]))[0];
// the west one is low and its neighbour tall, so that the neighbour stands beside the west one's roof, where its name is
for (const q of list) q.floors = q.id === g.id ? 4 : 1;
{ const facades = facadesOf(plan, list); Object.assign(model, { facades }); world.set({ ...model }); await run(20, 16, 2); }
// 24 px of the first building stand in the free area (its neighbour starts 96 px further on), and the panels leave no room for a name under its foot
const foot = c.viewH / 2 + f.h / 8;
await place(world, { zoom: 0.25, wx: f.x + f.w, wy: f.y + f.h / 2, sx: a.x0 + 24, sy: c.viewH / 2, insets: { top: a.y0 + 8, right: 0, left: 0, bottom: c.viewH - foot - 24 } });
const got = rows(world, model), mine = got.find((r) => r.id === f.id) || null;
const walls = model.plan.buildings.filter((q) => q.id !== f.id).map((q) => { const b = buildingBox(q, model.facades[q.id].floors), z = c.zoom; return { x: (b.x - c.x) * z + c.viewW / 2, y: (b.y - c.y) * z + c.viewH / 2, w: b.w * z, h: b.h * z }; });
const meets = (p, q) => p.x < q.x + q.w && q.x < p.x + p.w && p.y < q.y + q.h && q.y < p.y + p.h;
// a short drag: the pointer's event places the name before any frame, at the width it was chosen with
const label = () => { const n = all(world.el, ".wb-scr-02-blabel").find((q) => q.attrs["data-project"] === f.id); return { x: parseFloat(n.style.props["--wb-x"]), max: parseFloat(n.style.props["max-width"]), shown: n.style.props["visibility"] !== "hidden" }; };
const before = label();
world.control.interact(); world.control.input.panBy(0, 2);
const dragged = label();
console.log(JSON.stringify({ gap: g.x - f.x - f.w, row: g.y - f.y, a: free(world), mine, over: mine ? walls.filter((w) => meets(mine, w)).length : null, before, dragged }));
""")
    assert (out["gap"], out["row"]) == (384, 0), f"the second building is the first one's neighbour: {out}"
    name, a = out["mine"], out["a"]
    assert name and name["w"] == 72, f"the name stands, at the narrowest width: {out}"
    assert out["over"] == 0 and name["x"] >= a["x0"] - 1 and name["x"] + name["w"] <= a["x1"] + 1, f"over no other building and inside the free area: {out}"
    assert out["dragged"] == out["before"], f"in a drag it keeps its narrowest width and its place beside the edge: {out}"


@needs_node
def test_in_a_drag_that_takes_a_names_place_out_of_the_free_area_the_name_goes_in_the_pointers_event(tmp_path):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { given: null });
const c = world.control.camera, f = model.plan.buildings[0];
await place(world, { zoom: 3, wx: f.x + f.w / 2, wy: f.y + f.h, sx: c.viewW / 2, sy: 500, insets: { top: 80, right: 0, bottom: 60, left: 0 } });
const mine = () => all(world.el, ".wb-scr-02-blabel").filter((n) => n.attrs["data-project"] === f.id).map((n) => n.style.props["visibility"] !== "hidden")[0] || false;
const before = mine();
world.control.interact(); world.control.input.panBy(0, 400);
const inTheEvent = mine();
await run(1, 16, 0);
const drawn = mine();
world.control.input.panBy(0, -400);
await run(2, 16, 1);
console.log(JSON.stringify({ before, inTheEvent, drawn, back: mine() }));
""")
    assert out == {"before": True, "inTheEvent": False, "drawn": False, "back": True}, out


# --- choosing a project frames it, whatever the wheel does in its flight (W2-147) -------------------------------------------------------------------------------
@needs_node
@pytest.mark.parametrize("wait, dy", [(80, 120), (350, 120), (80, -120), (350, -120)])
def test_a_wheel_step_in_a_flight_to_a_building_goes_on_to_the_flights_end(tmp_path, wait, dy):
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
const [a, f] = model.plan.buildings;
const wheel = (deltaY) => fire(world.el, "wheel", { clientX: 100, clientY: 100, deltaY, deltaMode: 0, ctrlKey: false });
world.flyTo({ kind: "building", id: f.id }); await still();
const landed = c.zoom;
/* the point of the world the flight ends with in the middle of the free area: a building's frame counts the strip under it, so it is not the box's own middle */
const i = c.insets, end = { x: c.x + (i.left - i.right) / 2 / landed, y: c.y + (i.top - i.bottom) / 2 / landed };
const centred = () => { const v = c.centerFor(end.x, end.y, c.zoom), want = c.clampedAt(v.x, v.y, c.zoom); return Math.hypot(c.x - want.x, c.y - want.y) * c.zoom; };
const rows = [];
/* one notch, and two in a burst */
for (const times of [1, 2]) {
  world.flyTo({ kind: "building", id: a.id }, { animate: false }); await still(); route = f.id;
  world.flyTo({ kind: "building", id: f.id }); await run(1, WAIT, 2);
  for (let i = 0; i < times; i++) { if (i) await run(1, 30, 2); wheel(DY); }
  await still();
  const levels = c.levels(), want = levels[Math.max(0, Math.min(levels.length - 1, levels.indexOf(landed) - Math.sign(DY) * times))];
  rows.push({ times, z: c.zoom, want, off: centred(), route, focus: world.focus() });
}
console.log(JSON.stringify({ id: f.id, landed, rows }));
""".replace("WAIT", str(wait)).replace("DY", str(dy)))
    for r in out["rows"]:
        assert r["z"] == r["want"] and r["off"] <= 1, f"that many levels from the flight's end, on the place it ends at: {r}"
        assert r["route"] == r["focus"] == (out["id"] if r["z"] >= out["landed"] else None), f"and the route is what is shown: {r}"


@needs_node
def test_a_pinch_in_a_flight_takes_the_camera_and_the_route_then_says_what_is_shown(tmp_path):
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
const f = model.plan.buildings[1];
route = f.id; world.flyTo({ kind: "building", id: f.id }); await run(1, 120, 2);
const finger = (type, pointerId, clientX) => fire(world.el, type, { pointerId, clientX, clientY: 400, pointerType: "touch" });
finger("pointerdown", 1, 500); finger("pointerdown", 2, 900);
for (let x = 1; x <= 6; x++) { finger("pointermove", 1, 500 + x * 25); finger("pointermove", 2, 900 - x * 25); await run(1, 16, 1); }
finger("pointerup", 1, 650); finger("pointerup", 2, 750);
await still();
console.log(JSON.stringify({ z: c.zoom, route, focus: world.focus() }));
""")
    assert out["z"] < 1 and out["route"] == out["focus"] is None, out


@needs_node
def test_a_trackpad_gesture_begun_in_a_flight_keeps_its_end_when_the_flight_lands_first(tmp_path):
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
const [a, f] = model.plan.buildings;
/* small deltas: 40 px are one step, reached after the flight has landed */
const swipe = async (dy, events) => { for (let k = 0; k < events; k++) { fire(world.el, "wheel", { clientX: 100, clientY: 100, deltaY: dy, deltaMode: 0, ctrlKey: false }); await run(1, 100, 2); } };
world.flyTo({ kind: "building", id: f.id }); await still();
const landed = c.zoom;
const i = c.insets, end = { x: c.x + (i.left - i.right) / 2 / landed, y: c.y + (i.top - i.bottom) / 2 / landed };
const centred = () => { const v = c.centerFor(end.x, end.y, c.zoom), want = c.clampedAt(v.x, v.y, c.zoom); return Math.hypot(c.x - want.x, c.y - want.y) * c.zoom; };
world.flyTo({ kind: "building", id: a.id }, { animate: false }); await still(); route = f.id;
world.flyTo({ kind: "building", id: f.id }); await run(1, 80, 2);
await swipe(9, 10); await still();
const first = { z: c.zoom, off: centred() };
/* a gesture of its own, long after, zooms about the pointer again */
await run(1, 1000, 2);
const before = centred();
fire(world.el, "wheel", { clientX: 100, clientY: 100, deltaY: -120, deltaMode: 0, ctrlKey: false }); await still();
console.log(JSON.stringify({ landed, levels: c.levels(), first, before, later: { z: c.zoom, off: centred() } }));
""")
    one_out = out["levels"][out["levels"].index(out["landed"]) - 1]
    assert out["first"]["z"] == one_out and out["first"]["off"] <= 1, f"the gesture's step is taken on the flight's end: {out}"
    assert out["later"]["off"] > 1, f"the next gesture zooms about the pointer: {out}"


# --- the twin list, a plan that changes and what else takes the camera in a gesture (review 1) ----------------------------------------------------------------
@needs_node
def test_the_twin_list_holds_what_the_interior_holds_from_its_first_showing_and_after_every_change_and_is_not_drawn_by_the_frames(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("s3-c-world", { prep: (m) => ({ ...m, interiors: {} }) });
const id = Object.keys(worldView("s3-c-world", "desk", null, 3, null).model.interiors)[0];
world.setFocus(id);
const full = worldView("s3-c-world", "desk", null, 3, null).model;
let drawn = 0;
const set = world.twin.set.bind(world.twin);
world.twin.set = (m) => { drawn += 1; set(m); };
const names = () => all(world.twinPlace, "button").map((b) => b.textContent);
const want = () => world.interiorOf(id).twinEntries().length;
world.set(full);
for (let i = 0; i < 60 && !world.interiorOf(id); i++) await run(1, 16, 8);
await run(10, 16, 4);
const first = { rows: names().length, want: want() };
const before = drawn;
await run(60, 16, 1);
const frames = drawn - before;
/* a figure's state changes, as an answer that changed */
const entry = full.interiors[id];
const row = all(world.twinPlace, "button").find((b) => b.textContent.startsWith("Reception"));
if (row) row.focus();
const world2 = { ...entry.world, figures: entry.world.figures.map((f) => ({ ...f, state: "working" })) };
world.set({ ...full, interiors: { ...full.interiors, [id]: { ...entry, key: `${entry.key}+working`, world: world2 } } });
await run(3, 16, 4);
console.log(JSON.stringify({ first, frames, working: names().filter((n) => n.includes("working")).length, kept: document.activeElement === row && all(world.twinPlace, "button").includes(row) }));
""")
    assert out["first"]["rows"] >= out["first"]["want"] > 1, f"the interior's entries are in the list from the first showing: {out}"
    assert out["frames"] == 0, f"the frames do not draw the list: {out}"
    assert out["working"] >= 1 and out["kept"], f"a change is in the list, and the focus stays on its row: {out}"


@needs_node
@pytest.mark.parametrize("change", ["removed", "added", "columns"])
def test_a_plan_that_changes_places_every_mounted_box_and_sizes_every_interior_again_with_no_fade(tmp_path, change):
    """The plans are made as the page makes them (`cityPlan`): a project removed or added before the one the person is inside moves its footprint, and the camera
    moves with it before any frame, so that nothing is seen to move, hide or leave the page."""
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
import { cityPlan } from "@JS@/office/city/plan.js";
import { facadesOf } from "@JS@/app/models/city.js";
const [a, b, f] = model.plan.buildings;
/* two interiors mounted, the last of them shown */
for (const x of [b, f]) { route = x.id; world.flyTo({ kind: "building", id: x.id }); await still(); }
const shape = (p) => ({ id: p.id, ...(p.cols !== undefined ? { cols: p.cols } : {}), ...(p.floors !== undefined ? { floors: p.floors } : {}) });
const planned = (list) => { const plan = cityPlan(list.map(shape)); return { ...model, projects: list, plan, facades: facadesOf(plan, list) }; };
const listed = model.projects;
const first = planned(listed);
world.set(first); await still();
const rows = [];
const read = async (next, what, steady) => {
  const where = (p) => { const q = p.buildings.find((x) => x.id === f.id); return c.worldToScreen(q.x, q.y); };
  const before = where(world.lastPlan || rows.plan || first.plan), zoom = c.zoom;
  world.set(next);
  rows.plan = next.plan;
  let faded = 0, hidden = 0, gone = 0, moved = 0, zoomed = 0;
  for (let i = 0; i < 40; i++) {
    if (i) await run(1, 16, 2);
    const int = world.interiorOf(f.id) && world.interiorOf(f.id).el;
    const box = boxes(world).find((n) => n.attrs["data-project"] === f.id);
    if (!int || !box || !box.querySelector(".wb-scr-02-int")) { gone += 1; continue; }
    if (int.hidden) hidden += 1; else if (Number(int.style.props["--wb-int-a"]) !== 1) faded += 1;
    const at = where(next.plan);
    if (steady && Math.hypot(at.x - before.x, at.y - before.y) > 1) moved += 1;
    if (Math.abs(c.zoom - zoom) > 0.001) zoomed += 1;
  }
  await still();
  const p = stats(world).p, off = [];
  for (const q of next.plan.buildings) {
    const box = boxes(world).find((n) => n.attrs["data-project"] === q.id);
    /* a building far from the view waits unplaced for its turn (the fake document keeps its box in the page) */
    if (!box || (q.id !== f.id && !box.getAttribute("data-placed"))) continue;
    const px = (k) => Number((box.style.props[k] || "0px").replace("px", ""));
    if (px("left") !== q.x * p || px("top") !== q.y * p || px("width") !== q.w * p) off.push([q.id, "box", px("left"), q.x * p, px("top"), q.y * p, px("width"), q.w * p]);
    if (world.interiorOf(q.id) && box.querySelector(".wb-scr-02-int") && px("--wb-int-w") !== q.w * Math.max(p, 0.5)) off.push([q.id, "int", px("--wb-int-w"), q.w]);
  }
  const was = first.plan.buildings.find((x) => x.id === f.id), now = next.plan.buildings.find((x) => x.id === f.id);
  rows.push({ what, faded, hidden, gone, moved, zoomed, off, shifted: Math.hypot(now.x - was.x, now.y - was.y) });
};
if ("CHANGE" === "removed") {
  await read(planned(listed.filter((p) => p.id !== a.id)), "removed", true);
} else if ("CHANGE" === "added") {
  await read(planned([{ ...listed.find((p) => p.id === a.id), id: "000000000001", name: "New" }, ...listed]), "added", true);
} else {
  const wide = (more) => planned(listed.map((p) => (p.id === f.id ? { ...p, cols: (p.cols || 4) + more } : p)));
  await read(wide(3), "wider", false);
  await read(wide(0), "narrower", false);
}
console.log(JSON.stringify([...rows]));
""".replace("CHANGE", change))
    for r in out:
        assert r["off"] == [] and not (r["faded"] or r["hidden"] or r["gone"] or r["moved"] or r["zoomed"]), r
    assert change == "columns" or out[0]["shifted"] > 100, f"the footprint the person is inside moves, or nothing is tested: {out}"


@needs_node
@pytest.mark.parametrize("act, dy", [("0", 9), ("city", 9), ("pan", -9), ("drag", -9)])
def test_what_the_person_asks_in_the_middle_of_a_wheel_gesture_begun_in_a_flight_takes_the_camera(tmp_path, act, dy):
    """The gesture's steps keep the flight's end (W2-147) only while nothing else was asked: the whole city, a pan by keys or a drag ends that, with no pause in the gesture."""
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
const [a, f] = model.plan.buildings;
const small = async (events) => { for (let k = 0; k < events; k++) { fire(world.el, "wheel", { clientX: 100, clientY: 100, deltaY: DY, deltaMode: 0, ctrlKey: false }); await run(1, 50, 2); } };
const finger = (type, clientX) => fire(world.el, type, { clientX, clientY: 400 });
const press = { "0": () => world.keyPress({ key: "0", preventDefault() {} }, null), city: () => world.flyTo({ kind: "city" }), pan: () => world.keyPress({ key: "ArrowLeft", preventDefault() {} }, null),
  drag: () => { finger("pointerdown", 500); finger("pointermove", 800); finger("pointerup", 800); } };
world.flyTo({ kind: "building", id: a.id }, { animate: false }); await still(); route = f.id;
world.flyTo({ kind: "building", id: f.id }); await run(1, 80, 2);
const i = c.insets, end = { x: c.anim.tx + (i.left - i.right) / 2 / c.anim.tz, y: c.anim.ty + (i.top - i.bottom) / 2 / c.anim.tz };
await small(2);
press["ACT"]();
/* the gesture goes on, for longer than the move the press started */
await small(24); await still();
const got = { x: c.x, y: c.y, z: c.zoom, route, focus: world.focus() };
const v = c.centerFor(end.x, end.y, c.zoom), at = c.clampedAt(v.x, v.y, c.zoom);
const off = Math.hypot(c.x - at.x, c.y - at.y) * c.zoom;
console.log(JSON.stringify({ ...got, off, lowest: c.levels()[0] }));
""".replace("ACT", act).replace("DY", str(dy)))
    if dy > 0:
        assert out["z"] == out["lowest"] and out["focus"] is None and out["off"] > 20, f"the whole city, as asked, with no step back to the flight's end: {out}"
        assert act == "city" or out["route"] is None, f"and the route says so (the city's own route told nobody): {out}"
    else:
        assert out["off"] > 20, f"the steps are about the pointer from where the person left the camera, not back on the flight's end: {out}"


@needs_node
def test_an_interior_let_go_and_made_again_fades_in_again(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf, interiorOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 8 }, (_, i) => `p${i}`);
const entries = ids.map((id) => ({ id, name: id, config: { accepted: true } }));
const reads = Object.fromEntries(ids.map((id) => [id, { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }] } }]));
const list = cityProjects(entries, reads);
const plan = planOf(list);
const interiors = Object.fromEntries(entries.map((e) => [e.id, { ...interiorOf({ entry: e, reads: reads[e.id], setting: "important", daylight: "day" }), ahead: false }]));
const model = { ...worldView("s3-c-world", "desk", null, 3, null).model, projects: list, plan, facades: facadesOf(plan, list), interiors };
const world = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: null, measure: measureOf("desk") });
world.set(model);
const go = async (id) => { world.flyTo({ kind: "building", id }, { animate: false }); await run(30, 16, 4); };
for (const id of ids.slice(0, 6)) await go(id);
const gone = !world.interiorOf("p0");
world.flyTo({ kind: "building", id: "p0" }, { animate: false });
for (let i = 0; i < 60 && !world.interiorOf("p0"); i++) await run(1, 1, 8);
await run(1, 40, 2);
const early = Number(world.interiorOf("p0").el.style.props["--wb-int-a"]);
await run(1, 200, 2);
console.log(JSON.stringify({ gone, early, late: Number(world.interiorOf("p0").el.style.props["--wb-int-a"]) }));
""")
    assert out["gone"], f"past the three kept asleep the interior is let go: {out}"
    assert out["early"] < 0.7 and out["late"] == 1, f"made again, it comes in from the outside: {out}"


@needs_node
def test_a_name_hidden_by_a_drag_shows_again_when_its_place_is_back_before_the_next_frame(tmp_path):
    out = node(tmp_path, RIG + NAMES + r"""
const { world, model } = await make("s3-c-world", { given: null });
const c = world.control.camera, f = model.plan.buildings[0];
await place(world, { zoom: 3, wx: f.x + f.w / 2, wy: f.y + f.h, sx: c.viewW / 2, sy: 500, insets: { top: 80, right: 0, bottom: 60, left: 0 } });
const mine = () => all(world.el, ".wb-scr-02-blabel").filter((n) => n.attrs["data-project"] === f.id).map((n) => n.style.props["visibility"] !== "hidden")[0] || false;
const at = c.y;
world.control.interact(); world.control.input.panBy(0, 400);
const hidden = mine();
/* the camera is back where it was before any frame drew the name's going */
c.y = at; world.reframe();
await run(2, 16, 2);
console.log(JSON.stringify({ hidden, back: mine() }));
""")
    assert out == {"hidden": False, "back": True}, out


# --- CITY-LOOK CL-P1: the tile system (Z3 to Z7, Z10, Z11) and the CSS of the fade (Z9) -------------------------------------------------------------------------
SPY = r"""
// canvases with a context that records, and a paint service whose jobs and cancels are logged
globalThis.ImageData = class { constructor(data, w, h) { this.data = data; this.width = w; this.height = h; } };
const makeEl = document.createElement;
const made = [];
document.createElement = (tag) => {
  const n = makeEl(tag);
  if (tag === "canvas") {
    n.kinds = []; n.log = []; made.push(n);
    n.getContext = (kind) => { n.kinds.push(kind); const base = { canvas: n, imageSmoothingEnabled: false, imageSmoothingQuality: "low", drawImage: (...a) => n.log.push(["draw", a.length]), putImageData: () => n.log.push(["put"]) };
      return (n.ctx = new Proxy(base, { get: (o, k) => (k in o ? o[k] : () => ({ addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } })); };
  }
  return n;
};
function spy() {
  const real = createPaintService({ worker: false });
  const log = { jobs: [], cancels: [], stall: false, hold: Infinity, held: [] };
  let n = 0;
  const svc = {
    get busy() { return real.busy || log.held.some((e) => !e.started && !e.cancelled); }, tick: () => real.tick(),
    cancel: (id) => {
      const e = log.held.find((x) => x.id === id);
      if (e && !e.started) { if (e.cancelled) return false; e.cancelled = true; log.cancels.push(id); e.res(null); return true; }
      log.cancels.push(id);
      return e && e.rid ? real.cancel(e.rid) : false;
    },
    paint: (job, pr) => {
      const id = ++n;
      let res; let rej;
      const p = new Promise((a, b) => { res = a; rej = b; });
      p.id = id;
      const e = { id, res, rej, started: false, cancelled: false, rid: 0 };
      e.start = () => { e.started = true; const r = real.paint(job, pr); e.rid = r.id; r.then(res, rej); };
      log.held.push(e);
      log.jobs.push({ id, kind: job.kind, m: job.m, tx: job.tx, ty: job.ty, pr });
      if (!log.stall && !(pr >= log.hold)) e.start();
      return p;
    },
  };
  log.release = () => { log.stall = false; log.hold = Infinity; for (const e of log.held) if (!e.started && !e.cancelled) e.start(); };
  return { svc, log, painter: worldPainter(svc) };
}
async function build(view, { sp, layout = "desk", zoom = null } = {}) {
  const made_ = worldView(view, layout, null, 3, zoom);
  const world = createWorld({ layout, painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: made_.given, measure: measureOf(layout) });
  world.set(made_.model);
  await run(40, 16, 4);
  return world;
}
"""


@needs_node
def test_a_painter_that_throws_never_aborts_the_frame_and_a_key_that_failed_twice_is_not_asked_again(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
let calls = 0;
const keys = new Map();
const bad = { ...sp.painter, ground: (spec) => { calls += 1; const k = `${spec.tx},${spec.ty},${spec.m}`; keys.set(k, (keys.get(k) || 0) + 1); throw new Error("boom"); } };
const m = worldView("s3-c-world", "desk", null, 3, null);
const world = createWorld({ layout: "desk", painter: bad, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: m.given, measure: measureOf("desk") });
world.set(m.model);
let thrown = null;
try { await run(30, 16, 2); } catch (e) { thrown = String(e); }
const first = calls;
try { await run(30, 16, 2); } catch (e) { thrown = String(e); }
const second = calls;
const asked = [...keys.values()];
world.zoomBy(-1);
try { await run(30, 16, 2); } catch (e) { thrown = String(e); }
console.log(JSON.stringify({ thrown, first, second, maxPerKey: Math.max(0, ...asked), third: calls, frames: world.stats().p, labels: all(world.el, ".wb-blk-wp-blabel").length }));
""")
    assert out["thrown"] is None, "a painter that throws on the spot never aborts the frame"
    assert out["first"] > 0 and out["maxPerKey"] <= 2, "a key is asked twice at the most"
    assert out["second"] == out["first"], "and not again while the plan, the dress and the placed level are the same"
    assert out["third"] > out["second"], "a new placed level asks its keys again"
    assert out["labels"] >= 1, "the rest of the frame (the labels) is drawn"


@needs_node
def test_the_destination_is_asked_first_at_its_own_mip_and_the_jobs_it_left_behind_are_cancelled(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp, layout: "phone", zoom: 1 });
const base = sp.log.jobs.length;
sp.log.stall = true;
world.zoomBy(-1);
await run(1, 16, 0);
const afterFirst = sp.log.jobs.slice(base).filter((j) => j.kind === "ground" || j.kind === "low").map((j) => j.m);
const firstIds = sp.log.jobs.slice(base).map((j) => j.id);
world.zoomBy(-1);
await run(1, 16, 0);
const second = sp.log.jobs.slice(base + firstIds.length).filter((j) => j.kind === "ground" || j.kind === "low").map((j) => j.m);
await run(3, 16, 0);
const cancelledFirst = sp.log.cancels.filter((id) => firstIds.includes(id)).length;
sp.log.release();
await run(80, 16, 3);
const s = world.stats();
console.log(JSON.stringify({ afterFirst, second, cancelledFirst, askedFirst: firstIds.length, unpainted: s.unpainted, uploads: s.uploads, jobs: s.jobs }));
""")
    assert out["afterFirst"] and set(out["afterFirst"]) == {0.5}, "the first frame of a step out asks the destination's tiles at the destination's mip"
    assert out["second"] and set(out["second"]) == {0.25}, "a second step before the first came asks the new destination"
    assert out["cancelledFirst"] >= 1, "the jobs of the destination the camera left are cancelled before they run"
    assert out["unpainted"] == 0 and out["uploads"] == 0 and out["jobs"] == 0, "at rest every tile of the view is painted and nothing is in the air"


@needs_node
def test_a_half_tile_is_made_from_its_four_kept_children_and_not_asked_from_the_worker(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const store = createStore();
const mk = worldView("s3-c-world", "desk", null, 3, null);
const world = createWorld({ layout: "desk", painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: mk.given, measure: measureOf("desk"), store });
world.set(mk.model);
await run(60, 16, 3);
// inside a building the overview's halves are painted ahead (M2): they are let go, so that the way out has them to make
for (let tx = -3; tx < 12; tx++) for (let ty = -3; ty < 12; ty++) store.tiles.delete(sp.painter.keys.tile(mk.model.plan, mk.model.dress, tx, ty, 0.5));
const before = made.length;
const base = sp.log.jobs.length;
world.zoomBy(-1);
await run(60, 16, 3);
const half = sp.log.jobs.slice(base).filter((j) => j.kind === "ground" && j.m === 0.5);
const quarters = made.slice(before).filter((c) => c.log.filter((l) => l[0] === "draw" && l[1] === 9).length === 4);
const smooth = quarters.every((c) => c.ctx.imageSmoothingQuality === "high" && c.ctx.imageSmoothingEnabled === true);
const s = world.stats();
console.log(JSON.stringify({ workerHalves: half.length, composed: quarters.length, smooth, tiles: s.tiles, unpainted: s.unpainted, mip: s.mip }));
""")
    assert out["mip"] == 0.5 and out["unpainted"] == 0
    assert out["composed"] >= 1, "a 1/2 tile whose four 1:1 children are kept is made by four drawImage calls into one canvas"
    assert out["smooth"], "with high quality smoothing, as Z6 says"


@needs_node
def test_canvases_keep_their_context_kind_a_warm_pool_asks_for_no_context_and_dispose_frees_the_pool(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp });
for (let i = 0; i < 3; i++) { world.zoomBy(-1); await run(40, 16, 3); world.zoomBy(1); await run(40, 16, 3); }
const kinds = made.map((c) => c.kinds.length);
const contexts = made.reduce((n, c) => n + c.kinds.length, 0);
const mixed = made.filter((c) => new Set(c.kinds).size > 1).length;
const s = world.stats();
world.dispose();
const after = world.stats();
console.log(JSON.stringify({ canvases: made.length, contexts, twice: kinds.filter((k) => k > 1).length, mixed, pool: s.pool, poolMade: s.poolMade, afterPool: after.pool, bytes: s.bytes }));
""")
    assert out["mixed"] == 0 and out["twice"] == 0, "a canvas never changes kind, and a pool entry's context is asked for once: a warm pool makes no getContext call"
    assert out["canvases"] > 0 and out["poolMade"] > 0
    assert out["afterPool"] == 0, "the pool is emptied on dispose"
    assert out["bytes"] <= 96 * 1024 * 1024, "the tiles and the pool stay inside the desk's budget"


@needs_node
def test_the_light_tiles_are_made_only_at_rest(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
RED.v = false;
const sp = spy();
const world = await build("s3-c-night", { sp });
const lights0 = world.stats().lights;
const before = made.filter((c) => c.width === 512 && c.height === 512).length;
world.zoomBy(-1);
for (let i = 0; i < 4; i++) { T += 16; for (const f of q.splice(0)) f(T); }
const moving = { animating: world.control.camera.animating, lights: world.stats().lights };
await run(80, 16, 3);
console.log(JSON.stringify({ lights0, moving, rest: world.stats().lights, restAnimating: world.control.camera.animating }));
""")
    assert out["moving"]["animating"] is True and out["moving"]["lights"] <= out["lights0"], "no light tile is made while the camera moves"
    assert out["restAnimating"] is False and out["rest"] > 0, "they are made at rest"


def test_the_fade_has_registered_properties_and_a_will_change_class_only_while_it_runs():
    css = SCREENS_CSS
    for name in ("--wb-int-a", "--wb-int-s"):
        m = re.search(r"@property " + re.escape(name) + r"\s*\{([^}]*)\}", css)
        assert m and 'syntax: "<number>"' in m.group(1) and "inherits: false" in m.group(1) and "initial-value: 1" in m.group(1), f"{name} is a registered number that does not inherit"
    assert rule(".wb-scr-03-world.is-interior.is-fading") == {"will-change": "opacity"}, "will-change is only on the class that is set while 0 < a r < 1"
    assert not re.search(r"\.wb-scr-02-int\s*\{[^}]*will-change", css), "the interior's own rule has no will-change"
    src = WORLD.read_text(encoding="utf-8")
    assert 'classList.toggle("is-fading"' in src and "TILE_BUDGET" in src and "96 * 1024 * 1024" in src and "48 * 1024 * 1024" in src


@needs_node
def test_the_ring_is_asked_only_after_the_view_has_rested_for_the_settle_time_and_uploads_are_counted(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp });
const base = sp.log.jobs.length;
world.control.input.panBy(-700, -300);
world.control.interact?.();
for (let i = 0; i < 20; i++) { T += 16; for (const f of q.splice(0)) f(T); await new Promise((r) => setTimeout(r, 1)); }
const early = sp.log.jobs.slice(base).filter((j) => j.pr >= 100).length;
const earlyView = sp.log.jobs.slice(base).filter((j) => j.pr < 100).length;
await run(60, 16, 3);
const late = sp.log.jobs.slice(base).filter((j) => j.pr >= 100).length;
const s = world.stats();
console.log(JSON.stringify({ early, earlyView, late, jobs: s.jobs, uploads: s.uploads, unpainted: s.unpainted }));
""")
    assert out["early"] == 0, "no ring is asked while the view moves, nor in the first SETTLE_MS of rest"
    assert out["late"] > 0, "the ring one tile out is asked once the camera has rested"
    assert out["jobs"] == 0 and out["uploads"] == 0 and out["unpainted"] == 0


@needs_node
def test_a_pan_then_rest_asks_each_ring_tile_at_most_once_and_stops_asking_even_under_a_tight_budget(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
async function tour(tileBudget) {
  const sp = spy();
  const m = worldView("s3-c-world", "desk", null, 3, null);
  const world = createWorld({ layout: "desk", painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: m.given, measure: measureOf("desk"), ...(tileBudget ? { tileBudget } : {}) });
  world.set(m.model);
  await run(40, 16, 4);
  const base = sp.log.jobs.length;
  world.control.input.panBy(-700, -300);
  world.control.interact?.();
  await run(20, 16, 1);
  await run(150, 16, 2);
  const after = sp.log.jobs.length;
  await run(150, 16, 2);
  const keys = {};
  for (const j of sp.log.jobs.slice(base)) { const k = `${j.kind}|${j.m}|${j.tx},${j.ty}`; keys[k] = (keys[k] || 0) + 1; }
  return { asked: after - base, laterJobs: sp.log.jobs.length - after, most: Math.max(0, ...Object.values(keys)), bytes: world.stats().bytes, unpainted: world.stats().unpainted };
}
// a budget of six tiles' worth is below the view plus its ring: the ring that does not fit must never be asked, painted, evicted and asked again
console.log(JSON.stringify({ tight: await tour(6 * 1024 * 1024), free: await tour(0) }));
""")
    for name in ("tight", "free"):
        assert out[name]["most"] <= 1, f"{name}: a tile is asked at most once after a pan and a rest"
        assert out[name]["laterJobs"] == 0, f"{name}: nothing is asked once the camera has rested and the jobs have come back"
    assert out["tight"]["asked"] <= out["free"]["asked"], "a tight budget asks no more than a free one"


@needs_node
def test_an_asleep_interiors_wrapper_is_out_of_its_box_and_comes_back_when_it_wakes(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp });
const awake = { kept: world.stats().kept, inTree: all(world.el, ".wb-scr-02-int").length };
world.zoomBy(-1); await run(60, 16, 3);
const asleep = { kept: world.stats().kept, inTree: all(world.el, ".wb-scr-02-int").length, mounted: world.stats().mounted };
world.zoomBy(1); await run(80, 16, 3);
const back = { kept: world.stats().kept, inTree: all(world.el, ".wb-scr-02-int").length, mounted: world.stats().mounted };
console.log(JSON.stringify({ awake, asleep, back }));
""")
    assert out["awake"]["inTree"] == out["awake"]["kept"] == 1
    assert out["asleep"]["kept"] >= 1 and out["asleep"]["inTree"] == 0 and out["asleep"]["mounted"] == 0, "an asleep interior keeps its pieces but its wrapper is out of the page"
    assert out["back"]["mounted"] >= 1 and out["back"]["inTree"] >= 1, "it is put back when it wakes"


@needs_node
def test_the_tile_budget_evicts_the_least_recently_used_and_never_the_rest_or_overview_levels_tiles(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
async function tour(tileBudget) {
  const sp = spy();
  const m = worldView("s2-c-overview", "desk", null, 3, null);
  const world = createWorld({ layout: "desk", painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: m.given, measure: measureOf("desk"), ...(tileBudget ? { tileBudget } : {}) });
  world.set(m.model);
  // at rest long enough for the ring to be asked and painted
  const settle = async () => { for (let i = 0; i < 160; i++) { await run(1, 16, 1); const t = world.stats(); if (i > 40 && t.jobs === 0 && t.uploads === 0 && !world.control.camera.animating) return; } };
  await settle();
  const fit = { zoom: world.stats().zoom, rest: world.stats().restKept, kept: world.stats().keptTiles };
  // step in level by level, so that the tiles of the levels between are kept, then jump to the deepest level: the in-between levels' tiles are the least recently used
  for (let i = 0; i < 4; i++) { world.zoomBy(1); await settle(); }
  const before = world.stats().restKept;
  world.zoomBy(10); await settle();
  const deep = { before, zoom: world.stats().zoom, rest: world.stats().restKept, kept: world.stats().keptTiles, bytes: world.stats().bytes };
  const base = sp.log.jobs.length;
  world.fit(); await settle();
  const back = sp.log.jobs.slice(base).filter((j) => j.kind === "ground" || j.kind === "low");
  const s = world.stats();
  return { fit, deep, back: back.length, backAt: s.zoom, unpainted: s.unpainted, bytes: s.bytes };
}
const free = await tour(0);
const tight = await tour(6 * 1024 * 1024);
console.log(JSON.stringify({ free, tight }));
""")
    free, tight = out["free"], out["tight"]
    assert tight["unpainted"] == 0 and tight["fit"]["rest"][1] > 0
    assert tight["deep"]["kept"] < free["deep"]["kept"] and tight["deep"]["bytes"] < free["deep"]["bytes"], "a smaller budget holds fewer bytes: the least recently used tiles went"
    assert tight["deep"]["before"][0] > 0 and tight["deep"]["rest"][0] >= tight["deep"]["before"][0], "after the zoom in to 3 every tile of the rest level, inside its view and ring, that was kept is still kept"
    assert tight["backAt"] == tight["fit"]["zoom"] and tight["back"] == 0, "and the return to the overview asks no ground job"


@needs_node
def test_a_wheel_on_the_city_world_releases_the_camera_and_does_not_throw(tmp_path):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp });
const wheel = world.el.listeners && world.el.listeners.wheel;
let thrown = null;
const z0 = world.stats().zoom;
try {
  for (const fn of (wheel || [])) fn({ target: world.el, clientX: 400, clientY: 300, deltaX: 0, deltaY: 100, deltaMode: 0, ctrlKey: false, preventDefault() {}, stopPropagation() {} });
  await run(40, 16, 3);
} catch (e) { thrown = String(e); }
console.log(JSON.stringify({ thrown, listeners: (wheel || []).length, z0, z1: world.stats().zoom }));
""")
    assert out["thrown"] is None and out["listeners"] >= 1
    assert out["z1"] < out["z0"], "a notch of the wheel steps the zoom out"


@needs_node
def test_a_zoom_in_across_a_level_change_keeps_every_tile_placed_at_the_placed_level_and_the_view_covered(tmp_path):
    out = node(tmp_path, RIG + r"""
// the fake document drops style writes: record them
const create = document.createElement;
document.createElement = (tag) => { const n = create(tag); if (n.style && typeof n.style.setProperty === "function") { n.sp = {}; n.style.setProperty = (k, v) => { n.sp[k] = v; }; } return n; };
const { world } = await make("s2-c-overview");
const px = (el, name) => parseFloat(el.sp[name]);
const frames = [];
let minCover = 1;
let stale = 0;
let levels = new Set();
world.zoomBy(1); world.zoomBy(1);
for (let i = 0; i < 70; i++) {
  T += 16; for (const f of q.splice(0)) f(T); await new Promise((r) => setTimeout(r, 2));
  const s = world.stats();
  const tiles = all(world.el, ".wb-scr-02-tile");
  levels.add(s.p);
  stale += tiles.filter((t) => t.getAttribute("data-p") !== String(s.p)).length;
  // the share of a 24 by 16 grid of the view that a tile holding its picture covers, in world px
  const c = world.control.camera;
  const vw = c.viewW / c.zoom; const vh = c.viewH / c.zoom;
  const boxes = tiles.filter((t) => t.querySelector("canvas")).map((t) => { const p = Number(t.getAttribute("data-p")); return { x: px(t, "left") / p, y: px(t, "top") / p, w: px(t, "width") / p, h: px(t, "height") / p }; });
  let hit = 0; let n = 0;
  for (let gx = 0; gx < 24; gx++) for (let gy = 0; gy < 16; gy++) {
    const x = c.x - vw / 2 + ((gx + 0.5) / 24) * vw; const y = c.y - vh / 2 + ((gy + 0.5) / 16) * vh;
    n += 1; if (boxes.some((b) => x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h)) hit += 1;
  }
  minCover = Math.min(minCover, hit / n);
  frames.push(s.p);
}
console.log(JSON.stringify({ minCover, stale, levels: [...levels].length, last: world.stats().p }));
""")
    assert out["levels"] >= 2, "the placed level changed during the move"
    assert out["stale"] == 0, "every attached tile is placed at the placed level in every frame"
    assert out["minCover"] >= 0.999, "the painted tiles cover the whole view in every frame of the zoom in"


@needs_node
def test_a_pinch_at_three_times_the_density_asks_only_exact_mips(tmp_path):
    """CITY-LOOK Z1: the mip comes from the placed level, a power of two, whatever the live zoom between levels."""
    out = node(tmp_path, RIG + SPY + r"""
DPR.v = 3;
const sp = spy();
const world = await build("s2-c-half", { sp, layout: "phone", zoom: 2 });
const input = world.control.input;
const seen = new Set();
const base = sp.log.jobs.length;
for (let i = 0; i <= 30; i++) {
  const z = 2 * Math.pow(0.125, i / 30);
  input.zoomAt(z, 195, 380, T, false);
  await run(1, 16, 1);
  seen.add(world.stats().mip);
}
await run(40, 16, 2);
const jobs = sp.log.jobs.slice(base).filter((j) => j.kind === "ground" || j.kind === "low").map((j) => j.m);
console.log(JSON.stringify({ seen: [...seen], jobs: [...new Set(jobs)], lowest: world.stats().zoom }));
""")
    allowed = {1, 0.5, 0.25}
    assert set(out["seen"]) <= allowed and set(out["jobs"]) <= allowed, "every mip the pinch uses or asks is 1, 1/2 or 1/4, never 0.4 or 0.9999999"
    assert out["jobs"], "the pinch asked tiles"


@needs_node
def test_a_jump_from_the_overview_to_the_deepest_level_asks_only_the_destination_and_cancels_what_the_move_left(tmp_path):
    """CITY-LOOK Z4: the jobs a move leaves behind are cancelled, and no job is asked for a key outside the destination and what is attached."""
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s2-c-overview", { sp });
sp.log.stall = true;
const base = sp.log.jobs.length;
world.zoomBy(10);
await run(3, 16, 0);
const first = sp.log.jobs.slice(base);
const firstIds = first.map((j) => j.id);
const grounds = first.filter((j) => j.kind === "ground" || j.kind === "low");
world.zoomBy(-10);
await run(3, 16, 0);
const cancelled = firstIds.filter((id) => sp.log.cancels.includes(id)).length;
sp.log.release();
await run(60, 16, 3);
const s = world.stats();
console.log(JSON.stringify({ mips: [...new Set(grounds.map((j) => j.m))], asked: grounds.length, firstIds: firstIds.length, cancelled, jobs: s.jobs, unpainted: s.unpainted }));
""")
    assert out["mips"] == [1], "the first frames of the jump ask the destination's mip only, not the levels between"
    assert 0 < out["asked"] <= 9, "and only the tiles of the destination's view"
    assert out["cancelled"] == out["firstIds"], "every job of the destination the camera left is cancelled before it ran"
    assert out["jobs"] == 0 and out["unpainted"] == 0


@needs_node
def test_with_one_of_four_children_missing_the_half_tile_is_asked_once_and_with_all_four_it_is_not(tmp_path):
    """CITY-LOOK Z6: a 1/2 tile is made from its four kept 1:1 children, and with one child missing the Worker paints that one tile."""
    out = node(tmp_path, RIG + SPY + r"""
const store = createStore();
const sp = spy();
const mk = worldView("s3-c-world", "desk", null, 3, null);
const world = createWorld({ layout: "desk", painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: mk.given, measure: measureOf("desk"), store });
world.set(mk.model);
await run(60, 16, 3);
const key = (x, y, m) => sp.painter.keys.tile(mk.model.plan, mk.model.dress, x, y, m);
// the parents (1/2 tiles) whose four children are all kept
const parents = [];
for (let tx = -3; tx < 12; tx++) for (let ty = -3; ty < 12; ty++) {
  if ([0, 1].every((i) => [0, 1].every((j) => store.tiles.has(key(2 * tx + i, 2 * ty + j, 1))))) parents.push([tx, ty]);
}
const [dead, alive] = parents;
store.tiles.delete(key(2 * dead[0], 2 * dead[1], 1));
// inside a building the overview's halves are painted ahead (M2): both are let go, so that the way out has them to make
for (const p of [dead, alive]) store.tiles.delete(key(p[0], p[1], 0.5));
const base = sp.log.jobs.length;
world.zoomBy(-1);
await run(60, 16, 3);
const halves = sp.log.jobs.slice(base).filter((j) => j.kind === "ground" && j.m === 0.5);
const at = (p) => halves.filter((j) => j.tx === p[0] && j.ty === p[1]).length;
console.log(JSON.stringify({ parents: parents.length, dead: at(dead), alive: at(alive), unpainted: world.stats().unpainted }));
""")
    assert out["parents"] >= 2
    assert out["dead"] == 1, "a 1/2 tile with one child missing is asked from the Worker, once"
    assert out["alive"] == 0, "a 1/2 tile with all four children kept is never asked"
    assert out["unpainted"] == 0


@needs_node
def test_a_warm_pool_makes_no_tile_canvas_and_asks_for_no_context_over_sixty_frames_of_a_zoom(tmp_path):
    """CITY-LOOK Z10: after a first round has filled the pool and the store, the tiles' canvases (512 by 512) are all taken from the pool: none is created, and no context is asked for."""
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s3-c-world", { sp });
for (let i = 0; i < 2; i++) { world.zoomBy(-1); await run(40, 16, 3); world.zoomBy(1); await run(40, 16, 3); }
const tile = (c) => c.width === 512 && c.height === 512;
const before = made.filter(tile).length;
const ctxBefore = made.filter(tile).reduce((n, c) => n + c.kinds.length, 0);
const poolBefore = world.stats().poolMade;
world.zoomBy(-1);
for (let i = 0; i < 60; i++) { await run(1, 16, 1); }
world.zoomBy(1);
await run(60, 16, 1);
const tiles = made.filter(tile);
console.log(JSON.stringify({ made: tiles.length - before, contexts: tiles.reduce((n, c) => n + c.kinds.length, 0) - ctxBefore, poolMade: world.stats().poolMade - poolBefore, mixed: made.filter((c) => new Set(c.kinds).size > 1).length }));
""")
    assert out["made"] == 0 and out["poolMade"] == 0, "a warm pool makes no tile canvas"
    assert out["contexts"] == 0, "and no getContext call on a tile canvas"
    assert out["mixed"] == 0, "no canvas is asked for two kinds"


@needs_node
def test_a_tour_step_on_the_routes_building_finds_its_room_tab_while_the_interior_is_asleep(tmp_path):
    """CITY-LOOK Z11: the interior of the route's project (not the world's focus) is never detached, so the tour's finders (scoped to its building box) find its tabs when the camera is far away."""
    out = node(tmp_path, RIG + r"""
let PID = null;
const inTour = (w) => { const box = all(w.el, ".wb-scr-02-bld").find((b) => b.getAttribute("data-project") === PID); return box ? all(box, "[data-room]").length : -1; };
const { world, model } = await make("s3-c-world", { hooks: { project: () => PID } });
PID = Object.keys(model.interiors)[0];
const awake = { rooms: inTour(world), wrappers: ints(world).length };
world.zoomBy(-1); await run(60, 16, 3);
const far = { rooms: inTour(world), wrappers: ints(world).length, mounted: world.stats().mounted, focus: world.stats().focus };
PID = "nobody";
world.zoomBy(1); await run(60, 16, 3);
world.zoomBy(-1); await run(60, 16, 3);
const other = { wrappers: ints(world).length };
console.log(JSON.stringify({ awake, far, other }));
""")
    assert out["awake"]["rooms"] > 0
    assert out["far"]["mounted"] == 0, "the interior is asleep (its pieces are not shown)"
    assert out["far"]["wrappers"] == 1 and out["far"]["rooms"] > 0, "the route's building keeps its wrapper in the page, so its room tabs are found"
    assert out["other"]["wrappers"] == 0, "an interior that is not the route's is detached while it sleeps"


def test_only_the_interior_rule_reads_the_fade_properties():
    """CITY-LOOK Z9: no rule other than `.wb-scr-03-world.is-interior` reads --wb-int-a and --wb-int-s."""
    readers = [m.group(1).strip() for m in re.finditer(r"([^{}]+)\{[^}]*var\(--wb-int-[as][,)][^}]*\}", SCREENS_CSS)]
    assert readers == [".wb-scr-03-world.is-interior"], readers


@needs_node
def test_a_buildings_frame_is_its_footprint_down_to_the_south_edge_of_its_built_parcel_and_no_decor_crosses_the_model(tmp_path):
    """CL2a: the frame (footprint and yard, 560 px tall for every building) is read from the plan's built parcel, and the world's model, painter jobs and `set()` carry no decor."""
    out = node(tmp_path, r"""
import { cityPlan } from "@JS@/office/city/plan.js";
const plan = cityPlan([3, 4, 5, 8, 9, 13, 14].map((c, i) => ({ id: "p" + i, cols: c, floors: 1 + (i % 4) })));
const frames = plan.buildings.map((f) => { const lot = plan.lots.find((l) => l.kind === "built" && l.project === f.id); return [lot.y + lot.h - f.y, 0, lot.x <= f.x && f.x + f.w <= lot.x + lot.w]; });
console.log(JSON.stringify({ heights: [...new Set(frames.map((f) => f[0]))], inside: frames.every((f) => f[2]) }));
""")
    assert out["heights"] == [560] and out["inside"] is True, "every building's frame is 560 px tall and its parcel holds the footprint"
    text = (INTERFACE / "js" / "screens" / "city_view-world.js").read_text(encoding="utf-8")
    assert 'l.kind === "built" && l.project === f.id' in text and "LOT_PX" not in text
    for path in ("screens/city_view-world.js", "screens/city_view.js", "app/mount/world.js", "app/models/city.js"):
        code = strip_js((INTERFACE / "js" / path).read_text(encoding="utf-8"))
        assert not re.search(r"\bdecor\b|\bcityDecor\b|\bdecorOf\b", code), f"{path} carries no decor"


def _rules_of(css: str) -> list[tuple[list[list[str]], dict]]:
    """The one-line rules of a stylesheet whose selectors are classes only, joined by ` > `: [(selector as a list of compounds, each a list of classes), declarations]."""
    found = []
    for sel_list, body in re.findall(r"(?m)^([^{}@/\n]+?) \{ (.*) \}$", css):
        decls = {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in body.split(";") if d.strip())}
        for sel in sel_list.split(","):
            parts = [p for p in sel.strip().split(" > ")]
            if all(re.fullmatch(r"(\.[\w-]+)+", p) for p in parts):
                found.append(([p[1:].split(".") for p in parts], decls))
    return found


def _paint_key(chain: list[dict], rules) -> list[tuple]:
    """Where an element paints in the stacking context of the camera's layer (CSS 2.1 appendix E, for positioned elements): one (z-index, tree order) for each
    stacking context on its way down, and its own last. An element forms one with a z-index that is not auto, `isolation: isolate`, an opacity under 1, or a
    `scale` or `translate`; a positioned element with z-index auto that forms none lets its descendants take part in the context above it. Every element of the
    chain is positioned (the stylesheet's rules for the city's layers are all absolute)."""
    key = []
    for i, el in enumerate(chain):
        decls = {}
        for compounds, d in rules:
            # match from the element up through its parents, one compound a level (` > ` only)
            if len(compounds) > i + 1:
                continue
            if all(set(compounds[-1 - j]) <= set(chain[i - j]["cls"]) for j in range(len(compounds))):
                decls.update(d)
        z = el["z"] if el["z"] is not None else decls.get("z-index", "auto")
        forms = z != "auto" or decls.get("isolation") == "isolate" or "scale" in decls or "translate" in decls or (re.fullmatch(r"0?\.\d+", decls.get("opacity", "")) is not None)
        if forms or i == len(chain) - 1:
            key.append((0 if z == "auto" else int(z), tuple(el["path"])))
    return key


def _above(a: list[tuple], b: list[tuple]) -> bool:
    """Whether the element of key `a` paints over the element of key `b`: at the first stacking context where their ways part, the higher z-index, then the later in tree order."""
    for x, y in zip(a, b):
        if x[1] == y[1]:
            continue
        return x > y
    return len(a) > len(b)


@needs_node
def test_the_routes_building_shows_its_interior_over_the_ground_at_the_boxs_size_and_level(tmp_path):
    """The building route (#/p/<id>) at rest on the desk: the interior is placed at the box's level, its art is the box's size, and nothing of the ground paints over
    it. The ground's tiles carry a z-index (a painted tile over an unpainted one, finer over coarser, CITY-LOOK Z4); the ground is a stacking context of its own, so
    that z-index never lifts a tile over a building's container (the regression of CL-P1: the lot showed only grass)."""
    out = node(tmp_path, RIG + r"""
let PID = null;
const { world, model } = await make("s3-c-world", { hooks: { project: () => PID } });
PID = Object.keys(model.interiors)[0];
await run(60, 16, 3);
const cam = world.el.children.find((c) => c.attrs.class === "wb-scr-03-cam");
const px = (el, k) => parseFloat(el.style.props[k]);
/** the chain from the camera's layer (excluded) down to an element: its classes, its inline z-index and its tree order (the index of each element in its parent) */
const chainOf = (el) => { const out = []; for (let e = el; e && e !== cam; e = e.parentElement) out.unshift({ cls: String(e.attrs.class || "").split(" ").filter(Boolean), z: e.style.props["z-index"] ?? null, idx: e.parentElement.children.indexOf(e) }); let path = []; return out.map((x) => { path = [...path, x.idx]; return { cls: x.cls, z: x.z, path }; }); };
const box = all(world.el, ".wb-scr-02-bld").find((b) => b.getAttribute("data-project") === PID);
const at = { x: px(box, "left") + px(box, "width") / 2, y: px(box, "top") + px(box, "height") / 2 };
const covers = (el) => px(el, "left") <= at.x && at.x < px(el, "left") + px(el, "width") && px(el, "top") <= at.y && at.y < px(el, "top") + px(el, "height");
const tiles = all(cam, ".wb-scr-02-tile").filter((t) => t.children.length && covers(t));
const int = box.querySelector(".wb-scr-02-int");
const art = int.querySelector(".wb-blk-art");
const s = world.stats();
console.log(JSON.stringify({
  p: s.p, placed: Number(box.getAttribute("data-placed")), boxW: px(box, "width"), intW: px(box, "--wb-int-w"), hidden: int.hidden, a: Number(int.style.props["--wb-int-a"]),
  artCls: String(art.attrs.class).split(" "), artW: Number(art.getAttribute("width")),
  tiles: tiles.map(chainOf), interior: chainOf(int),
}));
""")
    assert out["p"] == 1 and out["placed"] == 1, "the building route rests at level 1 on the desk"
    assert out["hidden"] is False and out["a"] == 1, "the interior is shown, opaque"
    assert out["intW"] == out["boxW"], "the interior's box is the building box"
    assert f"is-x{out['p']}" in out["artCls"] and out["artW"] * out["p"] == out["boxW"], "its art is shown at the box's level and fills the box (at level 3 it would be three times as wide)"
    assert out["tiles"], "a painted ground tile lies under the lot's centre (else the check below proves nothing)"
    rules = _rules_of(SCREENS_CSS)
    interior = _paint_key(out["interior"], rules)
    for tile in out["tiles"]:
        assert _above(interior, _paint_key(tile, rules)), f"the interior paints over the ground tile {tile[-1]}"


@needs_node
def test_the_worlds_test_hook_builds_a_ground_job_the_worker_runs(tmp_path):
    """CL2a B1: `groundOf().job` is the job `painter.ground` makes (a slice, no plan), so the pixel checks of the harness can run it and get a whole tile."""
    out = node(tmp_path, RIG + r"""
import { runJob } from "@JS@/app/paint-worker.js";
const { world } = await make("s3-c-world");
const g = world.groundOf();
const t = g.tiles[0];
const job = g.job(t.tx, t.ty, t.m);
const res = runJob(job);
console.log(JSON.stringify({ keys: Object.keys(job).sort(), plan: "plan" in job, w: res.w, h: res.h, sliced: Array.isArray(job.slice.blocks) }));
""")
    assert out["plan"] is False and out["sliced"] is True and "slice" in out["keys"], "the job carries a slice and no plan"
    assert out["w"] == 512 and out["h"] == 512, "the Worker paints a whole tile from it"


@needs_node
def test_a_buildings_frame_through_the_world_holds_its_footprint_and_yard_inside_the_free_area(tmp_path):
    """CL2a minor 5: flying to each building of a mixed-column plan frames its footprint and its 560 px of parcel inside the free area's height, centred in its width (the zoom follows the height: a wide building runs past the sides)."""
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const cols = [3, 4, 5, 8, 9, 13];
const entries = cols.map((c, i) => ({ id: `p${i}`, name: `p${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {}).map((p, i) => ({ ...p, floors: 1 + (i % 4), cols: cols[i] }));
const plan = planOf(list);
const base = worldView("fit").model;
const w = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, measure: measureOf("desk") });
w.set({ ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} });
await run(10, 16, 3);
const m = measureOf("desk")();
const rows = [];
for (const f of plan.buildings) {
  w.flyTo({ kind: "building", id: f.id }, { animate: false });
  await run(5, 16, 2);
  const c = w.control.camera, z = c.zoom;
  const top = (f.y - c.y) * z + c.viewH / 2, bottom = (f.y + 560 - c.y) * z + c.viewH / 2, left = (f.x - c.x) * z + c.viewW / 2, right = (f.x + f.w - c.x) * z + c.viewW / 2;
  rows.push({ id: f.id, ok: top >= m.insets.top - 1 && bottom <= c.viewH - m.insets.bottom + 1, mid: Math.abs((left + right) / 2 - (m.insets.left + (c.viewW - m.insets.right)) / 2) <= 2 });
}
console.log(JSON.stringify({ rows, insets: m.insets }));
""")
    assert len(out["rows"]) == 6 and all(r["ok"] and r["mid"] for r in out["rows"]), out["rows"]


@needs_node
def test_no_attached_tile_changes_its_level_during_a_move(tmp_path):
    """CITY-LOOK Z12: nothing is placed again in the middle of a move; one placement, at rest."""
    out = node(tmp_path, RIG + r"""
const { world } = await make("s2-c-half", { layout: "phone", zoom: 0.25 });
RED.v = false;
const before = new Map(all(world.el, ".wb-scr-02-tile").map((n) => [n, n.attrs["data-p"]]));
for (let k = 0; k < 3; k++) world.zoomBy(1);
const changed = [];
let frames = 0;
while (world.control.camera.anim && frames < 200) {
  await run(1, 16, 1);
  frames += 1;
  if (!world.control.camera.anim) break;
  for (const [n, p] of before) if (n.parent && n.attrs["data-p"] !== p) changed.push(n.attrs["data-p"]);
  changed.push(...(world.stats().p === 0.25 ? [] : ["p=" + world.stats().p]));
}
await run(80, 16, 3);
const after = [...new Set(all(world.el, ".wb-scr-02-tile").map((n) => n.attrs["data-p"]))];
console.log(JSON.stringify({ tiles: before.size, frames, changed, after, p: world.stats().p, zoom: world.stats().zoom }));
""")
    assert out["tiles"] > 0 and out["frames"] > 3 and out["changed"] == [], f"placed again in the middle of a move: {out['changed'][:5]}"
    assert out["zoom"] == 2 and out["p"] == 2 and out["after"] == ["2"], "at rest everything stands at the new level"


@needs_node
def test_a_facade_job_of_a_destination_the_camera_left_never_replaces_the_picture(tmp_path):
    """CITY-LOOK Z4: a step out reversed before its facades came: the jobs of the abandoned level are cancelled, though the picture shown is already the right one."""
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const world = await build("s2-c-half", { sp, layout: "phone" });
RED.v = false;
const widths = () => boxes(world).flatMap((b) => { const c = b.querySelector(".wb-scr-02-facade").children[0]; return c ? [[b.attrs["data-project"], c.width]] : []; });
const before = widths();
const base = sp.log.jobs.length;
sp.log.stall = true;
world.zoomBy(-1);
await run(2, 16, 0);
const asked = sp.log.jobs.slice(base).filter((j) => j.kind === "facade");
world.zoomBy(1);
await run(2, 16, 0);
const cancelled = asked.filter((j) => sp.log.cancels.includes(j.id)).length;
sp.log.release();
await run(120, 16, 3);
console.log(JSON.stringify({ before, after: widths(), asked: asked.map((j) => j.m), cancelled, zoom: world.stats().zoom }));
""")
    assert out["asked"] and set(out["asked"]) == {0.25}, "the step out asked the facades at its end's mip"
    assert out["zoom"] == 0.5 and out["cancelled"] == len(out["asked"]), "the step back cancels them"
    assert out["before"] and dict(out["before"]).items() <= dict(out["after"]).items(), f"every facade keeps the right mip's picture: {out['before']} {out['after']}"


# --- CITY-LOOK CL-P2: interiors rescale in place at a level of their own (Z12, Z13) ----------------------------------------------------------------------------------

SCALED = r"""
// a fake page that counts what reads its layout, and whose ResizeObserver the test drives: every observed part is told it is 100 by 30
const layoutReads = [];
const proto = Object.getPrototypeOf(document.createElement("div"));
for (const key of ["offsetWidth", "offsetHeight"]) Object.defineProperty(proto, key, { configurable: true, get() { layoutReads.push(key); return 100; } });
proto.getBoundingClientRect = function () { layoutReads.push("getBoundingClientRect"); return { width: 0, height: 0, top: 0, left: 0, right: 0, bottom: 0 }; };
const watched = new Set();
let observer = null;
globalThis.ResizeObserver = class {
  constructor(cb) { this.cb = cb; this.els = new Set(); watched.add(this); }
  observe(el) { this.els.add(el); }
  unobserve(el) { this.els.delete(el); }
  disconnect() { this.els.clear(); }
};
const sized = () => { for (const o of watched) { const entries = [...o.els].map((target) => ({ target, borderBoxSize: [{ inlineSize: 100, blockSize: 30 }] })); if (entries.length) o.cb(entries); } };
const frames = async (n, ms = 16) => { for (let i = 0; i < n; i++) { await run(1, ms, 2); sized(); } };
const still = async (w) => { for (let i = 0; i < 200 && w.control.camera.anim; i++) await frames(1); await frames(20); };
const inner = (w) => all(w.el, ".wb-scr-02-bld").flatMap((b) => { const wrap = b.children.find((c) => (c.attrs.class || "").includes("is-interior")); return wrap ? [{ id: b.attrs["data-project"], wrap }] : []; });
"""


@needs_node
def test_a_level_change_rescales_the_mounted_interiors_in_place_with_no_node_made_moved_or_measured(tmp_path):
    """CITY-LOOK Z13: a step in, a step out and a burst change classes and custom properties only; no layout is read in a frame and no figure is set again."""
    out = node(tmp_path, RIG + SCALED + r"""
const { world } = await make("s3-c-world");
await frames(20);
const [{ id, wrap }] = inner(world);
const interior = world.interiorOf(id);
const cam = wrap.children.find((c) => c.attrs.class === "wb-scr-03-cam");
// a figure's own frames are left out: its animation draws a new one when it comes to it, at any zoom
const frame = (n) => (n.attrs.class || "").includes("wb-blk-art") && n.parent && (n.parent.attrs.class || "").includes("wb-blk-wp-fig");
const nodes = () => [...wrap.walk()].filter((n) => n.attrs && !frame(n));
const before = nodes();
let replaced = 0;
const real = cam.replaceChildren.bind(cam);
cam.replaceChildren = (...items) => { replaced += 1; real(...items); };
layoutReads.length = 0;
const levels = [wrap.attrs["data-q"]];
for (const step of [[1], [-1], [1, 1, 1]]) {
  for (const by of step) { world.zoomBy(by); await frames(3); }
  await still(world);
  levels.push(wrap.attrs["data-q"]);
}
const after = nodes();
const reads = [...layoutReads];
const made = replaced;
let set = 0;
for (const actor of interior.stage.actors.values()) { const own = actor.figure.set; actor.figure.set = (m) => { set += 1; own(m); }; }
interior.redraw();
console.log(JSON.stringify({ levels, replaced: made, reads: reads.length, first: reads[0] || null, actors: interior.stage.actors.size, set,
  same: after.length === before.length && after.every((n, i) => n === before[i]), observed: watched.size }));
""")
    assert out["levels"] == ["1", "2", "1", "4"], f"the interior was brought to each rest's level: {out['levels']}"
    assert out["replaced"] == 0, "no node of the interior is made or moved"
    assert out["observed"] >= 1 and out["reads"] == 0, f"no layout read in a frame: {out['reads']} ({out['first']})"
    assert out["same"], "the same nodes in the same order"
    assert out["actors"] >= 1 and out["set"] == 0, "the stage's next sync with the same model sets no figure"


@needs_node
def test_the_interiors_own_level_times_its_scale_times_the_cameras_is_the_live_zoom_and_a_pick_finds_the_figure(tmp_path):
    """CITY-LOOK Z12, Z13: an interior stands at its own level q; (z / p) on the camera layer, (p / q) on the interior and q in its pieces make z, at every frame."""
    out = node(tmp_path, RIG + SCALED + r"""
const { world, model } = await make("s2-c-half");
const f = model.plan.buildings[0];
const c = world.control.camera;
const camEl = world.el.children.find((n) => n.attrs.class === "wb-scr-03-cam");
const rows = [];
let pick = null;
const read = () => {
  const found = inner(world).find((x) => x.id === f.id);
  if (!found || found.wrap.hidden) return;
  const q = Number(found.wrap.attrs["data-q"]), s = Number(found.wrap.style.props["--wb-int-s"]), layer = Number(camEl.style.props["--wb-cam-s"]), p = world.stats().p;
  rows.push({ q, p, z: c.zoom, got: q * s * layer, far: found.wrap.attrs.class.includes("is-far") });
  const interior = world.interiorOf(f.id);
  const actor = [...interior.stage.actors.values()].find((x) => x.id !== "planning");
  const at = actor && interior.figurePoint(actor.id, true);
  if (at && q !== p && !pick) {
    const screen = c.worldToScreen(f.x + at.x, f.y + at.y);   // the point is in building pixels
    pick = { want: actor.id, got: world.pick(actor.figure.el, { x: screen.x, y: screen.y - 1 }), q, p };
  }
};
RED.v = false;
world.flyTo({ kind: "building", id: f.id });
for (let i = 0; i < 90; i++) { await frames(1); read(); }
world.zoomBy(1); for (let i = 0; i < 40; i++) { await frames(1); read(); }
for (const z of [1.7, 1.3, 1.0, 0.8, 0.6]) { world.control.input.zoomAt(z, 720, 450, T, false); await frames(2); read(); }
// following an agent through a zoom: the camera keeps the figure where it put it while the interior's level lags the live zoom
let follow = null;
const wanted = [...world.interiorOf(f.id).stage.actors.values()].find((x) => x.id !== "planning").id;
world.follow(f.id, wanted);
for (let i = 0; i < 90; i++) await frames(1);
const where = () => { const at = world.interiorOf(f.id).figurePoint(wanted, false), s = c.worldToScreen(f.x + at.x, f.y + at.y); return { x: s.x, y: s.y }; };
const first = where();
let off = 0;
for (const z of [1.7, 1.3, 1.0, 0.8]) {
  world.control.input.zoomAt(z, 720, 450, T, false);
  for (let i = 0; i < 60; i++) {
    await frames(1);
  }
  const now = where();
  off = Math.max(off, Math.hypot(now.x - first.x, now.y - first.y));
}
follow = { following: world.stats().following, off, key: wanted };
console.log(JSON.stringify({ rows, pick, follow }));
""")
    rows = out["rows"]
    assert len(rows) > 40 and any(r["q"] != r["p"] for r in rows), "frames where the interior's level differs from the placed one are among them"
    worst = max(abs(r["got"] - r["z"]) / r["z"] for r in rows)
    assert worst < 1e-9, f"q x (p / q) x (z / p) is z at every frame: off by {worst}"
    assert all(r["far"] == (r["z"] / r["q"] < 0.6 or r["z"] / r["q"] > 1.6) for r in rows), "tabs, names and bubbles hide outside 0.6 to 1.6 of the interior's level"
    assert any(r["far"] for r in rows)
    p = out["pick"]
    assert p and p["q"] != p["p"] and p["got"] and p["got"]["type"] == "agent" and p["got"]["id"] == p["want"], f"a pick at a figure's foot finds it while q differs from p: {p}"
    f = out["follow"]
    assert f["following"] and f["key"] in f["following"] and f["off"] < 40, f"the followed figure stays in place on the screen through the zooms: {f}"


@needs_node
def test_the_city_paints_no_piece_on_the_main_thread_and_the_decor_spots_come_from_the_painted_pieces(tmp_path):
    """CITY-LOOK Z13: `interiorOf` makes the world without decor spots; the interior finds them from the pieces the Worker painted."""
    out = node(tmp_path, r"""
import { register } from "node:module";
// a loader that counts the calls of the painter of the occluders, wherever it is imported from
const hook = `export async function load(url, context, next) {
  const out = await next(url, context);
  if (!url.endsWith("/office/building/paint.js")) return out;
  const source = out.source.toString().replace("export function paintOccluders(", "export function paintOccluders(...a) { globalThis.__occluders = (globalThis.__occluders || 0) + 1; return counted(...a); }\\nfunction counted(");
  return { ...out, source };
}`;
register("data:text/javascript," + encodeURIComponent(hook));
await import("@FAKE@");
const { interiorOf } = await import("@JS@/app/models/city.js");
const { worldOf } = await import("@JS@/app/world.js");
const { decorOf, paintOccludersFresh } = await import("@JS@/app/dress.js");
const { decorIn, figureSpots } = await import("@JS@/office/idle-spots.js");
const entry = { id: "a", name: "A", config: { accepted: true } };
const reads = { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }, { name: "clara", pack: "design" }] }, configRead: { language: "pt" } };
const clock = { now: "2026-12-10T12:00:00Z", offset_minutes: 0 };
globalThis.__occluders = 0;
const made = interiorOf({ entry, reads, fallbackClock: clock });
const calls = globalThis.__occluders;
const world = made.world;
const here = worldOf({ entry, reads, dress: world.dress, origin: { x: 0, y: 0 } });
const later = figureSpots(world.plan, decorIn(world.plan, paintOccludersFresh(world.dress, world.plan)), world.origin);
console.log(JSON.stringify({ calls, counted: globalThis.__occluders, dress: world.dress, later: world.decorLater === true, without: world.idleSpots.length,
  here: here.idleSpots, painted: later, decor: decorOf(world.dress, world.plan).size }));
""")
    assert out["calls"] == 0, "no occluder is painted on the main thread for the city's interiors"
    assert out["counted"] >= 1, "the counter counts: the painters called here are seen"
    assert out["dress"] and out["later"] and out["decor"] > 0, "a dressed plan with decor, made without its spots"
    assert out["painted"] == out["here"] and len(out["painted"]) == out["without"] + out["decor"], "the pieces give the same spots the main thread's painting gave"


@needs_node
def test_a_pan_reads_the_plans_blocks_only_for_a_new_tile_and_never_walks_them(tmp_path):
    """CITY-LOOK 7.1: `plan.blocks` is never walked; its entries are read by index only to make the key or the job of a tile not seen before, so a pan back over the same ground reads none."""
    out = node(tmp_path, RIG + SPY + r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const sp = spy();
const list = cityProjects(Array.from({ length: 40 }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {});
const real = planOf(list);
const seen = { indexed: 0, other: [] };
const blocks = new Proxy(real.blocks, { get(t, key) { if (typeof key === "string" && /^\d+$/.test(key)) seen.indexed += 1; else seen.other.push(String(key)); return t[key]; } });
const plan = { ...real, blocks };
const base = worldView("fit").model;
const world = createWorld({ layout: "desk", painter: sp.painter, service: sp.svc, clock, dpr: () => 1, glass: paintPlan.glass, given: null, measure: measureOf("desk") });
world.set({ ...base, projects: list, plan, facades: facadesOf(real, list), interiors: {} });
await run(40, 16, 3);
const keys = new Set();
const own = sp.painter.keys.tile.bind(sp.painter.keys);
sp.painter.keys.tile = (...a) => { const key = own(...a); keys.add(key); return key; };
const tiles = () => sp.log.jobs.filter((j) => j.kind === "ground" || j.kind === "low").length;
for (let i = 0; i < 4; i++) { world.control.input.panBy(1, 0); await run(1, 16, 1); }
const start = tiles();
const known = keys.size;
seen.indexed = 0;
seen.other.length = 0;
const from = world.control.camera.x;
for (let i = 0; i < 100; i++) { world.control.input.panBy(i < 50 ? -40 : 0, i < 50 ? 0 : -30); await run(1, 16, 1); }
const there = seen.indexed;
const moved = world.control.camera.x - from;
// back over the same ground: every tile's key is kept, and no tile is painted again
seen.indexed = 0;
const again = tiles();
for (let i = 0; i < 100; i++) { world.control.input.panBy(i < 50 ? 0 : 40, i < 50 ? 30 : 0); await run(1, 16, 1); }
const report = { back: seen.indexed, askedBack: tiles() - again, there, moved, fresh: tiles() - start, keyed: keys.size - known, other: [...new Set(seen.other)] };
// what one key reads, over every tile of a city of 20 projects and of one of 60, at each mip: the first time it is made, and the second
const most = {};
for (const n of [20, 60]) {
  const city = planOf(cityProjects(Array.from({ length: n }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {}));
  const counted = { ...city, blocks: new Proxy(city.blocks, { get(t, key) { if (typeof key === "string" && /^\d+$/.test(key)) seen.indexed += 1; return t[key]; } }) };
  const e = city.extent;
  most[n] = [1, 0.5, 0.25].map((m) => {
    const side = 512 / m;
    let fresh = 0, made = 0, keysOf = 0;
    for (let ty = Math.floor(e.y / side); ty * side < e.y + e.h; ty++) {
      for (let tx = Math.floor(e.x / side); tx * side < e.x + e.w; tx++) {
        seen.indexed = 0; own(counted, null, tx, ty, m); fresh = Math.max(fresh, seen.indexed);
        seen.indexed = 0; own(counted, null, tx, ty, m); made = Math.max(made, seen.indexed);
        keysOf += 1;
      }
    }
    return { fresh, made, keys: keysOf };
  });
}
console.log(JSON.stringify({ ...report, most }));
""")
    assert out["moved"] > 1000 and out["fresh"] > 0 and out["there"] > 0, "the pan brought new tiles"
    assert out["other"] == [], f"the blocks are never walked: {out['other']}"
    assert out["askedBack"] == 0 and out["back"] == 0, f"nothing is read for tiles already seen: {out['back']} reads, {out['askedBack']} tiles asked"
    for small, large, bound in zip(out["most"]["20"], out["most"]["60"], (16, 20, 24)):
        assert 0 < small["fresh"] == large["fresh"] <= bound, f"a new key reads only the blocks its window meets, however large the city: {small} {large}, at most {bound}"
        assert small["made"] == large["made"] == 0 and large["keys"] > small["keys"], f"a key already made reads none: {small} {large}"


@needs_node
def test_with_a_stalled_painter_at_night_the_two_backs_cover_the_view_at_every_frame_of_a_move(tmp_path):
    """CITY-LOOK: what is not painted yet looks like the city: the lawn under every tile and the hour's colour under every light tile, wherever the view is."""
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
sp.log.stall = true;
const world = await build("s3-c-night", { sp });
RED.v = false;
const c = world.control.camera;
const cam = world.el.children.find((n) => n.attrs.class === "wb-scr-03-cam");
const lawn = cam.children[0];
const light = cam.children.find((n) => n.attrs.class === "wb-scr-02-lights").children[0];
const px = (v) => parseFloat(v);
let worst = 0, frames = 0, moved = 0, writes = 0;
const read = () => {
  const p = world.stats().p;
  const view = { x0: c.x - c.viewW / 2 / c.zoom, y0: c.y - c.viewH / 2 / c.zoom, x1: c.x + c.viewW / 2 / c.zoom, y1: c.y + c.viewH / 2 / c.zoom };
  for (const el of [lawn, light]) {
    const s = el.style.props;
    const b = { x0: px(s.left) / p, y0: px(s.top) / p, x1: (px(s.left) + px(s.width)) / p, y1: (px(s.top) + px(s.height)) / p };
    worst = Math.max(worst, b.x0 - view.x0, b.y0 - view.y0, view.x1 - b.x1, view.y1 - b.y1);
  }
  frames += 1;
};
const far = world.control.camera;
const start = { x: far.x, y: far.y, z: far.zoom };
const go = async (act, n) => { act(); for (let i = 0; i < n; i++) { await run(1, 16, 1); read(); if (c.anim) moved += 1; } };
await go(() => world.flyTo({ kind: "building", id: world.stats().home.id || boxes(world)[0].attrs["data-project"] }), 60);
await go(() => world.zoomBy(1), 30);
await go(() => world.control.input.panBy(-5000, -3000), 4);
await go(() => world.control.input.panBy(9000, 6000), 4);
await go(() => world.fit(), 90);
await go(() => world.control.input.zoomAt(4, 100, 100, T, false), 30);
console.log(JSON.stringify({ worst, frames, moved, painted: all(world.el, ".wb-scr-02-tile canvas").length, lawn: lawn.style.props["background-color"], light: light.style.props["background-color"],
  world: world.el.style.props["--wb-world-lawn"], tile: all(world.el, ".wb-scr-02-tile").map((n) => n.style.props["background-color"])[0], yard: sp.painter.fallbacks.yard(), hidden: world.stats().lightsHidden }));
""")
    assert out["painted"] == 0 and not out["hidden"], "nothing is painted and it is night"
    assert out["moved"] > 30, "the frames of moves are among those read"
    assert out["worst"] <= 0.5, f"both backs cover the view at every one of {out['frames']} frames: {out['worst']} world px out"
    assert out["lawn"] == out["world"] == out["tile"] == out["yard"], "one grass colour under unpainted ground, in every dress"
    assert out["light"] and out["light"] != out["yard"], "the hour's colour over it"


# --- the night is never day-coloured (the flash of a zoom at night) ---------------------------------------------------------------------------------------------------

NIGHT = r"""
import { rgbCss } from "@JS@/office/daylight.js";
/** the backs of the night: under the ground tiles and under the light tiles */
const backs = (w) => all(w.el, ".wb-scr-02-back");
const px = (n, k) => parseFloat(n.style.props[k]);
/** whether both backs cover the whole view, and the light's one wears the hour's colour */
const covered = (w) => {
  const s = w.stats(), c = w.control.camera, x0 = c.x - c.viewW / 2 / c.zoom, y0 = c.y - c.viewH / 2 / c.zoom, x1 = c.x + c.viewW / 2 / c.zoom, y1 = c.y + c.viewH / 2 / c.zoom;
  return backs(w).length === 2 && backs(w).every((b) => px(b, "left") <= x0 * s.p && px(b, "top") <= y0 * s.p && px(b, "left") + px(b, "width") >= x1 * s.p && px(b, "top") + px(b, "height") >= y1 * s.p)
    && w.el.querySelector(".wb-scr-02-lights").children[0].style.props["background-color"] === rgbCss(w.light().ambient.outside);
};
const lit = (w) => all(w.el, ".wb-scr-02-light").filter((n) => n.classList.contains("is-lit")).length;
"""


@needs_node
def test_at_night_a_flat_back_in_the_hours_colour_is_under_the_view_in_the_first_frame_and_in_every_frame_of_a_move(tmp_path):
    out = node(tmp_path, RIG + NIGHT + r"""
RED.v = false;
const first = await make("s3-c-night", { frames: 1 });
const opened = covered(first.world);
const rows = [];
for (const steps of [-1, 1, 1, -3, 2]) {
  first.world.zoomBy(steps);
  for (let i = 0; i < 60; i++) { for (const f of q.splice(0)) f(T += 16); rows.push([covered(first.world), first.world.control.camera.animating]); }
  await run(30, 16, 1);
}
first.world.control.interact();
for (let i = 0; i < 40; i++) { first.world.control.input.panBy(-300, -120); for (const f of q.splice(0)) f(T += 16); rows.push([covered(first.world), true]); }
const day = await make("s3-c-world", { frames: 5 });
console.log(JSON.stringify({ opened, moving: rows.filter((r) => r[1]).length, bad: rows.filter((r) => !r[0]).length, day: Boolean(day.world.el.querySelector(".wb-scr-02-lights").hidden) }));
""")
    assert out["opened"], "the first frame of a world at night is already dark"
    assert out["moving"] > 60 and out["bad"] == 0, "no frame of a zoom or a pan leaves a part of the view without the hour's colour"
    assert out["day"] is True, "by day the light layer is hidden with its back: nothing is added to the picture"


@needs_node
def test_a_light_tile_is_seen_only_once_it_is_painted_for_the_hour_and_none_is_painted_while_the_light_changes(tmp_path):
    out = node(tmp_path, RIG + NIGHT + r"""
RED.v = false;
const { world, model } = await make("s3-c-night", { frames: 1 });
const one = { made: world.stats().lights, lit: lit(world) };
await run(60, 16, 1);
const rest = { made: world.stats().lights, lit: lit(world) };
world.set({ ...model, light: { mode: "day", offset: 0 } });
const turn = [], backs_ = [];
const hourOf = () => backs_.push({ shown: !world.stats().lightsHidden, want: rgbCss(world.light().ambient.outside), has: world.el.querySelector(".wb-scr-02-lights").children[0].style.props["background-color"] });
hourOf();
for (let i = 0; i < 400 && (i < 5 || world.light().busy); i++) { for (const f of q.splice(0)) f(T += 16); hourOf(); turn.push({ lit: lit(world), night: world.light().ambient.night }); }
await run(20, 16, 1);
hourOf();
world.set({ ...model, light: { mode: "night", offset: 0 } });
const back = [];
for (let i = 0; i < 400 && (i < 5 || world.light().busy); i++) { for (const f of q.splice(0)) f(T += 16); hourOf(); back.push({ lit: lit(world), night: world.light().ambient.night }); }
await run(60, 16, 1);
// the light steps after the world's frame of the same tick, so a step is on the back one frame later
console.log(JSON.stringify({ hours: new Set(backs_.map((b) => b.want)).size, stale: backs_.filter((b, i) => b.shown && b.has !== b.want && b.has !== backs_[i - 1]?.want), one, rest, turnLit: turn.slice(1).filter((r) => r.lit).length, frames: turn.length, backLit: back.filter((r) => r.lit && r.night < 0.9).length, end: { made: world.stats().lights, lit: lit(world) } }));
""")
    assert out["one"]["made"] >= 1 and out["one"]["lit"] <= 1, "at most one is painted a frame, and the others, whose canvases may hold an old picture, are not seen"
    assert out["rest"]["lit"] == out["rest"]["made"] >= 1, "at rest every tile is painted and seen"
    assert out["frames"] > 30 and out["turnLit"] == 0 and out["backLit"] == 0, "while the light changes no tile of another hour is seen: the back carries the change"
    assert out["end"]["lit"] == out["end"]["made"] >= 1, "they come back once the light has settled"
    assert out["hours"] > 10 and out["stale"] == [], f"the back wears each hour's colour by the next frame, through every step of {out['hours']}: {out['stale'][:3]}"


@needs_node
def test_the_first_light_tile_places_its_lamps_over_several_frames_and_is_drawn_after_them(tmp_path):
    out = node(tmp_path, RIG + NIGHT + r"""
RED.v = false;
let placed = 0;
const spy = { ...painter, lampsReady: (plan, dress, rect, more) => painter.lampsReady(plan, dress, rect, () => { const go = more(); if (go) { placed++; CLOCK_T(1); } return go; }) };
const { world } = await make("s3-c-night", { frames: 0, pt: spy });
const rows = [];
for (let i = 0; i < 80; i++) { const n = placed, l = lit(world); await run(1, 16, 1); rows.push([placed - n, lit(world) - l]); }
console.log(JSON.stringify({ rows: rows.filter((r) => r[0] || r[1]), made: world.stats().lights, lit: lit(world) }));
""".replace("CLOCK_T(1)", "T += 1"))
    assert max(r[0] for r in out["rows"]) <= 3 and sum(1 for r in out["rows"] if r[0]) >= 3, out["rows"]
    assert all(r[0] == 0 for r in out["rows"] if r[1]), "a tile is drawn in a frame of its own"
    assert out["lit"] == out["made"] >= 1, "every tile is painted in the end"


@needs_node
def test_under_junes_dress_the_night_light_tiles_draw_the_bonfires_glow(tmp_path):
    """CW7: the world hands each night light tile the painter's bonfires; under no dress there are none."""
    out = node(tmp_path, RIG + NIGHT + r"""
import { FIRE_WARM } from "@JS@/office/lighting.js";
const stops = [];
globalThis.ImageData = globalThis.ImageData || class { constructor(data, width, height) { Object.assign(this, { data, width, height }); } };
const create = document.createElement;
document.createElement = (tag) => {
  const n = create(tag);
  if (tag === "canvas") n.getContext = () => new Proxy({}, { get: (_, k) => (k === "canvas" ? n : k === "createRadialGradient" ? () => ({ addColorStop: (at, c) => { stops.push(c); } }) : () => {}), set: () => true });
  return n;
};
const fire = () => stops.filter((c) => c.startsWith("rgba(" + FIRE_WARM.join(","))).length;
const got = { plain: 0, june: 0 };
for (const [name, dress] of [["plain", null], ["june", "june"]]) {
  const spy = { ...painter, fires: (...a) => { const list = painter.fires(...a); got[name] += list.length; return list; } };
  await make("s3-c-night", { pt: spy, prep: (m) => ({ ...m, dress }), frames: 80 });
  got[name + "Drawn"] = fire() > 0;
}
console.log(JSON.stringify(got));
""")
    assert out["plain"] == 0 and out["plainDrawn"] is False and out["june"] > 0 and out["juneDrawn"] is True, out


@needs_node
def test_the_tint_cuts_only_the_windows_the_shown_picture_has_lit(tmp_path):
    out = node(tmp_path, RIG + r"""
const log = [];
const create = document.createElement;
document.createElement = (tag) => {
  const n = create(tag);
  if (tag === "canvas") n.getContext = () => new Proxy({}, { get: (_, k) => (k === "canvas" ? n : (...a) => { log.push([String(k), ...a]); return { addColorStop() {} }; }), set: () => true });
  return n;
};
const cuts = () => log.filter((c) => c[0] === "clearRect" && c.length === 5 && c[3] === 28 && c[4] === 40).length;
let open;
const gate = new Promise((r) => { open = r; });
const held = { ...painter, facade: (spec, pr) => gate.then(() => painter.facade(spec, pr)) };
const night = await make("s2-c-night", { pt: held });
const before = { cuts: cuts(), tints: all(night.world.el, ".wb-scr-02-tint").filter((t) => !t.hidden).length };
open();
await run(60, 16, 4);
console.log(JSON.stringify({ before, after: cuts() }));
""")
    assert out["before"]["tints"] >= 1 and out["before"]["cuts"] == 0, "a facade not painted yet is dark all over: a hole in its tint would show the wall in the day's colour"
    assert out["after"] >= 1, "the lit windows are cut out once the picture that has them is shown"


# --- a gesture that ends any way leaves a level (review round 1: H2, M1) ------------------------------------------------------------------------------------------------

FINGERS = r"""
const fire = (world, type, e) => { for (const fn of world.el.listeners[type] || []) fn({ target: world.el, button: 0, pointerType: "touch", preventDefault() {}, stopPropagation() {}, ...e }); };
const ptr = (world, type, id, x, y = 400) => fire(world, type, { pointerId: id, clientX: x, clientY: y });
/** the phone at 1/2 inside the first building */
async function inside() {
  const { world, model } = await make("fit", { layout: "phone", given: null });
  const id = model.plan.buildings[0].id;
  world.flyTo({ kind: "building", id });
  await run(80, 16, 2);
  while (world.control.camera.zoom > 0.5) { world.zoomBy(-1); await run(40, 16, 2); }
  return { world, model, id };
}
const state = (w) => ({ zoom: w.control.camera.zoom, p: w.stats().p, free: w.control.camera.freeZoom, far: all(w.el, ".is-far").length, tiles: w.stats().tiles, rest: w.control.cityRest() });
"""


@needs_node
def test_after_a_cancelled_pinch_the_plus_button_places_the_interior_again_and_fit_gives_the_overview_alone(tmp_path):
    out = node(tmp_path, RIG + FINGERS + r"""
RED.v = false;
const clean = await inside();
clean.world.fit();
await run(90, 16, 2);
await run(20, 100, 2);
const want = clean.world.stats().tiles;
const { world } = await inside();
ptr(world, "pointerdown", 1, 150); ptr(world, "pointerdown", 2, 250);
for (let d = 1; d <= 13; d++) { ptr(world, "pointermove", 1, 150 - d * 6); ptr(world, "pointermove", 2, 250 + d * 6); await run(1, 16, 2); }
ptr(world, "pointercancel", 1, 72); ptr(world, "pointercancel", 2, 328);
await run(60, 16, 2);
await run(20, 100, 2);
const cancelled = state(world);
world.zoomBy(1);
await run(60, 16, 2);
await run(20, 100, 2);
const plus = state(world);
world.fit();
await run(90, 16, 2);
await run(20, 100, 2);
console.log(JSON.stringify({ cancelled, plus, fit: state(world), want }));
""")
    c, p, f = out["cancelled"], out["plus"], out["fit"]
    assert c["free"] is False and c["p"] == c["zoom"] and c["zoom"] in (0.5, 1, 2), f"4 s after the cancel the camera rests on a level: {c}"
    assert p["p"] == p["zoom"] and p["zoom"] > c["zoom"] and p["far"] == 0, f"the interior stands at the new level, with its names: {p}"
    assert f["p"] == f["zoom"] == 0.25 and f["tiles"] == out["want"], f"the overview, with its own tiles only ({out['want']}): {f}"


@needs_node
def test_after_a_small_pinch_back_to_the_city_rests_on_a_level_with_the_names_and_nothing_is_read_while_fingers_are_down(tmp_path):
    out = node(tmp_path, RIG + FINGERS + r"""
RED.v = false;
const { world } = await inside();
await run(20, 100, 2);
const before = world.control.cityRest();
ptr(world, "pointerdown", 1, 75); ptr(world, "pointerdown", 2, 315);
for (let d = 120; d >= 116; d--) { ptr(world, "pointermove", 1, 195 - d); ptr(world, "pointermove", 2, 195 + d); await run(1, 16, 2); }
await run(20, 100, 2);
const during = { rest: world.control.cityRest(), free: world.control.camera.freeZoom, evaluate: world.evaluate() };
ptr(world, "pointerup", 1, 79); ptr(world, "pointerup", 2, 311);
await run(40, 16, 2);
await run(20, 100, 2);
while (world.control.camera.zoom < 4) { world.zoomBy(1); await run(40, 16, 2); }
await run(20, 100, 2);
world.backToCity();
await run(90, 16, 2);
await run(20, 100, 2);
console.log(JSON.stringify({ before, during, back: state(world) }));
""")
    assert out["during"]["free"] is True and out["during"]["rest"] == out["before"], f"with the fingers down the city's rest is not read again: {out['before']} then {out['during']['rest']}"
    b = out["back"]
    assert b["zoom"] in (0.25, 0.5, 1) and b["p"] == b["zoom"] and b["far"] == 0, f"Back to the city rests on a level, with the names: {b}"


# --- the phone's tiles stay inside their budget (review round 1: M2) ----------------------------------------------------------------------------------------------------

BUDGET = r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
DPR.v = 3;
const sp = spy();
const base = worldView("fit", "phone").model;
async function tour(n, sx, sy) {
  const list = cityProjects(Array.from({ length: n }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {});
  const plan = planOf(list);
  const world = createWorld({ layout: "phone", painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, given: null, measure: measureOf("phone") });
  world.set({ ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} });
  let most = 0;
  const c = world.control.camera;
  const step = async () => { await run(1, 16, 0); most = Math.max(most, world.stats().bytes); };
  const settle = async () => { for (let i = 0; i < 200; i++) { await step(); const s = world.stats(); if (i > 30 && !s.jobs && !s.uploads && !c.anim) break; } for (let i = 0; i < 4; i++) { await run(1, 100, 1); most = Math.max(most, world.stats().bytes); } };
  const asked = () => sp.log.jobs.filter((j) => j.kind === "ground" || j.kind === "low").length;
  /** frames with a tile of the view unpainted, from the first of a move to 10 frames after it lands, and the tiles asked meanwhile */
  const back = async (act) => { const from = asked(); let holes = 0; act(); for (let i = 0, after = 0; i < 300 && after < 10; i++) { await step(); if (!c.anim) { after += 1; if (world.stats().unpainted) holes += 1; } } return { holes, asked: asked() - from }; };
  await settle();
  for (let i = 0; i < 25; i++) { world.control.input.panBy(sx * 200, sy * 200); await step(); }
  await settle();
  const corner = { x: c.x, y: c.y, zoom: c.zoom, rest: world.stats().restKept };
  for (let i = 0; i < 3; i++) { world.zoomBy(1); await settle(); }
  // Back to the city: the view of the last rest was never let go
  const toRest = await back(() => world.backToCity());
  await settle();
  for (let i = 0; i < 3; i++) { world.zoomBy(1); await settle(); }
  const toOverview = await back(() => world.fit());
  world.dispose();
  return { n, sx, sy, mb: most / 1048576, corner, toRest, toOverview };
}
console.log(JSON.stringify([await tour(@CITIES@, @CORNER@)]));
"""


@needs_node
@pytest.mark.parametrize("corner", ["1, 1", "1, -1", "-1, 1", "-1, -1"], ids=["nw", "sw", "ne", "se"])   # one tour a case: the four in one took over 60 s
@pytest.mark.parametrize("cities", ["3", "6", "20"])
def test_the_phones_tiles_and_free_canvases_stay_inside_the_budget_from_the_overview_to_every_corner_and_in(tmp_path, cities, corner):
    """CITY-LOOK Z7: 48 MB on the phone, whatever the city's size; the views of the two rests are never let go, the ring only of the one the camera stands at."""
    rows = node(tmp_path, RIG + SPY + BUDGET.replace("@CITIES@", cities).replace("@CORNER@", corner))
    for r in rows:
        assert r["mb"] <= 48, f"tiles and the pool's free canvases inside the budget: {r}"
        assert r["corner"]["rest"][0] == r["corner"]["rest"][1] > 0, f"at a rest, its view and ring are kept: {r}"
        assert r["toRest"]["holes"] <= 1, f"the view of the last rest is never evicted: {r}"
        assert r["toOverview"]["holes"] <= 1, f"the overview's view is never evicted: {r}"


@needs_node
def test_a_view_that_does_not_exist_is_refused_and_a_label_finds_its_projects_name_without_a_search(tmp_path):
    """Review round 1: N1 (a deleted view's id silently gave the overview) and N2 (CITY-LOOK 6.4: the names are looked up in an index)."""
    out = node(tmp_path, RIG + r"""
let refused = "";
try { worldView("s2-c-1-8"); } catch (e) { refused = e.message; }
let searched = 0;
const { world, model } = await make("s2-c-overview", { prep: (m) => { const projects = [...m.projects]; projects.find = (fn) => { searched += 1; return Array.prototype.find.call(projects, fn); }; return { ...m, projects }; } });
// the frames of a flight draw the labels and nothing else reads the projects (the twin list is drawn once, when the flight is asked)
world.flyTo({ kind: "building", id: model.plan.buildings[0].id });
searched = 0;
await run(8, 16, 1);
console.log(JSON.stringify({ refused, searched, names: all(world.el, ".wb-scr-02-blabel").map((n) => n.textContent), want: model.projects.map((p) => p.name) }));
""")
    assert "s2-c-1-8" in out["refused"], f"an unknown view is named in the refusal: {out['refused']!r}"
    assert out["names"] and set(out["names"]) <= set(out["want"]), f"each label wears its project's name: {out['names']}"
    assert out["searched"] == 0, f"no search of the projects in a frame: {out['searched']}"


# --- review round 2: M1, L1, N2 --------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_under_reduced_motion_a_two_finger_pan_settles_the_world_as_it_does_in_full_motion(tmp_path):
    out = node(tmp_path, RIG + SPY + FINGERS + r"""
async function pan(reduced) {
  RED.v = reduced;
  DPR.v = 3;
  const sp = spy();
  const world = createWorld({ layout: "phone", painter: sp.painter, service: sp.svc, clock, dpr: () => 3, glass: paintPlan.glass, given: null, measure: measureOf("phone") });
  world.set(worldView("s3-c-night", "phone").model);
  await run(60, 16, 3);
  world.zoomBy(1);
  await run(90, 16, 2);
  ptr(world, "pointerdown", 1, 120); ptr(world, "pointerdown", 2, 270);
  for (let d = 1; d <= 12; d++) { ptr(world, "pointermove", 1, 120 + d * 14, 400 + d * 20); ptr(world, "pointermove", 2, 270 + d * 14, 400 + d * 20); await run(1, 16, 2); }
  ptr(world, "pointerup", 1, 288, 640); ptr(world, "pointerup", 2, 438, 640);
  await run(60, 16, 3);
  await run(20, 100, 3);
  const s = world.stats();
  return { moved: world.control.moved(), zoom: s.zoom, kept: s.keptTiles, lights: s.lights, lit: all(world.el, ".wb-scr-02-light").filter((n) => n.classList.contains("is-lit")).length };
}
console.log(JSON.stringify({ reduced: await pan(true), full: await pan(false) }));
""")
    reduced, full = out["reduced"], out["full"]
    assert full["moved"] is False and full["lit"] == full["lights"] >= 1, f"in full motion the world settles: {full}"
    assert reduced == full, f"reduced motion ends in the same settled world (the focus read, the ring asked for, every light tile painted): {reduced} against {full}"


ROUND2 = r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const sp = spy();
const base = worldView("fit", "phone").model;
const list = cityProjects(Array.from({ length: 6 }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {});
const plan = planOf(list);
const view = async (size, dpr) => {
  DPR.v = dpr;
  const measure = () => ({ ...PHONE_MEASURE, ...size, insets: { ...PHONE_MEASURE.insets } });
  const world = createWorld({ layout: "phone", painter: sp.painter, service: sp.svc, clock, dpr: () => dpr, glass: paintPlan.glass, given: null, measure });
  world.set({ ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} });
  return world;
};
let most = 0;
const step = async (w) => { await run(1, 16, 0); most = Math.max(most, w.stats().bytes); };
const settle = async (w) => { for (let i = 0; i < 200; i++) { await step(w); const s = w.stats(); if (i > 40 && !s.jobs && !s.uploads && !w.control.camera.anim) break; } for (let i = 0; i < 8; i++) { await run(1, 100, 1); most = Math.max(most, w.stats().bytes); } };
"""


@needs_node
def test_going_back_and_forth_between_the_overview_and_a_half_paints_no_tile_of_the_view_again(tmp_path):
    out = node(tmp_path, RIG + SPY + ROUND2 + r"""
DPR.v = 3;
const world = createWorld({ layout: "phone", painter: sp.painter, service: sp.svc, clock, dpr: () => 3, glass: paintPlan.glass, given: null, measure: measureOf("phone") });
world.set({ ...base, interiors: {} });
world.fit();
await settle(world);
const returns = [];
const asked = () => sp.log.jobs.filter((j) => j.kind === "ground" || j.kind === "low").length;
for (let n = 0; n < 6; n++) {
  // the tiles asked from the step to ten frames after the camera lands are the view's: the ring is asked only after a longer rest
  const from = asked();
  world.zoomBy(1);
  for (let i = 0, after = 0; i < 300 && after < 10; i++) { await step(world); if (!world.control.camera.anim) after += 1; }
  const again = asked() - from;
  await settle(world);
  returns.push({ again, zoom: world.stats().zoom });
  world.zoomBy(-1);
  await settle(world);
}
console.log(JSON.stringify({ returns, mb: most / 1048576 }));
""")
    assert all(r["zoom"] == 0.5 for r in out["returns"]), out
    assert [r["again"] for r in out["returns"][1:]] == [0] * 5, f"from the second return on no tile of the view at 1/2 is asked for again: {out['returns']}"
    assert out["mb"] <= 48, out["mb"]


def test_a_block_whose_names_are_not_hidden_keeps_what_an_ancestor_says():
    blocks = (INTERFACE / "css" / "blocks.css").read_text(encoding="utf-8")
    assert css_rule(".wb-blk-wp-head, .wb-blk-wp-emote", blocks)["visibility"] == "var(--wb-blk-wp-far, inherit)"


# --- review round 2, L4: the parts of round 1 nothing held ------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_focus_is_not_read_on_request_while_fingers_pinch(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world } = await make("s2-c-half");
const stale = () => world.setFocus("not-a-project");
world.control.input.zoomAt(world.control.camera.zoom * 1.1, 720, 450, T, false);
stale();
const during = { free: world.control.camera.freeZoom, read: world.evaluate() };
world.control.input.settle(T);
await run(60, 16, 2);
stale();
console.log(JSON.stringify({ during, after: world.evaluate() }));
""")
    assert out["during"] == {"free": True, "read": False}, f"nothing is read under a pinch: {out}"
    assert out["after"] is True, "and is read once the camera rests"


@needs_node
def test_the_phone_keeps_the_ring_of_the_rest_the_camera_stands_at(tmp_path):
    out = node(tmp_path, RIG + SPY + ROUND2 + r"""
const world = await view({ w: 390, h: 760 }, 3);
await settle(world);
console.log(JSON.stringify({ view: world.stats().tiles, rest: world.stats().restKept }));
""")
    assert out["rest"][0] == out["rest"][1] >= 2 * out["view"] > 0, f"the pinned tiles of the standing rest are its view and the ring around it: {out}"


@needs_node
def test_a_light_tiles_canvas_given_back_at_a_full_budget_is_counted_in_the_same_frame(tmp_path):
    out = node(tmp_path, RIG + SPY + ROUND2 + r"""
const world = await view({ w: 390, h: 760 }, 3);
world.set(worldView("s3-c-night", "phone").model);
await settle(world);
// warm every level once, so that the steps that follow paint no new ground tile (nothing else brings the budget down)
for (const s of [1, -1, 1, -1]) { world.zoomBy(s); await settle(world); }
const full = world.stats().bytes / 1048576;
let over = 0, fewer = 0, last = world.stats().lights;
for (const s of [1, -1, 1, -1]) {
  world.zoomBy(s);
  for (let i = 0; i < 60; i++) {
    await run(1, 16, 1);
    const now = world.stats();
    over = Math.max(over, now.bytes / 1048576);
    if (now.lights < last) fewer += 1;
    last = now.lights;
  }
  await settle(world);
}
console.log(JSON.stringify({ full, over, fewer }));
""")
    assert out["full"] == 48 and out["fewer"] >= 1, f"the budget is full and light tiles are let go: {out}"
    assert out["over"] <= 48, f"a canvas given back is counted in its own frame: {out}"


@needs_node
def test_a_large_screen_in_the_phone_layout_lets_a_rests_view_go_rather_than_pass_the_budget(tmp_path):
    """The two rests' views and the view itself do not fit together at 820 by 1180, dpr 2: what is pinned and out of view goes last, and it goes."""
    out = node(tmp_path, RIG + SPY + ROUND2 + r"""
// the budget counts canvases, not what is painted on them: a job like an earlier one is given that one's picture, so that the painter's time is spent once
const real = sp.svc.paint, like = new Map();
sp.svc.paint = (job, pr) => {
  const key = JSON.stringify([job.kind, job.m, job.w]);
  const first = like.get(key);
  if (!first) { const p = real(job, pr); like.set(key, p); return p; }
  sp.log.jobs.push(job);
  const copy = first.then((r) => r);
  copy.id = -sp.log.jobs.length;
  return copy;
};
const world = await view({ w: 820, h: 1180 }, 2);
world.fit();
await settle(world);
for (let i = 0; i < 12; i++) { world.control.input.panBy(300, 300); await step(world); }
await settle(world);
const corner = world.stats().restKept;
world.zoomBy(1);
await settle(world);
for (let i = 0; i < 6; i++) { world.control.input.panBy(-300, -300); await step(world); }
await settle(world);
const inside = world.stats();
world.backToCity();
await settle(world);
const jobs = sp.log.jobs.length;
await run(40, 100, 1);
console.log(JSON.stringify({ mb: most / 1048576, corner, inside: inside.unpainted, back: world.stats().unpainted, again: sp.log.jobs.length - jobs }));
""")
    assert out["mb"] <= 48, f"inside the budget at every step: {out}"
    assert out["inside"] == 0 and out["back"] == 0, f"no tile of the view is let go: {out}"
    assert out["again"] == 0, f"at rest nothing is painted again: {out}"


@needs_node
@pytest.mark.parametrize("pinned", [False, True], ids=["no-overlay", "overlay"])
@pytest.mark.parametrize("how", ["fit", "key", "double"])
def test_going_to_the_whole_city_from_a_building_tells_the_route_at_once_and_an_open_overlay_keeps_it(tmp_path, how, pinned):
    out = node(tmp_path, RIG + r"""
const rows = [];
for (const [how, act] of [["fit", (w) => w.fit()], ["key", (w) => w.keyPress({ key: "0", preventDefault() {} }, null)],
  ["double", (w) => { for (const fn of w.el.listeners.dblclick) fn({ target: w.el, clientX: 5, clientY: 5 }); }]].filter(([name]) => name === "@HOW@")) for (const pinned of [@PINNED@]) {
  const told = [];
  const { world, model } = await make("s3-c-world", { hooks: { onFocus: (id, before) => told.push([id, before]), pinned: () => pinned } });
  const id = model.plan.buildings[0].id;
  world.setFocus(id);
  act(world);
  const atOnce = told.slice();
  await run(90, 16, 1);
  rows.push({ how, pinned, id, atOnce, told });
}
console.log(JSON.stringify(rows));
""".replace("@HOW@", how).replace("@PINNED@", "true" if pinned else "false"))
    assert len(out) == 1
    for r in out:
        assert r["atOnce"] == ([] if r["pinned"] else [[None, r["id"]]]), r
        assert len(r["told"]) <= 1, f"the settle tells nothing more: {r}"


@needs_node
def test_in_a_drag_the_names_move_with_the_camera_before_the_next_frame_and_keep_inside_the_edge(tmp_path):
    out = node(tmp_path, RIG + r"""
const { world, model } = await make("s2-c-half");
const at = () => Object.fromEntries(all(world.el, ".wb-scr-02-blabel").map((n) => [n.attrs["data-project"], ["--wb-x", "--wb-y", "max-width"].map((k) => parseFloat(n.style.props[k]))]));
const cam = () => ["--wb-cam-x", "--wb-cam-y"].map((k) => parseFloat(world.el.querySelector(".wb-scr-03-cam").style.props[k]));
/** each building's two sides on the screen, inside the free area's sides or not */
const whole = () => { const c = world.control.camera, i = c.insets; return Object.fromEntries(model.plan.buildings.map((f) => { const x = (f.x - c.x) * c.zoom + c.viewW / 2; return [f.id, x >= i.left + 6 && x + f.w * c.zoom <= c.viewW - i.right - 6]; })); };
const before = at(), from = cam(), wholeBefore = whole();
world.control.interact(); world.control.input.panBy(24, 12);
const now = at(), to = cam(), wholeNow = whole();
await run(1, 16, 0);
const drawn = at();
// far enough that a building is cut by the left edge: its name stands at the edge, in the pointer's event and in the frame after it
const edge = [];
for (let i = 0; i < 40; i++) { world.control.input.panBy(24, 0); const a = at(); await run(1, 16, 0); const b = at(); for (const id of Object.keys(b)) if (a[id]) edge.push([a[id][0], b[id][0], b[id][2]]); }
console.log(JSON.stringify({ before, now, drawn, moved: [to[0] - from[0], to[1] - from[1]], edge, whole: Object.keys(before).filter((id) => wholeBefore[id] && wholeNow[id]) }));
""")
    dx, dy = out["moved"]
    assert (dx, dy) != (0, 0) and out["before"], out
    assert len(out["whole"]) >= 2, out
    for name, (x, y, _w) in out["before"].items():
        # a name of a building cut by the free area stands on the middle of what is seen of it (W2-146), so it moves less than the layer; never more
        moved = out["now"][name][0] - x
        assert (abs(moved - dx) <= 1 if name in out["whole"] else -1 <= moved * (1 if dx >= 0 else -1) <= abs(dx) + 1), f"{name} moved with the layer, with no frame drawn: {out}"
        assert abs(out["now"][name][1] - y - dy) <= 1 or out["now"][name][1] == y == 30, f"{name} moved with the layer (or stays at the top edge): {out}"
    assert out["now"] == out["drawn"], "the frame after changes nothing"
    assert out["edge"] and all(a == b and a - w / 2 >= 5 for a, b, w in out["edge"]), "a name of a building cut by the edge keeps its place there in the event too"


@needs_node
def test_the_pictures_of_the_interiors_kept_stay_bounded(tmp_path):
    """W2-103: the world trims the painter's cache of interiors to what it wants and a few more (12 on the desk), however many buildings were visited."""
    out = node(tmp_path, RIG + r"""
const kept = painter.caches.interiors;
for (let i = 0; i < 30; i++) kept.set(`old|${i}`, { px: null, pieces: [] });
const { world } = await make("s3-c-world");
console.log(JSON.stringify({ size: kept.size, old: kept.keys().filter((k) => k.startsWith("old|")).length, shown: ints(world).length }));
""")
    assert out["shown"] >= 1 and out["size"] <= 12 and out["old"] < 30, out


# --- CITY-LOOK CL5: the building mark (9) -----------------------------------------------------------------------------------------------------------------------
BLOCKS_CSS = (INTERFACE / "css" / "blocks.css").read_text(encoding="utf-8")
MARK = r"""
import { buildingBox } from "@JS@/office/city/sizes.js";
const fire = (el, type, e = {}) => { for (const fn of (el.listeners && el.listeners[type]) || []) fn({ target: el, button: 0, pointerId: 1, pointerType: "mouse", preventDefault() {}, stopPropagation() {}, ...e }); };
const marksOf = (w) => all(w.el, ".wb-scr-02-bmark").map((n) => n.attrs["data-project"]);
const selectedOf = (w) => all(w.el, ".wb-blk-wp-blabel.is-selected").map((n) => n.attrs["data-project"]);
/** the mark's box, and the building's box on the screen (the yard rows left out), both as [left, top, width, height] */
const markBox = (w) => { const el = w.el.querySelector(".wb-scr-02-bmark"); return el && ["--wb-x", "--wb-y", "--wb-w", "--wb-h"].map((k) => Number(el.style.props[k].replace("px", ""))); };
const seenBox = (w, model, f) => { const b = buildingBox(f, model.facades[f.id].floors), c = w.control.camera, s = c.worldToScreen(b.x, b.y); return [s.x, s.y, b.w * c.zoom, b.h * c.zoom]; };
/** a point of a building's box on the screen: its middle by default */
const onScreen = (w, model, f, fx = 0.5, fy = 0.5) => { const b = buildingBox(f, model.facades[f.id].floors); return w.control.camera.worldToScreen(b.x + b.w * fx, b.y + b.h * fy); };
const mouse = (w, s, type = "pointermove", pointerType = "mouse") => fire(w.el, type, { clientX: s.x, clientY: s.y, pointerType });
const entryOf = (w, name) => all(w.twinPlace, "button").find((b) => b.textContent.startsWith(name));
"""


@needs_node
def test_a_building_under_the_mouse_wears_one_mark_of_its_box_and_a_touch_or_a_leave_leaves_none(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half");
const rows = [];
for (const f of model.plan.buildings) {
  mouse(world, onScreen(world, model, f)); await run(2);
  const el = world.el.querySelector(".wb-scr-02-bmark");
  if (!el) { rows.push({ id: f.id, marks: [] }); continue; }
  const order = world.el.children.map((c) => c.attrs.class.split(" ")[0]);
  rows.push({ id: f.id, marks: marksOf(world), selected: selectedOf(world), got: markBox(world), want: seenBox(world, model, f), order, kids: el.children.map((c) => c.attrs.class), hidden: el.attrs["aria-hidden"] });
}
const f0 = model.plan.buildings[0];
mouse(world, onScreen(world, model, f0)); await run(2);
const before = marksOf(world);
// in the gap between the box and the brackets the mouse is over the ground
const [gx, gy] = seenBox(world, model, f0);
mouse(world, { x: gx - 3, y: gy + 40 }); await run(2);
const gap = { marks: marksOf(world), pick: world.pick(null, { x: gx - 3, y: gy + 40 }) };
mouse(world, onScreen(world, model, f0)); await run(2);
mouse(world, { x: 0, y: 0 }, "pointerleave"); await run(2);
const left = marksOf(world);
mouse(world, onScreen(world, model, f0), "pointermove", "touch"); await run(2);
console.log(JSON.stringify({ a: world.stats().a, rows, before, gap, left, touch: marksOf(world) }));
""")
    assert out["a"] == 0
    near = [r for r in out["rows"] if r["marks"]]
    assert near, "a building of the view is marked"
    for r in near:
        assert r["marks"] == [r["id"]], "one mark in the whole page, of the building pointed at"
        assert all(abs(g - w) <= 0.01 for g, w in zip(r["got"], r["want"])), f"the mark is the building's box, the yard rows left out: {r}"
        assert r["order"] == ["wb-scr-03-cam", "wb-scr-02-bmark", "wb-scr-02-labels"], "out of the building's container (it clips) and of the camera's scale, over the world and under the names"
        assert r["kids"] == ["wb-blk-wp-ring"] and r["hidden"] == "true"
        assert r["selected"] == [r["id"]], "the label of the building pointed at takes the edge, and no other"
    assert out["gap"] == {"marks": [], "pick": None}, "the brackets do not widen what counts as the building"
    assert out["before"] == [out["rows"][0]["id"]] and out["left"] == [] and out["touch"] == [], "a leave takes the mark away and a touch makes none"


@needs_node
def test_the_twins_focus_marks_apart_from_the_mouse_and_goes_with_the_blur_or_with_its_entry(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half");
const [f, g] = model.plan.buildings;
const nameOf = (q) => model.projects.find((x) => x.id === q.id).name;
const o = { f: f.id, g: g.id };
const eg = entryOf(world, nameOf(g));
fire(eg, "focus"); await run(2); o.focus = marksOf(world); o.label = selectedOf(world);
mouse(world, onScreen(world, model, f)); await run(2); o.both = marksOf(world);
mouse(world, { x: 0, y: 0 }, "pointerleave"); await run(2); o.left = marksOf(world);
fire(eg, "blur"); await run(2); o.blur = marksOf(world);
// a click's focus is not a mark (as in a building)
const had = Object.getOwnPropertyDescriptor(document, "activeElement");
Object.defineProperty(document, "activeElement", { configurable: true, value: { matches: () => false } });
fire(eg, "focus"); await run(2); o.click = marksOf(world);
if (had) Object.defineProperty(document, "activeElement", had); else delete document.activeElement;
// the entry leaves the list with the focus on it and no blur comes: the mark goes too
fire(eg, "focus"); await run(2);
const without = { ...model, projects: model.projects.filter((q) => q.id !== g.id) };
world.set(without); await run(3); o.gone = marksOf(world);
console.log(JSON.stringify(o));
""")
    assert out["focus"] == [out["g"]], "the focused entry's building is marked"
    assert out["label"] == [out["g"]], "the focused entry's label takes the edge"
    assert out["both"] == [out["f"]], "the building pointed at comes before the focused one, and there is one mark"
    assert out["left"] == [out["g"]], "a mouse leave clears its own mark only"
    assert out["blur"] == [] and out["click"] == [] and out["gone"] == []


@needs_node
def test_the_mark_shows_only_while_the_outside_does(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const ready = await make("s3-c-world");
const f = ready.model.plan.buildings[0];
const fade = await make("s2-c-fade");
const bare = await make("s3-c-world", { prep: (m) => ({ ...m, interiors: {} }) });
const at = async (m) => { mouse(m.world, onScreen(m.world, m.model, f)); await run(2); return { marks: marksOf(m.world), a: m.world.stats().a, inside: Boolean(m.world.interiorOf(f.id)) }; };
console.log(JSON.stringify({ id: f.id, ready: await at(ready), fade: await at(fade), bare: await at(bare) }));
""")
    assert out["ready"] == {"marks": [], "a": 1, "inside": True}, "over a ready interior the rooms and the figures wear the marks"
    assert out["fade"]["marks"] == [] and 0 < out["fade"]["a"] < 1
    assert out["bare"] == {"marks": [out["id"]], "a": 1, "inside": False}, "a building that is not ready is marked at the interior level too"


@needs_node
def test_a_tap_on_the_phone_marks_the_building_until_the_flight_lands(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const hooks = { onOpen: (id) => world.flyTo({ kind: "building", id }) };
const { world, model } = await make("s2-c-half", { layout: "phone", zoom: 0.25, hooks, prep: (m) => ({ ...m, interiors: {} }) });
const f = model.plan.buildings[0];
const s = onScreen(world, model, f);
mouse(world, s, "pointerdown", "touch"); mouse(world, s, "pointerup", "touch");
await run(2);
const flying = { to: world.flyingTo(), marks: marksOf(world), selected: selectedOf(world) };
await run(100, 16, 1);
console.log(JSON.stringify({ id: f.id, flying, landed: { to: world.flyingTo() ?? null, marks: marksOf(world) } }));
""")
    assert out["flying"]["to"] == out["id"] and out["flying"]["marks"] == [out["id"]], "the tapped building is marked while the camera flies to it"
    assert out["flying"]["selected"] == [], "the label's look follows the mouse and the focus only"
    assert out["landed"] == {"to": None, "marks": []}


TAPPED = r"""
const tapped = async (layout, act) => {
  let world, model;
  const hooks = { onOpen: (id) => world.flyTo({ kind: "building", id }) };
  ({ world, model } = await make("s2-c-half", { layout, zoom: layout === "phone" ? 0.25 : 0.5, hooks }));
  const f = model.plan.buildings[0];
  const s = onScreen(world, model, f);
  const type = layout === "phone" ? "touch" : "mouse";
  if (layout === "phone") { mouse(world, s, "pointerdown", type); mouse(world, s, "pointerup", type); }
  else world.flyTo({ kind: "building", id: f.id });
  const rows = [];
  for (let i = 0; i < 100; i++) {
    await run(1, 16, 2);
    if (i === 8 && act) { act(world); await run(1, 16, 1); }
    const to = world.flyingTo() ?? null, got = markBox(world), want = seenBox(world, model, f);
    const order = world.el.children.map((c) => c.attrs.class);
    rows.push({ i, to, marks: marksOf(world), a: world.stats().a, off: got ? Math.max(...got.map((v, k) => Math.abs(v - want[k]))) : 0,
      under: order.indexOf("wb-scr-02-bmark") < order.indexOf("wb-scr-02-labels") });
    if (to === null && i > 10) break;
  }
  return { id: f.id, rows };
};
"""


@needs_node
def test_a_ready_building_tapped_on_the_phone_keeps_its_corners_until_the_camera_lands(tmp_path):
    """W2-125: the interior fades in as the camera leaves 1/4, and the corners stay over it for the whole flight."""
    out = node(tmp_path, RIG + MARK + TAPPED + r"""
console.log(JSON.stringify(await tapped("phone")));
""")
    flight = [r for r in out["rows"] if r["to"] == out["id"]]
    assert len(flight) > 10 and any(r["a"] > 0 for r in flight), "the interior showed during the flight"
    for r in flight:
        assert r["marks"] == [out["id"]] and r["off"] <= 0.01 and r["under"], f"marked, on its building, under the names, in every frame of the flight: {r}"
    assert out["rows"][-1]["to"] is None and out["rows"][-1]["marks"] == [], "and not after the camera landed"


@needs_node
def test_a_flight_on_the_phone_that_is_cancelled_drops_the_corners_at_once(tmp_path):
    out = node(tmp_path, RIG + MARK + TAPPED + r"""
const acts = {
  drag: (w) => { fire(w.el, "pointerdown", { clientX: 200, clientY: 300, pointerType: "touch" }); fire(w.el, "pointermove", { clientX: 240, clientY: 330, pointerType: "touch" }); },
  pinch: (w) => { for (const [id, x] of [[1, 150], [2, 250]]) fire(w.el, "pointerdown", { pointerId: id, clientX: x, clientY: 300, pointerType: "touch" }); fire(w.el, "pointermove", { pointerId: 2, clientX: 300, clientY: 300, pointerType: "touch" }); },
  fit: (w) => w.fit(),
  back: (w) => w.backToCity(),
};
const out = {};
for (const [name, act] of Object.entries(acts)) out[name] = await tapped("phone", act);
console.log(JSON.stringify(out));
""")
    for name, got in out.items():
        before, after = [r for r in got["rows"] if r["i"] < 8], [r for r in got["rows"] if r["i"] >= 8]
        assert before and all(r["marks"] == [got["id"]] for r in before), (name, before[:3])
        assert after and all(r["marks"] == [] and r["to"] != got["id"] for r in after), (name, after[:3])


@needs_node
def test_on_the_desk_a_flight_to_a_ready_building_marks_it_only_while_its_outside_shows(tmp_path):
    out = node(tmp_path, RIG + MARK + TAPPED + r"""
console.log(JSON.stringify(await tapped("desk")));
""")
    shown = [r for r in out["rows"] if r["to"] == out["id"] and r["a"] > 0.01]  # the first frame's share is read after its mark was placed
    assert shown and all(r["marks"] == [] for r in shown), shown[:3]


@needs_node
def test_under_a_mouse_that_stands_still_the_building_is_read_again_when_the_camera_rests(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half");
const f = model.plan.buildings[0];
const s = onScreen(world, model, f);
mouse(world, s); await run(2);
const o = { id: f.id, at: marksOf(world) };
// the arrows carry the building away from under the mouse
// (the camera's reach ends a pan: the arrows that have room go on until the building has left)
for (const key of ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]) {
  for (let i = 0; i < 12; i++) world.keyPress({ key, preventDefault() {} }, null);
  await run(60, 16, 1);
  const h = world.pick(null, s);
  if (!(h && h.type === "building" && h.id === f.id)) break;
}
const hit = world.pick(null, s);
o.under = hit && hit.type === "building" ? hit.id : null; o.after = marksOf(world);
console.log(JSON.stringify(o));
""")
    assert out["at"] == [out["id"]]
    assert out["under"] != out["id"], "the pan moved the building away from the mouse"
    assert out["after"] == ([out["under"]] if out["under"] else []), "the mark is on what the mouse is over now"


@needs_node
def test_in_a_zoom_the_mark_follows_the_box_and_keeps_its_size_out_of_the_cameras_scale(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half", { prep: (m) => ({ ...m, interiors: {} }) });
const f = model.plan.buildings[0];
const s = onScreen(world, model, f);
mouse(world, s); await run(2);
const rows = [];
world.control.zoomStep(2, s.x, s.y);
for (let i = 0; i < 40; i++) { await run(1, 16, 1); rows.push({ zoom: world.control.camera.zoom, scale: world.control.camera.zoom / world.stats().p, got: markBox(world), want: seenBox(world, model, f), marks: marksOf(world) }); }
console.log(JSON.stringify({ id: f.id, rows }));
""")
    rows = out["rows"]
    assert any(abs(r["scale"] - 1) > 0.05 for r in rows), "the zoom was seen between two placed levels"
    assert rows[-1]["zoom"] > rows[0]["zoom"]
    for r in rows:
        assert r["marks"] == [out["id"]]
        assert all(abs(g - w) <= 0.01 for g, w in zip(r["got"], r["want"])), f"the mark is the box on the screen in every frame: {r}"


@needs_node
def test_a_long_name_leaves_the_corners_of_a_narrow_building_free_on_the_phone(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half", { layout: "phone", zoom: 0.25, prep: (m) => ({ ...m, projects: m.projects.map((q) => ({ ...q, name: "a name that is far too long for it" })) }) });
await run(2);
const rows = all(world.el, ".wb-scr-02-blabel").map((n) => ({ max: Number(n.style.props["max-width"].replace("px", "")), box: seenBox(world, model, model.plan.buildings.find((f) => f.id === n.attrs["data-project"])) }));
console.log(JSON.stringify(rows));
""")
    assert out
    for r in out:
        assert r["max"] <= r["box"][2] - 14, f"6 px of a corner and 1 px of its halo stay free at each end: {r}"


def test_the_buildings_brackets_stand_as_far_outside_as_an_agents():
    """The gap is the ring's own (blocks.css), 6 px outside the box it is put in: the building's mark is its box, and neither moves the ring nor clips it (the maintainer, 2026-12-22)."""
    mark = rule(".wb-scr-02-bmark")
    assert css_rule(".wb-blk-wp-ring", BLOCKS_CSS)["inset"] == "-6px"
    assert {k: mark[k] for k in ("position", "left", "top", "width", "height", "pointer-events")} == {
        "position": "absolute", "left": "var(--wb-x)", "top": "var(--wb-y)", "width": "var(--wb-w)", "height": "var(--wb-h)", "pointer-events": "none"}
    assert "overflow" not in mark and "z-index" not in mark, "its place in the document puts it over the world and under the names and the panels"


def test_the_world_keeps_its_names_under_the_pages_panels():
    """A name's z-index counts inside the world only: with no stacking context of its own, the world let a name (z 2) be drawn over the phone's bar and spend panel, which are z 2 and earlier in the page."""
    assert rule(".wb-scr-02-world")["isolation"] == "isolate"
    assert rule(".wb-scr-02-labels")["z-index"] == "2", "inside the world the names still stand over the camera's layer and the mark"


PLUS = r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
/** the world at its overview; `put` moves the middle of the free area to a place between or over two neighbours, `press` is the "+" button or the key */
const plus = async ({ layout = "desk", how = "button", put = null, from = 0, prep = null, far = 0 } = {}) => {
  // far: the camera in a corner of the reach, in a city of twenty projects, and the ones it shows there taken off the list
  const twenty = () => { const list = cityProjects(Array.from({ length: 20 }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {}); const plan = planOf(list); return { projects: list, plan, facades: facadesOf(plan, list), interiors: {} }; };
  const { world, model } = await make("s3-c-world", { layout, given: null, ...(far ? { prep: (m) => Object.assign(m, twenty()) } : {}) });
  const c = world.control.camera;
  for (let i = 0; i < from; i++) { world.zoomBy(1); await run(40, 16, 2); }
  const boxOfF = (f) => buildingBox(f, model.facades[f.id].floors);
  const middle = () => ({ x: c.x + (c.insets.left - c.insets.right) / 2 / c.zoom, y: c.y + (c.insets.top - c.insets.bottom) / 2 / c.zoom });
  /** how far each building's box is from the middle of the free area (0: the middle is on it) */
  const distances = () => { const m = middle(); return model.plan.buildings.map((f) => { const b = boxOfF(f); return Math.hypot(Math.max(b.x - m.x, 0, m.x - b.x - b.w), Math.max(b.y - m.y, 0, m.y - b.y - b.h)); }); };
  // the first two neighbours of a row: the west one is the earlier in the plan
  const pair = model.plan.buildings.flatMap((p) => model.plan.buildings.filter((q) => q.y === p.y && q.x > p.x).map((q) => [p, q]))[0] || null;
  let placed = null;
  if (put) {
    const [p, q] = pair, y = p.y + p.h / 2;
    const want = put === "over" ? { x: q.x + q.w / 2, y } : { x: p.x + p.w + (put === "tie" ? (q.x - p.x - p.w) / 2 : q.x - p.x - p.w - 80), y };
    const m = middle(); c.x += want.x - m.x; c.y += want.y - m.y; c.clamp();
    const got = middle(), d = distances();
    placed = { miss: Math.hypot(got.x - want.x, got.y - want.y), west: model.plan.buildings.indexOf(p), east: model.plan.buildings.indexOf(q), d: [d[model.plan.buildings.indexOf(p)], d[model.plan.buildings.indexOf(q)]], on: d.filter((v) => v === 0).length };
  }
  if (prep) prep(model);
  if (far) { c.x = far * 1e7; c.y = far * 1e7; c.clamp(); }
  const meets = (f) => { const b = buildingBox(f, model.facades[f.id].floors), w = c.viewW / c.zoom / 2, h = c.viewH / c.zoom / 2; return b.x < c.x + w && b.x + b.w > c.x - w && b.y < c.y + h && b.y + b.h > c.y - h; };
  if (far) for (let k = model.plan.buildings.length - 1; k >= 0; k--) if (meets(model.plan.buildings[k])) model.plan.buildings.splice(k, 1);
  const inView = far ? model.plan.buildings.filter(meets).length : null;
  const left = model.plan.buildings.length;
  const before = { x: c.x, y: c.y, zoom: c.zoom, low: c.lowest() };
  if (how === "wheel") fire(world.el, "wheel", { clientX: c.viewW / 2, clientY: c.viewH / 2, deltaY: -120, deltaMode: 0, ctrlKey: false });
  else if (how === "key") world.keyPress({ key: "+", preventDefault() {} });
  else if (how === "minus") world.zoomBy(-1);
  else world.zoomBy(1);
  const ends = [];
  for (let i = 0; i < 40; i++) { await run(1, 16, 2); if (c.anim) ends.push(c.anim.tz); }
  const at = (f) => { const b = buildingBox(f, model.facades[f.id].floors), z = c.zoom, v = c.centerFor(b.x + b.w / 2, b.y + b.h / 2, z), want = c.clampedAt(v.x, v.y, z); return Math.hypot(c.x - want.x, c.y - want.y); };
  const off = (model.plan.buildings || []).map(at);
  const seen = (model.plan.buildings || []).map((f) => { const b = buildingBox(f, model.facades[f.id].floors), p = c.worldToScreen(b.x + b.w / 2, b.y + b.h / 2), i = c.insets; return p.x >= i.left && p.x <= c.viewW - i.right && p.y >= i.top && p.y <= c.viewH - i.bottom; });
  /* where the screen's middle would leave the camera: today's "+" */
  return { inView, left, placed, before, after: { x: c.x, y: c.y, zoom: c.zoom }, ends: [...new Set(ends)], off, seen, moved: Math.hypot(c.x - before.x, c.y - before.y) };
};
"""


PLUS_CASES = {"button": '{ put: "near" }', "key": '{ put: "near", how: "key" }', "over": '{ put: "over" }', "tie": '{ put: "tie" }'}


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
@pytest.mark.parametrize("case", PLUS_CASES)
def test_plus_from_the_overview_goes_to_the_building_nearest_the_middle_on_the_desk_and_on_the_phone(tmp_path, case, layout):
    """W2-126 and W2-157: one rule for both sizes. Neighbours in a row stand 384 px apart with a garden between: the middle is put 80 px west of the east one (button and
    key), on the east one (over) or half-way (tie)."""
    got = node(tmp_path, RIG + MARK + PLUS + r"""
console.log(JSON.stringify(await plus({ ...@CASE@, layout: "@LAYOUT@" })));
""".replace("@CASE@", PLUS_CASES[case]).replace("@LAYOUT@", layout))
    placed = got["placed"]
    west, east = placed["west"], placed["east"]
    assert placed["miss"] <= 1 and west < east, f"the middle of the free area is where the case puts it: {got}"
    assert got["before"]["zoom"] == got["before"]["low"] and got["after"]["zoom"] == 2 * got["before"]["zoom"], got
    assert got["ends"] == [got["after"]["zoom"]], "one movement, the level held to its end (W2-104)"
    if case in ("button", "key"):
        assert placed["on"] == 0 and placed["d"][1] < placed["d"][0], f"the middle is over no building, nearer the east one: {got}"
        want = east
    elif case == "over":
        assert placed["d"][1] == 0, got
        want = east
    else:
        assert placed["on"] == 0 and abs(placed["d"][0] - placed["d"][1]) < 1, got
        want = west   # a tie: the plan's order
    assert got["off"][want] <= 0.01 and got["seen"][want], f"the building is in the middle of the free area, as far as the city's reach allows, and in view: {got}"


ELSEWHERE_CASES = {"above": "{ from: 1 }", "minus": '{ how: "minus" }', "wheel": '{ how: "wheel" }', "none": "{ prep: (m) => m.plan.buildings.splice(0) }", "far": "{ far: 1 }", "far-other": "{ far: -1 }"}


@needs_node
@pytest.mark.parametrize("case", ELSEWHERE_CASES)
def test_plus_elsewhere_and_in_a_city_with_no_project_is_as_before(tmp_path, case):
    got = node(tmp_path, RIG + MARK + PLUS + r"""
console.log(JSON.stringify(await plus(@CASE@)));
""".replace("@CASE@", ELSEWHERE_CASES[case]))
    assert got["after"]["zoom"] == (1 if case == "minus" else 2) * got["before"]["zoom"], got
    if case.startswith("far"):
        assert got["inView"] == 0 and got["left"] >= 1, f"no building is in view, and there are others elsewhere: {got}"
    # a zoom about the screen's middle leaves the camera where it was, when the edge does not push it
    assert got["moved"] <= 0.5, got



# --- CL5, review round 1 -----------------------------------------------------------------------------------------------------------------------------------------
HOVERED = r"""
const bareMake = (opts = {}) => make("s3-c-world", { prep: (m) => ({ ...m, interiors: {} }), ...opts });
const drag = (w, from, to) => { mouse(w, from, "pointerdown"); mouse(w, to); };
const wheel = (w, s, deltaY = -120) => fire(w.el, "wheel", { clientX: s.x, clientY: s.y, deltaY, deltaMode: 0, ctrlKey: false });
const under = (w, s) => { const hit = w.pick(null, s); return hit ? hit.project || hit.id : null; };
const listed = (id) => (id ? [id] : []);
/** a point of the screen over the ground: over no building, now */
const ground = (w) => { for (let y = 100; y < 700; y += 20) for (let x = 340; x < 1400; x += 40) if (!under(w, { x, y })) return { x, y }; return null; };
"""


@needs_node
def test_the_mark_is_placed_with_the_cameras_layer_before_any_frame_is_drawn(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s2-c-half");
const f = model.plan.buildings[0];
mouse(world, onScreen(world, model, f)); await run(2);
const before = markBox(world);
world.control.input.panBy(-12, 8);
console.log(JSON.stringify({ before, got: markBox(world), want: seenBox(world, model, f) }));
""")
    assert out["want"] != out["before"], "the pan moved the building"
    assert all(abs(g - w) <= 0.01 for g, w in zip(out["got"], out["want"])), f"the corners move with the layer, not a frame after it: {out}"


@needs_node
def test_a_resize_under_a_still_mouse_reads_the_building_again(tmp_path):
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await make("s2-c-overview", { given: null });
const f = model.plan.buildings[0];
const s = onScreen(world, model, f, 0.95, 0.5);
mouse(world, s); await run(2);
const at = () => { const t = world.stats(); return [t.x, t.y, t.zoom]; };
const o = { id: f.id, marks: marksOf(world), at: at() };
world.setMeasure(() => ({ ...DESK_MEASURE, w: DESK_MEASURE.w - 340, insets: { ...DESK_MEASURE.insets } }));
await run(80, 16, 1);
console.log(JSON.stringify({ ...o, then: at(), under: under(world, s), after: marksOf(world) }));
""")
    assert out["marks"] == [out["id"]]
    assert out["then"] == out["at"], "only the view's size changed"
    assert out["under"] != out["id"], "the building left the mouse"
    assert out["after"] == ([out["under"]] if out["under"] else [])


@needs_node
def test_a_drag_forgets_the_mouses_place_and_a_wheel_step_after_it_gives_it_again_but_not_during_it(tmp_path):
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await bareMake();
const f = model.plan.buildings[0];
const s = onScreen(world, model, f);
mouse(world, s); await run(2);
const o = { id: f.id, hovered: marksOf(world) };
const to = { x: s.x, y: s.y - 420 };
drag(world, s, to); await run(20, 16, 1);
o.underStart = under(world, s); o.dragging = marksOf(world);
// a wheel step while the button is held gives no place
wheel(world, ground(world)); await run(80, 16, 1);
o.wheelInDrag = marksOf(world); o.underInDrag = under(world, s);
mouse(world, to, "pointerup"); await run(40, 16, 1);
o.released = marksOf(world);
const g = ground(world);
wheel(world, g); await run(80, 16, 1);
o.wheelAfter = marksOf(world); o.underGround = under(world, g);
console.log(JSON.stringify(o));
""")
    assert out["hovered"] == [out["id"]] and out["underStart"] != out["id"] and out["underInDrag"] != out["id"], "the drag carried the building from where the mouse was seen"
    assert out["dragging"] == [out["id"]] and out["wheelInDrag"] == [out["id"]] and out["released"] == [out["id"]], out
    assert out["underGround"] is None and out["wheelAfter"] == [], "a wheel step says where the mouse is: over the ground, no building"


@needs_node
def test_a_new_plan_reads_again_what_the_mouse_is_over(tmp_path):
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await make("s2-c-half");
const f = model.plan.buildings[0];
const s = onScreen(world, model, f);
mouse(world, s); await run(2);
const at = () => { const t = world.stats(); return [t.x, t.y, t.zoom]; };
const o = { id: f.id, marks: marksOf(world), at: at() };
world.set({ ...model, plan: { ...model.plan, buildings: model.plan.buildings.map((q) => (q.id === f.id ? { ...q, x: q.x + 2400 } : q)) } });
await run(20, 16, 1);
console.log(JSON.stringify({ ...o, then: at(), under: under(world, s), after: marksOf(world) }));
""")
    assert out["marks"] == [out["id"]]
    assert out["then"] == out["at"], "the camera did not move"
    assert out["under"] != out["id"] and out["after"] == ([out["under"]] if out["under"] else [])


@needs_node
def test_in_a_move_the_building_under_the_mouse_is_not_read_again_until_the_camera_rests(tmp_path):
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await bareMake();
const f = model.plan.buildings[0];
const s = onScreen(world, model, f, 0.02, 0.5);
mouse(world, s); await run(2);
const o = { id: f.id, at: marksOf(world), rows: [] };
world.zoomBy(-1);
for (let i = 0; i < 80; i++) { await run(1, 16, 1); if (world.control.camera.animating) o.rows.push({ under: under(world, s), marks: marksOf(world) }); }
await run(20, 16, 1);
console.log(JSON.stringify({ ...o, after: marksOf(world), under: under(world, s) }));
""")
    assert out["at"] == [out["id"]]
    assert any(r["under"] != out["id"] for r in out["rows"]), "the move carried the building from under the mouse"
    assert all(r["marks"] == [out["id"]] for r in out["rows"]), "the mark holds through the move"
    assert out["under"] != out["id"] and out["after"] == ([out["under"]] if out["under"] else [])


@needs_node
def test_the_labels_edge_goes_where_the_corners_go_when_the_mouse_is_in_an_open_building(tmp_path):
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await make("s3-c-world", { prep: (m) => ({ ...m, interiors: Object.fromEntries(Object.entries(m.interiors).slice(0, 1)) }) });
const [f, g] = model.plan.buildings;
// pan so that the building north of the open one, and its name, are on the screen too
world.control.input.panBy(0, 260); await run(40, 16, 1);
mouse(world, onScreen(world, model, f, 0.5, 0.2)); await run(4);
const o = { f: f.id, g: g.id, open: model.plan.buildings.filter((q) => world.interiorOf(q.id)).map((q) => q.id), alone: { marks: marksOf(world), edge: selectedOf(world) } };
fire(entryOf(world, model.projects.find((x) => x.id === g.id).name), "focus"); await run(4);
console.log(JSON.stringify({ ...o, both: { marks: marksOf(world), edge: selectedOf(world) } }));
""")
    assert out["open"] == [out["f"]]
    assert out["alone"] == {"marks": [], "edge": [out["f"]]}, "nothing else is marked: the open building's label keeps the edge"
    assert out["both"] == {"marks": [out["g"]], "edge": [out["g"]]}


@needs_node
def test_an_open_building_focused_by_the_keyboard_keeps_its_labels_edge(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s3-c-world");
const f = model.plan.buildings[0];
const entry = entryOf(world, model.projects.find((x) => x.id === f.id).name);
const o = { id: f.id, open: Boolean(world.interiorOf(f.id)) };
fire(entry, "focus"); await run(4);
o.focus = { marks: marksOf(world), edge: selectedOf(world) };
fire(entry, "blur"); await run(4);
console.log(JSON.stringify({ ...o, blur: selectedOf(world) }));
""")
    assert out["open"]
    assert out["focus"] == {"marks": [], "edge": [out["id"]]}, "no corners over an open building, and its name still says where the keyboard is"
    assert out["blur"] == []


@needs_node
def test_with_two_open_buildings_the_labels_edge_goes_to_the_one_under_the_mouse_and_not_to_the_keyboards(tmp_path):
    """Neither outside is drawn, so no corners: the order of the two is all that says where the edge goes."""
    out = node(tmp_path, RIG + MARK + HOVERED + r"""
const { world, model } = await make("s3-c-world");
const [f, g] = model.plan.buildings;
world.control.input.panBy(0, 260); await run(40, 16, 1);
mouse(world, onScreen(world, model, f, 0.5, 0.2)); await run(4);
fire(entryOf(world, model.projects.find((x) => x.id === g.id).name), "focus"); await run(4);
console.log(JSON.stringify({ f: f.id, open: [f, g].map((b) => Boolean(world.interiorOf(b.id))), marks: marksOf(world), edge: selectedOf(world), named: all(world.el, ".wb-scr-02-blabel").map((n) => n.attrs["data-project"]), g: g.id }));
""")
    assert out["open"] == [True, True] and {out["f"], out["g"]} <= set(out["named"]), out
    assert out["marks"] == [] and out["edge"] == [out["f"]], out


# --- review round 3, L1: a double tap or click on empty ground goes to the overview -----------------------------------------------------------------------------------------


@needs_node
def test_a_double_tap_or_click_on_empty_ground_goes_to_the_overview_and_one_on_a_building_opens_it(tmp_path):
    out = node(tmp_path, RIG + SPY + FINGERS + r"""
const rows = [];
for (const layout of ["desk", "phone"]) {
  const opened = [];
  const { world } = await make("fit", { layout, given: null, hooks: { onOpen: (id) => opened.push(id) } });
  const c = world.control.camera, lowest = c.lowest();
  const find = (want) => { for (let y = 120; y < c.viewH - 120; y += 20) for (let x = 20; x < c.viewW - 20; x += 20) { const h = world.pick(world.el, { x, y }); if (want(h)) return { x, y }; } return null; };
  const twice = async (at) => {
    if (layout === "desk") fire(world, "dblclick", { pointerType: "mouse", clientX: at.x, clientY: at.y });
    else for (let i = 0; i < 2; i++) { fire(world, "pointerdown", { pointerId: 1, clientX: at.x, clientY: at.y }); fire(world, "pointerup", { pointerId: 1, clientX: at.x, clientY: at.y }); await run(2, 30, 1); }
    await run(90, 16, 2);
  };
  while (c.zoom < 1) { world.zoomBy(1); await run(60, 16, 2); }
  const ground = find((h) => !h), from = c.zoom;
  if (ground) await twice(ground);
  const after = c.zoom;
  while (c.zoom < 1) { world.zoomBy(1); await run(60, 16, 2); }
  const building = find((h) => h && h.type === "building"), before = opened.length;
  if (building) await twice(building);
  rows.push({ layout, ground: Boolean(ground), building: Boolean(building), from, after, lowest, opened: opened.length > before });
  world.dispose();
}
console.log(JSON.stringify(rows));
""")
    for r in out:
        assert r["ground"] and r["building"] and r["from"] > r["lowest"], f"the two points were found, above the overview: {r}"
        assert r["after"] == r["lowest"], f"on empty ground: the overview: {r}"
        assert r["opened"], f"on a building: it is opened, as before: {r}"


# --- presses while the camera is still moving (CW6b review) ----------------------------------------------------------------------------------------------------------------

#: the desk at its overview, the route the world is told and a settle: `still` waits for the camera to land and for the focus to be read
PRESSED = r"""
let route = null;
const { world, model } = await make("s3-c-world", { layout: "LAYOUT", given: null, hooks: { onFocus: (id) => { route = id; } } });
const c = world.control.camera;
const still = async () => { for (let i = 0; i < 200 && (c.anim || world.flyingTo() !== undefined); i++) await run(1, 16, 1); await run(40, 16, 1); };
"""


@needs_node
def test_a_second_and_third_plus_in_the_move_go_on_towards_the_same_building_at_every_gap(tmp_path):
    out = node(tmp_path, RIG + MARK + PRESSED.replace("LAYOUT", "desk") + r"""
const rows = [];
/* gaps in ms; [] is one press. A double click on the button is two presses some 100 ms apart */
for (const gaps of [[0], [50], [100], [150], [250], [350], [0, 0], [120, 120]]) {
  world.fit(); route = null; await still();
  world.zoomBy(1);
  for (const gap of gaps) { if (gap) await run(1, gap, 2); world.zoomBy(1); }
  await still();
  const off = model.plan.buildings.map((f) => { const b = buildingBox(f, model.facades[f.id].floors), v = c.centerFor(b.x + b.w / 2, b.y + b.h / 2, c.zoom), want = c.clampedAt(v.x, v.y, c.zoom); return [Math.hypot(c.x - want.x, c.y - want.y), f.id]; }).sort((a, b) => a[0] - b[0])[0];
  rows.push({ gaps, off: off[0], id: off[1], route, focus: world.focus(), z: c.zoom });
}
console.log(JSON.stringify(rows));
""")
    assert len({r["id"] for r in out}) == 1, f"every run ends on the same building: {out}"
    for r in out:
        assert r["z"] == (1, 2, 3)[len(r["gaps"])] and r["off"] <= 0.01, f"one level a press, centred on the building: {r}"
        assert r["route"] == r["focus"] == (r["id"] if r["z"] >= 1 else None), r


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
def test_a_press_during_the_flight_to_a_building_leaves_the_route_with_what_is_shown(tmp_path, layout):
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", layout) + r"""
const id = model.plan.buildings[0].id;
/* a click on a building as the mount answers it: the route is its, and a flight starts unless the camera is there or on its way */
const click = () => { if (route === id) return false; route = id; world.flyTo({ kind: "building", id }); return true; };
const rows = [];
for (const [how, act] of [["0", () => world.keyPress({ key: "0", preventDefault() {} }, null)], ["fit", () => world.fit()], ["-", () => world.zoomBy(-1)], ["+", () => world.zoomBy(1)]]) {
  world.fit(); route = null; await still();
  click(); await run(1, 120, 2);
  const mid = world.flyingTo();
  act(); await still();
  const inside = model.plan.buildings.find((f) => c.x >= f.x && c.x < f.x + f.w && c.y >= f.y && c.y < f.y + f.h);
  const row = { how, mid, z: c.zoom, inside: inside ? inside.id : null, route, focus: world.focus() };
  if (how === "0" || how === "fit") { row.again = click(); await still(); row.there = world.focus() === id; }
  rows.push(row);
}
console.log(JSON.stringify({ id, rows }));
""")
    for r in out["rows"]:
        assert r["mid"] == out["id"], f"the press is in the flight: {r}"
        assert r["route"] == r["focus"], r
        below = r["z"] < (1 if layout == "desk" else 0.5)
        assert r["route"] is None if below else r["inside"] in (None, r["route"]), f"the route is what is shown: {r}"
        if r["how"] in ("0", "fit"):
            assert r["route"] is None and r["again"] and r["there"], f"the whole city, and the same building flies again: {r}"


# --- rules the review's mutations found no test for (CW6b) ------------------------------------------------------------------------------------------------------------------


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
def test_a_plus_in_a_flight_to_a_building_goes_on_to_where_the_flight_ends(tmp_path, layout):
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", layout) + r"""
const f = model.plan.buildings[model.plan.buildings.length - 1];
world.flyTo({ kind: "building", id: f.id }); await still();
const landed = { x: c.x, y: c.y, z: c.zoom };
const rows = [];
/* gaps in ms from the flight's start to the press, and between the presses */
for (const gaps of [[0], [120], [300], [0, 0], [120, 120]]) {
  world.fit(); route = null; await still();
  route = f.id; world.flyTo({ kind: "building", id: f.id });
  for (const gap of gaps) { if (gap) await run(1, gap, 2); world.zoomBy(1); }
  await still();
  const i = c.insets, mid = (z, x, y) => [x + (i.left - i.right) / 2 / z, y + (i.top - i.bottom) / 2 / z];
  const [ax, ay] = mid(c.zoom, c.x, c.y), [bx, by] = mid(landed.z, landed.x, landed.y);
  rows.push({ gaps, up: c.zoom - landed.z, off: Math.hypot(ax - bx, ay - by), route, focus: world.focus() });
}
console.log(JSON.stringify({ id: f.id, landed, rows }));
""")
    for r in out["rows"]:
        assert r["up"] > 0 and r["off"] <= 1, f"a level further in on the same place: {r}"
        assert r["route"] == r["focus"] == out["id"], r


@needs_node
def test_a_plus_in_any_other_move_zooms_about_the_middle(tmp_path):
    """"0" from somewhere else is a move with no place of its own: a "+" in it is the camera's own step, whether or not a "+" started a move before."""
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", "desk") + r"""
const rows = [];
const middle = async (label) => { const x = c.x, y = c.y; world.keyPress({ key: "0", preventDefault() {} }, null); world.zoomBy(1); await still(); rows.push({ label, moved: Math.hypot(c.x - x, c.y - y) }); };
world.control.input.panBy(400, 300); await still();
await middle("after a drag at the lowest level");
world.fit(); await still();
world.zoomBy(1); await still(); world.zoomBy(1); await still();
await middle("after two \"+\"");
console.log(JSON.stringify(rows));
""")
    for r in out:
        assert r["moved"] <= 0.5, r


@needs_node
def test_the_whole_city_forgets_an_agent_the_flight_to_which_it_ended(tmp_path):
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", "desk") + r"""
const f = model.plan.buildings[0];
world.flyTo({ kind: "agent", project: f.id, agent: "ada" }); await run(1, 16, 2);
world.fit(); await still();
world.control.flyTo({ kind: "building", id: f.id }, { animate: false });          // the camera alone: the world's own flight would forget the agent itself
await still();
const after = world.followingKey();
console.log(JSON.stringify({ after, mounted: Boolean(world.interiorOf(f.id)) }));
""")
    assert out["mounted"] and out["after"] is None, out


@needs_node
def test_a_minus_in_the_flight_to_an_agent_ends_the_wish_to_follow_it(tmp_path):
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", "phone") + r"""
const f = model.plan.buildings[0];
world.flyTo({ kind: "agent", project: f.id, agent: "ada" }); await run(1, 120, 2);
world.zoomBy(-1); await still();
const out = { before: c.zoom };
world.zoomBy(1); await still(); await run(60, 16, 1);
console.log(JSON.stringify({ ...out, after: c.zoom, following: world.followingKey(), levels: c.levels() }));
""")
    levels = out["levels"]
    assert out["following"] is None and levels.index(out["after"]) == levels.index(out["before"]) + 1, out


@needs_node
def test_in_a_zoom_the_names_wait_for_the_frame_that_draws_them(tmp_path):
    """A trackpad's pinch writes the camera's layer at once: the names keep their places until the frame draws them at the new widths (W2-131)."""
    out = node(tmp_path, RIG + MARK + r"""
const { world } = await make("s3-c-world", { given: null });
const at = () => all(world.el, ".wb-blk-wp-blabel").map((n) => [n.style.props["--wb-x"], n.style.props["--wb-y"]]);
const before = at(), zoom = world.control.camera.zoom;
fire(world.el, "wheel", { clientX: 100, clientY: 100, deltaY: -20, deltaMode: 0, ctrlKey: true });
const inTheEvent = at();
await run(2);
console.log(JSON.stringify({ before, inTheEvent, after: at(), zoomed: world.control.camera.zoom / zoom }));
""")
    assert out["before"] and out["zoomed"] > 1.1, out
    assert out["inTheEvent"] == out["before"] and out["after"] != out["before"], out


@needs_node
def test_on_the_phone_the_mark_is_on_the_building_the_flight_goes_to_and_not_the_pointed_one(tmp_path):
    out = node(tmp_path, RIG + MARK + r"""
const { world, model } = await make("s3-c-world", { layout: "phone", given: null });
const [a, b] = model.plan.buildings;
mouse(world, onScreen(world, model, a));
await run(4);
const still = marksOf(world);
world.flyTo({ kind: "building", id: b.id });
await run(2);
console.log(JSON.stringify({ a: a.id, b: b.id, still, flying: marksOf(world) }));
""")
    assert out["still"] == [out["a"]] and out["flying"] == [out["b"]], out


@needs_node
def test_a_step_towards_a_building_at_the_citys_edge_is_one_straight_move_to_where_it_lands(tmp_path):
    """A point beyond the edge: the move's end is clamped before the move starts, so that it neither runs into the edge half way nor names a place it cannot reach."""
    out = node(tmp_path, RIG + PRESSED.replace("LAYOUT", "desk") + r"""
world.zoomBy(1); await still();
const from = { x: c.x, y: c.y };
world.control.stepTowards(1, -1e6, c.y + 100);
world.control.camera.anim.dur = 400;
const named = { x: c.anim.tx, y: c.anim.ty }, path = [];
for (let i = 0; i < 40 && c.anim; i++) { await run(1, 16, 1); path.push([c.x, c.y]); }
const to = { x: c.x, y: c.y };
const share = path.map(([x, y]) => [(x - from.x) / (to.x - from.x), (y - from.y) / (to.y - from.y)]);
console.log(JSON.stringify({ named, to, share }));
""")
    assert abs(out["named"]["x"] - out["to"]["x"]) <= 0.5 and abs(out["named"]["y"] - out["to"]["y"]) <= 0.5, out
    assert len(out["share"]) > 3 and all(abs(a - b) <= 0.02 for a, b in out["share"]), f"x and y go together: {out}"


# --- M2: what is painted first ---------------------------------------------------------------------------------------------------------------------------------
FIRST = r"""
import { cityProjects, planOf, facadesOf } from "@JS@/app/models/city.js";
const LAYOUT = "@LAYOUT@";
if (LAYOUT === "phone") DPR.v = 3;
const sp = spy();
const list = cityProjects(Array.from({ length: 12 }, (_, i) => ({ id: `p${i}`, name: `P${i}`, config: { accepted: true } })), {});
const plan = planOf(list);
const base = worldView("fit", LAYOUT).model;
const model = { ...base, projects: list, plan, facades: facadesOf(plan, list), interiors: {} };
const world = createWorld({ layout: LAYOUT, painter: sp.painter, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, given: null, measure: measureOf(LAYOUT) });
const c = () => world.control.camera;
const settle = async () => { for (let i = 0, calm = 0; i < 2000 && calm < 40; i++) { await run(1, 16, 1); const s = world.stats(); calm = !s.jobs && !s.uploads && !s.halves && !c().anim ? calm + 1 : 0; } };
const tiles = (from = 0) => sp.log.jobs.slice(from).filter((j) => j.kind === "ground" || j.kind === "low");
const viewOf = () => { const k = c(); return { x0: k.x - k.viewW / 2 / k.zoom, y0: k.y - k.viewH / 2 / k.zoom, x1: k.x + k.viewW / 2 / k.zoom, y1: k.y + k.viewH / 2 / k.zoom }; };
const area = (a, v) => Math.max(0, Math.min(a.x + a.w, v.x1) - Math.max(a.x, v.x0)) * Math.max(0, Math.min(a.y + a.h, v.y1) - Math.max(a.y, v.y0));
"""

AHEAD = r"""
world.flyTo({ kind: "building", id: "p1" }, { animate: false });   // a direct link: the overview has painted nothing
sp.log.hold = 200;   // the overview's own tiles are asked and never answered
world.set(model);
await settle();
const idle = () => tiles().filter((j) => j.pr >= 200);
const one = { asked: idle().length, level: c().zoom, low: c().lowest(), bytes: world.stats().bytes };
const before = sp.log.cancels.length;
world.control.input.panBy(40, 0);
await run(2, 16, 1);
const moved = { cancelled: sp.log.cancels.slice(before).includes(idle()[0]?.id), asked: idle().length };
sp.log.release();
await settle();
const all_ = { asked: idle().length, jobs: world.stats().jobs, bytes: world.stats().bytes };
const from = sp.log.jobs.length;
world.fit();
let holes = 0;
for (let i = 0, after = 0; i < 300 && after < 10; i++) { await run(1, 16, 1); if (!c().anim) { after += 1; if (world.stats().unpainted) holes += 1; } }
const out = { one, moved, all: all_, holes, view: tiles(from).filter((j) => j.pr < 100).length, zoom: c().zoom };
console.log(JSON.stringify(out));
"""


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
def test_at_rest_inside_a_building_the_overviews_tiles_are_painted_last_one_at_a_time_so_the_way_out_finds_them(tmp_path, layout):
    """M2a: once the view and its ring are in, the overview's own tiles are asked at the lowest priority, one at a time (a hidden tab draws no frame and so asks no
    more), inside the tile budget; the person's next move cancels the one in the queue; the way out then asks no tile of its view from the Worker."""
    out = node(tmp_path, RIG + SPY + FIRST.replace("@LAYOUT@", layout) + AHEAD)
    one, moved = out["one"], out["moved"]
    assert one["level"] > one["low"] and one["asked"] == 1, f"one tile of the overview is in the air, never a queue of them: {out}"
    assert moved["cancelled"] and moved["asked"] == 1, f"the move cancels it and asks no other: {out}"
    assert out["all"]["asked"] >= 2 and out["all"]["jobs"] == 0, f"at rest they are all painted, and then nothing is asked: {out}"
    assert out["all"]["bytes"] <= {"desk": 96, "phone": 48}[layout] * 1048576, out
    assert out["zoom"] == one["low"] and out["holes"] == 0 and out["view"] == 0, f"the way out finds its view painted: {out}"


ORDER = r"""
const busyModel = { ...model, interiors: worldView("s3-c-world", LAYOUT).model.interiors };
world.set(busyModel);
await settle();
const v = viewOf();
const run_ = plan.buildings.filter((f) => area(f, v) >= 0.5 * f.w * f.h);
const meetsRun = (j) => { const side = 512 / j.m, box = { x0: j.tx * side, y0: j.ty * side, x1: (j.tx + 1) * side, y1: (j.ty + 1) * side }; return run_.some((f) => area(f, box) > 0); };
const seen = (j) => { const side = 512 / j.m; return area({ x: j.tx * side, y: j.ty * side, w: side, h: side }, v) / side / side; };
const view = tiles().filter((j) => j.pr < 100);
const classes = [view.filter(meetsRun), view.filter((j) => !meetsRun(j) && seen(j) >= 0.2), view.filter((j) => !meetsRun(j) && seen(j) < 0.2)].map((l) => l.map((j) => j.pr));
const facades = sp.log.jobs.filter((j) => j.kind === "facade").map((j) => j.pr);
const inView = plan.buildings.filter((f) => area(f, v) > 0).length;
const interiors = sp.log.jobs.filter((j) => j.kind === "interior" || j.kind === "occluders").map((j) => j.pr);
console.log(JSON.stringify({ classes, facades, inView, interiors, run: run_.length }));
"""


@needs_node
@pytest.mark.parametrize("layout", ["desk", "phone"])
def test_opening_the_city_paints_the_tiles_of_its_run_first_and_a_sliver_last_and_nothing_unseen_at_once(tmp_path, layout):
    """M2 b to d: at the overview the tiles that meet a building at least half seen go first, then the rest of the view, then what less than a fifth of is in view;
    a facade goes at once only where the view will rest, and no interior does, for this level shows none."""
    out = node(tmp_path, RIG + SPY + FIRST.replace("@LAYOUT@", layout) + ORDER)
    first, rest, sliver = out["classes"]
    assert out["run"] >= 1 and first, out
    order = [first, rest, sliver]
    for i in range(3):
        for j in range(i + 1, 3):
            assert not order[i] or not order[j] or max(order[i]) < min(order[j]), f"the tiles of the run, then the rest of the view, then the slivers: {out}"
    assert out["facades"].count(0) == out["inView"] and set(out["facades"]) <= {0, 50}, f"a facade out of the view is asked behind it: {out}"
    assert out["interiors"] and min(out["interiors"]) >= 50, f"the overview shows no interior: {out}"


SLIVER_VIEW = r"""
const make_ = (given) => {
  const spied = spy();
  const w = createWorld({ layout: LAYOUT, painter: spied.painter, service: spied.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, given, measure: measureOf(LAYOUT) });
  w.set(model);
  return { w, spied };
};
// the overview's own place, then the same level panned until a sliver of the view stands nearer its centre than a whole tile that meets no building of the run
const home = make_(null);
await run(10, 16, 2);
const k = home.w.control.camera, z = k.zoom, at0 = { x: k.x, y: k.y };
let found = null;
for (let step = 1; step < 60 && !found; step++) for (const [sx, sy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
  const m = make_({ zoom: z, ox: k.viewW / 2 - (at0.x + sx * step * 64) * z, oy: k.viewH / 2 - (at0.y + sy * step * 64) * z });
  await run(3, 16, 1);
  const c = m.w.control.camera, v = { x0: c.x - c.viewW / 2 / z, y0: c.y - c.viewH / 2 / z, x1: c.x + c.viewW / 2 / z, y1: c.y + c.viewH / 2 / z };
  const shown = plan.buildings.filter((f) => area(f, v) >= 0.5 * f.w * f.h);
  const view = m.spied.log.jobs.filter((j) => (j.kind === "ground" || j.kind === "low") && j.pr < 100).map((j) => {
    const side = 512 / j.m, box = { x: j.tx * side, y: j.ty * side, w: side, h: side };
    const run_ = shown.some((f) => area(f, { x0: box.x, y0: box.y, x1: box.x + side, y1: box.y + side }) > 0);
    return { pr: j.pr, run: run_, seen: area(box, v) / side / side, far: Math.hypot(box.x + side / 2 - c.x, box.y + side / 2 - c.y) };
  });
  const whole = view.filter((t) => !t.run && t.seen >= 0.2), sliver = view.filter((t) => !t.run && t.seen < 0.2);
  if (whole.length && sliver.length && Math.min(...sliver.map((t) => t.far)) < Math.max(...whole.map((t) => t.far))) { found = { whole: whole.map((t) => t.pr), sliver: sliver.map((t) => t.pr) }; break; }
  m.w.dispose();
}
console.log(JSON.stringify(found));
"""


@needs_node
def test_a_sliver_goes_after_a_whole_tile_even_where_it_is_nearer_the_centre(tmp_path):
    out = node(tmp_path, RIG + SPY + FIRST.replace("@LAYOUT@", "desk") + SLIVER_VIEW)
    assert out, "no panned view has a sliver nearer the centre than a whole tile outside the run: the case is not there to test"
    assert max(out["whole"]) < min(out["sliver"]), out


HELD = r"""
const fire = (type) => { for (const fn of (world.el.listeners && world.el.listeners[type]) || []) fn({ target: world.el, button: 0, pointerId: 7, pointerType: "mouse", clientX: 5, clientY: 5, preventDefault() {}, stopPropagation() {} }); };
world.flyTo({ kind: "building", id: "p1" }, { animate: false });
sp.log.hold = 200;
world.set(model);
await settle();
const idle = () => tiles().filter((j) => j.pr >= 200);
const before = { asked: idle().length };
fire("pointerdown");
await run(3, 16, 1);
const down = { cancelled: sp.log.cancels.includes(idle()[0]?.id) };
await run(40, 16, 1);
down.asked = idle().length;
fire("@END@");
await settle();
console.log(JSON.stringify({ before, down, up: idle().length }));
"""


@needs_node
@pytest.mark.parametrize("end", ["pointerup", "pointercancel", "pointerleave"])
def test_a_pointer_held_down_stops_the_painting_ahead_until_it_is_let_go(tmp_path, end):
    out = node(tmp_path, RIG + SPY + FIRST.replace("@LAYOUT@", "desk") + HELD.replace("@END@", end))
    assert out["before"]["asked"] == 1 and out["down"] == {"cancelled": True, "asked": 1}, out
    assert out["up"] == 2, f"let go, it goes on: {out}"


@needs_node
def test_a_service_that_paints_on_the_page_after_a_failure_is_asked_nothing_ahead(tmp_path):
    """A Worker that failed leaves one job a frame on the page's own thread: nothing is painted before it is needed there."""
    out = node(tmp_path, RIG + SPY + FIRST.replace("@LAYOUT@", "desk") + r"""
Object.defineProperty(sp.svc, "paced", { get: () => true });
world.flyTo({ kind: "building", id: "p1" }, { animate: false });
world.set(model);
await settle();
console.log(JSON.stringify({ ahead: tiles().filter((j) => j.pr >= 200).length, view: tiles().length }));
""")
    assert out["view"] > 0 and out["ahead"] == 0, out


@needs_node
@pytest.mark.parametrize("what", ["facade", "interior"])
def test_a_picture_whose_job_always_fails_is_asked_twice_and_no_more(tmp_path, what):
    out = node(tmp_path, RIG + SPY + r"""
const sp = spy();
const asked = new Map();
const bad = { ...sp.painter, @WHAT@: (...args) => { const k = JSON.stringify("@WHAT@" === "facade" ? [args[0].id, args[0].m] : args[1]); asked.set(k, (asked.get(k) || 0) + 1); return Promise.reject(new Error("boom")); } };
const m = worldView("s3-c-world", "desk", null, 3, null);
const world = createWorld({ layout: "desk", painter: bad, service: sp.svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks: {}, given: m.given, measure: measureOf("desk") });
world.set(m.model);
await run(60, 16, 2);
console.log(JSON.stringify({ keys: asked.size, most: Math.max(0, ...asked.values()) }));
""".replace("@WHAT@", what))
    assert out["keys"] >= 1 and out["most"] == 2, out
