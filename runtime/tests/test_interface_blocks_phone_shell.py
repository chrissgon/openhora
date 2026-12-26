"""Tests of the phone shell block (UB-19 and UB-19b): the icon bar with its list of projects, the spend-today row and the meters, the bottom sheet's three
positions, its handle, keys and drag, the shell's places, its full and dimmed states and its notice, the entry gate, its rules and its section of the gallery.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_phone_shell.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["phone-bar.js", "phone-sheet.js", "phone-shell.js", "phone-spend.js"]

# Every rule of the UB-19 section, in order. The canvas's rules each stands for: openhora-bridge.css 1031-1033, 1070-1073, 1532-1592, 1776-1779, 1802-1803,
# 1916-1934, 1992-2022, 2068.
RULES = [
    ".wb-blk-phone", ".wb-blk-pstand", ".wb-blk-pworld", ".wb-blk-pbar", ".wb-blk-pbar > .pui-btn", ".wb-blk-pbar > .wb-blk-pname", ".wb-blk-pname-text",
    ".wb-blk-pplist", '.wb-blk-pplist [role="listbox"]', ".wb-blk-pplist .wb-blk-opt", ".wb-blk-pplist .wb-blk-opt-gap",
    ".wb-blk-pspend", ".wb-blk-pspend-btn", ".wb-blk-pspend-line", ".wb-blk-pspend-total", ".wb-blk-pspend-worst", ".wb-blk-pspend-name", ".wb-blk-pspend-pct",
    ".wb-blk-pspend-btn > .wb-blk-meter-track", ".wb-blk-ptop",
    ".wb-blk-pdrawer", ".wb-blk-pdrawer > *", ".wb-blk-prail", ".wb-blk-pzoom", ".wb-blk-pzoom .pui-btn", ".wb-blk-pzoom .pui-btn::before",
    ".wb-blk-ptoasts", ".wb-blk-ptoasts > *", ".wb-blk-psheet", ".wb-blk-psheet.is-half", ".wb-blk-psheet.is-full", ".wb-blk-psheet.is-drag",
    ".wb-blk-grip", ".wb-blk-grip::before", ".wb-blk-grip-bar", ".wb-blk-psheet-line", ".wb-blk-psheet-line .wb-blk-feed", ".wb-blk-psheet-line .wb-blk-feed-handle", ".wb-blk-psheet-line .wb-blk-feed-head",
    ".wb-blk-psheet-line .wb-blk-feed-head > .wb-blk-feed-tabs", ".wb-blk-psheet-line .wb-blk-feed-head > .wb-blk-marquee", ".wb-blk-psheet-body", ".wb-blk-psheet-body > *", ".wb-blk-psheet-body .pui-card-header", ".wb-blk-psheet-body .wb-blk-pl-acts > .pui-btn",
    ".wb-blk-pmeters", ".wb-blk-pmeters-body",
    ".wb-blk-phone.is-sheet-full .wb-blk-pspend, .wb-blk-phone.is-sheet-full .wb-blk-pzoom, .wb-blk-phone.is-sheet-full .wb-blk-ptoasts, .wb-blk-phone.is-sheet-full .wb-blk-prail",
    ".wb-blk-phone.is-dragging .wb-blk-pzoom, .wb-blk-phone.is-dragging .wb-blk-prail",
    ".wb-blk-phone.is-dim .wb-blk-pworld, .wb-blk-phone.is-dim .wb-blk-pspend, .wb-blk-phone.is-dim .wb-blk-psheet, .wb-blk-phone.is-dim .wb-blk-pzoom, .wb-blk-phone.is-dim .wb-blk-prail",
    ".wb-blk-pgate", ".wb-blk-pgate > *",
    ".wb-blk-phone input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]), .wb-blk-phone textarea, .wb-blk-phone select",
    ".wb-blk-phone .pui-input:not(textarea), .wb-blk-phone .wb-blk-select-sm, .wb-blk-phone .wb-blk-pg, .wb-blk-phone .wb-blk-rp-back-sm, .wb-blk-phone .wb-blk-copy, "
    ".wb-blk-phone .wb-blk-au-copy, .wb-blk-phone .wb-blk-gd-copy, .wb-blk-phone .wb-blk-pl-copy, .wb-blk-phone .wb-blk-tk-copy",
    ".wb-blk-phone .wb-blk-select-sm", ".wb-blk-phone .wb-blk-pg",
    ".wb-blk-phone .wb-blk-icon-sm, .wb-blk-phone .wb-blk-tdisc, .wb-blk-phone .wb-blk-agd-send, .wb-blk-phone .wb-blk-tcomp .wb-blk-tcomp-send",
]


def ub19_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-19 phone shell --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules -----------------------------------------------------------------------------------------------------------------


def test_the_phone_shell_rules():
    section = strip_comments(ub19_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == RULES, "the section holds exactly the rules of the list, in order, one line each"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section)
    # the boards' measures: the icon bar 8 px from the edges and 52 px high; the spend row under it; the follow bar or the notice at 128 px
    assert rule(".wb-blk-pbar") == declarations("position: absolute; top: 8px; left: 8px; right: 8px; box-sizing: border-box; height: 52px; padding: 0 6px; display: flex; align-items: center; gap: 4px;")
    assert rule(".wb-blk-pspend")["top"] == "68px" and rule(".wb-blk-pspend")["height"] == "52px"
    assert rule(".wb-blk-ptop")["top"] == "128px"
    # the sheet: half is 50 %, full all the height under the bars (692 px of 760), its top corners 15 px; the handle a 24 px strip, a 40 by 4 px bar, and an
    # invisible hit area 20 px above it (44 px in all)
    assert rule(".wb-blk-psheet.is-half") == {"height": "var(--wb-drawer-half)"}
    assert rule(".wb-blk-psheet.is-full") == {"height": "calc(100% - 68px)"}
    assert rule(".wb-blk-psheet")["border-radius"] == "calc(var(--pui-radius) * 1.5) calc(var(--pui-radius) * 1.5) 0 0"
    assert rule(".wb-blk-grip")["height"] == "24px"
    assert rule(".wb-blk-grip::before") == declarations('content: ""; position: absolute; left: 0; right: 0; top: -20px; height: 20px;')
    assert rule(".wb-blk-grip-bar") == declarations("display: block; width: 40px; height: 4px; border-radius: 2px; background-color: var(--pui-muted);")
    # the list of projects, 220 px, its end edge under the name's end edge (the list, the feed and the inbox to its right: 3 controls and 3 gaps, and the padding)
    assert rule(".wb-blk-pplist")["right"] == "calc(6px + 3 * var(--wb-control-h) + 3 * 4px)" and rule(".wb-blk-pplist")["width"] == "220px"
    # the zoom buttons at the world's bottom-right corner, each with an invisible 44 px hit area; the agents' row on their line, left of them
    assert rule(".wb-blk-pzoom")["right"] == "var(--wb-edge)" and rule(".wb-blk-pzoom")["bottom"] == "var(--wb-edge)"
    assert rule(".wb-blk-pzoom .pui-btn::before") == declarations('content: ""; position: absolute; inset: -4px;')
    assert rule(".wb-blk-prail")["bottom"] == "var(--wb-edge)"
    # the list drawer from under the icon bar to 8 px above the row
    assert rule(".wb-blk-pdrawer")["top"] == "68px" and rule(".wb-blk-pdrawer")["bottom"] == "calc(var(--wb-edge) + var(--wb-control-h) + 8px)"


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text, name
        assert "location" not in text and "localStorage" not in text and "sessionStorage" not in text, name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../frame/icons.js", "./inbox-button.js", "./children.js", "./spend-model.js", "./phone-bar.js", "./phone-spend.js", "./phone-sheet.js"}, (name, target)
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    used = set()
    for name in MODULES:
        used |= set(re.findall(r"""icon\(\s*["']([a-z0-9-]+)["']""", (BLOCKS / name).read_text(encoding="utf-8")))
        used |= set(re.findall(r"""icon: ["']([a-z0-9-]+)["']""", (BLOCKS / name).read_text(encoding="utf-8")))
    assert used >= {"circle-help", "settings", "maximize", "arrow-left-right", "list", "message-square", "chevron-down", "zoom-in", "zoom-out", "check", "plus", "log-out", "x"}
    for glyph in used:
        assert f'"{glyph}"' in listed, f"{glyph} is an icon of icons/"


# --- the sheet's model ---------------------------------------------------------------------------------------------------------

MODEL = r"""
import "@FAKE@";
import { POSITIONS, DRAG_MIN, openPosition, afterTap, afterKey, afterDrag } from "@JS@/blocks/phone-sheet.js";
const H = { collapsed: 91, half: 380, full: 692 };
console.log(JSON.stringify({
  positions: POSITIONS, min: DRAG_MIN,
  kinds: ["conversation", "list", "form", "card", "feed", "panel"].map(openPosition),
  tap: POSITIONS.map(afterTap),
  keys: POSITIONS.map((p) => ["Enter", " ", "ArrowUp", "ArrowDown", "ArrowLeft", "Escape", "a"].map((k) => afterKey(p, k))),
  drag: [afterDrag("half", -312, H), afterDrag("half", 30, H), afterDrag("half", -10, H), afterDrag("collapsed", -24, H), afterDrag("collapsed", -23, H),
    afterDrag("collapsed", -600, H), afterDrag("full", 600, H), afterDrag("full", 24, null), afterDrag("full", 23, null), afterDrag("collapsed", -40, null), afterDrag("full", -40, null)],
}));
"""


@needs_node
def test_the_positions_the_taps_the_keys_and_the_drags(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["positions"] == ["collapsed", "half", "full"] and o["min"] == 24
    # phone REQ-57: a conversation, a long list, a form and a card at full; the feed and every other panel at half
    assert o["kinds"] == ["full", "full", "full", "full", "half", "half"]
    # a tap: collapsed to half, half to full, full to half (phone REQ-13; the boards: "A tap on the handle goes back to half")
    assert o["tap"] == ["half", "full", "half"]
    # Enter or Space as a tap, the arrows one position, any other key left to the page
    assert o["keys"] == [
        ["half", "half", "half", "collapsed", None, None, None],
        ["full", "full", "full", "collapsed", None, None, None],
        ["half", "half", "full", "half", None, None, None],
    ]
    # the nearest position, and a drag of 24 px or more always moves at least one (AC-14: half, dragged down 30 px, goes one position down)
    assert o["drag"] == ["full", "collapsed", "half", "half", "collapsed", "full", "collapsed", "half", "full", "half", "full"]


# --- the sheet -----------------------------------------------------------------------------------------------------------------

SHEET = r"""
import "@FAKE@";
import { createPhoneSheet } from "@JS@/blocks/phone-sheet.js";
const calls = [];
const s = createPhoneSheet({ onPosition: (p) => calls.push(["position", p]), onDrag: (d) => calls.push(["drag", d]), onClose: () => calls.push(["close"]) });
const mk = (text) => { const n = document.createElement("div"); n.textContent = text; return n; };
const line = mk("line"), feed = mk("feed"), inbox = mk("inbox"), chat = mk("chat");
s.setLine({ el: line, name: "Feed" }, { el: feed, name: "Feed" });
const seen = [];
const snap = () => seen.push({ grip: s.grip.attrs["aria-label"], title: s.grip.attrs.title, region: s.el.attrs["aria-label"], cls: s.el.attrs.class,
  shows: [s.el.children[1].hidden ? null : s.el.children[1].textContent, s.el.children[2].hidden ? null : s.el.children[2].textContent] });
const key = (k, target = s.grip) => { let stopped = false, prevented = false; const ev = { key: k, target, stopPropagation() { stopped = true; }, preventDefault() { prevented = true; } };
  (target.listeners.keydown || []).forEach((fn) => fn(ev)); if (target !== s.el && !stopped) (s.el.listeners.keydown || []).forEach((fn) => fn(ev)); return { stopped, prevented }; };
snap();
s.grip.click(); snap();
s.grip.click(); snap();
s.grip.click(); snap();
const down = key("ArrowDown"); snap();
const up = key("ArrowUp"); key("ArrowUp"); key("ArrowUp"); snap();
document.activeElement = null;
const esc = key("Escape"); snap();
const focusBack = document.activeElement === s.grip;
const escCollapsed = key("Escape");
// what opens in the sheet takes the position of its kind, and the view keeps its last position in memory
s.open({ el: inbox, name: "Waiting for you", kind: "list", view: "inbox" }); snap();
s.setPosition("half"); snap();
s.close();
s.open({ el: chat, name: "Ada, agent drawer, Chat", kind: "conversation", view: "chat" }); snap();
s.close();
s.open({ el: inbox, name: "Waiting for you", kind: "list", view: "inbox" }); snap();
s.close(); snap();
// the drag: the sheet follows the finger and shows what it opens as it rises; on release it ends at the nearest position
s.dragTo(230); snap();
const dragH = s.el.style.props["--wb-drawer-drag"];
s.release(-50); snap();
let threw = null;
try { s.setPosition("open"); } catch (e) { threw = e.message; }
console.log(JSON.stringify({ seen, calls, down, up, esc, escCollapsed, focusBack, dragH, threw }));
"""


@needs_node
def test_the_sheet_its_handle_its_names_and_what_it_holds(tmp_path):
    o = run_node(tmp_path, SHEET)
    seen = o["seen"]
    # the handle is named "Panel size, <position>" in every position, the collapsed one included; the region "<what it holds>, <position word>"
    assert [s["grip"] for s in seen] == ["Panel size, collapsed", "Panel size, half", "Panel size, full", "Panel size, half", "Panel size, collapsed",
                                          "Panel size, full", "Panel size, collapsed", "Panel size, full", "Panel size, half", "Panel size, full", "Panel size, half",
                                          "Panel size, collapsed", "Panel size, collapsed", "Panel size, half"]
    assert all(s["grip"] == s["title"] for s in seen)
    assert [s["region"] for s in seen] == ["Feed, one line", "Feed, half", "Feed, full", "Feed, half", "Feed, one line", "Feed, full", "Feed, one line",
                                            "Waiting for you, full", "Waiting for you, half", "Ada, agent drawer, Chat, full", "Waiting for you, half", "Feed, one line",
                                            "Feed, dragging", "Feed, half"]
    # collapsed shows the line, any other position what was opened, or the feed
    assert seen[0]["shows"] == ["line", None] and seen[1]["shows"] == [None, "feed"] and seen[7]["shows"] == [None, "inbox"] and seen[12]["shows"] == [None, "feed"]
    assert seen[0]["cls"] == "wb-blk-psheet" and "is-half" in seen[1]["cls"] and "is-full" in seen[2]["cls"] and "is-drag" in seen[12]["cls"] and "is-drag" not in seen[13]["cls"]
    assert o["down"]["prevented"] and o["up"]["prevented"]
    # Escape closes what the sheet holds and stops there; collapsed, it goes on to the page; the focus is on the handle
    assert o["esc"]["stopped"] and o["focusBack"] and not o["escCollapsed"]["stopped"]
    assert ["close"] in o["calls"] and ["drag", True] in o["calls"] and ["drag", False] in o["calls"]
    assert o["dragH"] == "230px"
    assert o["threw"] == "a sheet position is collapsed, half or full, not open"


# --- the icon bar --------------------------------------------------------------------------------------------------------------

BAR = r"""
import "@FAKE@";
import { createPhoneBar } from "@JS@/blocks/phone-bar.js";
const calls = [];
const on = (k) => (...a) => calls.push([k, ...a]);
const b = createPhoneBar({ onHelp: on("help"), onSettings: on("settings"), onNext: on("next"), onChoose: on("choose"), onAdd: on("add"), onLeave: on("leave"),
  onList: on("list"), onFeed: on("feed"), onInbox: on("inbox") });
const P = [{ id: "northwind-site", name: "Northwind site" }, { id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }];
const d = (n) => ({ tag: n.tagName, cls: n.attrs.class, label: n.attrs["aria-label"] || null, title: n.attrs.title || null, expanded: n.attrs["aria-expanded"] || null,
  popup: n.attrs["aria-haspopup"] || null, tabindex: n.attrs.tabindex || null, text: n.textContent, icon: n.children.map((c) => c.attrs ? c.attrs.class : null).filter((c) => c && c.startsWith("wb-icon")) });
b.set({ projects: P, selected: "northwind-site", inbox: { state: "ready", count: 4 } });
const three = b.el.children.filter((n) => n.tagName === "BUTTON").map(d);
const root = { cls: b.el.attrs.class, role: b.el.attrs.role, label: b.el.attrs["aria-label"] };
const keep = b.buttons.list;
for (const n of b.el.children.filter((n) => n.tagName === "BUTTON" && n !== b.buttons.name)) n.click();
b.set({ projects: P.slice(0, 1), selected: "northwind-site", inbox: { state: "ready", count: 0 }, listOpen: true });
const one = b.el.children.filter((n) => n.tagName === "BUTTON").map(d);
const kept = b.buttons.list === b.el.children[3] && keep.dropped === undefined;
b.set({ projects: P, selected: "northwind-site", inbox: { state: "loading", count: 0 } });
const loading = d(b.buttons.inbox);
// the list of projects: it opens from the name, the chosen project ticked, Add and Leave at its foot, the listbox's keys
const listBox = b.list.children[0];
const before = { hidden: b.list.hidden, expanded: b.buttons.name.attrs["aria-expanded"] };
b.buttons.name.click();
const opened = { hidden: b.list.hidden, expanded: b.buttons.name.attrs["aria-expanded"], focus: document.activeElement === listBox, active: listBox.attrs["aria-activedescendant"],
  options: listBox.children.map((o) => [o.attrs.role, o.attrs["aria-selected"], o.textContent, o.children[0].attrs.class]),
  listName: listBox.attrs["aria-label"], foot: b.list.children[1].children.map((n) => n.textContent), footName: b.list.children[1].attrs["aria-label"] };
const key = (k) => listBox.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() {} }));
key("ArrowDown"); key("ArrowDown"); key("ArrowDown");
const at = listBox.attrs["aria-activedescendant"];
key("Enter");
const chosen = { hidden: b.list.hidden, focus: document.activeElement === b.buttons.name };
b.buttons.name.click(); key("Escape");
const escaped = { hidden: b.list.hidden, focus: document.activeElement === b.buttons.name };
b.buttons.name.click(); b.list.children[1].children[0].click(); b.list.children[1].children[1].click();
console.log(JSON.stringify({ root, three, one, kept, loading, before, opened, at, chosen, escaped, calls }));
"""

LABELS = ["Help", "Settings", "Go to the next project", None, "Show the list", "Show the feed", "Waiting for you, 4 decisions"]
GLYPHS = ["circle-help", "settings", "arrow-left-right", "chevron-down", "list", "message-square", "inbox"]


@needs_node
def test_the_icon_bar_its_order_names_and_states(tmp_path):
    o = run_node(tmp_path, BAR)
    assert o["root"] == {"cls": "wb-blk wb-blk-panel wb-blk-pbar", "role": "group", "label": "Icon bar"}
    three = o["three"]
    # left to right: help, settings, the swap button, the name, the list, the feed, the inbox at the right end; the focus order is the order seen. Fit is not in
    # the bar: it always stands with zoom in and zoom out (maintainer, 2026-12-20)
    assert [b["label"] for b in three] == LABELS
    assert "Fit the world" not in [b["title"] for b in three] and not any("wb-icon-maximize" in " ".join(b["icon"]) for b in three)
    assert [b["title"] for b in three] == [*LABELS[:3], "Northwind site", *LABELS[4:]]
    assert [b["icon"][0].split()[1] for b in three[:-1]] == [f"wb-icon-{g}" for g in GLYPHS[:-1]]
    assert all(b["tabindex"] is None for b in three)
    assert three[1]["popup"] == "dialog" and three[1]["expanded"] == "false"
    assert three[3]["text"] == "Northwind site" and three[3]["popup"] == "listbox" and three[3]["cls"] == "pui-btn pui-outline pui-surface wb-blk-pname"
    assert three[4]["expanded"] == "false" and three[5]["expanded"] is None
    assert all(b["cls"] == "pui-btn pui-outline pui-surface wb-blk-icon-btn" for i, b in enumerate(three[:6]) if i != 3)
    assert three[6]["cls"] == "pui-btn pui-link pui-muted wb-blk-inbox" and three[6]["text"] == "4"
    # one project: no swap button; the name still opens the list; nothing waits: the plain inbox icon
    assert [b["label"] for b in o["one"]] == [*LABELS[:2], None, *LABELS[4:6], "Waiting for you, nothing waits"]
    assert o["one"][2]["text"] == "Northwind site" and o["one"][2]["popup"] == "listbox"
    assert o["one"][3]["expanded"] == "true" and o["one"][5]["text"] == ""
    assert o["kept"], "a re-render keeps the buttons in place"
    assert o["loading"]["label"] == "Waiting for you, loading" and o["loading"]["text"] == ""
    assert [c[0] for c in o["calls"][:6]] == ["help", "settings", "next", "list", "feed", "inbox"]


@needs_node
def test_the_list_of_projects_opens_from_the_name(tmp_path):
    o = run_node(tmp_path, BAR)
    assert o["before"] == {"hidden": True, "expanded": "false"}
    op = o["opened"]
    assert op["hidden"] is False and op["expanded"] == "true" and op["focus"] and op["active"].endswith("-0")
    assert op["listName"] == "Projects" and op["footName"] == "Projects"
    assert [x[:3] for x in op["options"]] == [["option", "true", "Northwind site"], ["option", "false", "Harbor app"], ["option", "false", "Atlas docs"]]
    assert op["options"][0][3] == "wb-icon wb-icon-check wb-i16" and op["options"][1][3] == "wb-blk-opt-gap"
    assert op["foot"] == ["Add", "Leave"]
    assert o["at"].endswith("-2"), "the arrows stop at the last project"
    assert ["choose", "atlas-docs"] in o["calls"] and o["chosen"] == {"hidden": True, "focus": True}
    assert o["escaped"] == {"hidden": True, "focus": True}
    assert o["calls"][-2:] == [["add"], ["leave"]]


# --- the spend row and the meters ----------------------------------------------------------------------------------------------

SPEND = r"""
import "@FAKE@";
import { createPhoneSpend, createPhoneMeters } from "@JS@/blocks/phone-spend.js";
const sets = {
  warn: [{ name: "main-key", unit: "usd", usdRecorded: 3.4, usdReserved: 0, runs: 0, limit: 4 }, { name: "team-plan", unit: "runs", usdRecorded: 0.22, usdReserved: 0, runs: 5, limit: 12 }],
  ok: [{ name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 }, { name: "team-plan", unit: "runs", usdRecorded: 0.54, usdReserved: 0, runs: 5, limit: 12 },
    { name: "night-key", unit: "usd", usdRecorded: 0, usdReserved: 0, runs: 0, limit: 5 }],
  limit: [{ name: "main-key", unit: "usd", usdRecorded: 4, usdReserved: 0, runs: 0, limit: 4 }, { name: "team-plan", unit: "runs", usdRecorded: 0.12, usdReserved: 0, runs: 0, limit: 0 }],
};
let opened = 0;
const out = {};
for (const [k, set] of Object.entries(sets)) {
  const s = createPhoneSpend({ onOpen: () => { opened += 1; } });
  s.set(set);
  s.button.click();
  const line = s.button.children[0], track = s.button.children[1];
  out[k] = { wrap: s.el.attrs.class, cls: s.button.attrs.class, label: s.button.attrs["aria-label"], title: s.button.attrs.title, icon: line.children[0].attrs.class,
    total: line.children[1].textContent, worst: line.children[2].children.map((c) => c.textContent), chevron: line.children[3].attrs.class,
    track: track.attrs.class, hidden: track.attrs["aria-hidden"], fill: track.children.map((f) => [f.attrs.class, f.style.props["--wb-share"]]) };
}
let closed = 0;
const m = createPhoneMeters({ onClose: () => { closed += 1; }, meterHref: (name) => `#/control/costs/${name}` });
m.set(sets.ok);
const head = m.el.children[0];
head.children[3].click();
const rows = m.el.children[1].children[0].children.map((r) => ({ tag: r.tagName, href: r.attrs.href, label: r.attrs["aria-label"], text: r.textContent }));
console.log(JSON.stringify({ out, opened, name: m.name, head: head.children.map((c) => c.textContent), closeLabel: head.children[3].attrs["aria-label"], closed, rows }));
"""


@needs_node
def test_the_spend_row_in_the_colour_of_the_most_critical_credential(tmp_path):
    o = run_node(tmp_path, SPEND)
    out = o["out"]
    assert out["warn"]["wrap"] == "wb-blk-pspend"
    # the boards' three buttons, word for word
    assert out["warn"]["label"] == "Spend today $3.62; main-key at 85%. Show every meter" and out["warn"]["title"] == "Spend today $3.62; main-key at 85%"
    assert out["ok"]["label"] == "Spend today $2.41; main-key at 47%. Show every meter" and out["ok"]["title"] == "Spend today $2.41; main-key at 47%"
    assert out["limit"]["label"] == "Spend today $4.12; main-key at 100%. Show every meter" and out["limit"]["title"] == "Spend today $4.12; main-key at 100%"
    assert [out[k]["cls"] for k in ("warn", "ok", "limit")] == [f"pui-btn pui-soft pui-{t} wb-blk-pspend-btn" for t in ("warn", "success", "error")]
    assert [out[k]["icon"] for k in ("warn", "ok", "limit")] == [f"wb-icon wb-icon-{g} wb-i16" for g in ("triangle-alert", "circle-dollar-sign", "circle-alert")]
    assert [out[k]["total"] for k in ("warn", "ok", "limit")] == ["$3.62 today", "$2.41 today", "$4.12 today"]
    # the share is always written, so the colour never carries it alone
    assert [out[k]["worst"] for k in ("warn", "ok", "limit")] == [["main-key", "85%"], ["main-key", "47%"], ["main-key", "100%"]]
    assert out["ok"]["chevron"] == "wb-icon wb-icon-chevron-down wb-i16"
    assert out["warn"]["track"] == "wb-blk-meter-track" and out["warn"]["hidden"] == "true"
    assert out["warn"]["fill"] == [["wb-blk-fill wb-blk-tone-warn", "85%"]] and out["ok"]["fill"] == [["wb-blk-fill wb-blk-tone-ok", "47%"]]
    assert out["limit"]["fill"] == [["wb-blk-fill wb-blk-tone-error", "100%"]]
    assert o["opened"] == 3


SAME_DAY = r"""
import "@FAKE@";
import { createPhoneSpend, createPhoneMeters } from "@JS@/blocks/phone-spend.js";
import { createSpend } from "@JS@/blocks/spend.js";
const day = { usdRecorded: 1.42, runs: 3, read: true, unpriced: true };
const phone = createPhoneSpend({ onOpen() {} }); phone.set([], day);
const bar = createSpend({ meterHref: () => "#" }); bar.set([], null, 0, day);
const meters = createPhoneMeters({ onClose() {}, meterHref: () => "#" }); meters.set([], null, 0, day);
console.log(JSON.stringify({ phone: phone.button.textContent, bar: bar.button.textContent, label: phone.button.attrs["aria-label"],
  tracks: phone.button.querySelectorAll(".wb-blk-meter-track").length, sheet: meters.el.textContent }));
"""


@needs_node
def test_the_phone_says_the_same_day_as_the_bar(tmp_path):
    o = run_node(tmp_path, SAME_DAY)
    assert o["phone"] == o["bar"] == "at least $1.42 today"
    assert o["label"] == "Spend today at least $1.42. Show more" and o["tracks"] == 0
    assert o["sheet"] == "Spend todayat least $1.42Some of today's work has no cost recorded, so the real figure can be higher."


@needs_node
def test_every_meter_at_half(tmp_path):
    o = run_node(tmp_path, SPEND)
    assert o["name"] == "Spend today"
    assert o["head"] == ["Spend today", "$2.41", "", ""] and o["closeLabel"] == "Close" and o["closed"] == 1
    rows = o["rows"]
    assert [r["tag"] for r in rows] == ["A"] * 3 and [r["href"] for r in rows] == ["#/control/costs/main-key", "#/control/costs/team-plan", "#/control/costs/night-key"]
    assert rows[0]["label"] == "main-key, $1.87 of $4.00 today, 47%" and rows[1]["label"] == "team-plan, 5 of 12 runs today, 42%"
    assert rows[0]["text"] == "main-key$1.87 of $4.00$1.87 recorded47%" and rows[1]["text"] == "team-plan5 of 12 runs42%"


# --- the shell -----------------------------------------------------------------------------------------------------------------

SHELL = r"""
import "@FAKE@";
import { createPhoneShell, createPhoneGate, PHONE_ZOOM } from "@JS@/blocks/phone-shell.js";
const calls = [];
const on = (k) => (...a) => calls.push([k, ...a]);
const shell = createPhoneShell({ onHelp: on("help"), onSettings: on("settings"), onFit: on("fit"), onNext: on("next"), onChoose: on("choose"), onAdd: on("add"), onLeave: on("leave"),
  onList: on("list"), onFeed: on("feed"), onInbox: on("inbox"), onSpend: on("spend"), onZoomOut: on("out"), onZoomIn: on("in"), onFullChange: on("full"), onSheetClose: on("closed") });
shell.set({ projects: [{ id: "northwind-site", name: "Northwind site" }], selected: "northwind-site", inbox: { state: "ready", count: 4 },
  credentials: [{ name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 }] });
const mk = (t) => { const n = document.createElement("div"); n.textContent = t; return n; };
shell.sheet.setLine({ el: mk("line"), name: "Feed" }, { el: mk("feed"), name: "Feed" });
const stand = shell.el.children[0];
const places = () => stand.children.map((n) => [n.attrs.class, n.hidden, n.textContent.slice(0, 12)]);
const root = { cls: shell.el.attrs.class, role: shell.el.attrs.role, label: shell.el.attrs["aria-label"], kids: shell.el.children.map((n) => n.attrs.class) };
const empty = places();
shell.put("world", mk("world")); shell.put("rail", mk("rail")); shell.put("follow", mk("follow")); shell.put("toasts", mk("toast")); shell.put("drawer", mk("drawer"));
const filled = places();
shell.put("drawer", null);
const drawerGone = stand.children[4].hidden;
const zoom = { role: shell.zoom.attrs.role, label: shell.zoom.attrs["aria-label"], buttons: shell.zoom.children.map((b) => [b.attrs["aria-label"], b.attrs.title, b.children[0].attrs.class]) };
shell.zoom.children.forEach((b) => b.click());
// full: the world and what floats over it inert, the icon bar not
shell.sheet.open({ el: mk("inbox"), name: "Waiting for you", kind: "list" });
const full = { cls: shell.el.attrs.class, inert: stand.children.map((n) => "inert" in n.attrs) };
shell.sheet.setPosition("half");
const half = { cls: shell.el.attrs.class, inert: stand.children.map((n) => "inert" in n.attrs) };
shell.sheet.close();
shell.sheet.dragTo(200);
const dragging = shell.el.attrs.class;
shell.sheet.release(0);
// the service's state dims what the page last read; the notice itself is the toasts place's (the terminal toast), not the shell's
shell.setDim(true);
const dimmed = { cls: shell.el.attrs.class, top: stand.children[3].textContent };
shell.setDim(false);
const after = { cls: shell.el.attrs.class, top: stand.children[3].textContent, hasNotice: "setNotice" in shell };
const gate = createPhoneGate();
gate.set(mk("pairing"));
console.log(JSON.stringify({ root, empty, filled, drawerGone, zoom, table: PHONE_ZOOM.map((z) => z.label), full, half, dragging, dimmed, after,
  gate: { cls: gate.el.attrs.class, role: gate.el.attrs.role, label: gate.el.attrs["aria-label"], text: gate.el.textContent }, calls }));
"""


@needs_node
def test_the_shell_its_places_full_and_its_notices(tmp_path):
    o = run_node(tmp_path, SHELL)
    assert o["root"] == {"cls": "wb-blk wb-blk-phone", "role": "group", "label": "Phone layout", "kids": ["wb-blk-pstand", "wb-blk-psheet"]}
    order = ["wb-blk-pworld", "wb-blk wb-blk-panel wb-blk-pbar", "wb-blk-pspend", "wb-blk-ptop", "wb-blk-pdrawer", "wb-blk-prail", "pui-group-row wb-blk-pzoom", "wb-blk-ptoasts"]
    assert [p[0] for p in o["empty"]] == order
    assert [p[1] for p in o["empty"]] == [False, False, False, True, True, True, False, True], "an empty place is hidden"
    assert [p[2] for p in o["filled"]][3:6] == ["follow", "drawer", "rail"] and o["filled"][0][2] == "world" and o["filled"][7][2] == "toast"
    assert o["drawerGone"] is True
    # the phone's world controls in the computer's order: zoom out, zoom in and fit (fit always stands with the zoom buttons, maintainer 2026-12-20); no edit control
    assert o["zoom"] == {"role": "group", "label": "World controls", "buttons": [["Zoom out", "Zoom out", "wb-icon wb-icon-zoom-out wb-i16"], ["Zoom in", "Zoom in", "wb-icon wb-icon-zoom-in wb-i16"],
                                                                            ["Fit the world", "Fit the world", "wb-icon wb-icon-maximize wb-i16"]]}
    assert o["table"] == ["Zoom out", "Zoom in", "Fit the world"]
    # at full: the world, the spend row, the follow bar, the agents' row, the zoom and the toasts are inert; the icon bar and the list drawer are not
    assert "is-sheet-full" in o["full"]["cls"]
    assert o["full"]["inert"] == [True, False, True, True, False, True, True, True]
    assert "is-sheet-full" not in o["half"]["cls"] and not any(o["half"]["inert"])
    assert ["full", True] in o["calls"] and ["full", False] in o["calls"] and o["calls"].count(["full", True]) == 1
    assert "is-dragging" in o["dragging"]
    # the dimmed column: the shell holds no notice (the terminal toast stands in the toasts place)
    assert "is-dim" in o["dimmed"]["cls"] and o["dimmed"]["top"] == "follow", "dimmed, and the follow bar keeps its place: no notice takes it"
    assert "is-dim" not in o["after"]["cls"] and o["after"]["top"] == "follow" and o["after"]["hasNotice"] is False
    assert ["out"] in o["calls"] and ["in"] in o["calls"] and ["fit"] in o["calls"]
    assert [c[0] for c in o["calls"]][:3] == ["out", "in", "fit"], "each button calls its own handler, in the order seen"
    assert o["gate"] == {"cls": "wb-blk wb-blk-phone wb-blk-pgate", "role": "group", "label": "Entry gate", "text": "pairing"}


# --- the gallery ---------------------------------------------------------------------------------------------------------------

STATES = [
    "ub-19/bar", "ub-19/bar-nothing-waits", "ub-19/bar-inbox-loading", "ub-19/bar-focus-list", "ub-19/bar-one-project", "ub-19/spend-warn", "ub-19/spend-ok",
    "ub-19/spend-limit", "ub-19/follow", "ub-19/toast", "ub-19/line", "ub-19/line-still", "ub-19/line-focus", "ub-19/zoom", "ub-19/narrow", "ub-19/collapsed",
    "ub-19/inbox-full", "ub-19/list", "ub-19/dragging", "ub-19/card-full", "ub-19/meters-half", "ub-19/feed-half", "ub-19/agent-half", "ub-19/city",
    "ub-19/projects", "ub-19/next", "ub-19/tracked", "ub-19/lan-card", "ub-19/inbox-empty", "ub-19/gate-ended", "ub-19/unreachable", "ub-19/keyboard",
    "ub-19/inbox-loading", "ub-19/not-accepted", "ub-19/replay", "ub-19/gate", "ub-19/landscape", "ub-19/inbox-hosted",
]

# the region each frame's sheet carries and its handle's name, as the boards draw them
REGIONS = {
    "ub-19/collapsed": ("Feed, one line", "collapsed"), "ub-19/inbox-full": ("Waiting for you, full", "full"), "ub-19/dragging": ("Feed, dragging", "collapsed"),
    "ub-19/card-full": ("Decision of Bruno, full", "full"), "ub-19/meters-half": ("Spend today, half", "half"), "ub-19/feed-half": ("Feed, half", "half"),
    "ub-19/agent-half": ("Ada, agent drawer, half", "half"), "ub-19/keyboard": ("Ada, agent drawer, Chat, full", "full"), "ub-19/replay": ("Replay, one line", "collapsed"),
    "ub-19/inbox-empty": ("Waiting for you, full", "full"), "ub-19/inbox-loading": ("Waiting for you, full", "full"), "ub-19/lan-card": ("Decision of Bruno, full", "full"),
    "ub-19/inbox-hosted": ("Waiting for you, full", "full"),
}
INBOX = {"ub-19/tracked": "Waiting for you, 5 decisions", "ub-19/inbox-empty": "Waiting for you, nothing waits", "ub-19/inbox-loading": "Waiting for you, loading",
         "ub-19/bar-nothing-waits": "Waiting for you, nothing waits", "ub-19/bar-inbox-loading": "Waiting for you, loading", "ub-19/collapsed": "Waiting for you, 4 decisions"}

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-19"]);
const section = main.querySelector("#ub-19");
const out = { title: section.children[0].textContent, cells: {} };
const lab = (n) => n ? n.attrs["aria-label"] || null : null;
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
    phone: cell.querySelector(".wb-blk-phone") ? cell.querySelector(".wb-blk-phone").attrs.class : null,
    region: lab(cell.querySelector(".wb-blk-psheet")), grip: lab(cell.querySelector(".wb-blk-grip")), inbox: lab(cell.querySelector(".wb-blk-inbox")),
    name: cell.querySelector(".wb-blk-pname") ? cell.querySelector(".wb-blk-pname").attrs.title : null,
    swap: cell.querySelectorAll(".wb-blk-pbar .wb-blk-icon-btn").map(lab).includes("Go to the next project"),
    spend: lab(cell.querySelector(".wb-blk-pspend-btn")), plist: cell.querySelector(".wb-blk-pplist") ? !cell.querySelector(".wb-blk-pplist").hidden : null,
    notice: cell.querySelector(".wb-blk-toast-term") ? cell.querySelector(".wb-blk-toast-term").textContent : null,
    noticePlace: cell.querySelector(".wb-blk-ptoasts") ? Boolean(cell.querySelector(".wb-blk-ptoasts .wb-blk-toast-term")) : false,
    closeName: cell.querySelectorAll(".wb-blk-toast-term button").map((b) => b.textContent),
    focus: cell.querySelectorAll(".is-focus").map((n) => lab(n)), slots: cell.querySelectorAll(".wb-gal-slot").length,
    frame: cell.querySelector(".wb-gal-pframe") ? cell.querySelector(".wb-gal-pframe").attrs.class : null, text: cell.textContent,
  }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-19/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-19 · Phone shell"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, (region, position) in REGIONS.items():
            assert cells[state]["region"] == region and cells[state]["grip"] == f"Panel size, {position}", state
        for state, label in INBOX.items():
            assert cells[state]["inbox"] == label, state
        assert cells["ub-19/bar"]["swap"] and not cells["ub-19/bar-one-project"]["swap"]
        assert cells["ub-19/bar-focus-list"]["focus"] == ["Show the list"] and cells["ub-19/line-focus"]["focus"] == ["Panel size, collapsed"]
        assert cells["ub-19/spend-warn"]["spend"] == "Spend today $3.62; main-key at 85%. Show every meter"
        assert cells["ub-19/spend-ok"]["spend"] == "Spend today $2.41; main-key at 47%. Show every meter"
        assert cells["ub-19/spend-limit"]["spend"] == "Spend today $4.12; main-key at 100%. Show every meter"
        assert cells["ub-19/projects"]["plist"] is True and cells["ub-19/collapsed"]["plist"] is False
        assert cells["ub-19/next"]["name"] == "Harbor app" and cells["ub-19/collapsed"]["name"] == "Northwind site"
        assert cells["ub-19/unreachable"]["notice"] == "Service unreachableCannot reach the service at 192.0.2.10:8443.Dismiss" and "is-dim" in cells["ub-19/unreachable"]["phone"]
        assert cells["ub-19/unreachable"]["noticePlace"] and cells["ub-19/unreachable"]["closeName"] == ["Dismiss"], "the terminal toast stands in the toasts place, above the zoom row"
        assert cells["ub-19/not-accepted"]["notice"].startswith("Settings not accepted yetThe person who looks after the platform accepts them. Copy gives the command.") and "is-dim" in cells["ub-19/not-accepted"]["phone"]
        assert cells["ub-19/not-accepted"]["noticePlace"] and cells["ub-19/not-accepted"]["closeName"] == ["Dismiss", "Copy"]
        for state in ("ub-19/inbox-full", "ub-19/card-full", "ub-19/keyboard", "ub-19/inbox-empty", "ub-19/inbox-loading", "ub-19/lan-card"):
            assert "is-sheet-full" in cells[state]["phone"], state
        assert "is-dragging" in cells["ub-19/dragging"]["phone"]
        assert cells["ub-19/landscape"]["frame"] == "wb-gal-pframe is-land" and cells["ub-19/collapsed"]["frame"] == "wb-gal-pframe"
        assert cells["ub-19/gate"]["phone"] == "wb-blk wb-blk-phone wb-blk-pgate" and cells["ub-19/gate-ended"]["phone"] == "wb-blk wb-blk-phone wb-blk-pgate"
        # the inbox at full is UB-02's drawer itself, its first decision expanded with "Approve this content"
        assert "Approve this content" in cells["ub-19/inbox-full"]["text"] and "Nothing waits for you." in cells["ub-19/inbox-empty"]["text"]
        # the live page's inbox: the decision card it hosts stands in the expanded slot, and the drawer draws no answer button of its own there (H-1)
        hosted = cells["ub-19/inbox-hosted"]
        assert "UB-15 · the decision card of the expanded decision" in hosted["text"] and "Approve this content" not in hosted["text"]
        assert "Which plans go on the pricing page?" in hosted["text"], "the other decisions stay rows"
        # the parts other blocks build are labelled slots, and the board's open question shows as one
        assert cells["ub-19/narrow"]["text"].startswith("NEEDS-USER: what the icon bar keeps below 304 px (phone OPEN-26)")
        assert cells["ub-19/card-full"]["slots"] >= 1 and cells["ub-19/list"]["slots"] >= 1
        assert cells["ub-19/collapsed"]["caption"].startswith("SCREEN-26, the default: the sheet collapsed.")


def test_the_gallery_module_is_fictional_and_one_line_in_the_shared_files():
    text = (INTERFACE / "demo" / "gallery-phone_shell.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-phone_shell.js") == 1 and gallery.count("PHONE_SHELL_BLOCK") == 2


# --- after a review: a drag never swallows a later tap, a drop to collapsed is a close, the list's keys and its outside close ---------

AFTER_REVIEW = r"""
import "@FAKE@";
import { createPhoneSheet } from "@JS@/blocks/phone-sheet.js";
import { createPhoneBar } from "@JS@/blocks/phone-bar.js";
const out = {};
const fire = (node, type, ev = {}) => { const e = { target: node, button: 0, clientY: 0, preventDefault() { e.prevented = true; }, stopPropagation() { e.stopped = true; }, ...ev };
  (node.listeners[type] || []).forEach((fn) => fn(e)); return e; };
// a touch drag that ends with no click: the next tap on a button of the sheet's content reaches it
const closes = [];
const s = createPhoneSheet({ onClose: () => closes.push(s.position()) });
const mk = (text) => { const n = document.createElement("div"); n.textContent = text; return n; };
s.setLine({ el: mk("line"), name: "Feed" }, { el: mk("feed"), name: "Feed" });
fire(s.grip, "pointerdown", { clientY: 500 });
fire(s.el, "pointermove", { clientY: 320 });
fire(s.el, "pointerup", { clientY: 320 });
const button = document.createElement("button");
fire(s.el, "pointerdown", { target: button });
const tap = fire(s.el, "click", { target: button });
out.tap = { position: s.position(), swallowed: Boolean(tap.stopped || tap.prevented) };
// a mouse drag still swallows the click that ends it
fire(s.grip, "pointerdown", { clientY: 300 });
fire(s.el, "pointermove", { clientY: 360 });
fire(s.el, "pointerup", { clientY: 360 });
const ending = fire(s.el, "click", { target: s.lineBox });
out.ending = Boolean(ending.stopped);
// the down arrow, a drag or Escape that brings an opened content back to collapsed tells the screen, once
const card = { el: mk("card"), name: "Bruno", kind: "card" };
s.open(card);
const arrow = (k) => fire(s.grip, "keydown", { key: k });
arrow("ArrowDown"); arrow("ArrowDown");
out.arrow = { position: s.position(), content: s.content(), closes: closes.length };
s.open(card);
s.dragTo(40); s.release(400); s.dragTo(40); s.release(400);   // with nothing measured, each drag moves one position: full, half, collapsed
out.drag = { position: s.position(), closes: closes.length };
s.open(card);
fire(s.el, "keydown", { key: "Escape" });
out.escape = closes.length;
s.setPosition("half");
fire(s.el, "keydown", { key: "Escape" });
out.escapeFeed = closes.length;
// the phone's list of projects: Tab goes round the projects, Add and Leave and closes nothing; Escape on Add closes it; a click outside closes it
const b = createPhoneBar({ onHelp() {}, onSettings() {}, onNext() {}, onChoose() {}, onAdd() {}, onLeave() {}, onList() {}, onFeed() {}, onInbox() {} });
b.set({ projects: [{ id: "northwind-site", name: "Northwind site" }, { id: "harbor-app", name: "Harbor app" }], selected: "northwind-site", inbox: { state: "ready", count: 0 } });
b.buttons.name.click();
const box = b.list.children[0];
const [add, leave] = b.list.children[1].children;
const tab = (shift = false) => { const t = document.activeElement; (t.listeners.keydown || []).forEach((fn) => fn({ key: "Tab", shiftKey: shift, target: t, preventDefault() {}, stopPropagation() {} }));
  return fire(b.list, "keydown", { key: "Tab", shiftKey: shift, target: t }); };
const where = () => (document.activeElement === box ? "projects" : document.activeElement.textContent);
const walk = [];
for (const shift of [false, false, false, true]) { const e = tab(shift); walk.push([where(), b.isListOpen(), Boolean(e.prevented)]); }
out.walk = walk;
add.focus();
fire(b.list, "keydown", { key: "Escape", target: add });
out.escapeAdd = { open: b.isListOpen(), focus: document.activeElement === b.buttons.name };
b.buttons.name.click();
fire(document, "click", { target: leave });
out.inside = b.isListOpen();
fire(document, "click", { target: b.buttons.name });
out.onName = b.isListOpen();
fire(document, "click", { target: b.buttons.help });
out.outside = { open: b.isListOpen(), expanded: b.buttons.name.attrs["aria-expanded"] };
const still = createPhoneBar({ onHelp() {}, onSettings() {}, onNext() {}, onChoose() {}, onAdd() {}, onLeave() {}, onList() {}, onFeed() {}, onInbox() {}, outsideClose: false });
still.set({ projects: [{ id: "northwind-site", name: "Northwind site" }], selected: "northwind-site", inbox: { state: "ready", count: 0 } });
still.openList();
fire(document, "click", { target: still.buttons.help });
out.still = still.isListOpen();
console.log(JSON.stringify(out));
"""


@needs_node
def test_after_a_review_drags_closes_and_the_list_of_projects(tmp_path):
    o = run_node(tmp_path, AFTER_REVIEW.replace("s.lineBox", "s.el.children[1]"))
    assert o["tap"] == {"position": "half", "swallowed": False}, "a touch drag ends with no click: the next tap in the sheet is not swallowed"
    assert o["ending"] is True, "the click that ends a drag is still the drag's"
    assert o["arrow"] == {"position": "collapsed", "content": None, "closes": 1}, "the down arrow that drops the card tells the screen"
    assert o["drag"] == {"position": "collapsed", "closes": 2}, "so does a drag down to collapsed"
    assert o["escape"] == 3 and o["escapeFeed"] == 4, "Escape tells the screen once, with or without an opened content"
    assert o["walk"] == [["Add", True, True], ["Leave", True, True], ["projects", True, True], ["Leave", True, True]], "Tab goes round the list and closes nothing"
    assert o["escapeAdd"] == {"open": False, "focus": True}
    assert o["inside"] is True and o["onName"] is True, "a click in the list or on the name is not outside"
    assert o["outside"] == {"open": False, "expanded": "false"}
    assert o["still"] is True, "a static display passes outsideClose: false"
    assert rule(".wb-blk-psheet-line")["touch-action"] == "none", "a drag from the line is the sheet's, not a pan of the page"


def test_the_sheets_one_line_puts_the_newest_line_on_its_own_row_under_the_tabs():
    # boards s23-p, s25-p and s27-p: "Feed Team Replay 3 new" on one row and the whole newest line on the row under it (openhora-bridge.css 2580-2582)
    head = rule(".wb-blk-psheet-line .wb-blk-feed-head")
    assert head["flex-wrap"] == "wrap" and head["height"] == "auto" and head["row-gap"] == "0"
    assert rule(".wb-blk-psheet-line .wb-blk-feed-head > .wb-blk-marquee") == {"flex": "0 0 100%", "order": "3", "padding-bottom": "8px"}
    assert head["padding-bottom"] == "0", "with no newest line the active tab's underline sits on the sheet's bottom edge"


def test_the_sheets_line_is_one_container_with_the_sheets_grip_alone():
    # board s3-p: the line is one card (wb-feed wb-sheet) whose grip is its only handle; the feed block's own card and its chevron handle do not stand in it
    assert rule(".wb-blk-psheet-line .wb-blk-feed") == {"border": "0", "border-radius": "0", "box-shadow": "none", "background-color": "transparent"}
    assert rule(".wb-blk-psheet-line .wb-blk-feed-handle") == {"display": "none"}


def test_every_one_line_control_of_the_phone_is_one_control_high():
    # the maintainer, 2026-12-20: on the phone every field and button is the standard height, 36 px, the fields keeping their 16 px text; the computer's
    # compact controls (28 px copy buttons, pagination and small select, the 24 px close, the 32 px send) take it, and an icon-only one is 36 px square
    lines = [ln.split(" {", 1)[0] for ln in strip_comments(ub19_section()).splitlines() if ln.strip()]
    tall = next(ln for ln in lines if ln.startswith(".wb-blk-phone .pui-input:not(textarea)"))
    assert rule(tall) == {"box-sizing": "border-box", "height": "var(--wb-control-h)"}
    for name in ("select-sm", "pg", "rp-back-sm", "copy", "au-copy", "gd-copy", "pl-copy", "tk-copy"):
        assert f".wb-blk-phone .wb-blk-{name}" in tall.split(", "), name
    square = next(ln for ln in lines if ln.startswith(".wb-blk-phone .wb-blk-icon-sm"))
    assert rule(square) == {"box-sizing": "border-box", "width": "var(--wb-control-h)", "height": "var(--wb-control-h)"}
    assert rule(".wb-blk-phone .wb-blk-pg") == {"min-width": "var(--wb-control-h)"}
    assert rule(".wb-blk-phone .wb-blk-select-sm") == {"line-height": "normal"}
    # the text of a field stays 16 px, so a phone's browser does not zoom into it
    assert rule(".wb-blk-phone input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]), .wb-blk-phone textarea, .wb-blk-phone select") == {"font-size": "16px"}


def test_a_header_in_the_sheet_stands_on_the_sheets_own_ground():
    # the maintainer, 2026-12-20: on the phone a header such as "Spend today" has no muted band; it is the sheet's ground, as a drawer's header is
    assert rule(".wb-blk-psheet-body .pui-card-header") == {"background-color": "transparent", "color": "var(--pui-text)"}
    assert rule(".wb-blk-psheet-line .wb-blk-feed-head > .wb-blk-feed-tabs")["height"] == "calc(var(--wb-control-h) - 2 * var(--pui-border-width))"


SHELL_OPTIONS = r"""
import "@FAKE@";
import { createPhoneShell } from "@JS@/blocks/phone-shell.js";
import { createPhoneMeters } from "@JS@/blocks/phone-spend.js";
const none = () => {};
const handlers = { onHelp: none, onSettings: none, onFit: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none,
  onSpend: none, onZoomOut: none, onZoomIn: none };
const heard = [];
const shell = createPhoneShell({ ...handlers, onSheetPosition: (p) => heard.push(p) });
shell.sheet.open({ el: document.createElement("div"), name: "Guide", kind: "panel" });
shell.sheet.setPosition("full");
shell.sheet.close();
const quiet = createPhoneShell(handlers);
quiet.sheet.open({ el: document.createElement("div"), name: "Guide", kind: "panel" });
const credentials = [{ name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 }];
const m = createPhoneMeters({ onClose: none, meterHref: () => "#" });
m.set(credentials);
const without = { text: m.el.textContent, kids: m.el.children[1].children.length };
const rows = m.el.children[1].children[0];
m.set(credentials, { usdPerMin: 0.04, tokPerMin: 18000 }, 2);
const body = m.el.children[1];
const live = { kids: body.children.map((c) => c.attrs.class), rowsKept: body.children[0] === rows, label: body.querySelector(".wb-blk-live").attrs["aria-label"],
  text: body.children.slice(1).map((c) => c.textContent) };
m.set(credentials, { usdPerMin: 0.04, tokPerMin: 18000 }, 0);
const noneNotLive = m.el.children[1].children.length;
m.set(credentials, null, 3);
const back = m.el.children[1].children.length;
console.log(JSON.stringify({ heard, without, live, noneNotLive, back }));
"""


@needs_node
def test_the_shell_tells_the_sheets_position_and_the_meters_draw_the_live_rate(tmp_path):
    o = run_node(tmp_path, SHELL_OPTIONS)
    assert o["heard"] == ["half", "full", "collapsed"], "onSheetPosition, when given, hears every position the sheet moves to"
    assert o["without"]["kids"] == 1 and "/min" not in o["without"]["text"], "without a live rate the meters are as before"
    assert o["live"]["kids"] == ["wb-blk-meters", "wb-blk-live-row", "wb-blk-t-small wb-blk-t-muted"] and o["live"]["rowsKept"], \
        "the live row and the runs not counted live under the rows, as the popover draws them (s26-p-spend)"
    assert o["live"]["label"].startswith("Live:") and o["live"]["text"] == ["$0.04/min18k tok/min", "2 running runs not counted live"]
    assert o["noneNotLive"] == 2 and o["back"] == 1, "no not-live line at 0, no live row without a rate"


BAR_INBOX = r"""
import "@FAKE@";
import { createPhoneBar } from "@JS@/blocks/phone-bar.js";
const none = () => {};
const bar = createPhoneBar({ onHelp: none, onSettings: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none });
const model = { projects: [{ id: "a", name: "Northwind site" }], selected: "a", inbox: { state: "ready", count: 4 } };
bar.set(model); const plain = bar.buttons.inbox.attrs["aria-expanded"];
bar.set({ ...model, inboxOpen: true }); const open = bar.buttons.inbox.attrs["aria-expanded"];
bar.set(model); const again = bar.buttons.inbox.attrs["aria-expanded"];
console.log(JSON.stringify({ plain, open, again }));
"""


@needs_node
def test_the_icon_bars_inbox_icon_says_whether_the_inbox_is_open(tmp_path):
    assert run_node(tmp_path, BAR_INBOX) == {"plain": "false", "open": "true", "again": "false"}, "inboxOpen, as the top bar's (R2-3)"
