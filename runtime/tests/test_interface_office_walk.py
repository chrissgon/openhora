"""Tests of the building's walking (interface/js/office/astar.js, walk.js and the stage's walk pose, WP-3): the restored A* port and its old cases, the mover that
follows a path over the plan's walk cells at 3.2 tiles a second, the wander of idle figures, reduced motion, and the minors of the WP-2 review (a model change
shows its right frame at once, the loops stop while nobody sees the figures, a figure draws each frame once per model). Offline: Node and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_walk.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_blocks import run_node as run_blocks_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
DEMO = st.REPO / "interface" / "demo"

CLOCK = """
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
"""

# ---- 1. the A* port: the cases of its source (translated), and the grid's two searches

ASTAR = r"""
import { BLOCKED, FREE, SEAT, WalkGrid, PathFinder } from "@JS@/office/astar.js";
function gridFrom(rows) {
  const g = new WalkGrid(rows[0].length, rows.length);
  rows.forEach((r, y) => [...r].forEach((c, x) => g.set(x, y, c === "#" ? BLOCKED : c === "s" ? SEAT : FREE)));
  return g;
}
const pairs = (o) => { const r = []; for (let i = 0; i < o.length; i += 2) r.push([o[i], o[i + 1]]); return r; };
const res = {};
let g = gridFrom(["..... ".trim(), ".###.", "...#.", ".#..."]);
let pf = new PathFinder(g);
let o = [];
res.found = pf.find(0, 0, 4, 3, o);
let p = pairs(o);
res.steps = p.length;
res.last = p[p.length - 1];
let prev = [0, 0];
res.adjacent = true;
for (const [x, y] of p) { if (Math.abs(x - prev[0]) + Math.abs(y - prev[1]) !== 1 || !g.walkable(x, y)) res.adjacent = false; prev = [x, y]; }
g = gridFrom(["..#..", "..#..", "..#.."]);
pf = new PathFinder(g);
o = [1, 2, 3];
res.noPath = [pf.find(0, 0, 4, 0, o), o.length];
res.same = [pf.find(1, 1, 1, 1, o), o.length];
g = gridFrom([".s.", "..."]);
pf = new PathFinder(g);
o = [];
pf.find(0, 0, 2, 0, o);
res.avoids = !pairs(o).some(([x, y]) => x === 1 && y === 0);
pf.find(0, 0, 1, 0, o);
res.endsOnSeat = pairs(o);
g = gridFrom(["#..", "..."]);
res.blockedStart = new PathFinder(g).find(0, 0, 2, 1, []);
g = gridFrom(["......", "......", "......", "......"]);
o = [];
new PathFinder(g).find(0, 0, 5, 3, o);
let turns = 0, last = -1, pv = [0, 0];
for (const c of pairs(o)) { const d = c[0] !== pv[0] ? 0 : 1; if (last >= 0 && d !== last) turns++; last = d; pv = c; }
res.turns = turns;
g = gridFrom([".....", "....."]);
pf = new PathFinder(g);
res.reuse = true;
for (let i = 0; i < 200; i++) { o = []; if (!pf.find(0, 0, 4, 1, o) || o.length / 2 !== 5) res.reuse = false; }
g = gridFrom(["###", "#.#", "###"]);
res.nearest = [g.nearestWalkable(0, 0), g.nearestWalkable(1, 1), gridFrom(["###", "###"]).nearestWalkable(0, 0, 3)];
g = gridFrom(["..#.", "..#.", "...."]);
const seen = g.reachableFrom(0, 0);
res.reach = [...seen];
res.reachBlocked = [...gridFrom(["#."]).reachableFrom(0, 0)];
console.log(JSON.stringify(res));
"""


@needs_node
def test_the_astar_port_passes_the_cases_of_its_source(tmp_path):
    a = run_node(tmp_path, ASTAR)
    assert a["found"] is True and a["steps"] == 7 and a["last"] == [4, 3] and a["adjacent"] is True
    assert a["noPath"] == [False, 0], "no path: false, and `out` is emptied"
    assert a["same"] == [True, 0], "start equals goal: true and nothing to walk"
    assert a["avoids"] is True and a["endsOnSeat"] == [[1, 0]], "a seat is avoided unless it is the goal"
    assert a["blockedStart"] is True, "a figure on a blocked tile may start from it"
    assert a["turns"] <= 1, "paths prefer fewer turns"
    assert a["reuse"] is True, "the buffers are reused between searches without leaking state"
    assert a["nearest"] == [{"x": 1, "y": 1}, {"x": 1, "y": 1}, None]
    assert a["reach"] == [1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1], "everything is reachable through the gap, the blocked column is not"
    assert a["reachBlocked"] == [0, 0], "nothing is reachable from a blocked tile"


def test_the_port_keeps_its_licence_notice():
    path = OFFICE / "astar.js"
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1
    assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, ") and "MIT License, Copyright (c) 2026" in lines[1]
    assert "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
    for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                   'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
        assert any(needle in line for line in lines), needle
    assert not re.search(r"https?://", text), "the source is named, never linked"
    body = [line for line in lines if "validate: allow english-only" not in line]
    assert not any(portuguese.search(line) for line in body), "astar.js holds Portuguese"
    assert not re.search(r"[\xe0-\xff]", "\n".join(body)), "an accented letter outside the copyright holder's name"


# ---- 2. the mover

PLAN = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { createMover, gridOf, SPEED } from "@JS@/office/walk.js";
import { PathFinder } from "@JS@/office/astar.js";
const AX = 12, AY = 31;
const plan = planBuilding([{ key: "design", desks: 1 }]);
const room = plan.rooms.find((r) => r.role === "area" && r.key === "design");
const pointOf = (s) => ({ x: s.x - AX, y: s.y - AY });
const desk = pointOf(room.desks[0]);
const idle = pointOf(plan.idle[0]);
const tileOfFoot = (p) => [Math.floor((p.x + AX) / 16), Math.floor((p.y + AY) / 16)];
const cellAt = (cells, t) => cells.cells[t[1] * cells.w + t[0]];
const actor = (id, at, target) => ({ id, at: { ...at }, target: { ...target }, walk: null });
const out = {};
"""

WALK = PLAN + r"""
const { mover, setGrid } = createMover({ reduced: () => false, anchorOf: () => ({ x: AX, y: AY }) });
setGrid(plan.cells, { x: 0, y: 0 });
const a = actor("ada", desk, idle);
let now = 1000, steps = 0, walked = false, alwaysWalkable = true;
const startTile = tileOfFoot(a.at);
const samples = [];
while (mover(a, now) && steps < 2000) {
  walked = walked || a.walk !== null;
  const t = tileOfFoot(a.at);
  samples.push(a.walk);
  if (!(t[0] === startTile[0] && t[1] === startTile[1]) && cellAt(plan.cells, t) === 0) alwaysWalkable = false;
  now += 16; steps += 1;
}
const grid = gridOf(plan.cells);
const o = [];
new PathFinder(grid).find(startTile[0], startTile[1], tileOfFoot(idle)[0], tileOfFoot(idle)[1], o);
Object.assign(out, { steps, ms: steps * 16, arrived: a.at.x === idle.x && a.at.y === idle.y, walkNull: a.walk, walked, alwaysWalkable, tiles: o.length / 2, speed: SPEED,
  dirs: [...new Set(samples)] });
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_figure_walks_the_path_and_arrives_on_its_target(tmp_path):
    out = run_node(tmp_path, WALK)
    assert out["speed"] == 3.2, "Habblaud's speed, decision 12"
    assert out["steps"] < 2000, "it arrives"
    assert out["arrived"] is True, "it ends exactly on the target"
    assert out["walked"] is True and out["walkNull"] is None, "`walk` is set during the walk and null at the end"
    assert out["alwaysWalkable"] is True, "every tile the foot crosses after the first is walkable"
    assert out["tiles"] > 10, "the break room is a corridor and some rooms away"
    assert out["ms"] / 1000 >= (out["tiles"] - 2) / out["speed"], "the walk takes at least the path's tiles over the speed"
    assert set(out["dirs"]) <= {"left", "right", "up", "down"} and len(out["dirs"]) >= 2


SNAP = PLAN + r"""
const mk = (reduced, cells) => { const m = createMover({ reduced: () => reduced, anchorOf: () => ({ x: AX, y: AY }) }); m.setGrid(cells, { x: 0, y: 0 }); return m.mover; };
out.reduced = mk(true, plan.cells)(actor("a", desk, idle), 0);
const walled = { w: plan.cells.w, h: plan.cells.h, cells: Uint8Array.from(plan.cells.cells) };
for (let y = 12; y < 17; y++) for (let x = 0; x < walled.w; x++) walled.cells[y * walled.w + x] = 0;   // the corridor's rows
const b = actor("b", desk, idle);
out.walled = mk(false, walled)(b, 0);
out.walledWalk = b.walk;
const noGrid = createMover({ reduced: () => false, anchorOf: () => ({ x: AX, y: AY }) }).mover;
out.noGrid = noGrid(actor("c", desk, idle), 0);
const same = actor("d", desk, desk);
out.same = mk(false, plan.cells)(same, 0);
console.log(JSON.stringify(out));
"""


@needs_node
def test_reduced_motion_and_no_path_snap(tmp_path):
    out = run_node(tmp_path, SNAP)
    assert out["reduced"] is False, "under reduced motion the mover never moves a figure"
    assert out["walled"] is False and out["walledWalk"] is None, "a target no path reaches is a snap: a figure never stands stuck"
    assert out["noGrid"] is False and out["same"] is False


BLOCKED_TARGET = PLAN + r"""
const brk = plan.rooms.find((r) => r.role === "break");
const c = plan.cells;
let blocked = null;
for (let ty = Math.floor(brk.px.y / 16); ty < (brk.px.y + brk.px.h) / 16 && !blocked; ty++) {
  for (let tx = Math.floor(brk.px.x / 16); tx < (brk.px.x + brk.px.w) / 16 && !blocked; tx++) if (c.cells[ty * c.w + tx] === 0) blocked = [tx, ty];
}
const target = { x: blocked[0] * 16 + 8 - AX, y: blocked[1] * 16 + 11 - AY };
const { mover, setGrid } = createMover({ reduced: () => false, anchorOf: () => ({ x: AX, y: AY }) });
setGrid(c, { x: 0, y: 0 });
const a = actor("ada", desk, target);
let now = 0, steps = 0, bad = 0;
const goalTile = tileOfFoot(target);
while (mover(a, now) && steps < 3000) {
  const t = tileOfFoot(a.at);
  const isGoal = t[0] === goalTile[0] && t[1] === goalTile[1];
  if (!isGoal && t.join() !== tileOfFoot(desk).join() && cellAt(c, t) === 0) bad += 1;
  now += 16; steps += 1;
}
console.log(JSON.stringify({ steps, bad, onTarget: a.at.x === target.x && a.at.y === target.y, goalBlocked: cellAt(c, goalTile) === 0 }));
"""


@needs_node
def test_a_blocked_target_walks_to_the_nearest_walkable_tile(tmp_path):
    out = run_node(tmp_path, BLOCKED_TARGET)
    assert out["goalBlocked"] is True and out["steps"] < 3000
    assert out["onTarget"] is True, "the last waypoint is the target itself"
    assert out["bad"] == 0, "every waypoint before it is walkable"


# ---- 3. the stage's walk pose

STAGE_WALK = CLOCK + PLAN + r"""
import { createStage } from "@JS@/office/stage.js";
const { mover, setGrid } = createMover({ reduced: () => false, anchorOf: () => ({ x: AX, y: AY }) });
setGrid(plan.cells, { x: 0, y: 0 });
let calls = 0;
const sets = [], placed = [];
const makeFigure = (cast) => ({ el: { id: cast.id }, set: (m) => sets.push({ pose: m.pose, dir: m.dir, seated: m.seated }), setFrame: () => {} });
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: (el, p) => placed.push([p.x, p.y]), mover: (a, n) => { calls += 1; return mover(a, n); },
  view: { scale: 1, origin: { x: 0, y: 0 } } });
const cast = (pose, at, extra = {}) => ({ id: "ada", kind: "agent", model: { id: "ada", pose, dir: "down", seated: pose === "type" }, pose, at, ...extra });
stage.sync([cast("type", desk)]);
const first = sets.length;
stage.sync([cast("stand", idle)]);
const afterSync = sets.slice(first);
const ac = stage.actors.get("ada");
out.walkingNow = ac.walk;
out.statsWalking = stage.stats().walking;
let n = 0;
while (n < 3000 && (ac.at.x !== idle.x || ac.at.y !== idle.y)) { tick(16); n += 1; }
tick(16); tick(16);
const after = calls;
for (let i = 0; i < 20; i++) tick(16);
Object.assign(out, { afterSync, last: sets[sets.length - 1], walkSets: sets.filter((s) => s.pose === "walk").length, arrived: ac.at.x === idle.x && ac.at.y === idle.y,
  walkEnd: ac.walk, moverCallsAfter: calls - after, statsEnd: stage.stats().walking });
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_stage_draws_the_walk_pose_while_moving_and_the_cast_pose_after(tmp_path):
    out = run_node(tmp_path, STAGE_WALK)
    assert out["afterSync"][0]["pose"] == "walk" and out["afterSync"][0]["dir"] in ("left", "right", "up", "down") and out["afterSync"][0]["seated"] is False
    assert out["walkingNow"] in ("left", "right", "up", "down") and out["statsWalking"] == 1
    assert out["arrived"] is True and out["walkEnd"] is None and out["statsEnd"] == 0
    assert out["last"]["pose"] == "stand", "the cast's own pose on arrival"
    assert out["walkSets"] >= 2, "the figure is set again when it turns"
    assert out["moverCallsAfter"] == 0, "the move loop stops after arrival"


# ---- 4. the wander

WANDER = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
import { createWander, WANDER_MS } from "@JS@/office/walk.js";
const A = { x: 10, y: 10 }, B = { x: 50, y: 10 }, C = { x: 90, y: 10 };
const make = (reduced) => {
  const wander = createWander({ seed: "project-one", spots: [A, B] });
  const makeFigure = (cast) => ({ el: { id: cast.id }, set: () => {}, setFrame: () => {} });
  const stage = createStage({ raf, caf, now: () => T, reduced: () => reduced, makeFigure, place: () => {}, view: { scale: 1, origin: { x: 0, y: 0 } },
    tick: (actors, now) => wander.tick(actors, now, reduced) });
  return { wander, stage };
};
const cast = (at) => ({ id: "ada", kind: "agent", model: { id: "ada" }, pose: "stand", at, wander: true });
const out = {};
{
  const { wander, stage } = make(false);
  stage.sync([cast(A)]);
  const actor = stage.actors.get("ada");
  out.first = wander.tick(stage.actors, 1000, false);
  out.stillAt = [actor.target.x, actor.target.y];
  out.early = wander.tick(stage.actors, 1000 + 0.4 * WANDER_MS, false);
  out.moved = wander.tick(stage.actors, 1000 + 1.5 * WANDER_MS + 1, false);
  out.target = [actor.target.x, actor.target.y];
  stage.sync([cast(A)]);
  out.afterSame = [actor.target.x, actor.target.y];
  stage.sync([cast(C)]);
  out.afterNew = [actor.target.x, actor.target.y];
}
{
  const { wander, stage } = make(true);
  stage.sync([cast(A)]);
  const actor = stage.actors.get("ada");
  out.reducedTicks = [wander.tick(stage.actors, 1000, true), wander.tick(stage.actors, 1000 + 3 * WANDER_MS, true)];
  out.reducedTarget = [actor.target.x, actor.target.y];
}
{
  // a figure that is not a wanderer is never moved, and one that is walking is not at rest
  const { wander, stage } = make(false);
  stage.sync([{ ...cast(A), wander: false }]);
  const actor = stage.actors.get("ada");
  wander.tick(stage.actors, 0, false);
  out.notWanderer = wander.tick(stage.actors, 3 * WANDER_MS, false);
  actor.wander = true; actor.walk = "left";
  wander.tick(stage.actors, 4 * WANDER_MS, false);
  out.walkingMoved = wander.tick(stage.actors, 8 * WANDER_MS, false);
}
console.log(JSON.stringify({ ...out, interval: WANDER_MS }));
"""


@needs_node
def test_an_unchanged_cast_does_not_undo_a_wander(tmp_path):
    out = run_node(tmp_path, WANDER)
    assert out["first"] is False and out["stillAt"] == [10, 10], "the first tick only starts the rest"
    assert out["early"] is False, "the figure rests at least half the interval"
    assert out["moved"] is True and out["target"] == [50, 10], "after its rest it takes the other free spot"
    assert out["afterSame"] == [50, 10], "a read with the same casts does not send it back"
    assert out["afterNew"] == [90, 10], "a read with a new point retargets it"
    assert out["notWanderer"] is False and out["walkingMoved"] is False


@needs_node
def test_no_wander_under_reduced_motion(tmp_path):
    out = run_node(tmp_path, WANDER)
    assert out["reducedTicks"] == [False, False] and out["reducedTarget"] == [10, 10]


# ---- 5. the minors of the WP-2 review

FRAME = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
import { frameAt, phaseOf } from "@JS@/office/poses.js";
const ids = ["ada", "bruno", "clara", "dora", "eva", "fay", "gus", "hal"];
const id = ids.find((i) => frameAt("type", 300, false, phaseOf(i)) !== 0);
const log = [];
const makeFigure = () => ({ el: {}, set: () => log.push("set"), setFrame: (f) => log.push(`frame:${f}`) });
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: () => {}, view: { scale: 1, origin: { x: 0, y: 0 } } });
const cast = (step) => ({ id, kind: "agent", model: { id, step }, pose: "type", at: { x: 0, y: 0 } });
stage.sync([cast(1)]);
tick(300);
const before = log.length;
stage.sync([cast(2)]);
console.log(JSON.stringify({ log: log.slice(before), expected: frameAt("type", 300, false, phaseOf(id)), phase: phaseOf(id) }));
"""


@needs_node
def test_a_changed_model_shows_its_right_frame_at_once(tmp_path):
    out = run_node(tmp_path, FRAME)
    assert out["expected"] != 0
    assert out["log"] == ["set", f"frame:{out['expected']}"], "a figure set again is given its right frame in the same call"


ALIVE = CLOCK + r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const clone = (o) => JSON.parse(JSON.stringify(o));
const out = {};
const make = () => {
  const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
  w.set(clone(NORTHWIND_WORLD));
  return w;
};
const running = () => frames.length > 0;
{
  const w = make();
  tick(40);
  out.runningFirst = running();
  w.el.replaceChildren();
  tick(40); tick(40); tick(40);   // an ambient loop draws every 33 ms
  out.afterLeave = frames.length;
}
{
  const w = make();
  tick(40);
  out.runningSecond = running();
  w.el.closest = (sel) => (sel === ".wb-scr-03-away" ? {} : null);
  tick(40); tick(40); tick(40);
  out.afterAway = frames.length;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_loops_stop_while_the_world_is_away_or_its_figures_left_it(tmp_path):
    out = run_blocks_node(tmp_path, ALIVE.replace("@DEMO@", DEMO.as_uri()))
    assert out["runningFirst"] is True and out["runningSecond"] is True, "the fixture's figure animates, so the check is not vacuous"
    assert out["afterLeave"] == 0, "figures taken out of the element stop both loops"
    assert out["afterAway"] == 0, "an ancestor that has the away class stops both loops"


LATE = CLOCK + r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const clone = (o) => JSON.parse(JSON.stringify(o));
const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
let attached = false;
Object.defineProperty(w.el, "isConnected", { get: () => attached });
w.set(clone(NORTHWIND_WORLD));          // set before the frame is attached to the page (the first load)
for (let i = 0; i < 10; i++) tick(40);   // the first frames land while it is still not attached
const out = { framesWhileDetached: frames.length };
attached = true;
const before = w.stage.stats().renders;
for (let i = 0; i < 10; i++) tick(40);
out.running = w.stage.stats().running;
out.rendersAfter = w.stage.stats().renders - before;
// a host that never comes sleeps after the wait, and a read of the view wakes it again
const g = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
Object.defineProperty(g.el, "isConnected", { get: () => false });
g.set(clone(NORTHWIND_WORLD));
for (let i = 0; i < 400; i++) tick(40);
out.neverAttached = g.stage.stats().running;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_view_set_before_it_is_attached_waits_for_its_host_instead_of_sleeping(tmp_path):
    """The WP-3 review's first-load stall: the stage's first frame found its element not yet in the page, put both loops to sleep, and nothing woke them
    until the next read of the view (an unchanged read draws nothing), so a figure set to walk stood still."""
    out = run_blocks_node(tmp_path, LATE.replace("@DEMO@", DEMO.as_uri()))
    assert out["framesWhileDetached"] > 0, "the loops stay armed while the host is not attached"
    assert out["running"] is True and out["rendersAfter"] > 0, "once attached, the figures are drawn and animate"
    assert out["neverAttached"] is False, "the wait is bounded: a host that never comes lets the loops sleep"


CACHE = r"""
import "@FAKE@";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
let count = 0;
const f = createFigure({ paint: () => { count += 1; } });
const model = (step) => ({ name: "Ada", look: LOOKS.ada, state: "working", pose: "type", dir: "up", step });
f.set(model("a"));
const afterSet = count;
f.setFrame(0); f.setFrame(1); f.setFrame(0); f.setFrame(1);
const afterFrames = count;
f.set(model("b"));
f.setFrame(0); f.setFrame(1);
console.log(JSON.stringify({ afterSet, afterFrames, afterNew: count }));
"""


@needs_node
def test_a_figure_draws_each_frame_once_per_model(tmp_path):
    out = run_blocks_node(tmp_path, CACHE.replace("@DEMO@", DEMO.as_uri()))
    assert out["afterSet"] == 1
    assert out["afterFrames"] == 2, "frames 0 (from set) and 1 are each drawn once, then taken from the cache"
    assert out["afterNew"] == 4, "a new model draws its frames again"


# ---- 6. the files

def test_the_walk_module_is_pure_and_the_stage_stringifies_a_model_only_through_redraw():
    banned = ["setInterval", "setTimeout", "Date.now", "new Date(", "document", "window", "requestAnimationFrame"]
    for name in ("walk.js", "astar.js", "stage.js"):
        text = strip_js((OFFICE / name).read_text(encoding="utf-8"))
        for word in banned:
            assert word not in text, f"{name} holds {word}"
        assert (OFFICE / name).read_text(encoding="utf-8").startswith("// @ts-check")
    stage = strip_js((OFFICE / "stage.js").read_text(encoding="utf-8"))
    assert stage.count("JSON.stringify") == 1, "a model is stringified in one place, `redraw`"
    assert "any" not in re.findall(r"@type \{(\w+)", (OFFICE / "stage.js").read_text(encoding="utf-8")) and "{any}" not in (OFFICE / "stage.js").read_text(encoding="utf-8")
