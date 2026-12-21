"""Tests of the agents' hand-overs (WP-4): the renderer's envelope (interface/js/office/art/character/render.js), the trip engine (interface/js/office/trips.js) that
the owl's trips and the hand-overs share, the hand-overs from the feed's message lines (interface/js/office/handovers.js), the stage's pose for a sender, the
bubble word, the world's hand-overs and the Reception's front, the read the building holds and the building view. Offline: Node, the blocks' fake document and a
fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_handover.py
"""
from __future__ import annotations

import json
import re

import standin_tree as st
from test_interface_app_world import ENTRY, reads
from test_interface_blocks import needs_node, run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"

# ---- 1. the renderer's envelope

ENVELOPE_ART = r"""
import { renderCharacter } from "@JS@/office/art/character/render.js";
import { lookFor } from "@JS@/office/look.js";
import { ENVELOPE_ROWS } from "@JS@/office/carried.js";
const look = lookFor("ada");
const INK = [0x2b, 0x2f, 0x3a, 255], PAPER = [0xf8, 0xf6, 0xf0, 255];
const request = (held) => ({ appearance: look, dir: "down", pose: "stand", frame: 0, held });
const px = (b, x, y) => Array.from(b.data.slice((y * b.w + x) * 4, (y * b.w + x) * 4 + 4));
const is = (p, c) => p[0] === c[0] && p[1] === c[1] && p[2] === c[2] && p[3] === c[3];
const rowIs = (b, x, y, word) => [...word].every((ch, i) => is(px(b, x + i, y), ch === "a" ? INK : PAPER));
// the window: the top two rows whole, and the bottom row's middle three, 4 rows below the top (the hands cover the sides of rows 2 and 3)
const find = (b) => {
  const found = [];
  for (let y = 0; y + 4 < b.h; y++) for (let x = 0; x + 7 <= b.w; x++) {
    if (rowIs(b, x, y, ENVELOPE_ROWS[0]) && rowIs(b, x, y + 1, ENVELOPE_ROWS[1]) && rowIs(b, x + 2, y + 4, "aaa")) found.push([x, y]);
  }
  return found;
};
const has = (b, c) => { for (let i = 0; i < b.data.length; i += 4) if (b.data[i] === c[0] && b.data[i + 1] === c[1] && b.data[i + 2] === c[2] && b.data[i + 3] === 255) return true; return false; };
const env = renderCharacter(request("envelope")).buf;
const none = renderCharacter(request("none")).buf;
const box = renderCharacter(request("box")).buf;
const at = find(env)[0];
console.log(JSON.stringify({ found: find(env).length, at, noneFound: find(none).length, hasBox: has(box, [0xc9, 0x9a, 0x5e]), envHasBox: has(env, [0xc9, 0x9a, 0x5e]), rows: [...ENVELOPE_ROWS] }));
"""


@needs_node
def test_the_renderer_draws_the_envelope_in_both_hands_and_keeps_its_rows(tmp_path):
    out = run_node(tmp_path, ENVELOPE_ART)
    assert out["found"] == 1 and out["at"], "the envelope's top rows and its bottom row's middle are in the buffer, once"
    assert out["noneFound"] == 0, "the same request holding nothing has no such window"
    assert out["hasBox"] is True and out["envHasBox"] is False, "the box is the renderer's, its tan paper is not in the envelope request"
    source = (OFFICE / "art" / "character" / "render.js").read_text(encoding="utf-8")
    found = re.search(r"const ENVELOPE = \[([^\]]*)\];", source)
    assert found, "the renderer holds ENVELOPE"
    assert re.findall(r"'([^']*)'", found.group(1)) == out["rows"], "the owl's envelope rows (office/carried.js) and the renderer's are the same"
    assert "'envelope'" in source and re.search(r"TWO_HANDED = new Set\(\[[^\]]*'envelope'", source)


# ---- 2. the engine

ENGINE = r"""
import { createTrips } from "@JS@/office/trips.js";
const actor = (id, at, target = at, extra = {}) => ({ id, kind: "agent", at: { ...at }, target: { ...target }, castAt: { ...target }, walk: null, carrying: null, face: null,
  onTrip: false, reach: null, cast: {}, ...extra });
const arrive = (a) => { a.at = { ...a.target }; a.walk = null; };
const map = (...list) => new Map(list.map((a) => [a.id, a]));
const make = (extra = {}) => createTrips({ kind: "agent", dwellMs: 100, queueCap: 2, maxRunning: 2, waitingCap: 3, ttlMs: 1000, faces: true, anchorOf: () => ({ x: 0, y: 0 }),
  destOf: (_w, _r, place) => ({ x: place.x + 20, y: place.y }), ...extra });
const offer = (to, key) => ({ key, to, carrying: "envelope" });
const out = {};
"""

ENGINE_RUN = ENGINE + r"""
{
  // rest first
  const t = make();
  const ada = actor("ada", { x: 0, y: 0 }, { x: 50, y: 0 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  t.offer("ada", offer("clara", "1"));
  out.moving = [t.tick(actors, 0, false), ada.carrying, ada.onTrip];
  arrive(ada);
  out.rested = [t.tick(actors, 10, false), ada.carrying, ada.onTrip, ada.target];
}
{
  // caps
  const t = make();
  out.caps = [t.offer("ada", offer("clara", "1")), t.offer("ada", offer("clara", "2")), t.offer("ada", offer("clara", "3")), t.offer("ada", offer("clara", "1")),
    t.offer("bruno", offer("clara", "4")), t.offer("dora", offer("clara", "5"))];
  out.counts = t.counts();
}
{
  // three at rest, two places, the count live
  const t = make();
  const a = actor("a", { x: 0, y: 0 }), b = actor("b", { x: 0, y: 40 }), c = actor("c", { x: 0, y: 80 }), r = actor("r", { x: 300, y: 40 });
  const actors = map(a, b, c, r);
  t.offer("a", offer("r", "1")); t.offer("b", offer("r", "2")); t.offer("c", offer("r", "3"));
  out.together = [t.tick(actors, 0, false), t.counts(), c.onTrip];
  out.later = [t.tick(actors, 10, false), t.counts(), c.onTrip];
}
{
  // an offer ages only while its sender is free to start: busy 20 s, it still starts once the sender is free
  const t = make();
  const ada = actor("ada", { x: 0, y: 0 }, { x: 50, y: 0 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  t.offer("ada", offer("clara", "1"));
  t.tick(actors, 0, false);
  t.tick(actors, 20000, false);
  out.busyKept = t.counts().waiting;
  arrive(ada);
  out.busyStarts = [t.tick(actors, 20001, false), ada.carrying, t.counts()];
}
{
  // free but blocked by the walking cap, it expires after the window
  const t = make();
  const w1 = actor("w1", { x: 0, y: 0 }), w2 = actor("w2", { x: 0, y: 40 }), w3 = actor("w3", { x: 0, y: 80 });
  const r = actor("r", { x: 300, y: 40 });
  const actors = map(w1, w2, w3, r);
  t.offer("w1", offer("r", "1")); t.offer("w2", offer("r", "2")); t.offer("w3", offer("r", "3"));
  t.tick(actors, 0, false);
  out.blockedBefore = t.counts();
  t.tick(actors, 500, false);
  out.blockedMid = t.counts().waiting;
  t.tick(actors, 1001, false);
  out.blockedAfter = t.counts();
}
{
  // a receiver that is not drawn
  const t = make();
  const ada = actor("ada", { x: 0, y: 0 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  t.offer("ada", offer("ghost", "1")); t.offer("ada", offer("clara", "2"));
  out.ghost = [t.tick(actors, 0, false), ada.target, ada.carrying, t.counts()];
}
{
  // a walker that leaves
  const t = make();
  const ada = actor("ada", { x: 0, y: 0 }, { x: 50, y: 0 }), clara = actor("clara", { x: 300, y: 40 });
  t.offer("ada", offer("clara", "1"));
  out.queued = t.counts().waiting;
  t.tick(map(clara), 0, false);
  out.left = t.counts();
  t.tick(map(ada, clara), 1, false);
  out.stays = t.counts();
}
{
  // review M1: the receiver of a running trip waits; then it walks to where the first walker will be, not to where it stands
  const t = make({ maxRunning: 4 });
  const ada = actor("ada", { x: 100, y: 100 }), bruno = actor("bruno", { x: 300, y: 40 });
  const actors = map(ada, bruno);
  t.offer("ada", offer("bruno", "1"));
  t.tick(actors, 0, false);
  t.offer("bruno", offer("ada", "2"));
  const log = [];
  log.push(["out", t.tick(actors, 1, false), bruno.onTrip]);
  arrive(ada);
  log.push(["dwell starts", t.tick(actors, 2, false), bruno.onTrip]);
  log.push(["dwelling", t.tick(actors, 50, false), bruno.onTrip]);
  log.push(["dwell ends", t.tick(actors, 102, false), bruno.onTrip, ada.carrying, ada.target]);
  ada.target = { x: 1, y: 2 };            // wherever the first walker is heading, the second goes to its place
  log.push(["second", t.tick(actors, 103, false), bruno.onTrip, bruno.target]);
  out.m1 = log;
  out.adaTargetWas = ada.castAt;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_engine_waits_for_rest_caps_its_queues_and_drops_a_stale_offer(tmp_path):
    o = run_node(tmp_path, ENGINE_RUN)
    assert o["moving"] == [False, None, False], "a walker still walking to its place starts nothing"
    assert o["rested"][0] is True and o["rested"][1:3] == ["envelope", True] and o["rested"][3] == {"x": 320, "y": 40}, "and starts on the tick after it arrives"
    assert o["caps"] == [True, True, False, False, True, False], "a third offer to one walker, a repeat of a key and a fourth offer in all are refused"
    assert o["counts"] == {"running": 0, "waiting": 3}
    assert o["together"][0] is True and o["together"][1] == {"running": 2, "waiting": 1} and o["together"][2] is False, "two places, two trips in the one tick: the count is live"
    assert o["later"][1] == {"running": 2, "waiting": 1} and o["later"][2] is False, "the third does not start while two run"
    assert o["busyKept"] == 1 and o["busyStarts"][0] is True and o["busyStarts"][1] == "envelope", "a sender busy for 20 s (window 1 s) still starts once it is free"
    assert o["blockedBefore"] == {"running": 2, "waiting": 1} and o["blockedMid"] == 1 and o["blockedAfter"] == {"running": 2, "waiting": 0}, \
        "a free sender blocked by the walking cap for more than the window loses the offer"
    assert o["ghost"][0] is True and o["ghost"][1] == {"x": 320, "y": 40} and o["ghost"][2] == "envelope", "an offer whose receiver is not drawn is dropped, and the next one starts"
    assert o["queued"] == 1 and o["left"] == {"running": 0, "waiting": 0}, "a walker that leaves the actors loses its queue"
    assert o["stays"] == {"running": 0, "waiting": 0}
    log = {row[0]: row for row in o["m1"]}
    assert log["out"][1:] == [False, False] and log["dwell starts"][1:] == [False, False] and log["dwelling"][1:] == [False, False], "the receiver of a running trip waits for it"
    assert log["dwell ends"][1] is True and log["dwell ends"][2] is False, "the trip's dwell ends first"
    assert log["second"][1] is True and log["second"][2] is True
    assert log["second"][3] == {"x": o["adaTargetWas"]["x"] + 20, "y": o["adaTargetWas"]["y"]}, "beside the first walker's own place, not its target"


# ---- 3. one hand-over

HANDOVER = r"""
import { createHandovers, BESIDE_AGENT } from "@JS@/office/handovers.js";
import { DWELL_MS } from "@JS@/office/owl-trips.js";
const anchorOf = () => ({ x: 12, y: 31 });
const actor = (id, at, target = at, extra = {}) => ({ id, kind: "agent", at: { ...at }, target: { ...target }, castAt: { ...target }, walk: null, carrying: null, face: null,
  onTrip: false, reach: null, cast: {}, ...extra });
const arrive = (a) => { a.at = { ...a.target }; a.walk = null; };
const map = (...list) => new Map(list.map((a) => [a.id, a]));
const out = { beside: BESIDE_AGENT, dwell: DWELL_MS };
"""

HANDOVER_ONE = HANDOVER + r"""
{
  const h = createHandovers({ anchorOf });
  const ada = actor("ada", { x: 100, y: 100 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  h.see([]);
  h.see([{ id: 5, from: "ada", to: "clara", carrying: "envelope" }]);
  out.start = [h.tick(actors, 0, false), ada.target, ada.carrying, ada.onTrip, ada.face, clara.target];
  arrive(ada);
  out.arrived = [h.tick(actors, 10, false), ada.face, ada.carrying];
  out.early = [h.tick(actors, 10 + DWELL_MS - 1, false), ada.carrying, ada.face];
  out.leaves = [h.tick(actors, 10 + DWELL_MS, false), ada.carrying, ada.face, ada.target];
  arrive(ada);
  out.home = [h.tick(actors, 2000, false), ada.onTrip, ada.target];
  out.after = [h.tick(actors, 2010, false), h.counts()];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_sender_walks_beside_the_receiver_faces_it_with_the_item_and_walks_back(tmp_path):
    o = run_node(tmp_path, HANDOVER_ONE)
    assert o["beside"] == {"x": 20, "y": 0}
    assert o["start"] == [True, {"x": 320, "y": 40}, "envelope", True, "left", {"x": 300, "y": 40}], "beside the receiver, the item in hand, facing it, the receiver not moved"
    assert o["arrived"] == [False, "left", "envelope"], "on arrival it stands facing the receiver, still holding the item"
    assert o["early"] == [False, "envelope", "left"]
    assert o["leaves"] == [True, None, None, {"x": 100, "y": 100}], "after the dwell the item goes and it walks back to its own place"
    assert o["home"] == [False, False, {"x": 100, "y": 100}], "back home it is off the trip"
    assert o["after"] == [False, {"running": 0, "waiting": 0}], "and the next tick changes nothing"


# ---- 4. old messages never replay

HANDOVER_SEEN = HANDOVER + r"""
const msg = (id, from = "ada", to = "clara", carrying = "envelope") => ({ id, from, to, carrying });
{
  const h = createHandovers({ anchorOf });
  h.see([msg(1, "a"), msg(2, "b"), msg(3, "c")]);
  out.first = h.counts().waiting;
  h.see([msg(1, "a"), msg(2, "b"), msg(3, "c"), msg(4, "d")]);
  out.second = h.counts().waiting;
  h.see([msg(1, "a"), msg(2, "b"), msg(3, "c"), msg(4, "d")]);
  out.same = h.counts().waiting;
  h.see([msg(2, "b")]);
  out.below = h.counts().waiting;
}
{
  const h = createHandovers({ anchorOf });
  h.see([msg(1, "a"), msg(2, "b"), msg(3, "c"), msg(4, "d")]);
  h.see(undefined);
  h.see([msg(1, "a"), msg(2, "b"), msg(3, "c"), msg(4, "d")]);
  out.afterMissing = h.counts().waiting;
}
{
  const h = createHandovers({ anchorOf });
  h.see(undefined);
  h.see([msg(1, "a")]);
  out.firstGood = h.counts().waiting;
  h.see([msg(1, "a"), msg(2, "b")]);
  out.thenNew = h.counts().waiting;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_first_read_only_records_and_each_new_message_walks_once(tmp_path):
    o = run_node(tmp_path, HANDOVER_SEEN)
    assert o["first"] == 0, "the page's first read shows the state: no old message walks"
    assert o["second"] == 1, "a message above the highest seen is new"
    assert o["same"] == 1 and o["below"] == 1, "the same list again, and an id below the highest, offer nothing"
    assert o["afterMissing"] == 0, "a missing read leaves the record alone"
    assert o["firstGood"] == 0 and o["thenNew"] == 1, "a failed first read does not count as the first one"


# ---- 5. one walk per sender

HANDOVER_SENDERS = HANDOVER + r"""
const msg = (id, from, to, carrying = "envelope") => ({ id, from, to, carrying });
const world = () => {
  const ada = actor("ada", { x: 100, y: 100 }), bruno = actor("bruno", { x: 100, y: 160 }), clara = actor("clara", { x: 300, y: 40 }), dora = actor("dora", { x: 300, y: 200 });
  return { ada, bruno, clara, dora, actors: map(ada, bruno, clara, dora) };
};
{
  const { ada, actors } = world();
  const h = createHandovers({ anchorOf });
  h.see([]);
  h.see([msg(10, "ada", "bruno"), msg(11, "ada", "clara")]);
  out.queued = h.counts().waiting;
  h.tick(actors, 0, false);
  out.one = [h.counts(), ada.target];
}
{
  const { ada, bruno, actors } = world();
  const h = createHandovers({ anchorOf });
  h.see([]);
  h.see([msg(20, "ada", "clara"), msg(21, "bruno", "dora", "box")]);
  h.tick(actors, 0, false);
  out.two = [h.counts(), ada.target, ada.carrying, bruno.target, bruno.carrying];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_each_sender_walks_once_per_read_to_its_newest_receiver(tmp_path):
    o = run_node(tmp_path, HANDOVER_SENDERS)
    assert o["queued"] == 1, "of one sender's new messages of a read, the newest (EDGE-26)"
    assert o["one"] == [{"running": 1, "waiting": 0}, {"x": 320, "y": 40}], "the trip is to clara, the receiver of the highest id"
    assert o["two"][0] == {"running": 2, "waiting": 0}, "two senders walk at once"
    assert o["two"][1:] == [{"x": 320, "y": 40}, "envelope", {"x": 320, "y": 200}, "box"], "a delivery carries a box"


# ---- 6. the Reception

HANDOVER_RECEPTION = HANDOVER + r"""
{
  const h = createHandovers({ anchorOf });
  const ada = actor("ada", { x: 100, y: 100 });
  const owl = actor("planning", { x: 476, y: 300 }, { x: 476, y: 300 }, { kind: "owl", reach: { x: 476, y: 332 } });
  const actors = map(ada, owl);
  h.see([]);
  h.see([{ id: 3, from: "ada", to: "planning", carrying: "envelope" }]);
  h.tick(actors, 0, false);
  out.target = ada.target;
  out.face = ada.face;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_message_to_the_reception_is_walked_to_the_desks_front(tmp_path):
    o = run_node(tmp_path, HANDOVER_RECEPTION)
    assert o["target"] == {"x": 476, "y": 332}, "the receiver's `reach`, not beside the perched owl"
    assert o["face"] == "up"


# ---- 7. reduced motion, a figure not drawn

HANDOVER_NONE = HANDOVER + r"""
const msg = (id, from, to) => ({ id, from, to, carrying: "envelope" });
{
  const h = createHandovers({ anchorOf });
  const ada = actor("ada", { x: 100, y: 100 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  h.see([]);
  h.see([msg(1, "ada", "clara")]);
  out.reducedStart = [h.tick(actors, 0, true), ada.carrying, ada.onTrip, h.counts()];
  out.afterReduced = [h.tick(actors, 10, false), ada.carrying];
  h.see([msg(1, "ada", "clara"), msg(2, "ada", "clara")]);
  h.tick(actors, 20, false);
  out.running = [ada.carrying, ada.onTrip];
  out.ends = [h.tick(actors, 30, true), ada.carrying, ada.onTrip, ada.face, ada.target];
}
{
  const h = createHandovers({ anchorOf });
  const clara = actor("clara", { x: 300, y: 40 });
  h.see([]);
  h.see([msg(1, "ada", "clara")]);
  out.noSender = [h.tick(map(clara), 0, false), h.counts()];
}
{
  const h = createHandovers({ anchorOf });
  const ada = actor("ada", { x: 100, y: 100 });
  h.see([]);
  h.see([msg(1, "ada", "clara")]);
  out.noReceiver = [h.tick(map(ada), 0, false), ada.carrying, ada.target, h.counts()];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_no_handover_under_reduced_motion_or_when_a_figure_is_not_drawn(tmp_path):
    o = run_node(tmp_path, HANDOVER_NONE)
    assert o["reducedStart"] == [False, None, False, {"running": 0, "waiting": 0}], "under reduced motion nothing starts, and the queue is emptied"
    assert o["afterReduced"] == [False, None]
    assert o["running"] == ["envelope", True]
    assert o["ends"] == [True, None, False, None, {"x": 100, "y": 100}], "a running trip ends at its place with no item"
    assert o["noSender"] == [False, {"running": 0, "waiting": 0}], "a sender that is not drawn makes no trip"
    assert o["noReceiver"][:3] == [False, None, {"x": 100, "y": 100}] and o["noReceiver"][3] == {"running": 0, "waiting": 0}, "nor does a receiver that is not drawn"


# ---- 8. a moved place, the idle life

PLACE = HANDOVER + r"""
import { createIdle } from "@JS@/office/idle.js";
{
  const h = createHandovers({ anchorOf });
  const ada = actor("ada", { x: 100, y: 100 }), clara = actor("clara", { x: 300, y: 40 });
  const actors = map(ada, clara);
  h.see([]);
  h.see([{ id: 1, from: "ada", to: "clara", carrying: "box" }]);
  h.tick(actors, 0, false);
  out.running = [ada.carrying, ada.onTrip];
  ada.castAt = { x: 5, y: 5 };              // a read moved the place: the stage already sent the actor there
  ada.target = { x: 5, y: 5 };
  out.ends = [h.tick(actors, 10, false), ada.carrying, ada.onTrip, ada.face];
}
const sofa = { id: "sofa-1", kind: "sofa", areaId: "break", tx: 12, ty: 3, dir: "down", seated: true, x: 200, y: 60, depth: 80 };
const idler = (extra = {}) => actor("ada", { x: 50, y: 50 }, { x: 50, y: 50 }, { wander: true, room: "design", act: null, carry: "none", say: null, run: false, spotDepth: null, ...extra });
// a figure in an act step that a hand-over takes: its plan drops, its spot is released, its target is the trip's
{
  const idle = createIdle({ spots: [sofa], origin: { x: 0, y: 0 }, weights: { lounge: 1 } });
  const a = idler();
  const actors = map(a);
  let step = null;
  for (let t = 0; t <= 60000 && step !== "act"; t += 1000) {
    idle.tick(actors, t, false);
    a.at = { ...a.target }; a.walk = null;      // an instant mover
    step = idle.state("ada").step;
  }
  out.inAct = [step, idle.state("ada").reserved];
  a.onTrip = true; a.target = { x: 7, y: 7 };    // the hand-over took it
  idle.tick(actors, 61000, false);
  out.idleOnTrip = [idle.state("ada").plan, idle.state("ada").reserved, a.target, a.act, a.spotDepth];
}
// a resting idle figure gets a new target after its rest
{
  const idle = createIdle({ spots: [sofa], origin: { x: 0, y: 0 }, weights: { lounge: 1 } });
  const a = idler();
  const actors = map(a);
  let changed = false;
  const first = [];
  for (let t = 0; t <= 40000 && !changed; t += 1000) { changed = idle.tick(actors, t, false); first.push(changed); }
  out.idleRests = [first.slice(0, 5).some(Boolean), changed, a.target.x !== 50 || a.target.y !== 50];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_moved_place_ends_the_trip_and_a_trip_takes_an_idle_figure_off_its_activity(tmp_path):
    o = run_node(tmp_path, PLACE)
    assert o["running"] == ["box", True]
    assert o["ends"] == [True, None, False, None], "a moved place ends the trip: no item, off the trip"
    assert o["inAct"][0] == "act" and o["inAct"][1] == ["sofa-1"], "the idle figure sat down and holds the sofa"
    assert o["idleOnTrip"] == [False, [], {"x": 7, "y": 7}, None, None], "a trip drops the plan, gives the spot back and leaves the target to the trip (idleOnTrip)"
    assert o["idleRests"] == [False, True, True], "a resting idle figure gets a new target after its rest, not before (idleRests)"


# ---- 9. the stage

STAGE = r"""
import { createStage } from "@JS@/office/stage.js";
import { createMover } from "@JS@/office/walk.js";
import { createHandovers } from "@JS@/office/handovers.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const anchorOf = () => ({ x: 12, y: 31 });
const { mover, setGrid } = createMover({ reduced: () => false, anchorOf });
setGrid({ w: 40, h: 20, cells: new Uint8Array(800).fill(1) }, { x: 0, y: 0 });
const handovers = createHandovers({ anchorOf });
const sets = [];
const makeFigure = (cast) => ({ el: { id: cast.id }, set: (m) => { if (cast.id === "ada") sets.push({ pose: m.pose, dir: m.dir, seated: m.seated, held: m.held, handing: m.handing }); }, setFrame: () => {} });
const stage = createStage({ raf, caf, now: () => T, reduced: () => false, makeFigure, place: () => {}, mover, view: { scale: 1, origin: { x: 0, y: 0 } },
  tick: (actors, now) => handovers.tick(actors, now, false) });
const casts = () => [
  { id: "ada", kind: "agent", model: { id: "ada", pose: "type", dir: "down", seated: true, held: "coffee" }, pose: "type", at: { x: 32, y: 32 } },
  { id: "bruno", kind: "agent", model: { id: "bruno", pose: "stand", dir: "down", seated: false }, pose: "stand", at: { x: 400, y: 32 } },
];
stage.sync(casts());
for (let i = 0; i < 5; i++) tick(16);
handovers.see([]);
handovers.see([{ id: 1, from: "ada", to: "bruno", carrying: "envelope" }]);
const ada = stage.actors.get("ada");
for (let i = 0; i < 3000 && !(ada.onTrip === false && ada.carrying === null && sets.some((s) => s.held === "envelope") && ada.at.x === 32); i++) tick(16);
for (let i = 0; i < 10; i++) tick(16);
const firstWalk = sets.findIndex((s) => s.pose === "walk");
console.log(JSON.stringify({ sets, firstWalk, done: [ada.at, ada.onTrip, ada.carrying, ada.face] }));
"""


@needs_node
def test_the_stage_draws_the_sender_walking_then_standing_with_the_item_and_handing(tmp_path):
    o = run_node(tmp_path, STAGE)
    sets, first = o["sets"], o["firstWalk"]
    assert first > 0, "it was drawn typing first"
    out_walk = [s for s in sets[first:] if s["held"] == "envelope" and s["pose"] == "walk"]
    assert out_walk and all(s["handing"] == "envelope" for s in out_walk), "walking out: the walk pose, the envelope held and handed"
    dwell = [s for s in sets if s["pose"] == "stand"]
    assert dwell and dwell[0]["dir"] == "left" and dwell[0]["seated"] is False and dwell[0]["held"] == "envelope" and dwell[0]["handing"] == "envelope", "standing, facing the receiver, with the item"
    assert all(s["pose"] != "type" for s in sets[first:-1]), "no frame of the seated pose between the first step and the end"
    assert sets[sets.index(dwell[0]) - 1]["pose"] == "walk", "it stands straight after its last step"
    last = sets[-1]
    assert last["pose"] == "type" and last["held"] == "coffee" and last.get("handing") is None and last["seated"] is True, "back at its desk: the cast's own model, no item handed"
    back = [s for s in sets[sets.index(dwell[0]):] if s["pose"] == "walk"]
    assert back and all(s.get("handing") is None and s["held"] == "coffee" for s in back), "walking back it holds what it held before"
    assert o["done"][1:] == [False, None, None]


# ---- 10. the bubble

BUBBLE = r"""
import "@FAKE@";
import { bubbleOf, showsLabel } from "@JS@/blocks/world-labels.js";
const fig = (extra = {}) => ({ name: "Ada", state: "working", step: { kind: "writing", target: "a.md" }, ...extra });
const kids = (b) => b && b.children.map((c) => c.attrs.class);
const read = (setting, f) => { const b = bubbleOf(setting, f); return b ? { text: b.textContent, kids: kids(b) } : null; };
console.log(JSON.stringify({
  ask: read("important", fig({ handing: "envelope" })), box: read("important", fig({ handing: "box" })), all: read("all", fig({ handing: "envelope" })),
  waiting: read("important", fig({ state: "waiting", handing: "envelope" })), none: read("none", fig({ handing: "envelope" })), noneLabel: showsLabel("none", fig({ handing: "box" })),
  label: showsLabel("important", fig({ handing: "box" })), plain: read("important", fig()), plainAll: read("all", fig()),
}));
"""


@needs_node
def test_the_bubble_names_the_handover_while_handing_except_under_none(tmp_path):
    o = run_node(tmp_path, BUBBLE)
    assert o["ask"]["text"] == "asking a colleague" and "wb-icon wb-icon-message-circle wb-i12" in o["ask"]["kids"] and len(o["ask"]["kids"]) == 2, "no target"
    assert o["box"]["text"] == "handing over" and "wb-icon wb-icon-send wb-i12" in o["box"]["kids"] and len(o["box"]["kids"]) == 2
    assert o["all"] == o["ask"], "the same under all"
    assert o["waiting"]["text"] == "asking a colleague", "a figure waiting for the person that is handing still gets it"
    assert o["none"] is None and o["noneLabel"] is False
    assert o["label"] is True, "the hand-over counts as important, so the name label shows"
    assert o["plain"] is None and o["plainAll"]["text"] == "writinga.md", "with no hand-over, as before"


# ---- 11. the world

WORLD = r"""
import * as W from "@JS@/app/world.js";
const line = (id, extra = {}) => ({ at: "2026-12-21T10:00:00Z", kind: "message", event: "sent", agent: "ada", receiver: "clara", message_kind: "question", id, ...extra });
const answers = W.handoversOf({ lines: [line(1, { message_kind: "delivery" }), line(2), line(3, { message_kind: "request" }), line(4, { message_kind: "notice" }), line(5, { message_kind: "other" }),
  line(6, { agent: "planning" }), line(7, { receiver: "ada" }), line(8, { kind: "step" }), line(9, { receiver: null }), line(10, { receiver: "" }), line("x"), line(11, { agent: "" })] });
const many = W.handoversOf({ lines: Array.from({ length: 25 }, (_, i) => line(25 - i)) });
const world = W.worldOf({ entry: E, reads: READS });
const withFeed = W.worldOf({ entry: E, reads: { ...READS, feedDay: { day: "2026-12-21", lines: [line(1)] } } });
const owl = withFeed.figures.find((f) => f.id === "planning");
console.log(JSON.stringify({ answers, many: many.map((m) => m.id), window: W.HANDOVER_WINDOW, none: [W.handoversOf(undefined), W.handoversOf(null), W.handoversOf({}), W.handoversOf({ lines: "x" })],
  empty: W.handoversOf({ lines: [] }), noKey: "handovers" in world, withKey: withFeed.handovers, reach: owl.reach, origin: W.ORIGIN, front: withFeed.plan.receptionFront }));
"""


@needs_node
def test_the_world_gives_todays_handovers_delivery_as_a_box(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = run_node(tmp_path, consts + WORLD)
    assert o["answers"] == [{"id": 1, "from": "ada", "to": "clara", "carrying": "box"}, {"id": 2, "from": "ada", "to": "clara", "carrying": "envelope"},
                            {"id": 3, "from": "ada", "to": "clara", "carrying": "envelope"}, {"id": 4, "from": "ada", "to": "clara", "carrying": "envelope"},
                            {"id": 5, "from": "ada", "to": "clara", "carrying": "envelope"}], \
        "a delivery is a box; a question, a request, a notice and an unknown kind are envelopes; the Reception's, a line to its own sender, a line that is not a message and a line with no receiver are left out"
    assert o["window"] == 20 and o["many"] == list(range(6, 26)), "25 lines give the newest 20, sorted by id"
    assert o["none"] == [None, None, None, None], "while the read is not there"
    assert o["empty"] == []
    assert o["noKey"] is False, "no feedDay gives no handovers key"
    assert o["withKey"] == [{"id": 1, "from": "ada", "to": "clara", "carrying": "envelope"}]
    assert o["reach"] == {"x": o["origin"]["x"] + o["front"]["x"] - 12, "y": o["origin"]["y"] + o["front"]["y"] - 34}, "the owl's reach is the Reception's front, as an agent's figure point"


# ---- 12. the plan

PLAN = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "sales", desks: 2 }]);
const f = plan.receptionFront, d = plan.receptionDesk;
const cx = Math.floor(f.x / 16), cy = Math.floor(f.y / 16);
console.log(JSON.stringify({ f, d, cell: plan.cells.cells[cy * plan.cells.w + cx], cx, cy }));
"""


@needs_node
def test_the_plan_gives_the_receptions_front_on_a_walkable_cell(tmp_path):
    o = run_node(tmp_path, PLAN)
    assert o["f"]["y"] > o["d"]["y"], "below the desk"
    assert o["cell"] != 0, "on a cell a figure can stand on"


# ---- 13. the read

READ = r"""
import "@FAKE@";
import { createProjectReads } from "@JS@/app/mount/building.js";
const used = [];
const handle = { release: () => {}, state: () => ({ loaded: false, error: null, value: null }) };
const ctx = (api) => ({ route: { project: "p1" }, api, reads: { use: (key, fn, ...args) => { used.push([key.project, key.read, args]); return handle; }, pending: () => null } });
const reads = createProjectReads();
reads.hold(ctx({ status: () => {}, agents: () => {}, feedDay: () => {} }));
const without = [];
const before = used.length;
const bare = createProjectReads();
bare.hold(ctx({ status: () => {}, agents: () => {} }));
console.log(JSON.stringify({ used: used.slice(0, before), bare: used.slice(before).map((u) => u[1]) }));
"""


@needs_node
def test_the_building_holds_todays_feed_read_as_the_feed_panel_does(tmp_path):
    o = run_node(tmp_path, READ)
    assert ["p1", "feed-day", ["p1"]] in o["used"], "the arguments the feed panel registers for today (mount/feed.js): one read for the line and the walk"
    assert "feed-day" not in o["bare"], "a client with no feed read holds none"


# ---- 14. the view

VIEW = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
let reduced = false;
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const line = (id, agent, receiver, kind = "question") => ({ at: "2026-12-21T10:00:00Z", kind: "message", event: "sent", agent, receiver, message_kind: kind, id });
const feed = (...lines) => ({ day: "2026-12-21", lines });
const world = (lines, seed) => ({ ...W.worldOf({ entry: E, reads: { ...READS, feedDay: feed(...lines) } }), seed });
const fresh = () => {
  const v = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => reduced } });
  v.set(world([line(1, "bruno", "clara")], "alpha"));
  for (let i = 0; i < 10; i++) tick(16);
  return v;
};
const out = {};
{
  const v = fresh();
  const ada = v.stage.actors.get("ada"), bruno = v.stage.actors.get("bruno");
  const home = { ...ada.castAt };
  out.restAtStart = [ada.at.x === home.x && ada.at.y === home.y, bruno.walk === null];
  v.set(world([line(1, "bruno", "clara"), line(2, "ada", "bruno")], "alpha"));
  let walking = 0, begun = null, reached = false, back = false, minCarry = null;
  for (let i = 0; i < 6000; i++) {
    tick(16);
    if (ada.onTrip && !begun) begun = { goal: { x: ada.target.x - 20, y: ada.target.y }, receiver: { ...bruno.target }, carrying: ada.carrying };
    if (ada.walk && ada.onTrip) walking += 1;
    if (begun && ada.carrying && ada.at.x === ada.target.x && ada.at.y === ada.target.y) reached = true;
    if (begun && !ada.onTrip && ada.at.x === home.x && ada.at.y === home.y) { back = true; break; }
  }
  Object.assign(out, { begun, walking, reached, back, castAt: home, endTarget: ada.target, carrying: ada.carrying });
}
{
  const v = fresh();
  const ada = v.stage.actors.get("ada");
  v.set(world([line(1, "bruno", "clara"), line(2, "ada", "bruno")], "alpha"));
  for (let i = 0; i < 5; i++) tick(16);
  out.runningBefore = ada.onTrip;
  v.set(world([line(1, "ada", "bruno"), line(2, "ada", "bruno"), line(3, "ada", "clara")], "beta"));
  const marks = [];
  for (let i = 0; i < 180; i++) {
    tick(16);
    for (const a of v.stage.actors.values()) if (a.carrying || a.onTrip) marks.push(a.id);
  }
  out.changed = { marks, target: [ada.target.x === ada.castAt.x && ada.target.y === ada.castAt.y] };
}
{
  reduced = true;
  const v = fresh();
  const ada = v.stage.actors.get("ada");
  v.set(world([line(1, "bruno", "clara"), line(2, "ada", "bruno")], "alpha"));
  const marks = [];
  for (let i = 0; i < 200; i++) { tick(16); for (const a of v.stage.actors.values()) if (a.carrying || a.onTrip || a.walk) marks.push(a.id); }
  out.reduced = { marks, home: ada.at.x === ada.castAt.x && ada.at.y === ada.castAt.y };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_view_walks_a_handover_and_a_project_change_starts_none(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = run_node(tmp_path, consts + VIEW)
    assert o["restAtStart"] == [True, True]
    begun = o["begun"]
    assert begun and begun["carrying"] == "envelope", "the sender set out with the envelope"
    assert begun["goal"] == begun["receiver"], "beside the receiver's target as it was when the trip started"
    assert o["walking"] > 20 and o["reached"] is True, "it walked there, and stood beside it"
    assert o["back"] is True and o["carrying"] is None and o["endTarget"] == o["castAt"], "then it walked back to its own place with the item handed over"
    assert o["runningBefore"] is True
    assert o["changed"]["marks"] == [] and o["changed"]["target"] == [True], "a project change clears the trips, and its new messages are its state"
    assert o["reduced"] == {"marks": [], "home": True}, "under reduced motion nobody walks"


# ---- 15. no timer, no DOM

def test_the_trip_modules_have_no_timer_and_no_dom():
    banned = ["setInterval", "setTimeout", "Date.now", "new Date(", "document", "window", "requestAnimationFrame"]
    for name in ("trips.js", "handovers.js"):
        raw = (OFFICE / name).read_text(encoding="utf-8")
        text = strip_js(raw)
        for word in banned:
            assert word not in text, f"{name} holds {word}"
        assert raw.startswith("// @ts-check")
