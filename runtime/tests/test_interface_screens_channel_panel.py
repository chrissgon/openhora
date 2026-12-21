"""Tests of SCREEN-12, the channel panel (interface/js/screens/channel_panel.js), its demo (interface/demo/screen-channel_panel.js) and its section of
interface/css/screens.css: on a computer the place panel (UB-18) with the channel view in the frame's right drawer over the building's chrome, the toast
shifted left of it; on the phone the same panel in the phone shell's bottom sheet at half; the panel's sections, words and links as the boards s12-c and
s12-p draw them; Close and Escape closing it; Copy, the two links and Try again calling their handlers; the frames the demo returns with their captions.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_channel_panel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "channel_panel.js"

SECTIONS = ["Details", "Commands", "What leaves this machine", "Senders", "Widening", "Interpreter"]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/channel_panel.js";
import { frames, TELEGRAM } from "@DEMO@/screen-channel_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
const sections = (root) => [...root.walk()].filter((n) => n.tagName === "SECTION" && n.attrs["aria-label"] && SECTION_NAMES.includes(n.attrs["aria-label"])).map((n) => n.attrs["aria-label"]);
const SECTION_NAMES = ["Details", "Commands", "What leaves this machine", "Senders", "Widening", "Interpreter"];
const buttons = (root) => [...root.walk()].filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).find((b) => b.textContent === word);
const kv = (root) => { const dl = root.querySelector("dl"); return dl.children.map((c) => c.textContent); };
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onCopy: (t) => { calls.push(`copy ${t}`); return true; }, onOpenHolders: () => calls.push("holders"),
  onOpenConnections: () => calls.push("connections"), onRetry: () => calls.push("retry") };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, shifted: true } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden };
s.set({ channel: TELEGRAM });
const drawer = s.frame.overlay.children[0];
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, sections: sections(drawer), kv: kv(drawer),
  state: drawer.querySelector("dd .pui-badge").attrs.class,
  note: byName(drawer, "Commands").querySelector("p").textContent, code: drawer.querySelector("code").textContent,
  leaves: byName(drawer, "What leaves this machine").querySelectorAll("li").map((li) => li.textContent),
  heads: drawer.querySelectorAll("th").map((t) => t.textContent),
  rows: drawer.querySelectorAll("tbody tr").map((tr) => tr.children.map((td) => td.textContent)),
  widening: byName(drawer, "Widening").querySelector("li").textContent, count: byName(drawer, "Widening").querySelector("h3").textContent,
  accepted: byName(drawer, "Widening").querySelectorAll("p").map((p) => p.textContent),
  interpreter: byName(drawer, "Interpreter").textContent, close: byName(drawer, "Close") !== null, back: drawer.textContent.includes("Back to"),
  order: s.el.children.map((c) => c.attrs.class),
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toasts: s.frame.toasts.el.classList.contains("is-beside-panel"), toastText: s.frame.toasts.el.textContent, panel: s.frame.el.attrs.class },
};
named(drawer, "Open the holders table").click();
named(drawer, "Open the control room's Connections tab").click();
named(drawer, "Copy").click();
await new Promise((r) => setTimeout(r, 0));
const copied = byName(drawer, "Copied") !== null;
// a second set while open keeps the drawer and redraws its body
s.set({ channel: { ...TELEGRAM, channel: "stopped", reason: "Exit code 4: another bridge serves the platform." } });
const redrawn = { same: s.frame.overlay.children[0] === drawer, state: drawer.querySelector("dd .pui-badge").textContent, reason: drawer.textContent.includes("Exit code 4") };
byName(drawer, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length };
// opened again, then Escape closes it
s.set({ channel: TELEGRAM });
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
// a failed read: the failure notice and Try again
s.set({ channel: { state: "error", platform: "Telegram", error: "The read failed: the service did not answer in time." } });
const failed = { text: s.panel.el.textContent, sections: sections(s.panel.el) };
named(s.panel.el, "Try again").click();
s.set({ channel: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, calls, copied, redrawn, afterClose, afterEscape, failed, nulled }));
"""


@needs_node
def test_on_a_computer_the_panel_stands_in_the_right_drawer_over_the_chrome(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"overlay": "wb-scr-overlay", "hidden": True}, "nothing is open before the channel is set"
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-drawer" and d["hidden"] is False and d["holds"], "the panel stands in the frame's right drawer"
    assert d["region"] == "Telegram channel" and d["role"] == "region" and d["title"] == "Telegram"
    assert d["sections"] == SECTIONS, "the sections in the board's order"
    assert d["kv"] == ["Platform", "Telegram", "State", "running", "Last activity", "10:00 today", "Notice mode", "text", "Public HTTPS address", "not needed"]
    assert d["state"] == "pui-badge pui-soft pui-success"
    assert d["note"] == "Run it when the channel stops; nothing restarts a bridge by itself."
    assert d["code"] == "openhora serve --project northwind-site --messaging telegram"
    assert d["leaves"] == ["The text of each card sent to a listed sender", "The files you attach to a reply", "The bot token",
                           "Lines from senders who are not listed", "Your projects' files"]
    assert d["heads"] == ["Profile", "Senders", "May use"]
    assert d["rows"] == [["owner", "2", "release: lets a held task goapprove-effect-send: approves an effect that sends"],
                         ["the channel's default", "1", "release: lets a held task go"]]
    assert d["widening"] == "approve-effect-send for the profile ownerapproves an effect that sends" and d["count"] == "Widening1"
    assert d["accepted"] == ["It is accepted in the terminal."], "FLOW-23: the widening is accepted in the terminal"
    assert d["interpreter"] == "InterpreterThe interpreter reads this channel's lines."
    assert d["close"] and not d["back"], "the board's drawer has Close and no Back"
    assert d["order"][0] == "wb-scr-world" and d["order"][-1] == "wb-scr-overlay is-drawer"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"], "the top bar, the follow bar, the list and the rail stay"
    assert c["toasts"] and "Bruno" in c["toastText"], "the toast stands left of the open drawer"
    assert c["panel"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot"
    assert o["calls"][:3] == ["holders", "connections", "copy openhora serve --project northwind-site --messaging telegram"]
    assert o["copied"], "Copy turns to Copied"
    assert o["redrawn"] == {"same": True, "state": "stopped", "reason": True}
    assert o["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0}, "Close goes back to the building"
    assert o["afterEscape"] == {"hidden": True}, "Escape closes the drawer"
    assert o["calls"][3:5] == ["close", "close"], "each close is told once"
    assert "The read failed: the service did not answer in time." in o["failed"]["text"] and o["failed"]["sections"] == []
    assert o["calls"][5] == "retry"
    assert o["nulled"] == {"hidden": True} and o["calls"][6:] == ["close"], "a null channel closes the panel"


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } }, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"], line: s.frame.shell.el.textContent.includes("10:42") };
s.set({ channel: TELEGRAM });
const opened = {
  label: sheet.attrs["aria-label"], half: sheet.classList.contains("is-half"), inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"], title: s.panel.el.querySelector("h2").textContent,
  sections: sections(s.panel.el), grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  overlay: s.frame.overlay.hidden, toasts: s.frame.toasts.el.children.length, rail: s.frame.rail.rail.classList.contains("is-row"),
  zoom: buttons(s.frame.shell.el).filter((b) => b.attrs["aria-label"] === "Zoom out" || b.attrs["aria-label"] === "Zoom in").length,
  follow: s.frame.shell.el.textContent.includes("Add the pricing page"),
};
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shown: !s.panel.el.parent.hidden };
s.set({ channel: TELEGRAM });
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, closed, escaped, calls }));
"""


@needs_node
def test_on_the_phone_the_panel_opens_in_the_sheet_at_half(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line", "before the channel opens the sheet holds the feed's line"
    p = o["opened"]
    assert p["label"] == "Telegram channel, half" and p["half"] and p["inSheet"], "the panel is in the shell's sheet at half"
    assert p["region"] == "Telegram channel" and p["title"] == "Telegram" and p["sections"] == SECTIONS
    assert p["grips"] == ["Panel size, half"], "one handle, the sheet's"
    assert p["overlay"] is True, "nothing stands over the column"
    assert p["toasts"] == 0, "the phone board shows no toast"
    assert p["rail"] and p["zoom"] == 2 and p["follow"], "the agents' row, the two zoom buttons and the follow bar stay over the world"
    assert o["closed"] == {"label": "Feed, one line", "shown": False}, "Close brings the sheet back to the feed's line"
    assert o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["close", "sheet", "close", "sheet"], "each close is told once, and the page's own sheet handler hears it"


# The review's fixes on the phone: a close leaves the focus on the sheet's handle, never on a control of the hidden sheet; another platform shown in
# the open sheet takes the sheet's name and its own position key.
PHONE_FOCUS = COMMON + r"""
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const s = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet;
s.set({ channel: TELEGRAM });
s.set({ channel: { ...TELEGRAM, platform: "WhatsApp" } });
const swapped = { label: sheet.el.attrs["aria-label"], view: sheet.content().view, title: s.panel.el.querySelector("h2").textContent };
const close = byName(s.panel.el, "Close");
close.focus();
bubble(close, "Escape");
const escaped = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
s.set({ channel: TELEGRAM });
byName(s.panel.el, "Close").focus();
byName(s.panel.el, "Close").click();
const clicked = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
console.log(JSON.stringify({ swapped, escaped, clicked }));
"""


@needs_node
def test_on_the_phone_a_close_gives_the_focus_to_the_handle_and_another_platform_takes_the_sheet(tmp_path):
    o = node(tmp_path, PHONE_FOCUS)
    assert o["swapped"] == {"label": "WhatsApp channel, half", "view": "channel/whatsapp", "title": "WhatsApp"}, "the sheet names the platform shown"
    assert o["escaped"] == {"label": "Feed, one line", "onGrip": True}, "Escape closes the sheet and the focus stands on its handle"
    assert o["clicked"] == {"label": "Feed, one line", "onGrip": True}, "Close too"


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-channel_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: [...f.el.walk()].some((n) => n.attrs && n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    channel: [...f.el.walk()].some((n) => n.attrs && n.attrs["aria-label"] === "Telegram channel"), text: f.el.textContent.includes("approve-effect-send for the profile owner") };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s12-c", "s12-p"]
    assert o["s12-c"]["caption"] == "1440 px, running" and o["s12-p"]["caption"] == "390 px, running"
    assert o["s12-c"]["cls"].startswith("wb-scr-desk") and o["s12-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["channel"] and frame["text"], "each frame draws the channel over the caller's backdrop"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/place-panel.js", "../blocks/place-channel.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-12 Channel panel --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-12-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "channel_panel", "channel", "TELEGRAM"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "channel_panel", 'import { TELEGRAM } from "@DEMO@/screen-channel_panel.js";', '{ channel: TELEGRAM }', '{ channel: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out)
