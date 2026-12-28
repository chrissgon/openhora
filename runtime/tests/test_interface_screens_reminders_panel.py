"""Tests of SCREEN-17, the reminders panel (interface/js/screens/reminders_panel.js), its demo (interface/demo/screen-reminders_panel.js) and its section of
interface/css/screens.css: on a computer the place panel (UB-18) with the reminders view (UB-18e) in the frame's right drawer over the building's chrome,
no toast; on the phone the same panel in the phone shell's bottom sheet at full; the head, the tabs Waiting and Not sent with their counts, the waiting
reminders soonest first with Forget, "made by" Ada with her avatar and link, About reminders closed, as the boards s17-c and s17-p draw them; and the
controls FLOW-27 uses on this screen: the tabs, Forget, Restore, New reminder opening the form as its own view, Back to reminders, Set reminder, Close and
Escape; the frames the demo returns with their captions. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_reminders_panel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "reminders_panel.js"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/reminders_panel.js";
import { REMINDERS, FORM } from "@DEMO@/screen-reminders_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = (root) => [...root.walk()].filter((n) => n !== root);
const byName = (root, name) => all(root).find((n) => n.attrs && n.attrs["aria-label"] === name) || null;
const buttons = (root) => all(root).filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).filter((b) => b.textContent === word);
const tabs = (root) => all(root).filter((n) => n.attrs && n.attrs.role === "tab");
const tabState = (root) => tabs(root).map((t) => [t.textContent, t.attrs["aria-selected"], t.attrs.tabindex]);
const panels = (root) => all(root).filter((n) => n.attrs && n.attrs.role === "tabpanel").map((p) => [p.attrs["aria-label"], Boolean(p.hidden)]);
const shownPanel = (root) => all(root).find((n) => n.attrs && n.attrs.role === "tabpanel" && !n.hidden);
const rows = (root) => shownPanel(root).querySelectorAll("li").map((li) => li.children.map((c) => c.textContent));
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const fill = (root, time, text, recipient) => {
  root.querySelector("input").value = time; root.querySelector("textarea").value = text; root.querySelector("select").value = recipient;
  for (const n of [root.querySelector("input"), root.querySelector("textarea"), root.querySelector("select")]) (n.listeners.input || []).forEach((fn) => fn({}));
};
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onNew: () => calls.push("new"), onBack: () => calls.push("back"), onSet: (v) => calls.push(`set ${v.time} | ${v.text} | ${v.recipient}`),
  onForget: (id) => calls.push(`forget ${id}`), onRestore: (id) => calls.push(`restore ${id}`), onTab: (t) => calls.push(`tab ${t}`), onRetry: () => calls.push("retry") };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden };
s.set({ reminders: REMINDERS, form: FORM });
const drawer = s.frame.overlay.children[0];
const head = drawer.querySelector(".pui-card-header");
const maker = byName(drawer, "Ada, working");
const about = named(drawer, "About reminders")[0];
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, head: buttons(head).map((b) => b.attrs["aria-label"] || b.textContent),
  tablist: all(drawer).find((n) => n.attrs && n.attrs.role === "tablist").attrs["aria-label"], tabs: tabState(drawer), panels: panels(drawer),
  note: shownPanel(drawer).querySelector("p").textContent, rows: rows(drawer), forget: named(drawer, "Forget").length, restore: named(drawer, "Restore").length,
  maker: maker ? { tag: maker.tagName, role: maker.attrs.role, mark: maker.children.map((c) => c.attrs.class).join(" ") } : null,
  link: (() => { const a = all(drawer).find((n) => n.tagName === "A" && n.textContent === "Ada"); return a ? a.attrs.href : null; })(),
  about: about ? about.attrs["aria-expanded"] : null, back: drawer.textContent.includes("Back to"),
  order: s.el.children.map((c) => c.attrs.class),
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toasts: s.frame.toasts.el.textContent, panel: s.frame.el.attrs.class },
};

// Forget on the second waiting reminder; the Not sent tab; Restore on its first row; the arrow key back to Waiting
named(drawer, "Forget")[1].click();
tabs(drawer)[1].click();
const notSent = { tabs: tabState(drawer), panels: panels(drawer), note: shownPanel(drawer).querySelector("p").textContent, rows: rows(drawer), restore: named(shownPanel(drawer), "Restore").length };
named(drawer, "Restore")[0].click();
// a new read keeps the tab the person chose
s.set({ reminders: REMINDERS, form: FORM });
const kept = { tabs: tabState(drawer), same: s.frame.overlay.children[0] === drawer };
press(tabs(drawer)[1], "ArrowRight");
const arrowed = tabState(drawer);

// New reminder opens the form as its own view
named(head, "New reminder")[0].click();
const setBtn = () => named(drawer, "Set reminder")[0];
const form = {
  region: drawer.attrs["aria-label"], title: drawer.querySelector("h2").textContent, back: named(drawer, "Back to reminders").length,
  labels: all(drawer).filter((n) => n.tagName === "LABEL").map((l) => l.textContent), options: drawer.querySelectorAll("option").map((o) => o.textContent),
  disabled: setBtn().attrs["aria-disabled"] === "true", tabs: tabs(drawer).length, overlay: s.frame.overlay.attrs.class,
};
fill(drawer, "in 30m", "Send the pricing review to Dana.", "owner, Telegram");
const ready = setBtn().attrs["aria-disabled"] === undefined;
setBtn().click();
// the service refused it: the caller sets the form with the refusal, and what was typed stays
s.set({ reminders: REMINDERS, view: "form", form: { ...FORM, time: "in 30m", text: "Send the pricing review to Dana.", recipient: "owner, Telegram",
  error: "The chat of owner on Telegram already has 30 reminders for today." } });
const refused = { text: drawer.querySelector("textarea").textContent, error: drawer.textContent.includes("already has 30 reminders for today"), back: named(drawer, "Back to reminders").length };
named(drawer, "Back to reminders")[0].click();
const backed = { region: drawer.attrs["aria-label"], tabs: tabState(drawer) };
// after a save the caller sets the list with the confirmation line and the new reminder marked
s.set({ reminders: { ...REMINDERS, tab: "waiting", saved: "Reminder #9 set for today 10:15.",
  waiting: [REMINDERS.waiting[0], { id: 9, when: "Today 10:15 · Europe/Lisbon", text: "Send the pricing review to Dana.", meta: "#9 · open · for owner on Telegram · made by You", isNew: true }, REMINDERS.waiting[1]] }, view: "list" });
const saved = { status: all(drawer).find((n) => n.attrs && n.attrs.role === "status").textContent, added: drawer.textContent.includes("just added"), tabs: tabState(drawer), forget: named(drawer, "Forget").length };
// About reminders opens the clock and the limits
named(drawer, "About reminders")[0].click();
const aboutOpen = { expanded: named(drawer, "About reminders")[0].attrs["aria-expanded"], kv: drawer.querySelector("dl").children.map((c) => c.textContent),
  sub: drawer.textContent.includes("Clock and limits"), sentence: drawer.textContent.includes("It does nothing in the world.") };

byName(head, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length };
// opened again: the list on Waiting; Escape closes it
s.set({ reminders: REMINDERS, form: FORM });
const reopened = { region: drawer.attrs["aria-label"], tabs: tabState(drawer) };
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
// writes withheld: no New reminder, no Forget, no Restore, and New reminder cannot open the form
s.set({ reminders: { ...REMINDERS, canWrite: false }, view: "form", form: FORM });
const withheld = { region: s.panel.el.attrs["aria-label"], words: buttons(s.panel.el).map((b) => b.textContent).filter((w) => ["New reminder", "Forget", "Restore", "Set reminder"].includes(w)) };
// empty: the sentence and New reminder under the Waiting tab
s.set({ reminders: { ...REMINDERS, canWrite: true, waiting: [] }, view: "list" });
const empty = { text: shownPanel(s.panel.el).textContent, buttons: named(s.panel.el, "New reminder").length, tabs: tabState(s.panel.el) };
// a failed read: the failure notice and Try again
s.set({ reminders: { ...REMINDERS, state: "error", error: "The read failed: the service did not answer in time." } });
const failed = { text: s.panel.el.textContent.includes("The read failed: the service did not answer in time."), tabs: tabs(s.panel.el).length };
named(s.panel.el, "Try again")[0].click();
s.set({ reminders: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, notSent, kept, arrowed, form, ready, refused, backed, saved, aboutOpen, afterClose, reopened, afterEscape, withheld, empty, failed, nulled, calls }));
"""


@needs_node
def test_on_a_computer_the_panel_stands_in_the_right_drawer_as_the_board_draws_it(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"overlay": "wb-scr-overlay", "hidden": True}, "nothing is open before the reminders are set"
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-drawer" and d["hidden"] is False and d["holds"], "the panel stands in the frame's right drawer"
    assert d["region"] == "Reminders" and d["role"] == "region" and d["title"] == "Reminders"
    assert d["head"] == ["New reminder", "Close"], "the head holds New reminder and Close"
    assert d["tablist"] == "Reminders"
    assert d["tabs"] == [["Waiting2", "true", "0"], ["Not sent3", "false", "-1"]], "the tabs with their counts, Waiting selected"
    assert d["panels"] == [["Waiting", False], ["Not sent", True]]
    assert d["note"] == "Soonest first."
    assert d["rows"] == [
        ["Today 10:15 · Europe/Lisbon", "Send the pricing review to Dana.", "#7 · open · for owner on Telegram · made by You", "Forget"],
        ["Tomorrow 09:00 · Europe/Lisbon", "Check the Harbor app build.", "#8 · open · for owner on WhatsApp · made by Ada", "Forget"],
    ], "the waiting reminders soonest first, each with Forget"
    assert d["forget"] == 2
    assert d["maker"] and d["maker"]["role"] == "img" and "is-working" in d["maker"]["mark"], "Ada's avatar with her state mark"
    assert d["link"] == "#/p/northwind-site/agent/ada", "her name is a link to her drawer"
    assert d["about"] == "false", "About reminders closed at the foot"
    assert not d["back"], "the board's drawer has no Back"
    assert d["order"][0] == "wb-scr-world" and d["order"][-1] == "wb-scr-overlay is-drawer"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"], "the top bar, the follow bar, the list and the rail stay"
    assert "Bruno" not in c["toasts"], "the board shows no toast"
    assert c["panel"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot"

    n = o["notSent"]
    assert n["tabs"] == [["Waiting2", "false", "-1"], ["Not sent3", "true", "0"]] and n["panels"] == [["Waiting", True], ["Not sent", False]]
    assert n["note"] == "The last 7 days, newest first." and n["restore"] == 3
    assert [r[0] for r in n["rows"]] == ["#6 · Call the printer", "#5 · Post the launch thread", "#4 · Ask Dana for the logo"]
    assert o["kept"] == {"tabs": [["Waiting2", "false", "-1"], ["Not sent3", "true", "0"]], "same": True}, "a new read keeps the tab and the drawer"
    assert o["arrowed"][0][1] == "true", "the arrow key moves to the other tab"

    f = o["form"]
    assert f["region"] == "Reminders, new reminder" and f["title"] == "Reminders" and f["back"] == 1 and f["tabs"] == 0
    assert f["labels"] == ["Time", "Text", "Recipient"] and f["options"] == ["Choose a person", "owner, Telegram", "owner, WhatsApp"]
    assert f["disabled"], "Set reminder is disabled until the time, the text and the recipient are given"
    assert f["overlay"] == "wb-scr-overlay is-drawer", "the form is the same panel, in the same drawer"
    assert o["ready"], "Set reminder is enabled once the three are given"
    assert o["refused"] == {"text": "Send the pricing review to Dana.", "error": True, "back": 1}, "a refusal keeps what was typed"
    assert o["backed"] == {"region": "Reminders", "tabs": [["Waiting2", "true", "0"], ["Not sent3", "false", "-1"]]}, "Back to reminders returns to the list, on the tab chosen"
    s = o["saved"]
    assert s["status"] == "Reminder #9 set for today 10:15." and s["added"] and s["forget"] == 3
    assert s["tabs"][0] == ["Waiting3", "true", "0"], "after a save the panel returns to Waiting"
    a = o["aboutOpen"]
    assert a["expanded"] == "true" and a["sub"] and a["sentence"]
    assert a["kv"] == ["Clock", "09:41", "Zone", "Europe/Lisbon", "Open at most", "100 in the project", "A chat a day", "30", "Text", "300 characters", "Late window", "6 h"]

    assert o["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0}, "Close goes back to the building"
    assert o["reopened"] == {"region": "Reminders", "tabs": [["Waiting2", "true", "0"], ["Not sent3", "false", "-1"]]}, "opened again, the list starts on Waiting"
    assert o["afterEscape"] == {"hidden": True}, "Escape closes the drawer"
    assert o["withheld"] == {"region": "Reminders", "words": []}, "withheld writes draw no New reminder, form, Forget or Restore"
    assert "No reminder yet. Set one with New reminder." in o["empty"]["text"] and o["empty"]["buttons"] == 2, "the empty sentence and its New reminder"
    assert o["empty"]["tabs"][0] == ["Waiting0", "true", "0"]
    assert o["failed"] == {"text": True, "tabs": 0}
    assert o["nulled"] == {"hidden": True}
    assert o["calls"] == [
        "forget 8", "tab notSent", "restore 6", "tab waiting", "new", "set in 30m | Send the pricing review to Dana. | owner, Telegram", "back",
        "close", "close", "retry", "close",
    ]


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), onNew: () => calls.push("new"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } }, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"] };
s.set({ reminders: REMINDERS, form: FORM });
const opened = {
  label: sheet.attrs["aria-label"], full: sheet.classList.contains("is-full"), inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"],
  title: s.panel.el.querySelector("h2").textContent, tabs: tabState(s.panel.el), rows: rows(s.panel.el).map((r) => r[1]),
  grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  shell: s.frame.shell.el.classList.contains("is-sheet-full"), overlay: s.frame.overlay.hidden, toasts: s.frame.toasts.el.children.length,
  bar: s.frame.shell.el.textContent.includes("Northwind site"),
};
named(s.panel.el, "New reminder")[0].click();
const form = { label: sheet.attrs["aria-label"], region: s.panel.el.attrs["aria-label"], full: sheet.classList.contains("is-full") };
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shell: s.frame.shell.el.classList.contains("is-sheet-full") };
s.set({ reminders: REMINDERS, form: FORM });
const again = { label: sheet.attrs["aria-label"], region: s.panel.el.attrs["aria-label"] };
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, form, closed, again, escaped, calls }));
"""


@needs_node
def test_on_the_phone_the_panel_fills_the_sheet_at_full(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line", "before the reminders open the sheet holds the feed's line"
    p = o["opened"]
    assert p["label"] == "Reminders, full" and p["full"] and p["inSheet"], "the panel is in the shell's sheet at full"
    assert p["shell"], "at full the world is inert under the sheet"
    assert p["region"] == "Reminders" and p["title"] == "Reminders"
    assert p["tabs"] == [["Waiting2", "true", "0"], ["Not sent3", "false", "-1"]]
    assert p["rows"] == ["Send the pricing review to Dana.", "Check the Harbor app build."]
    assert p["grips"] == ["Panel size, full"], "one handle, the sheet's"
    assert p["overlay"] is True and p["toasts"] == 0 and p["bar"], "nothing over the column, no toast, the icon bar stays"
    assert o["form"] == {"label": "Reminders, full", "region": "Reminders, new reminder", "full": True}, "the form opens in the same sheet"
    assert o["closed"] == {"label": "Feed, one line", "shell": False}, "Close brings the sheet back to the feed's line"
    assert o["again"] == {"label": "Reminders, full", "region": "Reminders"}, "opened again, the list"
    assert o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["new", "close", "sheet", "close", "sheet"], "each close is told once, and the page's own sheet handler hears it"


# The review's fixes: a new read with no form keeps the form open and what was typed in it, and a form given is drawn as it is; each screen's fields have
# ids of their own; on the phone a close leaves the focus on the sheet's handle, never on a control of the hidden sheet.
KEPT = COMMON + r"""
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const s = createScreen({ layout: "desk", backdrop, agentLook });
s.set({ reminders: REMINDERS, form: FORM });
named(s.panel.el, "New reminder")[0].click();
fill(s.panel.el, "in 5m", "Typed", "owner, WhatsApp");
s.set({ reminders: { ...REMINDERS } });
const read = (root) => ({ region: root.attrs["aria-label"], time: root.querySelector("input").attrs.value || "", text: root.querySelector("textarea").textContent,
  options: root.querySelectorAll("option").map((o) => o.textContent), chosen: root.querySelectorAll("option").filter((o) => o.attrs.selected !== undefined).map((o) => o.textContent),
  disabled: named(root, "Set reminder")[0].attrs["aria-disabled"] === "true" });
const kept = read(s.panel.el);
s.set({ reminders: REMINDERS, form: { ...FORM, time: "in 30m", text: "Refused text.", recipient: "owner, Telegram", error: "Refused." } });
const given = read(s.panel.el);
named(s.panel.el, "Back to reminders")[0].click();
named(s.panel.el, "New reminder")[0].click();
s.set({ reminders: REMINDERS });
const again = read(s.panel.el);

const other = createScreen({ layout: "desk", backdrop, agentLook });
other.set({ reminders: REMINDERS, form: FORM });
named(other.panel.el, "New reminder")[0].click();
const ids = [s.panel.el, other.panel.el].map((root) => ["input", "textarea", "select"].map((tag) => root.querySelector(tag).attrs.id));
const labels = [s.panel.el, other.panel.el].map((root) => root.querySelectorAll("label").map((l) => l.attrs.for));

const p = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(p.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = p.frame.shell.sheet;
p.set({ reminders: REMINDERS, form: FORM });
const close = byName(p.panel.el, "Close");
close.focus();
bubble(close, "Escape");
const escaped = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
p.set({ reminders: REMINDERS, form: FORM });
byName(p.panel.el, "Close").focus();
byName(p.panel.el, "Close").click();
const clicked = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
console.log(JSON.stringify({ kept, given, again, ids, labels, escaped, clicked }));
"""


@needs_node
def test_a_new_read_keeps_the_form_and_what_was_typed_and_each_screen_has_its_own_field_ids(tmp_path):
    o = node(tmp_path, KEPT)
    assert o["kept"] == {"region": "Reminders, new reminder", "time": "in 5m", "text": "Typed", "options": ["owner, Telegram", "owner, WhatsApp"],
                         "chosen": ["owner, WhatsApp"], "disabled": False}, "a read with no form keeps the form, its recipients and what was typed"
    assert o["given"]["text"] == "Refused text." and o["given"]["time"] == "in 30m" and o["given"]["chosen"] == ["owner, Telegram"], "a form given is drawn as it is"
    assert o["again"]["text"] == "Refused text." and o["again"]["options"] == ["owner, Telegram", "owner, WhatsApp"], "the form kept is the last one given"
    first, second = o["ids"]
    assert len(set(first + second)) == 6, "the two screens' fields have ids of their own"
    assert all(i.startswith("wb-scr-17-") for i in first + second)
    assert o["labels"][0] == first and o["labels"][1] == second, "each label points at its own screen's field"
    assert o["escaped"] == {"label": "Feed, one line", "onGrip": True}, "Escape closes the sheet and the focus stands on its handle"
    assert o["clicked"] == {"label": "Feed, one line", "onGrip": True}, "Close too"


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-reminders_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  const nodes = [...f.el.walk()];
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: nodes.some((n) => n.attrs && n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    panel: nodes.some((n) => n.attrs && n.attrs.role === "region" && n.attrs["aria-label"] === "Reminders"),
    text: ["Soonest first.", "Send the pricing review to Dana.", "Check the Harbor app build.", "About reminders"].every((w) => f.el.textContent.includes(w)),
    toast: f.el.textContent.includes("Post the pricing launch on Telegram") && nodes.some((n) => n.attrs && (n.attrs.class || "").includes("toast") && n.textContent.includes("Bruno")) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s17-c", "s17-p"]
    assert o["s17-c"]["caption"] == "1440 px, default" and o["s17-p"]["caption"] == "390 px, default"
    assert o["s17-c"]["cls"].startswith("wb-scr-desk") and o["s17-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["panel"] and frame["text"], "each frame draws the reminders over the caller's backdrop"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/place-panel.js", "../blocks/place-reminders.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll", "api.js", "transport.js", "token.js"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-17 Reminders panel --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-17-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "reminders_panel", "reminders", "REMINDERS"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "reminders_panel", 'import { REMINDERS } from "@DEMO@/screen-reminders_panel.js";', '{ reminders: REMINDERS }', '{ reminders: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, phone_place="full")


# a field that left the page can still say "change" (a browser says it when the focus leaves a field that was typed in): it is heard by nobody
STALE = COMMON + r"""
const heard = [];
const s = createScreen({ layout: "desk", backdrop, handlers: { onType: (v) => heard.push(v), onNew: () => {} }, agentLook });
s.set({ reminders: REMINDERS, form: { ...FORM, time: "09:00" } });
named(s.panel.el, "New reminder")[0].click();
const change = (node) => (node.listeners.change || []).forEach((fn) => fn({}));
const first = s.panel.el.querySelector("textarea");
s.set({ reminders: REMINDERS, form: { ...FORM, time: "10:00" } });
change(first);
const afterRedraw = heard.length;
const second = s.panel.el.querySelector("textarea");
s.set({ reminders: null });
change(second);
console.log(JSON.stringify({ afterRedraw, afterClose: heard.length }));
"""


@needs_node
def test_a_field_that_left_the_page_writes_nothing(tmp_path):
    assert node(tmp_path, STALE) == {"afterRedraw": 0, "afterClose": 0}
