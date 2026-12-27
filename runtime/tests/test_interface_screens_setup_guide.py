"""Tests of SCREEN-24, the setup guide (interface/js/screens/setup_guide.js, its demo interface/demo/screen-setup_guide.js with its data file, and its section
of interface/css/screens.css): the two frames of its boards (s24-c, the guide in the computer frame's drawer place; s24-p, the guide in the phone's sheet at
half) with the chrome they change (the toast beside the drawer, no toast on the phone, the feed closed), the guide opened on Connections with the counts of
what is not done, the parts in the runtime's order with their commands, links, pictures and tour buttons, and the controls the screen keeps for FLOW-31:
Close, Escape and the sheet closing it, the help tool opening it again, the tabs, Copy, the link, the tour, Try again and the focus back on a part's tour
button. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_setup_guide.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


CONNECTIONS = [
    "Communication channels, done, optional", "Integrations, to do, optional", "Sources, done, optional", "Phone pairing, to do, optional",
]
TABS = [["Basics", "false"], ["Connections, 2 not done", "true"], ["Agents’ work, 4 not done", "false"]]


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-setup_guide.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = frames({ backdrop });
const cls = (n) => (n ? n.attrs.class || "" : null);
const guideOf = (el) => el.querySelector(".wb-blk-drawer");
function body(g) {
  const panel = g.querySelector('[role="tabpanel"]');
  return {
    tabs: Array.from(g.querySelectorAll('[role="tab"]')).map((t) => [t.attrs["aria-label"], t.attrs["aria-selected"]]),
    tabWords: Array.from(g.querySelectorAll('[role="tab"]')).map((t) => t.textContent),
    panel: panel.attrs["aria-label"], parts: Array.from(panel.children).map((p) => p.attrs["aria-label"]),
    texts: Array.from(panel.querySelectorAll("p")).map((p) => p.textContent),
    codes: Array.from(panel.querySelectorAll("code")).map((c) => c.textContent),
    copies: Array.from(panel.querySelectorAll("button")).filter((b) => b.textContent === "Copy").map((b) => b.attrs["aria-label"]),
    links: Array.from(panel.querySelectorAll("button")).filter((b) => b.textContent.startsWith("Open ")).map((b) => b.textContent),
    pictures: Array.from(panel.querySelectorAll('img.wb-blk-gd-shot.is-light')).map((p) => p.attrs.alt),
    tours: Array.from(panel.querySelectorAll("button")).filter((b) => b.textContent === "Tour this part").map((b) => b.attrs["aria-label"]),
    pills: Array.from(panel.querySelectorAll(".wb-blk-gd-head")).map((h) => h.textContent),
    head: g.querySelector("h2").textContent, close: g.querySelectorAll('[aria-label="Close"]').length,
  };
}
const desk = all["s24-c"].el, phone = all["s24-p"].el;
const dg = guideOf(desk), overlay = desk.querySelector(".wb-scr-overlay");
const sheet = phone.querySelector(".wb-blk-psheet"), pg = sheet.querySelector(".wb-blk-drawer");
console.log(JSON.stringify({
  ids: Object.keys(all), captions: Object.fromEntries(Object.entries(all).map(([k, v]) => [k, v.caption])),
  desk: {
    root: cls(desk), frame: cls(desk.children[0]), ground: cls(desk.querySelector(".ground")), overlay: [cls(overlay), overlay.hidden],
    inOverlay: overlay.children[0] === dg, label: dg.attrs["aria-label"], ...body(dg),
    toasts: cls(desk.querySelector(".wb-blk-toasts")), toast: desk.querySelector(".wb-blk-toasts").textContent,
    top: desk.querySelector(".wb-scr-top").textContent, follow: desk.querySelector(".wb-scr-follow").textContent,
    list: desk.querySelector(".wb-scr-list").textContent, rail: desk.querySelectorAll(".wb-blk-rail-btn").length,
    feed: desk.querySelector(".wb-scr-panel").textContent,
  },
  phone: {
    root: cls(phone), sheet: cls(sheet), sheetLabel: sheet.attrs["aria-label"], grips: Array.from(phone.querySelectorAll("button")).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
    inSheet: Boolean(pg), label: pg ? pg.attrs["aria-label"] : null, ...body(pg), toasts: phone.querySelectorAll(".wb-blk-toasts").length,
    overlay: phone.querySelector(".wb-scr-overlay").hidden, rowRail: phone.querySelectorAll(".wb-blk-rail-btn").length,
    follow: phone.textContent.includes("Add the pricing page"), spend: phone.textContent.includes("$2.41"),
    frame: cls(phone.children[0]), lift: phone.children[0].style.props["--wb-scr-lift"] || null, worldBox: cls(phone.querySelector(".ground").parent),
  },
}));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s24-c", "s24-p"]
    assert out["captions"] == {"s24-c": "1440 px, default", "s24-p": "390 px, default"}


@needs_node
def test_the_computer_frame_holds_the_guide_in_the_drawer_place_open_on_connections(tmp_path):
    d = node(tmp_path, FRAMES)["desk"]
    assert d["root"] == "wb-scr-24 is-desk" and d["frame"] == "wb-scr-desk has-follow has-panel" and d["ground"] == "ground is-desk"
    assert d["overlay"] == ["wb-scr-overlay is-drawer", False] and d["inOverlay"], "the guide stands in the frame's drawer place"
    assert d["label"] == "Setup guide" and d["head"] == "Setup guide" and d["close"] == 1
    assert d["tabs"] == TABS and d["tabWords"] == ["Basics", "Connections2", "Agents’ work4"], "Basics shows no count; the guide opens on Connections"
    assert d["panel"] == "Connections" and d["parts"] == CONNECTIONS
    assert d["pills"] == ["Communication channelsOptionaldone", "IntegrationsOptionalto do", "SourcesOptionaldone", "Phone pairingOptionalto do"]
    for text in ("Telegram is running; WhatsApp is paused.", "Each requirement class has a provider.", "The Archive lists at least one source.",
                 "At least one phone is paired."):
        assert text in d["texts"]
    assert d["codes"] == ["openhora channel start whatsapp --project northwind-site", "openhora secret set main-key",
                          "openhora source add brand-guide --project northwind-site", "openhora serve --project northwind-site --lan"]
    assert d["copies"] == ["Copy: Start a channel", "Copy: Store a credential in the secret store", "Copy: Add a source", "Copy: Open the service to the local network"]
    assert d["links"] == ["Open the Reception’s channels", "Open the control room’s Connections tab", "Open the Archive’s sources", "Open the control room’s Phones section"]
    assert d["pictures"] == ["Communication channels in the interface", "Integrations in the interface", "Sources in the interface", "Phone pairing in the interface"]
    assert d["tours"] == [f"Tour of the part: {t}" for t in ("Communication channels", "Integrations", "Sources", "Phone pairing")]


@needs_node
def test_the_computer_frame_keeps_the_default_chrome_with_the_toast_beside_the_drawer(tmp_path):
    d = node(tmp_path, FRAMES)["desk"]
    assert "is-beside-panel" in d["toasts"] and "Bruno" in d["toast"]
    assert "Northwind site" in d["top"] and "$2.41 today" in d["top"]
    assert "Add the pricing page" in d["follow"] and "2 of 5 steps done" in d["follow"]
    assert "Back to the city" in d["list"] and "Ada" in d["list"] and d["rail"] == 4
    assert "3 new" in d["feed"], "the feed stands closed with its line"


@needs_node
def test_the_phone_frame_holds_the_guide_in_the_sheet_at_half_with_one_handle(tmp_path):
    p = node(tmp_path, FRAMES)["phone"]
    assert p["root"] == "wb-scr-24 is-phone" and "is-half" in p["sheet"] and p["sheetLabel"] == "Setup guide, half"
    assert p["grips"] == ["Panel size, half"], "the sheet's own handle, and no second one from the guide"
    assert p["inSheet"] and p["label"] == "Setup guide" and p["head"] == "Setup guide"
    assert p["tabs"] == TABS and p["parts"] == CONNECTIONS and len(p["tours"]) == 4 and len(p["pictures"]) == 4
    assert p["toasts"] == 0 and p["overlay"] is True, "the phone board draws no toast and nothing over the column"
    assert p["rowRail"] == 4 and p["follow"] and p["spend"]
    assert p["frame"] == "wb-scr-phone is-lifted" and p["lift"] == "118px" and p["worldBox"] == "wb-scr-pworld", \
        "the world is lifted 118 px while the guide's sheet stands at half, as the s24-p board moves it (R6-5)"


CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/setup_guide.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
import { PARTS, LANE } from "@DEMO@/screen-setup_guide-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const handlers = {
  guide: { onCopy: log("copy"), onLink: log("link"), onTour: log("tour"), onClose: log("close"), onRetry: log("retry") },
  top: { onHelp: log("help") }, phone: { onHelp: log("phoneHelp") },
};
const byText = (root, words) => Array.from(root.querySelectorAll("button")).find((b) => b.textContent === words);
const named = (root, name) => Array.from(root.querySelectorAll("button")).find((b) => b.attrs["aria-label"] === name);
const GUIDE = { state: "ready", parts: PARTS, lane: LANE };

// the computer
const desk = createScreen({ layout: "desk", backdrop, agentLook, handlers });
dressDesk(desk.frame);
desk.set({ guide: GUIDE });
const g = desk.guide.el;
const panelOf = () => g.querySelector('[role="tabpanel"]');
named(g, "Copy: Add a source").click();
byText(g, "Open the control room’s Phones section").click();
named(g, "Tour of the part: Integrations").click();
named(g, "Basics").click();
const basics = { panel: panelOf().attrs["aria-label"], parts: Array.from(panelOf().children).map((p) => p.attrs["data-part"]) };
named(g, "Agents’ work, 4 not done").click();
const work = { parts: Array.from(panelOf().querySelectorAll("section")).map((p) => p.attrs["aria-label"]), lane: panelOf().textContent.includes("answering") };
named(g, "Close").click();
const closed = { overlay: desk.frame.overlay.hidden, kids: desk.frame.overlay.children.length };
named(desk.frame.top.el, "Help").click();
const reopened = { overlay: desk.frame.overlay.hidden, holds: desk.frame.overlay.children[0] === g };
named(desk.frame.top.el, "Help").click();
const helpCloses = desk.frame.overlay.hidden;
named(desk.frame.top.el, "Help").click();
for (const fn of g.listeners.keydown || []) fn({ key: "Escape", target: g, preventDefault() {}, stopPropagation() {} });
const escape = desk.frame.overlay.hidden;

// the end of a tour: the guide opens at the part it started from, the focus on its tour button
desk.set({ guide: { ...GUIDE, at: "sources" }, focus: true });
const focused = document.activeElement ? document.activeElement.attrs["aria-label"] : null;
const atTab = Array.from(g.querySelectorAll('[role="tab"]')).find((t) => t.attrs["aria-selected"] === "true").attrs["aria-label"];

// the read pending and failed
desk.set({ guide: { state: "loading" } });
const loading = { label: g.attrs["aria-label"], tabs: g.querySelectorAll('[role="tab"]').length, text: g.textContent };
desk.set({ guide: { state: "error" } });
const error = { label: g.attrs["aria-label"], tabs: g.querySelectorAll('[role="tab"]').length, text: g.textContent };
byText(g, "Try again").click();

// the phone
calls.push(["phone"]);
const phone = createScreen({ layout: "phone", backdrop, agentLook, handlers });
dressPhone(phone.frame);
phone.set({ guide: GUIDE });
const sheet = phone.frame.shell.sheet;
const half = sheet.position();
named(phone.guide.el, "Close").click();
const phoneClosed = { position: sheet.position(), line: phone.el.textContent.includes("3 new") };
named(phone.frame.shell.el, "Help").click();
const phoneReopened = sheet.position();
sheet.close();
const sheetDown = { position: sheet.position(), bodyHidden: phone.el.querySelector(".wb-blk-psheet-body").hidden, reopen: (named(phone.frame.shell.el, "Help").click(), sheet.position()) };

console.log(JSON.stringify({ calls, basics, work, closed, reopened, helpCloses, escape, focused, atTab, loading, error, half, phoneClosed, phoneReopened, sheetDown }));
"""


@needs_node
def test_the_controls_do_what_the_board_says(tmp_path):
    out = node(tmp_path, CONTROLS)
    calls = out["calls"]
    assert ["copy", "openhora source add brand-guide --project northwind-site", "Add a source"] in calls
    assert ["link", "phone-pairing"] in calls and ["tour", "integrations"] in calls
    assert out["basics"] == {"panel": "Basics", "parts": ["project", "areas", "agents"]}
    assert out["work"]["parts"][:4] == ["Profiles, to do, optional", "Delegations, to do, optional", "Autonomous work mode, to do, optional",
                                        "agent-chains, not available yet, optional"] and out["work"]["lane"]
    assert out["closed"] == {"overlay": True, "kids": 0} and ["close"] in calls, "Close empties the drawer place and tells the caller"
    assert out["reopened"] == {"overlay": False, "holds": True} and ["help"] in calls, "the help tool opens the guide it last drew again"
    assert out["helpCloses"] is True, "the help tool closes the open guide"
    assert out["escape"] is True, "Escape closes the guide"
    desk_calls = calls[:calls.index(["phone"])]
    assert desk_calls.count(["close"]) == 3, "Close, the help tool and Escape each closed the guide once"
    assert calls[calls.index(["phone"]):].count(["close"]) == 2, "on the phone, Close and the sheet going down"


@needs_node
def test_a_tour_that_ends_opens_the_guide_at_its_part_with_the_focus_on_its_tour_button(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["atTab"] == "Connections, 2 not done"
    assert out["focused"] == "Tour of the part: Sources"


@needs_node
def test_the_guide_shows_the_read_pending_and_failed(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["loading"]["label"] == "Setup guide, loading" and out["loading"]["tabs"] == 0 and "Loading the setup guide" in out["loading"]["text"]
    assert out["error"]["label"] == "Setup guide, the read failed" and out["error"]["tabs"] == 0 and "This could not be read." in out["error"]["text"]
    assert ["retry"] in out["calls"]


@needs_node
def test_on_the_phone_close_and_the_sheet_going_down_close_the_guide_and_help_opens_it(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["half"] == "half"
    assert out["phoneClosed"] == {"position": "collapsed", "line": True}, "Close takes the sheet back to the feed's line"
    assert out["phoneReopened"] == "half" and ["phoneHelp"] in out["calls"]
    assert out["sheetDown"] == {"position": "collapsed", "bodyHidden": True, "reopen": "half"}, "the sheet going down closed the guide; help opens it"


FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/setup_guide.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
import { PARTS, LANE } from "@DEMO@/screen-setup_guide-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const named = (root, name) => Array.from(root.querySelectorAll("button")).find((b) => b.attrs["aria-label"] === name);
const escape = (target) => { for (const fn of target.listeners.keydown || []) fn({ key: "Escape", target, preventDefault() {}, stopPropagation() {} }); };
const GUIDE = { state: "ready", parts: PARTS, lane: LANE };
const where = (screen, help) => {
  const a = document.activeElement;
  return { help: a === help, inGuide: Boolean(a) && screen.guide.el.contains(a), label: a ? a.attrs["aria-label"] || null : null };
};

// the computer: a guide the caller opened with nothing focused gives the focus to the help tool, never to the page's body
const desk = createScreen({ layout: "desk", backdrop, agentLook });
dressDesk(desk.frame);
const help = named(desk.frame.top.el, "Help");
document.activeElement = null;
desk.set({ guide: GUIDE });
named(desk.guide.el, "Close").focus();
named(desk.guide.el, "Close").click();
const deskNoOpener = where(desk, help);
// the help tool opens the guide again and gets the focus back from Close and from Escape
help.focus();
help.click();
named(desk.guide.el, "Close").focus();
named(desk.guide.el, "Close").click();
const deskClose = where(desk, help);
help.focus();
help.click();
named(desk.guide.el, "Basics").focus();
escape(desk.guide.el);
const deskEscape = where(desk, help);

// the phone: the icon bar's help tool gets the focus back, never a control of the collapsed sheet
const phone = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(phone.frame);
const phoneHelp = phone.frame.shell.bar.buttons.help;
document.activeElement = null;
phone.set({ guide: GUIDE });
named(phone.guide.el, "Close").focus();
named(phone.guide.el, "Close").click();
const phoneClose = where(phone, phoneHelp);
phoneHelp.click();
named(phone.guide.el, "Connections, 2 not done").focus();
escape(phone.guide.el);
const phoneEscape = where(phone, phoneHelp);
// the sheet's handle takes the sheet down: its focus stays on the handle
phoneHelp.click();
phone.frame.shell.sheet.grip.focus();
phone.frame.shell.sheet.close();
const grip = { stays: document.activeElement === phone.frame.shell.sheet.grip, position: phone.frame.shell.sheet.position() };
console.log(JSON.stringify({ deskClose, deskEscape, deskNoOpener, phoneClose, phoneEscape, grip }));
"""


@needs_node
def test_closing_the_guide_gives_the_focus_back_to_the_help_tool(tmp_path):
    out = node(tmp_path, FOCUS)
    back = {"help": True, "inGuide": False, "label": "Help"}
    assert out["deskClose"] == back, "Close gives the focus back to the help tool that opened the guide"
    assert out["deskEscape"] == back, "so does Escape on a tab"
    assert out["deskNoOpener"] == back, "with no opener, the top bar's help tool takes the focus"
    assert out["phoneClose"] == back, "on the phone the icon bar's help tool, never the collapsed sheet's hidden Close"
    assert out["phoneEscape"] == back, "nor the hidden tab Escape was pressed on"
    assert out["grip"] == {"stays": True, "position": "collapsed"}, "a focus outside the guide, on the sheet's handle, is left where it is"


# --- the stylesheet --------------------------------------------------------------------------------------------------------------


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-24 Setup guide --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the screen's section is in the stylesheet"
    return match.group(1)


def test_the_section_holds_one_line_rules_in_the_screens_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"
    rules = [ln for ln in body.splitlines() if ln.strip()]
    assert rules, "the section is filled"
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-24" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        assert ".wb-blk" not in line


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "setup_guide", 'import { PARTS, LANE } from "@DEMO@/screen-setup_guide-data.js";', '{ guide: { state: "ready", parts: PARTS, lane: LANE } }', '{ guide: null }', "s.guide.el",
                 '{ guide: { onClose: () => calls.push("close") } }')
    check_hosted(out)
