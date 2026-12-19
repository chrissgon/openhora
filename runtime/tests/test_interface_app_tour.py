"""Tests of the guided tour's model and mount (package C-9 of the new interface): `interface/js/app/models/tour.js` and
`interface/js/app/mount/tour.js`, SCREEN-25 and FLOW-31 steps 3 to 5.

The model: a part's tour always starts at its first step, Back and Next move within it, the last step's Next is Finish; a part with no step has no
tour, and no part has steps yet (the steps are page words not written, onboarding OPEN-1). The mount runs under Node over the blocks' fake document,
in a frame built as a base builds it (the prelude of `test_interface_app_settings.py`), with steps the test gives: the spotlight and the bubble stand
in the frame's overlay; Finish, Close and Escape end the tour and tell the guide that started it; leaving the route ends it. A tour reads and writes
nothing.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_tour.py
"""
from __future__ import annotations

from test_interface_app_settings import PID, mount_prelude, node
from test_interface_blocks import needs_node

STEPS = r"""[{ text: "The inbox counts what waits for you.", target: "inbox" }, { text: "Press it to answer the oldest first.", target: "inbox" }]"""


@needs_node
def test_a_tour_starts_at_its_first_step_and_moves_within_its_steps(tmp_path):
    out = node(tmp_path, r"""
import { TOURS, stepsOf, startTour, nextStep, backStep, isLast, stepModel } from "@JS@/app/models/tour.js";
import { TABS } from "@JS@/blocks/guide-model.js";
const STEPS = """ + STEPS + r""";
const t0 = startTour("sources", STEPS);
const t1 = nextStep(t0);
console.log(JSON.stringify({
  none: TABS.flatMap((t) => t.ids).map((id) => stepsOf(id)), tours: Object.keys(TOURS), given: stepsOf("sources", { sources: STEPS }).length,
  empty: [startTour("sources", []), startTour("sources", null), startTour("sources", [{ text: "", target: "inbox" }, { text: "x", target: "elsewhere" }])],
  first: stepModel(t0), last: [isLast(t0), isLast(t1)], second: stepModel(t1), past: stepModel(nextStep(t1)).step, back: stepModel(backStep(t1)).step,
  before: stepModel(backStep(t0)).step, kept: t0.at }));
""")
    assert out["none"] == [None] * 11 and out["tours"] == [], "no part has tour steps yet: the steps are page words not written (onboarding OPEN-1)"
    assert out["given"] == 2 and out["empty"] == [None, None, None], "a part with no usable step has no tour"
    assert out["first"] == {"step": 1, "count": 2, "text": "The inbox counts what waits for you.", "target": "inbox"}
    assert out["last"] == [False, True] and out["second"]["step"] == 2 and out["past"] == 2 and out["back"] == 1 and out["before"] == 1
    assert out["kept"] == 0, "a move gives a new state; the tour started from keeps its step"


@needs_node
def test_the_tour_runs_over_the_frame_and_its_end_tells_the_guide(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + r"""
const STEPS = """ + STEPS + r""";
const ended = [];
const early = tourPart.startTour({ part: "sources", steps: STEPS, onEnd: (p) => ended.push(p) });
draw();
const none = tourPart.startTour({ part: "sources", steps: [] });
const started = tourPart.startTour({ part: "sources", steps: STEPS, onEnd: (p) => ended.push(p) });
const spot = frame.overlay.children[0];
const bubble = walk(frame.overlay).find((n) => n.cls().includes("wb-blk-tour-bubble"));
const btn = (word) => walk(bubble).find((n) => n.tagName === "BUTTON" && n.textContent === word);
const at = () => ({ name: bubble.attrs["aria-label"], text: walk(bubble).find((n) => n.cls().includes("wb-blk-tour-text")).textContent,
  back: "disabled" in btn("Back").attrs, next: (btn("Next") || btn("Finish")).textContent });
const one = { ...at(), layers: parts.tour.layers(), on: frame.el.cls().includes("wb-scr-25-on") };
btn("Next").click();
const two = at();
draw();
const kept = frame.overlay.children[0] === spot;
btn("Finish").click();
console.log(JSON.stringify({ early, none, started, one, two, kept, ended, after: parts.tour.layers(), overlay: frame.overlay.children.length,
  on: frame.el.cls().includes("wb-scr-25-on"), calls }));
""")
    assert out["early"] is False and out["none"] is False and out["started"] is True
    assert out["one"] == {"name": "Tour, step 1 of 2", "text": "The inbox counts what waits for you.", "back": True, "next": "Next",
                          "layers": [{"kind": "tour"}], "on": True}, "the first step: Back disabled, the tour the first layer Escape closes"
    assert out["two"] == {"name": "Tour, step 2 of 2", "text": "Press it to answer the oldest first.", "back": False, "next": "Finish"}
    assert out["kept"] is True, "a draw of the page under the same step leaves the spotlight in place"
    assert out["ended"] == ["sources"] and out["after"] == [] and out["overlay"] == 0 and out["on"] is False, \
        "Finish ends the tour, takes its spotlight away and tells the guide which part it toured"
    assert out["calls"] == [], "a tour reads nothing, sends nothing and opens no route of its own"


@needs_node
def test_escape_or_leaving_the_route_ends_the_tour(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide", layout="phone") + r"""
const STEPS = """ + STEPS + r""";
const ended = [];
draw();
tourPart.startTour({ part: "sources", steps: STEPS, onEnd: (p) => ended.push(p) });
const phone = { layers: parts.tour.layers(), overlay: frame.overlay.children.length };
const other = parts.tour.escape({ step: "dialog", kind: "popover" });
const mine = parts.tour.escape({ step: "dialog", kind: "tour" });
tourPart.startTour({ part: "profiles", steps: STEPS, onEnd: (p) => ended.push(p) });
const bubble = walk(frame.overlay).find((n) => n.cls().includes("wb-blk-tour-bubble"));
const key = fire(bubble, "keydown", keyEvent(bubble));
tourPart.startTour({ part: "agents", steps: STEPS, onEnd: (p) => ended.push(p) });
hash = `#/p/${PID}`;                                // the browser's Back to the building
draw();
const left = parts.tour.layers();
tourPart.startTour({ part: "areas", steps: STEPS, onEnd: (p) => ended.push(p) });
parts.tour.dispose();
console.log(JSON.stringify({ phone, other, mine, key: key.defaultPrevented, left, ended, disposed: frame.overlay.children.length,
  again: tourPart.startTour({ part: "areas", steps: STEPS }), calls }));
""")
    assert out["phone"] == {"layers": [{"kind": "tour"}], "overlay": 1}
    assert out["other"] is False and out["mine"] is True, "the shell's Escape for the tour ends it"
    assert out["key"] is True, "an Escape in the bubble ends the tour and only the tour"
    assert out["left"] == [], "leaving the route the tour started on ends it"
    assert out["ended"] == ["sources", "profiles", "agents", "areas"] and out["disposed"] == 0 and out["again"] is False
    assert out["calls"] == []
