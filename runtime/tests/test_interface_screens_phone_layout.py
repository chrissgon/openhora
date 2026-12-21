"""Tests of SCREEN-26, the phone layout (interface/js/screens/phone_layout.js, its demo interface/demo/screen-phone_layout.js and its section of
interface/css/screens.css): the computer frame is the board's note; the phone frame composes the phone shell (UB-19) with the follow bar, the agents' row,
the toasts, the feed's line, the left list as a drawer and every meter in the sheet, as the boards s26-p, s26-p-projects, s26-p-list, s26-p-next,
s26-p-spend, s26-p-places and s26-p-christmas draw them; the screen's controls open and close what the boards show. Offline: Node and the shared fake
document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_phone_layout.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
IDS = ["s26-c", "s26-p", "s26-p-projects", "s26-p-list", "s26-p-next", "s26-p-spend", "s26-p-places", "s26-p-christmas"]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


FRAMES = r"""
import "@FAKE@";
import { frames, CAPTIONS } from "@DEMO@/screen-phone_layout.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const q = (el, s) => el.querySelector(s);
const qa = (el, s) => Array.from(el.querySelectorAll(s));
const byLabel = (el, word) => qa(el, "[aria-label]").find((n) => n.attrs["aria-label"] === word);
const label = (el, s) => { const n = q(el, s); return n ? n.attrs["aria-label"] : null; };
function read(el) {
  const name = q(el, ".wb-blk-pname");
  const drawer = q(el, ".wb-blk-pdrawer");
  const top = q(el, ".wb-blk-ptop");
  const sheet = q(el, ".wb-blk-psheet");
  const pop = q(el, ".wb-blk-pplist");
  const tabs = qa(el, "[role=tab]").filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent);
  return {
    view: el.attrs["data-view"], world: q(el, ".ground") ? q(el, ".ground").attrs.class : null, dress: q(el, ".ground") ? q(el, ".ground").attrs["data-dress"] || null : null,
    name: name ? name.textContent : null, nameOpen: name ? name.attrs["aria-expanded"] : null, pop: pop ? !pop.hidden : null,
    options: pop ? qa(pop, "[role=option]").map((o) => [o.textContent, o.attrs["aria-selected"]]) : [], foot: pop ? qa(pop, ".wb-blk-foot-row").map((b) => b.textContent) : [],
    listButton: byLabel(el, "Show the list").attrs["aria-expanded"], inbox: qa(q(el, ".wb-blk-pbar"), "[aria-label]").map((n) => n.attrs["aria-label"]).find((w) => w.startsWith("Waiting for you")) || null,
    spend: label(el, ".wb-blk-pspend-btn"), spendText: q(el, ".wb-blk-pspend-btn").textContent,
    follow: top.hidden ? null : top.textContent, drawer: drawer.hidden ? null : drawer.textContent, tabs,
    rail: label(el, "[role=toolbar]"), railAgents: qa(q(el, ".wb-blk-prail"), "[aria-label]").map((n) => n.attrs["aria-label"]).filter((w) => w.includes(",")),
    line: q(el, ".wb-blk-psheet-line").hidden ? null : q(el, ".wb-blk-psheet-line").textContent,
    sheet: sheet.attrs["aria-label"], sheetCls: sheet.attrs.class, body: q(el, ".wb-blk-psheet-body").hidden ? null : q(el, ".wb-blk-psheet-body").textContent,
    toasts: q(el, ".wb-blk-toasts") ? q(el, ".wb-blk-toasts").children.length : null,
    building: q(el, ".wb-scr-03-world") ? q(el, ".wb-scr-03-world").attrs["aria-label"] : null,
    figures: qa(el, "[data-agent]").map((n) => n.attrs["data-agent"]), rooms: qa(el, "[data-room]").map((n) => [n.attrs["data-room"], n.textContent]),
    art: q(el, ".wb-scr-03-art") ? q(el, ".wb-scr-03-art").attrs["data-dress"] : null, notes: qa(el, ".wb-scr-03-note").map((n) => [n.textContent, parseInt(n.style.props["--wb-x"], 10) + parseInt(q(el, ".wb-scr-03-cam").style.props["--wb-cam-x"], 10)]),
    text: el.textContent, llwrap: q(el, ".wb-blk-ll-wrap") ? q(el, ".wb-blk-ll-wrap").attrs.class : null,
    handles: qa(el, "[aria-label]").filter((n) => n.attrs["aria-label"] === "Hide the list").length,
  };
}
const out = {};
for (const [id, frame] of Object.entries(drawn)) out[id] = id === "s26-c" ? { text: frame.el.textContent, label: frame.el.attrs["aria-label"],
  href: q(frame.el, "a").attrs.href, code: q(frame.el, "code").textContent, phone: q(frame.el, ".wb-blk-phone") !== null } : read(frame.el);
console.log(JSON.stringify({ ids: Object.keys(drawn), captions: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.caption])), CAPTIONS, out }));
"""


@needs_node
def test_frames_returns_every_frame_of_the_board_with_its_caption(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == IDS
    assert out["captions"] == out["CAPTIONS"]
    assert out["captions"]["s26-c"] == "1440 px, note frame" and out["captions"]["s26-p"] == "390 px, default"
    assert out["captions"]["s26-p-next"] == "390 px, the next project (Harbor app)"
    assert out["captions"]["s26-p-spend"] == "390 px, the spend sheet at half"
    for view in ("s26-p-list", "s26-p-places"):
        assert out["captions"][view] == "390 px, the list drawer open", view
    assert out["captions"]["s26-p-christmas"] == "390 px, Christmas"


@needs_node
def test_the_computer_frame_is_the_boards_note(tmp_path):
    desk = node(tmp_path, FRAMES)["out"]["s26-c"]
    assert desk["label"] == "SCREEN-26 Phone layout, 1440 px, note frame"
    assert "is not used at 1440 px. It is chosen at 899 px wide or less, by the viewport's width alone; its 390 px frame is s26-p." in desk["text"]
    assert "At 1440 px the building is drawn by SCREEN-3: s3-c · Building view · 1440 px." in desk["text"]
    assert desk["href"] == "#screen-03" and desk["code"] == "s3-c" and not desk["phone"]


@needs_node
def test_the_default_phone_frame_draws_the_board(tmp_path):
    p = node(tmp_path, FRAMES)["out"]["s26-p"]
    assert p["view"] == "default" and p["world"] == "ground is-phone" and p["dress"] is None
    assert p["name"] == "Northwind site" and p["nameOpen"] == "false" and p["pop"] is False and p["listButton"] == "false"
    assert p["spend"] == "Spend today $2.41; main-key at 47%. Show every meter" and "$2.41 today" in p["spendText"] and "47%" in p["spendText"]
    assert "#12" in p["follow"] and "Add the pricing page" in p["follow"] and "2 of 5 steps done" in p["follow"] and "now in Engineering" in p["follow"]
    assert p["drawer"] is None and p["toasts"] == 0, "the board draws no toast and no drawer"
    assert p["rail"] == "Agents of Northwind site"
    assert p["line"] is not None and "3 new" in p["line"] and "writing site/pricing.html" in p["line"] and "Replay" in p["line"]
    assert p["sheet"] == "Feed, one line" and "is-half" not in p["sheetCls"] and p["body"] is None


@needs_node
def test_the_views_draw_their_boards(tmp_path):
    out = node(tmp_path, FRAMES)["out"]
    projects = out["s26-p-projects"]
    assert projects["view"] == "projects" and projects["nameOpen"] == "true" and projects["pop"] is True
    assert projects["options"] == [["Northwind site", "true"], ["Harbor app", "false"], ["Atlas docs", "false"]] and projects["foot"] == ["Add", "Leave"]
    assert projects["follow"] is not None and projects["drawer"] is None, "the list floats over the content and pushes nothing"

    rooms = out["s26-p-list"]
    assert rooms["view"] == "list" and rooms["listButton"] == "true" and rooms["pop"] is False
    assert rooms["follow"] is None, "the board puts the follow bar away while the drawer is open"
    assert rooms["tabs"][:1] == ["Rooms"] and "Ada" in rooms["drawer"] and "writing site/pricing.html" in rooms["drawer"] and "Harbor app" in rooms["drawer"]
    assert "Waiting for you" in rooms["drawer"], "the state filters are on Rooms"
    assert "Back to the city" not in rooms["drawer"] and rooms["handles"] == 0 and "is-drawer" in rooms["llwrap"], \
        "the drawer spans the column with no handle and no way back (R1-8)"
    assert rooms["line"] is not None and rooms["rail"] == "Agents of Northwind site", "the agents' row and the sheet's line stay"

    places = out["s26-p-places"]
    assert places["view"] == "list" and places["tabs"][:1] == ["Places"]
    for word in ("Instructions", "Held files", "Routines", "Videos", "Reminders", "Engineering board", "Archive", "Control room", "Telegram", "WhatsApp"):
        assert word in places["drawer"], word
    assert "Waiting for you" not in places["drawer"], "no state filter on Places"

    nxt = out["s26-p-next"]
    assert nxt["building"] == "Harbor app, the building" and nxt["world"] is None, "the next project stands over Harbor app's building, not the page's world"
    assert "bruno" not in nxt["figures"] and ["marketing", "Marketing0"] in nxt["rooms"], "Harbor app's Marketing is empty: no Bruno, no waiting dot"
    assert "Harbor app's building art not exported yet" in nxt["text"] and "Bruno" not in nxt["text"], "Harbor app's own world, with no Bruno"
    assert nxt["name"] == "Harbor app" and nxt["follow"] is None, "no request is tracked in Harbor app"
    assert nxt["spend"] == "Spend today $0.64; main-key at 47%. Show every meter"
    assert nxt["rail"] == "Agents of Harbor app" and "Bruno" not in " ".join(nxt["railAgents"])
    assert "2 new" in nxt["line"] and "writing app/signin.html" in nxt["line"]
    assert nxt["inbox"] == out["s26-p"]["inbox"] == "Waiting for you, 4 decisions", "the inbox counts every accepted project"

    spend = out["s26-p-spend"]
    assert spend["view"] == "spend" and spend["sheet"] == "Spend today, half" and "is-half" in spend["sheetCls"] and spend["line"] is None
    assert "Spend today" in spend["body"] and "$2.41" in spend["body"]
    assert "main-key" in spend["body"] and "$1.87 of $4.00" in spend["body"] and "$1.87 recorded" in spend["body"]
    assert "team-plan" in spend["body"] and "5 of 12 runs" in spend["body"] and "42%" in spend["body"]
    assert spend["body"].endswith("$0.04/min18k tok/min2 running runs not counted live"), "the live-rate rows under the meters, as the popover draws them (R1-9)"
    assert spend["follow"] is not None, "the follow bar stays above the sheet at half"

    xmas = out["s26-p-christmas"]
    assert xmas["art"] == "christmas", "the building is painted dressed for Christmas"
    assert any("Christmas dress" in n and "not drawn in the building yet" in n and 0 <= x < 390 for n, x in xmas["notes"]), \
        "what the art lacks is captioned, in the phone's column"
    assert xmas["building"] == "Northwind site, the building" and xmas["view"] == "default" and xmas["name"] == "Northwind site" and xmas["follow"] is not None


CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/phone_layout.js";
import { NORTHWIND } from "@DEMO@/screen-phone_layout.js";
import { agentLook } from "@DEMO@/screens-data.js";
const backdrop = () => document.createElement("div");
const calls = [];
const screen = createScreen({ layout: "phone", backdrop, agentLook, handlers: {
  onView: (v) => calls.push(`view:${v}`), phone: { onList: () => calls.push("list"), onSpend: () => calls.push("spend"), onChoose: (id) => calls.push(`choose:${id}`) },
  list: { onTab: (t) => calls.push(`tab:${t}`) }, meterHref: (name) => `#/control/costs/${name}`,
} });
screen.set(NORTHWIND);
const q = (s) => screen.el.querySelector(s);
const byLabel = (word) => Array.from(screen.el.querySelectorAll("[aria-label]")).find((n) => n.attrs["aria-label"] === word);
const state = () => ({ view: screen.view(), data: screen.el.attrs["data-view"], drawer: !q(".wb-blk-pdrawer").hidden, follow: !q(".wb-blk-ptop").hidden,
  sheet: q(".wb-blk-psheet").attrs["aria-label"], pop: !q(".wb-blk-pplist").hidden });
const steps = {};
byLabel("Show the list").click(); steps.listOpen = state();
Array.from(screen.el.querySelectorAll("[role=tab]")).find((t) => t.textContent === "Places").click();
steps.places = { ...state(), selected: Array.from(screen.el.querySelectorAll("[role=tab]")).filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent) };
steps.noHandle = !byLabel("Hide the list") && !screen.el.querySelector(".wb-blk-pdrawer").textContent.includes("Back to the city");
byLabel("Show the list").click(); steps.handleClosed = state();
byLabel("Show the list").click(); byLabel("Show the list").click(); steps.listToggled = state();
q(".wb-blk-pspend-btn").click(); steps.spendOpen = state();
steps.meterHref = q(".wb-blk-meter-row").attrs.href;
q(".wb-blk-psheet-body [aria-label=Close]").click(); steps.spendClosed = state();
q(".wb-blk-pspend-btn").click(); q(".wb-blk-grip").click(); steps.spendFull = state();
screen.set({ ...NORTHWIND, view: "projects" }); steps.projects = state();
Array.from(screen.el.querySelectorAll("[role=option]")).find((o) => o.textContent === "Harbor app").click(); steps.chosen = state();
screen.set({ ...NORTHWIND, view: "nonsense" }); steps.unknown = state();
console.log(JSON.stringify({ steps, calls }));
"""


@needs_node
def test_the_controls_open_and_close_what_the_boards_show(tmp_path):
    out = node(tmp_path, CONTROLS)
    s = out["steps"]
    assert s["listOpen"] == {"view": "list", "data": "list", "drawer": True, "follow": False, "sheet": "Feed, one line", "pop": False}
    assert s["places"]["selected"][:1] == ["Places"] and s["places"]["drawer"], "a tab of the drawer switches its body"
    assert s["noHandle"], "the drawer spans the column with no handle and no Back to the city (s26-p-list)"
    assert s["handleClosed"]["view"] == "default" and not s["handleClosed"]["drawer"] and s["handleClosed"]["follow"], "the List button closes the drawer"
    assert s["listToggled"]["view"] == "default" and not s["listToggled"]["drawer"], "the list button toggles the drawer"
    assert s["spendOpen"]["view"] == "spend" and s["spendOpen"]["sheet"] == "Spend today, half"
    assert s["meterHref"] == "#/control/costs/main-key", "a meter row opens the control room's Costs tab"
    assert s["spendClosed"] == {"view": "default", "data": "default", "drawer": False, "follow": True, "sheet": "Feed, one line", "pop": False}
    assert s["spendFull"]["view"] == "spend" and s["spendFull"]["sheet"] == "Spend today, full", "the handle moves the sheet and keeps what it holds"
    assert s["projects"]["view"] == "projects" and s["projects"]["pop"] and s["projects"]["sheet"] == "Feed, one line", "a view set from the model closes the sheet"
    assert s["chosen"]["view"] == "default" and not s["chosen"]["pop"], "choosing a project closes the list"
    assert s["unknown"]["view"] == "default"
    calls = out["calls"]
    assert calls[:3] == ["view:list", "list", "tab:places"]
    assert "spend" in calls and "view:spend" in calls and "choose:harbor-app" in calls and calls.count("list") == 4


FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/phone_layout.js";
import { NORTHWIND, HARBOR } from "@DEMO@/screen-phone_layout.js";
import { agentLook } from "@DEMO@/screens-data.js";
const views = [];
const screen = createScreen({ layout: "phone", backdrop: () => document.createElement("div"), agentLook, handlers: { onView: (v) => views.push(v) } });
screen.set(NORTHWIND);
const frame = screen.frame;
const byLabel = (word) => Array.from(screen.el.querySelectorAll("[aria-label]")).find((n) => n.attrs["aria-label"] === word);
const listButton = byLabel("Show the list");
const inDrawer = () => frame.list.el.contains(document.activeElement);
const escape = () => (frame.list.el.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const out = {};
listButton.focus(); listButton.click();
out.opened = { view: screen.view(), inDrawer: inDrawer(), focused: document.activeElement.attrs["aria-label"] || document.activeElement.textContent };
out.noHandle = !byLabel("Hide the list");
escape();
out.escape = { view: screen.view(), back: document.activeElement === listButton, drawer: !screen.el.querySelector(".wb-blk-pdrawer").hidden };
escape();
out.escapeClosed = screen.view();
screen.set({ ...NORTHWIND, view: "list" });
out.fromModel = { view: screen.view(), inDrawer: inDrawer() };
screen.set({ ...HARBOR, view: "list" });
const drawer = screen.el.querySelector(".wb-blk-pdrawer");
out.harbor = { text: drawer.textContent, counters: Array.from(drawer.querySelectorAll("[aria-label]")).map((n) => n.attrs["aria-label"]).filter((w) => /^\d+ (rooms?|agents?|working)/.test(w)) };
out.views = views;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_drawer_takes_the_focus_gives_it_back_and_closes_on_escape(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["opened"]["view"] == "list" and out["opened"]["inDrawer"], "a press that opens the drawer moves the focus into it"
    assert out["opened"]["focused"] == "7 rooms", "the drawer's first control: the rooms counter (no Back to the city in the drawer)"
    assert out["noHandle"], "the drawer has no handle: the List button and Escape close it"
    assert out["escape"] == {"view": "default", "back": True, "drawer": False}, "Escape in the drawer closes it and gives the focus back"
    assert out["escapeClosed"] == "default"
    assert out["fromModel"] == {"view": "list", "inDrawer": False}, "a view set from the model moves no focus"
    assert out["views"] == ["list", "default"], "each press is told once"


@needs_node
def test_the_next_projects_drawer_holds_harbor_apps_rooms_and_counters(tmp_path):
    out = node(tmp_path, FOCUS)["harbor"]
    assert "Clara" in out["text"] and "writing app/signin.html" in out["text"], "Harbor app's areas and agents"
    assert "Bruno" not in out["text"]
    assert out["counters"] == ["7 rooms", "3 agents", "1 working"], "Harbor app's counters, not Northwind site's"


@needs_node
def test_the_desk_layout_builds_no_frame(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/phone_layout.js";
const screen = createScreen({ layout: "desk", backdrop: () => { throw new Error("no world on the note"); } });
screen.set({});
const plain = screen.el.querySelector("a").attrs.href;
screen.set({ buildingHref: "#/p/northwind-site" });
console.log(JSON.stringify({ frame: screen.frame, plain, href: screen.el.querySelector("a").attrs.href, cls: screen.el.attrs.class }));
""")
    assert out == {"frame": None, "plain": "#", "href": "#/p/northwind-site", "cls": "wb-scr-26-desk"}


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-26 Phone layout --- */\n")
    end = text.index("/* --- SCREEN-27 ", start)
    return text[start:end]


def test_the_css_section_is_present_one_line_rules_in_its_namespace_tokens_only():
    body = section()
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"
    rules = [ln for ln in body.splitlines()[1:] if ln.strip()]
    assert len(rules) >= 3
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-26-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), line
        assert "wb-blk" not in line
    for cls in ("wb-scr-26-phone", "wb-scr-26-desk", "wb-scr-26-note"):
        assert f".{cls} " in body, cls
    note = next(line for line in rules if line.startswith(".wb-scr-26-note {"))
    assert "max-width: 640px;" in note and "padding: 20px;" in note, "the note's card is the board's 640 px, with room inside (s26-c)"


def test_the_screen_module_keeps_the_rules():
    text = (INTERFACE / "js" / "screens" / "phone_layout.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text and "fetch(" not in text and "querySelectorAll" not in text
    assert "export function createScreen(" in text
