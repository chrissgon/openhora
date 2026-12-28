"""Tests of the place panels block (UB-18): the shell (the drawer and the phone's sheet, its head, "Back to <opener>", the cut title's tooltip, Escape),
its parts (sections, key and value lists, the command with Copy and "Copied", what leaves, a failed read, the empty block), and the panels drawn on it:
the channel, the Archive and its New source view, the source, the room board, the long forms, the reminders, and the drop zone. Its rules, its icons,
the boards' words, keyboard and focus, and its section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_place_panels.py
"""
from __future__ import annotations

import re

import standin_tree as st
from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["place-panel.js", "place-channel.js", "place-archive.js", "place-new-source.js", "place-source.js", "place-board.js", "place-forms.js", "place-reminders.js", "dropzone.js"]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the boards' drawings of the new icons (Lucide shapes), as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "cloud": '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "folder": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
    "hard-drive": '<line x1="22" x2="2" y1="12" y2="12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><line x1="6" x2="6.01" y1="16" y2="16"/><line x1="10" x2="10.01" y1="16" y2="16"/>',
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "notebook": '<path d="M2 6h4"/><path d="M2 10h4"/><path d="M2 14h4"/><path d="M2 18h4"/><rect width="16" height="20" x="4" y="2" rx="2"/><path d="M16 2v20"/>',   # a notion source (UB-18b, s13: R4-11)
    "pin": '<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
    "refresh-cw": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',   # the file UB-11 added first
    "sparkles": '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',   # the file UB-09 added first
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "video": '<path d="m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"/><rect x="2" y="6" width="14" height="12" rx="2"/>',
}

# The canvas's rules (openhora-bridge.css, the .wb-pl, .wb-agd, .wb-src, .wb-drop, .wb-up and .wb-c7 rules), each as the block's rule.
RULES = {
    ".wb-blk-pl > .pui-card-header": "background-color: transparent; color: var(--pui-text); padding: 12px 16px; flex: none;",
    ".wb-blk-pl-sheet > .pui-card-header": "padding-top: 0;",
    ".wb-blk-pl-title": "display: block; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;",
    ".wb-blk-pl-sect": "display: flex; flex-direction: column; gap: 8px; min-width: 0; padding: 12px 0; border-top: 1px solid var(--pui-border);",
    ".wb-blk-pl-kv": "display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 4px 12px; margin: 0; font-size: 13px; line-height: 1.5;",
    ".wb-blk-pl-command": "box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);",
    ".wb-blk-pl-code": "flex: 1 1 auto; min-width: 0; margin: 0; padding-top: 3px; overflow-wrap: anywhere; white-space: pre-wrap;",
    ".wb-blk-pl-copy": "box-sizing: border-box; height: 28px; gap: 4px; padding: 0 10px; font-size: 12px; flex: none;",
    ".wb-blk-pl-bullets": "list-style: disc; margin: 0; padding: 0 0 0 18px; display: block; font-size: 12px; line-height: 1.5;",
    ".wb-blk-pl-empty": "box-sizing: border-box; display: flex; flex-direction: column; align-items: center; gap: 8px; margin: 0; padding: 24px 12px; text-align: center; color: var(--pui-text-muted); border: 1px dashed var(--pui-border); border-radius: var(--pui-radius);",
    ".wb-blk-pl-table": "table-layout: fixed; width: 100%; font-size: 12px;",
    ".wb-blk-pl-c-profile": "width: 34%;",
    ".wb-blk-pl-c-num": "width: 72px;",
    ".wb-blk-pl-grip-bar": "display: block; width: 40px; height: 4px; border-radius: 2px; background-color: var(--pui-muted);",
    '.wb-blk-pl-tab[aria-selected="true"]': "border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;",
    ".wb-blk-pl-cards": "display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; min-width: 0;",
    ".wb-blk-pl-sheet .wb-blk-pl-cards": "grid-template-columns: minmax(0, 1fr);",
    '.wb-blk-pl-card[aria-pressed="true"]': "border-color: var(--pui-theme); box-shadow: inset 0 0 0 1px var(--pui-theme); background-color: color-mix(in oklab, var(--pui-theme) 10%, transparent);",
    ".wb-blk-pl-drop": "position: relative; box-sizing: border-box; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; width: 100%; min-height: 112px; padding: 16px; border: 2px dashed var(--pui-muted); border-radius: var(--pui-radius); background-color: var(--wb-sunken); color: var(--pui-text); text-align: center; cursor: pointer;",
    ".wb-blk-pl-drop.is-over": "border-color: var(--pui-theme); background-color: color-mix(in oklab, var(--pui-theme) 14%, var(--wb-sunken));",
    ".wb-blk-pl-drop.is-refused": "border-color: var(--pui-error);",
    ".wb-blk-pl-up.is-refused": "border-color: var(--pui-error);",
    ".wb-blk-pl-short": "display: flex; align-items: center; gap: 8px; min-width: 0; padding: 0 0 4px 52px;",
    ".wb-blk-pl-foot": "display: flex; flex: none; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; box-sizing: border-box; padding: 12px 16px; border-top: 1px solid var(--pui-border);",
    ".wb-blk-pl-desc-t": "flex: 1 1 auto; min-width: 0; margin: 0; font-size: 14px; line-height: 24px; overflow-wrap: anywhere;",
    ".wb-blk-pl-ver": "display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; min-height: 32px; padding: 4px 0; border-top: 1px solid var(--pui-border); font-size: 13px; line-height: 1.5;",
    ".wb-blk-pl-remove": "display: inline-flex; align-items: center; gap: 6px; align-self: flex-start; color: var(--wb-ink-error);",
    ".wb-blk-pl-openerr": "color: var(--wb-ink-error); opacity: 0.85;",
    ".wb-blk-pl-stale": "margin: 0; color: var(--wb-ink-warn);",
    ".wb-blk-pl-task-m": "display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; min-width: 0;",
    ".wb-blk-pl-sw.is-working": "color: color-mix(in oklab, var(--pui-success), var(--pui-text) 25%);",
    ".wb-blk-pl-sw.is-waiting, .wb-blk-pl-sw.is-held": "color: var(--wb-ink-warn);",
    ".wb-blk-pl-filerow": "display: flex; flex-direction: column; gap: 4px; min-width: 0; padding: 10px 0; border-top: 1px solid var(--pui-border);",
    ".wb-blk-pl-preview": "display: flex; flex-direction: column; gap: 8px; min-width: 0; margin-top: 4px; padding: 12px; border: 1px solid var(--pui-border); border-radius: var(--pui-radius); background-color: var(--wb-sunken);",
    ".wb-blk-pl-preview .wb-blk-pl-kv > dd": "overflow: visible; text-overflow: clip; white-space: normal; overflow-wrap: anywhere;",
    ".wb-blk-pl-about": "margin-top: 16px; border-top: 1px solid var(--pui-border); padding-top: 4px;",
}


def section_css() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-18 place panels --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules --------------------------------------------------------------------------------------


def test_the_section_is_one_rule_a_line_in_the_namespace_with_tokens_only():
    lines = [ln for ln in strip_comments(section_css()).splitlines() if ln.strip()]
    assert len(lines) > 100
    for ln in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]+; \}", ln), ln
        assert all(".wb-blk" in part for part in ln.split(" {", 1)[0].split(",")), ln
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", ln), ln
    selectors = [ln.split(" {", 1)[0] for ln in lines]
    assert len(selectors) == len(set(selectors)), "one rule for each selector"


def test_the_place_panel_rules_are_the_canvas_rules():
    for selector, text in RULES.items():
        assert rule(selector) == declarations(text), selector


def test_the_new_icons_are_files_names_and_mask_lines():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "</svg>\n", name
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_are_checked_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "navigator" not in text and not re.search(r"\blocation\.", text), name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../frame/icons.js", "../frame/arrows.js", "../format.js"} or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"


# --- the shell -----------------------------------------------------------------------------------------------------------------

SHELL = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { createPlacePanel } from "@JS@/blocks/place-panel.js";
const calls = [];
const p = createPlacePanel({ onClose: () => calls.push("close"), onBack: () => calls.push("back"), onGrip: () => calls.push("grip") });
const key = (node, k) => { let stopped = false; (node.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() { stopped = true; } })); return stopped; };
const kids = (n) => n.children.filter((c) => c.attrs).map((c) => c.attrs.class);
const body = () => document.createElement("p");
p.set({ title: "Telegram", name: "Telegram channel", body: [body()] });
const head = p.el.children[0];
const close = byName(p.el, "Close");
const title = p.el.querySelector("h2");
const plain = { cls: p.el.attrs.class, role: p.el.attrs.role, name: p.el.attrs["aria-label"], head: kids(head), title: title.textContent, titleTip: title.attrs.title,
  tabindex: title.attrs.tabindex || null, close: [close.attrs.title, close.children[0].attrs.class] };
close.focus();
p.set({ title: "Telegram", name: "Telegram channel", body: [body()] });
const closeKept = !close.dropped && byName(p.el, "Close") === close;
close.click();
key(p.el, "Escape");
p.set({ title: "brand-guide", name: "Source brand-guide", back: "Archive", body: [body()] });
const back = p.el.querySelector(".wb-blk-pl-back");
const backed = { head: head.attrs.class, row: kids(head.children[0]), word: back.textContent, icon: back.children[0].attrs.class };
key(p.el, "Escape");
back.click();
p.set({ title: "pricing-notes-for-the-harbor-app-launch-week", name: "Source pricing-notes", cut: true, body: [body()] });
const tip = p.el.querySelector(".wb-blk-pl-tip");
const seen = [tip.hidden];
(title.listeners.focus || []).forEach((fn) => fn({}));
seen.push(tip.hidden);
const stopped = key(title, "Escape");
seen.push(tip.hidden);
const cut = { tabindex: title.attrs.tabindex, described: title.attrs["aria-describedby"] === tip.attrs.id, role: tip.attrs.role, text: tip.textContent, stopped };
p.set({ title: "Telegram", name: "Telegram channel", body: [body()], sheet: "half" });
const grip = p.el.children[0];
grip.click();
const sheet = { cls: p.el.attrs.class, name: p.el.attrs["aria-label"], grip: [grip.attrs["aria-label"], grip.attrs.title], first: kids(p.el)[0] };
p.set({ title: "Reminders", name: "Reminders", body: [body()], sheet: "full" });
sheet.full = [p.el.attrs["aria-label"], p.el.children[0].attrs["aria-label"]];
console.log(JSON.stringify({ plain, closeKept, backed, cut, seen, sheet, calls }));
"""


@needs_node
def test_the_shell_head_back_title_tooltip_escape_and_sheet(tmp_path):
    o = run_node(tmp_path, SHELL)
    assert o["plain"] == {"cls": "wb-blk pui-card wb-blk-drawer wb-blk-pl", "role": "region", "name": "Telegram channel",
                          "head": ["wb-blk-pl-tipwrap", "wb-blk-head-gap", "pui-btn pui-link pui-surface wb-blk-icon-sm"], "title": "Telegram", "titleTip": "Telegram",
                          "tabindex": None, "close": ["Close", "wb-icon wb-icon-x wb-i16"]}
    assert o["closeKept"] is True, "a re-render keeps the focused Close in the page"
    assert o["backed"] == {"head": "pui-card-header wb-blk-card-head wb-blk-pl-head is-stacked", "row": ["pui-btn pui-link pui-surface wb-blk-pl-back", "wb-blk-head-gap",
                           "pui-btn pui-link pui-surface wb-blk-icon-sm"], "word": "Back to Archive", "icon": "wb-icon wb-icon-arrow-left wb-i16"}
    assert o["cut"] == {"tabindex": "0", "described": True, "role": "tooltip", "text": "pricing-notes-for-the-harbor-app-launch-week", "stopped": True}
    assert o["seen"] == [True, False, True], "the tooltip shows on keyboard focus and Escape closes it"
    assert o["sheet"] == {"cls": "wb-blk pui-card wb-blk-pl wb-blk-pl-sheet", "name": "Telegram channel, half", "grip": ["Panel size, half", "Panel size, half"],
                          "first": "pui-btn pui-link pui-surface wb-blk-pl-grip", "full": ["Reminders, full", "Panel size, full"]}
    # Close; Escape closes; with a back: Escape goes back first, and the Back button goes back; the tooltip's Escape stops there; the grip
    assert o["calls"] == ["close", "close", "back", "back", "grip"]


PARTS = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { command, leaves, failure, section, kv, badge, emptyBlock, COPIED_MS } from "@JS@/blocks/place-panel.js";
import { settle } from "@FAKE@";
const copied = [];
const c = command("Start", "openhora serve --project northwind-site --messaging telegram", { onCopy: (t) => { copied.push(t); return true; } });
const copy = c.querySelector(".wb-blk-pl-copy");
const before = [copy.textContent, copy.attrs["aria-label"]];
copy.click();
await settle();
const after = [copy.textContent, copy.attrs["aria-label"], copy.children[0].attrs.class];
const refused = command("Mend", "x", { onCopy: () => false });
refused.querySelector("button").click();
await settle();
const held = command("", "openhora tasks --held --project northwind-site", { name: "Copy: the held task" });
const l = leaves(["A"], ["B", "C"]);
const f = failure(null, () => {});
const g = failure("The read failed: the service did not answer in time.", () => {});
const s = section("Sources", { count: 4, note: "What the section holds, in one muted line." }, kv([["Platform", "Telegram"], ["State", badge("running", "success")]]));
console.log(JSON.stringify({
  before, after, copied, ms: COPIED_MS, refused: refused.querySelector("button").textContent, held: held.querySelector("button").attrs["aria-label"],
  label: c.children[0].textContent, code: c.querySelector("code").textContent,
  leaves: [l.attrs["aria-label"], l.querySelectorAll("p").map((p) => p.textContent), l.querySelectorAll("li").map((i) => i.textContent)],
  fail: [f.querySelector(".wb-blk-note").attrs.role, f.textContent, g.textContent, f.querySelector("button").textContent],
  sect: [s.tagName, s.attrs["aria-label"], s.children[0].textContent, s.querySelector(".pui-badge").attrs.class, s.querySelector(".wb-blk-pl-note").textContent,
    s.querySelectorAll("dt").map((d) => d.textContent), s.querySelector("dd").attrs.title],
  empty: [emptyBlock("No source yet. Add one with New source.").attrs.role],
}));
"""


@needs_node
def test_the_parts_command_copy_leaves_failure_section(tmp_path):
    o = run_node(tmp_path, PARTS)
    assert o["before"] == ["Copy", "Copy: Start"]
    assert o["after"] == ["Copied", "Copied", "wb-icon wb-icon-check wb-i12"] and o["ms"] == 2000
    assert o["copied"] == ["openhora serve --project northwind-site --messaging telegram"]
    assert o["refused"] == "Copy", "a copy that failed does not say Copied"
    assert o["held"] == "Copy: the held task"
    assert o["label"] == "Start" and o["code"] == "openhora serve --project northwind-site --messaging telegram"
    assert o["leaves"] == ["What leaves the platform", ["Leaves", "Never leaves"], ["A", "B", "C"]]
    assert o["fail"] == ["alert", "This could not be read.Try again", "The read failed: the service did not answer in time.Try again", "Try again"]
    assert o["sect"] == ["SECTION", "Sources", "Sources4", "pui-badge pui-soft pui-theme pui-rounded-full", "What the section holds, in one muted line.",
                         ["Platform", "State"], "Telegram"]
    assert o["empty"] == ["status"]


# --- the channel ---------------------------------------------------------------------------------------------------------------

CHANNEL = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { channelView } from "@JS@/blocks/place-channel.js";
const calls = [];
const base = { state: "ready", platform: "Telegram", channel: "running", lastActivity: "10:00 today", noticeMode: "text", publicAddress: "not needed",
  command: { label: "Start", text: "openhora serve --project northwind-site --messaging telegram" }, leave: ["a"], never: ["b"],
  senders: [{ profile: "owner", senders: 2, groups: [["release", "lets a held task go"]] }],
  widening: [{ group: "approve-effect-send", profile: "owner", meaning: "approves an effect that sends" }], interpreter: true };
const h = { onOpenHolders: () => calls.push("holders"), onOpenConnections: () => calls.push("connections"), onRetry: () => calls.push("retry") };
const v = channelView(base, h);
const box = document.createElement("div"); box.append(...v.body);
const sections = box.children.map((s) => s.attrs["aria-label"]);
const links = box.querySelectorAll(".wb-blk-pl-link");
links.forEach((l) => l.click());
const tones = ["running", "stopped", "paused", "not started", "not started by this service"].map((w) => {
  const b = document.createElement("div"); b.append(...channelView({ ...base, channel: w }, h).body); return b.querySelector(".pui-badge").attrs.class; });
const empty = document.createElement("div"); empty.append(...channelView({ ...base, senders: [], widening: [], interpreter: false }, h).body.filter(Boolean));
const err = channelView({ ...base, state: "error", error: null }, h);
err.body[0].querySelector("button").click();
const table = box.querySelector("table");
const two = ["Telegram is not delivering messages.", "A message was not delivered."];
const drawn = (changes) => { const b = document.createElement("div"); b.append(...channelView({ ...base, ...changes }, h).body.filter(Boolean)); return b; };
const noted = (b) => b.querySelectorAll(".wb-blk-note").map((n) => [n.attrs.class, n.attrs.role || null, n.textContent]);
const ready = drawn({ undelivered: two });
const older = drawn({ state: "error", error: "Telegram is not connected.", undelivered: two });
const partial = drawn({ state: "older", title: "WhatsApp cloud", line: "Telegram is connected.", undelivered: two });
const titled = channelView({ ...base, platform: "whatsapp-cloud", title: "WhatsApp cloud" }, h);
const undelivered = { ready: noted(ready.children[0]), first: ready.children[0].children[1].attrs.class, older: noted(older), olderOrder: older.children.map((c) => c.attrs.class),
  partial: [partial.children.map((c) => c.attrs.class), partial.textContent, partial.querySelectorAll("button").length], titled: [titled.title, titled.name] };
console.log(JSON.stringify({ title: v.title, name: v.name, sections, links: links.map((l) => l.textContent), calls, tones,
  note: byName(box, "Commands").querySelector(".wb-blk-pl-note").textContent,
  caption: table.querySelector("caption").textContent, heads: table.querySelectorAll("th").map((t) => t.textContent),
  tbox: [box.querySelector(".wb-blk-pl-tbox").attrs.tabindex, box.querySelector(".wb-blk-pl-tbox").attrs["aria-label"]],
  group: table.querySelector(".wb-blk-pl-grp").textContent, widening: box.querySelector(".wb-blk-pl-item").textContent,
  accepted: byName(box, "Widening").querySelectorAll(".wb-blk-pl-note").map((n) => n.textContent),
  line: box.querySelector(".wb-blk-pl-line").textContent, emptySections: empty.children.map((s) => s.attrs["aria-label"]),
  undelivered, emptyText: empty.querySelector(".wb-blk-pl-empty").textContent, emptyLine: empty.querySelector(".wb-blk-pl-line").textContent, err: err.body[0].textContent }));
"""


@needs_node
def test_the_channel_panel_sections_words_and_states(tmp_path):
    o = run_node(tmp_path, CHANNEL)
    assert o["title"] == "Telegram" and o["name"] == "Telegram channel"
    assert o["sections"] == ["Details", "Commands", "What leaves the platform", "Senders", "Widening", "Interpreter"]
    assert o["links"] == ["Open the holders table", "Open the control room's Connections tab"] and o["calls"][:2] == ["holders", "connections"]
    assert o["tones"] == [f"pui-badge pui-soft pui-{t}" for t in ("success", "error", "warn", "muted", "muted")]
    assert o["note"] == "Run it when the channel stops; nothing restarts a bridge by itself."
    assert o["caption"] == "Who speaks through the channel, by profile" and o["heads"] == ["Profile", "Senders", "May use"]
    assert o["tbox"] == ["0", "Senders"]
    assert o["group"] == "release: lets a held task go" and o["widening"] == "approve-effect-send for the profile ownerapproves an effect that sends"
    assert o["accepted"] == ["It is accepted in the terminal."]
    assert o["line"] == "The interpreter reads this channel's lines."
    assert o["emptySections"] == ["Details", "Commands", "What leaves the platform", "Senders", "Interpreter"]
    assert o["emptyText"] == "No sender is listed, so the bridge skips this channel."
    assert o["emptyLine"] == "The interpreter does not read this channel's lines."
    assert o["err"] == "This could not be read.Try again" and o["calls"][-1] == "retry"
    warn = [["wb-blk-note pui-soft pui-warn", None, t] for t in ("Telegram is not delivering messages.", "A message was not delivered.")]
    got = o["undelivered"]
    assert got["ready"] == warn and got["first"] == "wb-blk-note pui-soft pui-warn", "the notes come first in Details, with no alert role"
    assert got["older"][:2] == warn and got["older"][2][1] == "alert", "and above the failure on a service without the read"
    assert got["olderOrder"] == ["wb-blk-note pui-soft pui-warn"] * 2 + ["wb-blk-tfail"]
    classes, text, buttons = got["partial"]
    assert classes == ["wb-blk-note pui-soft pui-warn"] * 2 + ["wb-blk-pl-para"] and text.endswith("Telegram is connected.") and buttons == 0, "a neutral line: no failure, no Try again"
    assert got["titled"] == ["WhatsApp cloud", "WhatsApp cloud channel"], "the title is the name the Places row wears"


# --- the Archive and New source ---------------------------------------------------------------------------------------------------

ARCHIVE = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { archiveView } from "@JS@/blocks/place-archive.js";
const calls = [];
const sources = [
  { id: "brand-guide", type: "file", status: "ok", date: "28 Nov", file: "guide.pdf" },
  { id: "pricing-notes", type: "mail", status: "ok", stale: true, date: "27 Nov" },
  { id: "launch-plan", type: "notion", status: "ok", date: "30 Nov", isNew: true },
  { id: "team-drive", type: "drive", status: "missing", date: "20 Nov" },
];
const h = { onNewSource: () => calls.push("new"), onOpenSource: (id) => calls.push(id), onRestore: (id) => calls.push(`restore ${id}`), onUndo: () => calls.push("undo") };
const box = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); return b; };
const v = archiveView({ state: "ready", sources, canWrite: true, added: "launch-plan" }, h);
const b = box(v);
const rows = b.querySelectorAll(".wb-blk-pl-row");
rows[0].click();
v.actions[0].click();
const count = b.querySelector(".wb-blk-pl-sect-h .pui-badge");
const input = b.querySelector("input");
input.value = "pricing"; input.listeners.input.forEach((fn) => fn({}));
const search = [count.textContent, b.querySelectorAll(".wb-blk-pl-li").map((li) => li.hidden)];
input.value = "brand kit"; input.listeners.input.forEach((fn) => fn({}));
const noMatch = [count.textContent, b.querySelector(".wb-blk-pl-nomatch").hidden, b.querySelector(".wb-blk-pl-nomatch-t").textContent];
b.querySelector(".wb-blk-pl-nomatch").querySelector("button").click();
const cleared = [count.textContent, input.value, b.querySelector(".wb-blk-pl-nomatch").hidden];
// the arrow keys move through the rows
rows[0].focus();
const list = b.querySelector(".wb-blk-pl-list");
list.listeners.keydown.forEach((fn) => fn({ key: "ArrowDown", preventDefault() {} }));
const moved = document.activeElement === rows[1];
const withheld = archiveView({ state: "ready", sources, canWrite: false }, h);
const empty = box(archiveView({ state: "ready", sources: [], canWrite: true, addCommand: { label: "Add a source", text: "openhora source add brand-guide --project northwind-site" },
  removedList: [{ id: "brand-guide", date: "30 Nov" }] }, h));
const removedBtn = empty.querySelector(".wb-blk-pl-about-btn");
const closed = [removedBtn.attrs["aria-expanded"], empty.querySelector(".wb-blk-pl-about-body").hidden];
removedBtn.click();
const opened = [removedBtn.attrs["aria-expanded"], empty.querySelector(".wb-blk-pl-about-body").hidden];
const restore = empty.querySelector(".wb-blk-pl-rem").querySelector("button");
restore.click();
const many = box(archiveView({ state: "ready", sources: Array.from({ length: 30 }, (_, i) => ({ id: `s${i}`, type: "file", status: "ok", date: "1 Nov" })) }, h));
const removed = box(archiveView({ state: "ready", sources: sources.slice(1), removed: "brand-guide" }, h));
removed.querySelector(".wb-blk-pl-status").querySelector("button").click();
console.log(JSON.stringify({
  title: v.title, name: v.name, action: [v.actions[0].textContent, v.actions[0].children[0].attrs.class],
  rows: rows.map((r) => [r.attrs["aria-label"], r.attrs.title, r.querySelectorAll(".pui-badge").map((x) => x.textContent + "|" + x.attrs.class), r.children[0].attrs.class]),
  isNew: rows[2].attrs.class, added: b.querySelector(".wb-blk-pl-status").textContent, search, noMatch, cleared, moved, calls,
  placeholder: [input.attrs.placeholder, input.attrs["aria-label"], input.attrs.type],
  withheld: withheld.actions.length, emptyText: empty.querySelector(".wb-blk-pl-empty").textContent, emptyCount: empty.querySelector(".pui-badge").textContent,
  emptyCmd: empty.querySelector(".wb-blk-pl-cmd").textContent, closed, opened, removedWord: removedBtn.textContent,
  rem: [empty.querySelector(".wb-blk-pl-rem").textContent, restore.attrs["aria-label"]],
  many: [many.querySelector(".wb-blk-pl-note").textContent, many.querySelector(".pui-badge").textContent],
  removed: removed.querySelector(".wb-blk-pl-status").textContent,
}));
"""


@needs_node
def test_the_archive_rows_search_removed_and_keys(tmp_path):
    o = run_node(tmp_path, ARCHIVE)
    assert o["title"] == "Archive" and o["name"] == "Archive"
    assert o["action"] == ["New source", "wb-icon wb-icon-plus wb-i16"]
    assert o["rows"][0] == ["brand-guide, file, ok, 28 Nov", "brand-guide", ["ok|pui-badge pui-soft pui-success"], "wb-icon wb-icon-file-text wb-i16"]
    assert o["rows"][1] == ["pricing-notes, mail, ok, stale, 27 Nov", "pricing-notes", ["ok|pui-badge pui-soft pui-success", "stale|pui-badge pui-soft pui-muted"], "wb-icon wb-icon-mail wb-i16"]
    assert o["rows"][2] == ["launch-plan, notion, just added, ok, 30 Nov", "launch-plan", ["just added|pui-badge pui-soft pui-theme", "ok|pui-badge pui-soft pui-success"],
                            "wb-icon wb-icon-notebook wb-i16"]
    assert o["rows"][3] == ["team-drive, drive, missing, 20 Nov", "team-drive", ["missing|pui-badge pui-soft pui-error"], "wb-icon wb-icon-hard-drive wb-i16"]
    assert "is-new" in o["isNew"] and o["added"] == "Source added: launch-plan."
    assert o["placeholder"] == ["Search sources", "Search sources", "search"]
    assert o["search"] == ["1 of 4", [True, False, True, True]], "the search filters in the page"
    assert o["noMatch"] == ["0 of 4", False, "No source matches “brand kit”."]
    assert o["cleared"] == ["4", "", True]
    assert o["moved"] is True
    assert o["calls"] == ["brand-guide", "new", "restore brand-guide", "undo"]
    assert o["withheld"] == 0, "without the write permission New source is not drawn"
    assert o["emptyText"] == "No source yet. Add one with New source." and o["emptyCount"] == "0"
    assert o["emptyCmd"].startswith("Add a sourceopenhora source add brand-guide --project northwind-site")
    assert o["closed"] == ["false", True] and o["opened"] == ["true", False] and o["removedWord"] == "Removed1"
    assert o["rem"] == ["brand-guideremoved 30 NovRestore", "Restore brand-guide"]
    assert o["many"] == ["The Archive room draws 24 of them; all 30 are listed here.", "30"]
    assert o["removed"] == "brand-guide was removed.Undo"


NEW_SOURCE = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { newSourceView, PLACES, SHORT_HELP } from "@JS@/blocks/place-new-source.js";
const calls = [];
const h = { onPlace: (p) => calls.push(p), onAdd: (one) => calls.push(one), onBack: () => calls.push("back"), onEditShort: (n) => calls.push(`edit ${n}`) };
const box = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); if (v.foot) b.append(v.foot); return b; };
const where = newSourceView({}, h);
const w = box(where);
const cards = w.querySelectorAll(".wb-blk-pl-card");
cards[1].click();
w.querySelector(".wb-blk-pl-back").click();
const files = box(newSourceView({ place: "computer", files: [
  { name: "brand-guide.pdf", size: "2.1 MB", short: "brand-guide" }, { name: "pricing-notes.docx", size: "86 KB", short: "pricing-notes" },
  { name: "launch-video.mp4", size: "412 MB", refused: "launch-video.mp4 · This type of file cannot be read." }] }, h));
files.querySelectorAll(".wb-blk-pl-short button")[0].click();
const one = newSourceView({ place: "computer", files: [{ name: "launch-plan.pdf", size: "1.4 MB" }], one: { short: "launch-plan" } }, h, "t1");
const o1 = box(one);
o1.querySelector("textarea").value = "The launch plan.";
one.foot.querySelector("button").click();
const refused = box(newSourceView({ place: "computer", files: [{ name: "brand-guide.pdf", size: "2.1 MB" }],
  one: { short: "brand-guide", error: "A source named brand-guide already exists. Choose another short name." } }, h, "t2"));
const items = [{ kind: "folder", name: "Campaigns", date: "20 Nov" }, { kind: "file", name: "brand-guide.pdf", date: "28 Nov", checked: true, short: "brand-guide" },
  { kind: "file", name: "pricing-notes.docx", date: "27 Nov", checked: true, short: "pricing-notes" },
  { kind: "file", name: "launch-video.mp4", sub: "Not supported: video", date: "24 Nov", disabled: true }];
const drive = box(newSourceView({ place: "drive", picker: { state: "ready", crumbs: ["My Drive", "Marketing"], items } }, h));
const off = newSourceView({ place: "drive", picker: { state: "not-connected", command: "uv run providers/accounts/google_auth.py authorize" } }, h);
const fail = box(newSourceView({ place: "drive", picker: { state: "error" } }, h));
const notion = box(newSourceView({ place: "notion", picker: { state: "not-connected", command: "x" } }, h));
console.log(JSON.stringify({
  where: [where.title, where.name, where.foot || null, w.querySelector(".wb-blk-pl-back").textContent, w.querySelector(".wb-blk-pl-cards").attrs.role,
    w.querySelector(".wb-blk-pl-cards").attrs["aria-label"], w.querySelector(".wb-blk-pl-sub").textContent],
  cards: cards.map((c) => [c.attrs["aria-pressed"], c.textContent, c.querySelector(".wb-icon").attrs.class]), places: PLACES.map((p) => p.key),
  files: [files.querySelector(".wb-blk-pl-drop-fld label").textContent, files.querySelector(".wb-blk-pl-drop-t").textContent, files.querySelector("input").attrs.multiple,
    files.querySelector(".wb-blk-pl-uplist").attrs["aria-label"], files.querySelectorAll(".wb-blk-pl-up").map((r) => r.attrs.class),
    files.querySelector(".wb-blk-pl-up.is-refused").querySelector(".wb-blk-pl-error").textContent,
    files.querySelector(".wb-blk-pl-short button").attrs["aria-label"], files.querySelector(".wb-blk-pl-short button").attrs.title,
    files.querySelector(".wb-blk-pl-foot").textContent, byName(files, "Remove brand-guide.pdf") !== null],
  one: [o1.querySelectorAll("label").map((l) => l.textContent), o1.querySelector(".wb-blk-pl-info").attrs["aria-label"] === SHORT_HELP,
    o1.querySelector(".wb-blk-pl-info").attrs.role, o1.querySelector(".wb-blk-pl-info").attrs.tabindex, o1.querySelectorAll(".wb-blk-pl-help").map((x) => x.textContent),
    one.foot.textContent, one.foot.attrs.class],
  refused: [refused.querySelector("input[aria-invalid]") !== null, refused.querySelector(".wb-blk-pl-error").textContent],
  drive: [drive.querySelector("nav").attrs["aria-label"], drive.querySelector("nav").textContent, drive.querySelector("[aria-current]").textContent,
    drive.querySelector("input[type=\"search\"]").attrs.placeholder, drive.querySelector(".wb-blk-pl-pick").attrs["aria-label"],
    drive.querySelectorAll("input[type=\"checkbox\"]").map((c) => [c.attrs["aria-label"], "checked" in c.attrs, "disabled" in c.attrs]),
    drive.querySelectorAll(".wb-blk-pl-short").length, drive.querySelector(".wb-blk-pl-foot").textContent, drive.querySelector(".is-off").textContent],
  off: [off.body[2].textContent, off.foot || null], fail: fail.querySelector(".wb-blk-tfail").textContent, notion: notion.querySelector(".wb-blk-pl-para").textContent,
  calls,
}));
"""


@needs_node
def test_new_source_places_files_pickers_and_the_foot(tmp_path):
    o = run_node(tmp_path, NEW_SOURCE)
    assert o["where"] == ["Archive", "Archive, New source", None, "Back to sources", "group", "Where is it?", "Where is it?"]
    assert o["cards"] == [["false", "This computerFiles from this device.", "wb-icon wb-icon-monitor wb-i16"],
                          ["false", "Google DrivePick files from your Drive.", "wb-icon wb-icon-hard-drive wb-i16"],
                          ["false", "OneDrivePick files from your OneDrive.", "wb-icon wb-icon-cloud wb-i16"],
                          ["false", "NotionPick pages shared with openhora.", "wb-icon wb-icon-file-text wb-i16"]]
    assert o["files"] == ["Files", "Drop files here or click to choose", "", "Chosen files", ["wb-blk-pl-up", "wb-blk-pl-up", "wb-blk-pl-up is-refused"],
                          "launch-video.mp4 · This type of file cannot be read.", "Edit the short name of brand-guide.pdf", "Edit the short name", "2 filesAdd 2 sources", True]
    assert o["one"] == [["File", "Short name", "What's in it (optional)"], True, "img", "0",
                        ["Agents cite the source by this name. Lowercase letters, digits and hyphens, up to 40.", "Agents read this to decide when to open it."],
                        "Add source", "wb-blk-pl-foot is-end"]
    assert o["refused"] == [True, "A source named brand-guide already exists. Choose another short name."]
    assert o["drive"] == ["Location", "My Drive/Marketing", "Marketing", "Search in Drive", "Open the folder Campaigns",
                          [["brand-guide.pdf", True, False], ["pricing-notes.docx", True, False], ["launch-video.mp4", False, True]],
                          2, "2 selectedAdd 2 sources", "launch-video.mp4Not supported: video24 Nov"]
    assert o["off"][0].startswith("The platform is not connected to your Google account yet. The person who looks after it connects it once.Connect Google Drive") and o["off"][1] is None
    assert o["fail"] == "Google Drive could not be read. Try again.Try again"
    assert o["notion"] == "Share the pages with openhora in Notion. The person who looks after the platform then connects it once."
    assert o["calls"] == ["drive", "back", "edit brand-guide.pdf", {"short": "launch-plan", "description": "The launch plan."}]


DROP = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { dropZone } from "@JS@/blocks/dropzone.js";
const got = [];
const z = dropZone({ id: "d1", label: "File", hint: "PDF, Word, Excel, PowerPoint, HTML, CSV or text · up to 26.2 MB", onFiles: (f) => got.push(f.length) });
const box = z.querySelector(".wb-blk-pl-drop");
const title = box.querySelector(".wb-blk-pl-drop-t");
const ev = (files) => ({ preventDefault() {}, dataTransfer: { files } });
const idle = [z.querySelector("label").attrs.for, title.textContent, box.attrs.class, box.querySelector(".wb-icon").attrs.class];
box.listeners.dragover.forEach((fn) => fn(ev([])));
const over = [title.textContent, box.attrs.class];
box.listeners.drop.forEach((fn) => fn(ev(["a", "b"])));
const dropped = [title.textContent, box.attrs.class];
const removed = [];
const chosen = dropZone({ id: "d2", label: "File", hint: "x", files: [{ name: "pricing-notes.docx", size: "86 KB" }], onRemove: (n) => removed.push(n) });
chosen.querySelector("button").click();
const err = dropZone({ id: "d3", label: "File", hint: "x", error: "This file is larger than 26.2 MB." });
const bare = dropZone({ id: "d4", label: null, hint: "x" });
console.log(JSON.stringify({ idle, over, dropped, got, removed,
  chosen: [chosen.querySelector(".wb-blk-pl-drop").attrs.class, chosen.querySelector(".wb-blk-pl-file").textContent, chosen.querySelector("input").attrs.tabindex,
    chosen.querySelector("button").attrs["aria-label"]],
  err: [err.querySelector(".wb-blk-pl-drop").attrs.class, err.querySelector("small").textContent, err.querySelector("small").attrs.role, err.querySelector("input").attrs["aria-invalid"],
    err.querySelector("input").attrs["aria-describedby"] === err.querySelector("small").attrs.id],
  bare: [bare.querySelectorAll("label").length, bare.querySelector("input").attrs["aria-label"]] }));
"""


@needs_node
def test_the_drop_zone_idle_over_chosen_refused(tmp_path):
    o = run_node(tmp_path, DROP)
    assert o["idle"] == ["d1", "Drop a file here or click to choose", "wb-blk-pl-drop", "wb-icon wb-icon-upload wb-i18 wb-blk-pl-drop-ic"]
    assert o["over"] == ["Drop to add", "wb-blk-pl-drop is-over"]
    assert o["dropped"] == ["Drop a file here or click to choose", "wb-blk-pl-drop"] and o["got"] == [1], "a one-file zone hands one file"
    assert o["chosen"] == ["wb-blk-pl-drop is-chosen", "pricing-notes.docx86 KB", "-1", "Remove pricing-notes.docx"] and o["removed"] == ["pricing-notes.docx"]
    assert o["err"] == ["wb-blk-pl-drop is-refused", "This file is larger than 26.2 MB.", "alert", "true", True]
    assert o["bare"] == [1, "File"], "a zone with no label names its input File"


# --- the source panel ----------------------------------------------------------------------------------------------------------

SOURCE = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { sourceView, summaryLine } from "@JS@/blocks/place-source.js";
const calls = [];
const base = { state: "ready", id: "brand-guide", status: "ok", type: "file", versionsCount: 4, updated: "28 Nov", description: "The brand guide: logo, colours and voice.",
  canWrite: true, canOpen: true, origin: "docs/brand/guide.pdf", newest: { name: "guide.pdf", fileType: "pdf", size: "2.1 MB", date: "28 Nov 2026 10:00", warnings: "none" },
  versions: [{ label: "v4 · guide.pdf · 28 Nov 10:00", name: "v4 guide.pdf" }, { label: "v3 · guide.pdf · 21 Nov 09:30", name: "v3 guide.pdf" },
    { label: "v2 · guide.pdf · 14 Nov 16:45", name: "v2 guide.pdf", gone: true }, { label: "v1 · guide.pdf · 7 Nov 11:20", name: "v1 guide.pdf" }],
  leave: ["a"], never: ["b"], command: { label: "Check for updates", text: "openhora source refresh brand-guide --project northwind-site" } };
const h = { onOpen: () => calls.push("open"), onRemove: () => calls.push("remove"), onSaveDescription: (t) => calls.push(`save ${t}`), onCheck: () => calls.push("check"),
  onOpenVersion: (n) => calls.push(n), onKeep: () => calls.push("keep") };
const box = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); return b; };
const v = sourceView(base, h, "s1");
const b = box(v);
const acts = b.querySelector(".wb-blk-pl-acts").children.map((x) => [x.textContent, x.children[0].attrs.class]);
const vers = b.querySelectorAll(".wb-blk-pl-ver").map((r) => [r.hidden, r.textContent]);
const showAll = b.querySelectorAll("button").find((x) => x.textContent === "Show all 4");
showAll.click();
const versAfter = b.querySelectorAll(".wb-blk-pl-ver").map((r) => r.hidden);
byName(b, "Download v4 guide.pdf").click();
const desc = b.querySelector(".wb-blk-pl-desc"), editor = b.querySelector(".wb-blk-pl-edit");
const editBefore = [desc.hidden, editor.hidden];
byName(b, "Edit description").click();
const editOpen = [desc.hidden, editor.hidden, editor.querySelector("label").textContent, editor.querySelector(".wb-blk-pl-help").textContent];
editor.querySelector("textarea").value = "New text.";
editor.querySelectorAll("button")[0].click();
editor.querySelectorAll("button")[1].click();
const upload = b.querySelector(".wb-blk-pl-upload");
const upBefore = upload.hidden;
b.querySelector(".wb-blk-pl-acts").children[1].click();
const upOpen = [upload.hidden, upload.textContent.includes("The earlier versions stay. Agents read the newest one."),
  upload.querySelectorAll("button").map((x) => [x.textContent, "disabled" in x.attrs])];
b.querySelector(".wb-blk-pl-remove").click();
b.querySelector(".wb-blk-pl-acts").children[0].click();
const notion = box(sourceView({ ...base, id: "launch-plan", type: "notion", lastChecked: "10:42" }, h));
notion.querySelector(".wb-blk-pl-acts").children[1].click();
const withheld = box(sourceView({ ...base, canWrite: false, changed: 5 }, h));
const changed = box(sourceView({ ...base, changed: 5, openRefused: "The file of version 4 is not the one that was kept.", stale: true, staleLine: "refresh it (source-refresh) or start the task yourself" }, h));
changed.querySelector(".wb-blk-note").querySelector("button").click();
const empty = box(sourceView({ ...base, type: "notion", versionsCount: 0, canOpen: false, versions: [], newest: null, lastChecked: null }, h));
const typed = box(sourceView({ ...base, upload: { open: true, file: { name: "team-roster.csv", size: "· 12 KB" }, warning: "Version 5 will be a CSV file; version 4 is a PDF. Agents will read the CSV from now on." } }, h));
const refusedUp = box(sourceView({ ...base, upload: { open: true, file: { name: "brand-guide-keys.txt", size: "· 3 KB", refused: true }, error: "The file holds a credential shape (an API key on line 12), so no version was kept." } }, h));
console.log(JSON.stringify({ title: v.title, name: v.name, sections: b.children.map((s) => s.attrs["aria-label"]), line: b.querySelector(".wb-blk-pl-sumline").textContent,
  summary: [summaryLine({ type: "notion", versionsCount: 0 }), summaryLine({ type: "drive", versionsCount: 1, updated: "20 Nov" })],
  acts, vers, versAfter, editBefore, editOpen, upBefore, upOpen, calls,
  details: byName(b, "Details").textContent,
  removeLine: byName(b, "Remove from Archive").textContent,
  notion: [notion.querySelector(".wb-blk-pl-acts").children.map((x) => x.textContent), notion.querySelector(".wb-blk-pl-sum").textContent.includes("Last checked 10:42")],
  withheld: [withheld.querySelector(".wb-blk-pl-acts").children.map((x) => x.textContent), byName(withheld, "Edit description"),
    withheld.querySelector(".wb-blk-pl-remove"), withheld.querySelector(".wb-blk-note"), withheld.children.map((s) => s.attrs["aria-label"])],
  changed: [changed.querySelector(".wb-blk-note").textContent, changed.querySelector(".wb-blk-pl-openerr").textContent, changed.querySelector(".wb-blk-pl-openerr").attrs.role,
    changed.querySelector(".wb-blk-pl-stale").textContent, changed.querySelectorAll(".pui-badge").map((x) => x.textContent).slice(0, 2)],
  empty: [empty.querySelector(".wb-blk-pl-acts").children.map((x) => x.textContent), empty.querySelector(".wb-blk-pl-sum").textContent.includes("Not checked yet."),
    byName(empty, "Versions").textContent, empty.querySelector(".wb-blk-pl-sumline").textContent],
  typed: [typed.querySelector(".wb-blk-pl-upload .wb-blk-note").attrs.class, typed.querySelectorAll(".wb-blk-pl-upload button").map((x) => [x.textContent, "disabled" in x.attrs])],
  refusedUp: [refusedUp.querySelector(".wb-blk-pl-drop").attrs.class, refusedUp.querySelector(".wb-blk-pl-upload .wb-blk-pl-error").textContent,
    "disabled" in refusedUp.querySelectorAll(".wb-blk-pl-upload button").find((x) => x.textContent === "Upload").attrs],
}));
"""


@needs_node
def test_the_source_panel_summary_actions_versions_and_writes(tmp_path):
    o = run_node(tmp_path, SOURCE)
    assert o["title"] == "brand-guide" and o["name"] == "Source brand-guide"
    assert o["sections"] == ["Summary", "Details", "Versions", "What leaves the platform", "Commands", "Remove from Archive"]
    assert o["line"] == "okfile · 4 versions · updated 28 Nov"
    assert o["summary"] == ["notion · no versions yet", "drive · 1 version · updated 20 Nov"]
    assert o["acts"] == [["Download", None], ["Upload new version", "wb-icon wb-icon-upload wb-i16"]]
    assert o["vers"] == [[False, "v4 · guide.pdf · 28 Nov 10:00Download"], [False, "v3 · guide.pdf · 21 Nov 09:30Download"], [False, "v2 · guide.pdf · 14 Nov 16:45file no longer kept"],
                         [True, "v1 · guide.pdf · 7 Nov 11:20Download"]]
    assert o["versAfter"] == [False] * 4
    assert o["editBefore"] == [False, True]
    assert o["editOpen"] == [True, False, "Description", "Agents read this to decide when to open it. An empty text clears it."]
    assert o["upBefore"] is True
    assert o["upOpen"] == [False, True, [["Upload", True], ["Cancel", False]]]
    assert o["calls"] == ["v4 guide.pdf", "save New text.", "remove", "open", "check", "keep"]
    assert o["details"] == "DetailsTypefileOrigindocs/brand/guide.pdfNewest versionNameguide.pdfFile typepdfSize2.1 MBDate28 Nov 2026 10:00Warningsnone"
    assert o["removeLine"] == "Remove from ArchiveAgents stop reading it. Its files stay, and you can bring it back from Removed in the Archive."
    assert o["notion"] == [["Download", "Check for updates"], True]
    assert o["withheld"] == [["Download"], None, None, None, ["Summary", "Details", "Versions", "What leaves the platform", "Commands"]]
    assert o["changed"] == ["The file changed outside openhora.Keep as version 5", "The file of version 4 is not the one that was kept.", "alert",
                            "refresh it (source-refresh) or start the task yourself", ["ok", "stale"]]
    assert o["empty"] == [["Check for updates"], True, "VersionsNo versions yet.", "oknotion · no versions yet"]
    assert o["typed"] == ["wb-blk-note pui-soft pui-warn", [["", False], ["Upload", False], ["Cancel", False]]], "the chosen file's Remove, then Upload enabled"
    assert o["refusedUp"] == ["wb-blk-pl-drop is-chosen is-refused", "The file holds a credential shape (an API key on line 12), so no version was kept.", True]


# --- the room board ------------------------------------------------------------------------------------------------------------

BOARD = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { boardView } from "@JS@/blocks/place-board.js";
const opened = [];
const model = { state: "ready", room: "Engineering",
  waiting: [{ id: "t1", title: "Review the pricing page plan", agent: "Ada", state: "waiting for you", extra: "waits for you: review" }],
  todo: [{ id: "t2", title: "Check the links of the pricing page", agent: "Ada", state: "ready", held: { reason: "slots full", command: "openhora tasks --held --project northwind-site" } },
    { id: "t3", title: "Write the plan cards", agent: "Ada", state: "planned" }],
  doing: [{ id: "t4", title: "Build the pricing table", agent: "Ada", state: "running" }],
  done: [{ id: "t5", title: "Set up the page skeleton", agent: "Ada", state: "done" }] };
const v = boardView(model, { onOpenTask: (id) => opened.push(id) });
const b = v.body[0];
const rows = b.querySelectorAll(".wb-blk-pl-task");
rows.forEach((r) => r.click());
rows[0].focus();
const press = (k) => b.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {} }));
press("ArrowDown"); const down = document.activeElement === rows[1];
press("End"); const end = document.activeElement === rows[4];
press("ArrowUp"); const up = document.activeElement === rows[3];
const sections = b.children.map((s) => [s.attrs["aria-label"], s.querySelector(".pui-badge").textContent, (s.querySelector(".wb-blk-pl-note") || { textContent: null }).textContent]);
const empty = boardView({ state: "ready", room: "Design" }, {});
const reception = boardView({ state: "ready", room: "Reception", todo: [{ id: "r1", title: "Plan the Harbor app release", agent: null, state: "requested" }] }, {});
const r = reception.body[0];
const err = boardView({ state: "error", room: "Engineering" }, {});
console.log(JSON.stringify({ name: v.name, title: v.title, sections, opened, down, end, up,
  rows: rows.map((x) => [x.attrs["aria-label"], x.attrs.class, x.querySelector(".wb-blk-pl-sw").attrs.class, x.querySelector(".wb-blk-avatar").attrs["aria-label"],
    x.querySelector(".wb-blk-avatar-mark").attrs.class]),
  meta: rows[0].querySelector(".wb-blk-pl-task-m").textContent, held: [rows[1].querySelector(".wb-blk-pl-held").textContent, rows[1].querySelector(".wb-blk-pl-held .wb-icon").attrs.class,
    b.querySelector(".wb-blk-pl-cmd button").attrs["aria-label"], b.querySelector(".wb-blk-pl-cmd code").textContent],
  empty: [empty.name, empty.body[0].textContent, empty.body[0].attrs.role], reception: [r.children.map((s) => s.attrs["aria-label"]), r.querySelector(".wb-blk-pl-task").attrs["aria-label"],
    r.querySelector(".wb-blk-pl-task-m").textContent], err: err.body[0].textContent }));
"""


@needs_node
def test_the_room_board_columns_rows_held_and_keys(tmp_path):
    o = run_node(tmp_path, BOARD)
    assert o["title"] == "Engineering" and o["name"] == "Engineering board"
    assert o["sections"] == [["Waiting for you", "1", None], ["To do", "2", None], ["In progress", "2", "The waiting task above is in progress too."],
                             ["Done", "1", "Today only, by the runtime's clock."]]
    assert o["opened"] == ["t1", "t2", "t3", "t4", "t5"]
    assert o["down"] and o["end"] and o["up"], "the arrow keys move through the rows"
    assert o["rows"][0] == ["Review the pricing page plan, Ada, waiting for you", "wb-blk-pl-task is-waiting", "wb-blk-t-small wb-blk-pl-sw is-waiting", "Ada, waiting for you",
                            "wb-blk-avatar-mark is-waiting"]
    assert [r[2].split()[-1] for r in o["rows"]] == ["is-waiting", "is-held", "is-idle", "is-working", "is-idle"]
    assert o["meta"] == "Adawaiting for youwaits for you: review"
    assert o["held"] == ["held: slots full", "wb-icon wb-icon-pin wb-i12", "Copy: the held task", "openhora tasks --held --project northwind-site"]
    assert o["empty"] == ["Design board, empty", "No task in this room yet.", "status"]
    assert o["reception"] == [["To do"], "Plan the Harbor app release, no agent, requested", "no agentrequested"]
    assert o["err"] == "This could not be read.Try again"


# --- the long forms ------------------------------------------------------------------------------------------------------------

FORMS = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { instructionsView, heldFilesView, routinesView, videosView, LAN_LINE } from "@JS@/blocks/place-forms.js";
const calls = [];
const box = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); return b; };
const ins = box(instructionsView({ state: "ready", text: "Write in plain English." }, { onSave: (t) => calls.push(`save ${t}`) }, "i1"));
const area = ins.querySelector("textarea");
const count0 = ins.querySelector(".wb-blk-pl-count").textContent;
area.value = "Short."; area.listeners.input.forEach((fn) => fn({}));
ins.querySelector("button").click();
const insErr = box(instructionsView({ state: "ready", text: "x", refused: "The file changed since you opened it. Save will be refused until you reload it; your text stays in the field." }, {}, "i2"));
const held = box(heldFilesView({ state: "ready", files: [{ id: "h1", name: "price-list.pdf", what: "(pdf, 3.5 KB)", line: "From telegram." }], decisions: ["photo.jpg: discarded"] },
  { onDiscard: (id) => calls.push(`discard ${id}`), onAdd: (id) => calls.push(`add ${id}`) }));
held.querySelectorAll("button").forEach((x) => x.click());
const heldEmpty = box(heldFilesView({ state: "ready", files: [], decisions: [] }, {}));
const routines = [{ name: "weekly-digest", flow: "digest", schedule: "every Monday at 08:00", state: "active", lastFire: "2026-11-23 08:00: done" },
  { name: "daily-links", flow: "check-links", schedule: "every day at 08:00", state: "draft: not approved", lastFire: "not fired yet", draft: true },
  { name: "monthly", flow: "report", schedule: "every month", state: "paused", lastFire: "x", paused: true }];
const preview = { name: "daily-links", schedule: "every day at 08:00", flow: "check-links", model: "example-model-b", covers: [["Schedule", "every day at 08:00"]], warning: "w" };
const rh = { onCancel: (n) => calls.push(`cancel ${n}`), onPause: (n) => calls.push(`pause ${n}`), onApprove: (n) => calls.push(`approve ${n}`) };
const rt = box(routinesView({ state: "ready", routines, canWrite: true, preview }, rh));
const rows = rt.querySelectorAll(".wb-blk-pl-filerow").map((r) => r.querySelectorAll("button").map((x) => x.textContent));
rt.querySelectorAll(".wb-blk-pl-filerow")[0].querySelectorAll("button").forEach((x) => x.click());
const group = rt.querySelector(".wb-blk-pl-preview");
group.querySelectorAll("button").find((x) => x.textContent === "Approve this content").click();
const rw = box(routinesView({ state: "ready", routines, canWrite: false, preview }, rh));
const rEmpty = box(routinesView({ state: "ready", routines: [], canWrite: true }, rh));
const videos = { state: "ready", posts: ["docs/marketing/content/launch-post.md"], videos: [
  { title: "Recording rec00412 · 2026-11-28 · 84.2 MB", state: "Waiting for you: check the captions.", waiting: true, actions: ["Check the captions"] },
  { title: "Recording rec00398 · 2026-11-21 · 61.0 MB", state: "Delivered.", actions: ["Watch the video", "Download"] }] };
const vd = box(videosView(videos, {}, "v1"));
const lan = box(videosView({ ...videos, lan: true }, {}, "v2"));
console.log(JSON.stringify({
  ins: [count0, ins.querySelector(".wb-blk-pl-count").textContent, ins.querySelector("label").textContent, ins.querySelector(".wb-blk-pl-note").textContent],
  insErr: [insErr.querySelector(".wb-blk-pl-error").textContent, insErr.querySelector("textarea").attrs["aria-invalid"]],
  held: [byName(held, "Files waiting for your answer") !== null, held.querySelector(".wb-blk-pl-file-name").textContent, held.querySelectorAll("button").map((x) => x.textContent),
    byName(held, "Latest decisions").querySelector(".wb-blk-pl-note").textContent],
  heldEmpty: heldEmpty.textContent, rows, rowsWithheld: rw.querySelectorAll(".wb-blk-pl-filerow").map((r) => r.querySelectorAll("button").map((x) => x.textContent)),
  previewWithheld: rw.querySelector(".wb-blk-pl-preview"), newWithheld: rw.querySelector("details"),
  preview: [group.attrs.role, group.attrs["aria-label"], group.querySelector(".wb-blk-pl-sub").textContent, group.querySelectorAll("button").map((x) => [x.textContent, x.attrs.class])],
  rEmpty: [rEmpty.querySelector(".wb-blk-pl-empty").textContent, rEmpty.querySelector("summary").textContent],
  videos: [vd.querySelectorAll(".wb-blk-pl-label").map((l) => l.textContent), vd.querySelectorAll("option").map((x) => x.textContent), vd.querySelectorAll("button").map((x) => x.textContent),
    vd.querySelector(".wb-blk-pl-sw").textContent],
  lan: [lan.querySelectorAll(".wb-blk-pl-lan").map((p) => p.textContent === LAN_LINE).length, lan.querySelector(".wb-blk-pl-drop"), lan.querySelectorAll("button").map((x) => x.textContent)],
  calls,
}));
"""


HINTS = r"""
import "@FAKE@";
import { sourceView } from "@JS@/blocks/place-source.js";
import { newSourceView } from "@JS@/blocks/place-new-source.js";
import { videosView } from "@JS@/blocks/place-forms.js";
const hint = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); const z = b.querySelector(".wb-blk-pl-drop"); return z ? z.textContent : "none"; };
console.log(JSON.stringify({
  recording: hint(videosView({ state: "ready", posts: [], videos: [] }, {})),
  version: hint(sourceView({ state: "ready", id: "a", type: "file", canWrite: true, upload: { open: true, file: null } }, {})),
  one: hint(newSourceView({ place: "computer", files: [{ name: "a.pdf", size: "1.0 KB", short: "a" }] }, {})),
  many: hint(newSourceView({ place: "computer", files: [] }, {})),
}));
"""


@needs_node
def test_the_drawn_hints_say_the_runtimes_two_limits_rounded_down(tmp_path):
    media, phrases, sources = st.load("media"), st.load("phrases"), st.load("sources")
    out = run_node(tmp_path, HINTS)
    assert f"up to {phrases.size(media.MEDIA_MAX_BYTES, limit=True)}" in out["recording"], out
    for where in ("version", "one", "many"):
        assert f"up to {phrases.size(sources.ORIGINAL_CAP, limit=True)}" in out[where], (where, out)


@needs_node
def test_the_long_forms_words_and_the_brakes(tmp_path):
    o = run_node(tmp_path, FORMS)
    assert o["ins"] == ["23 of 4000 characters", "6 of 4000 characters", "Standing instructions of the project",
                        "Every model run of this project receives this text. It never replaces a skill's stop rules, a confirmation gate or an approval."]
    assert o["insErr"] == ["The file changed since you opened it. Save will be refused until you reload it; your text stays in the field.", "true"]
    assert o["held"] == [True, "price-list.pdf (pdf, 3.5 KB)", ["Discard", "Add as a source"], "What was decided about held files, newest first."]
    assert o["heldEmpty"] == "No file is held. A file sent from a messaging app waits here until you add it as a source or discard it."
    assert o["rows"] == [["Cancel", "Pause"], ["Cancel", "Review and approve"], ["Cancel", "Resume"]]
    assert o["rowsWithheld"] == [["Cancel", "Pause"], ["Cancel"], ["Cancel"]], "Pause and Cancel are brakes and are never withheld"
    assert o["previewWithheld"] is None and o["newWithheld"] is None
    assert o["preview"] == ["group", "Approve daily-links", "What the approval covers",
                            [["Close", "pui-btn pui-outline pui-surface"], ["Give this routine's consent", "pui-btn pui-outline pui-surface"], ["Approve this content", "pui-btn pui-solid pui-theme"]]]
    assert o["rEmpty"] == ["No routine yet. A routine starts a flow on a schedule, after you approve its exact content.", "New routine"]
    assert o["videos"] == [["Recording", "Post"], ["docs/marketing/content/launch-post.md", "Choose a post"], ["Upload and start", "Check the captions", "Watch the video", "Download"],
                           "Waiting for you: check the captions."]
    assert o["lan"] == [2, None, ["Check the captions"]]
    assert o["calls"] == ["save Short.", "discard h1", "add h1", "cancel weekly-digest", "pause weekly-digest", "approve daily-links"]


# --- the reminders -------------------------------------------------------------------------------------------------------------

REMINDERS = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { remindersView, reminderFormView } from "@JS@/blocks/place-reminders.js";
const calls = [];
const model = { state: "ready", canWrite: true, about: [["Clock", "09:41"], ["Zone", "Europe/Lisbon"]],
  waiting: [{ id: 7, when: "Today 10:15 · Europe/Lisbon", text: "Send the pricing review to Dana.", meta: "#7 · open · for owner on Telegram · made by You" },
    { id: 8, when: "Tomorrow 09:00 · Europe/Lisbon", text: "Check the Harbor app build.", meta: "#8 · open · for owner on WhatsApp · made by", maker: { name: "Ada", state: "working", href: "#a/ada" } }],
  notSent: [{ id: 6, text: "#6 · Call the printer", meta: "cancelled by You 3 min ago", error: "Too late to restore: its time is less than a minute away." }] };
const h = { onNew: () => calls.push("new"), onForget: (id) => calls.push(`forget ${id}`), onRestore: (id) => calls.push(`restore ${id}`), onTab: (t) => calls.push(`tab ${t}`) };
const v = remindersView(model, h);
const b = document.createElement("div"); b.append(...v.body);
const tabs = v.under.querySelectorAll("[role=\"tab\"]");
const panels = b.querySelectorAll("[role=\"tabpanel\"]");
const state = () => [tabs.map((t) => [t.attrs["aria-selected"], t.attrs.tabindex]), panels.map((p) => p.hidden)];
const first = state();
tabs[0].focus();
tabs[0].listeners.keydown.forEach((fn) => fn({ key: "ArrowRight", preventDefault() {} }));
const arrowed = [state(), document.activeElement === tabs[1]];
tabs[0].click();
b.querySelectorAll("button").filter((x) => x.textContent === "Forget").forEach((x) => x.click());
byName(b, "Not sent").querySelector("button").click();
v.actions[0].click();
const about = b.querySelector(".wb-blk-pl-about-btn");
about.click();
const withheld = remindersView({ ...model, canWrite: false }, h);
const w = document.createElement("div"); w.append(...withheld.body);
const empty = remindersView({ ...model, waiting: [] }, h);
const e = document.createElement("div"); e.append(...empty.body);
const unset = remindersView({ ...model, canSet: false, waiting: [], setLine: "New reminders cannot be set here yet." }, h);
const u = document.createElement("div"); u.append(...unset.body);
const sets = [];
const f = reminderFormView({ recipients: ["owner, Telegram", "owner, WhatsApp"] }, { onSet: (x) => sets.push(x), onBack: () => calls.push("back") }, "r1");
const fb = document.createElement("div"); fb.append(...f.body);
const set = fb.querySelectorAll("button").find((x) => x.textContent === "Set reminder");
const disabled0 = "aria-disabled" in set.attrs;
const [time] = fb.querySelectorAll("input"); const text = fb.querySelector("textarea"); const sel = fb.querySelector("select");
sel.value = "owner, Telegram";
time.value = "in 30m"; time.listeners.input.forEach((fn) => fn({}));
const disabled1 = "aria-disabled" in set.attrs;
text.value = "Send the pricing review to Dana."; text.listeners.input.forEach((fn) => fn({}));
const ready = ["aria-disabled" in set.attrs, fb.querySelector(".wb-blk-pl-count").textContent];
time.listeners.keydown.forEach((fn) => fn({ key: "Enter", preventDefault() {} }));
fb.querySelector(".wb-blk-pl-back").click();
const refused = reminderFormView({ time: "in 30m", text: "Send the pricing review to Dana.", recipient: "owner, Telegram", recipients: ["owner, Telegram"],
  error: "The chat of owner on Telegram already has 30 reminders for today." }, {}, "r2");
const rb = document.createElement("div"); rb.append(...refused.body);
const chosenFirst = (m) => { const n = document.createElement("div"); n.append(...reminderFormView(m, {}, "r3").body); const o = n.querySelectorAll("option"); const x = o.find((y) => y.attrs.selected !== undefined) || o[0]; return [o.length, x.textContent]; };
const alone = chosenFirst({ recipient: "", recipients: ["owner, Telegram"] });
const quiet = document.createElement("div"); quiet.append(...reminderFormView({ recipients: ["owner, Telegram"], error: "No.", quiet: true }, {}, "r4").body);
console.log(JSON.stringify({ alone, quiet: [quiet.querySelector(".wb-blk-pl-err").textContent, quiet.querySelector(".wb-blk-pl-err").attrs.role || null], head: v.actions.map((x) => x.textContent), tablist: [v.under.attrs.role, v.under.attrs["aria-label"], tabs.map((t) => t.textContent)],
  first, arrowed, rows: byName(b, "Waiting").querySelectorAll(".wb-blk-pl-filerow").map((r) => r.textContent),
  note: byName(b, "Waiting").querySelector(".wb-blk-pl-note").textContent,
  maker: [b.querySelector(".wb-blk-pl-av").attrs["aria-label"], b.querySelector(".wb-blk-name-link").attrs.href],
  restoreErr: [b.querySelector(".wb-blk-pl-err").textContent, b.querySelector(".wb-blk-pl-err").attrs.role],
  about: [about.attrs["aria-expanded"], b.querySelector(".wb-blk-pl-about-body").textContent],
  withheld: [withheld.actions.length, w.querySelectorAll("button").map((x) => x.textContent)],
  empty: e.querySelector(".wb-blk-pl-empty").textContent,
  form: [f.name, f.actions || null, fb.querySelectorAll("label").map((l) => l.textContent), fb.querySelectorAll(".wb-blk-pl-help").map((x) => x.textContent), disabled0, disabled1, ready],
  refused: [rb.querySelector(".wb-blk-pl-err").textContent, rb.querySelector(".wb-blk-pl-err").attrs.role, "aria-invalid" in rb.querySelector("textarea").attrs, rb.querySelector(".wb-blk-pl-count").textContent,
    "aria-disabled" in rb.querySelectorAll("button").find((x) => x.textContent === "Set reminder").attrs],
  unset: [unset.actions.length, u.querySelector(".wb-blk-pl-empty").textContent, u.textContent.includes("New reminders cannot be set here yet."),
    u.querySelectorAll("button").filter((x) => x.textContent === "Restore").length],
  sets, calls }));
"""


@needs_node
def test_the_reminders_tabs_rows_about_and_the_form(tmp_path):
    o = run_node(tmp_path, REMINDERS)
    assert o["head"] == ["New reminder"]
    assert o["tablist"] == ["tablist", "Reminders", ["Waiting2", "Not sent1"]]
    assert o["first"] == [[["true", "0"], ["false", "-1"]], [False, True]]
    assert o["arrowed"] == [[[["false", "-1"], ["true", "0"]], [True, False]], True], "the arrow keys move between the tabs"
    assert o["rows"] == ["Today 10:15 · Europe/LisbonSend the pricing review to Dana.#7 · open · for owner on Telegram · made by YouForget",
                         "Tomorrow 09:00 · Europe/LisbonCheck the Harbor app build.#8 · open · for owner on WhatsApp · made by AdaForget"]
    assert o["note"] == "Soonest first."
    assert o["maker"] == ["Ada, working", "#a/ada"]
    assert o["restoreErr"] == ["Too late to restore: its time is less than a minute away.", "alert"]
    assert o["about"] == ["true", "Clock and limitsClock09:41ZoneEurope/LisbonA reminder is a notice sent only to the private chat of the listed sender it is for. It does nothing in the world."]
    assert o["withheld"] == [0, ["About reminders"]], "without the write permission: no New reminder, no Forget and no Restore"
    assert o["empty"] == "No reminder yet. Set one with New reminder.New reminder"
    assert o["form"] == ["Reminders, new reminder", None, ["Time", "Text", "Recipient"],
                         ['Type "14:30", "2027-01-31 09:00" or "in 2h". A time that has passed today means tomorrow.', "The people this project may send a reminder to. It goes to their private chat."], True, True, [False, "32 / 300"]]
    assert o["refused"] == ["The chat of owner on Telegram already has 30 reminders for today.", "alert", False, "32 / 300", False]
    assert o["alone"] == [2, "Choose a person"], "nobody chosen: the one person is not taken for a choice"
    assert o["quiet"] == ["No.", None], "a refusal drawn again is not told again"
    assert o["unset"] == [0, "No reminder yet.", True, 1], "no way to set one: no New reminder, the line says so, Restore stays"
    assert o["sets"] == [{"time": "in 30m", "text": "Send the pricing review to Dana.", "recipient": "owner, Telegram"}]
    assert o["calls"] == ["tab notSent", "tab waiting", "forget 7", "forget 8", "restore 6", "new", "back"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-18/")]

GALLERY = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-18"]);
const section = main.querySelector("#ub-18");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.children[1].textContent, wrap: cell.children[0].attrs.class,
    panels: cell.querySelectorAll(".wb-blk-pl").length, focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent),
    text: cell.children[0].textContent,
  }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_board_state_dark_and_light(tmp_path):
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-18 · Place panels"
    dark, light = o["cells"]["wb-gal-dark"], o["cells"]["wb-gal-light"]
    assert [c["state"] for c in dark] == STATES and [c["state"] for c in light] == STATES and len(STATES) == 95
    assert [c["caption"] for c in dark] == [c["caption"] for c in light]
    by = {c["state"]: c for c in dark}
    for c in dark:
        assert c["caption"] and c["wrap"] == "wb-blk", c["state"]
        assert c["panels"] >= 1 or c["state"].startswith("ub-18/drop-"), c["state"]
    assert by["ub-18/focus-close"]["focus"] == ["Close"]
    assert by["ub-18/channel-long-focus"]["focus"] == ["Open the control room's Connections tab"]
    assert by["ub-18/board-focus"]["focus"] == ["Approve the launch post, Bruno, waiting for you"]
    assert by["ub-18/reminders-focus-forget"]["focus"] == ["Forget"]
    assert by["ub-18/archive-no-new-source"]["focus"] == ["pricing-notes, mail, ok, stale, 27 Nov"]
    assert "Approve this content" in by["ub-18/routines-default"]["text"] and "Approve this exact content" not in by["ub-18/routines-default"]["text"]
    assert "Source added: launch-plan." in by["ub-18/archive-added"]["text"]
    assert "Panel size, half" not in by["ub-18/phone-sheet"]["text"]
    assert "Copied" in by["ub-18/channel-stopped"]["text"]


def test_the_gallery_section_is_fictional_and_names_no_address():
    text = (INTERFACE / "demo" / "gallery-place_panels.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|so|example|test)\b", text)):
        assert domain in {"northwind.example", "code.example", "prices.example"}, domain
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-place_panels.js") == 1 and gallery.count("draw: ub18 }") == 1


# --- the focus and the search after a review --------------------------------------------------------------------------------------

AFTER_REVIEW = r"""
import "@FAKE@";
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
const byText = (root, text) => [...root.walk()].find((n) => n.tagName === "BUTTON" && n.textContent === text) || null;
import { archiveView } from "@JS@/blocks/place-archive.js";
import { sourceView } from "@JS@/blocks/place-source.js";
const box = (v) => { const b = document.createElement("div"); b.append(...v.body.filter(Boolean)); return b; };
const out = {};
// the Archive: the model's own query is applied without a call; the arrows skip the rows the search hid; Clear search gives the focus to the field
const searched = [];
const sources = [{ id: "pricing-a", type: "file", status: "ok", date: "1 Nov" }, { id: "brand", type: "file", status: "ok", date: "1 Nov" },
  { id: "pricing-b", type: "file", status: "ok", date: "1 Nov" }];
const a = box(archiveView({ state: "ready", sources, query: "pricing" }, { onSearch: (q) => searched.push(q) }));
out.builtCalls = searched.length;
const rows = a.querySelectorAll(".wb-blk-pl-row");
const list = a.querySelector(".wb-blk-pl-list");
const key = (k) => list.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {} }));
rows[0].focus(); key("ArrowDown");
out.down = document.activeElement.attrs.title;
key("ArrowUp");
out.up = document.activeElement.attrs.title;
key("End");
out.end = document.activeElement.attrs.title;
const input = a.querySelector("input");
input.value = "nothing"; input.listeners.input.forEach((fn) => fn({}));
byText(a, "Clear search").click();
out.clear = { focus: document.activeElement === input, calls: searched };
// the source: each control that hides itself gives the focus on
const VERSIONS = [1, 2, 3, 4, 5].map((n) => ({ label: `v${n}`, name: `v${n} guide.pdf` }));
const s = box(sourceView({ state: "ready", id: "brand-guide", status: "ok", type: "file", canWrite: true, canOpen: true, description: "Logo.", versions: VERSIONS }, {}, "t1"));
byName(s, "Edit description").click();
out.pencil = document.activeElement === s.querySelector("textarea");
byText(s.querySelector(".wb-blk-pl-edit"), "Cancel").click();
out.editCancel = document.activeElement === byName(s, "Edit description");
byText(s, "Upload new version").click();
byText(s.querySelector(".wb-blk-pl-upload"), "Cancel").click();
out.uploadCancel = document.activeElement === byText(s, "Upload new version");
byText(s, "Show all 5").click();
out.showAll = document.activeElement.attrs["aria-label"];
const gone = box(sourceView({ state: "ready", id: "brand-guide", status: "ok", type: "file", versions: VERSIONS.map((v) => ({ ...v, gone: true })) }, {}, "t2"));
byText(gone, "Show all 5").click();
const row = document.activeElement;
out.showAllRow = [row.tagName, row.attrs.tabindex, row.textContent];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_archive_search_and_the_focus_of_the_controls_that_hide_themselves(tmp_path):
    o = run_node(tmp_path, AFTER_REVIEW)
    assert o["builtCalls"] == 0, "the view is built with the model's query and does not report it back"
    assert (o["down"], o["up"], o["end"]) == ("pricing-b", "pricing-a", "pricing-b"), "the arrows skip the row the search hid"
    assert o["clear"] == {"focus": True, "calls": ["nothing", ""]}
    assert o["pencil"] and o["editCancel"] and o["uploadCancel"]
    versions_shown = 3
    assert o["showAll"] == f"Download v{versions_shown + 1} guide.pdf", "Show all gives the focus to the first version it showed"
    assert o["showAllRow"] == ["LI", "-1", f"v{versions_shown + 1}file no longer kept"]


def test_no_other_blocks_held_rule_borders_the_place_panels_mark():
    css = strip_comments(CSS.read_text(encoding="utf-8"))
    for selectors, body in re.findall(r"(?m)^([^{}\n]+) \{ ([^}]*) \}$", css):
        if "border" not in body:
            continue
        for selector in re.split(r",\s*(?![^()]*\))", selectors):
            if selector.strip().endswith(".wb-blk-avatar-mark.is-held"):
                scope = selector.strip()[: -len(".wb-blk-avatar-mark.is-held")].strip()
                assert scope and "pl-" not in scope, f"{selector!r} borders every held mark, the 6 px one of the place panels too"


PANEL_FOCUS = r"""
import "@FAKE@";
import { createPlacePanel } from "@JS@/blocks/place-panel.js";
const panel = createPlacePanel({ onClose() {}, onBack() {} });
const label = () => document.activeElement.attrs["aria-label"] || document.activeElement.textContent;
panel.set({ title: "Engineering board", name: "Engineering board", body: [] });
panel.focus();
const plain = label();
panel.set({ title: "brand-guide", name: "Source brand-guide", back: "Archive", body: [] });
panel.focus();
console.log(JSON.stringify({ plain, back: label() }));
"""


@needs_node
def test_the_panel_takes_the_focus_on_back_or_close(tmp_path):
    o = run_node(tmp_path, PANEL_FOCUS)
    assert o == {"plain": "Close", "back": "Back to Archive"}, "focus() moves the focus into the panel: its Back to <opener>, else Close (R4-5)"


BOARD_SLIPS = r"""
import "@FAKE@";
import { stateLook } from "@JS@/blocks/place-board.js";
import { SOURCE_ICONS } from "@JS@/blocks/place-archive.js";
import { instructionsView } from "@JS@/blocks/place-forms.js";
import { remindersView } from "@JS@/blocks/place-reminders.js";
import { REMINDERS } from "@DEMO@/screen-reminders_panel.js";
const ins = instructionsView({ state: "ready", text: "Plain English." }, {});
const save = ins.body.flatMap((n) => [n, ...n.walk()]).find((n) => n.tagName === "BUTTON" && n.textContent === "Save");
const rem = remindersView(REMINDERS, {});
const panels = [...new Set(rem.body.filter(Boolean).flatMap((n) => [n, ...n.walk()]))].filter((n) => n.attrs && n.attrs.role === "tabpanel");
console.log(JSON.stringify({
  working: stateLook("working", false), running: stateLook("running", false), idle: stateLook("planned", false),
  notion: SOURCE_ICONS.notion, saveRow: save.parent.attrs.class,
  panels: panels.map((p) => [p.attrs["aria-label"], p.querySelectorAll("h3").length]),
}));
"""


@needs_node
def test_the_views_draw_what_their_boards_draw(tmp_path):
    o = run_node(tmp_path, BOARD_SLIPS.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert [o["working"], o["running"], o["idle"]] == ["is-working", "is-working", "is-idle"], "\"working\" wears the green mark, as running does (s15, R4-4)"
    assert o["notion"] == "notebook", "a notion source draws the notebook (UB-18b, s13, R4-11)"
    assert o["saveRow"] == "wb-blk-actions wb-blk-pl-btns is-end", "Save at the right edge under the count (s16, R4-12)"
    assert o["panels"] == [["Waiting", 0], ["Not sent", 0]], "the tab panels draw no heading of their own: the tab names them (UB-18e, s17, R4-7)"


FIELD_KEYS = r"""
import "@FAKE@";
import { reminderFormView } from "@JS@/blocks/place-reminders.js";
import { instructionsView } from "@JS@/blocks/place-forms.js";
import { newSourceView } from "@JS@/blocks/place-new-source.js";
import { sourceView } from "@JS@/blocks/place-source.js";
const keys = (view) => { const n = document.createElement("div"); n.append(...view.body); return [...n.querySelectorAll("input"), ...n.querySelectorAll("textarea"), ...n.querySelectorAll("select")].filter((x) => x.attrs.type !== "file").map((x) => x.attrs["data-key"]); };
const all = (project) => [
  keys(reminderFormView({ project, recipients: ["a"] }, {}, "r")),
  keys(instructionsView({ project, state: "ready", text: "" }, {}, "i")),
  keys(newSourceView({ project, place: "computer", files: [{ name: "a.md", size: "1 KB" }], one: { short: "a", description: "" } }, {}, "n")),
  keys(sourceView({ project, state: "ready", id: "s", description: "d", canWrite: true, versions: [], facts: [] }, {}, "s")),
];
console.log(JSON.stringify({ a: all("p1"), b: all("p2") }));
"""


@needs_node
def test_the_key_of_every_field_of_a_place_panel_holds_the_project(tmp_path):
    out = run_node(tmp_path, FIELD_KEYS)
    for one, other in zip(out["a"], out["b"]):
        assert one and all(k.startswith("p1 ") for k in one), out
        assert not set(one) & set(other), out


@needs_node
def test_versions_that_were_not_read_are_never_told_as_none_and_a_busy_download_keeps_its_focus(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { sourceView } from "@JS@/blocks/place-source.js";
const base = { state: "ready", id: "price-list", type: "file", versions: [], newest: null };
const draw = (m) => { const b = document.createElement("div"); b.append(...sourceView(m, {}).body); return b; };
const unread = draw({ ...base, versionsNote: "This could not be read." });
const busy = draw({ ...base, canOpen: true, opening: true, openBusy: true, versions: [{ label: "v1 a.csv", name: "v1 a.csv", busy: true }, { label: "v2 a.csv", name: "v2 a.csv" }] });
const downloads = [...busy.walk()].filter((n) => n.tagName === "BUTTON" && /^Download/.test(n.textContent));
console.log(JSON.stringify({ unread: unread.textContent, busy: downloads.map((n) => [n.textContent, n.attrs["aria-disabled"] || null, n.attrs.disabled === undefined, n.attrs["data-key"]]) }));
""")
    assert "This could not be read." in out["unread"] and "No versions yet." not in out["unread"]
    assert out["busy"] == [["Downloading...", "true", True, "open price-list"], ["Downloading...", "true", True, "open price-list v1 a.csv"],
                           ["Download", "true", True, "open price-list v2 a.csv"]]


@needs_node
def test_a_panel_drawn_again_for_the_same_thing_stays_where_it_was_scrolled(tmp_path):
    out = run_node(tmp_path, r'''
import "@FAKE@";
import { createPlacePanel } from "@JS@/blocks/place-panel.js";
const panel = createPlacePanel({ onClose() {} });
const view = (extra) => ({ title: "plans", name: "Source plans", body: [document.createElement("p")], ...extra });
const body = () => panel.el.querySelector(".wb-blk-pl-body");
const out = {};
const after = (name, next) => { panel.set(view()); body().scrollTop = 140; panel.set(view(next)); out[name] = body().scrollTop || 0; };
after("same", {});
after("another", { title: "page", name: "Source page" });
after("view", { name: "Source plans, new" });
after("project", { of: "another" });
after("back", { back: "Archive" });
console.log(JSON.stringify(out));
''')
    assert out == {"same": 140, "another": 0, "view": 0, "project": 0, "back": 0}


ROWS = r"""
const { FakeNode } = await import("@FAKE@");
const cls = (n) => (n.attrs && n.attrs.class) || "";
globalThis.getComputedStyle = (n) => ({ overflowY: cls(n).includes("wb-blk-pl-body") ? "auto" : "visible" });
Object.assign(FakeNode.prototype, { scrollHeight: 1400, clientHeight: 800,
  getBoundingClientRect() { return this.textContent.includes("Refused.") && !cls(this).includes("wb-blk-pl-body") ? { left: 0, top: 20, bottom: 40 } : { left: 0, top: 100, bottom: 900 }; } });
const { createPlacePanel } = await import("@JS@/blocks/place-panel.js");
const forms = await import("@JS@/blocks/place-forms.js");
const { remindersView } = await import("@JS@/blocks/place-reminders.js");
const { archiveView } = await import("@JS@/blocks/place-archive.js");
const { sourceView } = await import("@JS@/blocks/place-source.js");
const { routineRow, heldFile } = await import("@JS@/app/models/longform.js");
const out = {};
/** Where the body stands after: a drawing with the refusal, the same again, and one of another project. */
const tried = (name, view) => {
  const panel = createPlacePanel({ onClose() {} });
  const body = () => panel.el.querySelector(".wb-blk-pl-body");
  const at = (said, project) => { body().scrollTop = 500; panel.set(view(said, project)); return body().scrollTop || 0; };
  panel.set(view(null, "a"));
  out[name] = [at("Refused.", "a"), at("Refused.", "a")];
};
const held = { id: "h1", name: "notes.csv", kind: "csv", bytes: 9 };
const routine = { name: "weekly", flow: "digest", state: "active", schedule: { every: "day", at: "08:00" } };
tried("routines", (said, project) => forms.routinesView({ state: "ready", project, routines: [routineRow({ ...routine, name: "other" }), routineRow(routine, said)] }, {}));
tried("held", (said, project) => forms.heldFilesView({ state: "ready", project, files: [heldFile(held, said)], decisions: [] }, {}));
const reminder = { id: 3, text: "call", when: "Monday", meta: "for Ana" };
tried("reminders", (said, project) => remindersView({ state: "ready", project, canWrite: true, waiting: [{ ...reminder, error: said }], notSent: [], about: [] }, {}));
tried("archive", (said) => archiveView({ state: "ready", sources: [], line: said }, {}));
tried("source", (said, project) => sourceView({ state: "ready", project, id: "plans", type: "file", canWrite: true, staleLine: said }, {}));
const scrolled = (view) => { const p = createPlacePanel({ onClose() {} }); p.set(view("a")); p.el.querySelector(".wb-blk-pl-body").scrollTop = 140; p.set(view("b")); return p.el.querySelector(".wb-blk-pl-body").scrollTop || 0; };
out.projects = [scrolled((project) => forms.heldFilesView({ state: "ready", project, files: [], decisions: ["x: added"] }, {})),
  scrolled((project) => forms.routinesView({ state: "ready", project, routines: [] }, {}))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_rows_refusal_is_brought_into_view_once_in_every_panel_with_rows_that_answer(tmp_path):
    out = run_node(tmp_path, ROWS)
    at = 500 - (100 - 20) - 8
    assert out.pop("projects") == [0, 0], "the held files and the routines of another project start at the top"
    assert out == {name: [at, 500] for name in ("routines", "held", "reminders", "archive", "source")}
