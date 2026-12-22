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
import { createScreen, UNREACHABLE } from "@JS@/screens/city_view.js";
import { worldPainter } from "@JS@/app/city-art.js";
import { createPaintService } from "@JS@/app/paint-service.js";
import { cityModel, worldView, START_COMMAND, DESK_MEASURE, PHONE_MEASURE } from "@DEMO@/screen-city_view-data.js";
import { agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `building is-${layout}`); return n; };
const frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
const pump = async (n = 6) => { for (let i = 0; i < n; i++) { for (const f of frameQueue.splice(0)) f(performance.now()); await new Promise((r) => setTimeout(r, 4)); } };
const service = createPaintService({ worker: false });
const painter = worldPainter(service);
const calls = [];
const handlers = { onOpen: (id) => calls.push(["open", id]), toasts: { onRetry: () => calls.push(["retry"]) }, controls: { onFit: () => calls.push(["fit"]) },
  copy: async () => true, later: () => {} };
const measure = (layout) => () => { const m = layout === "phone" ? PHONE_MEASURE : DESK_MEASURE; return { ...m, insets: { ...m.insets } }; };
/** the state's model with the city's world in the states that draw the buildings */
const modelOf = (layout, state) => {
  const base = cityModel(state, layout);
  if (!(state === "ready" || state === "unreachable" || state === "one")) return base;
  const w = worldView("fit", layout, null, state === "one" ? 1 : 3).model;
  return { ...base, plan: w.plan, decor: w.decor, facades: w.facades, interiors: {}, light: w.light, projects: state === "one" ? base.projects : w.projects };
};
const make = (layout, state) => { const s = createScreen({ layout, backdrop, handlers, agentLook, painter, service, view: { measure: measure(layout) } }); s.set(modelOf(layout, state)); return s; };
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
const cls = (n) => n.attrs.class;
const names = (s) => all(s.el.querySelector(".wb-scr-02-twin"), "button").map((b) => b.textContent);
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
  state: city(s).attrs["data-state"], caps: all(s.el, ".wb-scr-02-cap").length, text: s.el.textContent,
  buildings: names(s), labels: all(s.el, ".wb-blk-wp-blabel").length,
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
    assert out["state"] == "ready" and out["caps"] == 0 and "not exported" not in out["text"], "the caption of the missing art is gone"
    assert out["buildings"] == ["Northwind site", "Harbor app", "Atlas docs"], "one building per project, in the plan's order, named by the twin list"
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
def test_the_phone_frame_composes_the_shell_without_follow_bar_or_rail_and_with_a_toasts_place_for_the_notice(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
const s = make("phone", "ready");
const f = s.frame;
console.log(JSON.stringify({
  parts: [f.follow, f.rail, f.toasts].map((p) => p === null), list: !!f.list, listShown: f.shell.el.textContent.includes("Back to the city"),
  cls: cls(s.el), world: all(f.shell.el, ".wb-scr-02-city").map(cls), backdropUsed: all(s.el, ".building").length,
  bar: all(f.shell.el, "button").map((b) => b.attrs["aria-label"]).filter(Boolean),
  text: f.shell.el.textContent, buildings: names(s), notice: f.shell.el.textContent.includes("Cannot reach"), decisions: all(f.shell.el, ".wb-blk-toast").length,
}));
""")
    assert out["parts"] == [True, True, False], "s2-p draws no follow bar and no agents' row; its toasts place holds the terminal toast alone"
    assert out["decisions"] == 0, "no decision toast on the city's phone board"
    assert out["list"] and not out["listShown"], "the list is made, and opens in the shell's drawer only when asked"
    assert "wb-scr-phone" in out["cls"] and "wb-scr-02-phone" in out["cls"]
    assert out["world"] == ["wb-scr-02-city is-phone"] and out["backdropUsed"] == 0
    for label in ("Help", "Settings", "Fit the world", "Go to the next project", "Show the list", "Show the feed", "Zoom out", "Zoom in"):
        assert label in out["bar"], label
    assert "Northwind site" in out["text"] and "$2.41 today" in out["text"] and "not exported" not in out["text"]
    assert "writing site/pricing.html" in out["text"], "the feed's line in the sheet"
    assert out["buildings"] == ["Northwind site", "Harbor app", "Atlas docs"]
    assert not out["notice"]


@needs_node
def test_a_building_opens_its_project_and_the_twins_focus_marks_it(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
const s = make("desk", "ready");
await pump(6);
const twinButtons = all(s.el.querySelector(".wb-scr-02-twin"), "button");
const marked = () => all(s.el, ".wb-blk-wp-blabel").filter((n) => cls(n).includes("is-selected")).map((n) => n.attrs["data-project"]);
twinButtons[1].click();
const before = marked();
for (const fn of twinButtons[2].listeners.focus) fn({});
await pump(3);
const focused = marked();
twinButtons[2].click();
for (const fn of twinButtons[2].listeners.blur) fn({});
await pump(3);
const blurred = marked();
all(s.frame.controls.el, "button")[2].click();
console.log(JSON.stringify({ calls, before, focused, blurred }));
""")
    assert out["calls"] == [["open", "harbor-app"], ["open", "atlas-docs"], ["fit"]], "a twin entry opens the project; the controls are the frame's"
    assert out["before"] == [] and out["blurred"] == [], "no building is marked by default or after the focus leaves"
    assert out["focused"] == ["atlas-docs"], "the focused twin entry marks the building it names: its label takes the theme edge"


STATES = PRELUDE + r"""
const read = (layout, state) => {
  const s = make(layout, state);
  const st = s.el.querySelector(".wb-scr-02-state");
  return { state: city(s).attrs["data-state"], buildings: names(s), ground: 1,
    twinHidden: s.el.querySelector(".wb-scr-02-twin").hidden, stateHidden: st.hidden, stateText: st.textContent,
    stateCls: st.children.map(cls), fallbackTwin: all(st, "button").map((b) => b.attrs["aria-label"] || b.textContent),
    overlay: s.frame.overlay ? { cls: cls(s.frame.overlay), text: s.frame.overlay.textContent, hidden: s.frame.overlay.hidden } : null,
    toast: (() => { const t = s.el.querySelector(".wb-blk-toast-term"); return t ? { text: t.textContent, place: Boolean(t.parent && t.parent.parent && cls(t.parent.parent).includes("ptoasts")) } : null; })(),
    dim: cls(s.el).includes("is-dim") || Boolean(s.el.querySelector(".wb-blk-phone.is-dim")),
    frameCls: cls(s.el), text: s.el.textContent, s };
};
const strip = ({ s, ...rest }) => rest;
const desk = {}; const phone = {};
for (const state of ["ready", "loading", "one", "empty", "unreachable", "no-canvas"]) { desk[state] = read("desk", state); phone[state] = read("phone", state); }
const retry = all(desk.unreachable.s.frame.toasts.el, "button").find((b) => b.textContent === "Try again");
retry.click();
const back = desk.unreachable.s; back.set(cityModel("ready"));
const cleared = { overlay: back.frame.overlay.hidden, toast: all(back.el, ".wb-blk-toast-term").length, band: back.el.querySelector(".wb-scr-02-band") === null };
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
        assert loading["state"] == "loading" and loading["buildings"] == [] and loading["twinHidden"] and loading["stateHidden"], \
            "no building is drawn until the read answers"
        assert side["one"]["buildings"] == ["Northwind site"], "one building: the one project the service holds"
        empty = side["empty"]
        assert empty["buildings"] == [] and not empty["stateHidden"]
        assert "The service has no project. Start it with --project <folder>." in empty["stateText"] and out["start"] in empty["stateText"]
        unreachable = side["unreachable"]
        assert unreachable["buildings"] == three, "the city last read stays drawn"
        nocanvas = side["no-canvas"]
        assert nocanvas["buildings"] == [] and nocanvas["twinHidden"] and not nocanvas["stateHidden"]
        assert "This browser cannot draw the city. Every project is listed below." in nocanvas["stateText"]
        assert nocanvas["fallbackTwin"] == ["Northwind site, 4 agents, a decision waits", "Harbor app, 3 agents, a decision waits",
                                            "Atlas docs, 2 agents, a decision waits"], "the twin list Projects, shown whole"
    # the closest the blocks allow (block gaps): the list's own loading line and the closed panel with no newest line, where UB-11c writes
    # "Loading the projects...", "Loading the feed..." and "Nothing happened on this day."
    assert "Loading the agents..." in desk["loading"]["text"] and "10:42" not in desk["loading"]["text"]
    assert "10:42" not in desk["empty"]["text"] and "3 new" not in desk["empty"]["text"]
    assert out["copy"] == ["Copy: start the service"], "the start line's Copy field"
    toast = desk["unreachable"]["toast"]
    assert toast and out["unreachable"] in toast["text"] and "Try again" in toast["text"], "the terminal toast with Try again, in the toasts stack"
    assert desk["unreachable"]["overlay"]["hidden"] and "wb-scr-02-banded" not in desk["unreachable"]["frameCls"], "no band, and nothing takes the overlay place"
    assert desk["ready"]["toast"] is None and desk["ready"]["overlay"]["hidden"]
    assert ["retry"] in out["calls"] and out["cleared"] == {"overlay": True, "toast": 0, "band": True}
    assert "Cannot reach the service at 192.0.2.10:8443." in phone["unreachable"]["toast"]["text"] and "Try again" not in phone["unreachable"]["toast"]["text"], \
        "the phone's terminal toast names the address and has no Try again (it polls)"
    assert phone["unreachable"]["dim"] and phone["unreachable"]["toast"]["place"] and phone["ready"]["toast"] is None and not phone["ready"]["dim"]
    assert "Go to the next project" not in out["swap"] and "Go to the next project" in out["swapMany"], \
        "one project: the swap button is not drawn"


@needs_node
def test_the_demo_draws_the_boards_frames_and_the_two_dressed_cities_with_their_captions(tmp_path):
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
  dress: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.el.querySelector(".wb-scr-02-city").attrs["data-dress"] || null])),
}));
""")
    assert sorted(out["ids"]) == sorted(out["registered"]) and len(out["ids"]) == 24
    for wanted in ("s2-c", "s2-p", "s2-c-christmas", "s2-c-carnival", "s2-c-fit", "s2-c-1-16", "s2-c-1-8", "s2-c-half", "s2-c-fade", "s3-c-world", "s3-c-night", "s2-c-night",
                   "s2-p-city", "s3-p-world", "s2-p-fade", "s2-p-375", "s2-c-dress-christmas", "s2-c-dress-winter"):
        assert wanted in out["ids"], wanted
    assert out["captions"]["s2-c"] == "1440 px, default" and out["captions"]["s2-p"] == "390 px, default (phone layout of SCREEN-26)"
    assert out["captions"]["s2-c-christmas"] == "1440 px · Christmas" and out["captions"]["s2-c-carnival"] == "1440 px · Carnival"
    assert "wb-scr-desk" in out["cls"]["s2-c"] and "wb-scr-phone" in out["cls"]["s2-p"]
    assert all(out["texts"].values()), "every frame lists the three projects"
    assert out["dress"]["s2-c"] is None and out["dress"]["s2-c-christmas"] == "christmas" and out["dress"]["s2-c-dress-winter"] == "winter"


@needs_node
def test_seven_projects_give_seven_buildings_and_a_second_set_keeps_the_scene(tmp_path):
    out = node(tmp_path, PRELUDE + r"""
import { cityProjects, planOf, decorOf, facadesOf } from "@JS@/app/models/city.js";
const s = make("desk", "ready");
const entries = Array.from({ length: 7 }, (_, i) => ({ id: `p${i}`, name: `Project ${i}`, config: { accepted: true } }));
const list = cityProjects(entries, {});
const plan = planOf(list);
const model = { ...cityModel("ready"), projects: list, plan, decor: decorOf(plan, null), facades: facadesOf(plan, list, {}), interiors: {} };
s.set(model);
await pump(8);
const first = all(s.el, ".wb-scr-02-bld").length;
const tiles = s.city.world.stats().tiles;
s.set(model);
await pump(4);
let threw = null;
try { createScreen({ layout: "desk", backdrop, handlers, agentLook }); } catch (e) { threw = e.message; }
console.log(JSON.stringify({ twin: names(s).length, plan: plan.buildings.length, first, same: s.city.world.stats().tiles === tiles, threw }));
""")
    assert out["twin"] == 7 and out["plan"] == 7, "seven projects: seven buildings, in rows, each lot in the list's order"
    assert out["same"], "a second set with the same model keeps the same tiles"
    assert out["threw"] == "the city needs its painter"


def test_the_screen_module_keeps_the_rules_of_a_screen():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text and "querySelectorAll" not in text and "style=" not in text
    assert "export function createScreen(" in text
    assert "not exported" not in text and "missingArt" not in text and "SLOTS" not in text and "CITY_ART" not in text
    assert not re.search(r'from "\.\./(office|app)/', text), "the screen is given its painter and never imports the office's art or the app"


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
    assert any(ln.startswith(".wb-scr-02-bld {") and "dashed" not in ln for ln in lines), "the building's box is its art, no dashed place"
    assert any(ln.startswith(".wb-scr-02-ground {") for ln in lines)
    assert any(ln.startswith(".wb-scr-02-city.is-phone .wb-scr-02-blabel {") and "max-width: 176px" in ln for ln in lines), "a phone's labels are at most 176 px"
    assert not any(".wb-scr-02-cap" in ln or ".wb-scr-02-sizer" in ln for ln in lines)
    assert not any(".wb-scr-02-band" in ln for ln in lines), "the service's state is the terminal toast: no band rules"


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
