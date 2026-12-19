"""Tests of SCREEN-11, the timelapse (interface/js/screens/timelapse.js, its demo interface/demo/screen-timelapse.js and its section of
interface/css/screens.css), against its boards s11-c, s11-p, s11-c-mini and s11-p-mini: the chrome of the building kept live, the tint and the
"Replay 09:30" badge over the world, the bottom panel on its Replay tab (open: the tabs over the replay's controls and time bar; closed: the tabs and the
mini player), the phone's sheet holding the same two, the controls calling their handlers, and the four frames the demo returns with the boards' words.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_timelapse.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


PROBE = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/timelapse.js";
import { frames, REPLAY, CAPTIONS } from "@DEMO@/screen-timelapse.js";
import { agentLook, dressDesk, dressPhone } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const cls = (n) => (n && n.attrs.class) || "";
const q = (root, sel) => root.querySelector(sel);
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
const tabs = (root) => all(root, "[role=tab]").map((t) => [t.textContent, t.attrs["aria-selected"]]);
const named = (root, name) => all(root, "button").find((b) => b.attrs["aria-label"] === name || b.textContent === name);
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const handlers = { onPlay: log("play"), onPause: log("pause"), onPrevious: log("previous"), onNext: log("next"), onDay: log("day"), onSpeed: log("speed"),
  onSeek: log("seek"), onBack: log("back"), onTab: log("tab"), onView: log("view") };

// the computer, open on its Replay tab (s11-c)
const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(desk.frame);
desk.set({ view: "open", replay: REPLAY });
const card = q(desk.el, ".wb-scr-11-card");
const panel = q(desk.el, ".wb-scr-11-panel");
const open = {
  kids: desk.el.children.map(cls), deskCls: cls(desk.el), world: desk.frame.world.children.map(cls),
  badge: q(desk.el, ".wb-scr-11-badge").textContent, card: [cls(card), card.attrs["aria-label"]], tabs: tabs(card),
  head: card.children.map(cls), handle: [panel.children[1].attrs["aria-label"], panel.children[1].attrs["aria-expanded"]],
  controls: ["Pause", "previous change", "next change", "Back to live"].map((n) => Boolean(named(card, n))),
  speeds: all(card, "button").filter((b) => /^\d+x$/.test(b.textContent)).map((b) => [b.textContent, b.attrs["aria-pressed"]]),
  day: q(card, "select").value, lanes: all(card, "[role=img]").map((l) => l.attrs["aria-label"]),
  range: [q(card, "input[type=range]").attrs.value, q(card, "input[type=range]").attrs["aria-valuetext"]],
  chrome: [desk.frame.top.el.textContent.includes("Northwind site"), desk.frame.follow.el.textContent.includes("Add the pricing page"),
    desk.frame.list.el.textContent.includes("writing site/pricing.html"), desk.frame.toasts.el.textContent.includes("needs you"), desk.frame.panel === null],
};
// the controls call their handlers; Feed and Team end the replay, Replay does not
for (const name of ["Pause", "previous change", "next change", "Back to live"]) named(card, name).click();
named(card, "600x").click();
for (const tab of all(card, "[role=tab]")) tab.click();
const keyBack = desk.el.listeners.keydown.map((fn) => fn({ key: "Escape", target: desk.el }));
// the handle closes the panel to its mini player (s11-c-mini), and opens it again
panel.children[1].click();
const closedCard = q(desk.el, ".wb-scr-11-card");
const closed = {
  deskCls: cls(desk.el), card: [cls(closedCard), closedCard.attrs["aria-label"]], tabs: tabs(closedCard),
  mini: Boolean(q(closedCard, ".wb-scr-11-head.is-line")) && closedCard.textContent.includes("Replay 09:30"),
  noTrack: !q(closedCard, "input[type=range]") && !q(closedCard, "select"),
  handle: [q(desk.el, ".wb-scr-11-panel").children[1].attrs["aria-label"], q(desk.el, ".wb-scr-11-panel").children[1].attrs["aria-expanded"]],
};
q(desk.el, ".wb-scr-11-panel").children[1].click();
const reopened = cls(q(desk.el, ".wb-scr-11-card"));
// a later state: paused at the end of yesterday
desk.set({ view: "closed", replay: { ...REPLAY, day: "yesterday", span: 1440, minute: 1440, playback: "ended" } });
const ended = { badge: q(desk.el, ".wb-scr-11-badge").textContent, again: Boolean(named(desk.el, "Play again")),
  nextOff: named(desk.el, "next change").disabled };

// the phone, the sheet at half on its Replay tab (s11-p), then down to the mini player (s11-p-mini)
const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
dressPhone(phone.frame);
phone.set({ view: "open", replay: REPLAY });
const sheet = phone.frame.shell.sheet;
const phoneOpen = {
  position: sheet.position(), region: sheet.el.attrs["aria-label"], world: cls(q(phone.el, ".wb-scr-11-world")),
  worldKids: q(phone.el, ".wb-scr-11-world").children.map(cls), badge: q(phone.el, ".wb-scr-11-badge").textContent,
  tabs: tabs(q(phone.el, ".wb-scr-11-sheet")), track: Boolean(q(phone.el, ".wb-scr-11-sheet input[type=range]")),
  toasts: phone.frame.toasts === null, follow: phone.el.textContent.includes("Add the pricing page"), rail: phone.frame.rail.rail.classList.contains("is-row"),
};
phone.set({ view: "closed", replay: REPLAY });
const line = q(phone.el, ".wb-scr-11-head.is-line");
const phoneMini = { position: sheet.position(), lineCls: cls(line), tabs: tabs(line), text: line.textContent, inSheet: Boolean(q(sheet.el, ".wb-scr-11-head.is-line")) };
line.listeners.click.forEach((fn) => fn({ target: line }));
const tapped = sheet.position();

// the demo's four frames
const drawn = frames({ backdrop });
const demo = Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, {
  caption: f.caption, card: cls(q(f.el, ".wb-scr-11-card")),
  badge: (q(f.el, ".wb-scr-11-badge") || { textContent: "" }).textContent, mini: Boolean(q(f.el, ".wb-scr-11-head.is-line")) && f.el.textContent.includes("Back to live"),
  sheet: cls(q(f.el, "section[role=region]")),
}]));
// the demo answers its controls: next change goes to the next task's start
const live = drawn["s11-c"].el;
named(live, "next change").click();
const stepped = q(live, ".wb-scr-11-badge").textContent;
named(live, "Pause").click();
const paused = Boolean(named(live, "Play"));
console.log(JSON.stringify({ open, calls, keyBack: keyBack.length, closed, reopened, ended, phoneOpen, phoneMini, tapped, demo, stepped, paused, captions: CAPTIONS }));
"""


@needs_node
def test_the_timelapse_draws_its_boards_and_its_controls_call_their_handlers(tmp_path):
    out = node(tmp_path, PROBE)
    o = out["open"]
    assert o["deskCls"] == "wb-scr-desk has-follow wb-scr-11-desk has-panel is-panel-open", "the replay's panel is the bottom panel; the list and the rail stand above it"
    assert o["kids"][0] == "wb-scr-world" and o["kids"][-2:] == ["wb-scr-panel wb-scr-11-panel", "wb-scr-overlay"]
    assert o["world"] == ["ground is-desk", "wb-blk wb-blk-rp-tint", "wb-scr-11-badge"], "the tint and the badge over the world only"
    assert o["badge"] == "Replay 09:30"
    assert o["card"] == ["pui-card wb-scr-11-card is-open", "Replay"]
    assert o["tabs"] == [["Feed", "false"], ["Team", "false"], ["Replay", "true"]]
    assert o["head"] == ["pui-card-header wb-scr-11-head", "wb-blk pui-card-content wb-blk-rp-body"]
    assert o["handle"] == ["Hide the feed", "true"]
    assert all(o["controls"])
    assert o["speeds"] == [["60x", "false"], ["180x", "true"], ["600x", "false"]] and o["day"] == "today"
    assert o["lanes"] == [
        "Ada: working from 06:30 to 12:10; working from 13:20 to 16:00; idle the rest of the time.",
        "Bruno: working from 08:30 to 09:20; waiting for you from 09:20 to 12:10; working from 13:40 to 16:00; idle the rest of the time.",
        "Clara: working from 09:30 to 10:40; waiting for you from 10:40 to 11:50; working from 13:40 to 16:00; idle the rest of the time.",
    ]
    assert o["range"][1] == "09:30"
    assert o["chrome"] == [True, True, True, True, True], "the top bar, the follow bar, the list and the toast stay; the frame's feed is not drawn"
    calls = [c[0] if c[0] not in ("speed", "tab", "view") else c for c in out["calls"]]
    assert calls[:6] == ["pause", "previous", "next", "back", ["speed", 600], ["tab", "feed"]]
    assert ["tab", "team"] in out["calls"] and ["tab", "replay"] not in out["calls"], "Feed and Team end the replay; Replay is the tab already"
    assert out["calls"].count(["back"]) == 2, "Escape ends the replay as Back to live does"
    c = out["closed"]
    assert c["deskCls"] == "wb-scr-desk has-follow wb-scr-11-desk has-panel"
    assert c["card"] == ["pui-card wb-scr-11-card", "Replay, closed"] and c["tabs"] == [["Feed", "false"], ["Team", "false"], ["Replay", "true"]]
    assert c["mini"] and c["noTrack"], "closed: the tabs and the mini player, no day, speeds or track"
    assert c["handle"] == ["Show the feed", "false"]
    assert ["view", "closed"] in out["calls"] and ["view", "open"] in out["calls"]
    assert out["reopened"] == "pui-card wb-scr-11-card is-open"
    assert out["ended"] == {"badge": "Replay 24:00", "again": True, "nextOff": True}


@needs_node
def test_the_timelapse_on_the_phone_holds_the_tab_and_the_mini_player_in_the_sheet(tmp_path):
    out = node(tmp_path, PROBE)
    p = out["phoneOpen"]
    assert p["position"] == "half" and p["region"] == "Replay, half"
    assert p["worldKids"] == ["ground is-phone", "wb-blk wb-blk-rp-tint", "wb-scr-11-badge"] and p["badge"] == "Replay 09:30"
    assert p["tabs"] == [["Feed", "false"], ["Team", "false"], ["Replay", "true"]] and p["track"]
    assert p["toasts"] and p["follow"] and p["rail"], "the phone board draws no toast; the follow bar and the agents' row stay"
    m = out["phoneMini"]
    assert m["position"] == "collapsed" and m["inSheet"]
    assert m["lineCls"] == "pui-card-header wb-scr-11-head is-line is-phone"
    assert m["tabs"] == [["Feed", "false"], ["Team", "false"], ["Replay", "true"]]
    assert "Replay 09:30" in m["text"] and "Back to live" in m["text"]
    assert out["tapped"] == "half", "a tap on the line outside its buttons opens the sheet on its Replay tab"


@needs_node
def test_the_demo_returns_the_four_frames_with_the_boards_words(tmp_path):
    out = node(tmp_path, PROBE)
    demo = out["demo"]
    assert sorted(demo) == ["s11-c", "s11-c-mini", "s11-p", "s11-p-mini"]
    assert {k: v["caption"] for k, v in demo.items()} == {
        "s11-c": "1440 px, the bottom panel open on its Replay tab", "s11-p": "390 px, the sheet on its Replay tab at half",
        "s11-c-mini": "1440 px, closed, the mini player", "s11-p-mini": "390 px, the mini player in place of the marquee",
    }
    assert demo["s11-c"]["card"] == "pui-card wb-scr-11-card is-open" and demo["s11-c-mini"]["card"] == "pui-card wb-scr-11-card"
    assert demo["s11-c-mini"]["mini"] and demo["s11-p-mini"]["mini"]
    assert all(v["badge"] == "Replay 09:30" for v in demo.values())
    assert out["stepped"] == "Replay 13:20", "next change moves the playhead to the next task's start"
    assert out["paused"], "pause turns the button into Play"


KEEPS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/timelapse.js";
import { frames, REPLAY } from "@DEMO@/screen-timelapse.js";
import { agentLook, dressDesk } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const q = (root, sel) => root.querySelector(sel);
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
const named = (root, name) => all(root, "button").find((b) => b.attrs["aria-label"] === name || b.textContent === name);
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const handlers = { onBack: log("back"), onView: log("view") };

// the computer: a plain set (a tick of the clock, a control) takes no node of the panel out of the page, so the focus stays where the person put it
const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(desk.frame);
desk.set({ view: "open", replay: REPLAY });
const panel = q(desk.el, ".wb-scr-11-panel");
const card = panel.children[0], handle = panel.children[1];
const kept = [card, ...card.children, handle];
const before = kept.map((n) => n.dropped || 0);
named(card, "Pause").focus();
for (const minute of [571, 572, 573]) desk.set({ view: "open", replay: { ...REPLAY, minute } });
desk.set({ view: "open", replay: { ...REPLAY, minute: 574, playback: "paused", speed: 60 } });
const deskKeeps = { dropped: kept.map((n, i) => (n.dropped || 0) - before[i]), same: panel.children[1] === handle && card.children[0] === kept[1],
  badge: q(desk.el, ".wb-scr-11-badge").textContent };
// the handle still closes the panel; the new handle keeps the focus
handle.focus();
handle.click();
const closedHandle = panel.children[1];
const afterToggle = { focused: document.activeElement === closedHandle, expanded: closedHandle.attrs["aria-expanded"], kids: panel.children.length };

// Escape: an Escape the top bar closed a popover with, or one a part marked handled, is not the replay's
const esc = (target, extra = {}) => desk.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", target, defaultPrevented: false, ...extra }));
esc(desk.frame.top.el.children[1]);
esc(desk.frame.top.el);
esc(card, { defaultPrevented: true });
const escTop = calls.filter((c) => c[0] === "back").length;
esc(card);
const escCard = calls.filter((c) => c[0] === "back").length;

// the phone: where the person puts the sheet stays where it is through the next set
const mark = calls.length;
const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
phone.set({ view: "open", replay: REPLAY });
const sheet = phone.frame.shell.sheet;
sheet.setPosition("collapsed");   // the grip, a drag or Escape
phone.set({ view: "open", replay: { ...REPLAY, minute: 571 } });
const afterGrip = sheet.position();
const viewCalls = calls.slice(mark).filter((c) => c[0] === "view");
phone.set({ view: "closed", replay: { ...REPLAY, minute: 572 } });
const line = q(phone.el, ".wb-scr-11-head.is-line");
line.listeners.click.forEach((fn) => fn({ target: line }));
const tapped = sheet.position();
const viewAfterTap = calls.filter((c) => c[0] === "view").slice(-1)[0];

// the demo's phone frames, which hand back the model they are told
const drawn = frames({ backdrop });
const mini = drawn["s11-p-mini"].el;
const miniSheet = q(mini, ".wb-blk-psheet");
const miniLine = q(mini, ".wb-scr-11-head.is-line");
miniLine.listeners.click.forEach((fn) => fn({ target: miniLine }));
const miniTapped = miniSheet.classList.contains("is-half");
named(mini, "Pause").click();
const miniAfterPause = miniSheet.classList.contains("is-half");
const half = drawn["s11-p"].el;
const halfSheet = q(half, ".wb-blk-psheet");
halfSheet.listeners.keydown.forEach((fn) => fn({ key: "Escape", target: halfSheet, stopPropagation() {}, preventDefault() {} }));
const halfDown = halfSheet.classList.contains("is-half");
named(half, "Pause").click();
const halfAfterPause = halfSheet.classList.contains("is-half");
console.log(JSON.stringify({ deskKeeps, afterToggle, escTop, escCard, afterGrip, viewCalls, tapped, viewAfterTap, miniTapped, miniAfterPause, halfDown, halfAfterPause }));
"""


@needs_node
def test_a_plain_set_leaves_the_panel_in_place_so_the_keyboard_keeps_its_focus(tmp_path):
    out = node(tmp_path, KEEPS)
    k = out["deskKeeps"]
    assert k["dropped"] == [0, 0, 0, 0], "the card, its head, the replay's body and the handle stay in the page through every set"
    assert k["same"] and k["badge"] == "Replay 09:34"
    assert out["afterToggle"] == {"focused": True, "expanded": "false", "kids": 2}, "the handle still toggles the view and keeps the focus"


@needs_node
def test_an_escape_the_top_bar_or_a_part_handled_does_not_end_the_replay(tmp_path):
    out = node(tmp_path, KEEPS)
    assert out["escTop"] == 0, "an Escape from the top bar closes its popover; one marked handled is not the replay's"
    assert out["escCard"] == 1, "an Escape anywhere else ends the replay"


@needs_node
def test_on_the_phone_the_sheet_stays_where_the_person_put_it(tmp_path):
    out = node(tmp_path, KEEPS)
    assert out["afterGrip"] == "collapsed" and out["viewCalls"] == [["view", "closed"]], \
        "the sheet brought down by the person stays down on the next set, and the caller is told"
    assert out["tapped"] == "half" and out["viewAfterTap"] == ["view", "open"], "a tap on the line opens the sheet and tells the caller"
    assert out["miniTapped"] and out["miniAfterPause"], "opened from the mini player's line, the sheet stays at half when the replay is paused"
    assert not out["halfDown"] and not out["halfAfterPause"], "brought down with Escape, the sheet stays down when the replay is paused"


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    return text.split("/* --- SCREEN-11 Timelapse --- */\n", 1)[1].split("/* --- SCREEN-12", 1)[0]


def test_its_section_of_the_stylesheet_is_one_line_rules_in_its_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n") and body.strip(), "the section holds its rules and ends with two blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-11-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|wb-blk", line), line


def test_the_open_panel_stands_at_the_boards_height_and_the_tabs_ring_sits_inside():
    body = section()
    assert ".wb-scr-desk.wb-scr-11-desk { --wb-scr-feed-h: 208px; }" in body, "board s11-c pins the open replay panel at 208 px"
    assert ".wb-scr-11-head > :first-child > :focus-visible { outline-offset: -2px; }" in body, "the tab's focus ring sits as the feed's does"


def test_the_screen_composes_the_blocks_and_copies_none():
    text = (INTERFACE / "js" / "screens" / "timelapse.js").read_text(encoding="utf-8")
    for block in ("../blocks/feed.js", "../blocks/replay-body.js", "../blocks/mini-player.js", "../blocks/replay-tab.js", "./frame.js"):
        assert f'from "{block}"' in text, block
    assert "wb-blk" not in text and "querySelectorAll" not in text
