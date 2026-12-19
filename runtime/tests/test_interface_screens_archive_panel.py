"""Tests of SCREEN-13, the Archive panel (interface/js/screens/archive_panel.js), its demo (interface/demo/screen-archive_panel.js) and its section of
interface/css/screens.css: on a computer the place panel (UB-18) with the Archive view in the frame's right drawer over the building's chrome, the toast
shifted left of it; on the phone the same panel in the phone shell's bottom sheet at full; the head (Archive, New source, Close), Sources with its count,
Search sources and the four sources with their status and last activity as the boards s13-c and s13-p draw them; a row opening its source, New source,
the search filtering in the page and kept across a redraw, Close and Escape closing the panel, a failed read and Try again; the frames the demo returns
with their captions. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_archive_panel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "archive_panel.js"

ROWS = ["brand-guide, file, ok, 28 Nov", "pricing-notes, mail, ok, stale, 27 Nov", "launch-plan, notion, ok, 30 Nov", "team-drive, drive, missing, 20 Nov"]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/archive_panel.js";
import { frames, ARCHIVE } from "@DEMO@/screen-archive_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = (root) => [...root.walk()].filter((n) => n !== root && n.attrs);
const byName = (root, name) => all(root).find((n) => n.attrs["aria-label"] === name) || null;
const buttons = (root) => all(root).filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).find((b) => b.textContent === word);
const rows = (root) => all(root).filter((n) => n.tagName === "LI" && n.children[0] && n.children[0].attrs["data-id"]);
const shown = (root) => rows(root).filter((li) => !li.hidden).map((li) => li.children[0].attrs["aria-label"]);
const head = (root) => root.querySelector("h3").textContent;
const type = (root, text) => { const input = root.querySelector("input"); input.value = text; input.listeners.input.forEach((fn) => fn({})); };
const val = (root) => { const i = root.querySelector("input"); return i.value || i.attrs.value || ""; };   // what was typed, else the value it was drawn with
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onNewSource: () => calls.push("new"), onOpenSource: (id) => calls.push(`open ${id}`),
  onSearch: (q) => calls.push(`search ${q}`), onRetry: () => calls.push("retry") };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, shifted: true } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden };
s.set({ archive: ARCHIVE });
const drawer = s.frame.overlay.children[0];
const input = drawer.querySelector("input");
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, head: buttons(drawer.children[0]).map((b) => b.attrs["aria-label"] || b.textContent),
  sections: all(drawer).filter((n) => n.tagName === "SECTION").map((n) => n.attrs["aria-label"]), count: head(drawer),
  search: [input.attrs.type, input.attrs.placeholder, input.attrs["aria-label"]], rows: shown(drawer),
  badges: rows(drawer).map((li) => li.children[0].querySelectorAll(".pui-badge").map((b) => [b.textContent, b.attrs.class])),
  removed: named(drawer, "Removed") !== undefined, back: drawer.textContent.includes("Back to"),
  order: s.el.children.map((c) => c.attrs.class),
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toasts: s.frame.toasts.el.classList.contains("is-beside-panel"), toastText: s.frame.toasts.el.textContent, panel: s.frame.el.attrs.class },
};
byName(drawer, ROWS[0]).click();
named(drawer, "New source").click();
type(drawer, "pricing");
const searched = { count: head(drawer), rows: shown(drawer) };
// a redraw that brings no query keeps the person's search
s.set({ archive: { ...ARCHIVE, added: "launch-plan", sources: ARCHIVE.sources.map((x) => (x.id === "launch-plan" ? { ...x, isNew: true } : x)) } });
const kept = { same: s.frame.overlay.children[0] === drawer, value: val(drawer), count: head(drawer), rows: shown(drawer),
  added: drawer.textContent.includes("Source added: launch-plan.") };
type(drawer, "brand kit");
const noMatch = { count: head(drawer), rows: shown(drawer), text: drawer.textContent.includes("No source matches “brand kit”.") };
named(drawer, "Clear search").click();
const cleared = { count: head(drawer), rows: shown(drawer).length, value: drawer.querySelector("input").value };
byName(drawer, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length };
// opened again: the search starts empty, then Escape closes it
s.set({ archive: ARCHIVE });
const reopened = { count: head(s.panel.el), value: val(s.panel.el) };
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
// writes withheld: no New source, and a row still opens its source
s.set({ archive: { ...ARCHIVE, canWrite: false } });
const withheld = { newSource: named(s.panel.el, "New source") !== undefined, close: byName(s.panel.el, "Close") !== null };
byName(s.panel.el, ROWS[3]).click();
// a failed read: the failure notice and Try again, no list
s.set({ archive: { state: "error", error: "The read failed: the service did not answer in time." } });
const failed = { text: s.panel.el.textContent, rows: rows(s.panel.el).length };
named(s.panel.el, "Try again").click();
s.set({ archive: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, calls, searched, kept, noMatch, cleared, afterClose, reopened, afterEscape, withheld, failed, nulled }));
""".replace("ROWS", str(ROWS))


@needs_node
def test_on_a_computer_the_archive_stands_in_the_right_drawer_over_the_chrome(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"overlay": "wb-scr-overlay", "hidden": True}, "nothing is open before the Archive is set"
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-drawer" and d["hidden"] is False and d["holds"], "the panel stands in the frame's right drawer"
    assert d["region"] == "Archive" and d["role"] == "region" and d["title"] == "Archive"
    assert d["head"] == ["New source", "Close"], "the head holds the title, New source and Close"
    assert d["sections"] == ["Sources"] and d["count"] == "Sources4"
    assert d["search"] == ["search", "Search sources", "Search sources"]
    assert d["rows"] == ROWS, "the four sources in the board's order, with type, status, stale and date"
    assert d["badges"] == [
        [["ok", "pui-badge pui-soft pui-success"]],
        [["ok", "pui-badge pui-soft pui-success"], ["stale", "pui-badge pui-soft pui-muted"]],
        [["ok", "pui-badge pui-soft pui-success"]],
        [["missing", "pui-badge pui-soft pui-error"]],
    ]
    assert not d["removed"] and not d["back"], "the board draws no Removed row and no Back"
    assert d["order"][0] == "wb-scr-world" and d["order"][-1] == "wb-scr-overlay is-drawer"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"], "the top bar, the follow bar, the list and the rail stay"
    assert c["toasts"] and "Bruno" in c["toastText"], "the toast stands left of the open drawer"
    assert c["panel"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot"
    assert o["calls"][:3] == ["open brand-guide", "new", "search pricing"], "a row opens its source, New source its view, and the search is heard"
    assert o["searched"] == {"count": "Sources1 of 4", "rows": [ROWS[1]]}, "the search filters in the page"
    assert o["kept"] == {"same": True, "value": "pricing", "count": "Sources1 of 4", "rows": [ROWS[1]], "added": True}, "a redraw keeps the search"
    assert o["noMatch"] == {"count": "Sources0 of 4", "rows": [], "text": True}
    assert o["cleared"] == {"count": "Sources4", "rows": 4, "value": ""}, "Clear search puts the whole list back"
    assert o["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0}, "Close goes back to the building"
    assert o["reopened"] == {"count": "Sources4", "value": ""}, "opened again, the search starts empty"
    assert o["afterEscape"] == {"hidden": True}, "Escape closes the drawer"
    assert o["withheld"] == {"newSource": False, "close": True}, "New source is not drawn when writes are withheld"
    assert "The read failed: the service did not answer in time." in o["failed"]["text"] and o["failed"]["rows"] == 0
    assert o["calls"][3:] == ["search brand kit", "search ", "close", "close", "open team-drive", "retry", "close"], \
        "each close is told once, a withheld Archive still opens a source, and a null Archive closes the panel"
    assert o["nulled"] == {"hidden": True}


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), onOpenSource: (id) => calls.push(`open ${id}`),
  frame: { phone: { onSheetClose: () => calls.push("sheet") } } }, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"] };
s.set({ archive: ARCHIVE });
const opened = {
  label: sheet.attrs["aria-label"], full: sheet.classList.contains("is-full"), shellFull: s.frame.shell.el.classList.contains("is-sheet-full"),
  inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"], title: s.panel.el.querySelector("h2").textContent,
  head: buttons(s.panel.el).filter((b) => ["New source", "Close"].includes(b.attrs["aria-label"] || b.textContent)).map((b) => b.attrs["aria-label"] || b.textContent),
  count: head(s.panel.el), rows: shown(s.panel.el),
  grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  overlay: s.frame.overlay.hidden, toasts: s.frame.toasts.el.children.length, rail: s.frame.rail.rail.classList.contains("is-row"),
  follow: s.frame.shell.el.textContent.includes("Add the pricing page"),
};
byName(s.panel.el, ROWS[2]).click();
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shown: !s.panel.el.parent.hidden };
s.set({ archive: ARCHIVE });
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, closed, escaped, calls }));
""".replace("ROWS", str(ROWS))


@needs_node
def test_on_the_phone_the_archive_opens_in_the_sheet_at_full(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line", "before the Archive opens the sheet holds the feed's line"
    p = o["opened"]
    assert p["label"] == "Archive, full" and p["full"] and p["shellFull"] and p["inSheet"], "the panel is in the shell's sheet at full, the world inert"
    assert p["region"] == "Archive" and p["title"] == "Archive" and p["head"] == ["New source", "Close"]
    assert p["count"] == "Sources4" and p["rows"] == ROWS
    assert p["grips"] == ["Panel size, full"], "one handle, the sheet's"
    assert p["overlay"] is True, "nothing stands over the column"
    assert p["toasts"] == 0, "the phone board shows no toast"
    assert p["rail"] and p["follow"], "the agents' row and the follow bar stay"
    assert o["closed"] == {"label": "Feed, one line", "shown": False}, "Close brings the sheet back to the feed's line"
    assert o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["open launch-plan", "close", "sheet", "close", "sheet"], "a row opens its source; each close is told once, and the page's sheet handler hears it"



# The review's fix on the phone: a close leaves the focus on the sheet's handle, never on a control of the hidden sheet.
PHONE_FOCUS = COMMON + r"""
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const s = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet;
s.set({ archive: ARCHIVE });
const close = byName(s.panel.el, "Close");
close.focus();
bubble(close, "Escape");
const escaped = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
s.set({ archive: ARCHIVE });
byName(s.panel.el, "Close").focus();
byName(s.panel.el, "Close").click();
const clicked = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
console.log(JSON.stringify({ escaped, clicked }));
"""


@needs_node
def test_on_the_phone_a_close_gives_the_focus_to_the_sheet_s_handle(tmp_path):
    o = node(tmp_path, PHONE_FOCUS)
    assert o["escaped"] == {"label": "Feed, one line", "onGrip": True}, "Escape closes the sheet and the focus stands on its handle"
    assert o["clicked"] == {"label": "Feed, one line", "onGrip": True}, "Close too"

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-archive_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  const nodes = [...f.el.walk()].filter((n) => n.attrs);
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: nodes.some((n) => n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    archive: nodes.some((n) => n.tagName === "SECTION" && n.attrs["aria-label"] === "Archive"), text: f.el.textContent.includes("team-drive") && f.el.textContent.includes("New source") };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s13-c", "s13-p"]
    assert o["s13-c"]["caption"] == "1440 px, default" and o["s13-p"]["caption"] == "390 px, default"
    assert o["s13-c"]["cls"].startswith("wb-scr-desk") and o["s13-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["archive"] and frame["text"], "each frame draws the Archive over the caller's backdrop"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/place-panel.js", "../blocks/place-archive.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-13 Archive panel --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-13-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "archive_panel", "archive", "ARCHIVE"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "archive_panel", 'import { ARCHIVE } from "@DEMO@/screen-archive_panel.js";', '{ archive: ARCHIVE }', '{ archive: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, phone_place="full")
