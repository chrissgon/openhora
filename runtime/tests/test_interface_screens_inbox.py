"""Tests of SCREEN-29, the inbox (interface/js/screens/inbox.js, its demo interface/demo/screen-inbox.js and its section of css/screens.css): the inbox
drawer (UB-02) composed over the building view's chrome as the boards s29-c and s29-p draw it, in the frame's right drawer on a computer and in the phone
shell's sheet at full on the phone; the groups, the expanded card and the rows; the controls (Close, the inbox icon, a row, the answer buttons) going out
through the handlers; and the frames the demo returns. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_inbox.py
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
import { frames } from "@DEMO@/screen-inbox.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const desk = drawn["s29-c"].el;
const phone = drawn["s29-p"].el;
const kids = (el) => Array.from(el.children).map((c) => c.attrs.class);
const drawerOf = (root) => root.querySelector("section[role=region][id]");
const read = (drawer) => ({
  name: drawer.attrs["aria-label"],
  title: drawer.querySelector("h2").textContent,
  badge: drawer.querySelector(".pui-badge").textContent,
  groups: Array.from(drawer.querySelectorAll("[role=heading]")).map((g) => g.textContent),
  cards: Array.from(drawer.querySelectorAll("article")).map((a) => a.attrs["aria-label"]),
  card: drawer.querySelector("article").textContent,
  exact: drawer.querySelector("article [tabindex]").textContent,
  buttons: Array.from(drawer.querySelector("article").querySelectorAll("button")).map((b) => [b.textContent, b.attrs.class]),
  rows: Array.from(drawer.querySelectorAll("li button")).map((b) => b.attrs["aria-label"]),
  close: drawer.querySelector("button[aria-label=Close]") !== null,
});
const deskOverlay = desk.querySelector(".wb-scr-overlay");
const inboxIcon = Array.from(desk.querySelector(".wb-scr-top").querySelectorAll("button")).find((b) => (b.attrs["aria-label"] || "").startsWith("Waiting for you"));
const sheet = Array.from(phone.querySelectorAll("section")).find((s) => s.attrs["aria-label"] === "Waiting for you, full") || null;
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  desk: { cls: desk.attrs.class, kids: kids(desk), overlay: deskOverlay.attrs.class, hidden: deskOverlay.hidden, drawer: read(drawerOf(deskOverlay)),
    inOverlay: deskOverlay.children[0] === drawerOf(desk), world: desk.querySelector(".ground").attrs.class,
    top: desk.querySelector(".wb-scr-top").textContent.includes("Northwind site"), follow: desk.querySelector(".wb-scr-follow").textContent.includes("Add the pricing page"),
    list: desk.querySelector(".wb-scr-list").textContent.includes("Bruno"), panel: desk.querySelector(".wb-scr-panel").textContent.includes("3 new"),
    icon: inboxIcon ? { controls: inboxIcon.attrs["aria-controls"], expanded: inboxIcon.attrs["aria-expanded"], label: inboxIcon.attrs["aria-label"] } : null,
    drawerId: drawerOf(desk).attrs.id, toasts: desk.textContent.includes("Answer") },
  phone: { kids: kids(phone), full: phone.querySelector(".wb-blk-phone") === null ? null : phone.children[0].classList.contains("is-sheet-full"),
    sheet: sheet !== null, drawer: read(drawerOf(phone)), inSheet: sheet !== null && sheet.contains(drawerOf(phone)),
    world: phone.querySelector(".ground").attrs.class, follow: phone.textContent.includes("Add the pricing page"),
    spend: phone.textContent.includes("$2.41 today"), name: phone.textContent.includes("Northwind site"),
    overlayHidden: phone.querySelector(".wb-scr-overlay").hidden },
}));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s29-c", "s29-p"]
    assert out["captions"] == ["1440 px, default", "390 px, default"]


BOARD_DRAWER = {
    "name": "Waiting for you, 4 decisions", "title": "Waiting for you", "badge": "4",
    "groups": ["Northwind site", "Harbor app", "Atlas docs"],
    "cards": ["effect from Bruno in Northwind site"],
    "exact": "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing",
    "rows": ["question, Which plans go on the pricing page?, Northwind site, 3 minutes", "review, Review the release notes for 2.4, Harbor app, 2 hours",
             "plan, Move the guides to the new layout, Atlas docs, 25 minutes"],
    "close": True,
}


def check_drawer(drawer: dict) -> None:
    for key, value in BOARD_DRAWER.items():
        assert drawer[key] == value, key
    for words in ("effect", "Bruno", "1 h", "Post the pricing launch on Telegram", "Exact content"):
        assert words in drawer["card"], words
    assert [b[0] for b in drawer["buttons"]] == ["Reject", "Approve"], "Reject outline first, Approve solid at the right end"
    assert "pui-outline" in drawer["buttons"][0][1] and "pui-solid" in drawer["buttons"][1][1]


@needs_node
def test_on_a_computer_the_inbox_stands_in_the_right_drawer_over_the_building_view(tmp_path):
    desk = node(tmp_path, FRAMES)["desk"]
    assert desk["cls"] == "wb-scr-desk has-follow has-panel", "the follow bar is drawn and the feed is closed"
    assert desk["kids"][:4] == ["wb-scr-world", "wb-scr-top", "wb-scr-follow", "wb-scr-list"] and desk["kids"][-2:] == ["wb-scr-panel", "wb-scr-overlay is-drawer"]
    assert desk["overlay"] == "wb-scr-overlay is-drawer" and not desk["hidden"] and desk["inOverlay"]
    assert desk["world"] == "ground is-desk", "the world is the caller's backdrop"
    assert desk["top"] and desk["follow"] and desk["list"] and desk["panel"], "the chrome stays as the building view draws it"
    check_drawer(desk["drawer"])
    assert desk["icon"] == {"controls": desk["drawerId"], "expanded": "true", "label": "Waiting for you, 4 decisions"}, "the inbox icon shows the drawer open"
    assert not desk["toasts"], "the board draws no decision toast"


@needs_node
def test_on_the_phone_the_inbox_fills_the_sheet_at_full_under_the_icon_bar(tmp_path):
    phone = node(tmp_path, FRAMES)["phone"]
    assert phone["full"] is True and phone["sheet"] and phone["inSheet"], "the drawer opens in the sheet at full"
    check_drawer(phone["drawer"])
    assert phone["world"] == "ground is-phone" and phone["spend"] and phone["name"], "the icon bar and the spend row stay"
    assert not phone["follow"], "the board draws no follow bar on the phone"
    assert phone["overlayHidden"], "nothing else stands over the column"


CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/inbox.js";
import { model } from "@DEMO@/screen-inbox.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const log = [];
const handlers = { inbox: {
  onOpen: () => log.push("open"), onClose: () => log.push("close"), onOpenItem: (id) => log.push(`item ${id}`),
  onAnswer: (id, value) => log.push(`answer ${id} ${value}`), onRetry: () => log.push("retry"), agentHref: (agent) => `#agent/${agent}`,
} };
const press = (root, words) => Array.from(root.querySelectorAll("button")).find((b) => b.textContent === words || b.attrs["aria-label"] === words).click();

const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(desk.frame, { top: { ...CHROME.top, inboxOpen: true }, toasts: { ...CHROME.toasts, items: [] } });
desk.set(model());
const overlay = desk.frame.overlay;
const link = overlay.querySelector("article a").attrs.href;
press(overlay, "Approve");
press(overlay, "Reject");
Array.from(overlay.querySelectorAll("li button"))[1].click();
const before = overlay.children.length;
press(overlay, "Close");
const afterClose = { hidden: overlay.hidden, kids: overlay.children.length };
const icon = Array.from(desk.frame.top.el.querySelectorAll("button")).find((b) => (b.attrs["aria-label"] || "").startsWith("Waiting for you"));
icon.click();
desk.set(model());
const reopened = overlay.children.length;
icon.click();
const iconClosed = overlay.hidden;
desk.set(model());
desk.set({ ...model(), open: false });
const quietClose = overlay.hidden;
const deskLog = log.splice(0);

const states = {};
for (const state of ["loading", "error"]) {
  desk.set({ open: true, inbox: { state, items: [], chosen: "northwind-site", now: new Date() } });
  states[state] = { name: desk.inbox.el.attrs["aria-label"], text: desk.inbox.el.textContent };
}
press(overlay, "Try again");
desk.set({ open: true, inbox: { state: "ready", items: [], chosen: "northwind-site", now: new Date() } });
states.empty = { name: desk.inbox.el.attrs["aria-label"], text: desk.inbox.el.textContent };
const stateLog = log.splice(0);

const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
dressPhone(phone.frame);
phone.set(model());
const shell = phone.frame.shell;
const fullBefore = shell.el.classList.contains("is-sheet-full");
press(shell.el.querySelector("article"), "Approve");
press(shell.el.querySelector("[role=region][id]"), "Close");
const sheetName = () => shell.sheet.el.attrs["aria-label"];
const phoneClosed = { full: shell.el.classList.contains("is-sheet-full"), sheet: sheetName() };
shell.bar.buttons.inbox.click();
phone.set(model());
const phoneReopened = shell.el.classList.contains("is-sheet-full") && sheetName() === "Waiting for you, full";
shell.bar.buttons.inbox.click();
const phoneIconClosed = sheetName() !== "Feed, one line";
const phoneLog = log.splice(0);
console.log(JSON.stringify({ link, before, afterClose, reopened, iconClosed, quietClose, deskLog, states, stateLog, fullBefore, phoneClosed, phoneReopened,
  phoneIconClosed, phoneLog, parts: [phone.frame.follow, phone.frame.rail, phone.frame.toasts].map((p) => p === null) }));
"""


@needs_node
def test_the_controls_go_out_through_the_handlers_and_close_the_drawer(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["link"] == "#agent/bruno", "the agent's name links to its drawer (SCREEN-4)"
    assert out["before"] == 1 and out["afterClose"] == {"hidden": True, "kids": 0}, "Close takes the drawer away"
    assert out["reopened"] == 1 and out["iconClosed"] and out["quietClose"]
    assert out["deskLog"] == ["answer 41 approved", "answer 41 rejected", "item 51", "close", "open", "close"], \
        "the answers, a row (it opens that decision's card), Close, the icon while closed (open) and while open (close); a model with open false is not echoed"
    assert out["fullBefore"] and out["phoneClosed"] == {"full": False, "sheet": "Feed, one line"} and out["phoneReopened"] and not out["phoneIconClosed"]
    assert out["phoneLog"] == ["answer 41 approved", "close", "open", "close"], "on the phone Close and the icon bring the sheet down and tell the caller once"
    assert out["parts"] == [True, True, True], "the phone board draws no follow bar, no agents' row and no toasts"


@needs_node
def test_the_drawer_draws_its_loading_error_and_empty_states(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["states"]["loading"]["name"] == "Waiting for you, loading" and "Loading the projects..." in out["states"]["loading"]["text"]
    assert out["states"]["error"]["name"] == "Waiting for you, the decisions could not be read" and "Try again" in out["states"]["error"]["text"]
    assert out["stateLog"] == ["retry"]
    assert out["states"]["empty"]["name"] == "Waiting for you, 0 decisions" and "Nothing waits for you." in out["states"]["empty"]["text"]


FOCUS = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-inbox.js";
const backdrop = () => document.createElement("div");
const desk = frames({ backdrop })["s29-c"].el;
const overlay = desk.querySelector(".wb-scr-overlay");
const icon = Array.from(desk.querySelector(".wb-scr-top").querySelectorAll("button")).find((b) => (b.attrs["aria-label"] || "").startsWith("Waiting for you"));
const closeOf = () => Array.from(overlay.querySelectorAll("button")).find((b) => b.attrs["aria-label"] === "Close");
const state = () => ({ expanded: icon.attrs["aria-expanded"], hidden: overlay.hidden });
const out = { start: state() };
// Close, with the focus in the drawer: the drawer goes, the icon says it is closed and takes the focus back
let close = closeOf();
close.focus();
close.click();
out.closed = { ...state(), focus: document.activeElement === icon };
// the icon opens it again: the demo sets the top bar open and draws the drawer
icon.click();
out.reopened = state();
// a row of the list opened it: the focus goes back to that row
const row = document.createElement("button");
const asked = [];
const plain = row.focus.bind(row);
row.focus = (opts) => { asked.push(opts || null); plain(); };
icon.click();
row.focus();
icon.click();
close = closeOf();
close.focus();
close.click();
out.row = { ...state(), focus: document.activeElement === row };
out.how = asked[asked.length - 1];
// the icon pressed while the drawer is open: the focus stays on the icon
icon.click();
icon.focus();
icon.click();
out.toggled = { ...state(), focus: document.activeElement === icon };
console.log(JSON.stringify(out));
"""


@needs_node
def test_on_a_computer_the_inbox_icon_follows_the_drawer_and_closing_gives_the_focus_back(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["start"] == {"expanded": "true", "hidden": False}, "the board draws the drawer open and the icon says so"
    assert out["closed"] == {"expanded": "false", "hidden": True, "focus": True}, "Close: the icon says closed and takes the focus back"
    assert out["reopened"] == {"expanded": "true", "hidden": False}, "the icon opens the drawer and says it is open"
    assert out["row"] == {"expanded": "false", "hidden": True, "focus": True}, "the focus goes back to what opened the drawer"
    assert out["toggled"] == {"expanded": "false", "hidden": True, "focus": True}, "the icon closes the drawer and keeps the focus"
    assert out["how"] == {"preventScroll": True}, "the focus given back scrolls nothing: the opener can be the world's own element"


def test_its_section_of_the_stylesheet_is_present_and_keeps_the_rules():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-29 Inbox --- \*/\n(.*?)(?=^/\* --- |\Z)", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with two blank lines"
    for line in (ln for ln in re.sub(r"/\*.*?\*/", "", body, flags=re.S).splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-29-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
    assert ".wb-blk" not in body


def test_the_screen_module_names_no_block_class_and_reaches_no_service():
    text = (INTERFACE / "js" / "screens" / "inbox.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    for word in ("wb-blk", "fetch(", "api.js", "transport.js", "token.js", "localStorage", "sessionStorage"):
        assert word not in text, word
    demo = (DEMO / "screen-inbox.js").read_text(encoding="utf-8")
    assert demo.startswith("// @ts-check") and "export function frames" in demo
    for domain in re.findall(r"https?://([^/\s\"]+)", demo):
        assert domain.endswith(".example"), domain


PHONE_ICON = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-inbox.js";
const el = frames({ backdrop: () => document.createElement("div") })["s29-p"].el;
const icon = Array.from(el.querySelectorAll("button")).find((b) => (b.attrs["aria-label"] || "").startsWith("Waiting for you"));
const sheet = el.querySelector(".wb-blk-psheet");
const out = { start: [icon.attrs["aria-expanded"], sheet.attrs["aria-label"]] };
icon.click();
out.closed = [icon.attrs["aria-expanded"], sheet.attrs["aria-label"]];
icon.click();
out.reopened = [icon.attrs["aria-expanded"], sheet.attrs["aria-label"]];
console.log(JSON.stringify(out));
"""


@needs_node
def test_on_the_phone_the_icon_bars_inbox_icon_follows_the_sheet(tmp_path):
    out = node(tmp_path, PHONE_ICON)
    assert out["start"][0] == "true" and out["start"][1].startswith("Waiting for you"), "the inbox fills the sheet: its icon says it is open (R2-3)"
    assert out["closed"] == ["false", "Feed, one line"], "the icon pressed while it is open closes the inbox, and the icon says so"
    assert out["reopened"][0] == "true"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "inbox", 'import { model } from "@DEMO@/screen-inbox.js";', 'model()', '{ ...model(), open: false }', "s.inbox.el",
                 '{ inbox: { onClose: () => calls.push("close") } }')
    check_hosted(out, phone_place="full")


@needs_node
def test_the_screen_passes_the_hosted_element_to_the_drawer(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/inbox.js";
import { model } from "@DEMO@/screen-inbox.js";
const frame = createDesktopFrame({ backdrop: () => document.createElement("div") });
const card = document.createElement("section");
const asked = [];
const s = createScreen({ frame, handlers: { inbox: { hosted: (id) => { asked.push(id); return card; } } } });
s.set(model());
console.log(JSON.stringify({ asked, inDrawer: s.inbox.el.contains(card), inOverlay: frame.overlay.contains(card), id: s.id === s.inbox.el.attrs.id,
  answers: s.inbox.el.querySelectorAll("button").filter((b) => b.textContent === "Approve this content").length }));
""".replace("@DEMO@", DEMO.as_uri()))
    assert len(out["asked"]) == 1 and out["inDrawer"] and out["inOverlay"], "the live page's card stands in the expanded slot of the hosted drawer"
    assert out["answers"] == 0 and out["id"], "no answer button of the drawer's own; the drawer's id is returned for the host's inbox icon"
