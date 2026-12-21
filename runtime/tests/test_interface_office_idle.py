"""Tests of the building's idle life (WP-IDLE): the spot registry and the weighted pick ported from Habblaud, the homes and the spots the plan gives the idle
figures, the director that takes an idle figure to the room's objects and back (a coffee, a match of table tennis, a talk), what happens when a task or a trip
takes the figure, reduced motion, a gap in the frames, determinism, the fixed table of lines, and the decor taken from the dress's placed props. Offline: Node
and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_idle.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
PORTED = ("spots.js", "idle.js", "social.js", "idle-lines.js", "overlay.js", "persona.js")
NEW = PORTED + ("idle-spots.js",)

# What each ported file's line 3 says (its `// Changes:` line): the test holds the words, so a file cannot drop one of them.
CHANGES = {
    "spots.js": "TypeScript types moved into JSDoc, comments translated to English; findFreeGroup without rng takes the first free group, not a random one (no Math.random).",
    "idle.js": "TypeScript types moved into JSDoc, comments translated to English; only the idle part: modeFor, screenModeFor, chooseSeat, lights, rooms, elevator, stalls, the light switch, overflow, delegate, deliver, leave, visitor, the shell gag, liveliness (normal only), the long-idle nap and the initial lounging are not ported; the outings bathroom, arcade and mirror are not ported and decor is added; window, shelf and decor take the figure's own room (shelf also the Archive), not any free one; the act icons coffee, music and idea are emoji emotes and star is not ported; the whiteboard glance is dropped; the cafe seats are the lounge seats; a step list of go, act and do over figure points, not tiles; the solo pick uses the persona's trait weights (persona.js); the sofa nap is back with the zzz as an emoji emote; every random draw is seeded by the actor's id and the second; the home is the cast's point in the break room, not a desk.",
    "social.js": "TypeScript types moved into JSDoc, comments translated to English; only the kinds talk and pingpong; no bets, coins, wallets, floaters, events or late joining; personas come from persona.js (traits, no bonds or catchphrases); the talk speaks in threads of idle-lines.js (an opener, a reply of that opener, its answer), its topic from the speaker's traits at 65%, else a joke at 20% or chat; the emotes are emoji; a talk ends with a farewell pair and a member called away hears a goodbye; the other player reacts to a point at 25%; the walk-over says its line with no coins; the gathering's rng is seeded by the host's id, the gathering's number and the second.",
    "idle-lines.js": "TypeScript types moved into JSDoc, comments translated to English; the lines are translated to English, each with one emoji from a closed list; the chat pools (generic, calm, coffee, reading, jokes, and the sport, shows and games pools of the traits) are rewritten as threads: an opener with its own replies, a reply with the opener's answer, and the listener's emote; the invitations carry their own replies; the source's work, gossip, money, bet, mirror, TV, video game, arcade and rock-paper-scissors pools and the catchphrases are not ported; timeLine keeps only a greeting by the hour of the viewer's clock (morning, afternoon, evening), passed in; the placeholder nome is name.",
    "overlay.js": "TypeScript types moved into JSDoc, comments translated to English; only the placement is ported, as pure functions over boxes in CSS pixels (no canvas, no drawing, no fonts, no camera); room signs, pills, banners, floaters, shell bubbles, the ration and the zoom rules are not ported; labels are placed before every bubble and never dropped (above the head, else under the feet, else above anyway); a bubble tries its last lift while its line is the same, then lifts 0 to 2 of its measured height plus 4 px, then, for an idle line, its emoji chip, and else is shown when its priority is 90 or more or hidden (only the alert lifted, one step, in the source); the chat emoji is placed beside the head on its facing side, then the other side, and hidden when both are taken.",
    "persona.js": "TypeScript types moved into JSDoc, comments translated to English; the traits are ten of the source's fourteen, renamed in English (competitive, games, shows, coffee, jokes, sport, shy, naps, calm, reading): bets, thrift, gossip and vanity are not ported, nor bonds and catchphrases; the persona is drawn from mulberry32(hash32(id)) in place of the seed mix; only the weights of the activities and the gathering kinds this office has are kept; partnerScore has no bond term.",
}

PORTUGUESE = re.compile("[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + "ra|est\u00e1|tamb\u00e9m)(?!\\w)", re.IGNORECASE)

# ---- the rig: a plan with two areas, the stage with the mover and the director, a fake clock and instant helpers

RIG = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { idleSpotsOf } from "@JS@/office/idle-spots.js";
import { createStage } from "@JS@/office/stage.js";
import { createMover } from "@JS@/office/walk.js";
import { createIdle } from "@JS@/office/idle.js";
import { POOLS, INVITES } from "@JS@/office/idle-lines.js";
const AX = 12, AY = 31, OX = 320, OY = 256;
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "marketing", desks: 1 }]);
const pt = (s) => ({ x: OX + s.x - AX, y: OY + s.y - AY });
const worldSpots = (decor) => idleSpotsOf(plan, decor).map((s) => ({ ...s, x: OX + s.x - AX, y: OY + s.y - AY, depth: OY + s.depth }));
const homeOf = (i) => plan.idle[i];
const designRoom = plan.rooms.find((r) => r.role === "area" && r.key === "design");
const desk = pt(designRoom.desks[0]);
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const manhattan = (a, b) => Math.abs(Math.floor((a.x + AX - OX) / 16) - Math.floor((b.x + AX - OX) / 16)) + Math.abs(Math.floor((a.y + AY - OY) / 16) - Math.floor((b.y + AY - OY) / 16));
const rig = ({ ids = ["ada"], weights, reduced = false, decor, homes } = {}) => {
  const state = { reduced };
  const sets = [], placed = [], hookLog = [];
  const mv = createMover({ reduced: () => state.reduced, anchorOf: () => ({ x: AX, y: AY }) });
  mv.setGrid(plan.cells, { x: OX, y: OY });
  const idle = createIdle({ spots: worldSpots(decor), origin: { x: OX, y: OY }, ...(weights ? { weights } : {}) });
  const stage = createStage({ raf, caf, now: () => T, reduced: () => state.reduced,
    makeFigure: (cast) => ({ el: { id: cast.id }, set: (m) => sets.push({ id: cast.id, pose: m.pose, held: m.held, say: m.say, dir: m.dir, seated: m.seated }), setFrame: () => {} }),
    place: (el, p, d) => placed.push({ id: el.id, x: p.x, y: p.y, d }), mover: mv.mover, view: { scale: 1, origin: { x: 0, y: 0 } },
    tick: (actors, now) => { const v = idle.tick(actors, now, state.reduced); hookLog.push(v); return v; } });
  const casts = (list) => list.map((id, i) => {
    const h = homeOf(homes ? homes[i] : i);
    return { id, kind: "agent", model: { name: id[0].toUpperCase() + id.slice(1) }, pose: "stand", at: pt(h), wander: true, room: "design", depth: OY + (h.sortY ?? h.y) };
  });
  stage.sync(casts(ids));
  return { stage, idle, sets, placed, hookLog, state, casts, actor: (id) => stage.actors.get(id), mv };
};
const lineOk = (text) => {
  if (/^\d × \d$/.test(text)) return true;
  const all = [].concat(...Object.values(POOLS), ...[...INVITES.pingpong, ...INVITES.challenge].flatMap((i) => [i.opener, ...i.replies.flatMap((r) => [r.text, r.then].filter(Boolean))]));
  return all.some((l) => new RegExp("^" + l.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{name\}/g, ".+").replace(/\{a\}|\{b\}/g, "\\d") + "$").test(text));
};
const out = {};
"""

# ---- 1 and 2. the ported pure parts

SPOTS = r"""
import { SpotRegistry } from "@JS@/office/spots.js";
import { IDLE_WEIGHTS, pickIdleActivity, idleSitMs, shouldRun, between } from "@JS@/office/idle.js";
import { mulberry32 } from "@JS@/office/art/core/rng.js";
const spot = (id, kind, extra = {}) => ({ id, kind, areaId: "a", tx: 0, ty: 0, x: 0, y: 0, dir: "up", seated: false, depth: 0, ...extra });
const out = {};
{
  const reg = new SpotRegistry();
  reg.setSpots([spot("c1", "coffee", { tx: 0 }), spot("c2", "coffee", { tx: 10 })]);
  out.reserve = [reg.reserve("c1", "ana"), reg.reserve("c1", "bia"), reg.reserve("c1", "ana")];
  out.near = reg.findFree("coffee", { near: { tx: 0, ty: 0 } }).id;
  reg.release("c1", "bia");
  out.owner = reg.ownerOf("c1");
  out.reservedBy = reg.reservedBy("ana");
  reg.releaseAll("ana");
  out.freed = reg.isFree("c1");
}
{
  const reg = new SpotRegistry();
  reg.setSpots([spot("t1", "talk", { group: "g" }), spot("t2", "talk", { group: "g" })]);
  out.group = reg.findFreeGroup("talk").length;
  reg.reserve("t2", "x");
  out.groupTaken = reg.findFreeGroup("talk");
  const two = new SpotRegistry();
  two.setSpots([spot("a1", "talk", { group: "ga" }), spot("a2", "talk", { group: "ga" }), spot("b1", "talk", { group: "gb" }), spot("b2", "talk", { group: "gb" })]);
  out.firstGroup = two.findFreeGroup("talk").map((s) => s.id);
  two.reserve("a1", "x");
  out.secondGroup = two.findFreeGroup("talk").map((s) => s.id);
  out.all = [...two.all()].length;
  out.group_ = two.group("gb").length;
  out.kind_ = two.ofKind("talk").length;
}
{
  const reg = new SpotRegistry();
  reg.setSpots([spot("a", "desk"), spot("b", "desk")]);
  reg.reserve("a", "ana");
  reg.reserve("b", "bia");
  out.lost = reg.setSpots([spot("b", "desk")]);
  out.kept = reg.ownerOf("b");
}
{
  const rng = mulberry32(42);
  const bad = new Set(["pingpong", "talk", "decor"]);
  let hit = false;
  for (let i = 0; i < 200; i++) { const a = pickIdleActivity(rng, { pingpong: false, talk: false, decor: false }); if (a === null || bad.has(a)) hit = true; }
  out.respects = !hit;
  const none = Object.fromEntries(Object.keys(IDLE_WEIGHTS).map((k) => [k, false]));
  out.none = pickIdleActivity(rng, none);
  const count = new Map();
  const r2 = mulberry32(7);
  for (let i = 0; i < 4000; i++) { const a = pickIdleActivity(r2, { pingpong: false, talk: false, decor: false }); count.set(a, (count.get(a) ?? 0) + 1); }
  out.top = [...count.entries()].sort((a, b) => b[1] - a[1])[0][0];
  out.kinds = Object.keys(IDLE_WEIGHTS).sort();
  const r3 = mulberry32(1);
  out.sit = Array.from({ length: 50 }, () => idleSitMs(r3));
  out.run = [shouldRun(13, "work"), shouldRun(12, "work"), shouldRun(5, "work"), shouldRun(4, "wait")];
  out.between = between(() => 0.5, 10, 20);
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_spots_port_passes_the_cases_of_its_source(tmp_path):
    out = run_node(tmp_path, SPOTS)
    assert out["reserve"] == [True, False, True], "a spot has one owner, and its owner may reserve it again"
    assert out["near"] == "c2", "the nearest free spot of a kind"
    assert out["owner"] == "ana" and out["reservedBy"] == ["c1"], "a release by another is ignored"
    assert out["freed"] is True
    assert out["group"] == 2 and out["groupTaken"] is None, "a group is offered whole or not at all"
    assert out["firstGroup"] == ["a1", "a2"] and out["secondGroup"] == ["b1", "b2"], "with no rng the first free group is taken (no Math.random)"
    assert out["all"] == 4 and out["group_"] == 2 and out["kind_"] == 4
    assert out["lost"] == [{"spotId": "a", "owner": "ana"}] and out["kept"] == "bia", "the reservations of spots that no longer exist are given back"


@needs_node
def test_the_weighted_pick_respects_availability_and_coffee_is_the_commonest(tmp_path):
    out = run_node(tmp_path, SPOTS)
    assert out["respects"] is True, "an activity left out is never drawn"
    assert out["none"] is None, "no activity available: none"
    assert out["top"] == "coffee"
    assert out["kinds"] == ["coffee", "decor", "lounge", "phone", "pingpong", "shelf", "snack", "stretch", "talk", "water", "window"], "the eleven activities"
    assert all(6000 <= v <= 20000 for v in out["sit"]), "a rest is 6 to 20 seconds"
    assert out["run"] == [True, False, False, True], "to its desk to work: past 12 tiles (decision D4)"
    assert out["between"] == 15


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
    constants = (OFFICE / "building" / "constants.js").read_text(encoding="utf-8").splitlines()[2]
    assert "run speed" in constants and "WP-IDLE" in constants and "walking and running speeds are kept" in constants


# ---- 4. the homes and the idle spots of the plan

PLAN_CASES = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { homesOf, idleSpotsOf } from "@JS@/office/idle-spots.js";
import { FREE } from "@JS@/office/building/cells.js";
const out = {};
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "marketing", desks: 1 }]);
const brk = plan.rooms.find((r) => r.role === "break").layout.rect;
const approach = new Set(plan.rooms.flatMap((r) => r.layout.spots.map((s) => `${s.tx},${s.ty}`)));
const homes = homesOf(plan);
out.homes = homes.length;
out.same = JSON.stringify(homes) === JSON.stringify(plan.idle);
out.homesFree = homes.every((h) => plan.cells.cells[h.ty * plan.cells.w + h.tx] === FREE);
out.homesInBreak = homes.every((h) => h.tx >= brk.x && h.tx < brk.x + brk.w && h.ty >= brk.y + 2 && h.ty < brk.y + brk.h);
out.homesNoApproach = homes.every((h) => !approach.has(`${h.tx},${h.ty}`));
const keys = new Set(homes.map((h) => `${h.tx},${h.ty}`));
out.adjacent = homes.some((h) => keys.has(`${h.tx + 1},${h.ty}`) || keys.has(`${h.tx},${h.ty + 1}`));
out.homeKinds = [...new Set(homes.map((h) => h.kind))];
out.homeFoot = homes.every((h) => h.x === h.tx * 16 + 8 && h.y === h.ty * 16 + 11 && h.dir === "down" && h.areaId === "core:break-room");
const spots = idleSpotsOf(plan);
const count = {};
for (const s of spots) count[s.kind] = (count[s.kind] ?? 0) + 1;
out.count = count;
out.groups = [...new Set(spots.filter((s) => s.kind === "talk").map((s) => s.group))].sort();
out.complete = spots.every((s) => Number.isInteger(s.tx) && Number.isInteger(s.ty) && typeof s.depth === "number" && typeof s.x === "number" && typeof s.seated === "boolean");
out.areas = [...new Set(spots.map((s) => s.areaId))].sort();
out.seatedKinds = [...new Set(spots.filter((s) => s.seated).map((s) => s.kind))].sort();
out.pingDepth = spots.filter((s) => s.kind === "pingpong").map((s) => s.depth > s.y);
const room = plan.rooms.find((r) => r.role === "area" && r.key === "design");
const box = { x: room.px.x + 100, y: room.px.y + 60, w: 20, h: 40, foot: room.px.y + 100 };
const withDecor = idleSpotsOf(plan, new Map([["design", box]]));
const decor = withDecor.filter((s) => s.kind === "decor");
out.decor = decor.map((s) => ({ areaId: s.areaId, dir: s.dir, seated: s.seated, free: plan.cells.cells[s.ty * plan.cells.w + s.tx] === FREE, approach: approach.has(`${s.tx},${s.ty}`),
  depth: s.depth === s.y, near: Math.abs(s.tx - Math.floor((box.x + box.w / 2) / 16)) + Math.abs(s.ty - Math.floor((box.foot + 8) / 16)) }));
out.withDecorTotal = withDecor.length - spots.length;
const one = planBuilding([{ key: "design", desks: 1 }]);
out.oneAreas = [...new Set(idleSpotsOf(one).map((s) => s.areaId))].sort();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_homes_and_the_idle_spots_of_the_plan(tmp_path):
    out = run_node(tmp_path, PLAN_CASES)
    assert out["homes"] == 44 and out["same"] is True, "the plan's idle spots are the homes"
    assert out["homesFree"] and out["homesInBreak"] and out["homesNoApproach"], "a home is a free cell of the break room that no spot is approached from"
    assert out["adjacent"] is False, "no two homes are side by side"
    assert out["homeKinds"] == ["stand"] and out["homeFoot"] is True
    assert out["count"] == {"coffee": 2, "fridge": 1, "sofa": 3, "armchair": 2, "beanbag": 3, "pingpong": 2, "watch": 2, "talk": 4, "water": 1, "shelf": 6, "window": 1}, \
        "the whitelist: the break room's objects, the Reception's cooler and pair, the Archive's shelves, each area room's shelf and window; nothing else"
    assert out["groups"] == ["talk:lounge", "talk:reception"]
    assert out["complete"] is True, "every spot carries its tiles, its foot point, its depth and whether it is a seat"
    assert out["areas"] == ["archive", "break", "design", "marketing", "reception"]
    assert out["seatedKinds"] == ["armchair", "beanbag", "sofa"]
    assert out["pingDepth"] == [True, True], "the table's ends sort after their feet (the figure stands behind the table's edge)"
    assert out["withDecorTotal"] == 1 and len(out["decor"]) == 1
    d = out["decor"][0]
    assert d["areaId"] == "design" and d["dir"] == "up" and d["seated"] is False and d["free"] is True and d["approach"] is False and d["depth"] is True
    assert d["near"] <= 6, "the nearest free tile under the box"
    assert out["oneAreas"] == ["archive", "break", "design", "reception"], "the unlit empty room of an odd count has no spot"


# ---- 5 and 6. a coffee

COFFEE = RIG + r"""
const r = rig({ weights: { coffee: 1 } });
const a = r.actor("ada");
const log = [];
let homeAgain = null;
const coffeeDepths = new Set(worldSpots().filter((s) => s.kind === "coffee").map((s) => s.depth));
let placedUse = null, placedDrink = null, usedDepth = null, drinkDepth = null, walkHeld = false, atHomeEnd = null, started = false;
for (let i = 0; i < 4000 && homeAgain === null; i++) {
  tick(16);
  const s = r.idle.state("ada");
  if (s.plan) started = true;
  if (a.act && a.act.pose === "use") usedDepth = a.spotDepth;
  const lastPlace = () => r.placed.filter((p) => p.id === "ada").at(-1);
  if (a.act && a.act.pose === "use") placedUse = lastPlace().d;
  if (a.act && a.act.pose === "drink") { placedDrink = lastPlace().d; drinkDepth = a.spotDepth; log.push(["drink", a.act.held, a.walk]); }
  if (a.walk && a.carry === "coffee") walkHeld = true;
  if (started && !s.plan && a.at.x === a.castAt.x && a.at.y === a.castAt.y) { homeAgain = T; atHomeEnd = { act: a.act, carry: a.carry, spotDepth: a.spotDepth, nextIn: s.nextAt - T }; }
}
out.sequence = [...new Set(log.map((l) => l.join("|")))];
out.depths = [coffeeDepths.has(usedDepth), coffeeDepths.has(drinkDepth)];
out.placed = [coffeeDepths.has(placedUse), coffeeDepths.has(placedDrink)];
out.walkHeld = walkHeld;
out.end = atHomeEnd;
out.shown = [...new Set(r.sets.filter((s) => s.pose === "drink").map((s) => s.held))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_an_idle_figure_makes_a_coffee_and_walks_home(tmp_path):
    out = run_node(tmp_path, COFFEE)
    assert out["sequence"] == ["drink|coffee|"], "it drinks the coffee standing still at the machine"
    assert out["depths"] == [True, True], "at the machine it sorts by the machine's spot"
    assert out["placed"] == [True, True], "and the sort line handed to place is the machine's, not the feet's"
    assert out["walkHeld"] is True, "it walks with the cup in hand"
    assert out["shown"] == ["coffee"], "the figure is drawn drinking with the coffee"
    end = out["end"]
    assert end["act"] is None and end["carry"] == "none" and end["spotDepth"] is None, "at home the activity is over"
    assert 6000 <= end["nextIn"] <= 20000, "and the next outing is 6 to 20 seconds away"


B1 = RIG + r"""
const r = rig({ weights: { coffee: 1 } });
const a = r.actor("ada");
for (let i = 0; i < 4000 && !(a.act && a.act.pose === "drink"); i++) tick(16);
const at = { ...a.at };
const spot = r.idle.state("ada").reserved;
// a read moves the home: the stage retargets the figure
const moved = r.casts(["ada"]).map((c) => ({ ...c, at: pt(homeOf(5)), depth: OY + homeOf(5).y }));
r.stage.sync(moved);
const targets = [];
let during = true, drinkFrames = 0;
for (let i = 0; i < 4000 && a.act && a.act.pose === "drink"; i++) {
  tick(16);
  drinkFrames += 1;
  if (a.act && a.act.pose === "drink" && (a.at.x !== at.x || a.at.y !== at.y)) during = false;
}
out.stayed = during && drinkFrames > 3;
out.walkAfterSync = a.walk;
let arrived = null, picked = null;
for (let i = 0; i < 6000; i++) {
  tick(16);
  const s = r.idle.state("ada");
  if (arrived === null && !s.plan && a.at.x === a.castAt.x && a.at.y === a.castAt.y) arrived = T;
}
out.home = [a.castAt.x === pt(homeOf(5)).x && a.castAt.y === pt(homeOf(5)).y, arrived !== null];
out.restsAgain = r.idle.state("ada").nextAt > arrived;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_read_that_moves_the_home_does_not_pull_the_figure_off_its_activity(tmp_path):
    out = run_node(tmp_path, B1)
    assert out["stayed"] is True, "the figure stays at the machine until its drink ends"
    assert out["home"] == [True, True], "then it walks to the new home"
    assert out["restsAgain"] is True, "and rests before its next pick"


# ---- 7. table tennis

MATCH = RIG + r"""
const r = rig({ ids: ["ada", "bruno"] });
const a = r.actor("ada"), b = r.actor("bruno");
tick(16);
out.forced = r.idle.force("pingpong", ["ada", "bruno"], T);
const says = new Set(), poses = { ada: new Set(), bruno: new Set() };
let seenRun = false, ends = [], scores = [], ended = null, maxScore = [0, 0];
const playing = [];
for (let i = 0; i < 12000 && ended === null; i++) {
  tick(16);
  for (const x of [a, b]) { if (x.say) says.add(x.say); if (x.act) poses[x.id].add(x.act.pose + "|" + x.act.held); }
  const g = r.idle.state("ada").gathering;
  if (g) maxScore = g.score.map((v, k) => Math.max(v, maxScore[k]));
  if (g && g.phase === "run") {
    seenRun = true;
    maxScore = g.score.map((v, k) => Math.max(v, maxScore[k]));
    if (a.act && b.act && a.act.pose === "play" && b.act.pose === "play" && !a.walk && !b.walk) playing.push([a.act.dir, b.act.dir, a.at.x < b.at.x, a.spotDepth, b.spotDepth]);
  }
  if (g && g.phase === "ended") ended = T;
}
out.ran = seenRun;
out.playing = playing.length > 5 && playing.every((p) => p[0] === "right" && p[1] === "left" && p[2] === true);
out.depths = playing.length ? [playing[0][3], playing[0][4]] : null;
const pingDepths = worldSpots().filter((s) => s.kind === "pingpong").map((s) => s.depth).sort();
out.pingDepths = pingDepths;
out.held = [...poses.ada, ...poses.bruno].filter((p) => p.startsWith("play"));
out.final = [maxScore.slice().sort()[1], maxScore.slice().sort()[0] < 5];
out.cheerSulk = [[...poses.ada].some((p) => p.startsWith("cheer")) !== [...poses.bruno].some((p) => p.startsWith("cheer")),
  [...poses.ada].some((p) => p.startsWith("sulk")) !== [...poses.bruno].some((p) => p.startsWith("sulk"))];
out.badLines = [...says].filter((t) => !lineOk(t));
out.lineCount = says.size;
for (let i = 0; i < 4000 && (r.idle.state("ada").plan || r.idle.state("bruno").plan); i++) tick(16);
out.after = [r.idle.state("ada").plan, r.idle.state("bruno").plan, r.idle.state("ada").reserved, r.idle.state("bruno").reserved, a.at.x === a.castAt.x && b.at.x === b.castAt.x, a.act, b.act];
console.log(JSON.stringify(out));
"""


@needs_node
def test_two_idle_figures_play_table_tennis_to_five(tmp_path):
    out = run_node(tmp_path, MATCH)
    assert out["forced"] is True and out["ran"] is True
    assert out["playing"] is True, "both on the two ends, playing, facing right and left"
    assert out["depths"] is not None and sorted(out["depths"]) == out["pingDepths"], "each end sorts by its spot's line"
    assert set(out["held"]) == {"play|paddle"}, "with a paddle in hand"
    assert out["final"] == [5, True], "one reached 5, the other fewer"
    assert out["cheerSulk"] == [True, True], "the winner cheers and the loser sulks"
    assert out["badLines"] == [], "every line is of the table (or a score)"
    assert out["lineCount"] >= 3
    assert out["after"][:4] == [False, False, [], []], "afterwards both plans are over and no spot is held"
    assert out["after"][4] is True and out["after"][5] is None and out["after"][6] is None, "both are home, at rest"


# ---- 8. a talk

TALK = RIG.replace('import { POOLS, INVITES }', 'import { THREADS, POOLS, INVITES }') + r"""
const asRe = (l) => new RegExp("^" + l.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{name\}/g, ".+") + "$");
const talkLines = [].concat(THREADS.flatMap((th) => [th.opener, ...th.replies.flatMap((r) => [r.text, r.then].filter(Boolean))]),
  [...INVITES.talk, ...INVITES.farewell, ...Object.values(INVITES.greet)].flatMap((i) => [i.opener, ...i.replies.flatMap((r) => [r.text, r.then].filter(Boolean))]), POOLS.bye);
const r = rig({ ids: ["ada", "bruno"] });
const a = r.actor("ada"), b = r.actor("bruno");
tick(16);
out.forced = r.idle.force("talk", ["ada", "bruno"], T);
const speakers = [];
let begin = null, final = null, ended = null, last = {};
const lines = new Set();
const dirs = new Set();
for (let i = 0; i < 12000 && ended === null; i++) {
  tick(16);
  const g = r.idle.state("ada").gathering;
  if (g && g.phase === "run" && begin === null) begin = T;
  if (g && g.phase === "final" && final === null) final = T;
  if (g && g.phase === "ended") ended = T;
  for (const x of [a, b]) {
    if (x.say && last[x.id] !== x.say) { last[x.id] = x.say; lines.add(x.say); if (THREADS.some((th) => th.opener === x.say)) speakers.push(x.id); }
    if (!x.say) last[x.id] = null;
    if (x.act && g && g.phase === "run" && !x.walk) dirs.add(x.id + ":" + x.act.dir);
  }
}
out.begin = begin !== null;
out.dirs = [...dirs].sort();
out.sameTwice = speakers.some((s, k) => k > 0 && speakers[k - 1] === s);
out.speakers = speakers.length;
out.bad = [...lines].filter((t) => !talkLines.some((l) => asRe(l).test(t)));
out.duration = [final - begin, ended - final];
console.log(JSON.stringify(out));
"""


@needs_node
def test_two_idle_figures_talk_facing_each_other(tmp_path):
    out = run_node(tmp_path, TALK)
    assert out["forced"] is True and out["begin"] is True
    assert {d.split(":")[1] for d in out["dirs"]} == {"left", "right"} and len(out["dirs"]) == 2, "the pair faces each other"
    assert out["speakers"] >= 2 and out["sameTwice"] is False, "no speaker twice in a row"
    assert out["bad"] == [], f"every line is of a thread, an invitation, a farewell or a goodbye: {out['bad']}"
    began_to_final, final_to_end = out["duration"]
    assert 14000 <= began_to_final <= 24000 + 5600, "a talk lasts 14 to 24 seconds, to the beat that sees it over"
    assert 2800 <= final_to_end <= 2900, "and ends 2,800 ms after, with the farewell"


# ---- 9. a task takes the figure

TASK = RIG + r"""
const far = { ...desk };
const taskCast = (id, at) => ({ id, kind: "agent", model: { name: id }, pose: "type", at, wander: false, room: "design", depth: OY + 100 });
out.far = manhattan(pt(homeOf(0)), far) > 12;
// (a) seated on the sofa
{
  const r = rig({ weights: { lounge: 1 } });
  const a = r.actor("ada");
  for (let i = 0; i < 4000 && !(a.act && a.act.pose === "sit"); i++) tick(16);
  const seat = r.idle.state("ada").reserved;
  out.aPlaced = worldSpots().filter((s) => s.kind === "sofa").map((s) => s.depth).includes(r.placed.filter((p) => p.id === "ada").at(-1).d);
  r.stage.sync([taskCast("ada", far)]);
  out.a = [a.act, a.target.x === far.x && a.target.y === far.y, r.idle.state("ada").reserved, a.run, seat.length];
  out.aDrawn = [r.sets.at(-1).pose];
  tick(16);
  out.aDrawn.push(r.sets.at(-1).pose);
  for (let i = 0; i < 4000 && (a.at.x !== far.x || a.at.y !== far.y); i++) tick(16);
  out.aEnd = [a.at.x === far.x, a.run];
}
// (b) resting at home
{
  const r = rig({});
  const a = r.actor("ada");
  tick(16);
  r.stage.sync([taskCast("ada", far)]);
  out.b = [a.run, a.target.x === far.x];
  // a desk close by does not run
  const q = rig({});
  tick(16);
  q.stage.sync([taskCast("ada", pt(homeOf(1)))]);
  out.bNear = q.actor("ada").run;
}
// (c) during table tennis
{
  const r = rig({ ids: ["ada", "bruno"] });
  const a = r.actor("ada"), b = r.actor("bruno");
  tick(16);
  r.idle.force("pingpong", ["ada", "bruno"], T);
  for (let i = 0; i < 12000 && !(r.idle.state("ada").gathering && r.idle.state("ada").gathering.phase === "run"); i++) tick(16);
  out.cRun = r.idle.state("ada").gathering.phase;
  const t0 = T;
  r.stage.sync([taskCast("ada", far), r.casts(["ada", "bruno"])[1]]);
  out.cLines = [a.say, b.say];
  out.cCalled = POOLS.called.includes(a.say);
  out.cWalkover = POOLS.walkover.includes(b.say);
  out.cPhase = r.idle.state("bruno").gathering.phase;
  let endedAt = null;
  for (let i = 0; i < 600 && endedAt === null; i++) { tick(16); const g = r.idle.state("bruno").gathering; if (g && g.phase === "ended") endedAt = T - t0; }
  out.cEnds = endedAt;
  for (let i = 0; i < 4000 && r.idle.state("bruno").plan; i++) tick(16);
  out.cHome = [r.idle.state("bruno").plan, b.at.x === b.castAt.x && b.at.y === b.castAt.y, r.idle.state("bruno").reserved, a.say];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_task_mid_activity_sends_the_figure_to_its_desk_at_once(tmp_path):
    out = run_node(tmp_path, TASK)
    assert out["far"] is True
    act, at_desk, reserved, run, held = out["a"]
    assert act is None and at_desk is True and reserved == [] and run is True and held == 1, "on the sync that gives it a task it leaves the seat: no pose, the desk is its target, the seat is free, it runs"
    assert out["aPlaced"] is True, "seated on the sofa, the sort line handed to place is the sofa's"
    assert out["aDrawn"] == ["run", "run"], "it is drawn running"
    assert out["aEnd"] == [True, False], "it arrives and stops running"
    assert out["b"] == [True, True], "a figure resting at home runs to a desk 20 tiles away too"
    assert out["bNear"] is False, "and walks to a desk close by"
    assert out["cRun"] == "run"
    assert out["cCalled"] is True and out["cWalkover"] is True, "it says it is called away, the partner says it wins by walkover"
    assert out["cPhase"] == "final"
    assert out["cEnds"] is not None and 1700 <= out["cEnds"] <= 2000, "the match ends 1,800 ms later"
    assert out["cHome"][:3] == [False, True, []], "and the partner walks home and holds nothing"


# ---- 10. reduced motion

REDUCED = RIG + r"""
{
  const r = rig({ ids: ["ada", "bruno", "clara"], reduced: true });
  let moved = false, acts = false;
  for (let i = 0; i < 7500; i++) {                          // 120 simulated seconds
    tick(16);
    r.idle.tick(r.stage.actors, T, true);       // no frame runs under reduced motion from the start, so the director is stepped by hand
    for (const a of r.stage.actors.values()) { if (a.target.x !== a.castAt.x || a.target.y !== a.castAt.y) moved = true; if (a.act || a.say) acts = true; }
  }
  out.still = [moved, acts];
  out.ticks = [r.idle.tick(r.stage.actors, T + 16, true), r.idle.tick(r.stage.actors, T + 32, true)];
}
{
  const r = rig({ ids: ["ada", "bruno"] });
  const a = r.actor("ada"), b = r.actor("bruno");
  tick(16);
  r.idle.force("pingpong", ["ada", "bruno"], T);
  for (let i = 0; i < 12000 && !(r.idle.state("ada").gathering && r.idle.state("ada").gathering.phase === "run"); i++) tick(16);
  out.midMatch = [a.at.x !== a.castAt.x, b.at.x !== b.castAt.x];
  r.state.reduced = true;                    // no read: the page's frame loop is what meets the change
  const from = r.hookLog.length;
  tick(40);
  out.switched = r.hookLog.slice(from);
  tick(40);
  out.after = [a.at.x === a.castAt.x && a.at.y === a.castAt.y, b.at.x === b.castAt.x && b.at.y === b.castAt.y, r.idle.state("ada").gathering, r.idle.state("bruno").gathering,
    a.act, a.say, a.carry, a.spotDepth];
  out.later = [r.idle.tick(r.stage.actors, T + 16, true), r.idle.tick(r.stage.actors, T + 17, true)];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_nothing_moves_under_reduced_motion(tmp_path):
    out = run_node(tmp_path, REDUCED)
    assert out["still"] == [False, False], "reduced from the start: no target changes, no pose, no line, for 120 seconds"
    assert out["ticks"] == [False, False]
    assert out["midMatch"] == [True, True], "the figures were at the table"
    assert out["switched"][:1] == [True] and True not in out["switched"][1:], "the first reduced tick of the frame loop returns true, the next ones false"
    assert out["after"][:4] == [True, True, None, None], "after one more frame every figure is on its home and no gathering is open"
    assert out["after"][4:] == [None, None, "none", None]
    assert out["later"] == [False, False], "and the later ticks change nothing"


# ---- 11. determinism, 12. a gap

DETERMINISM = r"""
import { createIdle } from "@JS@/office/idle.js";
const spots = [
  { id: "c1", kind: "coffee", areaId: "break", tx: 2, ty: 2, dir: "up", seated: false, x: 100, y: 100, depth: 110 },
  { id: "w1", kind: "water", areaId: "reception", tx: 6, ty: 2, dir: "up", seated: false, x: 200, y: 100, depth: 110 },
  { id: "s1", kind: "sofa", areaId: "break", tx: 8, ty: 3, dir: "up", seated: true, x: 300, y: 100, depth: 120 },
  { id: "s2", kind: "beanbag", areaId: "break", tx: 9, ty: 3, dir: "up", seated: true, x: 330, y: 100, depth: 120 },
  { id: "f1", kind: "fridge", areaId: "break", tx: 4, ty: 2, dir: "up", seated: false, x: 140, y: 100, depth: 110 },
  { id: "p1", kind: "pingpong", group: "pp", areaId: "break", tx: 10, ty: 5, dir: "right", seated: false, x: 400, y: 150, depth: 160 },
  { id: "p2", kind: "pingpong", group: "pp", areaId: "break", tx: 14, ty: 5, dir: "left", seated: false, x: 480, y: 150, depth: 160 },
  { id: "t1", kind: "talk", group: "tk", areaId: "break", tx: 12, ty: 8, dir: "right", seated: false, x: 420, y: 200, depth: 210 },
  { id: "t2", kind: "talk", group: "tk", areaId: "break", tx: 13, ty: 8, dir: "left", seated: false, x: 440, y: 200, depth: 210 },
];
const run = (ids, seconds) => {
  const idle = createIdle({ spots, origin: { x: 0, y: 0 } });
  const actors = new Map(ids.map((id, i) => [id, { id, kind: "agent", at: { x: 20 + i * 32, y: 200 }, target: { x: 20 + i * 32, y: 200 }, castAt: { x: 20 + i * 32, y: 200 }, walk: null,
    wander: true, onTrip: false, room: "design", act: null, carry: "none", say: null, run: false, spotDepth: null, cast: { name: id } }]));
  const log = [];
  const seen = new Map(ids.map((id) => [id, 0]));
  for (let t = 0; t <= seconds * 1000; t += 100) {
    idle.tick(actors, t, false);
    for (const a of actors.values()) { a.at = { ...a.target }; a.walk = null; }
    for (const id of ids) {
      const s = idle.state(id);
      if (s && s.picks !== seen.get(id)) { seen.set(id, s.picks); log.push([id, s.activity, Math.floor(t / 1000)]); }
    }
  }
  return log;
};
const one = run(["ada", "bruno", "clara"], 300), two = run(["ada", "bruno", "clara"], 300), other = run(["zed", "yan", "xi"], 300);
console.log(JSON.stringify({ same: JSON.stringify(one) === JSON.stringify(two), other: JSON.stringify(other) !== JSON.stringify(one), n: one.length, kinds: [...new Set(one.map((e) => e[1]))].sort() }));
"""


@needs_node
def test_the_director_is_deterministic(tmp_path):
    out = run_node(tmp_path, DETERMINISM)
    assert out["same"] is True, "the same ids and the same clock give the same outings at the same seconds"
    assert out["other"] is True, "other ids give other ones"
    assert out["n"] >= 15 and len(out["kinds"]) >= 3, "and the log is not empty"


GAP = RIG + r"""
const r = rig({ ids: ["ada", "bruno"] });
const a = r.actor("ada"), b = r.actor("bruno");
tick(16);
r.idle.force("pingpong", ["ada", "bruno"], T);
for (let i = 0; i < 12000 && !(r.idle.state("ada").gathering && r.idle.state("ada").gathering.phase === "run"); i++) tick(16);
out.running = r.idle.state("ada").gathering.phase;
const changed = r.idle.tick(r.stage.actors, T + 6000, false);
out.after = [changed, r.idle.state("ada").gathering, r.idle.state("bruno").gathering, JSON.stringify(a.target) === JSON.stringify(a.castAt), JSON.stringify(b.target) === JSON.stringify(b.castAt),
  r.idle.state("ada").reserved, r.idle.state("ada").plan];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_gap_in_the_frames_resets_the_idle_life(tmp_path):
    out = run_node(tmp_path, GAP)
    assert out["running"] == "run"
    changed, ga, gb, ta, tb, reserved, plan = out["after"]
    assert changed is True and ga is None and gb is None and ta is True and tb is True, "no gathering, both targets are their homes"
    assert reserved == [] and plan is False


# ---- 13. the files

def test_the_director_has_no_timer_and_no_page():
    banned = ["setInterval", "setTimeout", "Date.now", "new Date(", "document", "window", "requestAnimationFrame", "Math.random"]
    for name in NEW:
        text = strip_js((OFFICE / name).read_text(encoding="utf-8"))
        for word in banned:
            found = re.search(r"(?<![\w\"'])window(?![\w\"':])", text) if word == "window" else word in text
            assert not found, f"{name} holds {word}"
        assert (OFFICE / name).read_text(encoding="utf-8").startswith("// @ts-check")


LINES = r"""
import { POOLS, THREADS, INVITES, fill, pick, pickThread } from "@JS@/office/idle-lines.js";
import { mulberry32 } from "@JS@/office/art/core/rng.js";
const rng = mulberry32(3);
console.log(JSON.stringify({ pools: POOLS, filled: fill("Go, {name}!", { name: "Ada" }), dropped: fill("Go, {name}!", {}), score: fill("{a} to {b}!", { a: 5, b: 3 }),
  picked: pick(POOLS.cheer, rng, {}), avoid: pick(POOLS.bye, rng, {}, "See you! 👋") }));
"""


@needs_node
def test_the_lines_are_a_fixed_english_table(tmp_path):
    out = run_node(tmp_path, LINES)
    assert sorted(out["pools"]) == sorted(["point", "pointAgainst", "cheer", "final", "lose", "walkover", "called", "watch", "bye"])
    for pool, lines in out["pools"].items():
        assert lines, pool
        for line in lines:
            assert not re.search(r"\{(room|sala|nome)\}", line), line
            assert not PORTUGUESE.search(line), line
            assert not re.search(r"[\xe0-\xff]", line), line
    assert out["filled"] == "Go, Ada!" and out["dropped"] is None and out["score"] == "5 to 3!"
    assert "{" not in out["picked"], "a line that needs a name is skipped when none is given"
    assert out["avoid"] in ("Good luck! 🍀", "Catch you later! 👋"), "the line that was just said is avoided"


# ---- 15. the decor from the placed props

DECOR = r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { decorOf, occludersOf } from "@JS@/app/dress.js";
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "marketing", desks: 1 }]);
const out = {};
const map = decorOf("christmas", plan);
const list = occludersOf("christmas", plan);
out.keys = [...map.keys()].sort();
out.equal = plan.rooms.every((room, ri) => {
  if (room.role !== "area" || room.key === null) return true;
  const o = list.find((x) => x.id === `prop:${ri}:0`);
  const m = map.get(room.key);
  return Boolean(o) && m.x === o.x && m.y === o.y && m.w === o.buf.w && m.h === o.buf.h && m.foot === o.ay;
});
out.none = decorOf(null, plan).size;
out.unknown = decorOf("no-such-dress", plan).size;
console.log(JSON.stringify(out));
"""


@needs_node
def test_decor_comes_from_the_placed_props(tmp_path):
    out = run_node(tmp_path, DECOR)
    assert out["keys"] == ["design", "marketing"], "one box per area room with a key"
    assert out["equal"] is True, "each is the bounds of the room's first placed prop (the occluder `prop:<room>:0`), foot line included"
    assert out["none"] == 0 and out["unknown"] == 0, "with no dress there is no decor"


FORCE = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const world = JSON.parse(JSON.stringify(NORTHWIND_WORLD));
const clara = world.figures.find((f) => f.id === "clara");
clara.drawn = { pose: "stand", dir: "down", at: { x: 200, y: 200 } };
const dora = JSON.parse(JSON.stringify(clara));
dora.id = "dora"; dora.name = "Dora"; dora.drawn.at = { x: 264, y: 200 };
for (const f of [clara, dora]) { f.drawn.wander = true; f.roomId = "design"; }
world.figures.push(dora);
const spot = (id, x, dir) => ({ id, kind: "talk", group: "g", areaId: "break", tx: 0, ty: 0, dir, seated: false, x, y: clara.drawn.at.y + 40, depth: clara.drawn.at.y + 40 });
world.idleSpots = [spot("t1", clara.drawn.at.x + 20, "right"), spot("t2", clara.drawn.at.x + 40, "left")];
const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
Object.defineProperty(w.el, "isConnected", { get: () => true });
w.set(world);
for (let i = 0; i < 3; i++) tick(100);   // the director meets the figures on its first frames
const out = { forced: w.forceIdle("talk", ["clara", "dora"]), none: w.forceIdle("talk", ["nobody", "dora"]) };
const seen = [false, false];
for (let i = 0; i < 40; i++) {
  tick(100);
  [...w.stage.actors.values()].filter((a) => a.id === "clara" || a.id === "dora").forEach((a, k) => { if (a.target.x !== a.castAt.x || a.target.y !== a.castAt.y || a.say !== null || a.act !== null) seen[k] = true; });
}
out.moved = seen;
out.dbg = [frames.length, w.stage.stats(), [...w.stage.actors.values()].map((a) => [a.id, a.wander, a.room, a.onTrip])];
console.log(JSON.stringify(out));
"""


@needs_node
def test_forceidle_starts_a_talk_among_two_idle_figures_of_the_screen(tmp_path):
    from test_interface_blocks import DEMO, run_node as run_blocks_node
    out = run_blocks_node(tmp_path, FORCE.replace("@DEMO@", DEMO.as_uri()))
    assert out["forced"] is True and out["none"] is False, "the hook reaches the director with the screen's own figures and spots"
    assert any(out["moved"]), out["dbg"]


@needs_node
def test_the_first_homes_are_spread_over_the_room_and_none_touch(tmp_path):
    out = run_node(tmp_path, r"""
import { planBuilding } from "@JS@/office/building/plan.js";
const out = {};
for (const areas of [[{ key: "design", desks: 1 }], [{ key: "design", desks: 1 }, { key: "marketing", desks: 1 }]]) {
  const homes = planBuilding(areas).idle;
  const res = [];
  for (let n = 2; n <= 12; n++) {
    const first = homes.slice(0, n);
    const touch = first.some((a, i) => first.some((b, j) => i < j && Math.abs(a.tx - b.tx) + Math.abs(a.ty - b.ty) <= 1));
    res.push([n, touch, new Set(first.map((h) => h.ty)).size]);
  }
  out[areas.length] = res;
}
console.log(JSON.stringify(out));
""")
    for res in out.values():
        assert all(touch is False for _, touch, _ in res), "no two idle figures' homes are side by side"
        assert all(rows >= 2 for n, _, rows in res if n >= 3), "three idle figures never stand in one row along the wall"
