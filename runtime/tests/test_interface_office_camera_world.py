"""Tests of the world's camera (CITY-WORLD, CW1; the never-outside rule and the overview's counts, CITY-LOOK CL4): the ported camera and its control (`office/camera.js`, `office/camera-control.js`) when they are built with an explicit
set of `levels` (the city's world), and their unchanged behaviour when they are not (the building's camera and the phone's). With levels: the camera uses the levels
whose whole view fits in its bounds, the view never leaves the bounds, every usable level is a rest, nothing is placed again in the middle of a gesture (Z12: a pinch only past four times the placed level), snapping and stepping and moves
are in log2, a flight is one or three segments, the home target (the city, a building, an agent) is framed again on a measure and a replan and cleared by any
input, the `moved` flag is set by input and by a fly, and the last rest below the interior level is kept. Without levels: whole steps, linear snapping and moves,
byte for byte as `test_interface_office_camera.py` pins them (R2-M7). Offline: Node and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_camera_world.py
"""
from __future__ import annotations

from interface_kit import needs_node, run_lobby_node as run_node

RIG = r"""
import { createCameraControl } from "@JS@/office/camera-control.js";
import { Camera } from "@JS@/office/camera.js";
import { levelsOf, overviewOf, reachOf, flyPath, zInt } from "@JS@/office/world-lod.js";
import { cityPlan } from "@JS@/office/city/plan.js";
let T = 1000;
const ZERO = { top: 0, right: 0, bottom: 0, left: 0 };
const INSETS = { top: 72, right: 0, bottom: 218, left: 322 };
const projects = Array.from({ length: 8 }, (_, i) => ({ id: "p" + i, cols: 4 }));
const mkPlan = (list = projects) => cityPlan(list);
function rig(plan = mkPlan(), over = {}) {
  const rec = { apply: [], rezoom: [], marked: [], frames: 0, remeasure: 0 };
  const st = { reduced: false, plan, figures: new Map() };
  const frameOf = (t) => {
    // the world's own rule (city_view-world.js `frameOf`): the overview's rect for the free area at the lowest level
    if (t.kind === "city") { const cam = c.camera, i = cam.insets, lo = cam.lowest(); return overviewOf(st.plan, { w: Math.max(80, cam.viewW - i.left - i.right) / lo, h: Math.max(80, cam.viewH - i.top - i.bottom) / lo }); }
    if (t.kind === "building") {
      const f = st.plan.buildings.find((b) => b.id === t.id);
      if (!f) return null;
      const lot = st.plan.lots.find((l) => l.b.x === f.b.x && l.b.y === f.b.y && l.i === f.i);
      return { x: f.x, y: f.y, w: f.w, h: lot.y + 592 - f.y };
    }
    const fig = st.figures.get(t.project + "/" + t.agent);
    return fig ? { x: fig.at.x, y: fig.at.y, w: 1, h: 1 } : null;
  };
  const c = createCameraControl({
    now: () => T, reduced: () => st.reduced, apply: (t) => rec.apply.push({ ...t }), rezoom: (l) => rec.rezoom.push(l), marked: (id) => rec.marked.push(id),
    frames: () => { rec.frames += 1; }, remeasure: () => { rec.remeasure += 1; }, figures: () => st.figures, footOf: (f) => ({ x: f.at.x, y: f.at.y }),
    selected: () => null, levels: levelsOf("desk"), bounds: () => reachOf(st.plan, { w: c.camera.viewW, h: c.camera.viewH }, over.levels ?? levelsOf("desk")),
    frameOf, zInt: 1, flyPath, ...over,
  });
  const run = (ms, step = 16) => { for (let t = 0; t < ms; t += step) { T += step; c.tick(st.figures, T); } };
  return { c, rec, st, run, frameOf };
}
const near = (a, b, e = 1e-6) => Math.abs(a - b) < e;
const freeCentre = (cam) => ({ x: cam.x + (cam.insets.left - cam.insets.right) / 2 / cam.zoom, y: cam.y + (cam.insets.top - cam.insets.bottom) / 2 / cam.zoom });
"""

LEVELS_AND_STEPS = RIG + r"""
const out = {};
{
  const { c } = rig(mkPlan(), { levels: levelsOf("phone") });
  const cam = c.camera;
  c.start({ kind: "city" }, null, 0.25);
  c.measure({ w: 1440, h: 900, insets: { ...INSETS } });
  out.levels = cam.levels();
  out.isSet = JSON.stringify(cam.levels()) === JSON.stringify([...levelsOf("phone")]);
  out.range = cam.range();
  out.minZoom = cam.minZoom;
  out.snap = [cam.snapZoom(0.7), cam.snapZoom(0.72), cam.snapZoom(1.4), cam.snapZoom(1.5), cam.snapZoom(0.03), cam.snapZoom(9), cam.snapZoom(2.4), cam.snapZoom(2.5)];
  out.down = [cam.snapZoom(0.7, "down"), cam.snapZoom(0.2, "up")];
  cam.zoom = 0.5; out.step = [cam.stepZoom(1), cam.stepZoom(-1), cam.stepZoom(-3)];
  cam.zoom = 1; out.step2 = [cam.stepZoom(1), cam.stepZoom(-1)];
  // a view wider than the bounds at a level leaves that level out: every method that chooses one reads the set from the lowest up
  const b = cam.bounds;
  cam.setView(b.w * 0.75, 600, 1);
  out.filtered = { lowest: cam.lowest(), levels: cam.levels(), range: cam.range(), snap: cam.snapZoom(0.05), step: cam.stepZoom(-9) };
  cam.setView(b.w * 100, 600, 1);
  out.none = [cam.lowest(), cam.levels()];
}
{
  // every level is a rest: stepping up and down through the whole set places the pieces at each of them
  const { c, rec, run } = rig(mkPlan(), { levels: levelsOf("phone") });
  c.start({ kind: "city" }, null, 0.25);
  c.measure({ w: 1440, h: 900, insets: { ...ZERO } });
  const seen = [];
  for (let k = 0; k < 12; k++) { c.zoomStep(1); run(400); seen.push(c.camera.zoom); }
  for (let k = 0; k < 12; k++) { c.zoomStep(-1); run(400); seen.push(c.camera.zoom); }
  out.rested = [...new Set(seen)].sort((a, b) => a - b);
  out.rezoom = [...new Set(rec.rezoom)].sort((a, b) => a - b);
  out.free = c.camera.freeZoom;
}
{
  // log2 moves: the midpoint of 1/4 to 4 is 1, and the path is linear in x and y
  const cam = new Camera(levelsOf("phone"));
  cam.setView(800, 600, 1);
  cam.bounds = { x: -1e6, y: -1e6, w: 2e6, h: 2e6 };
  cam.zoom = 1 / 4; cam.x = 0; cam.y = 0;
  cam.animateTo(1000, 0, 4, 0, 400);
  cam.update(200, null, 0);
  out.logMid = [cam.zoom, cam.x];
  cam.update(400, null, 0);
  out.logEnd = [cam.zoom, cam.x, cam.animating];
  // a path: out, across and in
  cam.zoom = 1; cam.x = 0; cam.y = 0;
  cam.animateTo(2000, 0, 1, 0, 400, [{ x: 0, y: 0, zoom: 1, u: 0 }, { x: 0, y: 0, zoom: 1 / 4, u: 0.25 }, { x: 2000, y: 0, zoom: 1 / 4, u: 0.75 }, { x: 2000, y: 0, zoom: 1, u: 1 }]);
  const samples = [];
  for (const t of [0, 100, 200, 300, 400]) { cam.update(t, null, 0); samples.push([Math.round(cam.zoom * 1000) / 1000, Math.round(cam.x)]); }
  out.path = samples;
  out.pathHasPath = cam.anim === null;
  // a camera with levels clamps to the set's ends
  cam.zoomAt(100, 400, 300, 0, false); out.top = cam.zoom;
  cam.zoomAt(0.001, 400, 300, 0, false); out.bottom = cam.zoom;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_camera_built_with_levels_rests_at_every_level_and_snaps_in_log2(tmp_path):
    o = run_node(tmp_path, LEVELS_AND_STEPS)
    every = [0.25, 0.5, 1, 2, 3, 4, 5, 6]
    assert o["levels"] == every and o["isSet"] is True, "`levels()` is the given set when every level's view fits in the bounds"
    assert o["range"] == [0.25, 6], "the clamps are the set's ends"
    assert o["minZoom"] == 0.25, "`minZoom` is the lowest level the view can use"
    # log2: the threshold between 1/2 and 1 is 0.7071, between 1 and 2 it is 1.4142 (linear: 0.75 and 1.5)
    assert o["snap"] == [0.5, 1, 1, 2, 0.25, 6, 2, 3], "0.72 snaps to 1 where the linear camera takes 1/2; 1.4 to 1 and 1.5 to 2; 2.4 to 2 and 2.5 to 3 (log2)"
    assert o["down"] == [0.5, 0.25]
    assert o["step"] == [1, 0.25, 0.25] and o["step2"] == [2, 0.5]
    f = o["filtered"]
    assert f["lowest"] == 1 and f["levels"] == [1, 2, 3, 4, 5, 6] and f["range"] == [1, 6] and f["snap"] == 1 and f["step"] == 1, "a level whose view is wider than the bounds is in no method's reach"
    assert o["none"] == [6, [6]], "no level fits: the highest one alone"
    assert o["rested"] == every, "the camera rests at every level and only at them"
    assert o["rezoom"] == every and o["free"] is False, "and the pieces are placed again at each"
    assert abs(o["logMid"][0] - 1) < 1e-9 and o["logMid"][1] == 500, "a move's zoom is interpolated in log2: the midpoint of 1/4 to 4 is 1"
    assert o["logEnd"] == [4, 1000, False]
    z = [s[0] for s in o["path"]]
    assert z[0] == 1 and z[-1] == 1 and min(z) < 1 and o["path"][-1][1] == 2000, "a flight along a path goes out, across and back in"
    assert o["top"] == 6 and o["bottom"] == 0.25


HELD = RIG + r"""
const out = {};
const M = { w: 1440, h: 900, insets: { ...ZERO } };
/** a rig at the overview, whose every placement is recorded with whether the camera was moving */
function held() {
  const g = rig(mkPlan(Array.from({ length: 20 }, (_, i) => ({ id: "p" + i, cols: 4 }))), { rezoom: (l) => rezooms.push({ level: l, moving: Boolean(g.c.camera.anim || g.c.camera.freeZoom), zoom: g.c.camera.zoom }) });
  const rezooms = [];
  g.c.start({ kind: "city" }, null, 0);
  g.c.measure(M);
  g.run(600);
  rezooms.length = 0;
  return { ...g, rezooms };
}
const state = (g) => ({ rez: g.rezooms.slice(), zoom: g.c.camera.zoom, level: g.c.level(), animating: g.c.camera.animating });
{
  // a flight from 1/2 into a building, then one to the building farthest from it
  const g = held();
  out.from = g.c.camera.zoom;
  g.c.flyTo({ kind: "building", id: "p0" }); g.run(1500);
  out.into = state(g);
  g.rezooms.length = 0;
  const list = g.st.plan.buildings;
  const far = list.reduce((a, b) => (Math.hypot(b.x - list[0].x, b.y - list[0].y) > Math.hypot(a.x - list[0].x, a.y - list[0].y) ? b : a), list[0]);
  g.c.flyTo({ kind: "building", id: far.id });
  out.farPath = g.c.camera.anim.path.length;
  g.run(1500);
  out.across = state(g);
}
{
  // a wheel burst over every level, both ways: the steps come while the move runs
  const g = held();
  for (let k = 0; k < 6; k++) { g.c.zoomStep(1); g.run(48); }
  g.run(3000);
  out.burstIn = state(g);
  g.rezooms.length = 0;
  for (let k = 0; k < 6; k++) { g.c.zoomStep(-1); g.run(48); }
  g.run(3000);
  out.burstOut = state(g);
}
for (const [name, to] of [["near", 1.9], ["far", 3]]) {
  // a pinch from 1/2, which knows no end
  const g = held();
  let z = 0.5;
  while (z < to) { z = Math.min(to, z * 1.05); g.c.input.zoomAt(z, 700, 450, 0, false); }
  const before = g.rezooms.slice();
  g.c.input.settle(0); g.run(1500);
  out[name] = { before, ...state(g) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_nothing_is_placed_again_in_the_middle_of_a_gesture(tmp_path):
    """CITY-LOOK Z12: a move with a known end keeps the placed level to its end, and places once, at rest."""
    o = run_node(tmp_path, HELD)
    assert o["from"] == 0.5 and o["into"]["zoom"] >= 1 and o["across"]["zoom"] >= 1 and o["farPath"] == 4, "a flight into a building, and one out, across and in to the farthest"
    for name in ("into", "across", "burstIn", "burstOut"):
        r = o[name]
        assert len(r["rez"]) <= 1 and not any(x["moving"] for x in r["rez"]), f"{name}: at most one placement, after the last moving frame: {r['rez']}"
        assert r["animating"] is False and r["level"] == r["zoom"], f"{name}: at rest the placed level is the zoom"
    assert len(o["into"]["rez"]) == 1 and o["into"]["rez"][0]["level"] == o["into"]["zoom"]
    assert o["burstIn"]["zoom"] == 6 and len(o["burstIn"]["rez"]) == 1 and o["burstOut"]["zoom"] == 0.5 and len(o["burstOut"]["rez"]) == 1, "the bursts crossed every level"


@needs_node
def test_a_pinch_places_the_pieces_again_only_past_four_times_the_placed_level(tmp_path):
    """CITY-LOOK Z12: a pinch knows no end, so it lets the placed level go once the zoom is over four times away from it."""
    o = run_node(tmp_path, HELD)
    assert o["near"]["before"] == [], "from 1/2 to 1.9 nothing is placed before the settle"
    assert len(o["near"]["rez"]) == 1 and o["near"]["zoom"] == 2 and o["near"]["level"] == 2, "the settle places once"
    assert len(o["far"]["before"]) == 1 and o["far"]["before"][0]["zoom"] > 2, "from 1/2 to 3 it is placed once, past 2"
    assert o["far"]["zoom"] == 3 and o["far"]["level"] == 3


HOME = RIG + r"""
const out = {};
const M = { w: 1440, h: 900, insets: { ...INSETS } };
const frameCentre = (f) => ({ x: f.x + f.w / 2, y: f.y + f.h / 2 });
{
  // M8: a deep link to A, then the insets change, and the camera stays on A
  const { c, st, frameOf } = rig();
  const target = { kind: "building", id: "p3" };
  c.start(target, null, 1);
  c.measure(M);
  const cam = c.camera;
  const f = frameOf(target);
  out.homeSet = c.home();
  out.moved0 = c.moved();
  out.first = { zoom: cam.zoom, animating: cam.animating, centre: freeCentre(cam), want: frameCentre(f), level: c.level() };
  out.interior = cam.zoom >= 1;
  c.measure({ w: 1440, h: 900, insets: { top: 72, right: 300, bottom: 0, left: 0 } });
  out.afterInsets = { animating: cam.animating, moved: c.moved(), home: c.home() };
  run_to_end();
  out.afterInsets.centre = freeCentre(cam);
  out.afterInsets.zoom = cam.zoom;
  function run_to_end() { for (let t = 0; t < 1200; t += 16) { T += 16; c.tick(st.figures, T); } }
  // a resize re-applies too
  c.measure({ w: 1000, h: 700, insets: { top: 0, right: 0, bottom: 0, left: 0 } });
  run_to_end();
  out.afterResize = { centre: freeCentre(cam), moved: c.moved() };
  // any input clears the home target, sets moved; then a measure keeps the world point under the free area's centre and never switches to the city
  c.interact();
  out.taken = { home: c.home(), moved: c.moved() };
  const before = freeCentre(cam);
  c.measure({ w: 1200, h: 800, insets: { top: 0, right: 0, bottom: 0, left: 200 } });
  run_to_end();
  const after = freeCentre(cam);
  out.kept = { dx: after.x - before.x, dy: after.y - before.y, zoom: cam.zoom, home: c.home() };
  c.clearMoved();
  out.cleared = c.moved();
}
{
  // replan re-targets the home target to the building's new footprint (a plan change in the same project)
  const { c, st, frameOf } = rig();
  c.start({ kind: "building", id: "p5" }, null, 1);
  c.measure(M);
  const cam = c.camera;
  const before = frameOf({ kind: "building", id: "p5" });
  // a new project in front of it moves the plan: p5's block changes
  st.plan = mkPlan([{ id: "n0", cols: 9 }, ...projects]);
  const after = frameOf({ kind: "building", id: "p5" });
  c.replan(null);
  out.replan = { moved: before.x !== after.x || before.y !== after.y, animating: cam.animating, home: c.home(), flag: c.moved() };
  for (let t = 0; t < 1200; t += 16) { T += 16; c.tick(st.figures, T); }
  const centre = freeCentre(cam);
  out.replan.centre = [Math.abs(centre.x - frameCentre(after).x) < 1, Math.abs(centre.y - frameCentre(after).y) < 1];
}
{
  // with no home target, a replan keeps the camera's offset within the focused footprint
  const { c } = rig();
  c.start({ kind: "building", id: "p2" }, null, 1);
  c.measure(M);
  c.interact();
  const cam = c.camera;
  const x0 = cam.x, y0 = cam.y;
  c.replan(null, { from: { x: 0, y: 0, w: 10, h: 10 }, to: { x: 640, y: 128, w: 10, h: 10 } });
  out.offset = [cam.x - x0, cam.y - y0];
}
{
  // a home target whose building is not in the plan yet is pending: nothing moves, and the first plan that holds it frames it
  const { c, st, frameOf } = rig(mkPlan([{ id: "a", cols: 4 }]));
  c.start({ kind: "building", id: "late" }, null, 1);
  c.measure(M);
  out.pending = { home: c.home(), animating: c.camera.animating };
  st.plan = mkPlan([{ id: "a", cols: 4 }, { id: "late", cols: 4 }]);
  c.replan(null);
  out.pending.after = { animating: c.camera.animating, zoom: c.camera.zoom };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_home_target_is_framed_again_on_a_measure_and_a_replan_until_the_person_moves_the_camera(tmp_path):
    o = run_node(tmp_path, HOME)
    assert o["homeSet"] == {"kind": "building", "id": "p3"} and o["moved0"] is False, "a deep link sets the home target and is no move"
    f = o["first"]
    assert f["animating"] is False and abs(f["centre"]["x"] - f["want"]["x"]) < 1 and abs(f["centre"]["y"] - f["want"]["y"]) < 1, "the first measure frames the building with no move"
    assert o["interior"] is True and f["level"] == f["zoom"], "a building is framed at the interior level or above (never below 1)"
    a = o["afterInsets"]
    assert a["animating"] is True and a["moved"] is False and a["home"] == {"kind": "building", "id": "p3"}, "a change of the insets frames the home target again with a move, and sets no `moved`"
    assert abs(a["centre"]["x"] - f["want"]["x"]) < 1.5 and abs(a["centre"]["y"] - f["want"]["y"]) < 1.5, "the camera stays on the building (M8)"
    assert abs(o["afterResize"]["centre"]["x"] - f["want"]["x"]) < 1.5 and o["afterResize"]["moved"] is False, "a resize too"
    assert o["taken"] == {"home": None, "moved": True}, "any input clears the home target and sets `moved`"
    k = o["kept"]
    assert abs(k["dx"]) < 1e-6 and abs(k["dy"]) < 1e-6 and k["zoom"] >= 1 and k["home"] is None, "with no home target the world point under the free area's centre stays, and the camera never goes to the city"
    assert o["cleared"] is False
    r = o["replan"]
    assert r["moved"] is True and r["animating"] is True and r["home"] == {"kind": "building", "id": "p5"} and r["flag"] is False, "a replan re-targets the home target, and sets no `moved`"
    assert r["centre"] == [True, True]
    assert o["offset"] == [640, 128], "with no home target the camera's offset within the focused footprint is kept"
    p = o["pending"]
    assert p["home"] == {"kind": "building", "id": "late"} and p["animating"] is False, "a target not in the plan is pending"
    assert p["after"]["animating"] is False and p["after"]["zoom"] >= 1, "the first plan that holds it frames it with a jump (M9)"


FLY = RIG + r"""
const out = {};
const M = { w: 1440, h: 900, insets: { ...ZERO } };
const big = Array.from({ length: 30 }, (_, i) => ({ id: "p" + i, cols: 4 }));
{
  // fit: the city's frame at a level at or below the fitting zoom, between 1/16 and 1/2; moved is set
  const { c, rec, run } = rig(mkPlan(big));
  c.start({ kind: "city" }, null, 0.25);
  c.measure(M);
  const z0 = c.camera.zoom;
  out.city = { zoom: z0, home: c.home(), inSet: c.camera.levels().includes(z0), moved: c.moved() };
  // go into a building, then fit
  c.flyTo({ kind: "building", id: "p7" });
  out.fly = { moved: c.moved(), home: c.home(), animating: c.camera.animating, dur: c.camera.anim && c.camera.anim.dur, path: c.camera.anim && c.camera.anim.path ? c.camera.anim.path.length : 0, log: c.camera.anim && c.camera.anim.log };
  run(1200);
  out.in = { zoom: c.camera.zoom, level: c.level(), rezoom: rec.rezoom.slice(-3) };
  c.clearMoved();
  c.fit();
  out.fit = { moved: c.moved(), home: c.home(), animating: c.camera.animating };
  run(1200);
  out.fitDone = { zoom: c.camera.zoom, same: Math.abs(c.camera.zoom - z0) < 1e-9 };
}
{
  // Back to the city: the last rest below the interior level, else the fit
  const { c, run } = rig(mkPlan(big));
  c.start({ kind: "city" }, null, 0.25);
  c.measure(M);
  out.rest0 = c.cityRest();
  c.input.panBy(-900, -500); c.zoomStep(0); run(600);
  out.rest1 = c.cityRest();
  c.flyTo({ kind: "building", id: "p7" }); run(1500);
  out.inside = c.camera.zoom;
  c.backToCity(); run(1500);
  out.back = { zoom: c.camera.zoom, rest: c.cityRest(), want: out.rest1, moved: c.moved(), home: c.home() };
}
{
  // reduced motion and a deep link jump
  const { c, st } = rig(mkPlan(big));
  st.reduced = true;
  c.start({ kind: "city" }, null, 0.25);
  c.measure(M);
  const r = c.flyTo({ kind: "building", id: "p9" });
  out.reduced = { r, animating: c.camera.animating, zoom: c.camera.zoom };
}
{
  // an agent target frames a point at least at level 3
  const { c, st, run } = rig(mkPlan(big));
  st.figures.set("p4/writer", { at: { x: 5000, y: 300 }, kind: "agent" });
  c.start({ kind: "city" }, null, 0.25);
  c.measure(M);
  out.agent = c.flyTo({ kind: "agent", project: "p4", agent: "writer" });
  run(1500);
  out.agentAt = { zoom: c.camera.zoom, x: Math.round(c.camera.x), y: Math.round(c.camera.y) };
  out.missing = c.flyTo({ kind: "agent", project: "p4", agent: "nobody" });
  out.missingProject = c.flyTo({ kind: "agent", project: "zz", agent: "nobody" });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_fit_and_flights_frame_the_home_target_at_a_level_and_remember_the_cities_rest(tmp_path):
    o = run_node(tmp_path, FLY)
    c = o["city"]
    assert c["inSet"] is True and c["zoom"] == 0.5 and c["home"] == {"kind": "city"}, "the overview is at the lowest level the desk's view can use"
    f = o["fly"]
    assert f["moved"] is True and f["home"] == {"kind": "building", "id": "p7"} and f["animating"] is True and f["log"] is True, "a fly sets `moved` and the home target"
    assert 420 <= f["dur"] <= 900 and f["path"] in (2, 4), "its duration is between 420 and 900 ms, along a path"
    assert o["in"]["zoom"] >= 1 and o["in"]["level"] == o["in"]["zoom"], "a building is framed at 1 or above"
    assert o["fit"]["moved"] is True and o["fit"]["home"] == {"kind": "city"} and o["fit"]["animating"] is True, "fit is a move to the city's frame"
    assert o["fitDone"]["same"] is True, "and lands where the first view of the city was"
    assert o["rest0"] is not None and o["rest0"]["zoom"] < 1, "the first view of the city is itself a rest below the interior level"
    assert o["rest1"] is not None and o["rest1"]["zoom"] < 1 and o["rest1"] != o["rest0"], "a rest below the interior level is kept: the last one"
    assert o["inside"] >= 1
    b = o["back"]
    assert abs(b["zoom"] - o["rest1"]["zoom"]) < 1e-9 and b["moved"] is True and b["home"] is None, "back to the city goes to the last rest below the interior level"
    r = o["reduced"]
    assert r["r"] is True and r["animating"] is False and r["zoom"] >= 1, "under reduced motion a fly lands in the call"
    assert o["agent"] is True and o["agentAt"]["zoom"] >= 3 and abs(o["agentAt"]["x"] - 5000) <= 1, "an agent target is framed at 3 or above, centred on the figure"
    assert o["missing"] is True, "an agent whose figure is not known yet is framed by its building (m5)"
    assert o["missingProject"] is False, "a project that is not in the plan is pending"


UNCHANGED = RIG + r"""
const out = {};
const wide = { x: -100000, y: -100000, w: 200000, h: 200000 };
const mk = (over = {}, levels = null) => { const c = new Camera(levels); c.setView(800, 600, 1); c.bounds = { ...wide }; Object.assign(c, over); return c; };
{
  const c = mk();
  out.building = { levels: c.levels(), snap: [c.snapZoom(2.5), c.snapZoom(2.6), c.snapZoom(1.4)], log: c.log, given: c.given, range: c.range() };
  c.zoom = 2; out.step = [c.stepZoom(1), c.stepZoom(-1)];
  c.animateTo(300, 0, 4, 0, 400, [{ x: 0, y: 0, zoom: 1, u: 0 }, { x: 1, y: 0, zoom: 4, u: 1 }]);
  out.anim = { log: c.anim.log === undefined, path: c.anim.path === undefined };
  c.update(200, null, 0); out.mid = [c.zoom, c.x];
}
{
  // the phone's camera: minZoom 1/2, no levels given: whole steps and the half
  const c = mk({ minZoom: 0.5 });
  out.phone = { levels: c.levels(), snap: [c.snapZoom(0.7), c.snapZoom(0.76), c.snapZoom(0.3)], log: c.log, range: c.range() };
}
{
  // a camera built with levels that hold no level below 1 is not a log camera
  const c = mk({}, [1, 2, 4]);
  out.high = { log: c.log, snap: [c.snapZoom(1.4), c.snapZoom(1.6)], levels: c.levels() };
}
{
  // the control without levels: the building's rest levels, the phone's 1/2, and none of the world's methods act
  const rec = { rezoom: [] };
  const c = createCameraControl({ now: () => T, reduced: () => false, apply: () => {}, rezoom: (l) => rec.rezoom.push(l), marked: () => {}, frames: () => {}, remeasure: () => {},
    figures: () => new Map(), footOf: (f) => f.at, selected: () => null, minZoom: 0.5 });
  c.start({ x: 0, y: 0, w: 960, h: 292 }, null, 2);
  c.measure({ w: 800, h: 600, insets: { ...ZERO } });
  out.control = { fly: c.flyTo({ kind: "city" }), home: c.home(), moved: c.moved(), min: c.camera.minZoom, levels: c.camera.levels(), level: c.level() };
  c.backToCity(); c.fit();
  out.control.afterFit = { home: c.home(), moved: c.moved() };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_camera_built_without_levels_keeps_its_linear_whole_steps(tmp_path):
    o = run_node(tmp_path, UNCHANGED)
    b = o["building"]
    assert b["levels"] == [1, 2, 3, 4, 5, 6] and b["log"] is False and b["given"] is None and b["range"] == [1, 6]
    assert b["snap"][0] == 2 and b["snap"][1] == 3 and b["snap"][2] == 1, "`snapZoom(2.5) == 2`, as today (R2-M7)"
    assert o["step"] == [3, 1]
    assert o["anim"] == {"log": True, "path": True}, "a camera without log levels takes no path: its moves are linear"
    assert o["mid"] == [3, 150], "the midpoint of 2 to 4 is 3 (linear)"
    p = o["phone"]
    assert p["levels"] == [0.5, 1, 2, 3, 4, 5, 6] and p["log"] is False and p["range"] == [0.5, 6]
    assert p["snap"] == [0.5, 1, 0.5], "linear: 0.7 takes 1/2 and 0.76 takes 1"
    assert o["high"]["log"] is False and o["high"]["levels"] == [1, 2, 4] and o["high"]["snap"] == [1, 2], "log2 only when a given level is below 1"
    k = o["control"]
    assert k["fly"] is False and k["home"] is None and k["moved"] is False and k["min"] == 0.5, "the world's methods do nothing on a building's or a phone's control"
    assert k["afterFit"] == {"home": None, "moved": False}


MOVES = RIG + r"""
const out = {};
// seeding the last rest, and applying the home target again with no flag
{
  const { c, st, run } = rig();
  c.start({ kind: "city" }, null, 0.25, { cityRest: { x: 1234, y: 567, zoom: 0.5 } });
  out.seeded = c.cityRest();
  c.measure({ w: 1440, h: 900, insets: { ...ZERO } });
  c.setCityRest(null); out.cleared = c.cityRest();
  // an agent whose figure is not known: the building's frame, then the figure's after rehome
  c.flyTo({ kind: "agent", project: "p2", agent: "w" }, { animate: false });
  const early = { x: c.camera.x, y: c.camera.y, zoom: c.camera.zoom };
  c.clearMoved();
  const b2 = st.plan.buildings.find((b) => b.id === "p2");
  const at = { x: b2.x + 100, y: b2.y + 100 };
  st.figures.set("p2/w", { at });
  out.at = at;
  out.rehomed = c.rehome({ animate: false });
  out.rehomeMoved = c.moved();
  out.earlyNear = Math.abs(early.x - at.x) > 20;
  out.after = { x: Math.round(c.camera.x), y: Math.round(c.camera.y), zoom: c.camera.zoom };
  out.early = { zoom: early.zoom };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_last_rest_can_be_seeded_and_a_pending_agent_is_framed_by_its_building_until_rehome(tmp_path):
    o = run_node(tmp_path, MOVES)
    assert o["seeded"] == {"x": 1234, "y": 567, "zoom": 0.5} and o["cleared"] is None, "`start` and `setCityRest` seed the last rest"
    assert o["rehomed"] is True and o["rehomeMoved"] is False, "`rehome` applies the home target again and sets no flag"
    assert o["earlyNear"] is True, "until the figure is known the camera frames the agent's building"
    assert abs(o["after"]["x"] - o["at"]["x"]) <= 1 and abs(o["after"]["y"] - o["at"]["y"]) <= 1, "after rehome the camera is on the agent"


@needs_node
def test_a_move_lands_exactly_on_its_target_and_the_zoom_is_the_targets(tmp_path):
    """CITY-LOOK Z2: at the move's end the camera's zoom, x and y are the target's own numbers, not the last interpolated ones; a path ends on its last point."""
    o = run_node(tmp_path, RIG + r"""
const out = {};
{
  const { c, run } = rig();
  c.start({ kind: "city" }, null, 0.25);
  c.measure({ w: 1440, h: 900, insets: { ...ZERO } });
  const cam = c.camera;
  cam.animateTo(cam.x + 333.3333, cam.y - 217.7777, 0.5, T, 300);
  const a = cam.anim ? { tz: cam.anim.tz, tx: cam.anim.tx, ty: cam.anim.ty } : null;
  const at = cam.clampedAt(a.tx, a.ty, a.tz);
  run(1200);
  out.landed = { zoom: cam.zoom, x: cam.x, y: cam.y, animating: cam.animating, a, at };
}
console.log(JSON.stringify(out));
""")
    a = o["landed"]
    assert a["animating"] is False and a["a"] is not None
    assert a["zoom"] == a["a"]["tz"] == 0.5, "the zoom is the target's, exactly (a log2 interpolation ends a few ulp off)"
    assert a["x"] == a["at"]["x"] and a["y"] == a["at"]["y"], "x and y land on the target, clamped as the camera clamps it"


@needs_node
def test_a_wheel_burst_is_one_smooth_move_that_never_changes_the_zoom_by_a_level_in_a_frame(tmp_path):
    """CITY-LOOK Z8: 30 wheel events of -12 px 16 ms apart (a trackpad's flick) retarget the running move with the speed it had, so the zoom neither stops between steps nor moves a whole level in one frame."""
    o = run_node(tmp_path, RIG + r"""
import { attachInput } from "@JS@/blocks/world-input.js";
const out = {};
for (const [name, deltas] of [["burst", Array(30).fill(-12)], ["notches", Array(6).fill(-100)], ["out", Array(30).fill(12)]]) {
  const { c, st, run } = rig();
  c.start({ kind: "city" }, null, 0.25);
  c.measure({ w: 1440, h: 900, insets: { ...ZERO } });
  if (name === "out") { c.camera.zoom = 4; c.camera.x = 0; c.camera.y = 0; }
  run(1000);
  const L = {};
  let reads = 0;
  const el = { classList: { add() {} }, addEventListener: (t, f) => { L[t] = f; }, removeEventListener() {}, getBoundingClientRect: () => { reads += 1; return { left: 0, top: 0, width: 1440, height: 900 }; } };
  attachInput(el, c.input, { ignore: () => false, pick: () => null, click() {}, doubleClick() {}, hover() {}, interact: () => c.interact(), release: () => c.release(), overview() {}, zoomStep: (s, x, y) => c.zoomStep(s, x, y) }, { now: () => T });
  const cam = c.camera;
  let prev = Math.log2(cam.zoom);
  const per = [];
  const z0 = cam.zoom;
  for (const d of deltas) {
    T += 16;
    L.wheel({ target: el, clientX: 700, clientY: 400, deltaX: 0, deltaY: d, deltaMode: 0, ctrlKey: false, preventDefault() {}, stopPropagation() {} });
    c.tick(st.figures, T);
    const now = Math.log2(cam.zoom); per.push(Math.abs(now - prev)); prev = now;
  }
  for (let i = 0; i < 80; i++) { T += 16; c.tick(st.figures, T); const now = Math.log2(cam.zoom); per.push(Math.abs(now - prev)); prev = now; }
  out[name] = { max: Math.max(...per), reads, still: (() => { const first = per.findIndex((v) => v > 0.005); return per.slice(first, deltas.length - 1).filter((v) => v < 0.005).length; })(), z0, z1: cam.zoom, landed: !cam.animating };
}
console.log(JSON.stringify(out));
""")
    for name in ("burst", "notches", "out"):
        assert o[name]["max"] < 0.5 + 1e-9, f"{name}: the zoom never changes by half a level in one frame (never a whole level)"
        assert o[name]["landed"], f"{name}: the move lands"
        assert o[name]["reads"] == 1, f"{name}: the element's box is read once for the whole gesture"
    assert o["burst"]["still"] == 0, "the retarget keeps the move's speed: no frame of the burst stands still"
    assert o["burst"]["z1"] > o["burst"]["z0"] and o["out"]["z1"] < o["out"]["z0"]


OUTSIDE = RIG + r"""
const PLANTED = @PLANTED@;
if (PLANTED) {
  // the planted case: the clamp of the free area (what a camera without levels does) lets a panel's margin show beyond the city's edge
  Camera.prototype.clampedAt = function (x, y, z) {
    const b = this.bounds, i = this.insets;
    const l = (-this.viewW / 2 + i.left) / z, r = (this.viewW / 2 - i.right) / z, t = (-this.viewH / 2 + i.top) / z, d = (this.viewH / 2 - i.bottom) / z;
    return { x: b.w <= r - l ? b.x + b.w / 2 - (l + r) / 2 : Math.max(b.x - l, Math.min(b.x + b.w - r, x)), y: b.h <= d - t ? b.y + b.h / 2 - (t + d) / 2 : Math.max(b.y - t, Math.min(b.y + b.h - d, y)) };
  };
}
let worst = 0, checks = 0, stage = "";
const bad = [];
const many = (n) => cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: [3, 4, 14, 9, 5][i % 5], floors: 1 + i % 4 })));
const DESK = { top: 80, right: 60, bottom: 60, left: 354 }, PHONE = { top: 128, right: 0, bottom: 8, left: 0 };
const VIEWS = [["desk", 1920, 1080, DESK], ["desk", 1440, 900, DESK], ["desk", 1280, 720, { top: 80, right: 466, bottom: 400, left: 354 }], ["phone", 390, 760, PHONE], ["phone", 360, 640, { ...PHONE, bottom: 330 }]];
for (const n of [0, 1, 3, 20, 60]) for (const [layout, w, h, insets] of VIEWS) {
  const g = rig(many(n), { levels: levelsOf(layout), zInt: zInt(layout) });
  const { c, st } = g;
  const cam = c.camera;
  const check = (tag) => {
    const e = st.plan.extent, r = c.bounds();
    /** how far, in CSS px, the view leaves a box of the world */
    const past = (b) => Math.max(b.x - (cam.x - cam.viewW / 2 / cam.zoom), b.y - (cam.y - cam.viewH / 2 / cam.zoom), (cam.x + cam.viewW / 2 / cam.zoom) - b.x - b.w, (cam.y + cam.viewH / 2 / cam.zoom) - b.y - b.h) * cam.zoom;
    // the reach lies inside the extent, and the view inside both
    const out = Math.max(past(e), past(r), (e.x - r.x) * cam.zoom, (e.y - r.y) * cam.zoom, (r.x + r.w - e.x - e.w) * cam.zoom, (r.y + r.h - e.y - e.h) * cam.zoom);
    checks += 1;
    if (out > worst) worst = out;
    if (out > 1e-6 && bad.length < 8) bad.push([tag, n, layout, cam.viewW, cam.viewH, cam.zoom, out]);
  };
  // every frame of a move
  const settle = (tag, frames = 200) => { for (let i = 0; i < frames; i++) { T += 16; const more = c.tick(st.figures, T); check(tag); if (!more) break; } };
  const measure = (W, H) => { c.measure({ w: W, h: H, insets: { ...insets } }); check("measure"); };
  c.measure({ w, h, insets: { ...insets } });
  c.start({ kind: "city" }, null, 0); check("start");
  const e = st.plan.extent;
  for (const z of cam.levels()) {
    cam.zoom = z;
    for (let a = 0; a < 9; a++) for (let b = 0; b < 9; b++) { cam.x = e.x + e.w * a / 8; cam.y = e.y + e.h * b / 8; c.input.panBy(0, 0); check("grid"); }
  }
  for (const [dx, dy] of [[5e4, 5e4], [-5e4, -5e4], [5e4, -5e4], [-5e4, 5e4]]) {
    c.input.panBy(dx, dy); check("pan");
    c.input.zoomAt(0.01, w - 1, h - 1, 0, false); check("pinch out at a corner");
    c.input.settle(0); settle("settle");
  }
  c.fit(); check("fit"); settle("fit");
  const list = st.plan.buildings;
  if (list.length > 1) {
    const far = list.reduce((a, b) => (Math.hypot(b.x - list[0].x, b.y - list[0].y) > Math.hypot(a.x - list[0].x, a.y - list[0].y) ? b : a), list[0]);
    for (const id of [list[0].id, far.id]) { c.flyTo({ kind: "building", id }); check("fly"); settle("flight"); }
    c.backToCity(); settle("back");
  }
  for (const [dir, sx, sy] of [[1, w - 5, h - 5], [-1, 5, 5], [1, 5, h - 5], [-1, w - 5, 5]]) { for (let k = 0; k < 7; k++) { c.zoomStep(dir, sx, sy); check("burst"); settle("burst", 4); } settle("burst"); }
  // resizes, the last two of which raise the lowest level
  c.input.panBy(5e4, 5e4);
  for (const [W, H] of [[360, 640], [1920, 1080], [w, h], [7000, 4000], [8000, 600], [w, h]]) { measure(W, H); settle("resize"); }
  // the view grows past the lowest level while a move runs: towards a building, towards home, and during a follow
  c.fit(); settle("fit");
  if (list.length) {
    c.flyTo({ kind: "building", id: list[list.length - 1].id }); settle("mid", 8); measure(8000, 600); settle("resize in a flight"); measure(w, h); settle("back");
    c.flyTo({ kind: "building", id: list[0].id }); settle("in"); c.fit(); settle("mid", 8); measure(8000, 600); settle("resize on the way home"); measure(w, h); settle("back");
    c.zoomStep(1); settle("in"); c.zoomStep(-1, w - 5, h - 5); settle("mid", 3); measure(8000, 600); settle("resize in a step"); measure(w, h); settle("back");
    const f = list[list.length - 1];
    st.figures.set("a", { at: { x: f.x + f.w, y: f.y + f.h } });
    c.focusAgent("a", { follow: true }); check("follow"); settle("follow", 40); measure(8000, 600); settle("resize in a follow", 40); measure(w, h); settle("follow", 40);
    st.figures.get("a").at = { x: -5e4, y: 5e4 }; settle("follow out of the city", 60);
    c.interact(); check("interact");
  }
  // a board's frame that looks outside the city
  c.start({ kind: "city" }, { zoom: 1 / 16, ox: 9e4, oy: -9e4 }, 0); check("board"); measure(w + 1, h); c.tick(st.figures, (T += 16)); check("board resized");
  // a plan that shrinks to none, with the camera at a far corner
  c.start({ kind: "city" }, null, 0); c.input.panBy(-5e4, -5e4); st.plan = many(0); c.replan(st.plan.extent); check("replan"); settle("replan");
}
console.log(JSON.stringify({ worst, checks, bad }));
"""


@needs_node
def test_no_camera_position_shows_anything_beyond_the_citys_extent(tmp_path):
    """CITY-LOOK 6.2 and CC: at every size, level, pan, pinch, flight, resize or change of plan the whole view stays inside the reach, and the reach inside `plan.extent`."""
    o = run_node(tmp_path, OUTSIDE.replace("@PLANTED@", "false"))
    assert o["checks"] > 20000 and o["worst"] <= 1e-6 and o["bad"] == [], f"outside the city by {o['worst']} px: {o['bad']}"


@needs_node
def test_the_never_outside_check_finds_a_clamp_of_the_free_area(tmp_path):
    o = run_node(tmp_path, OUTSIDE.replace("@PLANTED@", "true"))
    assert o["worst"] > 1, "the check above can fail: with the free area's clamp a panel's margin shows beyond the edge"


COUNTS = RIG + r"""
const DESK = { top: 80, right: 60, bottom: 60, left: 354 }, PHONE = { top: 128, right: 0, bottom: 8, left: 0 };
// the panels as the real frame measures them; the feed takes the lower half of what is left, the drawer 466 px on the right, the phone's half sheet 430 of 844
const feed = (h) => ({ ...DESK, bottom: 16 + (h - 104) / 2 + 8 });
const closed = [["desk", 1920, 1080, DESK], ["desk", 1440, 900, DESK], ["desk", 1280, 720, DESK], ["desk", 1024, 640, DESK], ["phone", 390, 760, PHONE], ["phone", 360, 640, PHONE]];
const open = [];
for (const [w, h] of [[1920, 1080], [1440, 900], [1280, 720]]) open.push(["desk", w, h, feed(h)], ["desk", w, h, { ...DESK, right: 466 }], ["desk", w, h, { ...feed(h), right: 466 }]);
for (const [w, h] of [[390, 760], [360, 640]]) open.push(["phone", w, h, { ...PHONE, bottom: Math.round(h * 430 / 844) }]);
/** a building counts when half its footprint is in the free area, or its visible part covers 90 % of the free width and half the building's height */
const counted = (f, r) => {
  const ix = Math.max(0, Math.min(f.x + f.w, r.x + r.w) - Math.max(f.x, r.x)), iy = Math.max(0, Math.min(f.y + f.h, r.y + r.h) - Math.max(f.y, r.y));
  return ix * iy >= 0.5 * f.w * f.h - 1e-6 || (ix >= 0.9 * r.w && iy >= 0.5 * f.h);
};
const rows = [];
for (const [shut, views] of [[true, closed], [false, open]]) for (const [layout, w, h, insets] of views) for (const cols of [3, 4, 5, 8, 9, 13, 14]) for (const n of [1, 2, 3, 6, 20]) {
  const plan = cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols, floors: 1 + i % 4 })));
  const { c } = rig(plan, { levels: levelsOf(layout), zInt: zInt(layout) });
  const cam = c.camera;
  c.measure({ w, h, insets: { ...insets } });
  c.start({ kind: "city" }, null, 0);
  const count = () => {
    const z = cam.zoom;
    const free = { x: cam.x + (-w / 2 + insets.left) / z, y: cam.y + (-h / 2 + insets.top) / z, w: (w - insets.left - insets.right) / z, h: (h - insets.top - insets.bottom) / z };
    return plan.buildings.filter((f) => counted(f, free)).length;
  };
  const zoom = cam.zoom, first = count();
  // the run of first projects that the world's rule frames, and how many of them the camera really shows
  const i = cam.insets, box = overviewOf(plan, { w: Math.max(80, w - i.left - i.right) / zoom, h: Math.max(80, h - i.top - i.bottom) / zoom });
  const held = plan.buildings.findLastIndex((f) => f.x >= box.x && f.y >= box.y && f.x + f.w <= box.x + box.w && f.y + f.h <= box.y + box.h) + 1;
  const free0 = { x: cam.x + (-w / 2 + i.left) / zoom, y: cam.y + (-h / 2 + i.top) / zoom, w: (w - i.left - i.right) / zoom, h: (h - i.top - i.bottom) / zoom };
  const shown = plan.buildings.slice(0, held).filter((f) => counted(f, free0)).length;
  // the most at any pan: rows every 32 px, and across each row the places where a building's edge or centre meets the free area's centre
  let most = first;
  const e = plan.extent;
  const xs = [...new Set(plan.buildings.flatMap((f) => [f.x + f.w / 2, f.x, f.x + f.w, f.x - 1800 + f.w / 2, f.x + 1800 + f.w / 2].map((q) => q - (insets.left - insets.right) / 2 / zoom)))];
  for (let y = e.y + h / 2 / zoom; y <= e.y + e.h - h / 2 / zoom; y += 32) for (const x of xs) {
    cam.x = x; cam.y = y; cam.clamp();
    most = Math.max(most, count());
  }
  rows.push({ shut, view: `${layout} ${w}x${h} ${JSON.stringify(insets)}`, size: `${w}x${h}`, lowest: zoom === levelsOf(layout)[0], cols, n, first, most, held, shown });
}
console.log(JSON.stringify(rows));
"""


#: CC, three columns, the panels closed: how many buildings the overview shows with 1, 2, 3 and 6 projects
SHOWN = {"1440x900": (1, 2, 3, 4), "390x760": (1, 2, 3, 4), "1920x1080": (1, 2, 3, 6), "1024x640": (1, 2, 2, 2)}


@needs_node
def test_the_overview_shows_every_project_of_its_run_at_the_lowest_level(tmp_path):
    """CC (replaces W2-56's "at most 2 buildings at the lowest level"): the overview frames as many first projects as are at least half seen. So the old counts of
    two, and of at most three at any pan, are no rule any more: in the compact city neighbours stand 384 px apart and a large window holds many."""
    rows = run_node(tmp_path, COUNTS)
    assert len(rows) == (6 + 11) * 7 * 5
    seen = set()
    for r in rows:
        assert r["lowest"] is True, f"the overview is at the layout's lowest level: {r}"
        assert r["first"] >= 1 and r["most"] >= r["first"], f"at least one building in the free area: {r}"
        if r["shut"]:
            assert r["shown"] == r["held"] >= 1, f"every project of the framed run is in the free area, with the panels closed: {r}"
            if r["cols"] == 3 and r["size"] in SHOWN and r["n"] <= 6:
                assert r["first"] == SHOWN[r["size"]][(1, 2, 3, 6).index(r["n"])], r
                seen.add((r["size"], r["n"]))
    assert len(seen) == 16, "every size and number of the table was visited"


# --- a placed level is held only while a gesture, a flight or a glide is under way (review round 1: H2, M1, L5) ------------------------------------------------------

REST = RIG + r"""
import { attachInput } from "@JS@/blocks/world-input.js";
const M = { w: 390, h: 760, insets: { ...ZERO } };
/** the camera with the world's own input on a fake element, the handlers as city_view-world.js wires them */
function wired() {
  const set = levelsOf("phone");
  const r = rig(mkPlan(), { levels: set });
  const listeners = {}, win = {};
  const el = { classList: { add: () => {}, remove: () => {} }, addEventListener: (t, fn) => { (listeners[t] ||= []).push(fn); }, removeEventListener: () => {},
    getBoundingClientRect: () => ({ left: 0, top: 0, width: M.w, height: M.h }), setPointerCapture: () => {}, ownerDocument: { defaultView: { addEventListener: (t, fn) => { (win[t] ||= []).push(fn); }, removeEventListener: () => {} } } };
  r.c.start({ kind: "city" }, null, 0.25);
  r.c.measure(M);
  attachInput(el, r.c.input, { ignore: () => false, pick: () => null, click: () => {}, doubleClick: () => {}, hover: () => {}, interact: () => r.c.interact(), release: () => r.c.release(),
    overview: () => r.c.fit(), zoomStep: (s, x, y) => r.c.zoomStep(s, x, y) }, { now: () => T });
  const fire = (type, e) => { for (const fn of listeners[type] || []) fn({ target: el, preventDefault: () => {}, stopPropagation: () => {}, button: 0, pointerType: "touch", deltaMode: 0, ctrlKey: false, ...e }); };
  const ptr = (type, id, x, y) => fire(type, { pointerId: id, clientX: x, clientY: y });
  const trackpad = (dy) => fire("wheel", { clientX: 200, clientY: 300, deltaY: dy, ctrlKey: true });
  const state = () => ({ zoom: r.c.camera.zoom, level: r.c.level(), free: r.c.camera.freeZoom, inSet: set.includes(r.c.camera.zoom), cityRest: r.c.cityRest() });
  return { ...r, el, fire, ptr, trackpad, state, set, blur: () => { for (const fn of win.blur || []) fn({}); } };
}
"""

AT_REST = REST + r"""
const out = {};
{ // L5: fit pressed within the trackpad pinch's 180 ms is not cancelled by it
  const w = wired();
  w.c.flyTo({ kind: "building", id: "p0" }, { animate: false });
  for (let i = 0; i < 6; i++) { w.trackpad(12); w.run(16); }
  w.c.fit();
  w.run(2000);
  out.fit = { ...w.state(), lowest: w.c.camera.lowest() };
  // and "+" within it ends a step above, with the pinch over
  for (let i = 0; i < 6; i++) { w.trackpad(-7); w.run(16); }
  w.c.zoomStep(1);
  w.run(2000);
  out.plus = w.state();
}
{ // a camera whose zoom is a fraction at rest (whatever left it there) is still placed at a level
  const w = wired();
  w.c.camera.zoom = 1.28;
  out.fraction = { level: w.c.level(), want: w.c.camera.snapZoom(1.28) };
  w.c.setCityRest({ x: 100, y: 100, zoom: 0.483 });
  out.seeded = w.c.cityRest().zoom;
  const started = wired();
  started.c.start({ kind: "building", id: "p0" }, null, 0.25, { cityRest: { x: 100, y: 100, zoom: 0.483 } });
  out.startSeeded = started.c.cityRest().zoom;
}
{ // random sequences of input: after 2 s without any, the zoom is a level of the set, the pieces stand at it and no free zoom is left
  let seed = 7;
  const rnd = (n) => { seed = (seed * 48271) % 2147483647; return seed % n; };
  const bad = [];
  for (let round = 0; round < 400 && bad.length < 3; round++) {
    const w = wired();
    const down = new Set();
    const acts = [];
    const n = 3 + rnd(30);
    for (let i = 0; i < n; i++) {
      const kind = rnd(14), id = 1 + rnd(3), x = 20 + rnd(350), y = 20 + rnd(700);
      acts.push([kind, id]);
      if (kind === 0 && !down.has(id)) { down.add(id); w.ptr("pointerdown", id, x, y); }
      else if (kind <= 2 && down.has(id)) w.ptr("pointermove", id, x, y);
      else if (kind === 3 && down.has(id)) { down.delete(id); w.ptr("pointerup", id, x, y); }
      else if (kind === 4 && down.has(id)) { down.delete(id); w.ptr("pointercancel", id, x, y); }
      else if (kind === 5) w.fire("wheel", { clientX: x, clientY: y, deltaY: [-120, 120, -30, 30][rnd(4)] });
      else if (kind === 6) w.trackpad(rnd(41) - 20);
      else if (kind === 7) w.c.zoomStep(rnd(2) ? 1 : -1);
      else if (kind === 8) w.c.fit();
      else if (kind === 9) w.c.flyTo({ kind: "building", id: "p" + rnd(8) });
      else if (kind === 10) w.c.backToCity();
      else if (kind === 11) w.c.focusRoom({ x: rnd(3000), y: rnd(2000), w: 300, h: 200 });
      else if (kind === 12) { down.clear(); w.blur(); }
      else w.run(16 * (1 + rnd(20)));
    }
    for (const id of down) w.ptr(rnd(2) ? "pointerup" : "pointercancel", id, 200, 300);
    w.run(2000);
    const s = w.state();
    if (!(s.inSet && s.level === s.zoom && !s.free && (!s.cityRest || w.set.includes(s.cityRest.zoom)))) bad.push({ round, s, acts });
  }
  out.bad = bad;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_at_rest_the_placed_level_is_the_zoom_and_a_level_of_the_set_whatever_ended_the_move(tmp_path):
    o = run_node(tmp_path, AT_REST)
    f = o["fit"]
    assert f["zoom"] == f["lowest"] and f["level"] == f["zoom"] and f["free"] is False, f"fit within a trackpad pinch's settle reaches the overview: {f}"
    assert o["plus"]["inSet"] is True and o["plus"]["level"] == o["plus"]["zoom"] and o["plus"]["free"] is False, o["plus"]
    assert o["fraction"]["level"] == o["fraction"]["want"], "at rest a zoom out of the set is placed at the nearest level"
    assert o["seeded"] in (0.25, 0.5, 1), f"the city's rest is kept as a level: {o['seeded']}"
    assert o["startSeeded"] == o["seeded"] == 0.5, f"`start` keeps it as the same level, before the view is measured too: {o['startSeeded']}"
    assert o["bad"] == [], f"after 2 s without input: {o['bad']}"


CUT = REST + r"""
const out = {};
const moves = {
  zoomStep: (w) => w.c.zoomStep(2),
  fit: (w) => w.c.fit(),
  flyTo: (w) => w.c.flyTo({ kind: "building", id: "p5" }),
  backToCity: (w) => w.c.backToCity(),
  focusRoom: (w) => w.c.focusRoom({ x: w.st.plan.buildings[3].x, y: w.st.plan.buildings[3].y, w: 300, h: 200 }),
  focusAgent: (w) => { const b = w.st.plan.buildings[2]; w.st.figures.set("p2/a", { at: { x: b.x + 100, y: b.y + 100 } }); w.c.focusAgent("p2/a", { follow: false }); },
};
for (const [name, move] of Object.entries(moves)) {
  const w = wired();
  w.c.flyTo({ kind: "building", id: "p0" }, { animate: false });
  for (let i = 0; i < 6; i++) { w.trackpad(8); w.run(16); }
  w.run(80);   // inside the trackpad pinch's 180 ms
  move(w);
  const a = w.c.camera.anim;
  const to = a ? { x: a.tx, y: a.ty, zoom: a.tz } : null;
  const free = w.c.camera.freeZoom;
  w.run(2000);
  out[name] = { to, free, at: { x: w.c.camera.x, y: w.c.camera.y, zoom: w.c.camera.zoom } };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_every_move_the_camera_starts_within_a_trackpad_pinchs_settle_reaches_its_end(tmp_path):
    o = run_node(tmp_path, CUT)
    assert len(o) == 6
    for name, m in o.items():
        assert m["to"] is not None and m["free"] is False, f"{name}: a move under way and no free zoom left: {m}"
        assert m["at"]["zoom"] == m["to"]["zoom"] and abs(m["at"]["x"] - m["to"]["x"]) < 1 and abs(m["at"]["y"] - m["to"]["y"]) < 1, f"{name}: the pinch's settle does not cut it short: {m}"


BACK_HOME = RIG + r"""
const run_ = (c, st) => { for (let t = 0; t < 2400; t += 16) { T += 16; c.tick(st.figures, T); } };
const M = { w: 1440, h: 900, insets: { ...INSETS } }, SMALL = { w: 1024, h: 640, insets: { ...INSETS } };
const at = (c) => ({ x: Math.round(c.camera.x), y: Math.round(c.camera.y), zoom: c.camera.zoom, home: c.home() && c.home().kind });
const out = {};
const tour = (first) => {
  const plan = mkPlan(Array.from({ length: 20 }, (_, i) => ({ id: "p" + i, cols: 4 })));
  const { c, st } = rig(plan);
  c.measure(M); c.start({ kind: "city" }, null, 1); run_(c, st);
  first(c); run_(c, st);
  const left = at(c);
  c.flyTo({ kind: "building", id: "p3" }); run_(c, st);
  c.measure(SMALL); run_(c, st);       // the window changes while the person is inside
  c.backToCity(); run_(c, st);
  const back = at(c);
  c.measure(M); run_(c, st);
  const resized = at(c);
  c.fit(); run_(c, st);
  return { left, back, resized, fit: at(c) };
};
out.untouched = tour(() => {});
out.fitted = tour((c) => c.fit());
out.panned = tour((c) => c.input.panBy(-600, -200));
console.log(JSON.stringify(out));
"""


@needs_node
def test_back_to_the_city_from_an_overview_the_person_never_left_frames_the_overview_as_the_button_does(tmp_path):
    """L5: a rest that was the overview is a home target again: "Back to the city" ends where the fit ends and a resize frames it again. A place the person moved to is
    given back as it was, with no home target."""
    o = run_node(tmp_path, BACK_HOME)
    for name in ("untouched", "fitted"):
        r = o[name]
        assert r["back"]["home"] == "city" and r["resized"] == r["fit"] and r["resized"] == r["left"], f"{name}: {r}"
    r = o["panned"]
    assert r["back"]["home"] is None and r["back"]["zoom"] == r["left"]["zoom"] and r["back"] != o["untouched"]["back"], f"panned: {r}"



REMOVALS = RIG + r"""
// M1: the camera is inside a building, the person has moved it, and an earlier project leaves the list. The steps are `world.set`'s: the replan, then the measure.
const INS = { desk: { top: 80, right: 60, bottom: 60, left: 354 }, phone: { top: 128, right: 0, bottom: 8, left: 0 } };
const list = (ids, cols) => ids.map((i) => ({ id: "p" + i, cols: cols(i) }));
const out = { cases: 0, moved: [] };
for (const [lay, w, h] of [["desk", 1440, 900], ["desk", 1920, 1080], ["phone", 390, 760]]) for (const [mix, cols] of [["threes", () => 3], ["mixed", (i) => [4, 3, 3, 5, 3, 4, 3, 3, 6][i % 9]], ["wide", () => 13]])
  for (const n of [2, 3, 7, 14, 19, 20]) for (const drop of n > 3 ? [0, 1, 2] : [0]) for (const at of [...new Set([drop + 1, n - 2, n - 1])].filter((k) => k > drop && k < n)) {
    const all = [...Array(n).keys()], levels = levelsOf(lay);
    const { c, st, run } = rig(mkPlan(list(all, cols)), { levels, bounds: () => reachOf(st.plan, { w: c.camera.viewW, h: c.camera.viewH }, levels) });
    const M = { w, h, insets: INS[lay] };
    c.measure(M); c.start({ kind: "building", id: "p" + at }, null, 1); c.input.panBy(3, 3); run(1200);
    const foot = () => st.plan.buildings.find((f) => f.id === "p" + at), cam = c.camera;
    const from = foot(), off = [cam.x - from.x, cam.y - from.y];
    st.plan = mkPlan(list(all.filter((i) => i !== drop), cols));
    const to = foot();
    c.replan(st.plan.extent, { from, to }); c.measure(M);
    const d = Math.hypot(cam.x - to.x - off[0], cam.y - to.y - off[1]) * cam.zoom;
    out.cases += 1;
    if (d > 1) out.moved.push([lay, w, mix, n, drop, at, Math.round(d)]);
  }
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_project_that_leaves_the_list_leaves_the_camera_over_the_same_place_of_the_building_the_person_is_in(tmp_path):
    """M1: the camera's offset within the focused footprint is kept when the plan changes, on every layout and size, whichever earlier project goes."""
    o = run_node(tmp_path, REMOVALS)
    assert o["cases"] > 300, o["cases"]
    assert o["moved"] == [], f"{len(o['moved'])} of {o['cases']} moved off their place (layout, width, cols, projects, removed, inside, px): {o['moved'][:8]}"


KEPT_HOME = RIG + r"""
const run_ = (c, st) => { for (let t = 0; t < 2400; t += 16) { T += 16; c.tick(st.figures, T); } };
const M = { w: 1440, h: 900, insets: { ...INSETS } };
const plan = mkPlan(Array.from({ length: 20 }, (_, i) => ({ id: "p" + i, cols: 4 })));
const first = rig(plan);
first.c.measure(M); first.c.start({ kind: "city" }, null, 1); run_(first.c, first.st);
const rest = first.c.cityRest();
const back = (give) => {
  const { c, st } = rig(plan);
  c.measure(M);
  give(c);
  run_(c, st);
  c.backToCity();
  run_(c, st);
  return c.home() && c.home().kind;
};
console.log(JSON.stringify({
  started: back((c) => c.start({ kind: "building", id: "p3" }, null, 1, { cityRest: rest })),
  set: back((c) => { c.start({ kind: "building", id: "p3" }, null, 1); c.setCityRest(rest); }),
}));
"""


@needs_node
def test_a_rest_given_from_one_control_to_another_is_still_the_overview(tmp_path):
    """The mount keeps the last rest through a remount and gives it to the next camera: what was the whole city's own view still is."""
    assert run_node(tmp_path, KEPT_HOME) == {"started": "city", "set": "city"}
