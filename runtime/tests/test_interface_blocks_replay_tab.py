"""Tests of the replay tab block (UB-12): the Replay tab, its body (play or pause, the two change buttons, the day, the speeds, the Agents filter past 5
agents, "Back to live" and the time bar with its lanes, task marks and tooltip), the closed line's mini player with its progress line, the badge and the
tint, its rules and icons, and its section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_replay_tab.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["replay-model.js", "time-bar.js", "agents-filter.js", "replay-body.js", "mini-player.js", "replay-tab.js"]
ALLOWED_IMPORTS = {"../dom.js", "../format.js", "../frame/icons.js", "../frame/arrows.js", "./bust.js", "./spinner.js", *(f"./{m}" for m in MODULES)}

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
NEW_ICONS = ["pause", "play", "radio", "skip-back", "skip-forward", "users"]

# The rules whose declarations carry the boards' decisions (openhora-bridge.css, renamed into the wb-blk namespace).
KEY_RULES = {
    ".wb-blk-rp-tab[aria-selected=\"true\"]": "border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;",
    ".wb-blk-rp-bar.is-working": "fill: var(--pui-success);",
    ".wb-blk-rp-bar.is-waiting": "fill: var(--pui-warn);",
    ".wb-blk .wb-blk-rp-range:focus-visible": "outline: none;",
    ".wb-blk-rp-track:has(.wb-blk-rp-range:focus-visible)": "outline: 2px solid var(--pui-theme); outline-offset: 2px;",
    ".wb-blk-rp-range.is-drag::-webkit-slider-thumb": "width: 8px;",
    ".wb-blk-rp-task:hover, .wb-blk-rp-task.is-hover, .wb-blk-rp-task.is-picked": "box-shadow: inset 0 0 0 2px var(--pui-text);",
    ".wb-blk .wb-blk-rp-task:focus": "outline: 2px solid var(--pui-theme); outline-offset: 1px; z-index: 1;",
    ".wb-blk-rp-tips > .wb-blk-rp-tip.is-end": "left: auto; right: calc(var(--wb-b) - 20px);",
    ".wb-blk-rp-agents > .wb-blk-rp-menu[hidden]": "display: none;",
    ".wb-blk-rp-progress > span": "display: block; height: 100%; width: var(--wb-share, 0%); background-color: var(--pui-theme);",
    ".wb-blk-rp-mini": "display: contents;",
}


def ub12_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-12 replay tab --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_replay_tab_rules_are_one_line_namespaced_and_use_tokens_only():
    lines = [ln for ln in strip_comments(ub12_section()).splitlines() if ln.strip()]
    assert len(lines) > 60
    for ln in lines:
        assert re.match(r"^(.+?) \{ (.*) \}$", ln), f"one rule per line: {ln}"
        selector = ln.split(" {", 1)[0]
        assert all(".wb-blk" in part for part in selector.split(",")), f"every selector is in the wb-blk namespace: {selector}"
        assert ".wb-blk-rp-" in selector
    section = "\n".join(lines)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", section), "no colour literal"
    assert "data:" not in section and "url(" not in section
    assert "@keyframes" not in section


def test_the_key_rules_carry_the_boards_decisions():
    for selector, text in KEY_RULES.items():
        assert rule(selector) == declarations(text), selector
    # the range lies over the lanes: with no colour of its own it takes the form-field colour of the dark scheme and hides every bar
    assert rule(".wb-blk-rp-range")["background-color"] == "transparent"
    tip = rule(".wb-blk-rp-tips > .wb-blk-rp-tip")
    assert tip["position"] == "absolute" and tip["position-area"] == "none" and tip["inset"] == "auto", "the library's fixed tooltip stands in the block"
    assert tip["bottom"] == "calc(100% + 8px)" and tip["left"] == "calc(var(--wb-x) - 20px)", "above the lanes, its pointer at the task's notch"
    menu = rule(".wb-blk-rp-agents > .wb-blk-rp-menu")
    assert menu["position"] == "absolute" and menu["top"] == "calc(100% + 4px)" and menu["width"] == "260px", "a dropdown floating under the button"
    assert rule(".wb-blk-rp-agents-list")["max-height"] == "304px", "the list scrolls inside its menu past 304 px"
    gap = rule(".wb-blk-rp-gap")
    assert "repeating-linear-gradient(-45deg" in gap["background-image"], "a stretch not recorded is hatched"
    scrub = rule(".wb-blk-rp-scrub")
    assert scrub["--wb-blk-rp-lane-h"] == "20px" and scrub["--wb-blk-rp-lane-gap"] == "4px", "3 lanes are 76 px, 5 lanes 124 px"


def test_the_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name in NEW_ICONS:
        text = (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8")
        assert text.startswith(WRAPPER) and text.endswith("</svg>\n"), name
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_check_their_types_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text, name
        assert set(re.findall(r"""from\s+["']([^"']+)["']""", text)) <= ALLOWED_IMPORTS, name
        for word in ("api", "transport", "token", "router", "fetch(", "location"):
            assert not re.search(rf"""from\s+["'][^"']*{re.escape(word)}""", text) and "location." not in text, (name, word)


# --- the model -------------------------------------------------------------------------------------------------------------------

MODEL = r"""
import "@FAKE@";
import * as m from "@JS@/blocks/replay-model.js";
const ada = { agent: "Ada", stretches: [{ state: "working", from: 390, to: 730 }, { state: "working", from: 800, to: 960 }],
  tasks: [{ id: "a", n: 11, title: "Set up the page layout", from: 390, to: 520 }, { id: "b", n: 12, title: "Build the pricing page", from: 520, to: 730 }] };
const bruno = { agent: "Bruno", stretches: [{ state: "working", from: 510, to: 560 }, { state: "waiting", from: 560, to: 730 }], tasks: [] };
const lane = (agent, work, wait = 0) => ({ agent, stretches: [{ state: "working", from: 0, to: work }, ...(wait ? [{ state: "waiting", from: work, to: work + wait }] : [])], tasks: [] });
const many = [lane("A", 400), lane("B", 50, 10), lane("C", 300), lane("D", 20), lane("E", 30, 5), lane("F", 500), lane("G", 100)];
console.log(JSON.stringify({
  hhmm: [m.hhmm(0), m.hhmm(570), m.hhmm(1440)], percent: m.percent(390, 960),
  play: ["playing", "paused", "ended"].map(m.playName),
  today: m.hourTicks(960).map((t) => [t.label, t.at]), yesterday: m.hourTicks(1440).map((t) => t.label),
  paths: m.lanePaths(ada, 960), waiting: m.lanePaths(bruno, 960).waiting,
  summary: m.laneSummary(bruno, [{ from: 120, to: 300 }]), plain: m.laneSummary(ada, []),
  reception: m.laneSummary({ agent: "planning", stretches: [], tasks: [] }, []),
  name: m.taskName(ada.tasks[1]), span: m.taskSpan(ada.tasks[1]),
  sides: [m.tipSide({ from: 520 }, 960), m.tipSide({ from: 820 }, 960), m.tipSide({ from: 720 }, 960)],
  active: m.mostActive(many), shown: m.shownWords(5, 12), speeds: [m.SPEEDS, m.DEFAULT_SPEED, m.MAX_LANES],
}));
"""


@needs_node
def test_the_model_writes_the_boards_hours_paths_and_words(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["hhmm"] == ["00:00", "09:30", "24:00"] and o["percent"] == "40.625%"
    assert o["play"] == ["Pause", "Play", "Play again"]
    assert o["today"] == [["03:00", "18.750%"], ["06:00", "37.500%"], ["09:00", "56.250%"], ["12:00", "75.000%"], ["15:00", "93.750%"]]
    assert o["yesterday"] == ["04:00", "08:00", "12:00", "16:00", "20:00"]
    assert o["paths"] == {"columns": 192, "working": "M78 0h68v1h-68zM160 0h32v1h-32z", "waiting": "", "notches": "M78 0v1M104 0v1"}
    assert o["waiting"] == "M112 0h34v1h-34z"
    assert o["summary"] == "Bruno: working from 08:30 to 09:20; waiting for you from 09:20 to 12:10; idle the rest of the time; not recorded from 02:00 to 05:00."
    assert o["plain"] == "Ada: working from 06:30 to 12:10; working from 13:20 to 16:00; idle the rest of the time."
    assert o["reception"] == "Reception: idle the rest of the time.", "the planning agent's lane is named as the page names it (agents REQ-85)"
    assert o["name"] == "#12 · Build the pricing page" and o["span"] == "08:40–12:10"
    assert o["sides"] == ["start", "end", "end"], "a task starting in the last quarter of the span opens its tooltip toward the left"
    assert o["active"] == ["A", "B", "C", "E", "F"], "who waited first, then the most active, returned in the list's order"
    assert o["shown"] == "5 of 12 shown" and o["speeds"] == [[60, 180, 600], 180, 5]


# --- the time bar ----------------------------------------------------------------------------------------------------------------

BAR = r"""
import "@FAKE@";
import { createTimeBar } from "@JS@/blocks/time-bar.js";
const seeks = [];
const lanes = [
  { agent: "Ada", stretches: [{ state: "working", from: 390, to: 730 }], tasks: [{ id: "t-12", n: 12, title: "Build the pricing page", from: 520, to: 730 }] },
  { agent: "Bruno", stretches: [{ state: "working", from: 820, to: 960 }], tasks: [{ id: "t-16", n: 16, title: "Plan the newsletter", from: 820, to: 960 }] },
];
const b = createTimeBar({ onSeek: (m) => seeks.push(m), taskHref: (t) => `#/p/northwind/task/${t.id}` });
const out = {};
b.set({ status: "loading", span: 960, minute: 570, lanes });
out.loading = { kids: b.el.children.length, text: b.el.textContent, role: b.el.querySelector(".wb-blk-rp-load").attrs.role };
b.set({ status: "ready", span: 960, minute: 570, lanes, gaps: [] });
const track = b.el.querySelector(".wb-blk-rp-track");
out.ready = {
  cls: b.el.attrs.class, parts: b.el.children.map((c) => c.attrs.class), names: b.el.querySelector(".wb-blk-rp-names").textContent,
  lanes: b.el.querySelectorAll(".wb-blk-rp-lane").map((l) => [l.attrs.role, l.attrs["aria-label"]]),
  range: { label: b.range.attrs["aria-label"], max: b.range.attrs.max, value: b.range.value, text: b.range.attrs["aria-valuetext"], disabled: b.range.disabled, last: track.children[track.children.length - 1] === b.range },
  axis: b.el.querySelector(".wb-blk-rp-axis").children.map((s) => s.textContent), legend: b.el.querySelector(".wb-blk-rp-legend").textContent,
  segments: b.el.querySelectorAll(".wb-blk-rp-task").map((s) => [s.attrs["aria-label"], s.attrs.tabindex]),
};
const seg = b.segmentOf("t-12"), late = b.segmentOf("t-16");
const tips = b.el.querySelector(".wb-blk-rp-tips");
const fire = (n, type, ev = {}) => (n.listeners[type] || []).forEach((fn) => fn(ev));
const tipNow = () => { const t = tips.children[0]; return t ? { cls: t.attrs.class, role: t.attrs.role, text: t.textContent, link: t.querySelector("a") ? t.querySelector("a").attrs.href : null } : null; };
fire(seg, "mouseenter"); out.hover = [tipNow(), seg.cls().includes("is-hover")];
fire(seg, "mouseleave"); out.left = tipNow();
fire(late, "focus"); out.focus = tipNow();
let stopped = false;
fire(late, "keydown", { key: "Escape", stopPropagation() { stopped = true; } }); out.esc = [tipNow(), stopped, document.activeElement === late];
fire(seg, "click"); out.click = [tipNow(), seeks.slice(), tips.attrs["aria-hidden"] || null, seg.cls().includes("is-picked")];
fire(late, "mouseenter"); out.otherHover = tipNow();
fire(tips, "keydown", { key: "Escape", stopPropagation() {} }); out.closed = [tipNow(), document.activeElement === seg];
b.range.value = "600"; fire(b.range, "input"); out.seek = seeks[seeks.length - 1];
b.set({ status: "ready", span: 960, minute: 500, lanes, gaps: [], dragging: true }); out.drag = [b.range.cls().includes("is-drag"), b.range.attrs["aria-valuetext"], b.el.querySelectorAll(".wb-blk-rp-task")[0] === seg];
b.set({ status: "ready", span: 1440, minute: 280, lanes, gaps: [{ from: 120, to: 300 }] });
out.gap = b.el.querySelectorAll(".wb-blk-rp-gap").map((g) => g.textContent);
b.set({ status: "empty", span: 1440, minute: 0, lanes });
out.empty = { gaps: b.el.querySelectorAll(".wb-blk-rp-gap").length, lanes: b.el.querySelectorAll(".wb-blk-rp-lane").length, tasks: b.el.querySelectorAll(".wb-blk-rp-task").length,
  disabled: b.range.disabled, nothumb: b.range.cls().includes("is-nothumb") };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_time_bar_draws_lanes_tasks_and_a_tooltip_that_a_click_holds_open(tmp_path):
    o = run_node(tmp_path, BAR)
    assert o["loading"] == {"kids": 1, "text": "Loading the replay...", "role": "status"}
    r = o["ready"]
    assert r["cls"] == "wb-blk wb-blk-rp-scrub"
    assert r["parts"] == ["wb-blk-rp-names", "wb-blk-rp-track", "wb-blk-rp-tasks", "wb-blk-rp-tips", "wb-blk-rp-axis", "wb-blk-rp-legend"]
    assert r["names"] == "AdaBruno"
    assert r["lanes"] == [["img", "Ada: working from 06:30 to 12:10; idle the rest of the time."], ["img", "Bruno: working from 13:40 to 16:00; idle the rest of the time."]]
    assert r["range"] == {"label": "Replay time", "max": "960", "value": "570", "text": "09:30", "disabled": False, "last": True}
    assert r["axis"] == ["03:00", "06:00", "09:00", "12:00", "15:00"] and r["legend"] == "WorkingWaiting for you"
    assert r["segments"] == [["#12 · Build the pricing page, 08:40–12:10", "-1"], ["#16 · Plan the newsletter, 13:40–16:00", "-1"]], "the segments are not tab stops"
    tip, hovered = o["hover"]
    assert hovered and tip == {"cls": "pui-tooltip wb-blk-rp-tip", "role": "tooltip", "text": "#12 · Build the pricing page08:40–12:10", "link": None}
    assert o["left"] is None
    assert o["focus"]["cls"] == "pui-tooltip wb-blk-rp-tip is-end", "a task in the last part of the day opens its tooltip toward the left"
    assert o["esc"] == [None, True, True], "Esc dismisses the tooltip, stops there and leaves the focus on the segment"
    tip, seeks, hidden, picked = o["click"]
    assert seeks == [520], "a click moves the playhead to the task's start"
    assert tip["cls"] == "pui-tooltip wb-blk-rp-tip is-pinned" and tip["role"] == "dialog" and tip["text"].endswith("Open task")
    assert tip["link"] == "#/p/northwind/task/t-12" and hidden is None and picked
    assert o["otherHover"]["text"].startswith("#12"), "a held tooltip stays while the pointer passes another task"
    assert o["closed"] == [None, True]
    assert o["seek"] == 600
    assert o["drag"] == [True, "08:20", True], "a redraw with the same lanes keeps the segments"
    assert o["gap"] == ["not recorded"]
    assert o["empty"] == {"gaps": 1, "lanes": 0, "tasks": 0, "disabled": True, "nothumb": True}


# --- the body --------------------------------------------------------------------------------------------------------------------

BODY = r"""
import "@FAKE@";
import { createReplayBody } from "@JS@/blocks/replay-body.js";
const calls = [];
const b = createReplayBody({ onPlay: () => calls.push("play"), onPause: () => calls.push("pause"), onPrevious: () => calls.push("previous"), onNext: () => calls.push("next"),
  onDay: (d) => calls.push(d), onSpeed: (s) => calls.push(s), onBack: () => calls.push("back"), onSeek: () => {}, onAgents: (s) => calls.push(s.join()) });
const lane = (agent, work, wait = 0) => ({ agent, stretches: [{ state: "working", from: 0, to: work }, ...(wait ? [{ state: "waiting", from: work, to: work + wait }] : [])], tasks: [] });
const three = [lane("Ada", 300), lane("Bruno", 100, 50), lane("Clara", 200)];
const base = { status: "ready", playback: "playing", day: "today", speed: 180, span: 960, minute: 570, lanes: three, gaps: [] };
const row = b.el.children[0];
const state = () => ({
  order: row.children.map((c) => c.attrs["aria-label"] || c.attrs.class),
  play: b.controls.play.attrs["aria-label"], disabled: ["play", "previous", "next", "day", "back"].filter((k) => b.controls[k].disabled),
  speeds: b.controls.speeds.map((s) => [s.textContent, s.attrs["aria-pressed"], s.disabled]), lanes: b.el.querySelectorAll(".wb-blk-rp-lane").length,
});
const out = { root: [b.el.attrs.class, b.el.attrs.role, b.el.attrs["aria-label"]], day: b.controls.day.children.map((o) => o.textContent) };
b.set(base); out.playing = state();
b.controls.play.click(); b.controls.previous.click(); b.controls.next.click(); b.controls.speeds[2].click(); b.controls.back.click();
b.set({ ...base, playback: "paused" }); out.paused = state(); b.controls.play.click();
b.set({ ...base, day: "yesterday", span: 1440, playback: "ended", minute: 1440 }); out.ended = state(); out.dayValue = b.controls.day.value;
b.set({ ...base, status: "empty", playback: "paused" }); out.empty = state();
b.set({ ...base, status: "loading", playback: "paused" }); out.loading = state();
const twelve = ["Ada", "Bruno", "Clara", "Dario", "Elena", "Farid", "Gina", "Hugo", "Iris", "Jonas", "Kira", "Lena"].map((a, i) => lane(a, 10 * (i + 1)));
b.set({ ...base, lanes: twelve, shown: ["Ada", "Bruno", "Clara", "Elena", "Jonas"] }); out.twelve = state();
out.filterLabel = b.filter.button.attrs["aria-label"];
b.set(base); out.backToThree = state();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_body_holds_the_controls_in_the_boards_order_and_disables_what_cannot_act(tmp_path):
    o = run_node(tmp_path, BODY)
    assert o["root"] == ["wb-blk pui-card-content wb-blk-rp-body", "tabpanel", "Replay"]
    assert o["day"] == ["Today", "Yesterday"]
    p = o["playing"]
    assert p["order"] == ["Pause", "Change", "Day", "Speed", "wb-blk-rp-flex", "pui-btn pui-outline pui-surface wb-blk-rp-btn"]
    assert p["play"] == "Pause" and p["disabled"] == [] and p["lanes"] == 3
    assert p["speeds"] == [["60x", "false", False], ["180x", "true", False], ["600x", "false", False]]
    assert o["paused"]["play"] == "Play"
    assert o["ended"]["play"] == "Play again" and o["ended"]["disabled"] == ["next"] and o["dayValue"] == "yesterday"
    assert o["empty"]["disabled"] == ["play", "previous", "next"] and all(s[2] for s in o["empty"]["speeds"]), "only the day and Back to live work"
    assert o["loading"]["disabled"] == ["play", "previous", "next", "day"] and o["loading"]["lanes"] == 0
    t = o["twelve"]
    assert t["order"][:4] == ["Pause", "Change", "Day", "Speed"] and t["order"][4] == "wb-blk wb-blk-rp-agents", "the filter stands after the speeds"
    assert t["lanes"] == 5 and o["filterLabel"] == "Agents, 5 of 12 shown"
    assert "wb-blk wb-blk-rp-agents" not in o["backToThree"]["order"], "with 5 agents or fewer there is no filter"
    assert o["calls"] == ["pause", "previous", "next", 600, "back", "play"]


HELD = r"""
import "@FAKE@";
import { createTimeBar } from "@JS@/blocks/time-bar.js";
import { createReplayBody } from "@JS@/blocks/replay-body.js";
const lanes = [{ agent: "Ada", stretches: [{ state: "working", from: 390, to: 730 }], tasks: [{ id: "t-12", n: 12, title: "Build the pricing page", from: 520, to: 730 }] }];
const b = createTimeBar({ onSeek() {} });
b.set({ status: "ready", span: 960, minute: 570, lanes, gaps: [] });
const seg = b.segmentOf("t-12");
const tips = b.el.querySelector(".wb-blk-rp-tips");
const fire = (n, type, ev = {}) => (n.listeners[type] || []).forEach((fn) => fn(ev));
const out = {};
document.activeElement = null;   // the pointer's click, in a browser that does not focus a clicked button
fire(seg, "click");
out.click = { focus: document.activeElement === seg, pinned: tips.children.length === 1 && tips.children[0].cls().includes("is-pinned") };
fire(b.el, "focusout", { relatedTarget: document.createElement("main") });
out.away = tips.children.length;
// with more than 5 agents and no choice given, the lanes are the day's 5 most active
const lane = (agent, work) => ({ agent, stretches: [{ state: "working", from: 0, to: work }], tasks: [] });
const twelve = ["Ada", "Bruno", "Clara", "Dario", "Elena", "Farid", "Gina", "Hugo", "Iris", "Jonas", "Kira", "Lena"].map((a, i) => lane(a, 10 * (i + 1)));
const body = createReplayBody({ onPlay() {}, onPause() {}, onPrevious() {}, onNext() {}, onDay() {}, onSpeed() {}, onBack() {}, onSeek() {}, onAgents() {} });
body.set({ status: "ready", playback: "paused", day: "today", speed: 180, span: 960, minute: 570, lanes: twelve, gaps: [] });
out.lanes = body.el.querySelectorAll(".wb-blk-rp-lane").map((l) => l.attrs["aria-label"].split(":")[0]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_clicked_tooltip_takes_the_focus_and_the_first_lanes_are_the_most_active(tmp_path):
    o = run_node(tmp_path, HELD)
    assert o["click"] == {"focus": True, "pinned": True}, "the click focuses the segment, so that the focus leaving it or Esc closes the held tooltip in every browser"
    assert o["away"] == 0, "the focus leaving the segment and the tooltip closes it"
    assert o["lanes"] == ["Hugo", "Iris", "Jonas", "Kira", "Lena"], "board UB-12c: the first choice of lanes is the day's 5 most active agents"


# --- the Agents filter -----------------------------------------------------------------------------------------------------------

FILTER = r"""
import "@FAKE@";
import { createAgentsFilter } from "@JS@/blocks/agents-filter.js";
const changes = [];
const f = createAgentsFilter({ onChange: (s) => changes.push(s.join()) });
const all = ["Ada", "Bruno", "Clara", "Dario", "Elena", "Farid", "Gina", "Hugo", "Iris", "Jonas", "Kira", "Lena"];
const disabled = () => all.filter((a) => f.boxOf(a).disabled);
const note = () => f.menu.querySelectorAll(".wb-blk-rp-agents-note").map((n) => n.textContent);
const out = {};
f.set({ agents: all, shown: ["Ada", "Bruno", "Clara", "Elena", "Jonas"] });
out.closed = { hidden: f.menu.hidden, expanded: f.button.attrs["aria-expanded"], label: f.button.attrs["aria-label"], faces: f.button.querySelectorAll(".wb-blk-avatar-art").length,
  text: f.button.textContent, menu: [f.menu.attrs.role, f.menu.attrs["aria-label"], f.menu.attrs.class], controls: f.button.attrs["aria-controls"] === f.menu.attrs.id };
f.button.click();
out.open5 = { hidden: f.menu.hidden, expanded: f.button.attrs["aria-expanded"], top: f.menu.querySelector(".wb-blk-rp-agents-top").textContent, note: note(), disabled: disabled(),
  rows: f.menu.querySelectorAll(".wb-blk-rp-alabel").map((n) => n.textContent), links: f.menu.querySelectorAll("a").length };
const fire = (n, type, ev = {}) => (n.listeners[type] || []).forEach((fn) => fn(ev));
const jonas = f.boxOf("Jonas"); jonas.checked = false; fire(jonas, "change");
out.open4 = { top: f.menu.querySelector(".wb-blk-rp-agents-top").textContent, note: note(), disabled: disabled(), label: f.button.attrs["aria-label"], faces: f.button.querySelectorAll(".wb-blk-avatar-art").length };
const list = f.menu.querySelector(".wb-blk-rp-agents-list");
f.boxOf("Elena").focus();
fire(list, "keydown", { key: "ArrowDown", preventDefault() {} }); out.down = document.activeElement === f.boxOf("Farid");
fire(list, "keydown", { key: "ArrowUp", preventDefault() {} }); fire(list, "keydown", { key: "ArrowUp", preventDefault() {} }); out.up = document.activeElement === f.boxOf("Dario");
const farid = f.boxOf("Farid"); farid.checked = true; fire(farid, "change");
out.again5 = { note: note(), disabled: disabled() };
f.boxOf("Elena").focus();
fire(list, "keydown", { key: "ArrowDown", preventDefault() {} }); fire(list, "keydown", { key: "ArrowDown", preventDefault() {} }); out.skips = document.activeElement === f.boxOf("Farid");
let stopped = false;
fire(f.el, "keydown", { key: "Escape", stopPropagation() { stopped = true; }, preventDefault() {} });
out.esc = { hidden: f.menu.hidden, focus: document.activeElement === f.button, stopped };
out.changes = changes;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_agents_filter_counts_holds_five_at_most_and_moves_by_arrows(tmp_path):
    o = run_node(tmp_path, FILTER)
    c = o["closed"]
    assert c["hidden"] is True and c["expanded"] == "false" and c["label"] == "Agents, 5 of 12 shown" and c["faces"] == 5 and c["text"] == "Agents"
    assert c["menu"] == ["group", "Agents", "pui-dropdown wb-blk-rp-menu"] and c["controls"]
    p = o["open5"]
    assert p["hidden"] is False and p["expanded"] == "true" and p["top"] == "5 of 12 shown" and p["note"] == ["Up to 5 agents"]
    assert p["disabled"] == ["Dario", "Farid", "Gina", "Hugo", "Iris", "Kira", "Lena"], "the other seven checkboxes are disabled"
    assert len(p["rows"]) == 12 and p["links"] == 0, "a name is a plain label, never a link"
    q = o["open4"]
    assert q == {"top": "4 of 12 shown", "note": [], "disabled": [], "label": "Agents, 4 of 12 shown", "faces": 4}
    assert o["down"] and o["up"]
    assert o["again5"]["note"] == ["Up to 5 agents"] and "Jonas" in o["again5"]["disabled"] and "Farid" not in o["again5"]["disabled"]
    assert o["skips"], "the arrows skip the disabled rows: from Elena past Farid, every row below is disabled"
    assert o["esc"] == {"hidden": True, "focus": True, "stopped": True}
    assert o["changes"] == ["Ada,Bruno,Clara,Elena", "Ada,Bruno,Clara,Elena,Farid"]


# --- the mini player, the tab, the key, the badge and the tint ---------------------------------------------------------------------

MINI = r"""
import "@FAKE@";
import { createMiniPlayer, progressLine } from "@JS@/blocks/mini-player.js";
import { createReplayTab, replayKeyOf, replayBadge, replayTint } from "@JS@/blocks/replay-tab.js";
const calls = [];
const m = createMiniPlayer({ onPlay: () => calls.push("play"), onPause: () => calls.push("pause"), onPrevious: () => calls.push("previous"), onNext: () => calls.push("next"), onBack: () => calls.push("back"), phone: true });
const share = () => m.el.querySelector(".wb-blk-rp-progress").children[0].style.props["--wb-share"];
m.set({ playback: "playing", minute: 570, span: 960 });
const out = { cls: m.el.attrs.class, parts: m.el.children.map((c) => c.attrs["aria-label"] || c.attrs.class), time: m.el.querySelector(".wb-blk-rp-time").textContent,
  back: m.controls.back.textContent, share: share(), progressHidden: m.el.querySelector(".wb-blk-rp-progress").attrs["aria-hidden"] };
m.controls.play.click(); m.controls.back.click();
m.set({ playback: "ended", minute: 1440, span: 1440 }); out.ended = [m.controls.play.attrs["aria-label"], m.controls.next.disabled, share()];
m.set({ playback: "paused", minute: 280, span: 1440, blank: true }); out.blank = [m.controls.play.attrs["aria-label"], m.controls.play.disabled, m.controls.next.disabled];
out.alone = progressLine(0, { alone: true }).attrs.class;
const selects = [];
const tab = createReplayTab({ onSelect: () => selects.push(1), controls: "rp-panel" });
out.tab = [tab.el.attrs.role, tab.el.attrs["aria-selected"], tab.el.attrs.tabindex, tab.el.textContent, tab.el.children[0].attrs.class, tab.el.attrs["aria-controls"]];
tab.set({ selected: true }); out.selected = [tab.el.attrs["aria-selected"], tab.el.attrs.tabindex]; tab.el.click(); out.selects = selects.length;
const k = (key, extra = {}) => replayKeyOf({ key, target: { tagName: "DIV" }, ...extra });
out.keys = [k("l"), k("L"), k("Escape"), k("k"), k("l", { ctrlKey: true }), k("l", { target: { tagName: "INPUT" } }), k("Escape", { target: { tagName: "DIV", isContentEditable: true } })];
const badge = replayBadge(872); out.badge = [badge.attrs.class, badge.textContent, badge.children[0].attrs.class];
const tint = replayTint(); out.tint = [tint.attrs.class, tint.attrs["aria-hidden"]];
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_mini_player_tab_key_badge_and_tint(tmp_path):
    o = run_node(tmp_path, MINI)
    assert o["cls"] == "wb-blk wb-blk-rp-mini is-phone"
    assert o["parts"] == ["Pause", "Change", "wb-blk-rp-time", "wb-blk-head-gap", "pui-btn pui-link pui-surface wb-blk-rp-back-sm", "wb-blk-rp-progress"]
    assert o["time"] == "Replay 09:30" and o["back"] == "Back to live" and o["share"] == "59.4%" and o["progressHidden"] == "true"
    assert o["ended"] == ["Play again", True, "100.0%"]
    assert o["blank"] == ["Play", True, False]
    assert o["alone"] == "wb-blk wb-blk-rp-progress is-alone"
    assert o["tab"] == ["tab", "false", "-1", "Replay", "wb-icon wb-icon-clock wb-i16", "rp-panel"]
    assert o["selected"] == ["true", "0"] and o["selects"] == 1
    assert o["keys"] == ["open", "open", "back", None, None, None, None]
    assert o["badge"] == ["wb-blk pui-badge pui-solid pui-theme wb-blk-rp-badge", "Replay 14:32", "wb-icon wb-icon-clock wb-i12"]
    assert o["tint"] == ["wb-blk wb-blk-rp-tint", "true"]
    assert o["calls"] == ["pause", "back"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-12"]);
const section = main.querySelector("#ub-12");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const tip = cell.querySelectorAll(".wb-blk-rp-tip")[0];
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent || n.attrs.class),
      disabled: cell.querySelectorAll("button").filter((b) => b.disabled).map((b) => b.attrs["aria-label"] || b.textContent),
      tip: tip ? tip.textContent : null, lanes: cell.querySelectorAll(".wb-blk-rp-lane").length, gaps: cell.querySelectorAll(".wb-blk-rp-gap").length,
      time: (cell.querySelectorAll(".wb-blk-rp-time")[0] || { textContent: null }).textContent, menuOpen: cell.querySelectorAll(".wb-blk-rp-menu").some((m) => !m.hidden),
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    states = [s for s in EXPECTED_STATES if s.startswith("ub-12/")]
    assert len(states) == 65
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-12 · Replay tab"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == states
        assert all(c["caption"] for c in cells.values())
        assert cells["ub-12/play-disabled"]["disabled"] == ["Play"] and cells["ub-12/next-disabled"]["disabled"] == ["next change"]
        assert cells["ub-12/speed-disabled"]["disabled"] == ["60x", "180x", "600x"]
        assert cells["ub-12/open-no-record"]["disabled"] == ["Play", "previous change", "next change", "60x", "180x", "600x"]
        assert cells["ub-12/open-end"]["disabled"] == ["next change"] and cells["ub-12/closed-end"]["disabled"] == ["next change"]
        assert cells["ub-12/track-today"]["lanes"] == 3 and cells["ub-12/track-gap"]["gaps"] == 1 and cells["ub-12/track-no-record"]["gaps"] == 1
        assert cells["ub-12/track-loading"]["lanes"] == 0
        assert cells["ub-12/filter-tab"]["lanes"] == 5
        assert cells["ub-12/closed-playing"]["time"] == "Replay 09:30" and cells["ub-12/closed-end"]["time"] == "Replay 24:00"
        assert cells["ub-12/task-hover"]["tip"] == "#12 · Build the pricing page08:40–12:10"
        assert cells["ub-12/task-focus"]["tip"] == "#16 · Plan the newsletter13:40–16:00"
        assert cells["ub-12/task-clicked"]["tip"] == "#12 · Build the pricing page08:40–12:10Open task"
        assert cells["ub-12/task-gap"]["tip"] == "#19 · Export the logo files15:00–17:30"
        assert cells["ub-12/filter-open-5"]["menuOpen"] and cells["ub-12/filter-open-4"]["menuOpen"] and not cells["ub-12/filter-closed"]["menuOpen"]
        assert cells["ub-12/tab-focus"]["focus"] == ["Replay"] and cells["ub-12/day-focus"]["focus"] == ["Day"]
        assert cells["ub-12/speed-focus"]["focus"] == ["180x"] and cells["ub-12/filter-focus"]["focus"] == ["Agents, 5 of 12 shown"]
        assert cells["ub-12/mini-focus"]["focus"] == ["Pause", "Back to live"]
        assert all(not c["focus"] for s, c in cells.items() if "focus" not in s and s not in ("ub-12/task-clicked",))


def test_the_gallery_file_is_fictional_and_imported_once():
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count('import { ub12 } from "./gallery-replay_tab.js";') == 1
    assert gallery.count('{ id: "ub-12", title: "UB-12 · Replay tab", draw: ub12 },') == 1
    text = (INTERFACE / "demo" / "gallery-replay_tab.js").read_text(encoding="utf-8")
    assert "@" not in text and "http" not in text


def test_the_badges_text_is_the_solid_fills_own_ink_in_both_schemes():
    # the badge is a block's root, so the blocks' own text colour would win over the library's on-colour (layered): black on the dark brown in light mode
    assert rule(".wb-blk-rp-badge")["color"] == "var(--pui-on-color)"
