"""Tests of the guided tour's model and mount (package C-9 of the new interface, and TOUR-STEPS): `interface/js/app/models/tour.js` and
`interface/js/app/mount/tour.js`, SCREEN-25 and FLOW-31 steps 3 to 5.

The model: every part of the setup guide has a tour of named targets in the page's own words; a part's tour always starts at its first step; Back and Next
move within it, the last step's Next is Finish; starting resolves each step against the project, the agent, the platform and the person's permissions, so
the count is that of the steps left. The mount runs under Node over the blocks' fake document, in a frame built as a base builds it (the prelude of
`test_interface_app_settings.py`): a step opens the read-only place its element lives in with `replace`, waits for the page to draw it, and lights the
element in the tour's layer; a world step moves the camera first; a hidden list is shown for its step and closed by the next; a missing element takes its
fallback or is passed over; Finish, Close and Escape end the tour, tell the guide that started it and put the route back on it; leaving the route ends it
without opening the guide. A tour reads and writes nothing.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_tour.py
"""
from __future__ import annotations

import re

from test_interface_app_settings import JS_APP, PID, mount_prelude, node
from test_interface_blocks import INTERFACE, needs_node
from test_interface_files import strip_js

STEPS = r"""[{ text: "The inbox counts what waits for you.", target: "top.inbox" }, { text: "Press it to answer the oldest first.", target: "top.inbox" }]"""

# the page's parts of the setup guide, in the order of the guide's words
PART_IDS = ["project", "areas", "agents", "channels", "integrations", "sources", "phone-pairing", "profiles", "delegations", "autonomous-mode", "agent-chains"]


@needs_node
def test_a_tour_starts_at_its_first_step_and_moves_within_its_steps(tmp_path):
    out = node(tmp_path, r"""
import { TOURS, stepsOf, startTour, nextStep, backStep, isLast, stepModel } from "@JS@/app/models/tour.js";
import { TABS } from "@JS@/blocks/guide-model.js";
const STEPS = """ + STEPS + r""";
const ids = { project: "@PID@", agent: "ada", platform: "telegram" };
const can = () => true;
const t0 = startTour("sources", STEPS, ids, can);
const t1 = nextStep(t0);
console.log(JSON.stringify({
  every: TABS.flatMap((t) => t.ids).map((id) => stepsOf(id) !== null), tours: Object.keys(TOURS).sort(), tabs: TABS.flatMap((t) => t.ids).sort(),
  given: stepsOf("sources", { sources: STEPS }).length, none: stepsOf("something-new"),
  empty: [startTour("sources", [], ids, can), startTour("sources", null, ids, can),
    startTour("sources", [{ text: "", target: "top.inbox" }, { text: "x", target: "elsewhere" }], ids, can)],
  first: stepModel(t0), last: [isLast(t0), isLast(t1)], second: stepModel(t1), past: stepModel(nextStep(t1)).step, back: stepModel(backStep(t1)).step,
  before: stepModel(backStep(t0)).step, kept: t0.at, floor: stepModel(t1, false).back }));
""".replace("@PID@", PID))
    assert out["every"] == [True] * 11 and out["tours"] == out["tabs"] and len(out["tours"]) == 11, "every part of the guide has a tour"
    assert out["given"] == 2 and out["empty"] == [None, None, None], "a part with no usable step has no tour"
    assert out["none"] is None, "a part the page has no tour for has none"
    assert out["first"] == {"step": 1, "count": 2, "text": "The inbox counts what waits for you.", "target": "top.inbox", "back": False}
    assert out["last"] == [False, True] and out["second"]["step"] == 2 and out["past"] == 2 and out["back"] == 1 and out["before"] == 1
    assert out["second"]["back"] is True and out["floor"] is False, "Back is off on the first step shown, whatever its number"
    assert out["kept"] == 0, "a move gives a new state; the tour started from keeps its step"


@needs_node
def test_every_part_has_a_tour_of_named_targets_in_plain_words(tmp_path):
    out = node(tmp_path, r"""
import { TOURS, NEEDS } from "@JS@/app/models/tour.js";
import { TARGETS } from "@JS@/screens/guided_tour.js";
import { WORDS } from "@JS@/app/models/guide.js";
const texts = [];
const targets = [];
for (const steps of Object.values(TOURS)) for (const s of steps) {
  texts.push(s.text, ...(s.fallback ? [s.fallback.text] : []));
  targets.push(s.target, ...(s.fallback ? [s.fallback.target] : []));
}
console.log(JSON.stringify({ texts, targets, needs: Object.keys(NEEDS).sort(), screen: Object.keys(TARGETS).sort(), order: Object.keys(WORDS),
  counts: Object.keys(WORDS).map((id) => TOURS[id].length), fallbacks: Object.values(TOURS).flat().filter((s) => s.fallback).length, keys: Object.keys(TOURS) }));
""")
    for text in out["texts"]:
        assert text and len(text) <= 140 and text.endswith("."), f"a step's words are short and end with a full stop: {text!r}"
        assert not re.search(r"\b(demo|click|simply)\b", text, re.I), f"plain words: {text!r}"
        assert "'" not in text, f"the page's words use the curly apostrophe: {text!r}"
    assert len(out["texts"]) == 29 and len(set(out["texts"])) == 29
    assert set(out["targets"]) <= set(out["needs"]), "every target of a tour is a name the model knows"
    assert out["needs"] == out["screen"], "the model's names are the screen's closed list"
    assert out["keys"] == out["order"] and out["counts"] == [2, 2, 2, 3, 2, 3, 2, 2, 2, 2, 3] and out["fallbacks"] == 4


@needs_node
def test_hash_of_each_opening_is_a_route_of_the_page(tmp_path):
    out = node(tmp_path, r"""
import * as routes from "@JS@/app/routes.js";
import { hashOf } from "@JS@/app/models/tour.js";
const ids = { project: "@PID@", agent: "ada", platform: "telegram" };
const at = (opens, over = {}) => hashOf(opens, { ...ids, ...over });
const parsed = (h) => { const r = routes.parse(h); return [r.name, r.project === ids.project, r.kind || r.tab || r.agent || null, r.id || null]; };
console.log(JSON.stringify({
  building: parsed(at({ at: "building" })), archive: parsed(at({ at: "archive" })), channel: parsed(at({ at: "channel" })),
  connections: parsed(at({ at: "connections" })), agent: parsed(at({ at: "agent", tab: "Profile" })),
  nothing: [at({ at: "channel" }, { platform: null }), at({ at: "agent" }, { agent: null }), at({ at: "agent" }, { agent: "../x" }), at({ at: "building" }, { project: "nope" }),
    at({ at: "channel" }, { platform: "Bad Name" })],
  raw: [at({ at: "building" }), at({ at: "archive" }), at({ at: "channel" }), at({ at: "connections" }), at({ at: "agent" })],
}));
""".replace("@PID@", PID))
    assert out["building"][:2] == ["building", True] and out["archive"][:2] == ["object", True] and out["channel"][:2] == ["object", True]
    assert out["connections"][:2] == ["control", True] and out["agent"][:2] == ["agent", True]
    assert out["nothing"] == [None] * 5, "a route that cannot be built is none"
    assert out["raw"] == [f"#/p/{PID}", f"#/p/{PID}/object/archive/sources", f"#/p/{PID}/object/channel/telegram", f"#/p/{PID}/control/connections",
                          f"#/p/{PID}/agent/ada"]


@needs_node
def test_the_start_resolves_each_step_and_counts_what_is_left(tmp_path):
    out = node(tmp_path, r"""
import { TOURS, startTour, stepModel, nextStep } from "@JS@/app/models/tour.js";
const ids = { project: "@PID@", agent: "ada", platform: "telegram" };
const some = (can, over = {}, id = "sources") => startTour(id, TOURS[id], { ...ids, ...over }, can);
const shape = (t) => (t ? t.steps.map((s) => [s.target, s.fallback ? s.fallback.target : null]) : null);
const sources = some((op) => op !== "source-add");
const noPlatform = some(() => true, { platform: null }, "channels");
console.log(JSON.stringify({
  channels: shape(some(() => true, {}, "channels")), noPlatform: shape(noPlatform), noPlatformLast: stepModel(nextStep(noPlatform)),
  sources: shape(sources), allowed: shape(some(() => true)), finish: stepModel(nextStep(sources)),
  noAgent: some(() => true, { agent: null }, "profiles"), chains: shape(some(() => true, { platform: null }, "agent-chains")),
  delegations: shape(some(() => true, { agent: null }, "delegations")), bare: shape(some(() => true, { agents: false }, "agents")),
  areas: shape(some(() => true, { agents: false }, "areas")), unknown: shape(some(() => true, { agents: null }, "agents")),
}));
""".replace("@PID@", PID))
    assert out["channels"] == [["world.reception", None], ["channel.details", "list.card"], ["channel.senders", None]]
    assert out["noPlatform"] == [["world.reception", None], ["list.card", None]], "with no platform the channels tour has 2 steps, the second its fallback"
    assert out["noPlatformLast"]["step"] == 2 and out["noPlatformLast"]["count"] == 2
    assert out["noPlatformLast"]["text"] == "Each messaging app that is set up is listed under Places.", "true with and without the platforms read"
    assert out["sources"] == [["world.archive", None], ["archive.sources", None]] and out["finish"]["step"] == 2 and out["finish"]["count"] == 2, \
        "without the write permission the sources tour has 2 steps and Finish is on the second"
    assert out["allowed"] == [["world.archive", None], ["archive.sources", None], ["archive.new", None]]
    assert out["noAgent"] is None, "the profiles tour with no agent does not start"
    assert out["chains"] == [["drawer.chains", None], ["control.holders", None]], "the agent-chains tour drops its senders step with no platform"
    assert out["delegations"] == [["world.figure", "list.card"]], "the delegations tour with no agent keeps its first step only"
    assert out["bare"] == [["world.marker", None], ["list.card", None]] and out["areas"] == [["list.card", None], ["world.marker", None]], \
        "the page knows no area has an agent: the markers are lit at once"
    assert out["unknown"] == [["world.figure", "world.marker"], ["list.card", None]], "before the list is read a step is tried as written"


FRAMES = r"""
globalThis.requestAnimationFrame = (fn) => { queue.push(fn); return queue.length; };
globalThis.cancelAnimationFrame = () => {};
"""


def run(body: str, hash_: str = "", layout: str = "desk", clock: bool = False) -> str:
    """A mount test: the prelude on `hash_` (the guide's route by default) and the helpers every mount test below uses. With `clock` the animation frames are
    a queue the test runs (`frames(ms)`), as the page's are; without it the screen takes one synchronous measure per `set`."""
    return (mount_prelude(hash_ or f"#/p/{PID}/guide", layout) + r"""
const log = [];
let queue = [];
""" + (FRAMES if clock else "") + r"""
let now = 0;
// run the frames pending now, at a time `ms` later
const frames = (ms = 16) => { now += ms; const run = queue; queue = []; run.forEach((fn) => fn(now)); };
const over = {
  can: () => true,
  showRoom: (room) => { log.push(["showRoom", room]); return true; },
  showAgent: (agent) => { log.push(["showAgent", agent]); return true; },
  setListOpen: (open) => { log.push(["list", open]); return true; },
  showTab: (agent, tab) => { log.push(["tab", agent, tab]); return true; },
};
const layer = () => walk(frame.el).find((n) => n.cls().includes("wb-scr-25-layer"));
const bubble = () => walk(frame.el).find((n) => n.cls().includes("wb-blk-tour-bubble"));
const btn = (word) => walk(bubble()).find((n) => n.tagName === "BUTTON" && n.textContent === word);
const closeTour = () => walk(bubble()).find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close").click();
const words = () => walk(bubble()).find((n) => n.cls().includes("wb-blk-tour-text")).textContent;
const count = () => walk(bubble()).find((n) => n.cls().includes("wb-blk-tour-count")).textContent;
const mk = (tag, attrs = {}) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
// the world's elements stand in the focused building's container (the finders look there only)
const building = mk("div", { "data-project": "PIDVALUE" });
frame.el.append(building);
const put = (node) => { building.append(node); return node; };
const section = (label) => { const n = mk("section", { "aria-label": label }); n.append(mk("h2")); return n; };
const panel = (...nodes) => { const n = mk("div"); n.append(...nodes); frame.setOverlay(n, "drawer"); return n; };
const route = (h) => { hash = h; draw(over); };
const replaces = () => calls.filter((c) => c[0] === "replace").map((c) => c[1]);
""" + body).replace("PIDVALUE", PID)


@needs_node
def test_the_tour_runs_over_the_frame_and_its_end_tells_the_guide(tmp_path):
    out = node(tmp_path, run(r"""
const STEPS = """ + STEPS + r""";
const ended = [];
const early = tourPart.startTour({ part: "sources", steps: STEPS, onEnd: (p) => ended.push(p) });
draw(over);
const none = tourPart.startTour({ part: "sources", steps: [] });
const started = tourPart.startTour({ part: "sources", steps: STEPS, onEnd: (p) => ended.push(p) });
const afterStart = replaces();
route(`#/p/${PID}`);
const spot = layer().children[0];
const at = () => ({ name: bubble().attrs["aria-label"], text: words(), back: "disabled" in btn("Back").attrs, next: (btn("Next") || btn("Finish")).textContent });
const one = { ...at(), layers: parts.tour.layers(), on: frame.el.cls().includes("wb-scr-25-on") };
btn("Next").click();
const two = at();
draw(over);
const kept = layer().children[0] === spot;
const inLayer = { layer: layer().parent === frame.el, overlay: frame.overlay.children.length };
btn("Finish").click();
console.log(JSON.stringify({ early, none, started, afterStart, one, two, kept, inLayer, ended, after: parts.tour.layers(), layerGone: layer() === undefined,
  overlay: frame.overlay.children.length, on: frame.el.cls().includes("wb-scr-25-on"), calls }));
"""))
    assert out["early"] is False and out["none"] is False and out["started"] is True
    assert out["afterStart"] == [f"#/p/{PID}"], "the first step's route is opened in place of the guide's"
    assert out["one"] == {"name": "Tour, step 1 of 2", "text": "The inbox counts what waits for you.", "back": True, "next": "Next",
                          "layers": [{"kind": "tour"}], "on": True}, "the first step: Back disabled, the tour the first layer Escape closes"
    assert out["two"] == {"name": "Tour, step 2 of 2", "text": "Press it to answer the oldest first.", "back": False, "next": "Finish"}
    assert out["kept"] is True, "a draw of the page under the same step leaves the spotlight in place"
    assert out["inLayer"] == {"layer": True, "overlay": 0}, "the spotlight stands in the tour's layer, and the frame's overlay is left as it was"
    assert out["ended"] == ["sources"] and out["after"] == [] and out["layerGone"] is True and out["on"] is False, \
        "Finish ends the tour, takes its layer away and tells the guide which part it toured"
    assert out["calls"] == [["replace", f"#/p/{PID}"], ["replace", f"#/p/{PID}/guide"]], "the tour opens a route with replace and goes back to the guide; it calls no client function"


@needs_node
def test_the_tour_takes_a_channel_only_from_the_platforms_read(tmp_path):
    out = node(tmp_path, run(r"""
const listOf = (places) => ({ chrome: { ...ctxOf().chrome, list: { state: "ready", projects: [{ id: PID, name: "Site", areas: [], places }] } } });
const step = { target: "channel.details", text: "Details.", fallback: { target: "list.card", text: "Listed." } };
const opened = (places) => {
  calls.length = 0;
  const over_ = { ...over, ...listOf(places) };
  draw(over_);
  tourPart.startTour({ part: "channels", steps: [step] });
  const found = replaces();
  parts.tour.escape({ step: "dialog", kind: "tour" });
  return found;
};
const row = { key: "channel-telegram", name: "Telegram" };
console.log(JSON.stringify({ unread: opened([{ ...row, unread: true }]), read: opened([row]) }));
"""))
    assert not any("/object/channel/" in h for h in out["unread"]), "a list that only names the running apps opens no channel panel"
    assert f"#/p/{PID}/object/channel/telegram" in out["read"]


@needs_node
def test_the_tours_bubble_draws_the_owl(tmp_path):
    out = node(tmp_path, run(r"""
const STEPS = """ + STEPS + r""";
draw(over);
tourPart.startTour({ part: "sources", steps: STEPS });
route(`#/p/${PID}`);
const avatar = walk(bubble()).find((n) => n.cls().includes("wb-blk-avatar"));
console.log(JSON.stringify(avatar.children.map((c) => [c.tagName, c.attrs.class])));
"""))
    assert out[0] == ["CANVAS", "wb-blk-avatar-art wb-blk-bust"], "the owl's art, not the empty square"


@needs_node
def test_escape_or_leaving_the_route_ends_the_tour(tmp_path):
    out = node(tmp_path, run(r"""
const STEPS = """ + STEPS + r""";
const ended = [];
draw(over);
const start = (part) => { tourPart.startTour({ part, steps: STEPS, onEnd: (p) => ended.push(p) }); route(`#/p/${PID}`); };
start("sources");
const phone = { layers: parts.tour.layers(), layer: layer().parent === frame.el };
const other = parts.tour.escape({ step: "dialog", kind: "popover" });
const mine = parts.tour.escape({ step: "dialog", kind: "tour" });
start("profiles");
const key = fire(bubble(), "keydown", keyEvent(bubble()));
start("agents");
const told = ended.length;
hash = `#/p/${PID}/control/connections`;          // the browser's Back, a link: a route the tour did not open
draw(over);
const left = parts.tour.layers();
start("areas");
parts.tour.dispose();
console.log(JSON.stringify({ phone, other, mine, key: key.defaultPrevented, told, left, ended, disposed: layer() === undefined,
  again: tourPart.startTour({ part: "areas", steps: STEPS }), calls: calls.filter((c) => c[0] !== "replace" || !c[1].endsWith("/guide")) }));
""", layout="phone"))
    assert out["phone"] == {"layers": [{"kind": "tour"}], "layer": True}
    assert out["other"] is False and out["mine"] is True, "the shell's Escape for the tour ends it"
    assert out["key"] is True, "an Escape in the bubble ends the tour and only the tour"
    assert out["left"] == [], "leaving the route the tour opened ends it"
    assert out["ended"] == ["sources", "profiles"], "the guide is told of Escape and Close; leaving the route and the page's dispose tell it nothing"
    assert out["disposed"] is True and out["again"] is False
    assert [c for c in out["calls"] if c[0] != "replace"] == [], "no client function and no route but replace"


@needs_node
def test_a_world_step_moves_the_camera_and_a_panel_step_waits_for_its_route(tmp_path):
    out = node(tmp_path, run(r"""
const steps = [{ text: "The Archive keeps this project’s sources.", target: "world.archive" }, { text: "Sources lists this project’s sources.", target: "archive.sources" }];
put(mk("div", { "data-room": "place:archive" }));
put(mk("div", { "data-agent": "planning" }));
put(mk("div", { "data-agent": "ada" }));
draw(over);
tourPart.startTour({ part: "sources", steps });
route(`#/p/${PID}`);
const atFirst = { text: words(), log: [...log] };
btn("Next").click();
// the replace was asked; before the page draws it, the section is not lit
const body = panel(section("Sources"));
const before = { text: words(), replaces: replaces() };
route(`#/p/${PID}/object/archive/sources`);
const after = { text: words(), count: count() };
btn("Finish").click();
const agents = [{ text: "An agent works.", target: "world.figure" }];
tourPart.startTour({ part: "agents", steps: agents });
route(`#/p/${PID}`);
console.log(JSON.stringify({ atFirst, before, after, log, replaces: replaces() }));
"""))
    assert out["atFirst"]["text"] == "The Archive keeps this project’s sources." and ["showRoom", "place:archive"] in out["atFirst"]["log"]
    assert out["before"] == {"text": "The Archive keeps this project’s sources.", "replaces": [f"#/p/{PID}", f"#/p/{PID}/object/archive/sources"]}, \
        "the panel's step waits for its route to be drawn: the earlier step stays lit"
    assert out["after"] == {"text": "Sources lists this project’s sources.", "count": "2 of 2"}
    assert ["showAgent", "ada"] in out["log"] and ["showAgent", "planning"] not in out["log"], "a figure step moves the camera to the first agent that is not the owl"


@needs_node
def test_a_missing_element_shows_its_fallback_or_is_passed_over(tmp_path):
    out = node(tmp_path, run(r"""
const steps = [{ text: "The list.", target: "list.card" },
  { text: "Each area is a room.", target: "world.area", fallback: { text: "No area has an agent yet.", target: "world.marker" } }];
put(mk("span", { class: "wb-scr-03-marker" }));
draw(over);
tourPart.startTour({ part: "areas", steps });
route(`#/p/${PID}`);
frames(0);
btn("Next").click();
route(`#/p/${PID}`);
frames(100);
const waiting = words();
frames(1600);
frames(16);
const fallback = { text: words(), count: count() };

// a step with no fallback, in the middle: Next passes over it, Back too
const chain = [{ text: "One.", target: "top.inbox" }, { text: "Two.", target: "world.reception" }, { text: "Three.", target: "top.project" }];
closeTour();
route(`#/p/${PID}/guide`);
tourPart.startTour({ part: "agent-chains", steps: chain });
route(`#/p/${PID}`);
frames(0);
const one = words();
btn("Next").click();
frames(100);
frames(1600);
frames(16);
const three = { text: words(), count: count() };
btn("Back").click();
frames(100);
frames(1600);
frames(16);
const back = words();
console.log(JSON.stringify({ waiting, fallback, one, three, back }));
""", clock=True))
    assert out["waiting"] == "The list.", "while the element is missing the earlier step stays"
    assert out["fallback"] == {"text": "No area has an agent yet.", "count": "2 of 2"}, "after 1.5 s the step shows its fallback"
    assert out["one"] == "One." and out["three"] == {"text": "Three.", "count": "3 of 3"}, "a missing step with no fallback is passed over"
    assert out["back"] == "One.", "Back passes over it too"


@needs_node
def test_a_world_element_gone_for_one_frame_after_a_camera_level_change_does_not_skip_its_step(tmp_path):
    # on the phone a zoom across a level reads the figure off the screen for one frame, long after the step's first wait: the step stays (CW5b review M2)
    out = node(tmp_path, run(r"""
const steps = [{ text: "An agent works.", target: "world.figure" }, { text: "The reception.", target: "world.reception" }];
put(mk("div", { "data-room": "reception" }));
const ada = put(mk("div", { "data-agent": "ada" }));
draw(over);
tourPart.startTour({ part: "agents", steps });
route(`#/p/${PID}`);
frames(0);
frames(1600);
frames(16);
const before = { text: words(), count: count() };
ada.remove();                  // the zoom's transient frame: the container is placed a frame after the camera
frames(16);
building.append(ada);          // and it is back the next frame
frames(16);
frames(100);
frames(1600);
const after = { text: words(), count: count() };
// an element that stays gone is still given up after the wait, counted from when it was last seen
ada.remove();
frames(16);
frames(1600);
frames(16);
const gone = { text: words(), count: count() };
console.log(JSON.stringify({ before, after, gone }));
""", layout="phone", clock=True))
    assert out["before"] == {"text": "An agent works.", "count": "1 of 2"}
    assert out["after"] == out["before"], "one missing frame after the step was settled does not skip it"
    assert out["gone"] == {"text": "The reception.", "count": "2 of 2"}, "a figure that stays gone is passed over once the wait has run from when it was last seen"


@needs_node
def test_back_onto_a_missing_first_step_returns_to_the_step_it_came_from(tmp_path):
    out = node(tmp_path, run(r"""
const steps = [{ text: "The reception.", target: "world.reception" }, { text: "The inbox.", target: "top.inbox" }];
draw(over);
tourPart.startTour({ part: "project", steps });
route(`#/p/${PID}`);
frames(0);
frames(1600);
frames(16);
const second = { text: words(), count: count(), back: "disabled" in btn("Back").attrs };
const early = put(mk("div", { "data-room": "reception" }));
btn("Back").click();
const still = words();
early.remove();
closeTour();

// step 1 shown, then removed after Next: Back passes over it and returns to step 2
route(`#/p/${PID}/guide`);
const room = put(mk("div", { "data-room": "reception" }));
tourPart.startTour({ part: "project", steps });
route(`#/p/${PID}`);
frames(0);
const one = { text: words(), back: "disabled" in btn("Back").attrs };
btn("Next").click();
frames(0);
const two = { text: words(), back: "disabled" in btn("Back").attrs };
room.remove();
btn("Back").click();
frames(100);
frames(1600);
frames(16);
console.log(JSON.stringify({ second, still, one, two, again: words() }));
""", clock=True))
    assert out["second"] == {"text": "The inbox.", "count": "2 of 2", "back": True}, "step 1 missing at the start: step 2 shows with Back disabled"
    assert out["still"] == "The inbox.", "Back never goes before the first step shown"
    assert out["one"]["back"] is True and out["two"] == {"text": "The inbox.", "back": False}
    assert out["again"] == "The inbox.", "Back onto a step that is gone returns to the step it came from"


@needs_node
def test_next_moves_on_after_a_back_that_bounced_off_a_missing_step(tmp_path):
    out = node(tmp_path, run(r"""
const steps = [{ text: "The reception.", target: "world.reception" }, { text: "The inbox.", target: "top.inbox" }, { text: "The project.", target: "top.project" }];
draw(over);
const room = put(mk("div", { "data-room": "reception" }));
tourPart.startTour({ part: "project", steps });
route(`#/p/${PID}`);
frames(0);
btn("Next").click();
frames(0);
const two = words();
room.remove();
btn("Back").click();
frames(100); frames(1600); frames(16); frames(16);
const bounced = { text: words(), count: count() };
btn("Next").click();
frames(16); frames(16);
const afterNext = { text: words(), count: count() };
console.log(JSON.stringify({ two, bounced, afterNext, layers: parts.tour.layers() }));
""", clock=True))
    assert out["two"] == "The inbox."
    assert out["bounced"] == {"text": "The inbox.", "count": "2 of 3"}, "Back onto a step that is gone returns to the step it came from"
    assert out["afterNext"] == {"text": "The project.", "count": "3 of 3"}, "and Next is not stuck: the step the tour came back to is reported shown again"


@needs_node
def test_a_hidden_list_is_shown_for_its_step_and_closed_by_the_next_step(tmp_path):
    out = node(tmp_path, run(r"""
const steps = [{ text: "The list.", target: "top.inbox" }, { text: "The list again.", target: "list.card" }, { text: "The inbox.", target: "top.inbox" }];
draw(over);
tourPart.startTour({ part: "agents", steps });
route(`#/p/${PID}`);
const atOne = [...log];
btn("Next").click();
const atTwo = [...log];
btn("Next").click();
const atThree = [...log];
btn("Finish").click();
// a list open before the tour is never closed: the hook says it did not change the state
log.length = 0;
const kept = { ...over, setListOpen: (open) => { log.push(["list", open]); return false; } };
draw(kept);
tourPart.startTour({ part: "agents", steps });
hash = `#/p/${PID}`; draw(kept);
btn("Next").click();
btn("Next").click();
btn("Finish").click();
console.log(JSON.stringify({ atOne, atTwo, atThree, log, end: log.length }));
"""))
    assert out["atOne"] == [] and out["atTwo"] == [["list", True]], "the list is shown for the step that needs it"
    assert out["atThree"] == [["list", True], ["list", False]], "and closed again by the next step that does not"
    assert out["log"] == [["list", True]], "a list open before the tour is asked for, never closed"


@needs_node
def test_a_drawer_step_asks_the_drawer_for_its_tab_until_it_answers(tmp_path):
    out = node(tmp_path, run(r"""
let answer = false;
const drawer = { ...over, showTab: (agent, tab) => { log.push(["tab", agent, tab, answer]); return answer; } };
const steps = [{ text: "Settings holds how this agent works.", target: "drawer.tab-settings" }, { text: "Autonomous work shows its warning.", target: "drawer.autonomy" }];
draw(drawer);
tourPart.startTour({ part: "autonomous-mode", steps, agent: "ada" });
hash = `#/p/${PID}/agent/ada`;
const tablist = mk("div", { role: "tablist", "aria-label": "Agent drawer" });
const tab = mk("button", { role: "tab" });
tab.append("Settings");
tablist.append(tab);
panel(tablist, section("Autonomous work"));
draw(drawer);
const waiting = { calls: log.length, layer: layer() === undefined || layer().children[0].hidden };
answer = true;
draw(drawer);
const lit = { text: words(), tab: log[log.length - 1] };
const before = log.length;
btn("Next").click();
console.log(JSON.stringify({ waiting, lit, text: words(), log, added: log.length - before }));
"""))
    assert out["log"][0][:3] == ["tab", "ada", "Settings"] and out["waiting"]["layer"] is True, "the tour asks until the drawer answers, and lights nothing meanwhile"
    assert out["lit"]["text"] == "Settings holds how this agent works." and out["lit"]["tab"] == ["tab", "ada", "Settings", True]
    assert out["text"] == "Autonomous work shows its warning." and out["added"] == 1, "two steps on one route apply the second tab without a draw"


@needs_node
def test_the_tour_asks_for_nothing_the_page_does_not_hold(tmp_path):
    out = node(tmp_path, run(r"""
// a context with none of the hooks (the shell's first literal): the tour runs without them
put(mk("div", { "data-room": "place:archive" }));
draw();
tourPart.startTour({ part: "sources", steps: [{ text: "The Archive.", target: "world.archive" }, { text: "The list.", target: "list.card" }] });
route(`#/p/${PID}`);
btn("Next").click();
const text = words();
btn("Finish").click();
console.log(JSON.stringify({ text, calls }));
"""))
    assert out["text"] == "The list." and [c for c in out["calls"] if c[0] != "replace"] == []


# --- what the tour never does --------------------------------------------------------------------------------------------------------


def test_the_tour_module_and_its_model_name_no_client_storage_timer_or_scroll():
    forbidden = ["api.", "reads.", "fetch(", "Storage", "setTimeout", "setInterval", "ctx.go(", "scrollIntoView"]
    for path in (JS_APP / "mount" / "tour.js", JS_APP / "models" / "tour.js", INTERFACE / "js" / "screens" / "guided_tour.js"):
        code = strip_js(path.read_text(encoding="utf-8"))
        for word in forbidden:
            assert word not in code, f"{path.name} holds {word!r}: a tour reads nothing, sends nothing, stores nothing and sets no timer"
    mount = strip_js((JS_APP / "mount" / "tour.js").read_text(encoding="utf-8"))
    assert "ctx.replace(" in mount, "the tour opens its routes in place of the current one"
