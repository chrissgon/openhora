"""Tests of SCREEN-2, the City view (interface/js/screens/city_view.js, its demo interface/demo/screen-city_view.js with its data, and its section of
interface/css/screens.css): the boards s2-c and s2-p and the states they list (UB-11c). In Node with the shared fake document: the blocks the screen
composes on a computer and on a phone, the buildings where the boards draw them with their labels, a building opening its project, the pointer and the
twin list's focus marking a building, each state (loading, one building, empty with the start line and Copy, the service unreachable with Try again, the
canvas not available), and the frames the demo returns; then the stylesheet's section as text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_city_view.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "city_view.js"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


PRELUDE = r"""
import "@FAKE@";
import { createScreen, SLOTS, UNREACHABLE, CITY_ART } from "@JS@/screens/city_view.js";
import { cityModel, START_COMMAND } from "@DEMO@/screen-city_view-data.js";
import { agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `building is-${layout}`); return n; };
const calls = [];
const handlers = { onOpen: (id) => calls.push(["open", id]), onRetry: () => calls.push(["retry"]), controls: { onFit: () => calls.push(["fit"]) },
  copy: async () => true, later: () => {} };
const make = (layout, state) => { const s = createScreen({ layout, backdrop, handlers, agentLook }); s.set(cityModel(state)); return s; };
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
const cls = (n) => n.attrs.class;
const bld = (s) => all(s.el, ".wb-scr-02-bld").map((b) => ({ label: b.attrs["aria-label"], cls: cls(b), name: b.textContent,
  x: b.style.props["--wb-x"], y: b.style.props["--wb-y"], w: `${Number(b.querySelector(".wb-scr-02-sizer").attrs.width) + 2}px`, h: `${Number(b.querySelector(".wb-scr-02-sizer").attrs.height) + 2}px`,   // the sizer inside the 1 px border
  marked: all(b, ".wb-blk-wp-ring").length, selected: all(b, ".wb-blk-wp-blabel").map(cls) }));
const city = (s) => s.el.querySelector(".wb-scr-02-city");
"""


@needs_node
def test_the_computer_frame_composes_the_city_and_the_chrome_the_board_draws(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
const s = make("desk", "ready");
const f = s.frame;
console.log(JSON.stringify({
  parts: { follow: f.follow === null, rail: f.rail === null, top: !!f.top, list: !!f.list, toasts: !!f.toasts, controls: !!f.controls, panel: !!f.panel },
  kids: s.el.children.map(cls), frameCls: cls(s.el), world: f.world.children.map(cls), building: s.el.textContent.includes("SCREEN-3"),
  backdropUsed: all(s.el, ".building").length,
  state: city(s).attrs["data-state"], caption: s.el.querySelector(".wb-scr-02-cap").textContent, capHidden: s.el.querySelector(".wb-scr-02-cap").hidden,
  buildings: bld(s), slots: SLOTS.desk,
  top: f.top.el.textContent,
  list: f.list.el.textContent, tab: all(f.list.el, "[role=tab]").map((t) => [t.textContent, t.attrs["aria-selected"]]),
  toast: f.toasts.el.textContent, controls: all(f.controls.el, "button").map((b) => b.attrs["aria-label"]),
  panel: f.panel.el.textContent, panelCls: cls(s.el), overlay: { hidden: f.overlay.hidden, kids: f.overlay.children.length },
  twin: { cls: cls(s.el.querySelector(".wb-blk-wp-twin")), title: s.el.querySelector(".wb-blk-wp-twin").attrs["aria-label"],
    entries: all(s.el.querySelector(".wb-scr-02-twin"), "button").map((b) => b.textContent), hidden: s.el.querySelector(".wb-scr-02-twin").hidden },
  stateHidden: s.el.querySelector(".wb-scr-02-state").hidden,
}));
""")
    assert out["parts"] == {"follow": True, "rail": True, "top": True, "list": True, "toasts": True, "controls": True, "panel": True}, \
        "the city has no follow bar and no rail"
    assert out["frameCls"].startswith("wb-scr-desk") and "wb-scr-02-desk" in out["frameCls"] and "has-follow" not in out["frameCls"]
    assert out["world"] == ["wb-scr-02-city is-desk"] and out["backdropUsed"] == 0, "the city is the screen's own world; the building is not drawn"
    assert out["state"] == "ready" and out["caption"] == "city art: not exported yet" and not out["capHidden"]
    assert [b["label"] for b in out["buildings"]] == ["Open Northwind site", "Open Harbor app", "Open Atlas docs"]
    assert [b["name"] for b in out["buildings"]] == ["Northwind site", "Harbor app", "Atlas docs"], "each building wears its label"
    assert [(b["x"], b["y"], b["w"], b["h"]) for b in out["buildings"]] == [("500px", "130px", "240px", "170px"), ("780px", "636px", "240px", "170px"),
                                                                          ("1100px", "130px", "240px", "170px")], "where the board draws them"
    assert all(b["marked"] == 0 and b["selected"] == ["wb-blk-wp-blabel wb-blk-wp-at"] for b in out["buildings"]), "no building is pointed at by default"
    assert "openhora" in out["top"] and "Northwind site" in out["top"] and "$2.41 today" in out["top"]
    assert out["tab"] == [["Rooms", "true"], ["Places", "false"]]
    assert all(word in out["list"] for word in ("Northwind site", "Reception", "Engineering", "Ada", "writing site/pricing.html", "Marketing", "Bruno",
                                                 "waiting for a reply", "Design", "Clara", "Harbor app", "Atlas docs", "Project"))
    assert "Bruno" in out["toast"] and "needs you in" in out["toast"] and "Answer" in out["toast"]
    assert out["controls"] == ["Zoom out", "Zoom in", "Fit the world"], "the board's world controls: no Edit the office in the city"
    assert all(word in out["panel"] for word in ("Feed", "Team", "Replay", "3 new", "10:42", "Ada", "writing site/pricing.html"))
    assert "is-panel-open" not in out["panelCls"] and "is-panel-hidden" not in out["panelCls"], "the bottom panel is closed on its line"
    assert out["overlay"] == {"hidden": True, "kids": 0}
    assert "is-clipped" in out["twin"]["cls"] and out["twin"]["title"] == "Projects" and not out["twin"]["hidden"]
    assert out["twin"]["entries"] == ["Northwind site", "Harbor app", "Atlas docs"], "the keyboard's twin of the buildings, clipped until it holds the focus"
    assert out["stateHidden"]


@needs_node
def test_the_phone_frame_composes_the_shell_without_follow_bar_rail_or_toasts(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
const s = make("phone", "ready");
const f = s.frame;
console.log(JSON.stringify({
  parts: [f.follow, f.rail, f.toasts].map((p) => p === null), list: !!f.list, listShown: f.shell.el.textContent.includes("Back to the city"),
  cls: cls(s.el), world: all(f.shell.el, ".wb-scr-02-city").map(cls), backdropUsed: all(s.el, ".building").length,
  bar: all(f.shell.el, "button").map((b) => b.attrs["aria-label"]).filter(Boolean),
  text: f.shell.el.textContent, buildings: bld(s), notice: f.shell.el.textContent.includes("Cannot reach"),
}));
""")
    assert out["parts"] == [True, True, True], "s2-p draws no follow bar, no agents' row and no toasts"
    assert out["list"] and not out["listShown"], "the list is made, and opens in the shell's drawer only when asked"
    assert "wb-scr-phone" in out["cls"] and "wb-scr-02-phone" in out["cls"]
    assert out["world"] == ["wb-scr-02-city is-phone"] and out["backdropUsed"] == 0
    for label in ("Help", "Settings", "Fit the world", "Go to the next project", "Show the list", "Show the feed", "Zoom out", "Zoom in"):
        assert label in out["bar"], label
    assert "Northwind site" in out["text"] and "$2.41 today" in out["text"] and "city art: not exported yet" in out["text"]
    assert "writing site/pricing.html" in out["text"], "the feed's line in the sheet"
    assert [(b["label"], b["x"], b["y"], b["w"], b["h"]) for b in out["buildings"]] == [
        ("Open Northwind site", "25px", "220px", "150px", "100px"), ("Open Harbor app", "120px", "544px", "150px", "100px"),
        ("Open Atlas docs", "215px", "220px", "150px", "100px")]
    assert not out["notice"]


@needs_node
def test_a_building_opens_its_project_and_the_pointer_or_the_twin_marks_it(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
const s = make("desk", "ready");
const boxes = () => all(s.el, ".wb-scr-02-bld");
boxes()[1].click();
const harbor = boxes()[1];
for (const fn of harbor.listeners.pointerenter) fn({ pointerType: "touch" });
const touched = bld(s);
for (const fn of harbor.listeners.pointerenter) fn({ pointerType: "mouse" });
const hovered = bld(s);
const same = boxes()[1] === harbor;
for (const fn of harbor.listeners.pointerleave) fn({});
const left = bld(s);
const twinButtons = all(s.el.querySelector(".wb-scr-02-twin"), "button");
for (const fn of twinButtons[2].listeners.focus) fn({});
const focused = bld(s);
twinButtons[2].click();
for (const fn of twinButtons[2].listeners.blur) fn({});
const blurred = bld(s);
s.set({ ...cityModel("ready"), pointed: "northwind-site" });
const given = bld(s);
all(s.frame.controls.el, "button")[2].click();
const labelClick = boxes()[0].querySelector(".wb-blk-wp-blabel");
console.log(JSON.stringify({ calls, touched, hovered, same, left, focused, blurred, given, labelInside: !!labelClick }));
""")
    assert out["calls"] == [["open", "harbor-app"], ["open", "atlas-docs"], ["fit"]], "a building and a twin entry open the project; the controls are the frame's"
    assert [b["marked"] for b in out["touched"]] == [0, 0, 0], "a touch leaves no mark"
    assert [b["marked"] for b in out["hovered"]] == [0, 1, 0] and "is-pointed" in out["hovered"][1]["cls"]
    assert out["hovered"][1]["selected"] == ["wb-blk-wp-blabel is-selected wb-blk-wp-at"], "the pointed building's label takes the theme edge"
    assert out["same"], "marking keeps the building's box, so the pointer never leaves it by a redraw"
    assert [b["marked"] for b in out["left"]] == [0, 0, 0]
    assert [b["marked"] for b in out["focused"]] == [0, 0, 1], "the focused twin entry marks the building it names"
    assert [b["marked"] for b in out["blurred"]] == [0, 0, 0]
    assert [b["marked"] for b in out["given"]] == [1, 0, 0], "the model may name the building pointed at"
    assert out["labelInside"], "the label stands in the building's box, so a click on it opens the building too"


STATES = PRELUDE + r"""
const read = (layout, state) => {
  const s = make(layout, state);
  const st = s.el.querySelector(".wb-scr-02-state");
  return { state: city(s).attrs["data-state"], buildings: bld(s).map((b) => b.name), cap: !s.el.querySelector(".wb-scr-02-cap").hidden,
    twinHidden: s.el.querySelector(".wb-scr-02-twin").hidden, stateHidden: st.hidden, stateText: st.textContent,
    stateCls: st.children.map(cls), fallbackTwin: all(st, "button").map((b) => b.attrs["aria-label"] || b.textContent),
    overlay: s.frame.overlay ? { cls: cls(s.frame.overlay), text: s.frame.overlay.textContent, hidden: s.frame.overlay.hidden } : null,
    frameCls: cls(s.el), text: s.el.textContent, s };
};
const strip = ({ s, ...rest }) => rest;
const desk = {}; const phone = {};
for (const state of ["ready", "loading", "one", "empty", "unreachable", "no-canvas"]) { desk[state] = read("desk", state); phone[state] = read("phone", state); }
const retry = all(desk.unreachable.s.frame.overlay, "button").find((b) => b.textContent === "Try again");
retry.click();
const back = desk.unreachable.s; back.set(cityModel("ready"));
const cleared = { overlay: back.frame.overlay.hidden, banded: cls(back.el).includes("wb-scr-02-banded") };
const copy = all(desk.empty.s.el.querySelector(".wb-scr-02-state"), "button").map((b) => b.attrs["aria-label"]);
const switcher = desk.one.s.frame.top.el.textContent;
const swap = all(desk.one.s.frame.top.el, "button").map((b) => b.attrs["aria-label"]).filter(Boolean);
const swapMany = all(desk.ready.s.frame.top.el, "button").map((b) => b.attrs["aria-label"]).filter(Boolean);
const shown = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, strip(v)]));
console.log(JSON.stringify({ desk: shown(desk), phone: shown(phone), calls, cleared, copy, switcher, swap, swapMany, start: START_COMMAND, unreachable: UNREACHABLE }));
"""


@needs_node
def test_every_state_the_boards_list_is_drawn(tmp_path):
    out = node(tmp_path, STATES)
    desk, phone = out["desk"], out["phone"]
    three = ["Northwind site", "Harbor app", "Atlas docs"]
    for side in (desk, phone):
        assert side["ready"]["buildings"] == three and side["ready"]["stateHidden"]
        loading = side["loading"]
        assert loading["state"] == "loading" and loading["buildings"] == [] and loading["cap"] and loading["twinHidden"] and loading["stateHidden"], \
            "no building is drawn until the read answers"
        assert side["one"]["buildings"] == ["Northwind site"], "one building: the one project the service holds"
        empty = side["empty"]
        assert empty["buildings"] == [] and not empty["stateHidden"] and empty["cap"]
        assert "The service has no project. Start it with --project <folder>." in empty["stateText"] and out["start"] in empty["stateText"]
        unreachable = side["unreachable"]
        assert unreachable["buildings"] == three, "the city last read stays drawn"
        nocanvas = side["no-canvas"]
        assert nocanvas["buildings"] == [] and not nocanvas["cap"] and nocanvas["twinHidden"] and not nocanvas["stateHidden"]
        assert "This browser cannot draw the city. Every project is listed below." in nocanvas["stateText"]
        assert nocanvas["fallbackTwin"] == ["Northwind site, 4 agents, a decision waits", "Harbor app, 3 agents, a decision waits",
                                            "Atlas docs, 2 agents, a decision waits"], "the twin list Projects, shown whole"
    # the closest the blocks allow (block gaps): the list's own loading line and the closed panel with no newest line, where UB-11c writes
    # "Loading the projects...", "Loading the feed..." and "Nothing happened on this day."
    assert "Loading the agents..." in desk["loading"]["text"] and "10:42" not in desk["loading"]["text"]
    assert "10:42" not in desk["empty"]["text"] and "3 new" not in desk["empty"]["text"]
    assert out["copy"] == ["Copy: start the service"], "the start line's Copy field"
    band = desk["unreachable"]["overlay"]
    assert band["cls"] == "wb-scr-overlay is-free" and not band["hidden"] and out["unreachable"] in band["text"] and "Try again" in band["text"], \
        "the band in the follow bar's place, with Try again"
    assert "wb-scr-02-banded" in desk["unreachable"]["frameCls"], "the list stands under the band"
    assert desk["ready"]["overlay"]["hidden"] and "wb-scr-02-banded" not in desk["ready"]["frameCls"]
    assert ["retry"] in out["calls"] and out["cleared"] == {"overlay": True, "banded": False}
    assert "Cannot reach the service at 192.0.2.10:8443." in phone["unreachable"]["text"], "the phone's notice under the spend row"
    assert "Cannot reach" not in phone["ready"]["text"]
    assert "Go to the next project" not in out["swap"] and "Go to the next project" in out["swapMany"], \
        "one project: the swap button is not drawn"


@needs_node
def test_the_demo_draws_the_boards_two_frames_with_their_captions(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-city_view.js";
import { SCREENS } from "@DEMO@/screens.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `building is-${layout}`); return n; };
const drawn = frames({ backdrop });
const entry = SCREENS.find((s) => s.slug === "city_view");
console.log(JSON.stringify({
  ids: Object.keys(drawn), registered: [...entry.frames, ...entry.views, ...entry.holidays],
  captions: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.caption])),
  cls: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.el.attrs.class])),
  texts: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.el.textContent.includes("Harbor app")])),
}));
""")
    assert out["ids"] == out["registered"] == ["s2-c", "s2-p"]
    assert out["captions"] == {"s2-c": "1440 px, default", "s2-p": "390 px, default (phone layout of SCREEN-26)"}
    assert "wb-scr-desk" in out["cls"]["s2-c"] and "wb-scr-phone" in out["cls"]["s2-p"]
    assert out["texts"] == {"s2-c": True, "s2-p": True}


def test_the_screen_module_keeps_the_rules_of_a_screen():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text and "querySelectorAll" not in text and "style=" not in text
    assert "export function createScreen(" in text


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    found = re.search(r"(?ms)^/\* --- SCREEN-02 City view --- \*/\n(.*?)^/\* --- SCREEN-03 ", text)
    assert found, "the section of SCREEN-02"
    return found.group(1)


def test_the_stylesheet_section_is_one_line_rules_in_the_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n") and body.strip(), "the section has rules and ends with two blank lines"
    lines = [ln for ln in body.splitlines() if ln.strip()]
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-02-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        assert ".wb-blk" not in line
    assert any(ln.startswith(".wb-scr-02-bld {") and "dashed" in ln for ln in lines), "the building's dashed place"
    assert any(ln.startswith(".wb-scr-02-band {") and "var(--wb-control-h)" in ln for ln in lines) and any(ln.startswith(".wb-scr-desk.wb-scr-02-banded {") for ln in lines)


PHONE_CONTROLS = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-city_view.js";
const el = frames({ backdrop: () => document.createElement("div") })["s2-p"].el;
const byLabel = (word) => Array.from(el.querySelectorAll("[aria-label]")).find((n) => n.getAttribute("aria-label") === word) || null;
const q = (s) => el.querySelector(s);
const state = () => ({ drawer: q(".wb-blk-pdrawer").hidden ? null : q(".wb-blk-pdrawer").textContent, listButton: byLabel("Show the list").getAttribute("aria-expanded"),
  sheet: q(".wb-blk-psheet").getAttribute("aria-label") });
const out = { first: state() };
byLabel("Show the list").click(); out.list = state();
out.noHandle = byLabel("Hide the list") === null;
byLabel("Show the list").click(); out.handle = state();
q(".wb-blk-pspend-btn").click(); out.spend = { ...state(), body: q(".wb-blk-psheet-body").textContent };
q(".wb-blk-psheet-body [aria-label=Close]").click(); out.spendClosed = state();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_phones_list_and_spend_buttons_open_the_drawer_and_the_meters(tmp_path):
    out = node(tmp_path, PHONE_CONTROLS)
    assert out["first"]["drawer"] is None and out["first"]["listButton"] == "false"
    assert out["list"]["drawer"] is not None and "Northwind site" in out["list"]["drawer"] and out["list"]["listButton"] == "true", "List opens the drawer"
    assert "Back to the city" not in out["list"]["drawer"] and out["noHandle"], "the city's drawer spans the column, with no handle and no way back"
    assert out["handle"]["drawer"] is None, "the List button closes the drawer"
    assert out["spend"]["sheet"] == "Spend today, half" and "main-key" in out["spend"]["body"], "the spend row opens every meter in the sheet"
    assert out["spendClosed"]["sheet"] == "Feed, one line"
