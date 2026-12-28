"""Tests of the follow bar block (UB-07): the bar under the top bar (the request chip and its chevron, previous and next with two or more open requests,
the title link, "n of m steps done", up to three room chips and "+N more"), its steps menu (a dropdown holding a timeline of every step), its keys and
focus, the words of the boards, its rules and its new icon, and its section of the gallery. Offline: Node and the shared fake document, and the
stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_follow_bar.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

DEMO = INTERFACE / "demo"

# Every rule of the UB-07 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 337-346, 358-372, 602-603.
RULES = [
    ('.wb-blk-follow-host', 'position: relative;'),
    ('.wb-blk-follow', 'box-sizing: border-box; display: flex; align-items: center; gap: 8px; height: var(--wb-control-h); padding: 0 8px; overflow: visible; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);'),
    ('.wb-blk-follow-title', 'flex: 1 1 120px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; line-height: 1.5; font-weight: 600; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);'),
    ('.wb-blk-follow-title:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-follow-count', 'flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-req-select', 'display: inline-flex; align-items: center; gap: 4px; flex: none;'),
    ('.wb-blk-req-step', 'box-sizing: border-box; width: 24px; height: 24px; padding: 0; justify-content: center;'),
    ('.wb-blk-req-chip', 'box-sizing: border-box; width: max-content; height: 24px; padding: 0 8px; gap: 4px; font-size: 12px; font-weight: 600;'),
    ('.wb-blk-req-chip[aria-expanded="true"]', 'background-color: var(--wb-tint-selected);'),
    ('.wb-blk-chip-btn', 'box-sizing: border-box; height: 24px; max-width: 200px; min-width: 0; padding: 0 10px; font-size: 12px; cursor: pointer; flex: 0 1 auto;'),
    ('.wb-blk-chip-btn > span', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-chip-static', 'box-sizing: border-box; height: 24px; padding: 0 10px; font-size: 12px; flex: none;'),
    ('.wb-blk-steps-menu', 'position: static; inset: auto; box-sizing: border-box; width: 360px; max-width: 100%; min-width: 0; margin: 0; padding: 8px 12px 12px; background-color: var(--wb-raised); box-shadow: var(--wb-elev);'),
    ('.wb-blk-follow-host > .wb-blk-steps-menu', 'position: absolute; top: calc(100% + 4px); left: 8px; z-index: 2;'),
    ('.wb-blk-steps-head', 'margin: 0 0 8px;'),
    ('.wb-blk-steps', 'margin: 0; padding: 0; list-style: none;'),
    ('.wb-blk-step', 'min-width: 0;'),
    ('.wb-blk-step-text', 'display: flex; flex-direction: column; gap: 2px; flex: 1 1 auto; min-width: 0; color: var(--pui-text); text-decoration: none; border-radius: var(--pui-radius);'),
    ('.wb-blk-step-text:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-step-title', 'white-space: normal; overflow-wrap: anywhere; font-size: 13px; line-height: 1.5; font-weight: 600;'),
    ('.wb-blk-step-sub', 'display: flex; align-items: center; gap: 6px; min-width: 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted);'),
    ('.wb-blk-step-text:hover .wb-blk-name-link', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-step-text:hover .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-sunken);'),
    ('.wb-blk-steps .wb-blk-avatar-mark.is-working', 'background-color: var(--pui-success);'),
    ('.wb-blk-steps-empty', 'margin: 0; font-size: 13px; line-height: 1.5;'),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawing of the failed step's icon (UB-07 board, steps menu), as a file of icons/
CIRCLE_X = '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg>'

# the steps the boards draw: (title, agent, room, state, the agent's state now)
STEPS_JS = """[
  { title: "Write the pricing copy", agent: "Bruno", room: "Marketing", state: "done", agentState: "waiting" },
  { title: "Design the pricing cards", agent: "Clara", room: "Design", state: "done", agentState: "idle" },
  { title: "Build the pricing page", agent: "Ada", room: "Engineering", state: "running", agentState: "working" },
  { title: "Post the pricing launch on Telegram", agent: "Bruno", room: "Marketing", state: "waiting", agentState: "waiting" },
  { title: "Check the live page", agent: "Ada", room: "Engineering", state: "ready", agentState: "working" },
  { title: "Send the launch mail", agent: "Bruno", room: "Marketing", state: "failed", agentState: "waiting" },
]"""

# The boards' words for those six steps, verbatim: the accessible name, the line under the title, the avatar's name, the checkpoint's classes and icon.
STEP_WORDS = [
    ("Write the pricing copy, Bruno, Marketing, done", "Bruno · Marketing", "Bruno, waiting for you", "pui-success pui-soft", "check", "is-waiting"),
    ("Design the pricing cards, Clara, Design, done", "Clara · Design", "Clara, idle", "pui-success pui-soft", "check", "is-idle"),
    ("Build the pricing page, Ada, Engineering, running", "Ada · Engineering", "Ada, working", "pui-theme pui-outline", "activity", "is-working"),
    ("Post the pricing launch on Telegram, Bruno, Marketing, waiting for you", "Bruno · Marketing · waits for you", "Bruno, waiting for you", "pui-warn pui-soft", "circle-alert", "is-waiting"),
    ("Check the live page, Ada, Engineering, ready", "Ada · Engineering", "Ada, working", "pui-muted pui-outline", "clock", "is-working"),
    ("Send the launch mail, Bruno, Marketing, failed", "Bruno · Marketing · failed", "Bruno, waiting for you", "pui-error pui-soft", "circle-x", "is-waiting"),
]


def ub07_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-07 follow bar --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icon ----------------------------------------------------------------------------------------------------


def test_the_follow_bar_rules():
    section = strip_comments(ub07_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(|!important", section)


def test_the_circle_x_icon_is_a_file_and_a_name():
    assert (INTERFACE / "icons" / "circle-x.svg").read_text(encoding="utf-8") == WRAPPER + CIRCLE_X + "\n"
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name in ("circle-x", "check", "activity", "circle-alert", "clock", "chevron-down", "chevron-left", "chevron-right"):
        assert f'"{name}"' in listed, name
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base, name


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    bar = (BLOCKS / "follow-bar.js").read_text(encoding="utf-8")
    model = (BLOCKS / "follow-bar-model.js").read_text(encoding="utf-8")
    assert "<svg" not in bar and "innerHTML" not in bar and "location" not in bar
    assert re.findall(r"""from\s+["']([^"']+)["']""", bar) == ["../dom.js", "../frame/icons.js", "../frame/arrows.js", "./children.js", "./bust.js", "./follow-bar-model.js"]
    assert re.findall(r"""from\s+["']([^"']+)["']""", model) == [] and "document." not in model, "the model is pure"
    assert '"Stop' not in bar, "the docs give the bar no stop control"


# --- the words -----------------------------------------------------------------------------------------------------------------

WORDS = r"""
import * as m from "@JS@/blocks/follow-bar-model.js";
const steps = @STEPS@;
const r = { id: 12, title: "Add the pricing page" };
console.log(JSON.stringify({
  chip: [m.chipName(r, 1, 5), m.chipName(r, 2, 7), m.chipName(r, 1, 0), m.chipName(r, 3, 1)],
  count: [m.countWords(steps.slice(0, 5)), m.countWords(steps), m.countWords([]), m.countWords(steps.slice(0, 7))],
  counts: [0, 1, 2].map((n) => m.countWords(steps.slice(2, 2 + n))).concat([m.countWords(steps.slice(0, 1))]),
  rooms: [m.roomsShown(["Engineering"]), m.roomsShown(["Engineering", "Marketing", "Design", "Support", "Finance"]), m.roomsShown([])],
  room: m.roomWords("Engineering"), more: m.moreWords(2), menu: m.menuWords(r),
  names: steps.map(m.stepName), where: steps.map((s) => s.agent + m.stepWhere(s)), avatars: steps.map(m.avatarName),
  states: steps.map((s) => [m.stepState(s.state).cls, m.stepState(s.state).icon, m.agentState(s.agentState).mark]),
  focus: [m.firstFocus(steps), m.firstFocus(steps.slice(0, 2)), m.firstFocus([])],
}));
"""


@needs_node
def test_the_words_are_the_boards(tmp_path):
    o = run_node(tmp_path, WORDS.replace("@STEPS@", STEPS_JS))
    assert o["chip"] == ["Request 12, 5 steps. Show the steps", "Request 12, 2 open, 7 steps. Show the steps", "Request 12, no steps yet. Show the steps",
                         "Request 12, 3 open, 1 step. Show the steps"]
    assert o["count"] == ["2 of 5 steps done", "2 of 6 steps done", "No steps yet", "2 of 6 steps done"]
    assert o["counts"] == ["No steps yet", "0 of 1 step done", "0 of 2 steps done", "1 of 1 step done"], "one step is singular"
    assert o["rooms"] == [{"rooms": ["Engineering"], "more": 0}, {"rooms": ["Engineering", "Marketing", "Design"], "more": 2}, {"rooms": [], "more": 0}]
    assert o["room"] == {"text": "now in Engineering", "name": "now in Engineering, move the camera there"}
    assert o["more"] == "+2 more"
    assert o["menu"] == {"name": "Steps of request 12", "empty": "Request 12 has no steps yet."}
    assert o["names"] == [w[0] for w in STEP_WORDS]
    assert o["where"] == [w[1] for w in STEP_WORDS]
    assert o["avatars"] == [w[2] for w in STEP_WORDS]
    assert o["states"] == [[w[3], w[4], w[5]] for w in STEP_WORDS]
    assert o["focus"] == [2, 0, -1], "the menu opens on the running step, else the first"


# --- the bar -------------------------------------------------------------------------------------------------------------------

BAR = r"""
import "@FAKE@";
import { createFollowBar } from "@JS@/blocks/follow-bar.js";
const steps = @STEPS@.slice(0, 5);
const calls = [];
const fb = createFollowBar({ onPrevious: () => calls.push("prev"), onNext: () => calls.push("next"), onRoom: (room) => calls.push("room " + room),
  onStep: (s, i) => calls.push("step " + i), requestHref: (id) => "#/p/northwind-site/request/" + id, outsideClose: false });
const d = (n) => n.isText ? { text: n.data } : ({ tag: n.tagName, cls: n.attrs.class || null, label: n.attrs["aria-label"] || null, title: n.attrs.title || null,
  href: n.attrs.href || null, popup: n.attrs["aria-haspopup"] || null, expanded: n.attrs["aria-expanded"] || null, role: n.attrs.role || null, text: n.textContent,
  kids: n.children.map((c) => c.isText ? "#text" : (c.attrs.class || c.tagName)) });
const bar = () => fb.el.children[0];
const out = { hiddenAtFirst: fb.el.hidden };
fb.set({ request: { id: 12, title: "Add the pricing page" }, open: 1, steps, now: ["Engineering"] });
out.root = { cls: fb.el.attrs.class, hidden: fb.el.hidden, kids: fb.el.children.map((c) => c.attrs.class) };
out.bar = d(bar());
out.parts = bar().children.map(d);
out.chip1 = d(fb.chip);
out.steps1 = bar().children[0].children.map((n) => [n.attrs["aria-label"], n.hidden]);
const chip = fb.chip;
fb.set({ request: { id: 12, title: "Add the pricing page" }, open: 2, steps: @STEPS@.slice(0, 5), now: ["Engineering", "Marketing", "Design", "Support", "Finance"] });
out.several = bar().children.map(d);
out.select = bar().children[0].children.map(d);
out.steps2 = bar().children[0].children.map((n) => n.hidden);
out.sameChip = bar().children[0].children[1] === chip;
for (const b of bar().children[0].children) if (b.attrs["aria-label"] !== chip.attrs["aria-label"]) b.click();
bar().querySelectorAll(".wb-blk-chip-btn").forEach((c) => c.click());
out.calls = calls;
fb.set({ request: null, open: 0, steps: [], now: [] });
out.hiddenAfter = fb.el.hidden;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_bar_its_parts_in_order_and_its_handlers(tmp_path):
    o = run_node(tmp_path, BAR.replace("@STEPS@", STEPS_JS))
    assert o["hiddenAtFirst"] is True and o["hiddenAfter"] is True, "with no open request the bar is hidden, never an empty bar"
    assert o["root"] == {"cls": "wb-blk wb-blk-follow-host", "hidden": False, "kids": ["pui-card wb-blk-follow", "pui-dropdown wb-blk-steps-menu"]}
    assert o["bar"]["tag"] == "SECTION" and o["bar"]["role"] == "region" and o["bar"]["label"] == "Follow bar"
    select1, title, count, room = o["parts"]
    assert select1["cls"] == "wb-blk-req-select" and select1["text"] == "#12", "the chip lives in the select, previous and next hidden while one request is open"
    assert o["steps1"] == [["Previous request", True], ["Request 12, 5 steps. Show the steps", False], ["Next request", True]] and o["steps2"] == [False, False, False]
    chip = o["chip1"]
    assert chip["tag"] == "BUTTON" and chip["cls"] == "pui-btn pui-surface pui-outline wb-blk-req-chip" and chip["popup"] is None and chip["expanded"] == "false"
    assert chip["label"] == "Request 12, 5 steps. Show the steps" and chip["title"] == "Show the steps" and chip["text"] == "#12"
    assert chip["kids"] == ["#text", "wb-icon wb-icon-chevron-down wb-i12"]
    assert title == {**title, "tag": "A", "cls": "wb-blk-follow-title", "href": "#/p/northwind-site/request/12", "title": "Add the pricing page", "text": "Add the pricing page"}
    assert count["tag"] == "SPAN" and count["cls"] == "wb-blk-t-small wb-blk-t-muted wb-blk-follow-count" and count["text"] == "2 of 5 steps done"
    assert room["tag"] == "BUTTON" and room["cls"] == "pui-chip pui-soft pui-theme wb-blk-chip-btn" and room["text"] == "now in Engineering"
    assert room["title"] == "now in Engineering" and room["label"] == "now in Engineering, move the camera there"
    # two open requests: previous and next beside the chip, three room chips, then "+2 more" (a chip that is no control)
    select, title2, count2, *rooms = o["several"]
    assert select["cls"] == "wb-blk-req-select" and title2["cls"] == "wb-blk-follow-title" and count2["text"] == "2 of 5 steps done"
    assert [r["text"] for r in rooms] == ["now in Engineering", "now in Marketing", "now in Design", "+2 more"]
    assert rooms[-1]["tag"] == "SPAN" and rooms[-1]["cls"] == "pui-chip pui-soft pui-muted wb-blk-chip-static"
    prev, chip2, nxt = o["select"]
    assert (prev["label"], prev["title"], prev["kids"]) == ("Previous request", "Previous request", ["wb-icon wb-icon-chevron-left wb-i12"])
    assert (nxt["label"], nxt["title"], nxt["kids"]) == ("Next request", "Next request", ["wb-icon wb-icon-chevron-right wb-i12"])
    assert prev["cls"] == nxt["cls"] == "pui-btn pui-surface pui-outline wb-blk-req-step"
    assert chip2["label"] == "Request 12, 2 open, 5 steps. Show the steps"
    assert o["sameChip"] is True, "the chip is made once: a re-render never detaches it"
    assert o["calls"] == ["prev", "next", "room Engineering", "room Marketing", "room Design"]


MENU = r"""
import "@FAKE@";
import { createFollowBar } from "@JS@/blocks/follow-bar.js";
const steps = @STEPS@;
const calls = [];
const fb = createFollowBar({ onPrevious() {}, onNext() {}, onRoom() {}, onStep: (s, i) => calls.push([s.title, i]), requestHref: () => "#", outsideClose: false });
fb.set({ request: { id: 12, title: "Add the pricing page" }, open: 1, steps, now: ["Engineering"] });
const menu = fb.el.children[1];
const chip = fb.chip;
const key = (node, k) => { const ev = { key: k, stopped: false, preventDefault() {}, stopPropagation() { this.stopped = true; } }; for (let n = node; n; n = n.parent) (n.listeners.keydown || []).forEach((fn) => fn(ev)); return ev; };
const links = () => menu.querySelectorAll(".wb-blk-step-text");
const out = { closed: { hidden: menu.hidden, expanded: chip.attrs["aria-expanded"], controls: chip.attrs["aria-controls"] === menu.attrs.id } };
chip.click();
out.opened = { hidden: menu.hidden, expanded: chip.attrs["aria-expanded"], name: menu.attrs["aria-label"], role: menu.attrs.role, focus: document.activeElement.attrs["aria-label"] };
out.head = menu.children[0].textContent;
out.headCls = menu.children[0].attrs.class;
out.list = menu.children[1].attrs.class;
out.items = menu.children[1].children.map((li) => {
  const mark = li.children[0], link = li.children[1];
  const sub = link.children[1], av = sub.children[0];
  return { li: li.attrs.class, mark: mark.attrs.class, markHidden: mark.attrs["aria-hidden"], icon: mark.children[0].attrs.class, tag: link.tagName, href: link.attrs.href,
    label: link.attrs["aria-label"], title: link.attrs.title, strong: [link.children[0].tagName, link.children[0].attrs.class, link.children[0].textContent],
    avatar: [av.attrs.role, av.attrs["aria-label"], av.attrs.title, av.children.map((c) => c.attrs.class)], line: sub.children[1].textContent,
    name: [sub.children[1].children[0].tagName, sub.children[1].children[0].attrs.class], nested: link.querySelectorAll("a").length };
});
key(links()[2], "ArrowDown"); out.down = document.activeElement.attrs["aria-label"];
key(document.activeElement, "ArrowUp"); key(document.activeElement, "ArrowUp"); out.up = document.activeElement.attrs["aria-label"];
key(document.activeElement, "End"); out.end = document.activeElement.attrs["aria-label"];
const esc = key(document.activeElement, "Escape");
out.escape = { hidden: menu.hidden, expanded: chip.attrs["aria-expanded"], focusOnChip: document.activeElement === chip, stopped: esc.stopped };
const escClosed = key(chip, "Escape"); out.escapeClosed = escClosed.stopped;
chip.click(); chip.click(); out.chipAgain = menu.hidden;
chip.click(); links()[1].click();
out.pressed = { calls, hidden: menu.hidden, focusOnChip: document.activeElement === chip };
fb.set({ request: { id: 12, title: "Add the pricing page" }, open: 1, steps: [], now: [] });
chip.click();
out.empty = { kids: menu.children.map((c) => [c.tagName, c.attrs.class, c.textContent]), chip: chip.attrs["aria-label"], focusOnChip: document.activeElement === chip };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_steps_menu_its_words_and_its_keys(tmp_path):
    o = run_node(tmp_path, MENU.replace("@STEPS@", STEPS_JS))
    assert o["closed"] == {"hidden": True, "expanded": "false", "controls": True}
    assert o["opened"] == {"hidden": False, "expanded": "true", "name": "Steps of request 12", "role": "region", "focus": STEP_WORDS[2][0]}, "the chip opens it on the running step"
    assert o["head"] == "2 of 6 steps done" and o["headCls"] == "wb-blk-t-small wb-blk-t-muted wb-blk-steps-head"
    assert o["list"] == "pui-timeline wb-blk-steps"
    titles = ["Write the pricing copy", "Design the pricing cards", "Build the pricing page", "Post the pricing launch on Telegram", "Check the live page", "Send the launch mail"]
    assert len(o["items"]) == 6, "every step, oldest first; the failed step keeps its place"
    for item, words, title in zip(o["items"], STEP_WORDS, titles):
        label, line, avatar, cls, glyph, mark = words
        assert item["li"] == "pui-checkpoint wb-blk-step" and item["mark"] == f"pui-checkpoint-icon {cls}" and item["markHidden"] == "true"
        assert item["icon"] == f"wb-icon wb-icon-{glyph} wb-i12"
        assert item["tag"] == "A" and item["href"] == "#" and item["label"] == label and item["title"] == title
        assert item["strong"] == ["STRONG", "wb-blk-step-title", title]
        assert item["avatar"][:3] == ["img", avatar, avatar] and item["avatar"][3][-1] == f"wb-blk-avatar-mark {mark}"
        assert item["line"] == line
        assert item["name"] == ["SPAN", "wb-blk-name-link"] and item["nested"] == 0, "the step is the one control: the name is a span, never a nested link"
    assert o["down"] == STEP_WORDS[3][0] and o["up"] == STEP_WORDS[1][0] and o["end"] == STEP_WORDS[5][0]
    assert o["escape"] == {"hidden": True, "expanded": "false", "focusOnChip": True, "stopped": True}
    assert o["escapeClosed"] is False, "with the menu closed, Escape goes on to the page"
    assert o["chipAgain"] is True, "the chip again closes it"
    assert o["pressed"] == {"calls": [["Design the pricing cards", 1]], "hidden": True, "focusOnChip": True}
    assert o["empty"]["kids"] == [["P", "wb-blk-t-small wb-blk-t-muted wb-blk-steps-head", "No steps yet"], ["P", "wb-blk-steps-empty wb-blk-t-muted", "Request 12 has no steps yet."]]
    assert o["empty"]["chip"] == "Request 12, no steps yet. Show the steps" and o["empty"]["focusOnChip"] is True


OUTSIDE = r"""
import "@FAKE@";
import { createFollowBar } from "@JS@/blocks/follow-bar.js";
const make = (outsideClose) => {
  const fb = createFollowBar({ onPrevious() {}, onNext() {}, onRoom() {}, onStep() {}, requestHref: () => "#", outsideClose });
  fb.set({ request: { id: 12, title: "Add the pricing page" }, open: 1, steps: @STEPS@, now: ["Engineering"] });
  fb.open(false);
  return fb;
};
const live = make(undefined), still = make(false);
const outside = document.createElement("div");
const inside = live.el.children[1];
const press = (target) => (document.listeners.click || []).forEach((fn) => fn({ target }));
press(inside); const keptInside = live.isOpen();
press(outside);
const focus = document.activeElement;
console.log(JSON.stringify({ keptInside, live: live.isOpen(), still: still.isOpen(), noFocus: focus === null }));
"""


@needs_node
def test_a_press_outside_closes_the_menu(tmp_path):
    o = run_node(tmp_path, OUTSIDE.replace("@STEPS@", STEPS_JS))
    assert o == {"keptInside": True, "live": False, "still": True, "noFocus": True}, "open(false) takes no focus; a press inside keeps the menu; outside closes it"


REDRAW = r"""
import "@FAKE@";
import { createFollowBar } from "@JS@/blocks/follow-bar.js";
const fb = createFollowBar({ onPrevious() {}, onNext() {}, onRoom() {}, onStep() {}, requestHref: () => "#", outsideClose: false });
const model = { request: { id: 12, title: "Add the pricing page" }, open: 1, steps: @STEPS@.slice(0, 5), now: ["Engineering", "Design"] };
fb.set(model);
fb.chip.click();
const before = document.activeElement.attrs["aria-label"];
fb.set({ ...model, request: { id: 12, title: "Add the pricing page, now" } });
const afterMenu = document.activeElement.attrs["aria-label"];
const open = fb.isOpen();
fb.close();
const second = fb.el.children[0].querySelectorAll(".wb-blk-chip-btn")[1];
second.focus();
fb.set(model);
const room = document.activeElement.attrs["aria-label"];
console.log(JSON.stringify({ before, afterMenu, open, room, dropped: fb.chip.dropped || 0 }));
"""


@needs_node
def test_a_redraw_keeps_the_focus_and_the_open_menu(tmp_path):
    o = run_node(tmp_path, REDRAW.replace("@STEPS@", STEPS_JS))
    assert o["before"] == o["afterMenu"] == STEP_WORDS[2][0] and o["open"] is True
    assert o["room"] == "now in Design, move the camera there"
    assert o["dropped"] == 0, "the chip stays in the page across redraws"


COUNT_CHANGE = r"""
import "@FAKE@";
import { createFollowBar } from "@JS@/blocks/follow-bar.js";
const make = (extra = {}) => createFollowBar({ onPrevious() {}, onNext() {}, onRoom() {}, onStep() {}, requestHref: (id) => "#/p/northwind-site/request/" + id, ...extra });
const fb = make({ outsideClose: false });
const model = { request: { id: 12, title: "Add the pricing page" }, open: 1, steps: @STEPS@.slice(0, 5), now: ["Engineering"] };
fb.set(model);
fb.chip.focus();
fb.set({ ...model, open: 2 });
const up = [fb.chip.dropped || 0, document.activeElement === fb.chip];
fb.set(model);
const down = [fb.chip.dropped || 0, document.activeElement === fb.chip];
// a link that is not a hash link is refused, as h() refuses it
let refused = null;
try { make({ outsideClose: false, requestHref: () => "https://northwind.example/request/12" }).set(model); } catch (error) { refused = error.message; }
// destroy takes the bar's listener off the document
const listening = [];
document.addEventListener = (type, fn, options) => {
  listening.push(fn);
  if (options && options.signal) options.signal.addEventListener("abort", () => listening.splice(listening.indexOf(fn), 1));
};
const live = make();
const before = listening.length;
live.destroy();
console.log(JSON.stringify({ up, down, refused, listeners: [before, listening.length] }));
"""


@needs_node
def test_a_change_of_the_open_count_never_moves_the_chip_and_the_bar_can_go(tmp_path):
    o = run_node(tmp_path, COUNT_CHANGE.replace("@STEPS@", STEPS_JS))
    assert o["up"] == [0, True] and o["down"] == [0, True], "from 1 to 2 open requests and back, the focused chip stays where it is"
    assert o["refused"] == "a link on this page is a hash link"
    assert o["listeners"] == [1, 0], "destroy removes the document's listener"


# --- the gallery ---------------------------------------------------------------------------------------------------------------

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-07/")]
CAPTIONS = {
    "ub-07/default": "Default: one open request, one running step",
    "ub-07/several": 'Two requests open (previous and next), three running steps and "+2 more"',
    "ub-07/long": "A long title and a long room name, each cut with an ellipsis and whole in its tooltip",
    "ub-07/focus-room": "Focus-visible on a room chip",
    "ub-07/focus-title": "Focus-visible on the title",
    "ub-07/menu-open": 'Open: the chevron on "#12" opens the steps menu under the chip, every step of the request in order with its state, its agent and its room',
    "ub-07/menu-failed": 'With a failed step: it keeps its place, in the error soft style with the circle-x icon, and "failed" is in its accessible name (rule 43)',
    "ub-07/menu-focus-step": 'Focus-visible on a step: Up and Down move through the steps, Enter opens it, Escape closes the menu and the focus returns to "#12"',
    "ub-07/menu-long-step": "A long step title: wraps onto the next line",
    "ub-07/menu-empty": "No steps yet: the request is planned but has no step",
    "ub-07/part-chip": "Request chip, one request open (the chevron opens the steps)",
    "ub-07/part-chip-steps": "Request chip with previous and next",
    "ub-07/part-room": "Room chip",
    "ub-07/part-more": '"+N more"',
    "ub-07/part-menu": "Steps menu",
}

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-07"]);
const section = main.querySelector("#ub-07");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const host = cell.querySelector(".wb-blk-follow-host");
    const menu = cell.querySelector(".wb-blk-steps-menu");
    const bar = cell.querySelector(".wb-blk-follow");
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      world: !!cell.querySelector(".wb-gal-fb-world"), standin: cell.querySelector(".wb-gal-fb-top") ? cell.querySelector(".wb-gal-fb-top").textContent : null,
      bar: bar ? bar.children.map((c) => c.textContent) : null, title: cell.querySelector(".wb-blk-follow-title") ? cell.querySelector(".wb-blk-follow-title").attrs.title : null,
      menu: menu ? { shown: !menu.hidden, inHost: !!host && host.children.includes(menu), steps: menu.querySelectorAll(".wb-blk-step-text").map((a) => a.attrs["aria-label"]),
        text: menu.textContent } : null,
      expanded: cell.querySelector(".wb-blk-req-chip") ? cell.querySelector(".wb-blk-req-chip").attrs["aria-expanded"] : null,
      focus: [...cell.walk()].filter((n) => n.cls().includes("is-focus")).map((n) => n.attrs["aria-label"] || n.textContent),
      parts: cell.children[0].children.map((c) => c.children.map((p) => p.attrs.class)),
      busts: cell.querySelectorAll(".wb-blk-bust").length,
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert STATES == list(CAPTIONS)
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", DEMO.as_uri()))
    assert o["title"] == "UB-07 · Follow bar"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state], state
            whole = not state.startswith("ub-07/part-")
            assert c["world"] is whole and (c["standin"] == "top bar (stand-in)" if whole else c["standin"] is None), state
        default = cells["ub-07/default"]
        assert default["bar"] == ["#12", "Add the pricing page", "2 of 5 steps done", "now in Engineering"] and default["menu"]["shown"] is False
        assert default["expanded"] == "false" and default["focus"] == []
        assert cells["ub-07/several"]["bar"] == ["#12", "Add the pricing page", "3 of 7 steps done", "now in Engineering", "now in Marketing", "now in Design", "+2 more"]
        long = cells["ub-07/long"]
        assert long["bar"][1] == long["title"] == "Add the pricing page with three plans, a comparison table and the yearly discount for teams"
        assert long["bar"][3] == "now in the Customer Success and Documentation room"
        assert cells["ub-07/focus-room"]["focus"] == ["now in Engineering, move the camera there"]
        assert cells["ub-07/focus-room"]["bar"][3:] == ["now in Engineering", "now in Design"]
        assert cells["ub-07/focus-title"]["focus"] == ["Add the pricing page"]
        for state in ("ub-07/menu-open", "ub-07/menu-failed", "ub-07/menu-focus-step", "ub-07/menu-long-step", "ub-07/menu-empty"):
            c = cells[state]
            assert c["menu"]["shown"] is True and c["menu"]["inHost"] is True and c["expanded"] == "true", state
        assert cells["ub-07/menu-open"]["menu"]["steps"] == [w[0] for w in STEP_WORDS[:5]] and cells["ub-07/menu-open"]["busts"] == 5
        assert cells["ub-07/menu-failed"]["menu"]["steps"] == [w[0] for w in STEP_WORDS]
        assert cells["ub-07/menu-focus-step"]["focus"] == [STEP_WORDS[2][0]]
        assert cells["ub-07/menu-long-step"]["menu"]["steps"][2] == "Build the pricing page with the comparison table, the yearly discount and the team plan, Ada, Engineering, running"
        assert cells["ub-07/menu-empty"]["bar"] == ["#12", "Add the pricing page", "No steps yet"]
        assert cells["ub-07/menu-empty"]["menu"]["text"] == "No steps yetRequest 12 has no steps yet."
        assert cells["ub-07/part-chip"]["parts"] == [["pui-btn pui-surface pui-outline wb-blk-req-chip"]]
        assert cells["ub-07/part-chip-steps"]["parts"] == [["wb-blk-req-select"]]
        assert cells["ub-07/part-room"]["parts"] == [["pui-chip pui-soft pui-theme wb-blk-chip-btn"]]
        assert cells["ub-07/part-more"]["parts"] == [["pui-chip pui-soft pui-muted wb-blk-chip-static"]]
        part_menu = cells["ub-07/part-menu"]
        assert part_menu["parts"] == [["pui-dropdown wb-blk-steps-menu"]] and part_menu["menu"]["inHost"] is False and part_menu["menu"]["shown"] is True
        assert part_menu["menu"]["steps"] == [w[0] for w in STEP_WORDS[:5]]


def test_the_gallery_section_is_its_own_module_and_fictional():
    text = (DEMO / "gallery-follow_bar.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    gallery = (DEMO / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-follow_bar.js") == 1 and '{ id: "ub-07", title: "UB-07 · Follow bar", draw: ub07 },' in gallery
    allowed = {"Ada", "Bruno", "Clara", "Northwind", "Telegram", "Engineering", "Marketing", "Design", "Support", "Finance", "Customer", "Success", "Documentation",
               "Add", "Write", "Build", "Post", "Check", "Send", "Draft", "Draw", "Default", "Two", "Focus", "Open", "With", "Up", "Down", "Enter", "Escape", "No",
               "Request", "Room", "Steps", "One", "The", "Every", "Mark", "A"}
    for value in re.findall(r'"([^"\n]*)"', text):
        for word in re.findall(r"\b[A-Z][a-z]+\b", value):
            assert word in allowed, f"{word!r} in {value!r}"
    css = (DEMO / "gallery.css").read_text(encoding="utf-8")
    world = re.search(r"^\.wb-gal-fb-world \{ (.*) \}$", css, re.M).group(1)
    assert "width: 868px;" in world and "height: 528px;" in world and "position: relative;" in world, "the boards' 868 px stand-in at the narrowest computer width"
    follow = re.search(r"^\.wb-gal-fb-follow \{ (.*) \}$", css, re.M).group(1)
    assert "top: calc(var(--wb-edge) + var(--wb-bar-h) + 8px);" in follow and "left: var(--wb-edge);" in follow and "right: var(--wb-edge);" in follow


NOTHING = r"""
import { followOf } from "@JS@/app/models/chrome.js";
import * as m from "@JS@/blocks/follow-bar-model.js";
import { NOTHING_WORD } from "@JS@/app/models/panel-state.js";
const tasks = [{ id: 2, title: "Topics", state: "cancelled", nothing_code: "no_posts_planned" }, { id: 3, title: "Copy", state: "cancelled" },
  { id: 4, title: "Other", state: "ready" }];
const steps = followOf({ status: { requests: [{ id: 1, title: "Week", state: "planned", tasks }] } }, null).steps;
console.log(JSON.stringify({ states: steps.map((s) => s.state), words: steps.map((s) => m.stepState(s.state).word), names: steps.map(m.stepName),
  where: steps.map((s) => m.stepWhere(s)), look: m.stepState("nothing"), helper: NOTHING_WORD, count: m.countWords(steps) }));
"""


@needs_node
def test_a_step_with_nothing_to_do_is_not_drawn_as_ready(tmp_path):
    o = run_node(tmp_path, NOTHING)
    assert o["states"] == ["nothing", "ready", "ready"], "an ordinary cancelled step stays as it was"
    assert o["helper"] == "nothing to do" == o["look"]["word"], "the table's word is the one the other places use"
    assert o["words"] == ["nothing to do", "ready", "ready"] and o["names"][0].endswith(", nothing to do")
    assert (o["look"]["icon"], o["look"]["cls"]) == ("minus", "pui-muted pui-soft")
    assert o["count"] == "0 of 3 steps done"
    assert o["where"][0].endswith(" · nothing to do") and not o["where"][1].endswith("nothing to do"), "the row says it, not only its accessible name"
