"""Tests of SCREEN-4, the agent drawer (interface/js/screens/agent_drawer.js, its demo interface/demo/screen-agent_drawer.js and its section of
interface/css/screens.css): the four frames of its boards (s4-c and s4-p on the Now tab, s4-c-chat and s4-p-chat on the Chat tab) with the chrome they change
(Ada selected in the list and the rail, the toast beside the drawer, the feed closed), the drawer in the frame's drawer place on a computer and in the
sheet on the phone (half on Now, full on Chat), and the view states the screen keeps for the flows that start on it: the tabs, a reply shown whole, the
memory's edit, the erase dialogs and Close. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_agent_drawer.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-agent_drawer.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = frames({ backdrop });
const cls = (n) => (n ? n.attrs.class || "" : null);
const drawerOf = (el) => el.querySelector(".wb-blk-agd");
function desk(id) {
  const el = all[id].el;
  const frame = el.children[0];
  const overlay = el.querySelector(".wb-scr-overlay");
  const d = drawerOf(el);
  const body = d.querySelector(".wb-blk-agd-body");
  return {
    root: cls(el), frame: cls(frame), overlay: [cls(overlay), overlay.hidden], inOverlay: overlay.children[0] === d,
    dialog: el.querySelector(".wb-scr-04-dialog").hidden, ground: cls(el.querySelector(".ground")),
    label: d.attrs["aria-label"], tabs: Array.from(d.querySelectorAll('[role="tab"]')).map((t) => [t.textContent, t.attrs["aria-selected"]]),
    head: d.querySelector(".wb-blk-agd-head").textContent, sections: Array.from(body.children).map((s) => s.attrs["aria-label"]), text: body.textContent,
    rows: Array.from(body.querySelectorAll(".wb-blk-agd-row")).map((r) => r.attrs["aria-label"]), composer: d.querySelectorAll(".wb-blk-agd-composer").length,
    selectedRow: Array.from(el.querySelectorAll('[aria-current="true"]')).map((r) => r.attrs["aria-label"]),
    rail: Array.from(el.querySelectorAll(".wb-blk-rail-btn")).filter((b) => b.attrs["aria-expanded"] === "true").map((b) => b.attrs["aria-label"]),
    toasts: cls(el.querySelector(".wb-blk-toasts")), toastText: el.querySelector(".wb-blk-toasts").textContent,
    follow: el.querySelector(".wb-scr-follow").textContent, top: el.querySelector(".wb-scr-top").textContent,
  };
}
function phone(id) {
  const el = all[id].el;
  const sheet = el.querySelector(".wb-blk-psheet");
  const d = drawerOf(el);
  return {
    root: cls(el), shell: cls(el.querySelector(".wb-blk-phone")), sheet: cls(sheet), sheetLabel: sheet.attrs["aria-label"], grip: sheet.children[0].attrs["aria-label"],
    inSheet: sheet.querySelector(".wb-blk-agd") === d, label: d.attrs["aria-label"], toasts: el.querySelectorAll(".wb-blk-toasts").length,
    overlay: el.querySelector(".wb-scr-overlay").hidden, rail: Array.from(el.querySelectorAll(".wb-blk-rail-btn")).filter((b) => b.attrs["aria-expanded"] === "true").map((b) => b.attrs["aria-label"]),
    text: d.textContent, composer: d.querySelectorAll(".wb-blk-agd-composer").length, follow: el.textContent.includes("Add the pricing page"),
  };
}
console.log(JSON.stringify({
  ids: Object.keys(all), captions: Object.fromEntries(Object.entries(all).map(([k, v]) => [k, v.caption])),
  c: desk("s4-c"), cChat: desk("s4-c-chat"), p: phone("s4-p"), pChat: phone("s4-p-chat"),
}));
"""


@needs_node
def test_the_four_frames_of_the_boards(tmp_path):
    o = node(tmp_path, FRAMES)
    assert o["ids"] == ["s4-c", "s4-p", "s4-c-chat", "s4-p-chat"]
    assert o["captions"] == {"s4-c": "1440 px, default", "s4-p": "390 px, default", "s4-c-chat": "1440 px, the Chat tab",
                             "s4-p-chat": "390 px, the Chat tab, sheet at full"}

    c = o["c"]
    assert c["root"] == "wb-scr-04 is-desk" and c["ground"] == "ground is-desk"
    assert c["frame"] == "wb-scr-desk has-follow has-panel", "the follow bar is drawn and the feed is closed"
    assert c["overlay"] == ["wb-scr-overlay is-drawer", False] and c["inOverlay"], "the drawer stands in the frame's drawer place"
    assert c["dialog"] is True, "no erase dialog is open"
    assert c["label"] == "Ada, agent drawer, Now"
    assert c["tabs"] == [["Now", "true"], ["Chat", "false"], ["Profile", "false"], ["Settings", "false"]]
    assert c["head"] == "Ada·workingengineeringFollowPause"
    assert c["sections"] == ["Needs you", "Now", "Tasks", "Timeline"]
    assert c["rows"] == ["Which plans go on the pricing page?", "running, Write the pricing page", "waiting, Choose the plans for the pricing page",
                         "ready, Add the questions to the pricing page", "ready, Resize the hero image", "planned, Publish the pricing page",
                         "blocked, Update the sitemap", "done, Draft the plans table", "failed, Build the preview", "cancelled, Rename the logo files"]
    for words in ("Working for 12 min", "2 of 3 slots in use", "One slot runs one task. The agent runs as many tasks at once as it has slots.",
                  "Acting as supervised (set to autonomous)", "Running now", "Write the pricing page", "#12 · 4 min", "by consent", "site/pricing.html",
                  "Check the pricing copy", "#14 · 1 min", "reviewed by peers", "Today", "10:42", "#12 · Build the pricing page", "reading", "docs/plan.md",
                  "Reception", "09:50", "Yesterday", "17:02", "#9 · Move the guides to the new layout", "running a check", "Break room", "17:40", "Show more"):
        assert words in c["text"], words
    assert c["composer"] == 0, "the composer is on the Chat tab only"
    assert c["selectedRow"] == ["Ada, Engineering, working, 1 decision, writing site/pricing.html"], "Ada is the selected row of the list"
    assert c["rail"] == ["Ada, working"], "Ada's avatar in the rail takes the open drawer's tint"
    assert "is-beside-panel" in c["toasts"] and "Bruno" in c["toastText"], "the decision toast stands beside the drawer"
    assert "Add the pricing page" in c["follow"] and "2 of 5 steps done" in c["follow"]
    assert "Northwind site" in c["top"] and "$2.41 today" in c["top"]

    cc = o["cChat"]
    assert cc["label"] == "Ada, agent drawer, Chat" and cc["inOverlay"]
    assert cc["tabs"] == [["Now", "false"], ["Chat", "true"], ["Profile", "false"], ["Settings", "false"]]
    assert cc["sections"] == ["Chat"] and cc["composer"] == 1
    for words in ("Can you add the Pro plan to the pricing page?", "10:40", "Yes. I am writing it into the plans table now.", "queued",
                  "And keep the price list to one line per plan.", "Show the whole reply", "I need your answer to this before I finish the pricing page.",
                  "Which plans go on the pricing page?", "not sent", "Thanks. Please also check the Atlas docs link", "(answered from the sources: request 12)"):
        assert words in cc["text"], words
    assert cc["rows"] == ["question #1 \u00b7 Which plans go on the pricing page?"], "the decision the agent attached is its drawer row, named with its kind and number"

    p = o["p"]
    assert p["root"] == "wb-scr-04 is-phone" and "is-sheet-full" not in p["shell"]
    assert p["inSheet"] and "is-half" in p["sheet"] and p["sheetLabel"] == "Ada, agent drawer, half" and p["grip"] == "Panel size, half"
    assert p["label"] == "Ada, agent drawer, Now" and p["composer"] == 0
    assert p["toasts"] == 0, "the phone boards draw no toast while the sheet holds the drawer"
    assert p["overlay"] is True and p["rail"] == ["Ada, working"] and p["follow"]
    assert "Which plans go on the pricing page?" in p["text"] and "Show more" in p["text"]

    pc = o["pChat"]
    assert "is-sheet-full" in pc["shell"] and "is-full" in pc["sheet"] and pc["sheetLabel"] == "Ada, agent drawer, full" and pc["grip"] == "Panel size, full"
    assert pc["label"] == "Ada, agent drawer, Chat" and pc["composer"] == 1
    assert "(answered from the sources: request 12)" in pc["text"]


CONTROLS = r"""
import "@FAKE@";
import { createScreen, sheetKind } from "@JS@/screens/agent_drawer.js";
import { adaDrawer } from "@DEMO@/screen-agent_drawer-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const rec = (name) => (...args) => calls.push([name, ...args]);
const handlers = { drawer: { onTab: rec("tab"), onClose: rec("close"), onShowReply: rec("reply"), onEditMemory: rec("edit"), onCancelMemory: rec("cancel"),
  onEraseMemory: rec("eraseMemory"), onEraseAll: rec("eraseAll"), onEraseChat: rec("eraseChat"), onSend: rec("send"), onFollow: rec("follow"),
  onPause: rec("pause"), onOpenDecision: rec("decision"), onFilter: rec("filter") }, onErase: rec("erase") };
const byText = (root, tag, text) => Array.from(root.querySelectorAll(tag)).filter((b) => b.textContent === text)[0];
const named = (root, name) => Array.from(root.querySelectorAll("button")).filter((b) => b.attrs["aria-label"] === name);

// the computer
const s = createScreen({ layout: "desk", backdrop, handlers });
const out = { frameKind: s.frame && "setPanel" in s.frame, kinds: ["Now", "Chat", "Profile", "Settings"].map(sheetKind) };
s.set({ drawer: adaDrawer("Now"), chatMemories: 2 });
const d = s.el.querySelector(".wb-blk-agd");
const layer = s.el.querySelector(".wb-scr-04-dialog");
const label = () => d.attrs["aria-label"];
const tab = (word) => byText(d, "button", word).click();
d.querySelectorAll(".wb-blk-agd-act").forEach((b) => b.click());
d.querySelector(".wb-blk-agd-row").click();
tab("Chat");
out.chat = { label: label(), clamped: d.querySelectorAll(".is-clamped").length, same: s.el.querySelector(".wb-blk-agd") === d };
byText(d, "button", "Show the whole reply").click();
out.chat.after = d.querySelectorAll(".is-clamped").length;
out.chat.button = d.textContent.includes("Show the whole reply");
tab("Profile");
out.profile = { label: label(), sections: Array.from(d.querySelector(".wb-blk-agd-body").children).map((n) => n.attrs["aria-label"]) };
named(d, "Edit memory")[0].click();
out.edit = { field: Array.from(d.querySelectorAll("textarea")).map((t) => t.value).pop(), cancel: Boolean(byText(d, "button", "Cancel")) };
byText(d, "button", "Cancel").click();
out.edit.back = named(d, "Edit memory").length;
named(d, "Erase memory")[1].click();
out.memory = { hidden: layer.hidden, title: layer.querySelector("h2").textContent, lead: layer.textContent.includes("Erase “The prices are listed in pricing-notes.” for real.") };
byText(layer, "button", "Cancel").click();
out.memory.closed = layer.hidden;
byText(d, "button", "Erase all memories").click();
out.all = { title: layer.querySelector("h2").textContent, lead: layer.textContent.includes("This erases all 3 memories of Ada for good.") };
byText(layer, "button", "Erase").click();
out.all.closed = layer.hidden;
byText(d, "button", "Erase the chat with Ada").click();
out.chatDialog = { title: layer.querySelector("h2").textContent, lead: layer.textContent.includes("2 memories were made from it."), check: layer.querySelectorAll("input").length };
layer.querySelector("input").checked = true;
byText(layer, "button", "Erase").click();
tab("Settings");
out.settings = { label: label(), sections: Array.from(d.querySelector(".wb-blk-agd-body").children).map((n) => n.attrs["aria-label"]) };
tab("Chat");
const composer = d.querySelector("textarea");
composer.value = "Add the Team plan too";
(composer.listeners.input || []).forEach((fn) => fn({}));
d.querySelector(".wb-blk-agd-composer").querySelector("button").click();
named(d, "Close")[0].click();
const overlay = s.el.querySelector(".wb-scr-overlay");
out.closed = { overlay: overlay.hidden, kids: overlay.children.length, frame: s.frame.el.attrs.class };
out.calls = calls.slice();

// the phone
calls.length = 0;
const p = createScreen({ layout: "phone", backdrop, handlers });
p.set({ drawer: adaDrawer("Now"), chatMemories: 0 });
const sheet = p.frame.shell.sheet;
const pd = p.el.querySelector(".wb-blk-agd");
out.phone = { start: sheet.position() };
byText(pd, "button", "Chat").click();
out.phone.chat = sheet.position();
byText(pd, "button", "Now").click();
out.phone.now = sheet.position();
sheet.setPosition("full");
p.set({ drawer: adaDrawer("Now"), chatMemories: 0 });
out.phone.kept = sheet.position();
byText(pd, "button", "Profile").click();
out.phone.profile = sheet.position();
byText(pd, "button", "Chat").click();
out.phone.chatAfter = sheet.position();
byText(pd, "button", "Profile").click();
byText(pd, "button", "Erase the chat with Ada").click();
const pover = p.el.querySelector(".wb-scr-overlay");
out.phone.dialog = [pover.attrs.class, pover.hidden, pover.querySelector("h2").textContent, pover.querySelectorAll("input").length];
byText(pover, "button", "Cancel").click();
out.phone.dialogClosed = pover.hidden;
named(pd, "Close")[0].click();
out.phone.closed = [sheet.position(), sheet.content()];
p.set({ drawer: adaDrawer("Chat") });
out.phone.reopened = sheet.position();
sheet.setPosition("collapsed");
out.phone.collapsed = calls.filter((c) => c[0] === "close").length;
out.phone.calls = calls.slice();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_controls_do_what_the_boards_say(tmp_path):
    o = node(tmp_path, CONTROLS)
    assert o["frameKind"] is True and o["kinds"] == ["panel", "conversation", "panel", "panel"]
    assert o["chat"] == {"label": "Ada, agent drawer, Chat", "clamped": 1, "same": True, "after": 0, "button": False}, "the Chat tab, then the reply shown whole"
    assert o["profile"] == {"label": "Ada, agent drawer, Profile", "sections": ["Profile", "Stats", "Memory"]}
    assert o["edit"] == {"field": "The pricing page shows three plans: Starter, Pro and Team.", "cancel": True, "back": 3}
    assert o["memory"] == {"hidden": False, "title": "Erase this memory", "lead": True, "closed": True}
    assert o["all"] == {"title": "Erase all memories", "lead": True, "closed": True}
    assert o["chatDialog"] == {"title": "Erase the chat with Ada", "lead": True, "check": 1}
    assert o["settings"] == {"label": "Ada, agent drawer, Settings", "sections": ["Mode", "Model", "Autonomous work"]}
    assert o["closed"] == {"overlay": True, "kids": 0, "frame": "wb-scr-desk has-follow has-panel"}, "Close takes the drawer away"
    assert o["calls"] == [
        ["follow"], ["pause"], ["decision", 1], ["tab", "Chat"], ["reply", 4], ["tab", "Profile"], ["edit", 1], ["cancel"], ["eraseMemory", 2],
        ["eraseAll"], ["erase", {"kind": "all", "count": 3}, False], ["eraseChat"], ["erase", {"kind": "chat", "memories": 2}, True],
        ["tab", "Settings"], ["tab", "Chat"], ["send", "Add the Team plan too"], ["close"],
    ]
    ph = o["phone"]
    assert ph["start"] == "half", "the drawer first opens the sheet at its kind's position"
    assert ph["chat"] == "half" and ph["now"] == "half", "a change of tab keeps the sheet where it stands, Chat included (the maintainer, 2026-12-20)"
    assert ph["kept"] == "full", "a re-render on the same tab leaves the sheet where the person moved it"
    assert ph["profile"] == "full" and ph["chatAfter"] == "full", "moved to full, the sheet stays at full on every tab"
    assert ph["dialog"] == ["wb-scr-overlay is-dialog", False, "Erase the chat with Ada", 0], "on the phone the dialog stands in the frame's overlay"
    assert ph["dialogClosed"] is True
    assert ph["closed"] == ["collapsed", None], "Close collapses the sheet to its line"
    assert ph["reopened"] == "full"
    assert ph["collapsed"] == 2, "collapsing the sheet by hand closes the drawer too"


FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/agent_drawer.js";
import { adaDrawer } from "@DEMO@/screen-agent_drawer-data.js";
const backdrop = () => document.createElement("div");
const named = (root, name) => Array.from(root.querySelectorAll("button")).filter((b) => b.attrs["aria-label"] === name);
const s = createScreen({ layout: "desk", backdrop });
// the rail's avatar opened the drawer; its Close gives the focus back to it, never to the page's body
const avatar = document.createElement("button");
const asked = [];
const plain = avatar.focus.bind(avatar);
avatar.focus = (opts) => { asked.push(opts || null); plain(); };
avatar.focus();
s.set({ drawer: adaDrawer("Now") });
const close = named(s.el.querySelector(".wb-scr-overlay"), "Close")[0];
close.focus();
close.click();
const back = document.activeElement === avatar;
const how = asked[asked.length - 1];
// a re-render with the drawer open moves nothing; a drawer taken away while the focus is elsewhere leaves the focus there
avatar.focus();
s.set({ drawer: adaDrawer("Now") });
named(s.el.querySelector(".wb-scr-overlay"), "Close")[0].focus();
s.set({ drawer: adaDrawer("Chat") });
const stays = document.activeElement !== avatar;
const elsewhere = document.createElement("button");
elsewhere.focus();
s.set({ drawer: null });
console.log(JSON.stringify({ how, back, stays, kept: document.activeElement === elsewhere }));
"""


@needs_node
def test_closing_the_drawer_on_a_computer_gives_the_focus_back_to_what_opened_it(tmp_path):
    o = node(tmp_path, FOCUS)
    assert o["back"], "Close gives the focus back to the rail's avatar that opened the drawer"
    assert o["stays"], "a re-render of the open drawer does not move the focus"
    assert o["kept"], "a drawer taken away while the focus is elsewhere leaves the focus where it is"
    assert o["how"] == {"preventScroll": True}, "the focus given back scrolls nothing: the opener can be the world's own element"


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-04 Agent drawer --- */")
    end = text.index("/* --- SCREEN-05", start)
    return text[start:end]


def test_its_section_of_the_stylesheet():
    body = section()
    rules = [line for line in body.splitlines()[1:] if line.strip()]
    assert rules, "the section is filled"
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-04" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        for value in re.findall(r"var\((--[a-z0-9-]+)", line):
            assert value.startswith(("--wb-", "--pui-")), value
    assert ".wb-blk" not in body
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"


def test_the_screen_module_composes_blocks_and_names_none_of_their_classes():
    text = (INTERFACE / "js" / "screens" / "agent_drawer.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text and "fetch(" not in text
    assert 'from "../blocks/agent-drawer.js"' in text and 'from "./frame.js"' in text
    demo = (DEMO / "screen-agent_drawer.js").read_text(encoding="utf-8") + (DEMO / "screen-agent_drawer-data.js").read_text(encoding="utf-8")
    assert not re.findall(r"https?://", demo), "the demo names no host"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "agent_drawer", 'import { adaDrawer } from "@DEMO@/screen-agent_drawer-data.js";', '{ drawer: adaDrawer("Now") }', '{ drawer: null }', "s.drawer.el",
                 '{ drawer: { onClose: () => calls.push("close") } }')
    check_hosted(out)


@needs_node
def test_in_a_host_frame_the_erase_dialog_dims_that_frame_while_it_is_open(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/agent_drawer.js";
import { adaDrawer, CHAT_MEMORIES } from "@DEMO@/screen-agent_drawer-data.js";
const frame = createDesktopFrame({ backdrop: () => document.createElement("div") });
const erased = [];
const s = createScreen({ frame, handlers: { onErase: (dialog, also) => erased.push([dialog.kind, also]) } });
const layers = () => frame.el.querySelectorAll(".wb-scr-04-dialog");
s.set({ drawer: adaDrawer("Profile"), chatMemories: CHAT_MEMORIES });
const before = layers().length;
s.set({ drawer: adaDrawer("Profile"), chatMemories: CHAT_MEMORIES, dialog: { kind: "chat", memories: CHAT_MEMORIES } });
const open = layers().map((l) => [l.hidden, l.querySelector("h2") ? l.querySelector("h2").textContent : null]);
const drawerStays = frame.overlay.children[0] === s.drawer.el;
s.set({ drawer: adaDrawer("Profile"), chatMemories: CHAT_MEMORIES, dialog: null });
console.log(JSON.stringify({ before, open, drawerStays, after: layers().length, lastChild: frame.el.children[frame.el.children.length - 1].attrs.class }));
""".replace("@DEMO@", DEMO.as_uri()))
    assert out["before"] == 0, "no layer is put in the host's frame before a dialog opens"
    assert out["open"] == [[False, "Erase the chat with Ada"]] and out["drawerStays"], "the dialog dims the host's frame, over the drawer it leaves in place"
    assert out["after"] == 0 and out["lastChild"] == "wb-scr-overlay is-drawer", "closed, the layer leaves the host's frame as it was"
