"""Tests of SCREEN-21, the settings popover (interface/js/screens/settings_popover.js), its demo (interface/demo/screen-settings_popover.js) and its
section of interface/css/screens.css: on a computer the top bar's own popover (UB-01) open under Settings, the button expanded, over the building's chrome
with its toast and the closed feed; on the phone the same settings block under the icon bar (UB-19) across the column, the bar's Settings expanded, no
toast; Colour mode, Bubbles, Day and night with the board's choices, Sound off, Seasons and holidays on, the Pair a phone link that leads to SCREEN-22
(FLOW-29); and the controls FLOW-24 uses on this screen: a choice told to the caller, a switch, Escape, the Settings button that opens and closes it. The
frames the demo returns with their captions. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_settings_popover.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "settings_popover.js"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/settings_popover.js";
import { SETTINGS, PAIR_HREF } from "@DEMO@/screen-settings_popover.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = (root) => [...root.walk()].filter((n) => n !== root);
const dialog = (root) => all(root).find((n) => n.attrs && n.attrs.role === "dialog" && n.attrs["aria-label"] === "Settings") || null;
const shown = (n) => { for (let x = n; x; x = x.parent) if (x.hidden) return false; return true; };
const groups = (pop) => all(pop).filter((n) => n.attrs && n.attrs.role === "radiogroup").map((g) => {
  const label = all(pop).find((n) => n.attrs && n.attrs.id === g.attrs["aria-labelledby"]);
  return [label.textContent, g.children.map((b) => [b.textContent, b.attrs["aria-checked"]])];
});
const switches = (pop) => all(pop).filter((n) => n.attrs && n.attrs.role === "switch").map((s) => {
  const label = all(pop).find((n) => n.tagName === "LABEL" && n.attrs.for === s.attrs.id);
  return [label.textContent, s.attrs["aria-checked"]];
});
const link = (pop) => { const a = all(pop).find((n) => n.tagName === "A"); return a ? [a.textContent, a.attrs.href] : null; };
const words = (pop) => all(pop).filter((n) => n.tagName === "BUTTON" && n.attrs.role !== "radio").map((b) => b.textContent);
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const radio = (pop, word) => all(pop).find((n) => n.attrs && n.attrs.role === "radio" && n.textContent === word);
const sw = (pop, i) => all(pop).filter((n) => n.attrs && n.attrs.role === "switch")[i];
const look = (pop) => ({ head: pop.children[0].textContent, groups: groups(pop), switches: switches(pop), link: link(pop), words: words(pop) });
"""


DESK = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "desk", backdrop, handlers: { onChange: (k, v) => calls.push(`${k} ${v}`), onForgetToken: () => calls.push("forget"), pairHref: PAIR_HREF }, agentLook });
dressDesk(s.frame);
const button = () => s.frame.top.el.querySelector('button[aria-label="Settings"]');
const pop = dialog(s.frame.top.el);
const before = { expanded: button().attrs["aria-expanded"], shown: shown(pop), open: s.isOpen() };
s.set({ open: true, settings: SETTINGS, top: CHROME.top });
const opened = {
  expanded: button().attrs["aria-expanded"], shown: shown(pop), open: s.isOpen(), inBar: s.frame.top.el.contains(pop), ...look(pop),
  focused: document.activeElement === radio(pop, "Dark"), overlay: s.frame.overlay.hidden,
  chrome: { follow: s.frame.follow.el.textContent.includes("Add the pricing page"), list: s.frame.list.el.textContent.includes("Back to the city"),
    rail: s.frame.rail.el.classList.contains("is-placed"), toast: s.frame.toasts.el.textContent.includes("Bruno"), panel: s.frame.el.attrs.class },
};
// a choice is shown at once and told; a switch flips and is told
radio(pop, "Light").click();
sw(pop, 0).click();
const chosen = { groups: groups(pop), switches: switches(pop) };
// the caller sets the values it kept: the bar keeps its model
s.set({ open: true, settings: { ...SETTINGS, mode: "light", sound: true } });
const kept = { groups: groups(pop)[0], switches: switches(pop), open: s.isOpen(), projects: s.frame.top.el.textContent.includes("Northwind site") };
// Escape closes it and the focus returns to Settings
press(s.frame.top.el, "Escape");
const escaped = { expanded: button().attrs["aria-expanded"], shown: shown(pop), open: s.isOpen(), focus: document.activeElement === button() };
// Settings opens it again; the screen closes it when set closed
button().click();
const again = { expanded: button().attrs["aria-expanded"], open: s.isOpen() };
s.set({ open: false, settings: SETTINGS });
const closed = { expanded: button().attrs["aria-expanded"], shown: shown(pop), open: s.isOpen() };
s.set({ open: false, settings: SETTINGS });
const still = s.isOpen();
console.log(JSON.stringify({ before, opened, chosen, kept, escaped, again, closed, still, calls }));
"""

BOARD_GROUPS = [
    ["Colour mode", [["Dark", "true"], ["Light", "false"], ["System", "false"]]],
    ["Bubbles", [["All", "false"], ["Important", "true"], ["None", "false"]]],
    ["Day and night", [["Automatic", "true"], ["Day", "false"], ["Night", "false"]]],
]
BOARD_SWITCHES = [["Sound", "false"], ["Seasons and holidays", "true"]]


@needs_node
def test_on_a_computer_the_top_bar_opens_its_popover_under_settings(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"expanded": "false", "shown": False, "open": False}, "nothing is open before the screen is set"
    d = o["opened"]
    assert d["expanded"] == "true" and d["shown"] and d["open"] and d["inBar"], "the top bar's own popover is open, Settings expanded"
    assert d["head"] == "Settings"
    assert d["groups"] == BOARD_GROUPS, "the three choices with the board's selection"
    assert d["switches"] == BOARD_SWITCHES, "Sound off, Seasons and holidays on"
    assert d["link"] == ["Pair a phone", "#screen-22"], "Pair a phone leads to SCREEN-22 (FLOW-29)"
    # Open questions of the settings block (UB-01), for the board's owner: the block draws "Forget the token" at its foot, which the s21 boards do not;
    # and the s21 boards write the Bubbles and Day and night choices in lower case ("all | important | none", "automatic | day | night") where the
    # block's own board (UB-01 top bar) and the block write them capitalised. The screen composes the block and cannot change either.
    assert d["words"] == ["Forget the token"], "the block's own foot (not on the board: an open question)"
    assert d["focused"], "the focus is on the chosen colour mode"
    assert d["overlay"] is True, "nothing else is opened over the world"
    c = d["chrome"]
    assert c["follow"] and c["list"] and c["rail"] and c["toast"], "the follow bar, the list, the rail and the toast stay"
    assert c["panel"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot"
    assert o["chosen"]["groups"][0] == ["Colour mode", [["Dark", "false"], ["Light", "true"], ["System", "false"]]]
    assert o["chosen"]["switches"] == [["Sound", "true"], ["Seasons and holidays", "true"]]
    assert o["kept"] == {"groups": ["Colour mode", [["Dark", "false"], ["Light", "true"], ["System", "false"]]],
                         "switches": [["Sound", "true"], ["Seasons and holidays", "true"]], "open": True, "projects": True}
    assert o["escaped"] == {"expanded": "false", "shown": False, "open": False, "focus": True}, "Escape closes it and returns to Settings"
    assert o["again"] == {"expanded": "true", "open": True}, "Settings opens it again"
    assert o["closed"] == {"expanded": "false", "shown": False, "open": False}
    assert o["still"] is False
    assert o["calls"] == ["mode light", "sound true"], "each choice is told once"


# The top bar has no handler for its popover opening or closing, so the computer's screen watches the Settings button's aria-expanded. The fake document
# has no MutationObserver: this one hears a change of an attribute it watches, after the current task, as a browser's does.
WATCHED = COMMON + r"""
import { FakeNode } from "@FAKE@";
const watched = [];
globalThis.MutationObserver = class { constructor(fn) { this.fn = fn; } observe(node, options) { watched.push({ node, options, fn: this.fn }); } disconnect() {} };
const setAttribute = FakeNode.prototype.setAttribute;
FakeNode.prototype.setAttribute = function (name, value) {
  const was = this.getAttribute(name);
  setAttribute.call(this, name, value);
  for (const w of watched) if (w.node === this && was !== String(value) && (!w.options.attributeFilter || w.options.attributeFilter.includes(name))) {
    queueMicrotask(() => w.fn([{ type: "attributes", attributeName: name }]));
  }
};
const tick = () => new Promise((r) => setTimeout(r, 0));
const calls = [];
const s = createScreen({ layout: "desk", backdrop, handlers: { onOpenChange: (open) => calls.push(`open ${open}`), pairHref: PAIR_HREF }, agentLook });
dressDesk(s.frame);
const button = () => s.frame.top.el.querySelector('button[aria-label="Settings"]');
s.set({ open: true, settings: SETTINGS, top: CHROME.top });
await tick();
const bySet = calls.splice(0);
press(s.frame.top.el, "Escape");   // the bar closes it by itself
await tick();
const byEscape = calls.splice(0);
button().click();   // the person opens it again with Settings
await tick();
const byButton = calls.splice(0);
(document.listeners.click || []).forEach((fn) => fn({ target: s.frame.world }));   // a press elsewhere
await tick();
const byOutside = calls.splice(0);
// the caller's model followed what it heard (open: false): a set with it leaves the popover closed
s.set({ open: false, settings: SETTINGS });
await tick();
console.log(JSON.stringify({ bySet, byEscape, byButton, byOutside, after: { open: s.isOpen(), calls } }));
"""


@needs_node
def test_on_a_computer_the_caller_hears_the_bar_open_and_close_the_popover(tmp_path):
    o = node(tmp_path, WATCHED)
    assert o["bySet"] == [], "what set did is not told back"
    assert o["byEscape"] == ["open false"], "Escape closes it in the bar: the caller hears it, so its model does not reopen it on the next set"
    assert o["byButton"] == ["open true"] and o["byOutside"] == ["open false"]
    assert o["after"] == {"open": False, "calls": []}


PHONE = COMMON + r"""
const calls = [];
const handlers = { onChange: (k, v) => calls.push(`${k} ${v}`), onOpenChange: (open) => calls.push(`open ${open}`), pairHref: PAIR_HREF,
  frame: { phone: { onSettings: () => calls.push("own settings") } } };
const s = createScreen({ layout: "phone", backdrop, handlers, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const bar = s.frame.shell.bar.buttons.settings;
const before = { expanded: bar.attrs["aria-expanded"], overlay: s.frame.overlay.hidden };
s.set({ open: true, settings: SETTINGS, phone: CHROME.phone });
const wrap = s.frame.overlay.children[0];
const pop = dialog(s.el);
const opened = {
  expanded: bar.attrs["aria-expanded"], overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, wrap: wrap.attrs.class, inWrap: wrap.contains(pop),
  shown: shown(pop), ...look(pop), sheet: s.frame.shell.sheet.el.attrs["aria-label"], toasts: s.frame.toasts.el.children.length,
  bar: s.frame.shell.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
  order: s.el.children.map((c) => c.attrs.class),
};
radio(pop, "None").click();
sw(pop, 1).click();
const chosen = { groups: groups(pop)[1], switches: switches(pop) };
// Escape closes it, the focus returns to Settings
press(wrap, "Escape");
const escaped = { expanded: bar.attrs["aria-expanded"], hidden: s.frame.overlay.hidden, open: s.isOpen(), focus: document.activeElement === bar };
// the bar's Settings opens it, with the focus on the chosen colour mode, and closes it
bar.click();
const pressed = { expanded: bar.attrs["aria-expanded"], hidden: s.frame.overlay.hidden, open: s.isOpen(), focus: document.activeElement === radio(pop, "Dark") };
bar.click();
const pressedAgain = { expanded: bar.attrs["aria-expanded"], hidden: s.frame.overlay.hidden };
// a press elsewhere closes it
s.set({ open: true, settings: SETTINGS });
(document.listeners.click || []).forEach((fn) => fn({ target: s.frame.shell.sheet.el }));
const outside = { expanded: bar.attrs["aria-expanded"], hidden: s.frame.overlay.hidden, open: s.isOpen() };
console.log(JSON.stringify({ before, opened, chosen, escaped, pressed, pressedAgain, outside, calls }));
"""


@needs_node
def test_on_the_phone_the_popover_stands_under_the_icon_bar(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"] == {"expanded": "false", "overlay": True}
    p = o["opened"]
    assert p["expanded"] == "true", "the icon bar's Settings says the popover is open"
    assert p["overlay"] == "wb-scr-overlay is-free" and p["hidden"] is False and p["wrap"] == "wb-scr-21-ppop" and p["inWrap"] and p["shown"]
    assert p["head"] == "Settings" and p["groups"] == BOARD_GROUPS and p["switches"] == BOARD_SWITCHES
    assert p["link"] == ["Pair a phone", "#screen-22"], "Pair a phone leads to SCREEN-22 (FLOW-29)"
    assert p["sheet"] == "Feed, one line", "the feed's line stays in the sheet"
    assert p["toasts"] == 0 and p["bar"] and p["follow"], "no toast; the icon bar and the follow bar stay"
    assert p["order"] == ["wb-blk wb-blk-phone", "wb-scr-overlay is-free"]
    assert o["chosen"] == {"groups": ["Bubbles", [["All", "false"], ["Important", "false"], ["None", "true"]]],
                           "switches": [["Sound", "false"], ["Seasons and holidays", "false"]]}
    assert o["escaped"] == {"expanded": "false", "hidden": True, "open": False, "focus": True}, "Escape closes it and returns to Settings"
    assert o["pressed"] == {"expanded": "true", "hidden": False, "open": True, "focus": True}, "Settings opens it, the focus inside"
    assert o["pressedAgain"] == {"expanded": "false", "hidden": True}, "Settings closes it"
    assert o["outside"] == {"expanded": "false", "hidden": True, "open": False}, "a press elsewhere closes it"
    assert o["calls"] == ["bubbles none", "seasons false", "open false", "open true", "own settings", "open false", "own settings", "open false"]


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-settings_popover.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const shown = (n) => { for (let x = n; x; x = x.parent) if (x.hidden) return false; return true; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  const nodes = [...f.el.walk()];
  const pop = nodes.find((n) => n.attrs && n.attrs.role === "dialog" && n.attrs["aria-label"] === "Settings");
  const opener = nodes.find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Settings");
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: nodes.some((n) => n.attrs && n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    open: Boolean(pop) && shown(pop), expanded: opener.attrs["aria-expanded"],
    text: ["Colour mode", "Bubbles", "Day and night", "Sound", "Seasons and holidays", "Pair a phone"].every((w) => pop.textContent.includes(w)),
    toast: nodes.some((n) => n.attrs && (n.attrs.class || "").includes("toast") && n.textContent.includes("Bruno needs you")) };
}
// a press elsewhere on the page leaves the still pictures open
(document.listeners.click || []).forEach((fn) => fn({ target: document }));
out.still = Object.values(drawn).every((f) => { const pop = [...f.el.walk()].find((n) => n.attrs && n.attrs.role === "dialog" && n.attrs["aria-label"] === "Settings"); return shown(pop); });
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    still = o.pop("still")
    assert list(o) == ["s21-c", "s21-p"]
    assert o["s21-c"]["caption"] == "1440 px, default" and o["s21-p"]["caption"] == "390 px, default"
    assert o["s21-c"]["cls"].startswith("wb-scr-desk") and o["s21-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["open"] and frame["expanded"] == "true" and frame["text"], "each frame draws the popover open over the backdrop"
    assert o["s21-c"]["toast"] and not o["s21-p"]["toast"], "the computer's board shows the toast, the phone's does not"
    assert still, "the screens page's still pictures stay open"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/settings.js", "../dom.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll", "api.js", "transport.js", "token.js"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-21 Settings popover --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    lines = [ln for ln in body.splitlines() if ln.strip()]
    assert lines, "the phone's popover is placed by the section"
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-21-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-3) ------------------------------------------

HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/settings_popover.js";
import { SETTINGS } from "@DEMO@/screen-settings_popover.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const nested = (frame) => frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
const all = (root) => [...root.walk()].filter((n) => n !== root);
const dialog = (root) => all(root).find((n) => n.attrs && n.attrs.role === "dialog" && n.attrs["aria-label"] === "Settings") || null;
const shown = (n) => { for (let x = n; x; x = x.parent) if (x.hidden) return false; return true; };
const pick = (pop) => all(pop).find((n) => n.attrs && n.attrs.role === "radio" && n.attrs["aria-checked"] === "false");
const heard = [];

// a computer: the host's top bar popover, whose handlers are the host's
let s = null;
const desk = dressDesk(createDesktopFrame({ backdrop, agentLook, handlers: { top: { outsideClose: false, onSettingsChange: (k) => heard.push(["host", k]) } } }));
s = createScreen({ frame: desk, handlers: { onChange: (k) => heard.push(["screen", k]) } });
const settingsButton = Array.from(desk.top.el.querySelectorAll("button")).find((b) => b.attrs["aria-label"] === "Settings");
s.set({ open: true, settings: SETTINGS, top: CHROME.top });
const deskOpen = { same: s.frame === desk && s.el === desk.el, nested: nested(desk), open: s.isOpen(), shown: Boolean(dialog(desk.el)) && shown(dialog(desk.el)),
  expanded: settingsButton.attrs["aria-expanded"] };
pick(dialog(desk.el)).click();
const deskHeard = heard.slice();
s.set({ open: false, settings: SETTINGS });
const deskClosed = { open: s.isOpen(), expanded: settingsButton.attrs["aria-expanded"] };

// a phone: the settings block in the host's overlay; the icon bar's Settings button is the host's, which calls toggle()
heard.length = 0;
const told = [];
let p = null;
const phone = dressPhone(createPhoneFrame({ backdrop, agentLook, handlers: { phone: { onSettings: () => p.toggle() } } }));
p = createScreen({ frame: phone, handlers: { outsideClose: false, onChange: (k) => heard.push(["screen", k]), onOpenChange: (o) => told.push(o) } });
p.set({ open: false, settings: SETTINGS, phone: CHROME.phone });
const idle = { overlay: phone.overlay.hidden, open: p.isOpen() };
phone.shell.bar.buttons.settings.click();
const pop = phone.overlay.children[0];
const pressed = { same: p.frame === phone && p.el === phone.el, nested: nested(phone), place: phone.overlay.attrs.class, open: p.isOpen(), told: told.slice(),
  shown: Boolean(dialog(pop)) && shown(dialog(pop)), focus: Boolean(document.activeElement) && pop.contains(document.activeElement) };
pick(pop).click();
const phoneHeard = heard.slice();
// another screen's content in the overlay is never taken away by closing the popover
const other = document.createElement("section");
phone.setOverlay(other, "dialog");
p.set({ open: false, settings: SETTINGS });
const kept = phone.overlay.children[0] === other;
phone.setOverlay(null);
p.set({ open: true, settings: SETTINGS });
const reopened = phone.overlay.children[0] === pop;
(pop.listeners.keydown || []).forEach((fn) => fn({ key: "Escape" }));
const escaped = { open: p.isOpen(), empty: phone.overlay.hidden && phone.overlay.children.length === 0, told: told.slice() };
console.log(JSON.stringify({ deskOpen, deskHeard, deskClosed, idle, pressed, phoneHeard, kept, reopened, escaped }));
"""


@needs_node
def test_given_a_frame_the_popover_opens_in_its_top_bar_or_its_overlay(tmp_path):
    out = node(tmp_path, HOSTED)
    assert out["deskOpen"] == {"same": True, "nested": 0, "open": True, "shown": True, "expanded": "true"}, "the host's top bar opens its own popover"
    assert out["deskHeard"] and all(who == "host" for who, _ in out["deskHeard"]), "on a computer a choice reaches the host's top bar handler"
    assert out["deskClosed"] == {"open": False, "expanded": "false"}
    assert out["idle"] == {"overlay": True, "open": False}
    pressed = out["pressed"]
    assert pressed["same"] and pressed["nested"] == 0 and pressed["place"] == "wb-scr-overlay is-free", "on the phone the block stands in the host's overlay"
    assert pressed["open"] and pressed["shown"] and pressed["focus"] and pressed["told"] == [True], "the host's button calls toggle: open, focused, told"
    assert out["phoneHeard"] and all(who == "screen" for who, _ in out["phoneHeard"]), "on the phone the block is the screen's own"
    assert out["kept"] and out["reopened"], "closing leaves another screen's content in the overlay; opened again, it stands there again"
    assert out["escaped"] == {"open": False, "empty": True, "told": [True, False]}, "Escape closes it and tells the caller"
