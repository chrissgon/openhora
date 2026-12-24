"""Tests of the agent rail block (UB-21, UB-21b): the rail of the current project's agents (the avatar alone, its state mark, the rules between rooms, the
one Tab stop and the arrow keys, the open-control tint), its hover card (the delay, the keyboard, Escape, the flip near the foot, the boards' copy),
the phone's row, its rules and its icon, and its section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_agent_rail.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-21 section, in order: (selector, declarations). The canvas's rules each stands for: openhora-bridge.css, Round R21 (1831-1885),
# Fix F10 and F11 (the phone's row), Column C1 (2368-2373: the card to the rail's left, its pointer on its right edge) and Round C12 item 3 (no visible bar).
RULES = [
    ('.wb-blk-rail-host', 'position: relative; box-sizing: border-box; display: flex; flex-direction: column; align-items: flex-end; width: max-content; min-height: 0;'),
    ('.wb-blk-rail-host[hidden]', 'display: none;'),
    ('.wb-blk-rail-host.is-placed', 'position: absolute; z-index: 3; right: var(--wb-edge); top: var(--wb-blk-rail-top, calc(var(--wb-bar-h) + 2 * var(--wb-edge))); max-height: calc(100% - var(--wb-blk-rail-top, calc(var(--wb-bar-h) + 2 * var(--wb-edge))) - var(--wb-blk-rail-bottom, var(--wb-edge)) - (4 * var(--wb-control-h) + 3 * 4px) - var(--wb-rail-gap));'),
    ('.wb-blk-rail', 'position: relative; box-sizing: border-box; display: flex; flex-direction: column; flex: 0 1 auto; min-height: 0; width: var(--wb-rail-w); max-height: var(--wb-blk-rail-max, none); background-color: var(--wb-raised); border: var(--pui-border-width) solid var(--pui-border); border-radius: var(--pui-radius); box-shadow: var(--wb-elev); color: var(--pui-text);'),
    ('.wb-blk-rail-body', 'box-sizing: border-box; flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; align-items: center; padding: 4px; overflow-x: hidden; overflow-y: auto; scrollbar-width: none;'),
    ('.wb-blk-rail-body::-webkit-scrollbar', 'display: none; width: 0; height: 0;'),
    ('.wb-blk-rail-rule', 'flex: none; align-self: stretch; height: var(--pui-border-width); margin: 4px; background-color: var(--pui-border);'),
    ('.wb-blk .wb-blk-rail-btn', '--wb-blk-ring: var(--wb-raised); position: relative; box-sizing: border-box; flex: none; display: grid; place-items: center; width: var(--wb-control-h); height: var(--wb-control-h); min-height: 0; padding: 0; border: 0; border-radius: var(--pui-radius); background-color: transparent;'),
    ('.wb-blk .wb-blk-rail-btn:hover', '--wb-blk-ring: var(--wb-sunken); background-color: var(--wb-sunken);'),
    ('.wb-blk .wb-blk-rail-btn[aria-expanded="true"]', '--wb-blk-ring: var(--wb-tint-selected); background-color: var(--wb-tint-selected);'),
    ('.wb-blk .wb-blk-rail-btn.is-touch::before', 'content: ""; position: absolute; inset: -4px;'),
    ('.wb-blk-rail-btn .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-blk-ring);'),
    ('.wb-blk-rail-btn .wb-blk-avatar-mark.is-working', 'background-color: var(--pui-success);'),
    ('.wb-blk-rail-btn .wb-blk-avatar-mark.is-held, .wb-blk-rail-btn .wb-blk-avatar-mark.is-not-accepted', 'background-color: var(--wb-blk-ring); border: 2px solid var(--pui-warn);'),
    ('.wb-blk-rail-btn .wb-blk-avatar-mark.is-loading', 'background-color: var(--wb-blk-ring); border: 2px solid var(--pui-muted);'),
    ('.wb-blk-rail.has-more-end::after, .wb-blk-rail.has-more-start::before', 'content: ""; position: absolute; left: 0; right: 0; height: 24px; pointer-events: none; z-index: 1;'),
    ('.wb-blk-rail.has-more-end::after', 'bottom: 0; border-radius: 0 0 var(--pui-radius) var(--pui-radius); background: linear-gradient(to top, var(--wb-raised), transparent);'),
    ('.wb-blk-rail.has-more-start::before', 'top: 0; border-radius: var(--pui-radius) var(--pui-radius) 0 0; background: linear-gradient(to bottom, var(--wb-raised), transparent);'),
    ('.wb-blk-rail.is-row', 'flex-direction: row; width: auto; height: var(--wb-control-h); max-width: var(--wb-blk-row-max, calc(100vw - 2 * var(--wb-edge) - 106px - var(--wb-rail-gap))); max-height: none;'),
    ('.wb-blk-rail.is-row > .wb-blk-rail-body', 'flex-direction: row; align-items: center; height: calc(100% + 10px); margin: -5px 0; padding: 5px 0; overflow-x: auto; overflow-y: hidden;'),
    ('.wb-blk-rail.is-row .wb-blk-rail-rule', 'align-self: stretch; width: var(--pui-border-width); height: auto; margin: 6px 1px;'),
    ('.wb-blk .wb-blk-rail.is-row .wb-blk-rail-btn', 'height: calc(var(--wb-control-h) - 2 * var(--pui-border-width));'),
    ('.wb-blk .wb-blk-rail.is-row .wb-blk-rail-btn:focus-visible', 'outline-offset: -2px;'),
    ('.wb-blk .wb-blk-rail.is-row .wb-blk-rail-btn::before', 'content: ""; position: absolute; inset: -5px -4px;'),
    ('.wb-blk .wb-blk-rail.is-row .wb-blk-rail-body > .wb-blk-rail-btn:first-child::before', 'left: 0;'),
    ('.wb-blk .wb-blk-rail.is-row .wb-blk-rail-body > .wb-blk-rail-btn:last-child::before', 'right: 0;'),
    ('.wb-blk-rail.is-row.has-more-end::after, .wb-blk-rail.is-row.has-more-start::before', 'top: var(--pui-border-width); bottom: auto; height: calc(var(--wb-control-h) - 2 * var(--pui-border-width)); width: 24px;'),
    ('.wb-blk-rail.is-row.has-more-end::after', 'left: auto; right: 0; border-radius: 0 var(--pui-radius) var(--pui-radius) 0; background: linear-gradient(to left, var(--wb-raised), transparent);'),
    ('.wb-blk-rail.is-row.has-more-start::before', 'left: 0; right: auto; border-radius: var(--pui-radius) 0 0 var(--pui-radius); background: linear-gradient(to right, var(--wb-raised), transparent);'),
    ('.wb-blk-rail.is-row.has-more-end, .wb-blk-rail.is-row.has-more-start', 'height: auto;'),
    ('.wb-blk-rail.is-row.has-more-end > .wb-blk-rail-body, .wb-blk-rail.is-row.has-more-start > .wb-blk-rail-body', 'height: auto; margin: 0; padding: 0; align-items: flex-start; scrollbar-width: auto; scrollbar-color: auto;'),
    ('.wb-blk-rail.is-row.has-more-end > .wb-blk-rail-body::-webkit-scrollbar, .wb-blk-rail.is-row.has-more-start > .wb-blk-rail-body::-webkit-scrollbar', 'display: block; height: 6px; background: transparent;'),
    ('.wb-blk-rail.is-row.has-more-end > .wb-blk-rail-body::-webkit-scrollbar-thumb, .wb-blk-rail.is-row.has-more-start > .wb-blk-rail-body::-webkit-scrollbar-thumb', 'background-color: var(--pui-text-muted); border-radius: 9999px; border: 1px solid transparent; background-clip: padding-box;'),
    ('.wb-blk-rail.is-row.has-more-end .wb-blk-rail-rule, .wb-blk-rail.is-row.has-more-start .wb-blk-rail-rule', 'align-self: auto; height: calc(var(--wb-control-h) - 2 * var(--pui-border-width) - 12px);'),
    ('.wb-blk .wb-blk-rail.is-row.has-more-end .wb-blk-rail-btn::before, .wb-blk .wb-blk-rail.is-row.has-more-start .wb-blk-rail-btn::before', 'inset: 0 -4px;'),
    ('.wb-blk-rail-host > .pui-dropdown.wb-blk-rail-card', 'position: absolute; position-area: none; inset: auto; right: calc(100% + var(--wb-rail-gap)); top: var(--wb-y, 0px); z-index: 6; box-sizing: border-box; width: 280px; min-width: 0; margin: 0; padding: 8px 12px; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text); font-size: 12px; line-height: 1.5; overflow-wrap: anywhere;'),
    ('.wb-blk-rail-host > .pui-dropdown.wb-blk-rail-card[hidden]', 'display: none;'),
    ('.wb-blk-rail-card::before', 'content: ""; position: absolute; right: -5px; top: 14px; width: 8px; height: 8px; box-sizing: border-box; background-color: var(--wb-raised); border-right: var(--pui-border-width) solid var(--pui-border); border-top: var(--pui-border-width) solid var(--pui-border); rotate: 45deg;'),
    ('.wb-blk-rail-card.is-below::before', 'top: auto; bottom: 14px;'),
    ('.wb-blk-rail-card > p', 'margin: 0; max-width: 100%;'),
    ('.wb-blk-rail-card-who', 'display: flex; align-items: baseline; gap: 6px; min-width: 0;'),
    ('.wb-blk-rail-card-who > .wb-blk-name-link', 'flex: none; font-size: 13px; font-weight: 600;'),
    ('.wb-blk-avatar.wb-blk-rail-card-av', 'flex: none; align-self: center; width: 20px; height: 20px; margin-right: -2px;'),
    ('.wb-blk-rail-card-av > .wb-blk-avatar-art', 'width: 20px; height: 20px;'),
    ('.wb-blk-rail-sw.is-working', 'color: var(--pui-success-ink, color-mix(in oklab, var(--pui-success), var(--pui-text) 25%));'),
    ('.wb-blk-rail-sw.is-waiting, .wb-blk-rail-sw.is-held, .wb-blk-rail-sw.is-not-accepted', 'color: var(--pui-warn-ink, color-mix(in oklab, var(--pui-warn), var(--pui-text) 25%));'),
    ('.wb-blk-rail-sw.is-idle, .wb-blk-rail-sw.is-off, .wb-blk-rail-sw.is-queued, .wb-blk-rail-sw.is-loading', 'color: var(--pui-text-muted);'),
    ('.wb-blk-rail-card > .wb-blk-rail-card-task', 'margin-top: 4px; font-size: 13px; line-height: 1.4; font-weight: 600;'),
    ('.wb-blk-rail-step', 'display: flex; flex-wrap: wrap; align-items: flex-start; column-gap: 6px; row-gap: 0; min-width: 0;'),
    ('.wb-blk-rail-step > .wb-icon', 'flex: none; margin-top: 2px; color: var(--wb-kind-doing);'),
    ('.wb-blk-rail-step > .wb-blk-rail-kind', 'flex: none;'),
    ('.wb-blk-rail-target', 'flex: 1 1 12em; min-width: 0; white-space: normal; overflow-wrap: anywhere;'),
    ('.wb-blk-rail-card-dec', 'display: flex; align-items: center; gap: 6px;'),
    ('.wb-blk-rail-card > .wb-blk-rail-card-link', 'margin-top: 4px; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);'),
    ('.wb-blk-rail-card > .wb-blk-rail-card-link:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk .wb-blk-rail-card a:focus-visible', 'border-radius: 2px;'),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawing of the step icon of "running a check" (UB-21, the long-text card), as a file of icons/
CIRCLE_CHECK = '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>'


def ub21_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-21 agent rail --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the tokens and the icon ------------------------------------------------------------------------------------------


def test_the_agent_rail_rules():
    section = strip_comments(ub21_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no url"
    # the boards' measures: a 46 px rail of 36 px buttons, the 280 px card 8 px to its left, the 24 px fades, the hover tint and the open-control tint
    assert rule(".wb-blk-rail")["width"] == "var(--wb-rail-w)"
    assert rule(".wb-blk-rail-host > .pui-dropdown.wb-blk-rail-card")["width"] == "280px"
    assert rule(".wb-blk-rail-host > .pui-dropdown.wb-blk-rail-card")["right"] == "calc(100% + var(--wb-rail-gap))"
    assert rule(".wb-blk .wb-blk-rail-btn:hover")["background-color"] == "var(--wb-sunken)"
    assert rule('.wb-blk .wb-blk-rail-btn[aria-expanded="true"]')["background-color"] == "var(--wb-tint-selected)"
    # the selected tint is written after the hover, with the same weight, so a hover on the selected avatar keeps the tint
    css = CSS.read_text(encoding="utf-8")
    assert css.index(".wb-blk .wb-blk-rail-btn:hover {") < css.index('.wb-blk .wb-blk-rail-btn[aria-expanded="true"] {')
    # the card and the rail never animate: reduced motion changes nothing
    assert "transition" not in section and "animation" not in section


def test_the_rail_tokens_are_on_root():
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    root = re.search(r"^:root \{\n(.*?)^\}", base, re.S | re.M).group(1)
    stripped = [re.sub(r"\s*/\*.*", "", ln).strip() for ln in root.splitlines()]
    assert "--wb-rail-w: calc(var(--wb-control-h) + 8px + 2 * var(--pui-border-width));" in stripped
    assert "--wb-rail-gap: 8px;" in stripped


def test_the_new_icon_is_a_file_and_a_name():
    assert (INTERFACE / "icons" / "circle-check.svg").read_text(encoding="utf-8") == WRAPPER + CIRCLE_CHECK + "\n"
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name in ("circle-check", "pencil"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_reach_nothing():
    rail = (BLOCKS / "agent-rail.js").read_text(encoding="utf-8")
    model = (BLOCKS / "agent-rail-model.js").read_text(encoding="utf-8")
    assert re.findall(r"""from\s+["']([^"']+)["']""", rail) == ["../dom.js", "../frame/icons.js", "./children.js", "./bust.js", "./agent-rail-model.js"]
    assert re.findall(r"""from\s+["']([^"']+)["']""", model) == ["../format.js"]
    assert not re.search(r"\b(?:document|window)\.\w", model), "the model is pure"
    for text in (rail, model):
        assert "<svg" not in text and "innerHTML" not in text and "location" not in text


# --- the model -------------------------------------------------------------------------------------------------------------------

MODEL = r"""
import "@FAKE@";
import * as m from "@JS@/blocks/agent-rail-model.js";
const ada = { id: "ada", room: "engineering", state: "working" };
const names = ["working", "waiting", "held", "queued", "idle", "off"].map((state) => m.avatarName({ id: "clara", room: "design", state }));
const many = [{ id: "reception", room: "reception" }, { id: "ada", room: "engineering" }, { id: "eve", room: "engineering" }, { id: "bruno", room: "marketing" }];
console.log(JSON.stringify({
  names, notAccepted: m.avatarName(ada, { accepted: false }), notRead: m.avatarName(ada, { statesRead: false }), both: m.avatarName(ada, { accepted: false, statesRead: false }),
  marks: [m.markOf(ada), m.markOf(ada, { accepted: false }), m.markOf(ada, { statesRead: false }), m.markOf({ id: "x", room: "x" })],
  card: m.cardName(ada), rail: m.railName("Northwind site"), reception: m.nameOf({ id: "reception", room: "reception" }),
  task: m.taskLine({ id: 12, number: 12, title: "Write the pricing page" }),
  more: [m.moreTasksLine(0), m.moreTasksLine(undefined), m.moreTasksLine(1), m.moreTasksLine(3)], dec: [m.decisionsWord(1), m.decisionsWord(2)],
  rules: many.map((_, i) => m.ruleBefore(many, i)),
  column: ["ArrowDown", "ArrowUp", "Home", "End", "ArrowRight", "Enter"].map((k) => m.nextIndex(k, 1, 4, "column")),
  ends: [m.nextIndex("ArrowDown", 3, 4, "column"), m.nextIndex("ArrowUp", 0, 4, "column"), m.nextIndex("ArrowDown", 0, 0, "column")],
  row: ["ArrowRight", "ArrowLeft", "ArrowDown", "Home", "End"].map((k) => m.nextIndex(k, 1, 4, "row")),
  fades: [m.fadesOf({ offset: 0, size: 566, total: 1200 }), m.fadesOf({ offset: 300, size: 566, total: 1200 }), m.fadesOf({ offset: 634, size: 566, total: 1200 }), m.fadesOf({ offset: 0, size: 181, total: 181 }), m.fadesOf({})],
  place: [m.cardPlacement({ avatarTop: 50, avatarHeight: 36, cardHeight: 170, hostTop: 100, areaBottom: 900 }), m.cardPlacement({ avatarTop: 140, avatarHeight: 36, cardHeight: 80, hostTop: 100, areaBottom: 290 })],
  words: [m.NO_TASK, m.OPEN_TASK, m.NOT_ACCEPTED, m.NOT_READ],
}));
"""


@needs_node
def test_the_words_the_names_the_keys_the_fades_and_the_placement(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["names"] == ["Clara, working", "Clara, waiting for you", "Clara, held", "Clara, queued", "Clara, idle", "Clara, off"]
    assert o["notAccepted"] == "Ada, not accepted" and o["notRead"] == "Ada, state not read yet" and o["both"] == "Ada, not accepted"
    assert o["marks"] == ["working", "not-accepted", "loading", "idle"]
    assert o["card"] == "Ada, working, now" and o["rail"] == "Agents of Northwind site" and o["reception"] == "Reception"
    assert o["task"] == "#12 · Write the pricing page"
    assert o["more"] == [None, None, "1 more task running", "3 more tasks running"]
    assert o["dec"] == ["decision waiting for you", "decisions waiting for you"]
    assert o["rules"] == [False, True, False, True], "a rule between two rooms only"
    assert o["column"] == [2, 0, 0, 3, None, None] and o["ends"] == [3, 0, None]
    assert o["row"] == [2, 0, None, 0, 3]
    assert o["fades"] == [{"start": False, "end": True}, {"start": True, "end": True}, {"start": True, "end": False}, {"start": False, "end": False}, {"start": False, "end": False}]
    assert o["place"] == [{"top": 50, "below": False}, {"top": 96, "below": True}], "level with the avatar, or its foot level with the avatar's foot"
    assert o["words"] == ["No task right now", "Open the task", "not accepted", "state not read yet"]


# --- the rail ----------------------------------------------------------------------------------------------------------------------

SETUP = r"""
import "@FAKE@";
import { createAgentRail, HOVER_DELAY, CLOSE_GRACE } from "@JS@/blocks/agent-rail.js";
const opened = [];
const queue = [];
const timers = { set: (fn, ms) => { queue.push({ fn, ms, live: true }); return queue.length - 1; }, clear: (i) => { if (queue[i]) queue[i].live = false; } };
const run = () => { const due = queue.filter((t) => t.live); due.forEach((t) => { t.live = false; t.fn(); }); return due.map((t) => t.ms); };
const ADA = { id: "ada", room: "engineering", area: "Engineering", state: "working", task: { id: 12, number: 12, title: "Write the pricing page" },
  step: { icon: "pencil", word: "writing", target: "site/pricing.html" }, moreTasks: 1, decisions: 1 };
const FOUR = [{ id: "reception", room: "reception", state: "idle" }, ADA, { id: "bruno", room: "marketing", area: "Marketing", state: "waiting", decisions: 1 },
  { id: "clara", room: "design", area: "Design", state: "idle" }];
const make = (extra = {}) => createAgentRail({ onOpen: (id) => opened.push(id), agentHref: (id) => `#/p/northwind-site/agent/${id}`,
  taskHref: (t) => `#/p/northwind-site/task/${t.id}`, timers, ...extra });
const fire = (node, type, ev = {}) => (node.listeners[type] || []).forEach((fn) => fn({ preventDefault() { ev.prevented = true; }, stopPropagation() { ev.stopped = true; }, ...ev }));
const press = (node, key) => { const ev = { key }; (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() { ev.prevented = true; }, stopPropagation() { ev.stopped = true; } })); return ev; };
const focus = (node) => { node.focus(); fire(node, "focus"); };
const btns = (r) => r.el.querySelectorAll(".wb-blk-rail-btn");
const byName = (r, name) => btns(r).find((b) => b.attrs.title === name);
const d = (n) => ({ cls: n.attrs.class, label: n.attrs["aria-label"] || null, title: n.attrs.title || null, expanded: n.attrs["aria-expanded"] || null,
  tabindex: n.attrs.tabindex || null, type: n.attrs.type || null, described: n.attrs["aria-describedby"] || null,
  mark: n.querySelector(".wb-blk-avatar-mark") ? n.querySelector(".wb-blk-avatar-mark").attrs.class : null,
  avatarHidden: n.querySelector(".wb-blk-avatar") ? n.querySelector(".wb-blk-avatar").attrs["aria-hidden"] : null });
const body = (r) => r.el.querySelector(".wb-blk-rail-body").children.map((c) => (c.cls().includes("wb-blk-rail-rule") ? ["rule", c.attrs.role] : ["avatar", c.attrs.title]));
const cardOf = (r) => { const c = r.el.querySelector(".wb-blk-rail-card"); return c ? { hidden: c.hidden, label: c.attrs["aria-label"] || null, id: c.attrs.id, role: c.attrs.role, cls: c.attrs.class,
  lines: c.children.map((p) => ({ tag: p.tagName, cls: p.attrs.class || "", text: p.textContent, href: p.attrs.href || null, title: p.attrs.title || null,
    kids: p.children.filter((k) => k.attrs).map((k) => ({ tag: k.tagName, cls: k.attrs.class || "", text: k.textContent, href: k.attrs.href || null, tabindex: k.attrs.tabindex || null })) })) } : null; };
"""

RAIL = SETUP + r"""
const r = make();
const before = { hidden: r.el.hidden, kids: r.el.querySelector(".wb-blk-rail-body").children.length };
r.set({ project: "Northwind site", agents: FOUR });
const root = { cls: r.el.attrs.class, hidden: r.el.hidden };
const tb = r.el.querySelector(".wb-blk-rail");
const toolbar = { cls: tb.attrs.class, role: tb.attrs.role, orientation: tb.attrs["aria-orientation"], label: tb.attrs["aria-label"] };
const first = btns(r).map(d);
const order = body(r);
const kept = btns(r);
r.set({ project: "Northwind site", agents: FOUR.map((a) => (a.id === "clara" ? { ...a, state: "working" } : a)) });
const after = btns(r).map(d);
const same = btns(r).every((b, i) => b === kept[i]) && kept.every((b) => !b.dropped);
r.set({ project: "Northwind site", agents: FOUR, accepted: false });
const notAccepted = btns(r).map(d);
r.set({ project: "Northwind site", agents: FOUR, statesRead: false });
const notRead = btns(r).map(d);
r.set({ project: "Northwind site", agents: FOUR, selected: "ada" });
const selected = btns(r).map((b) => b.attrs["aria-expanded"]);
r.set({ project: "Northwind site", agents: [] });
const empty = { hidden: r.el.hidden, kids: r.el.querySelector(".wb-blk-rail-body").children.length };
r.set({ project: "Northwind site", agents: null });
const unread = r.el.hidden;
btns; r.set({ project: "Northwind site", agents: FOUR });
byName(r, "Bruno").click();
console.log(JSON.stringify({ before, root, toolbar, first, order, after, same, notAccepted, notRead, selected, empty, unread, opened, card: cardOf(r) }));
"""


@needs_node
def test_the_rail_its_avatars_its_rules_and_its_states(tmp_path):
    o = run_node(tmp_path, RAIL)
    assert o["before"] == {"hidden": True, "kids": 0}, "not drawn before the agents are read"
    assert o["root"] == {"cls": "wb-blk wb-blk-rail-host", "hidden": False}
    assert o["toolbar"] == {"cls": "wb-blk-rail", "role": "toolbar", "orientation": "vertical", "label": "Agents of Northwind site"}
    labels = ["Reception, idle", "Ada, working", "Bruno, waiting for you", "Clara, idle"]
    assert [b["label"] for b in o["first"]] == labels
    assert [b["title"] for b in o["first"]] == ["Reception", "Ada", "Bruno", "Clara"], "the name in the tooltip, none drawn"
    for b in o["first"]:
        assert b["cls"] == "pui-btn pui-link pui-surface wb-blk-rail-btn" and b["type"] == "button" and b["expanded"] == "false" and b["avatarHidden"] == "true"
    assert [b["mark"] for b in o["first"]] == ["wb-blk-avatar-mark is-idle", "wb-blk-avatar-mark is-working", "wb-blk-avatar-mark is-waiting", "wb-blk-avatar-mark is-idle"]
    assert [b["tabindex"] for b in o["first"]] == ["0", "-1", "-1", "-1"], "one Tab stop, the Reception first"
    assert o["order"] == [["avatar", "Reception"], ["rule", "separator"], ["avatar", "Ada"], ["rule", "separator"], ["avatar", "Bruno"], ["rule", "separator"], ["avatar", "Clara"]]
    assert o["after"][3]["mark"] == "wb-blk-avatar-mark is-working" and o["after"][3]["label"] == "Clara, working"
    assert o["same"], "nothing jumps when a state changes: the same buttons stay, only the marks change"
    assert [b["label"] for b in o["notAccepted"]] == ["Reception, not accepted", "Ada, not accepted", "Bruno, not accepted", "Clara, not accepted"]
    assert {b["mark"] for b in o["notAccepted"]} == {"wb-blk-avatar-mark is-not-accepted"}
    assert [b["label"] for b in o["notRead"]] == ["Reception, state not read yet", "Ada, state not read yet", "Bruno, state not read yet", "Clara, state not read yet"]
    assert {b["mark"] for b in o["notRead"]} == {"wb-blk-avatar-mark is-loading"}
    assert o["selected"] == ["false", "true", "false", "false"], "the open drawer's agent takes the open-control tint"
    assert o["empty"] == {"hidden": True, "kids": 0} and o["unread"] is True, "no agent, or not read yet: the rail is not drawn"
    assert o["opened"] == ["bruno"], "a click opens the agent's drawer through the handler"
    assert o["card"]["hidden"] is True


KEYS = SETUP + r"""
const r = make();
r.set({ project: "Northwind site", agents: FOUR });
const [rec, ada, bruno, clara] = btns(r);
const steps = [];
const log = (ev) => steps.push([document.activeElement ? document.activeElement.attrs.title : null, btns(r).map((b) => b.attrs.tabindex).join(""), !!ev.prevented]);
// the focus moves with the arrow keys; `focus` listeners run as the browser would run them
const via = (node, key) => { const before = document.activeElement; const ev = press(node, key); if (document.activeElement !== before) fire(document.activeElement, "focus"); log(ev); };
focus(rec); log({});
via(rec, "ArrowDown"); via(ada, "ArrowDown"); via(bruno, "ArrowDown"); via(clara, "ArrowDown"); via(clara, "ArrowUp"); via(bruno, "Home"); via(rec, "End"); via(clara, "ArrowRight"); via(clara, "Tab");
// a re-render keeps the last focused avatar as the Tab stop
r.set({ project: "Northwind site", agents: FOUR });
const kept = btns(r).map((b) => b.attrs.tabindex).join("");
const row = make({ layout: "row" });
row.set({ project: "Northwind site", agents: FOUR });
const [r0, r1] = btns(row);
focus(r0);
const rowSteps = [];
const rv = (node, key) => { const before = document.activeElement; const ev = press(node, key); if (document.activeElement !== before) fire(document.activeElement, "focus"); rowSteps.push([document.activeElement.attrs.title, !!ev.prevented]); };
rv(r0, "ArrowRight"); rv(r1, "ArrowDown"); rv(r1, "ArrowLeft");
const rowTb = row.el.querySelector(".wb-blk-rail");
console.log(JSON.stringify({ steps, kept, rowSteps, rowTb: { cls: rowTb.attrs.class, orientation: rowTb.attrs["aria-orientation"] }, rowCard: row.el.querySelector(".wb-blk-rail-card") === null }));
"""


@needs_node
def test_one_tab_stop_and_the_arrow_keys(tmp_path):
    o = run_node(tmp_path, KEYS)
    titles = [s[0] for s in o["steps"]]
    assert titles == ["Reception", "Ada", "Bruno", "Clara", "Clara", "Bruno", "Reception", "Clara", "Clara", "Clara"], "down, up, Home and End; no wrap; the left and right arrows are not the column's"
    stops = [s[1] for s in o["steps"]]
    assert stops == ["0-1-1-1", "-10-1-1", "-1-10-1", "-1-1-10", "-1-1-10", "-1-10-1", "0-1-1-1", "-1-1-10", "-1-1-10", "-1-1-10"], "the roving Tab stop follows the focus"
    assert [s[2] for s in o["steps"]] == [False, True, True, True, True, True, True, True, False, False], "a key of the rail is the rail's; Tab and the other arrows go on"
    assert o["kept"] == "-1-1-10", "a re-render keeps the avatar last focused as the Tab stop"
    assert o["rowTb"] == {"cls": "wb-blk-rail is-row", "orientation": "horizontal"}
    assert o["rowSteps"] == [["Ada", True], ["Ada", False], ["Reception", True]], "the phone's row moves with the left and right arrows"
    assert o["rowCard"] is True, "the phone has no hover card"


CARD = SETUP + r"""
const r = make();
r.set({ project: "Northwind site", agents: FOUR });
const [rec, ada, bruno, clara] = btns(r);
const seen = {};
// hover: the card waits about 300 ms
fire(ada, "mouseenter");
seen.waiting = { hidden: cardOf(r).hidden, delays: queue.filter((t) => t.live).map((t) => t.ms) };
run();
seen.ada = cardOf(r);
seen.described = ada.attrs["aria-describedby"] === seen.ada.id;
// the pointer leaves the avatar for the card: the card stays
fire(ada, "mouseleave");
const card = r.el.querySelector(".wb-blk-rail-card");
fire(card, "mouseenter");
seen.grace = run();
seen.overCard = cardOf(r).hidden;
fire(card, "mouseleave");
seen.leftBoth = run();
seen.closed = { hidden: cardOf(r).hidden, described: ada.attrs["aria-describedby"] || null };
// a card already open follows the pointer to the next avatar at once
fire(ada, "mouseenter"); run();
fire(ada, "mouseleave"); fire(bruno, "mouseenter");
seen.follow = { label: cardOf(r).label, live: queue.filter((t) => t.live).length };
seen.bruno = cardOf(r);
fire(bruno, "mouseleave"); run();
// keyboard focus: at once; a press of the pointer: no card
clara.matches = () => false;
focus(clara);
seen.pointerFocus = cardOf(r).hidden;
clara.matches = (s) => s === ":focus-visible";
focus(clara);
seen.clara = cardOf(r);
// Escape on the avatar closes the card and stops there; a second Escape goes on to the page
const esc1 = press(clara, "Escape");
const esc2 = press(clara, "Escape");
seen.escape = { hidden: cardOf(r).hidden, first: !!esc1.stopped, second: !!esc2.stopped, focus: document.activeElement.attrs.title };
// Tab into the card keeps it; Escape inside it closes it and gives the focus back to the avatar
focus(ada);
const link = r.el.querySelector(".wb-blk-rail-card-link");
fire(ada, "blur", { relatedTarget: link });
seen.tabIn = cardOf(r).hidden;
link.focus();
const esc3 = { key: "Escape" };
(card.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", stopPropagation() { esc3.stopped = true; }, preventDefault() {} }));
seen.escapeInCard = { hidden: cardOf(r).hidden, focus: document.activeElement.attrs.title, stopped: !!esc3.stopped };
// leaving the card for the page closes it
focus(ada);
fire(card, "focusout", { relatedTarget: null });
seen.focusOut = cardOf(r).hidden;
// the card closes when its agent's drawer opens
focus(ada);
r.set({ project: "Northwind site", agents: FOUR, selected: "ada" });
seen.drawer = cardOf(r).hidden;
focus(ada);
seen.selectedNoCard = cardOf(r).hidden;
// plurals, and a card that follows a change of its agent while it shows
r.set({ project: "Northwind site", agents: FOUR });
r.showCard("ada");
r.set({ project: "Northwind site", agents: FOUR.map((a) => (a.id === "ada" ? { ...a, moreTasks: 3, decisions: 2 } : a)) });
seen.plural = cardOf(r).lines.map((l) => l.text);
r.showCard("reception");
seen.reception = cardOf(r).lines.map((l) => l.text);
r.set({ project: "Northwind site", agents: FOUR, accepted: false });
seen.notAccepted = { label: cardOf(r).label, state: cardOf(r).lines[1] };
console.log(JSON.stringify(seen));
"""


@needs_node
def test_the_hover_card_opens_stays_and_closes_as_the_boards_say(tmp_path):
    o = run_node(tmp_path, CARD)
    assert o["waiting"] == {"hidden": True, "delays": [300]}, "the card opens after about 300 ms of hover"
    ada = o["ada"]
    assert ada["hidden"] is False and ada["role"] == "group" and ada["label"] == "Ada, working, now" and ada["cls"] == "pui-dropdown wb-blk-rail-card"
    assert o["described"] is True
    lines = ada["lines"]
    assert [(l["tag"], l["text"]) for l in lines] == [
        ("P", "AdaEngineering"), ("P", "working"), ("P", "#12 · Write the pricing page"), ("P", "writingsite/pricing.html"),
        ("P", "1 more task running"), ("P", "1decision waiting for you"), ("A", "Open the task"),
    ]
    who = lines[0]
    assert who["cls"] == "wb-blk-rail-card-who"
    assert [k["cls"] for k in who["kids"]] == ["wb-blk-avatar wb-blk-rail-card-av", "wb-blk-name-link", "wb-blk-t-small wb-blk-t-muted"], "her 20 px avatar just before the name, the area muted"
    assert who["kids"][1]["href"] == "#/p/northwind-site/agent/ada" and who["kids"][1]["tabindex"] == "-1", "the name link opens her drawer, as the avatar does; Tab skips it"
    assert lines[1]["cls"] == "wb-blk-t-small wb-blk-rail-sw is-working"
    assert lines[2]["cls"] == "wb-blk-rail-card-task"
    assert lines[3]["cls"] == "wb-blk-t-small wb-blk-t-muted wb-blk-rail-step" and lines[3]["title"] == "writing site/pricing.html"
    assert [k["cls"] for k in lines[3]["kids"]] == ["wb-icon wb-icon-pencil wb-i16", "wb-blk-rail-kind", "wb-blk-t-code wb-blk-rail-target"]
    assert lines[5]["kids"][0]["cls"] == "pui-badge pui-soft pui-warn pui-rounded-full" and lines[5]["kids"][0]["text"] == "1"
    assert lines[6]["cls"] == "wb-blk-rail-card-link" and lines[6]["href"] == "#/p/northwind-site/task/12"
    assert o["grace"] == [] and o["overCard"] is False, "the pointer reaching the card stops its closing: it stays while the pointer is on it"
    assert o["leftBoth"] == [150] and o["closed"] == {"hidden": True, "described": None}, "it closes when the pointer leaves both"
    assert o["follow"] == {"label": "Bruno, waiting for you, now", "live": 0}, "no timer is left waiting: the open card moved at once"
    bruno = [(l["tag"], l["text"]) for l in o["bruno"]["lines"]]
    assert bruno == [("P", "BrunoMarketing"), ("P", "waiting for you"), ("P", "No task right now"), ("P", "1decision waiting for you")], "no task: no step, no link"
    assert o["pointerFocus"] is True, "a press of the pointer opens no card"
    clara = [(l["tag"], l["text"]) for l in o["clara"]["lines"]]
    assert clara == [("P", "ClaraDesign"), ("P", "idle"), ("P", "No task right now")] and o["clara"]["hidden"] is False, "keyboard focus opens the card at once"
    assert o["clara"]["lines"][1]["cls"] == "wb-blk-t-small wb-blk-rail-sw is-idle"
    assert o["escape"] == {"hidden": True, "first": True, "second": False, "focus": "Clara"}, "Escape closes it and leaves the focus on the avatar"
    assert o["tabIn"] is False, "Tab from the avatar moves into the card, which stays"
    assert o["escapeInCard"] == {"hidden": True, "focus": "Ada", "stopped": True}
    assert o["focusOut"] is True
    assert o["drawer"] is True and o["selectedNoCard"] is True, "the card closes when the agent's drawer opens, and the drawer holds the detail"
    assert o["plural"][4:6] == ["3 more tasks running", "2decisions waiting for you"]
    assert o["reception"] == ["Reception", "idle", "No task right now"], "the Reception has no area"
    assert o["notAccepted"]["label"] == "Reception, not accepted, now" and o["notAccepted"]["state"]["cls"] == "wb-blk-t-small wb-blk-rail-sw is-not-accepted"


# --- the gallery -------------------------------------------------------------------------------------------------------------------

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-21/")]

CAPTIONS = {
    "ub-21/default": "Default, Northwind site: the four agents in the left list’s order (the Reception, then Engineering, Marketing and Design, the configuration’s order), a thin rule between rooms; each avatar is the free-standing 30 px bust in a 36 px button with its 8 px state mark. The rail is 46 px wide and as tall as its avatars, up to its maximum",
    "ub-21/not-accepted": "The project’s configuration is not accepted: every mark takes the outline warn style and each avatar is named “<name>, not accepted”; the order stays",
    "ub-21/states-not-read": "The agents are read but their states are not yet: each mark is the muted outline, named “<name>, state not read yet”. Until the agents themselves are read the rail is not drawn",
    "ub-21/max": "About 30 agents (the Reception and 30 rooms): the rail at its maximum height on the computer, 566 px on the 900 px screen (from under the top bar to 8 px above the floating world group, which stands 82 px above the screen’s foot); it scrolls inside with the thin bar and opens at the top, so the soft fade stands at its foot, the edge that has more. The busts repeat the three exported figures",
    "ub-21/max-live": "The same rail at its maximum, a live scroll: it opens at its top with the fade at its foot; scrolled to its middle, a fade stands at both edges, since both have more. No scroll position is drawn (block rule 65). Nothing animates, so reduced motion changes nothing",
    "ub-21/phone-row": "On the phone: the rail is a row, as tall as the zoom buttons it stands beside (36 px, the border included) and as wide as its avatars, 155 px for four: the 36 px button of each avatar, the thin vertical rule between rooms, in the left list’s order from left to right. Its touch area is a 44 px invisible hit area",
    "ub-21/phone-row-max": "On the phone, about 30 agents: the same row at its maximum width, 244 px (the space left of the zoom buttons and fit in a 390 px frame, about 6 avatars), a live sideways scroll that opens at its start, the fade at its far end; scrolled to its middle, a fade stands at both ends, since both have more. Past that it shows its thin scroll bar in a track under the avatars, the avatars staying level with the zoom buttons; live, it opens at its start and scrolls sideways inside",
    "ub-21/avatar-default": "Default: no fill",
    "ub-21/avatar-working": "Working: the success square; named “Ada, working”",
    "ub-21/avatar-hover": "Hover: the sunken fill; the mark’s ring follows the fill; the card opens after about 300 ms",
    "ub-21/avatar-waiting": "Waiting for you: the solid warn square; named “Bruno, waiting for you”",
    "ub-21/avatar-focus": "Focus-visible: the ordinary ring, 2 px, 2 px off; the card opens at once",
    "ub-21/avatar-held": "Held: the outline warn square; named “Clara, held”",
    "ub-21/avatar-selected": "Selected: Ada’s drawer is open, so her avatar takes the open-control tint (aria-expanded)",
    "ub-21/avatar-queued": "Queued: the muted square; named “Clara, queued”",
    "ub-21/avatar-selected-focus": "Selected with keyboard focus: the tint and the ring",
    "ub-21/avatar-idle": "Idle: the muted square; named “Clara, idle”",
    "ub-21/avatar-selected-hover": "Hover on the selected avatar: the tint stays",
    "ub-21/avatar-off": "Off: the muted square; named “Clara, off”",
    "ub-21/avatar-touch": "Phone: the same 36 px button; its touch area is a 44 px invisible hit area, never a visible box",
    "ub-21/avatar-not-accepted": "Not accepted (the project’s): the outline warn square; named “Ada, not accepted”",
    "ub-21/avatar-not-read": "State not read yet: the muted outline; named “Ada, state not read yet”",
    "ub-21/card-ada": "Ada, working: name (the name link opens her drawer, as a click on the avatar does), area and state; the current task, the task of her newest step, as “#12 · Write the pricing page”; the step in progress, its kind’s icon and word and its target in mono, as the list’s activity line; “1 more task running” when more than one runs; the decisions waiting from her with the amber count; then “Open the task”, which opens the task detail (block 16) Her avatar (20 px) stands just before the name.",
    "ub-21/card-long": "Long text: the task title wraps whole on as many lines as it needs, and the target the runtime cut at 80 characters wraps whole in mono; the card keeps its 280 px",
    "ub-21/card-bruno": "Bruno, waiting for you, with no task running: “No task right now” and his one decision waiting; no link, since no task runs",
    "ub-21/card-keyboard": "Keyboard: the arrow keys moved the focus to Bruno, so his card opens at once beside him; Escape closes it and leaves the focus on Bruno",
    "ub-21/card-flipped": "An avatar near the rail’s foot: the card would leave the free area, so its foot is aligned with the avatar’s foot instead, the pointer still at the avatar",
    "ub-21/card-idle": "Clara, idle: the idle variant, “No task right now”, and no link",
    "ub-21/card-tab": "Tab from the focused avatar moves into its card: the focus on “Open the task”; Shift+Tab goes back to the avatar, Enter opens the task",
    "ub-21/place-default": "SCREEN-3 on a computer at 1280 px, the default: the rail stands at the screen’s right edge, 16 px from it, its top level with the list’s top and the panels’, under the top bar, with the floating world group at the column’s foot; the left list stands at the left edge, 16 px from it (its full markup: Back to the city, the counters, the tabs, the search and the filters), so the rail never covers it. The rail shows only the agents of the project shown, in the list’s order; its foot stands far above the feed’s line, its maximum",
    "ub-21/place-hover": "Hover on Bruno: after about 300 ms his card opens to the rail’s left, 8 px from it, aligned with his avatar, over the list; it stays while the pointer is on it, so a link in it can be pressed, and closes when the pointer leaves both, or with Escape. No other panel moves",
    "ub-21/place-keyboard": "Keyboard: Tab reaches the rail as one stop (the Reception first, or the avatar last focused), the down arrow moves to Ada and her card opens at once; the list’s Ada row is not selected, since no drawer is open",
    "ub-21/place-drawer": "Enter on Ada (or a click): her agent drawer (block 8) opens in the right drawer at #/p/<id>/agent/ada; her avatar takes the open-control tint and keeps the focus, her list row takes the selected fill, and the card closes, since the drawer now holds her detail; the drawer opens 8 px left of the column, which does not move",
    "ub-21/place-many": "About 30 agents, the list hidden with [ (or its handle): the rail stays in its column; it is at its maximum, from under the top bar to 8 px above the floating world group, and scrolls inside with its thin bar and the fade at its foot; the list’s handle stands 6 px from the world’s left edge. The busts repeat the three exported figures",
    "ub-21/phone-default": "SCREEN-26, the phone, the default: the rail is a row at the foot of the world, level with the zoom buttons and 8 px left of them, 16 px above the sheet’s top edge; it is as tall as the zoom buttons (36 px) and as wide as its four avatars. Each avatar keeps the 36 px button, its touch area a 44 px invisible hit area. There is no hover on touch, so no card: a tap opens the agent’s sheet, whose Now tab carries the task",
    "ub-21/phone-many": "About 30 agents on the phone: the row keeps its height and takes the space left of the zoom buttons and fit (about 6 avatars, never closer than 16 px to the left edge), then scrolls sideways inside with the fade at its right end and its thin bar under the avatars",
    "ub-21/phone-tap": "A tap on Ada: the agent drawer opens as the sheet at half (UB-19’s sheet, copied unchanged) and her avatar takes the open-control tint; the row and the zoom buttons rise with the sheet, still 16 px above its top edge, and keep their size",
    "ub-21/phone-full": "The sheet at full: the world is inert and what floats over it hides (phone REQ-14), so the row hides with the zoom buttons and the toasts, and no row or zoom button is drawn here; they come back when the sheet leaves full, and an agent is then switched from the list. The sheet is Ada’s agent drawer at full (UB-19’s sheet, copied unchanged)",
    "ub-21/phone-list": "The list button: the list opens as the drawer 8 px from both side edges, from under the icon bar (it covers the spend-today button), and its foot stops 8 px above the row’s top, so the row and the zoom buttons stay visible and usable",
}

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-21"]);
const section = main.querySelector("#ub-21");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const host = cell.querySelector(".wb-blk-rail-host");
    const rail = cell.querySelector(".wb-blk-rail");
    const card = cell.querySelector(".wb-blk-rail-card");
    const btns = cell.querySelectorAll(".wb-blk-rail-btn");
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      host: host ? host.attrs.class : null, rail: rail ? rail.attrs.class : null, count: btns.length,
      labels: btns.map((b) => b.attrs["aria-label"]), expanded: btns.filter((b) => b.attrs["aria-expanded"] === "true").map((b) => b.attrs.title),
      hover: btns.filter((b) => b.cls().includes("is-hover")).map((b) => b.attrs.title), focus: btns.filter((b) => b.cls().includes("is-focus")).map((b) => b.attrs.title),
      touch: btns.filter((b) => b.cls().includes("is-touch")).length,
      card: card && !card.hidden ? card.attrs["aria-label"] : null, linkFocus: !!cell.querySelector(".wb-blk-rail-card-link.is-focus"),
      world: !!cell.querySelector(".wb-gal-rworld"), group: !!cell.querySelector(".wb-blk-wtools"), drawer: cell.querySelector(".wb-gal-rdrawer") ? cell.querySelector(".wb-gal-rdrawer").textContent : null,
      list: !!cell.querySelector(".wb-gal-rlist"), phone: cell.querySelector(".wb-gal-phone") ? cell.querySelector(".wb-gal-phone").attrs.class : null,
      sheet: cell.querySelector(".wb-gal-psheet") ? cell.querySelector(".wb-gal-psheet").textContent : null, zoom: !!cell.querySelector(".wb-gal-pzoom"),
      tight: !!cell.querySelector(".wb-gal-rail-pair.is-tight"), max: !!cell.querySelector(".wb-gal-rail-max"),
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert STATES == list(CAPTIONS)
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-21 · Agent rail"
    four = ["Reception, idle", "Ada, working", "Bruno, waiting for you", "Clara, idle"]
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state], state
        assert cells["ub-21/default"]["labels"] == four and cells["ub-21/default"]["rail"] == "wb-blk-rail"
        assert cells["ub-21/not-accepted"]["labels"] == [l.split(",")[0] + ", not accepted" for l in four]
        assert cells["ub-21/states-not-read"]["labels"] == [l.split(",")[0] + ", state not read yet" for l in four]
        for state in ("ub-21/max", "ub-21/max-live"):
            assert cells[state]["count"] == 31 and cells[state]["max"], "the Reception and 30 rooms, at the maximum"
        assert cells["ub-21/phone-row"]["rail"] == "wb-blk-rail is-row" and cells["ub-21/phone-row"]["count"] == 4
        assert cells["ub-21/phone-row-max"]["rail"] == "wb-blk-rail is-row" and cells["ub-21/phone-row-max"]["count"] == 31
        avatars = {s: c for s, c in cells.items() if s.startswith("ub-21/avatar-")}
        assert all(c["count"] == 1 and c["card"] is None for c in avatars.values()), "an avatar's states are drawn alone"
        assert avatars["ub-21/avatar-hover"]["hover"] == ["Ada"] and avatars["ub-21/avatar-focus"]["focus"] == ["Ada"]
        assert avatars["ub-21/avatar-selected"]["expanded"] == ["Ada"] and avatars["ub-21/avatar-selected-focus"]["focus"] == ["Ada"]
        assert avatars["ub-21/avatar-selected-hover"]["expanded"] == ["Ada"] and avatars["ub-21/avatar-selected-hover"]["hover"] == ["Ada"]
        assert avatars["ub-21/avatar-touch"]["touch"] == 1
        assert [avatars[f"ub-21/avatar-{s}"]["labels"][0] for s in ("waiting", "held", "queued", "idle", "off", "not-accepted", "not-read")] == [
            "Bruno, waiting for you", "Clara, held", "Clara, queued", "Clara, idle", "Clara, off", "Ada, not accepted", "Ada, state not read yet"]
        cards = {"card-ada": "Ada, working, now", "card-long": "Ada, working, now", "card-bruno": "Bruno, waiting for you, now", "card-keyboard": "Bruno, waiting for you, now",
                 "card-flipped": "Clara, idle, now", "card-idle": "Clara, idle, now", "card-tab": "Ada, working, now"}
        for state, label in cards.items():
            assert cells[f"ub-21/{state}"]["card"] == label, state
        assert cells["ub-21/card-flipped"]["tight"] and cells["ub-21/card-tab"]["linkFocus"] and cells["ub-21/card-keyboard"]["focus"] == ["Bruno"]
        for state in ("place-default", "place-hover", "place-keyboard", "place-drawer", "place-many"):
            c = cells[f"ub-21/{state}"]
            assert c["world"] and c["group"] and "is-placed" in c["host"], "the rail at the top of the right column, the world group under it"
        assert cells["ub-21/place-default"]["list"] and not cells["ub-21/place-many"]["list"] and cells["ub-21/place-many"]["count"] == 31
        assert cells["ub-21/place-hover"]["card"] == "Bruno, waiting for you, now" and cells["ub-21/place-keyboard"]["card"] == "Ada, working, now"
        assert cells["ub-21/place-drawer"]["expanded"] == ["Ada"] and cells["ub-21/place-drawer"]["card"] is None and cells["ub-21/place-drawer"]["drawer"]
        for state in ("phone-default", "phone-many", "phone-tap", "phone-list"):
            c = cells[f"ub-21/{state}"]
            assert c["rail"] == "wb-blk-rail is-row" and c["zoom"] and c["card"] is None, state
        assert cells["ub-21/phone-tap"]["expanded"] == ["Ada"] and "is-half" in cells["ub-21/phone-tap"]["phone"]
        assert cells["ub-21/phone-full"]["rail"] is None and not cells["ub-21/phone-full"]["zoom"], "at full the row hides with the zoom buttons"


SELECTED_HOVER = SETUP + r"""
const r = make();
r.set({ project: "Northwind site", agents: FOUR, selected: "ada" });
const [rec, ada, bruno] = btns(r);
fire(bruno, "mouseenter"); run();
const open = { hidden: cardOf(r).hidden, label: cardOf(r).label };
// the pointer moves from Bruno's avatar, his card open, onto Ada's, whose drawer is open
fire(bruno, "mouseleave"); fire(ada, "mouseenter");
console.log(JSON.stringify({ open, onSelected: { hidden: cardOf(r).hidden, described: bruno.attrs["aria-describedby"] || null } }));
"""


@needs_node
def test_the_selected_avatar_closes_another_agents_card(tmp_path):
    o = run_node(tmp_path, SELECTED_HOVER)
    assert o["open"] == {"hidden": False, "label": "Bruno, waiting for you, now"}
    assert o["onSelected"] == {"hidden": True, "described": None}, "hover on the selected avatar shows no card, so the card of the agent before it closes"
