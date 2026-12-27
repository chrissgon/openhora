"""Tests of SCREEN-20, the control room's Connections tab (interface/js/screens/control_connections.js), its demo
(interface/demo/screen-control_connections.js) and its section of interface/css/screens.css: on a computer the place panel (UB-18) headed "Control room"
in the frame's wide drawer over the building's chrome, the decision toast beside it; on the phone the same panel in the phone shell's bottom sheet at
full; the three tabs with Connections chosen; the sections in the board's order (widening review, groups, requirement classes, secrets, system, holders
of agent-chains, quick conversation, phones) with the tables (UB-10), their rows and Copy buttons, as the boards s20-c and s20-p draw them; the states of
UB-10b (no phone paired, a failed read) and a closed control room; the controls: Copy, Pair a phone, the Skills and Costs tabs, Close and Escape, Try
again; the frames the demo returns with their captions. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_control_connections.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "control_connections.js"

SECTIONS = ["Widening review", "Groups", "Requirement classes", "Secrets", "System", "Holders of agent-chains", "Quick conversation", "Phones"]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/control_connections.js";
import { CONNECTIONS } from "@DEMO@/screen-control_connections.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = (root) => [...root.walk()].filter((n) => n !== root);
const byName = (root, name) => all(root).find((n) => n.attrs && n.attrs["aria-label"] === name) || null;
const buttons = (root) => all(root).filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).filter((b) => b.textContent === word);
// the text a person reads: a cut value's tooltip repeats its value and is left out
const text = (n) => (n.isText ? n.data : n.attrs && n.attrs.role === "tooltip" ? "" : n.children.map(text).join(""));
const tabs = (root) => all(root).filter((n) => n.attrs && n.attrs.role === "tab");
const tabState = (root) => tabs(root).map((t) => [t.textContent, t.attrs["aria-selected"], t.attrs.tabindex, t.attrs["aria-current"] || null]);
const body = (panel) => panel.querySelector("[role=tabpanel]");   // the tab panel in the place panel's body
const sections = (panel) => body(panel).children.map((c) => c.tagName === "SECTION" ? c : c.children[0]).map((s) => s.attrs["aria-label"]);
const sectionOf = (panel, name) => all(body(panel)).find((n) => n.tagName === "SECTION" && n.attrs["aria-label"] === name);
const head = (sect) => { const h3 = sect.querySelector("h3"); return h3 ? h3.children.map((c) => c.textContent) : null; };
const table = (sect) => { const t = sect.querySelector("table"); return t ? { cols: t.querySelectorAll("th").map(text), rows: t.querySelectorAll("tbody tr").map((tr) => tr.children.map(text)),
  caption: t.querySelector("caption").textContent } : null; };
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onTab: (t) => calls.push(`tab ${t}`), onCopy: (c) => { calls.push(`copy ${c}`); }, onPair: () => calls.push("pair"),
  onRetry: () => calls.push("retry") };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, shifted: true } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, cls: s.frame.el.attrs.class };
s.set({ connections: CONNECTIONS });
const drawer = s.frame.overlay.children[0];
const cardHead = drawer.querySelector(".pui-card-header");
const tablist = all(drawer).find((n) => n.attrs && n.attrs.role === "tablist");
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, head: buttons(cardHead).map((b) => b.attrs["aria-label"] || b.textContent),
  tablist: tablist.attrs["aria-label"], beforeBody: drawer.children.indexOf(tablist) < drawer.children.indexOf(drawer.querySelector(".pui-card-content")), tabs: tabState(drawer),
  panel: [body(drawer).attrs.id, body(drawer).attrs["aria-labelledby"]], controls: tabs(drawer).map((n) => [n.attrs.id, n.attrs["aria-controls"] || null]),
  sections: sections(drawer), cls: s.frame.el.attrs.class,
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toast: s.frame.toasts.el.textContent.includes("Bruno"), beside: s.frame.toasts.el.classList.contains("is-beside-panel"), feed: Boolean(byName(s.frame.panel.el, "Feed, closed")) },
};
const widening = sectionOf(drawer, "Widening review");
const parts = {
  widening: { head: head(widening), table: table(widening), text: text(widening), copy: buttons(widening).filter((b) => b.textContent === "Copy").map((b) => b.attrs["aria-label"]) },
  groups: { head: head(sectionOf(drawer, "Groups")), table: table(sectionOf(drawer, "Groups")) },
  classes: { head: head(sectionOf(drawer, "Requirement classes")), table: table(sectionOf(drawer, "Requirement classes")),
    badges: all(sectionOf(drawer, "Requirement classes")).filter((n) => (n.attrs.class || "").startsWith("pui-badge")).map((n) => [n.textContent, n.attrs.class]) },
  secrets: { head: head(sectionOf(drawer, "Secrets")), table: table(sectionOf(drawer, "Secrets")) },
  system: { head: head(sectionOf(drawer, "System")), kv: sectionOf(drawer, "System").querySelector("dl").children.map(text) },
  holders: { head: head(sectionOf(drawer, "Holders of agent-chains")), table: table(sectionOf(drawer, "Holders of agent-chains")),
    marks: all(sectionOf(drawer, "Holders of agent-chains")).filter((n) => (n.attrs.class || "").startsWith("pui-badge")).map((n) => [n.textContent, n.attrs.class]),
    copy: named(sectionOf(drawer, "Holders of agent-chains"), "Copy").map((b) => b.attrs["aria-label"]) },
  lane: { text: text(sectionOf(drawer, "Quick conversation")), items: sectionOf(drawer, "Quick conversation").querySelectorAll("li").map((li) => li.textContent),
    copy: buttons(sectionOf(drawer, "Quick conversation")).map((b) => b.attrs["aria-label"]) },
  phones: { head: head(sectionOf(drawer, "Phones")), table: table(sectionOf(drawer, "Phones")),
    copy: named(sectionOf(drawer, "Phones"), "Copy").map((b) => b.attrs["aria-label"]), pair: named(sectionOf(drawer, "Phones"), "Pair a phone").length },
};

// every Copy hands its command to the page; Pair a phone; the tabs
for (const b of buttons(drawer).filter((b) => b.textContent === "Copy")) b.click();
named(drawer, "Pair a phone")[0].click();
for (const t of tabs(drawer)) t.click();
tabs(drawer)[2].focus();
press(tablist, "ArrowRight");
const focused = tabs(drawer).map((t) => document.activeElement === t);
press(tablist, "End");
const clicked = calls.splice(0);

// the same tab read again: the drawer stays, the tabs are the same nodes
const tabNode = tabs(drawer)[0];
s.set({ connections: CONNECTIONS });
const again = { same: s.frame.overlay.children[0] === drawer, tab: tabs(drawer)[0] === tabNode, sections: sections(drawer) };

// no widening waits: no section; no phone paired: the sentence and Pair a phone
s.set({ connections: { ...CONNECTIONS, widening: null, phones: [] } });
const phones = sectionOf(drawer, "Phones");
const emptied = { sections: sections(drawer), head: head(phones), table: Boolean(phones.querySelector("table")), text: text(phones), status: all(phones).some((n) => n.attrs && n.attrs.role === "status"),
  pair: named(phones, "Pair a phone").length };
named(phones, "Pair a phone")[0].click();
// a failed read: the failure and Try again, nothing older; the tabs stay
s.set({ connections: { ...CONNECTIONS, state: "error" } });
const failed = { text: text(body(drawer)), tables: drawer.querySelectorAll("table").length, sections: all(body(drawer)).filter((n) => n.tagName === "SECTION").length, tabs: tabState(drawer).length,
  alert: all(body(drawer)).some((n) => n.attrs && n.attrs.role === "alert") };
named(drawer, "Try again")[0].click();
s.set({ connections: { ...CONNECTIONS, state: "error", message: "The read failed: the service did not answer in time." } });
const message = text(body(drawer)).includes("The read failed: the service did not answer in time.");
const stateCalls = calls.splice(0);

byName(cardHead, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length, cls: s.frame.el.attrs.class };
s.set({ connections: CONNECTIONS });
const reopened = { overlay: s.frame.overlay.attrs.class, sections: sections(drawer) };
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
s.set({ connections: CONNECTIONS });
s.set({ connections: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, parts, clicked, focused, again, emptied, failed, message, stateCalls, afterClose, reopened, afterEscape, nulled, closes: calls }));
"""


@needs_node
def test_on_a_computer_the_control_room_stands_in_the_wide_drawer_as_the_board_draws_it(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"]["overlay"] == "wb-scr-overlay" and o["before"]["hidden"] is True, "nothing is open before the tab is set"
    assert "wb-scr-20-desk" in o["before"]["cls"] and "wb-scr-18-room" not in o["before"]["cls"]
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-wide" and d["hidden"] is False and d["holds"], "the control room stands in the 700 px drawer"
    assert d["region"] == "Control room, Connections" and d["role"] == "region" and d["title"] == "Control room"
    assert d["head"] == ["Close"]
    assert d["tablist"] == "Control room" and d["beforeBody"], "the tabs stand between the head and the body"
    assert d["tabs"] == [["Skills", "false", "-1", None], ["Costs", "false", "-1", None], ["Connections", "true", "0", None]], "selected, never the current page"
    assert d["controls"][2][1] == d["panel"][0] and d["panel"][1] == d["controls"][2][0], "the open tab controls the tab panel, which it labels"
    assert d["controls"][0][1] is None and d["controls"][1][1] is None
    assert d["sections"] == SECTIONS, "the sections in the board's order"
    assert "wb-scr-18-room" in d["cls"].split(), "the room's mark: the toasts stand left of the 700 px drawer (the rule is SCREEN-18's, shared by the three tabs)"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"], "the building's chrome stays around the drawer"
    assert c["toast"] and c["beside"], "Bruno's decision toast stays, beside the drawer"
    assert c["feed"], "the feed stays closed along the foot"


@needs_node
def test_the_tab_draws_every_section_of_the_board(tmp_path):
    p = node(tmp_path, DESK)["parts"]
    w = p["widening"]
    assert w["head"] == ["Widening review", "2"]
    assert w["table"]["cols"] == ["Place", "Channel", "Group", "Meaning"] and w["table"]["caption"] == "Widening review"
    assert w["table"]["rows"] == [["Telegram", "messaging", "approve-effect-send, for the profile owner", "approves an effect that sends"],
                                  ["The page", "page", "agent-chains, for the page", "lets the page start a chain of agents"]]
    assert "It is accepted in the terminal." in w["text"]
    assert "openhora accept-config --widen --project northwind-site --widening-sha256 9d2c41ab" in w["text"]
    assert w["copy"] == ["Copy the command for the widening review"]

    g = p["groups"]
    assert g["head"] == ["Groups", "4"] and g["table"]["cols"] == ["Group", "Channel", "Meaning", "Notice"]
    assert g["table"]["rows"] == [["release", "page, messaging", "lets a held task go", "-"], ["approve-effect-send", "messaging", "approves an effect that sends", "widening not accepted"],
                                  ["agent-chains", "page, mcp", "lets a starter begin a chain", "-"], ["interpret", "messaging", "lets a line reach the interpreter", "-"]]

    k = p["classes"]
    assert k["head"] == ["Requirement classes", "3"] and k["table"]["cols"] == ["Class", "Provider", "Found", "Note", "Skills that need it"]
    assert k["table"]["rows"] == [["generator:image", "provider-one", "found", "ready", "build-page, write-post"],
                                  ["publisher:chat", "provider-two", "missing", "no key found", "write-post"],
                                  ["integration:issue-tracker", "-", "missing", "no integration set", "build-page"]]
    assert [b for b in k["badges"] if b[0] in ("found", "missing")] == [["found", "pui-badge pui-soft pui-success"], ["missing", "pui-badge pui-soft pui-error"],
                                                                        ["missing", "pui-badge pui-soft pui-error"]]

    s = p["secrets"]
    assert s["head"] == ["Secrets", "2"] and s["table"]["caption"] == "Secrets by name; a value is never shown"
    assert s["table"]["rows"] == [["main-key", "found", "environment"], ["team-plan", "found", "credentials folder"]]

    assert p["system"]["head"] == ["System"]
    assert p["system"]["kv"] == ["Eval image", "present matches the evidence", "Platform", "macOS, arm64", "Start verdicts", "ok", "Warnings", "1: the sources folder is not set"]

    h = p["holders"]
    assert h["head"] == ["Holders of agent-chains"] and h["table"]["cols"] == ["Starter", "Holds agent-chains", "Command"]
    assert [r[:2] for r in h["table"]["rows"]] == [["the terminal starter", "holds"], ["the page starter", "does not hold"], ["the MCP mode starter", "does not hold"],
                                                  ["owner profile", "holds"], ["weekly-digest routine", "does not hold"]]
    assert [r[2] for r in h["table"]["rows"]] == ["-", "openhora grant agent-chains --starter page --project northwind-siteCopy",
                                                 "openhora grant agent-chains --starter mcp --project northwind-siteCopy", "-",
                                                 "openhora grant agent-chains --starter weekly-digest --project northwind-siteCopy"]
    assert h["marks"][:2] == [["holds", "pui-badge pui-soft pui-theme"], ["does not hold", "pui-badge pui-outline pui-muted"]]
    assert h["copy"] == ["Copy the command for the page", "Copy the command for the MCP mode", "Copy the command for weekly-digest"]

    lane = p["lane"]
    for words in ("Quick conversation", "not measured", "The quick conversation does not answer yet.", "Cause: the route’s text changed since you accepted it.",
                  "provider-one", "example-model-a", "What leaves the platform, kind by kind:", "The route keeps requests for 30 days.",
                  "Turn it off for the whole project", "openhora lane-off --project northwind-site"):
        assert words in lane["text"], words
    assert len(lane["items"]) == 3 and lane["copy"] == ["Copy: Turn it off for the whole project"]

    ph = p["phones"]
    assert ph["head"] == ["Phones", "2"] and ph["table"]["cols"] == ["Label", "Paired", "Last activity", "Expires", "State", "Command"]
    assert [r[:5] for r in ph["table"]["rows"]] == [["Dana's phone", "30 Nov 09:12", "30 Nov 10:40", "30 Nov 21:12", "active"],
                                                   ["Tablet", "29 Nov 18:03", "29 Nov 18:20", "30 Nov 06:03", "expired"]]
    assert ph["copy"] == ["Copy the revoke command for Dana's phone", "Copy the revoke command for the tablet"] and ph["pair"] == 1


@needs_node
def test_the_controls_do_what_the_board_says(tmp_path):
    o = node(tmp_path, DESK)
    assert o["clicked"] == [
        "copy openhora accept-config --widen --project northwind-site --widening-sha256 9d2c41ab07f3e5c8d61b0a74e92f38c5b1d7a60e4f2c9b8837a5d1e06c3f4b92",
        "copy openhora grant agent-chains --starter page --project northwind-site",
        "copy openhora grant agent-chains --starter mcp --project northwind-site",
        "copy openhora grant agent-chains --starter weekly-digest --project northwind-site",
        "copy openhora lane-off --project northwind-site",
        "copy openhora revoke-device dana-phone",
        "copy openhora revoke-device tablet",
        "pair", "tab skills", "tab costs", "tab skills",
    ], "each Copy hands its command to the page, Pair a phone opens the pairing, Skills and Costs open their tabs, Connections stays"
    assert o["focused"] == [True, False, False], "the right arrow from the last tab goes to the first and opens it, as on the Skills and Costs tabs"
    assert o["again"] == {"same": True, "tab": True, "sections": SECTIONS}


@needs_node
def test_the_states_of_the_tab(tmp_path):
    o = node(tmp_path, DESK)
    e = o["emptied"]
    assert e["sections"] == SECTIONS[1:], "no widening waits: no review section"
    assert e["head"] == ["Phones"] and e["table"] is False and e["status"], "no phone paired: no table and no count"
    assert "No phone is paired." in e["text"] and e["pair"] == 1
    f = o["failed"]
    assert f["text"] == "This could not be read.Try again" and f["alert"], "a failed read says so with Try again"
    assert f["tables"] == 0 and f["sections"] == 0, "and shows nothing older, never the empty state"
    assert f["tabs"] == 3, "the tabs stay"
    assert o["message"], "the service's message is shown when it gives one"
    assert o["stateCalls"] == ["pair", "retry"]
    assert o["afterClose"]["hidden"] is True and o["afterClose"]["kids"] == 0 and "wb-scr-18-room" not in o["afterClose"]["cls"].split()
    assert o["reopened"] == {"overlay": "wb-scr-overlay is-wide", "sections": SECTIONS}
    assert o["afterEscape"] == {"hidden": True} and o["nulled"] == {"hidden": True}
    assert o["closes"] == ["close", "close", "close"], "Close, Escape and a null model each close it once"


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, agentLook, handlers: { onClose: () => calls.push("close"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } } });
dressPhone(s.frame);
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"] };
s.set({ connections: CONNECTIONS });
const opened = {
  label: sheet.attrs["aria-label"], full: sheet.classList.contains("is-full"), inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"],
  title: s.panel.el.querySelector("h2").textContent, tabs: tabState(s.panel.el), sections: sections(s.panel.el),
  grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  shell: s.frame.shell.el.classList.contains("is-sheet-full"), overlay: s.frame.overlay.hidden, bar: s.frame.shell.el.textContent.includes("Northwind site"),
  cls: s.frame.el.attrs.class, view: s.frame.shell.sheet.content().view,
};
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shell: s.frame.shell.el.classList.contains("is-sheet-full") };
s.set({ connections: CONNECTIONS });
const again = { label: sheet.attrs["aria-label"] };
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, closed, again, escaped, calls }));
"""


@needs_node
def test_on_the_phone_the_control_room_fills_the_sheet_at_full(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line"
    p = o["opened"]
    assert p["label"] == "Control room, full" and p["full"] and p["inSheet"] and p["shell"], "the control room fills the sheet at full, the world inert"
    assert p["region"] == "Control room, Connections" and p["title"] == "Control room"
    assert p["tabs"] == [["Skills", "false", "-1", None], ["Costs", "false", "-1", None], ["Connections", "true", "0", None]]
    assert p["view"] == "control-room", "the position is kept under the name the three tabs share"
    assert p["sections"] == SECTIONS
    assert p["grips"] == ["Panel size, full"], "one handle, the sheet's"
    assert p["overlay"] is True and p["bar"], "nothing over the column, the icon bar stays"
    assert p["cls"] == "wb-scr-phone wb-scr-20-phone"
    assert o["closed"] == {"label": "Feed, one line", "shell": False}
    assert o["again"] == {"label": "Control room, full"} and o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["close", "sheet", "close", "sheet"]


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-control_connections.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  const nodes = [...f.el.walk()];
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: nodes.some((n) => n.attrs && n.attrs.class === `ground is-${id.endsWith("-p") ? "phone" : "desk"}`),
    panel: nodes.some((n) => n.attrs && n.attrs.role === "region" && n.attrs["aria-label"] === "Control room, Connections"),
    text: ["Widening review", "Requirement classes", "Holders of agent-chains", "Quick conversation", "Pair a phone"].every((w) => f.el.textContent.includes(w)),
    toast: nodes.some((n) => n.attrs && n.attrs["aria-label"] === "Decisions waiting" && n.textContent.includes("Bruno")) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s20-c", "s20-p"]
    assert o["s20-c"]["caption"] == "1440 px, default" and o["s20-p"]["caption"] == "390 px, default"
    assert o["s20-c"]["cls"].startswith("wb-scr-desk") and o["s20-p"]["cls"].startswith("wb-scr-phone")
    for frame in o.values():
        assert frame["ground"] and frame["panel"] and frame["text"], "each frame draws the control room over the caller's backdrop"
    assert o["s20-c"]["toast"], "the computer frame keeps Bruno's toast"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../dom.js", "../blocks/place-panel.js", "../blocks/table.js", "../blocks/cells.js", "../blocks/tip.js",
                                                   "../blocks/guide.js", "../blocks/children.js", "./control_skills-room.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll", "api.js", "transport.js", "token.js"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-20 Control room, Connections tab --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.strip() and body.endswith("}\n\n\n"), "the section has rules and ends with its two blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-20-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line



SYSTEM_WRAP = COMMON + r"""
const s = createScreen({ layout: "desk", backdrop, handlers: {}, agentLook });
const long = "/opt/homebrew/opt/python@3.15/bin/python3 cannot read the secret store; ghcr.io/example/openhora-eval@sha256:" + "b".repeat(64);
s.set({ connections: { ...CONNECTIONS, system: { ...CONNECTIONS.system, image: { word: "present", tone: "success", note: long },
  verdicts: { word: "3 not ok", tone: "error", note: long } } } });
const dl = sectionOf(s.panel.el, "System").querySelector("dl");
const values = dl.children.filter((n) => n.tagName === "DD").map((dd) => ({ kids: dd.children.map((c) => c.attrs ? c.attrs.class || "" : "#text"), text: text(dd) }));
console.log(JSON.stringify({ values }));
"""


@needs_node
def test_the_systems_long_notes_wrap_in_their_cell_so_the_drawer_never_scrolls_sideways(tmp_path):
    """F2 of the review: an eval image's digest and the start verdicts' sentences were muted spans under the value cell's nowrap, so the drawer body scrolled
    sideways (2018 px of content in a 687 px drawer). Board s20-c draws the tab with no horizontal scroll: the status is the screen's own wrapping span."""
    values = node(tmp_path, SYSTEM_WRAP)["values"]
    image, verdicts = values[0], values[2]
    for v in (image, verdicts):
        assert v["kids"] == ["wb-scr-20-status"], "the badge and its note are one span of the screen's own, the cell's only child"
        assert "cannot read the secret store" in v["text"] and v["text"].endswith("b" * 64), "the whole note is drawn, never cut"
    css = CSS.read_text(encoding="utf-8")
    found = re.findall(r"(?m)^\.wb-scr-20-status \{ (.*) \}$", css)
    assert len(found) == 1, "one rule for the status span"
    decl = {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in found[0].split(";") if d.strip())}
    assert decl.get("white-space") == "normal", "the span wraps inside a value cell whose own rule is nowrap"
    assert decl.get("overflow-wrap") == "anywhere", "a digest or a path with no space breaks inside the cell"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "control_connections", 'import { CONNECTIONS } from "@DEMO@/screen-control_connections.js";', '{ connections: CONNECTIONS }', '{ connections: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, desk_place="wb-scr-overlay is-wide", phone_place="full")


HOSTED_CLASS = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/control_connections.js";
import { CONNECTIONS } from "@DEMO@/screen-control_connections.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const out = {};
for (const frame of [createDesktopFrame({ backdrop }), createPhoneFrame({ backdrop })]) {
  const before = frame.el.attrs.class;
  const s = createScreen({ frame });
  s.set({ connections: CONNECTIONS });
  out[frame.el.attrs.class.split(" ")[0]] = { before, built: s.frame === frame, after: frame.el.attrs.class.split(" ").filter((c) => c.startsWith("wb-scr-20")) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_hosted_the_screen_puts_no_mark_of_its_own_on_the_hosting_frame(tmp_path):
    out = node(tmp_path, HOSTED_CLASS)
    assert set(out) == {"wb-scr-desk", "wb-scr-phone"}
    for layout, o in out.items():
        assert o["built"] and o["after"] == [], f"{layout}: the host's frame carries no wb-scr-20 class (only a frame the screen built does)"
