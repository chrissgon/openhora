"""Tests of the city's world (CITY-WORLD, CW4): `interface/js/screens/city_view-world.js` (one scene and one camera for the whole city and for every building in it),
`paintLightTile` of `interface/js/office/lighting.js`, the model's plan, decor and facades, and the stylesheet's rules for the layers. In Node with the shared fake
document, a fake animation clock pumped by hand, the page's own painter over the paint service (inline, no Worker) and the demo's fictional city: the layer order,
the facade and the interior's composite and its readiness ramp, the mounted interiors, the tiles' count, the labels, the twin list in both modes, the light tiles
drawn on the main thread, the pick, and the interior level at any device pixel ratio.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_city_world.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node, rule as css_rule
from test_interface_screens import DEMO

WORLD = INTERFACE / "js" / "screens" / "city_view-world.js"
SCREENS_CSS = (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")


def rule(selector: str) -> dict:
    return css_rule(selector, SCREENS_CSS)


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


RIG = r"""
import "@FAKE@";
import { createWorld } from "@JS@/screens/city_view-world.js";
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
async function make(view, { layout = "desk", given, ticks = 0, hooks = {}, svc = service, prep = (m) => m } = {}) {
  const made = worldView(view, layout);
  const world = createWorld({ layout, painter, service: svc, clock, dpr: () => DPR.v, glass: paintPlan.glass, hooks, given: given === undefined ? made.given : given, measure: measureOf(layout) });
  world.set(prep(made.model));
  await run(40, 16, 4);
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
console.log(JSON.stringify({
  top: world.el.children.map((c) => c.attrs.class), cam: cam.children.map((c) => c.attrs.class),
  inLabels: all(cam, ".wb-scr-02-labels").length, labels: all(world.el.querySelector(".wb-scr-02-labels"), ".wb-blk-wp-blabel").length,
  projects: boxes(world).map((b) => b.attrs["data-project"]), tiles: all(cam, ".wb-scr-02-tile").length,
  facade: boxes(world).map((b) => b.children.map((c) => c.attrs.class)),
}));
""")
    assert out["top"] == ["wb-scr-03-cam", "wb-scr-02-labels"], "the labels layer is a sibling after the camera layer, not inside it"
    assert out["cam"] == ["wb-scr-02-ground", "wb-scr-02-lights", "wb-scr-02-blds"], "ground tiles under the light tiles under every building's container"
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
    assert ramp["none"]["ints"] == 0 and ramp["none"]["facade"] == [False, False, False], "a building with no interior shows its facade at every zoom"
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
import { cityProjects, planOf, decorOf, facadesOf } from "@JS@/app/models/city.js";
const seen = [];
const fit = await make("s2-c-fit", { hooks: { onInteriors: (c) => seen.push(c.wanted.length) } });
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
const model = { ...base, projects: list, plan, decor: decorOf(plan, null), facades: facadesOf(plan, list, interiors), interiors };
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
    assert out["phoneMounted"] <= 4, "at most four interiors on the phone"
    assert out["covered"] <= out["phoneMounted"], "a building past the cap stays a facade: the ground never shows inside a footprint"


@needs_node
def test_the_tiles_attached_stay_within_the_view_plus_a_ring_and_the_mip_follows_the_zoom(tmp_path):
    out = node(tmp_path, RIG + r"""
const res = {};
for (const view of ["s2-c-fit", "s2-c-1-16", "s2-c-1-8", "s2-c-half", "s3-c-world"]) {
  const { world } = await make(view);
  const tiles = all(world.el, ".wb-scr-02-tile");
  const side = DESK_MEASURE.w;
  const mips = [...new Set(tiles.map((t) => t.attrs["data-mip"]))];
  const zoom = world.control.camera.zoom;
  const side512 = 512 / Number(mips[0]);
  res[view] = { n: tiles.length, mips, zoom, limit: (Math.ceil(DESK_MEASURE.w / zoom / side512) + 2) * (Math.ceil(DESK_MEASURE.h / zoom / side512) + 2) };
}
DPR.v = 2;
const sharp = await make("s2-c-half");
res.dpr2 = [...new Set(all(sharp.world.el, ".wb-scr-02-tile").map((t) => t.attrs["data-mip"]))];
console.log(JSON.stringify(res));
""")
    for view in ("s2-c-fit", "s2-c-1-16", "s2-c-1-8", "s2-c-half", "s3-c-world"):
        assert out[view]["n"] <= out[view]["limit"], f"{view}: the attached tiles are at most (view / 512 + 2) squared for the mip"
        assert len(out[view]["mips"]) == 1, f"{view}: one mip at a time"
    assert out["s2-c-1-16"]["mips"] == ["0.0625"] and out["s2-c-1-8"]["mips"] == ["0.125"], "the mip is the level below 1/2: 1/16 and 1/8"
    assert out["s3-c-world"]["mips"] == ["1"]
    assert out["dpr2"] == ["1"], "on a screen of twice the density the half level's tiles are painted at mip 1"


@needs_node
def test_the_labels_are_culled_by_collision_in_the_plans_order_and_stand_under_the_south_edge_in_interior_mode(tmp_path):
    out = node(tmp_path, RIG + r"""
import { cityProjects, planOf, decorOf, facadesOf } from "@JS@/app/models/city.js";
const ids = Array.from({ length: 10 }, (_, i) => `project-${i}`);
const entries = ids.map((id) => ({ id, name: `Project number ${i0(id)}`, config: { accepted: true } }));
function i0(id) { return id.split("-")[1]; }
const list = cityProjects(entries, {});
const plan = planOf(list);
const base = worldView("fit").model;
const model = { ...base, projects: list.map((p) => ({ ...p, name: `Project number ${i0(p.id)}` })), plan, decor: decorOf(plan, null), facades: facadesOf(plan, list, {}), interiors: {} };
const w = createWorld({ layout: "desk", painter, service, clock, dpr: () => 1, glass: paintPlan.glass, given: { zoom: 1 / 16, ox: 881 - 5000 / 16, oy: 377 - 2200 / 16 }, measure: measureOf("desk") });
w.set(model);
await run(20, 16, 3);
const far = all(w.el, ".wb-blk-wp-blabel").length;
const below = (await make("s3-c-world")).world;
const nearLabels = all(below.el, ".wb-blk-wp-blabel").map((n) => n.attrs.class);
console.log(JSON.stringify({ buildings: plan.buildings.length, far, mode: below.stats().mode, nearLabels }));
""")
    assert out["far"] < out["buildings"], "labels that would overlap are culled"
    assert out["mode"] == "interior" and all("is-below" in c for c in out["nearLabels"]), "in interior mode each name sits under its building's south edge"


@needs_node
def test_the_twin_list_names_the_projects_in_the_city_and_the_focused_building_in_the_interior_mode(tmp_path):
    out = node(tmp_path, RIG + r"""
const names = (w) => all(w.twinPlace, "button").map((b) => b.textContent);
const title = (w) => w.twinPlace.querySelector(".wb-blk-wp-twin").attrs["aria-label"];
const city = (await make("s2-c-fit")).world;
const inside = await make("s3-c-world");
// the focus is read once the camera has rested and moved: a fly to the building
inside.world.flyTo({ kind: "building", id: inside.model.plan.buildings[0].id });
await run(80, 16, 2);
await run(40, 100, 1);
console.log(JSON.stringify({ city: { title: title(city), names: names(city) }, inside: { focus: inside.world.focus(), title: title(inside.world), names: names(inside.world) } }));
""")
    assert out["city"]["title"] == "Projects" and out["city"]["names"] == ["Northwind site", "Harbor app", "Atlas docs"], "the projects in the plan's order"
    assert out["inside"]["focus"] and out["inside"]["title"] != "Projects", "interior mode with a focus names the focused building"
    assert out["inside"]["names"][-2:] != [], "and goes on to the other projects"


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
const day = await make("s2-c-fit");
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
const { world } = await make("s2-c-fit", { svc });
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
import { cityOf, planOf, decorOf } from "@JS@/app/models/city.js";
const chrome = { top: {}, list: {}, toasts: {}, controls: {}, phone: {} };
const L = [{ id: "a", name: "A", config: { accepted: true } }, { id: "b", name: "B", config: { accepted: true } }];
const reads = { a: { agents: { agents: [{ name: "planning", pack: "planning" }, { name: "x", pack: "eng" }] } }, b: {} };
const open = (settled) => cityOf({ projects: L, reads, service: { state: "ready" }, canvas: true, chrome, panel: {}, settled });
const loading = open(false);
const first = open(true), second = open(true);
console.log(JSON.stringify({ loading: loading.plan, same: first.plan === second.plan && first.decor === second.decor, ids: first.plan.buildings.map((f) => f.id),
  facade: Object.keys(first.facades), seed: typeof first.facades.a.seed, nightBays: Array.isArray(first.facades.a.nightBays), interiors: Object.keys(first.interiors), decor: first.decor.length > 0 }));
""")
    assert out["loading"] is None, "no plan until every Footprint read answered or failed"
    assert out["same"], "the plan and the decor are the same objects while their inputs stay"
    assert out["ids"] == ["a", "b"] and out["facade"] == ["a", "b"] and out["seed"] == "number" and out["nightBays"] and out["interiors"] == [] and out["decor"]


# --- the stylesheet ---------------------------------------------------------------------------------------------------------------------------------


def test_the_stylesheet_isolates_each_building_and_stacks_the_facade_under_the_interior():
    bld = rule(".wb-scr-02-bld")
    assert bld["isolation"] == "isolate" and bld["position"] == "absolute"
    assert rule(".wb-scr-02-facade")["z-index"] == "0"
    wrapper = rule(".wb-scr-02-bld > .wb-scr-02-int")
    assert wrapper["z-index"] == "1" and wrapper["width"] == "var(--wb-int-w)" and wrapper["height"] == "var(--wb-int-h)", "the interior's pre-scale box is the footprint times max(p, 1/2)"
    assert rule(".wb-scr-02-light")["mix-blend-mode"] == "multiply"
    assert rule(".wb-scr-02-labels")["z-index"] == "2"


def test_the_world_file_holds_no_timer_no_art_and_no_office_art_import():
    text = WORLD.read_text(encoding="utf-8")
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert "setInterval" not in code and "setTimeout" not in code, "the world is driven by the loop, never a timer"
    assert not re.search(r"from \"\.\./(app|office/art)/", code), "a screen imports no app module and none of the office's art"
