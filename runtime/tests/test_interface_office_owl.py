"""Tests of the Reception's owl (WP-6): its pixels as the building draws them (interface/js/office/carried.js, the maintainer's canvas art with the new envelope
and hop, and the owl at its keyboard), its element (interface/js/blocks/world-owl.js: the raised wing is a button of its own), its trips (interface/js/office/owl-trips.js: when the Reception
hands work to an agent the owl walks an envelope to it and back, one trip at a time, none under reduced motion), the world that casts it (interface/js/app/world.js)
and the building view that draws and moves it. Offline: Node, the blocks' fake document and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_owl.py
"""
from __future__ import annotations

import json

from test_interface_app_world import AGENTS, ENTRY, PENDING, STATUS, reads
from test_interface_blocks import needs_node, run_node

ENVELOPE = ["aaaaaaa", "aafffaa", "afafafa", "affaffa", "aaaaaaa"]
OUTLINE, WHITE = [0x1b, 0x1e, 0x29, 255], [255, 255, 255, 255]

# ---- the pixels

DRAW = r"""
import "@FAKE@";
import { createOwl } from "@JS@/blocks/world-owl.js";
import { paintEnvelope, paintOwl, OWL_BOX, ENVELOPE_ROWS } from "@JS@/office/carried.js";
import { CANVAS_PIECES } from "@JS@/office/canvas/index.js";
const px = (b, x, y) => Array.from(b.data.slice((y * b.w + x) * 4, (y * b.w + x) * 4 + 4));
const row = (b, y) => Array.from(b.data.slice(y * b.w * 4, (y + 1) * b.w * 4));
const env = paintEnvelope();
const out = { envW: env.w, envH: env.h, envRows: ENVELOPE_ROWS.length, box: [OWL_BOX.w, OWL_BOX.h] };
out.envelope = [];
for (let y = 0; y < 5; y++) { let r = ""; for (let x = 0; x < 7; x++) { const p = px(env, x, y); r += p[0] === 0x1b ? "a" : p[0] === 255 ? "f" : "?"; } out.envelope.push(r); }
const idle = CANVAS_PIECES.owl.paint(0), raise = CANVAS_PIECES.owl.paint(1);
const same = (buf, src, y) => { for (let r = 0; r < src.h; r++) if (JSON.stringify(row(buf, r + y)) !== JSON.stringify(row(src, r))) return false; return true; };
// through the element: the buffer the paint hook was given
const bufs = new Map();
const owl = createOwl({ paint: (canvas, buf) => bufs.set(canvas, buf) });
const shown = () => bufs.get(owl.el.children.find((c) => bufs.has(c)));
owl.set({ frame: "idle", scale: 2 });
out.idleRow0Clear = row(shown(), 0).every((v) => v === 0);
out.idle = same(shown(), idle, 1);
owl.set({ frame: "raise", scale: 2 });
out.raise = same(shown(), raise, 1);
out.raiseDiffers = !same(shown(), idle, 1);
owl.set({ frame: "idle", scale: 2, pose: "walk", dir: "down" });
owl.setFrame(1);
out.hopY0 = same(shown(), idle, 0);
owl.setFrame(2);
out.walkFrame0 = same(shown(), idle, 1);
owl.set({ frame: "idle", scale: 2, pose: "walk", dir: "down", carrying: "envelope" });
const carried = shown();
out.carryAt = [0, 1, 2, 3, 4].map((y) => [0, 1, 2, 3, 4, 5, 6].map((x) => px(carried, 9 + x, 15 + y)));
out.carryOutlineIsOwls = JSON.stringify(px(carried, 9, 15)) === JSON.stringify(px(paintEnvelope(), 0, 0));
owl.set({ frame: "idle", scale: 2, pose: "walk", dir: "down", carrying: "envelope" });
owl.setFrame(1);
const hopped = shown();
out.carryHop = JSON.stringify(px(hopped, 9, 14)) === JSON.stringify(px(paintEnvelope(), 0, 0));
const flipped = paintOwl({ walking: false, flip: true });
out.flipMirrors = JSON.stringify(px(flipped, 25 - 5, 7)) === JSON.stringify(px(paintOwl({}), 5, 7));
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_envelope_is_seven_by_five_in_the_owls_outline_and_white(tmp_path):
    out = run_node(tmp_path, DRAW)
    assert (out["envW"], out["envH"], out["envRows"]) == (7, 5, 5)
    assert out["envelope"] == ENVELOPE, "the exact pixels of the spec"


@needs_node
def test_the_owl_draws_the_canvas_frames_and_hops_while_walking(tmp_path):
    out = run_node(tmp_path, DRAW)
    assert out["box"] == [26, 25], "the owl's box is the piece's 26 by 24 and the hop's row"
    assert out["idleRow0Clear"] and out["idle"], "perched, the idle frame is drawn at y 1"
    assert out["raise"] and out["raiseDiffers"], "the raised wing is the canvas's second frame, at y 1"
    assert out["hopY0"], "an odd frame of the walk draws the owl 1 px higher"
    assert out["walkFrame0"], "an even frame draws it at y 1"
    assert out["carryAt"][0][0] == OUTLINE and out["carryAt"][1][2] == WHITE and out["carryAt"][2][1] == WHITE and out["carryAt"][3][3] == OUTLINE
    assert out["carryOutlineIsOwls"], "the envelope is drawn over the belly at (9, 15) of the box on an even frame"
    assert out["carryHop"], "and one row higher on an odd frame"
    assert out["flipMirrors"], "walking left mirrors the owl"


# ---- the owl at work

TYPING = r"""
import { OWL_BOX, OWL_WORK, WORK_BEATS, paintOwl, paintOwlAtWork, workLook } from "@JS@/office/carried.js";
import { ROWS, PALETTE } from "@JS@/office/canvas/owl.js";
const hex = (b, x, y) => { const i = (y * b.w + x) * 4; return b.data[i + 3] ? "#" + [0, 1, 2].map((k) => b.data[i + k].toString(16).padStart(2, "0")).join("") : "."; };
const out = { widths: [], beats: WORK_BEATS };
for (const eyes of Object.values(OWL_WORK.eyes)) for (const row of Object.values(eyes)) out.widths.push(row.length);
const at0 = paintOwlAtWork(0), at1 = paintOwlAtWork(1);
out.box = [at0.w, at0.h, OWL_BOX.w, OWL_BOX.h];
// the head is the canvas's own, but for the eyes: rows 1 to 6 and 12, one row lower in the box
out.head = [1, 2, 3, 4, 5, 6, 12].every((r) => [...ROWS[0][r]].every((c, x) => c === "." || hex(at0, x, r + 1) === PALETTE[c]));
const diff = (a, b) => { let n = 0; for (let i = 0; i < a.data.length; i += 4) if (a.data[i] !== b.data[i] || a.data[i + 3] !== b.data[i + 3]) n += 1; return n; };
out.moves = diff(at0, at1); out.notIdle = diff(at0, paintOwl({}));
const looks = Array.from({ length: WORK_BEATS }, (_, b) => workLook(b));
out.alternate = looks.every((l, b) => l.left === (b % 2 === 0));
out.kinds = new Set(looks.map((l) => JSON.stringify(l))).size;
out.shut = looks.filter((l) => l.eyes === "shut").length; out.first = looks[0]; out.wraps = JSON.stringify(workLook(WORK_BEATS)) === JSON.stringify(looks[0]);
out.belowKeys = [23, 24].every((y) => [...Array(OWL_BOX.w).keys()].every((x) => hex(at0, x, y) === "."));
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_owls_typing_is_the_canvas_owl_with_wings_that_take_turns(tmp_path):
    out = run_node(tmp_path, TYPING)
    assert set(out["widths"]) == {26} and out["box"] == [26, 25, 26, 25]
    assert out["head"] and out["moves"] > 10 and out["notIdle"] > 50
    assert out["alternate"] and out["kinds"] == 8 and out["shut"] == 2 and out["wraps"]
    assert out["first"] == {"left": True, "nod": 0, "eyes": "screen"}, "the still picture of reduced motion looks at the monitor"
    assert out["belowKeys"], "nothing is drawn under the keyboard: the counter shows there"


TYPES = r"""
import "@FAKE@";
import { createOwl } from "@JS@/blocks/world-owl.js";
import { paintOwl, paintOwlAtWork, WORK_BEATS } from "@JS@/office/carried.js";
const bufs = new Map(); const nodes = new Set(); const pictures = new Set();
const owl = createOwl({ paint: (canvas, buf) => { nodes.add(canvas); pictures.add(buf); bufs.set(canvas, buf); } });
const shown = () => bufs.get(owl.el.children.find((c) => bufs.has(c)));
const is = (b) => Buffer.from(shown().data).equals(Buffer.from(b.data));
owl.set({ frame: "type", scale: 2 });
const out = { still: is(paintOwlAtWork(0)), wrong: [] };
for (let b = 1; b <= WORK_BEATS * 2; b++) { owl.setFrame(b % 4); if (!is(paintOwlAtWork(b))) out.wrong.push(b); }
out.made = pictures.size; out.nodes = nodes.size; out.wing = owl.el.children.some((c) => c.tagName === "BUTTON");
owl.mark(true); out.markKeeps = is(paintOwlAtWork(WORK_BEATS * 2));
owl.setFrame(1); owl.set({ frame: "type", scale: 2, marked: true }); out.readKeeps = is(paintOwlAtWork(1));
owl.set({ frame: "type", scale: 2, pose: "walk", dir: "down", carrying: "envelope" }); out.walks = is(paintOwl({ walking: true, carrying: "envelope" }));
owl.set({ frame: "type", scale: 2 }); out.again = is(paintOwlAtWork(0));
owl.set({ frame: "idle", scale: 2 }); owl.setFrame(1); out.idle = is(paintOwl({}));
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_element_types_one_beat_per_frame_and_draws_each_look_once(tmp_path):
    out = run_node(tmp_path, TYPES)
    assert out["still"] and out["wrong"] == [] and out["made"] == 8 and out["wing"] is False
    assert out["nodes"] == 1, "every look is painted on one canvas: a press that starts on it ends on it, and the browser sends the click"
    assert out["markKeeps"] and out["readKeeps"], "a mark or a read does not start the typing over"
    assert out["walks"] and out["again"] and out["idle"]


WING = r"""
import "@FAKE@";
import { createOwl } from "@JS@/blocks/world-owl.js";
const calls = [];
const paint = () => {};
const owl = createOwl({ onOpen: () => calls.push("open"), onWing: () => calls.push("wing"), paint });
const buttons = () => owl.el.children.filter((c) => c.tagName === "BUTTON");
const out = { cls: owl.el.cls(), agent: owl.el.getAttribute("data-agent"), label: owl.el.getAttribute("aria-label") };
owl.set({ frame: "idle", scale: 2 });
out.idleButtons = buttons().length;
owl.set({ frame: "raise", scale: 2 });
out.raiseButtons = buttons().length;
const wing = buttons()[0];
out.wingLabel = wing.getAttribute("aria-label");
wing.click();
out.afterWing = [...calls];
owl.el.click();
out.afterBody = [...calls];
owl.setFrame(1);
out.keptOnFrame = buttons()[0] === wing;
owl.set({ frame: "raise", scale: 2, pose: "walk", dir: "right" });
out.walkingButtons = buttons().length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_wing_opens_the_oldest_card_and_the_body_the_drawer(tmp_path):
    out = run_node(tmp_path, WING)
    assert {"wb-blk", "wb-blk-wp-fig", "wb-blk-wp-owl"} <= set(out["cls"]) and out["agent"] == "planning" and out["label"] == "Reception"
    assert out["idleButtons"] == 0 and out["raiseButtons"] == 1 and out["wingLabel"] == "Open the Reception's oldest decision"
    assert out["afterWing"] == ["wing"], "the wing's click does not reach the body's handler"
    assert out["afterBody"] == ["wing", "open"], "a click on the rest of the owl opens the drawer"
    assert out["keptOnFrame"] is True, "a frame change keeps the button (and its focus)"
    assert out["walkingButtons"] == 0, "a walking owl has no wing to press"


# ---- the trips

TRIPS = r"""
import { createOwlTrips, DWELL_MS, QUEUE_CAP, BESIDE } from "@JS@/office/owl-trips.js";
const actor = (kind, at, target) => ({ kind, at: { ...at }, target: { ...target }, castAt: { ...target }, walk: null, carrying: null });
const mk = () => {
  const owl = actor("owl", { x: 100, y: 100 }, { x: 100, y: 100 });
  const ada = actor("agent", { x: 0, y: 0 }, { x: 50, y: 60 });
  return { owl, ada, actors: new Map([["planning", owl], ["ada", ada]]) };
};
const arrive = (a) => { a.at = { ...a.target }; a.walk = null; };
const out = { dwell: DWELL_MS, cap: QUEUE_CAP, beside: BESIDE };
"""

TRIP_ONE = TRIPS + r"""
{
  const { owl, ada, actors } = mk();
  const trips = createOwlTrips();
  trips.see([{ task: "1", to: "ada" }]);
  out.first = [trips.tick(actors, 0, false), owl.target, owl.carrying];
  trips.see([{ task: "1", to: "ada" }, { task: "2", to: "ada" }]);
  out.started = trips.tick(actors, 10, false);
  out.target = owl.target; out.carrying = owl.carrying;
  out.moving = trips.tick(actors, 20, false);
  arrive(owl);
  out.arrive = [trips.tick(actors, 30, false), owl.carrying];
  out.early = [trips.tick(actors, 30 + DWELL_MS - 1, false), owl.target, owl.carrying];
  out.leaves = [trips.tick(actors, 30 + DWELL_MS, false), owl.target, owl.carrying];
  arrive(owl);
  out.ends = [trips.tick(actors, 2000, false), trips.tick(actors, 2010, false)];
  trips.see([{ task: "1", to: "ada" }, { task: "2", to: "ada" }]);
  out.noRepeat = [trips.tick(actors, 3000, false), owl.carrying];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_first_read_starts_no_trip_and_a_new_task_starts_one(tmp_path):
    out = run_node(tmp_path, TRIP_ONE)
    assert out["first"] == [False, {"x": 100, "y": 100}, None], "the page's first read shows the state, not a change"
    assert out["started"] is True
    assert out["target"] == {"x": 50 + out["beside"]["x"], "y": 60 + out["beside"]["y"]}, "beside the receiver's desk (its target), not where it is now"
    assert out["carrying"] == "envelope"
    assert out["moving"] is False
    assert out["arrive"] == [False, "envelope"], "on arrival it waits and still carries"
    assert out["early"] == [False, {"x": 50 + out["beside"]["x"], "y": 60 + out["beside"]["y"]}, "envelope"]
    assert out["leaves"] == [True, {"x": 100, "y": 100}, None], "after the dwell it hands the envelope over and goes back to its perch"
    assert out["ends"] == [False, False], "the trip ends on arrival"
    assert out["noRepeat"] == [False, None], "a task already seen makes no second trip"


TRIP_QUEUE = TRIPS + r"""
const run = (trips, actors, owl, from) => {
  let now = from, started = [];
  for (let i = 0; i < 200; i++) {
    const before = JSON.stringify(owl.target);
    trips.tick(actors, now, false);
    if (owl.carrying === "envelope" && JSON.stringify(owl.target) !== before) started.push(owl.target.x + "," + owl.target.y);
    arrive(owl);
    now += 100;
  }
  return started;
};
{
  const { owl, ada, actors } = mk();
  const bruno = actor("agent", { x: 0, y: 0 }, { x: 300, y: 40 });
  actors.set("bruno", bruno);
  const trips = createOwlTrips();
  trips.see([{ task: "0", to: "ada" }]);
  trips.see([1, 2, 3, 4, 5].map((n) => ({ task: String(n), to: n === 2 ? "ghost" : n === 3 ? "bruno" : "ada" })));
  out.started = run(trips, actors, owl, 0);
}
{
  const { owl, actors } = mk();
  const trips = createOwlTrips();
  trips.see([{ task: "a", to: "ada" }]);
  trips.see([{ task: "a", to: "ada" }, { task: "b", to: "ada" }]);
  trips.see([{ task: "a", to: "ada" }, { task: "b", to: "ada" }]);
  out.once = run(trips, actors, owl, 0).length;
  trips.see([{ task: "a", to: "ada" }]);
  trips.see([{ task: "a", to: "ada" }, { task: "b", to: "ada" }]);
  out.again = run(trips, actors, owl, 100000).length;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_trips_go_one_at_a_time_and_at_most_three_wait(tmp_path):
    out = run_node(tmp_path, TRIP_QUEUE)
    beside = out["started"]
    assert len(beside) == 2 and beside[0] == "70,67" and beside[1] == "320,47", \
        "5 new tasks queue the first 3 (tasks 4 and 5 are dropped), the task for an agent that is not drawn is skipped, and the others go one after another"
    assert out["once"] == 1, "a task id given in one call and again in the next is not queued twice"
    assert out["again"] == 1, "an id absent from a call and given again later is new"


TRIP_REDUCED = TRIPS + r"""
{
  const { owl, actors } = mk();
  const trips = createOwlTrips();
  trips.see([]);
  trips.see([{ task: "1", to: "ada" }]);
  out.reducedNoStart = [trips.tick(actors, 0, true), owl.target, owl.carrying];
  out.queueEmptied = trips.tick(actors, 10, false);
  trips.see([{ task: "2", to: "ada" }]);
  out.runs = [trips.tick(actors, 20, false), owl.carrying];
  out.endsAtPerch = [trips.tick(actors, 30, true), owl.target, owl.carrying];
  out.after = trips.tick(actors, 40, true);
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_no_trip_under_reduced_motion(tmp_path):
    out = run_node(tmp_path, TRIP_REDUCED)
    assert out["reducedNoStart"] == [False, {"x": 100, "y": 100}, None]
    assert out["queueEmptied"] is False, "reduced motion emptied the queue: nothing starts when it is lifted"
    assert out["runs"] == [True, "envelope"]
    assert out["endsAtPerch"] == [True, {"x": 100, "y": 100}, None], "a running trip ends at the perch"
    assert out["after"] is False


# ---- the world and the building view

def _status_with(task_agent: str, task_id: int, state: str = "planned") -> dict:
    status = json.loads(json.dumps(STATUS))
    status["requests"].append({"id": 900 + task_id, "flow": None, "state": "planned", "title": "A new request", "tasks": [
        {"id": task_id, "key": "k", "title": "A task", "agent": task_agent, "skill": "x", "state": state}]})
    return status


WORLD = r"""
import * as W from "@JS@/app/world.js";
import { openRows } from "@JS@/app/models/card.js";
const world = W.worldOf({ entry: E, reads: READS });
const owl = world.figures.find((f) => f.id === "planning");
const oldest = openRows({ pending: READS.pending.pending })[0];
console.log(JSON.stringify({ owl, oldest: oldest.id, origin: W.ORIGIN, desk: world.plan.receptionDesk, line: world.plan.receptionLine, kinds: world.figures.map((f) => f.kind || null), notDrawn: world.notDrawn || 0 }));
"""


@needs_node
def test_the_reception_is_the_owl_on_its_desk_while_a_decision_waits(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    out = run_node(tmp_path, consts + WORLD)
    owl = out["owl"]
    assert owl["kind"] == "owl" and owl["look"] is None
    assert owl["drawn"] == {"pose": "sit", "dir": "down", "at": {"x": out["origin"]["x"] + out["desk"]["x"] - 13, "y": out["origin"]["y"] + out["desk"]["y"] - 21},
                            "depth": out["origin"]["y"] + out["line"]}, "its feet 3 px into the top of the desk, sorted just after the desk's foot line"
    assert owl["oldestCard"] == out["oldest"] and owl["decisions"] == len(PENDING["pending"]), "the fixtures' pending rows have no agent: all are the Reception's"
    wanted = [{"task": str(t["id"]), "to": t["agent"]} for r in STATUS["requests"] for t in r["tasks"]
              if isinstance(t.get("agent"), str) and t["agent"] != "planning" and t["state"] not in ("done", "failed", "cancelled")]
    assert owl["deliveries"] == wanted and wanted, "the open tasks of other agents"
    assert [k for k in out["kinds"] if k] == ["owl"] and out["notDrawn"] == 0, "the owl is not counted among the agents drawn"


@needs_node
def test_a_decision_of_another_agent_is_not_the_receptions_to_open(tmp_path):
    pending = json.loads(json.dumps(PENDING))
    pending["pending"][0]["agent"] = "ada"
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads(pending=pending)}.items())
    out = run_node(tmp_path, consts + WORLD)
    assert out["owl"]["oldestCard"] == pending["pending"][1]["id"], "the first row that is the Reception's (no agent)"
    assert out["owl"]["decisions"] == len(pending["pending"]) - 1


VIEW = r"""
import "@FAKE@";
import { createInterior } from "@JS@/screens/building_view-interior.js";
import * as W from "@JS@/app/world.js";
import { paintPlan } from "@JS@/app/dress.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
let reduced = false;
const calls = [];
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const w = createInterior({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => reduced },
  handlers: { onCard: (n) => calls.push(["card", n]), onAgent: (id) => calls.push(["agent", id]) } });
const first = W.worldOf({ entry: E, reads: READS });
w.set(first);
const owlEl = () => w.el.querySelector('[data-agent="planning"]');
const out = { cls: owlEl().cls() };
const wing = owlEl().children.find((c) => c.tagName === "BUTTON");
out.hasWing = Boolean(wing);
wing.click();
owlEl().click();
out.calls = calls;
out.oldest = first.figures.find((f) => f.id === "planning").oldestCard;
out.twinCount = (w.el.querySelector(".wb-scr-03-twin").textContent || "").includes("more agent");
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_building_view_casts_the_owl_and_the_wing_reaches_on_card(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    out = run_node(tmp_path, consts + VIEW)
    assert "wb-blk-wp-owl" in out["cls"], "an element [data-agent=planning] with the owl's class"
    assert out["hasWing"] is True, "the Reception has decisions: the wing is raised"
    assert out["calls"] == [["card", out["oldest"]], ["agent", "planning"]], "the wing opens the oldest card, the body the Reception's drawer"
    assert out["twinCount"] is False


WALK = r"""
import "@FAKE@";
import { createInterior } from "@JS@/screens/building_view-interior.js";
import * as W from "@JS@/app/world.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
let reduced = false;
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const w = createInterior({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => reduced } });
w.set(W.worldOf({ entry: E, reads: READS }));
for (let i = 0; i < 10; i++) tick(16);
const owl = w.stage.actors.get("planning");
const perch = { ...owl.castAt };
const out = { atPerch: owl.at.x === perch.x && owl.at.y === perch.y };
w.set(W.worldOf({ entry: E, reads: NEXT }));
const clara = w.stage.actors.get("clara");
let walking = 0, carried = false, goal = null, minDist = Infinity, backAt = null, maxWalking = 0;
for (let i = 0; i < 6000; i++) {
  tick(16);
  if (w.stage.stats().walking > 0 && owl.walk) walking += 1;
  maxWalking = Math.max(maxWalking, w.stage.stats().walking);
  // the trip goes to where the receiver's desk was when it began (a wanderer may have left it since)
  if (owl.carrying === "envelope" && !carried) { carried = true; goal = { x: owl.target.x - 20, y: owl.target.y - 7 }; }
  if (goal) minDist = Math.min(minDist, Math.hypot(owl.at.x - (goal.x + 20), owl.at.y - (goal.y + 7)));
  if (carried && owl.carrying === null && owl.at.x === perch.x && owl.at.y === perch.y) { backAt = i; break; }
}
Object.assign(out, { walking, carried, minDist, backAt, ended: owl.carrying, home: owl.at.x === perch.x && owl.at.y === perch.y, maxWalking });
reduced = true;
w.set(W.worldOf({ entry: E, reads: NEXT2 }));
for (let i = 0; i < 200; i++) tick(16);
out.reducedAtPerch = owl.at.x === perch.x && owl.at.y === perch.y && owl.carrying === null && !owl.walk;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_owl_walks_to_the_receiver_and_back_in_the_view(tmp_path):
    nxt = reads(status=_status_with("clara", 77))
    after = reads(status=_status_with("clara", 78))
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads(), "NEXT": nxt, "NEXT2": after}.items())
    out = run_node(tmp_path, consts + WALK)
    assert out["atPerch"] is True
    assert out["carried"] is True and out["walking"] > 20, "it walked with the envelope"
    assert out["maxWalking"] >= 1
    assert out["minDist"] < 1, "it came beside the receiver"
    assert out["backAt"] is not None and out["home"] is True and out["ended"] is None, "and back to its perch, the envelope handed over"
    assert out["reducedAtPerch"] is True, "under reduced motion the owl never walks"


# ---- the review's fixes: wake, a failed read, the wing's focus

LATE_WAKE = r"""
import "@FAKE@";
import { createInterior } from "@JS@/screens/building_view-interior.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const clone = (o) => JSON.parse(JSON.stringify(o));
const w = createInterior({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
let attached = false;
Object.defineProperty(w.el, "isConnected", { get: () => attached });
w.set(clone(NORTHWIND_WORLD));
for (let i = 0; i < 400; i++) tick(40);     // far past the bounded wait: the loops slept
const out = { sleptBefore: w.stage.stats().running };
attached = true;
for (let i = 0; i < 5; i++) tick(40);
out.stillAsleep = w.stage.stats().running;
const before = w.stage.stats().renders;
w.wake();
for (let i = 0; i < 10; i++) tick(40);
out.running = w.stage.stats().running;
out.renders = w.stage.stats().renders - before;
w.wake(); w.wake();
out.twice = w.stage.stats().running;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_host_attached_after_the_wait_is_woken_by_wake(tmp_path):
    from test_interface_screens import DEMO
    out = run_node(tmp_path, LATE_WAKE.replace("@DEMO@", DEMO.as_uri()))
    assert out["sleptBefore"] is False and out["stillAsleep"] is False, "after the bounded wait, nothing wakes the loops by itself"
    assert out["running"] is True and out["renders"] > 0, "wake() starts them again"
    assert out["twice"] is True


TRIP_BLIP = TRIPS + r"""
{
  const { owl, actors } = mk();
  const trips = createOwlTrips();
  trips.see([{ task: "1", to: "ada" }, { task: "2", to: "ada" }]);
  trips.see(undefined);   // the status failed
  trips.see([]);          // or came back empty
  trips.see([{ task: "1", to: "ada" }, { task: "2", to: "ada" }]);
  out.afterBlip = [trips.tick(actors, 0, false), owl.carrying];
  trips.see([{ task: "1", to: "ada" }, { task: "2", to: "ada" }, { task: "3", to: "ada" }]);
  out.real = [trips.tick(actors, 10, false), owl.carrying];
}
{
  const { owl, actors } = mk();
  const trips = createOwlTrips();
  trips.see(undefined);   // the first read failed
  trips.see([{ task: "1", to: "ada" }]);
  out.firstGood = [trips.tick(actors, 0, false), owl.carrying];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_failed_or_empty_read_is_unknown_not_no_tasks(tmp_path):
    out = run_node(tmp_path, TRIP_BLIP)
    assert out["afterBlip"] == [False, None], "the good read after a blip makes no false trip"
    assert out["real"] == [True, "envelope"], "a task that really is new still starts one"
    assert out["firstGood"] == [False, None], "the first good read after a failed first one only seeds the record"


FOCUS = r"""
import "@FAKE@";
import { createOwl } from "@JS@/blocks/world-owl.js";
const lost = [];
const owl = createOwl({ onFocusLost: () => lost.push("lost"), paint: () => {} });
const button = () => owl.el.children.find((c) => c.tagName === "BUTTON") || null;
owl.set({ frame: "raise", scale: 2 });
const wing = button();
wing.focus();
owl.set({ frame: "raise", scale: 2, decisions: 2 });
const out = { sameNode: button() === wing, focused: document.activeElement === wing, lostWhileKept: lost.length };
owl.set({ frame: "raise", scale: 3 });
out.sameAfterScale = button() === wing;
owl.set({ frame: "raise", scale: 3, pose: "walk", dir: "right" });
out.gone = button() === null;
out.lostAfterGone = lost.length;
owl.set({ frame: "idle", scale: 3 });
out.notTwice = lost.length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_wing_keeps_its_node_and_focus_and_hands_the_focus_on_when_it_goes(tmp_path):
    out = run_node(tmp_path, FOCUS)
    assert out["sameNode"] and out["focused"] and out["lostWhileKept"] == 0, "a model change that keeps the wing keeps its node and its focus"
    assert out["sameAfterScale"]
    assert out["gone"] and out["lostAfterGone"] == 1, "the wing goes while it holds the focus: the caller is told once"
    assert out["notTwice"] == 1


# ---- the owl at work, in the view

def _busy(state: str = "working", pending: list | None = None, handed: bool = False) -> dict:
    """The reads with the Reception `state`, the decisions `pending` (none by default) and, with `handed`, one task the Reception has just handed to an agent."""
    status = json.loads(json.dumps(STATUS))
    if handed:
        status["requests"].append({"id": 977, "flow": None, "state": "planned", "title": "New",
                                   "tasks": [{"id": 77, "key": "k", "title": "T", "agent": "clara", "skill": "x", "state": "planned"}]})
    return reads(status=status, pending={"pending": pending or []}, agentStates={"agents": [{"agent": "planning", "state": state}]})


AT_WORK = r"""
import "@FAKE@";
import { createInterior } from "@JS@/screens/building_view-interior.js";
import { paintOwl, paintOwlAtWork, WORK_BEATS } from "@JS@/office/carried.js";
import * as W from "@JS@/app/world.js";
let T = 0; let frames = []; const raf = (fn) => { frames.push(fn); return frames.length; };
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
let reduced = false;
// the interior gives its figures no painter: the pixels each canvas was given are caught at its context
const bufs = new Map();
globalThis.ImageData = class { constructor(data, w, h) { Object.assign(this, { data, width: w, height: h }); } };
const make = document.createElement.bind(document);
document.createElement = (tag) => {
  const node = make(tag);
  // every other call of a context does nothing (the light's layer draws too)
  if (tag === "canvas") node.getContext = () => new Proxy({ putImageData: (image) => bufs.set(node, image) }, { get: (ctx, key) => ctx[key] || (() => ({ addColorStop: () => {} })) });
  return node;
};
const w = createInterior({ layout: "desk", paint: () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) }),
  clock: { raf, caf: () => {}, now: () => T, reduced: () => reduced } });
const world = (r) => W.worldOf({ entry: E, reads: r });
const drawn = (r) => world(r).figures.find((f) => f.id === "planning").drawn;
const out = { idle: drawn(IDLE), work: drawn(WORK), raise: drawn(RAISE), plan: world(WORK).plan, origin: W.ORIGIN };
w.set(world(IDLE)); for (let i = 0; i < 5; i++) tick(33);
const owl = w.stage.actors.get("planning"); const perch = { ...owl.at };
const picture = () => bufs.get(owl.figure.el.children.find((c) => bufs.has(c)));
const is = (b) => Buffer.from(picture().data).equals(Buffer.from(b.data));
const types = () => Array.from({ length: WORK_BEATS }, (_, b) => paintOwlAtWork(b)).some(is);
const upright = (carrying = null) => is(paintOwl({ carrying }));
const settle = (n = 200) => { let ms = 0; for (let i = 0; i < n; i++) { tick(16); if (owl.walk) ms += 16; } return ms; };
w.set(world(WORK)); out.hopMs = settle(); out.seat = { ...owl.at }; out.pose = owl.pose; out.typesAtSeat = types();
for (let i = 0; i < 100; i++) tick(40); out.running = w.stage.stats().running;
let changes = 0, last = owl.frameShown; for (let i = 0; i < 120; i++) { tick(40); if (owl.frameShown !== last) { changes += 1; last = owl.frameShown; } } out.changes = changes;
out.foot = w.figurePoint("planning");

// a task handed out while it goes on working: it takes the envelope, stands beside the agent with no chair and no keyboard, and comes back to type
const errand = () => {
  const seen = { dwell: 0, dwellPicture: true, walkTyped: false };
  for (let i = 0; i < 4000; i++) {
    tick(16);
    const away = owl.at.x !== owl.castAt.x || owl.at.y !== owl.castAt.y;
    if (owl.walk && types()) seen.walkTyped = true;
    if (!owl.walk && away && owl.carrying === "envelope") { seen.dwell += 1; if (!upright("envelope")) seen.dwellPicture = false; }
  }
  return seen;
};
w.set(world(WORKNEW)); out.during = errand(); out.backAt = { ...owl.at }; out.typesAgain = types() && owl.carrying === null && !owl.onTrip;

// the work ends while it is away: the envelope still arrives, and the owl ends on the desk's top
w.set(world(IDLE)); settle(); w.set(world(WORK)); settle();
w.stage.actors.get("planning");
w.set(world(WORKNEW2)); for (let i = 0; i < 40; i++) tick(16);
out.leaves = owl.carrying; const dest = { ...owl.target }; let near = Infinity;
w.set(world(IDLENEW2)); out.keepsErrand = owl.carrying === "envelope" && owl.target.x === dest.x && owl.target.y === dest.y;
for (let i = 0; i < 4000; i++) { tick(16); near = Math.min(near, Math.hypot(owl.at.x - dest.x, owl.at.y - dest.y)); }
out.near = near; out.home = owl.at.x === perch.x && owl.at.y === perch.y && owl.carrying === null && upright();

// the work ends while it walks back: it goes on to the desk's top, and is not sent out again
w.set(world(WORKNEW2)); settle(); w.set(world(ONEMORE));
for (let i = 0; i < 2000 && !(owl.onTrip && owl.walk && owl.carrying === null); i++) tick(16);
out.returning = Boolean(owl.onTrip && owl.walk && owl.carrying === null); w.set(world(ONEMOREDONE));
out.turnedBack = owl.target.x === owl.castAt.x && owl.target.y === owl.castAt.y;
for (let i = 0; i < 4000; i++) tick(16);
out.returned = { at: { ...owl.at }, onTrip: owl.onTrip };

// on and off within a hop: it ends where the last read says, in that picture
for (let i = 0; i < 7; i++) { w.set(world(i % 2 ? IDLENEW2 : WORKNEW2)); tick(16); tick(16); }
settle(); out.quickOn = { at: { ...owl.at }, types: types() };
for (let i = 0; i < 6; i++) { w.set(world(i % 2 ? WORKNEW2 : IDLENEW2)); tick(16); tick(16); }
w.set(world(IDLENEW2)); settle(); out.quickOff = owl.at.x === perch.x && owl.at.y === perch.y && upright();

w.set(world(RAISE)); settle(); out.wing = owl.figure.el.children.some((c) => c.tagName === "BUTTON"); out.raisedAt = { ...owl.at };
reduced = true; w.set(world(WORK)); const s = w.stage.stats(); out.reduced = { at: { ...owl.at }, running: s.running, walk: owl.walk, still: is(paintOwlAtWork(0)) };
tick(500); tick(500); const n = w.stage.stats().repaints; for (let i = 0; i < 20; i++) tick(120); out.reducedStill = w.stage.stats().repaints === n;
out.perch = perch;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_working_owl_sits_types_and_keeps_its_errands(tmp_path):
    second = _busy(handed=True)
    second["status"]["requests"].append({"id": 978, "flow": None, "state": "planned", "title": "Next",
                                         "tasks": [{"id": 78, "key": "n", "title": "U", "agent": "clara", "skill": "x", "state": "planned"}]})
    ended = json.loads(json.dumps(second))
    ended["agentStates"] = {"agents": [{"agent": "planning", "state": "idle"}]}
    one_more = json.loads(json.dumps(second))   # holds the tasks already seen, so that what follows starts no trip of its own
    one_more["status"]["requests"].append({"id": 979, "flow": None, "state": "planned", "title": "Last",
                                           "tasks": [{"id": 79, "key": "m", "title": "V", "agent": "clara", "skill": "x", "state": "planned"}]})
    one_more_done = json.loads(json.dumps(one_more))
    one_more_done["agentStates"] = ended["agentStates"]
    consts = {"E": ENTRY, "IDLE": _busy("idle"), "WORK": _busy(), "RAISE": _busy(pending=PENDING["pending"]), "WORKNEW": _busy(handed=True),
              "WORKNEW2": second, "IDLENEW2": ended, "ONEMORE": one_more, "ONEMOREDONE": one_more_done}
    out = run_node(tmp_path, "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + AT_WORK)
    ox, oy, seat, desk = out["origin"]["x"], out["origin"]["y"], out["plan"]["receptionSeat"], out["plan"]["receptionDesk"]
    line = oy + out["plan"]["receptionLine"]
    assert out["idle"] == {"pose": "sit", "dir": "down", "at": {"x": ox + desk["x"] - 13, "y": oy + desk["y"] - 21}, "depth": line}
    assert out["work"] == {"pose": "type", "dir": "down", "at": {"x": ox + seat["x"] - 13, "y": oy + seat["y"] - 24}, "depth": line}
    assert out["raise"] == out["idle"], "a decision that waits keeps the raised wing, on the desk's top, even as it works"
    assert 0 < out["hopMs"] <= 400 and out["seat"] == out["work"]["at"] and out["pose"] == "type" and out["typesAtSeat"]
    assert out["running"] and 38 <= out["changes"] <= 41, "one frame each 120 ms, as the other agents"
    assert out["foot"] == {"x": ox + seat["x"], "y": oy + seat["y"]}
    assert out["during"]["dwell"] > 10 and out["during"]["dwellPicture"] and not out["during"]["walkTyped"], "away from its place it is the standing owl with the envelope"
    assert out["backAt"] == out["work"]["at"] and out["typesAgain"]
    assert out["leaves"] == "envelope" and out["keepsErrand"] and out["near"] < 1 and out["home"]
    assert out["returning"] and out["turnedBack"], "on its way back the owl heads for its new place"
    assert out["returned"] == {"at": out["perch"], "onTrip": False}
    assert out["quickOn"] == {"at": out["work"]["at"], "types": True} and out["quickOff"]
    assert out["wing"] and out["raisedAt"] == out["perch"]
    assert out["reduced"] == {"at": out["work"]["at"], "running": False, "walk": None, "still": True} and out["reducedStill"]


SEAT = r"""
import * as W from "@JS@/app/world.js";
import { renderFurniture } from "@JS@/office/art/furniture/index.js";
import { hash32 } from "@JS@/office/art/core/rng.js";
import { TILE } from "@JS@/office/building/constants.js";
const world = W.worldOf({ entry: E, reads: READS });
const owl = world.figures.find((f) => f.id === "planning");
const piece = world.plan.rooms.flatMap((r) => r.layout.furniture).find((p) => p.kind === "reception_desk");
const sheet = renderFurniture("reception_desk", undefined, 0, hash32(piece.id)).base;
const middle = (piece.tx + 1.5) * TILE, foot = (piece.ty + 1) * TILE;
// the counter's back edge: the first row of the desk's picture in a column that holds neither its monitor nor its plant, right of the middle
const column = sheet.ax + 4;
let row = 0; while (!sheet.buf.data[(row * sheet.buf.w + column) * 4 + 3]) row += 1;
console.log(JSON.stringify({ edge: foot - sheet.ay + row, top: owl.drawn.at.y - W.ORIGIN.y, seat: world.plan.receptionSeat, middle, foot }));
"""


@needs_node
def test_the_seat_puts_the_owls_row_18_on_the_counters_back_edge(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": _busy()}.items())
    out = run_node(tmp_path, consts + SEAT)
    assert out["top"] + 1 + 18 == out["edge"], "the box has a free row on top: canvas row 18 is box row 19"
    assert out["edge"] == out["foot"] - 27, "11 px over the tile the desk stands on"
    assert out["seat"] == {"x": out["middle"] + 6, "y": out["foot"] - 22}, "6 px right of the desk's middle, between the monitor and the plant"


ZOOM = r"""
import "@FAKE@";
import { createOwl } from "@JS@/blocks/world-owl.js";
import { paintOwlAtWork } from "@JS@/office/carried.js";
let shown = null, canvas = null;
const owl = createOwl({ paint: (node, buf) => { canvas = node; shown = buf; } });
const is = (b) => Buffer.from(shown.data).equals(Buffer.from(b.data));
owl.set({ frame: "type", scale: 2 }); for (let b = 1; b <= 3; b++) owl.setFrame(b % 4);
const out = { before: canvas.attrs.class }; const node = canvas;
owl.rescale(3); out.at = node.attrs.class; out.same = is(paintOwlAtWork(3));
owl.setFrame(0); out.next = [canvas === node, node.attrs.class, is(paintOwlAtWork(4))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_change_of_zoom_while_it_types_takes_the_new_size_at_once(tmp_path):
    out = run_node(tmp_path, ZOOM)
    assert out["before"] == "wb-blk-art is-x2" and out["at"] == "wb-blk-art is-x3", "at once, with no beat"
    assert out["same"] and out["next"] == [True, "wb-blk-art is-x3", True]

