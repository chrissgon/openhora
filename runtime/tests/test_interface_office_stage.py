"""Tests of the building's persistent scene (interface/js/office/loop.js, poses.js and stage.js, WP-2): the frame scheduler that runs only while asked, the
frame a pose shows after a time in it at the renderer's durations, the stage that keeps one figure per id and repaints only the frames that changed, reduced
motion, and that the three modules hold no timer, no clock and no DOM of their own. Offline: Node, a fake clock, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_stage.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"

CLOCK = """
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
"""

LOOP = CLOCK + r"""
import { createLoop, AMBIENT_FPS } from "@JS@/office/loop.js";
const out = {};
let draws = 0;
const loop = createLoop({ raf, caf, render: () => { draws += 1; } });
out.atRest = frames.length;
loop.requestRender(); out.afterRequest = frames.length; tick(16); out.drawnOnce = draws; out.rescheduled = frames.length;
loop.start("a", { ambient: true });
draws = 0;
for (let i = 0; i < 100; i++) tick(10);   // one second at 100 browser frames
out.ambientDraws = draws; out.fps = AMBIENT_FPS;
loop.stop("a"); tick(16); out.afterStop = frames.length;
const reducedLoop = createLoop({ raf, caf, render: () => { draws += 1; }, reduced: () => true });
draws = 0;
out.reducedStart = reducedLoop.start("a", { ambient: true }); tick(16); out.reducedDraws = draws; out.reducedRunning = reducedLoop.isRunning();
const hid = createLoop({ raf, caf, render: () => {} });
hid.start("x", { ambient: true }); let cancelled = 0;
const loop2 = createLoop({ raf, caf: () => { cancelled += 1; }, render: () => {} });
loop2.start("x"); loop2.setHidden(true); out.cancelled = cancelled; out.hiddenStats = loop2.stats().hidden;
loop2.dispose(); const before = frames.length; loop2.requestRender(); out.disposedSchedules = frames.length - before;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_loop_runs_only_while_asked(tmp_path):
    out = run_node(tmp_path, LOOP)
    assert out["atRest"] == 0, "no frame is scheduled at rest"
    assert out["afterRequest"] == 1 and out["drawnOnce"] == 1 and out["rescheduled"] == 0, "a requested render draws once and stops"
    assert 25 <= out["ambientDraws"] <= 31 and out["fps"] == 30, "an ambient animation is held to 30 frames a second"
    assert out["afterStop"] == 0, "a stopped animation leaves nothing scheduled"
    assert out["reducedStart"] is False and out["reducedDraws"] == 1 and out["reducedRunning"] is False, "under reduced motion an ambient animation never starts"
    assert out["cancelled"] >= 1 and out["hiddenStats"] is True, "a hidden page cancels its frame"
    assert out["disposedSchedules"] == 0, "a disposed loop schedules nothing"


FRAMES = r"""
import { frameAt, phaseOf, ANIMATED } from "@JS@/office/poses.js";
const names = ["ada", "bruno", "clara", "", "a-very-long-agent-name"];
console.log(JSON.stringify({
  type0: frameAt("type", 0, false), type1: frameAt("type", 120, false), type4: frameAt("type", 480, false),
  hand: frameAt("raise_hand", 320, false), reduced: frameAt("type", 999, true), sleep: frameAt("sleep", 5000, false),
  phase: names.map((n) => [phaseOf(n), phaseOf(n)]), animated: [...ANIMATED],
}));
"""


@needs_node
def test_frame_at_follows_the_renderers_durations(tmp_path):
    out = run_node(tmp_path, FRAMES)
    assert (out["type0"], out["type1"], out["type4"]) == (0, 1, 0), "typing has 4 frames of 120 ms"
    assert out["hand"] == 1 and out["reduced"] == 0 and out["sleep"] == 1   # sleep runs its 2 frames of 1,000 ms: at 5,000 ms it shows frame 1
    assert all(a == b and 0 <= a < 1000 for a, b in out["phase"]), "a phase is stable and under a second"
    assert {"type", "raise_hand", "wait", "stand", "sit", "sleep"} <= set(out["animated"])


STAGE = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const out = {};
const log = { made: [], set: {}, frame: {}, placed: [] };
const makeFigure = (cast) => {
  log.made.push(cast.id);
  const el = { id: cast.id };
  return { el, set: (m) => { log.set[cast.id] = (log.set[cast.id] || 0) + 1; }, setFrame: (f) => { (log.frame[cast.id] = log.frame[cast.id] || []).push(f); } };
};
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: (el, p) => log.placed.push([el.id, p.x, p.y]), view: { scale: 2, origin: { x: 10, y: 20 } } });
const cast = (id, pose, x = 1, y = 1) => ({ id, kind: "agent", model: { id, pose }, pose, at: { x, y } });
const els1 = stage.sync([cast("ada", "type"), cast("bruno", "sit")]);
const els2 = stage.sync([cast("ada", "type"), cast("bruno", "sit")]);
out.made = log.made.slice(); out.set = { ...log.set }; out.sameEls = els1[0] === els2[0] && els1[1] === els2[1];
out.placedNew = log.placed.slice();
out.running = stage.stats().running;
for (let i = 0; i < 62; i++) tick(16);
const ada = log.frame.ada || [];
out.adaFrames = ada.length; out.adaRepeat = ada.some((f, i) => i > 0 && f === ada[i - 1]);
out.adaMax = Math.max(...ada, 0);
out.repaints = stage.stats().repaints;
const els3 = stage.sync([cast("ada", "type"), cast("clara", "stand")]);
out.afterDrop = [...stage.actors.keys()]; out.made2 = log.made.slice();
out.placedAgain = log.placed.length;
stage.sync([cast("ada", "type", 5, 6), cast("clara", "stand")]);
out.moved = log.placed.slice(-1)[0];
stage.setView({ scale: 3, origin: { x: 0, y: 0 } });
out.view = log.placed.slice(-2).find((p) => p[0] === "ada");
stage.dispose(); out.disposed = stage.actors.size;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_stage_keeps_one_figure_per_id_and_repaints_only_changed_frames(tmp_path):
    out = run_node(tmp_path, STAGE)
    assert out["made"] == ["ada", "bruno"] and out["set"] == {"ada": 1, "bruno": 1}, "one figure and one set per id"
    assert out["sameEls"], "the same elements come back at each sync"
    assert out["placedNew"] == [["ada", 12, 22], ["bruno", 12, 22]], "a new actor is placed at once, in css pixels through the view"
    assert out["running"] is True
    # one second of 16 ms frames: ada types 4 frames of 120 ms, so about 8 changes a second; no repeated frame
    assert 7 <= out["adaFrames"] <= 9 and not out["adaRepeat"] and out["adaMax"] <= 3
    assert out["repaints"] >= out["adaFrames"]
    assert out["afterDrop"] == ["ada", "clara"] and out["made2"] == ["ada", "bruno", "clara"], "a figure leaves with its agent, a new one is made once"
    assert out["moved"] == ["ada", 20, 32] and out["view"] == ["ada", 15, 18], "a moved actor is placed again; a new view places every actor again"
    assert out["disposed"] == 0

EMOTE = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const out = {};
const models = [];
const layouts = [];
const makeFigure = (cast) => ({ el: { id: cast.id }, set: (m) => models.push(m), setFrame: () => {} });
const mover = (a) => {
  if (a.at.x < a.target.x) { a.at = { x: Math.min(a.target.x, a.at.x + 1), y: a.at.y }; return a.at.x < a.target.x; }
  return false;
};
const make = (reduced) => createStage({ raf, caf, now: () => T, reduced: () => reduced, makeFigure, place: () => {}, mover, view: { scale: 2, origin: { x: 0.4, y: 0.6 } },
  layout: (actors) => layouts.push([...actors.keys()]) });
const cast = (id, x = 3) => ({ id, kind: "agent", model: { id }, pose: "stand", at: { x, y: 5.4 } });
const stage = make(false);
stage.sync([cast("ada")]);
const actor = stage.actors.get("ada");
out.fresh = [actor.emote, actor.emoteShown, "emote" in models[0]];
out.afterSync = layouts.length;
layouts.length = 0;
// a frame in which nothing moved, was placed or redrew: no layout
tick(40); tick(40);
out.quiet = layouts.length;
// the emote redraws the figure with it
actor.emote = "\u{1F602}";
tick(40);
out.emote = [models.length, models[models.length - 1].emote, actor.emoteShown];
const afterEmote = layouts.length;
out.afterEmote = afterEmote;
// a frame in which a figure moved: one layout
layouts.length = 0;
stage.sync([cast("ada", 7)]);
const base = layouts.length;
let spent = 0;
while (actor.at.x < 7 && spent < 40) { tick(40); spent += 1; }
out.moved = [layouts.length - base >= 1, actor.at.x];
layouts.length = 0;
tick(40);
out.afterMove = layouts.length;
// the view changed: the next frame lays out
stage.setView({ scale: 3, origin: { x: 0, y: 0 } });
layouts.length = 0;
tick(40);
out.view = layouts.length;
// relayout runs at once, with no frame, also under reduced motion
layouts.length = 0;
stage.relayout();
out.relayout = layouts.length;
const still = make(true);
still.sync([cast("bea")]);
layouts.length = 0;
still.relayout();
out.reduced = layouts.length;
const css = stage.cssOf(actor);
out.css = [css.x, css.y];
stage.dispose();
layouts.length = 0;
stage.relayout();
out.disposed = layouts.length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_stage_carries_the_emote_and_calls_the_layout(tmp_path):
    out = run_node(tmp_path, EMOTE)
    assert out["fresh"] == [None, None, False], "a new actor has no emote and the model its figure is set with has no emote key"
    assert out["afterSync"] == 1, "a read of the view that placed a figure lays the heads out once"
    assert out["quiet"] == 0, "a frame in which nothing moved, was placed or redrew calls no layout"
    assert out["emote"] == [2, "\U0001F602", "\U0001F602"], "setting the emote redraws the figure with it"
    assert out["afterEmote"] == 1, "and lays the heads out once"
    assert out["moved"] == [True, 7]
    assert out["afterMove"] == 0, "the frame after the move calls none"
    assert out["view"] == 1, "a changed view lays the heads out in its next frame"
    assert out["relayout"] == 1 and out["reduced"] == 1, "relayout() runs the layout at once, with no frame, also under reduced motion"
    assert out["css"] == [21, 16], "cssOf is the point given to place, rounded: 7 and 5.4 at scale 3"
    assert out["disposed"] == 0, "a disposed stage lays out nothing"


POINTS = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const sets = {};
const makeFigure = (cast) => ({ el: { id: cast.id }, set: () => { sets[cast.id] = (sets[cast.id] || 0) + 1; }, setFrame: () => {} });
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: () => {}, view: { scale: 1, origin: { x: 0, y: 0 } } });
const world = { id: "ada", kind: "agent", model: { id: "ada", state: "a" }, pose: "stand", at: { x: 3, y: 4 } };
stage.sync([world]);
const actor = stage.actors.get("ada");
const out = { distinct: actor.at !== actor.target && actor.at !== world.at && actor.target !== world.at };
actor.at.x += 10;
out.targetKept = actor.target.x === 3; out.callerKept = world.at.x === 3;
const next = { ...world, at: { x: 7, y: 8 } };
stage.sync([next]);
out.afterMove = [actor.at.x, actor.at.y, actor.at !== actor.target, actor.target !== next.at, actor.at !== next.at];
stage.sync([next]);
out.setsSame = sets.ada;
stage.sync([{ ...next, model: { id: "ada", state: "b" } }]);
out.setsChanged = sets.ada;
stage.sync([{ ...next, model: { id: "ada", state: "b", costume: "santa" } }]);
out.setsCostume = sets.ada;
stage.sync([{ ...next, model: { id: "ada", state: "b", costume: "santa" } }]);
out.setsCostumeSame = sets.ada;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_stage_copies_the_points_it_is_given_and_sets_a_figure_again_when_its_model_changes(tmp_path):
    out = run_node(tmp_path, POINTS)
    assert out["distinct"], "at, target and the caller's point are three objects"
    assert out["targetKept"] and out["callerKept"], "moving `at` in place leaves the target and the world model unchanged"
    assert out["afterMove"] == [7, 8, True, True, True], "after a move the points are still copies"
    assert out["setsSame"] == 1 and out["setsChanged"] == 2, "an unchanged model is not set again, a changed one is"
    assert out["setsCostume"] == 3 and out["setsCostumeSame"] == 3, "a figure is drawn again when only its costume changes, and not again when it does not"


REDUCED = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const got = [];
const makeFigure = (cast) => ({ el: {}, set: () => {}, setFrame: (f) => got.push(f) });
const stage = createStage({ raf, caf, now: () => T, reduced: () => true, makeFigure, place: () => {}, view: { scale: 2, origin: { x: 0, y: 0 } } });
stage.sync([{ id: "ada", kind: "agent", model: {}, pose: "type", at: { x: 0, y: 0 } }]);
for (let i = 0; i < 60; i++) tick(16);
console.log(JSON.stringify({ scheduled: frames.length, got, running: stage.stats().running }));
"""


@needs_node
def test_reduced_motion_stands_every_figure_still_and_never_starts_the_loop(tmp_path):
    out = run_node(tmp_path, REDUCED)
    assert out == {"scheduled": 0, "got": [], "running": False}


def test_the_stage_has_no_timer_and_no_dom():
    banned = ["setInterval", "setTimeout", "Date.now", "new Date(", "document", "window", "requestAnimationFrame"]
    for name in ("stage.js", "loop.js", "poses.js", "camera.js", "viewport.js", "camera-control.js"):
        text = strip_js((OFFICE / name).read_text(encoding="utf-8"))
        for word in banned:
            assert word not in text, f"{name} holds {word}"
        assert (OFFICE / name).read_text(encoding="utf-8").startswith("// @ts-check")


@needs_node
def test_the_stage_hands_place_a_sort_line_only_while_the_figure_stands_where_the_cast_put_it(tmp_path):
    out = run_node(tmp_path, CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const out = {}; const placed = [];
const makeFigure = (cast) => ({ el: { id: cast.id }, set: () => {}, setFrame: () => {} });
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: (el, p, depth) => placed.push([el.id, depth]), view: { scale: 2, origin: { x: 0, y: 0 } } });
const cast = (id, extra = {}) => ({ id, kind: "agent", model: { id }, pose: "sit", at: { x: 4, y: 4 }, ...extra });
stage.sync([cast("seated", { depth: 120.25 }), cast("walker")]);
out.first = placed.slice();
// a figure that was moved off its cast point (walking) is sorted by where its feet are: no line is given
stage.actors.get("seated").at = { x: 9, y: 9 };
stage.setView({ scale: 2, origin: { x: 0, y: 0 } });
out.moved = placed.filter((p) => p[0] === "seated").slice(-1)[0];
console.log(JSON.stringify(out));
""")
    assert out["first"] == [["seated", 120.25], ["walker", None]], "the seat's line, and none for a figure with no line"
    assert out["moved"] == ["seated", None], "a figure off its seat is sorted by its feet"


IDLE_FIELDS = CLOCK + r"""
import { createStage } from "@JS@/office/stage.js";
const sets = [], frames2 = [], placed = [];
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure: (c) => ({ el: { id: c.id }, set: (m) => sets.push(m), setFrame: (f) => frames2.push(f) }),
  place: (el, p, d) => placed.push([p.x, p.y, d]), view: { scale: 1, origin: { x: 0, y: 0 } },
  mover: (actor) => Boolean(actor.walk) } );
const cast = [{ id: "ada", kind: "agent", model: {}, pose: "stand", at: { x: 1, y: 1 }, wander: true, room: "design", depth: 100 }];
stage.sync(cast);
const a = stage.actors.get("ada");
const out = { room: a.room, fields: [a.act, a.carry, a.say, a.run, a.spotDepth], placedFirst: placed.at(-1)[2] };
const last = () => sets.at(-1);
a.say = "Hello!"; a.carry = "coffee"; a.act = { pose: "drink", dir: "up", held: "coffee" };
const nFrames = frames2.length;
stage.sync(cast);
out.shown = [last().pose, last().say, last().held];
for (let i = 0; i < 40; i++) tick(40);
out.drinkFrame = frames2.length > nFrames;
a.say = null; a.act = null;
a.walk = "up";                       // walking with the cup in hand
stage.sync(cast);
out.walk = [last().pose, last().held];
a.run = true;
stage.sync(cast);
out.run = [last().pose, last().held];
a.run = false; a.walk = null; a.carry = "none";
stage.sync(cast);
out.cleared = [last().pose !== "drink" && last().pose !== "walk" && last().pose !== "run", last().say ?? null, last().held ?? null];
const n = placed.length;
a.spotDepth = 500;                   // the director gave the figure a spot's sort line while it stands at rest
stage.sync(cast);
out.replaced = [placed.length > n, placed.at(-1)[2]];
a.spotDepth = null;
stage.sync(cast);
out.back = placed.at(-1)[2];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_figure_carries_the_idle_lifes_fields_and_is_drawn_with_them(tmp_path):
    o = run_node(tmp_path, IDLE_FIELDS)
    assert o["room"] == "design" and o["fields"] == [None, "none", None, False, None]
    assert o["shown"] == ["drink", "Hello!", "coffee"], "the act's pose, the line and what it holds are drawn"
    assert o["drinkFrame"] is True, "a drink frame is painted"
    assert o["walk"] == ["walk", "coffee"], "walking with a cup in hand holds it"
    assert o["run"][0] == "run", "a figure that runs is drawn running"
    assert o["cleared"] == [True, None, None]
    assert o["replaced"] == [True, 500], "a change of the spot's sort line at rest places the figure again with the new line"
    assert o["back"] == 100, "and with the cast's own line once it is gone"
