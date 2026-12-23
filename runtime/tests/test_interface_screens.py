"""Tests of the screens' shared ground: the frames the screens share (interface/js/screens/frame.js), the screens page (interface/demo/screens.html and
screens.js: the 29 screens registered in order, a screen whose module draws nothing shown as "not built yet"), the default chrome of the demo
(screens-data.js), the stylesheet's sections (css/screens.css) and the rules every screen module keeps. Offline: Node and the shared fake document, and
the files' text.

Each screen adds its own test file, runtime/tests/test_interface_screens_<slug>.py, on the pattern of the last section below.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens.py
"""
from __future__ import annotations

import json
import re
import types

import standin_tree as st
from test_interface_blocks import INTERFACE, load_script, needs_node, run_node

SCREENS_JS = INTERFACE / "js" / "screens"
DEMO = INTERFACE / "demo"
CSS = INTERFACE / "css" / "screens.css"

# The index board's 29 screens, in order: (number, slug, name).
SCREENS = [
    (1, "entry_gate", "Entry gate"), (2, "city_view", "City view"), (3, "building_view", "Building view, the main screen"), (4, "agent_drawer", "Agent drawer"),
    (5, "decision_card", "Decision card"), (6, "activity_feed", "Activity feed, the bottom panel's Feed tab opened"),
    (7, "team_channel", "Team channel, the bottom panel's Team tab"), (8, "task_detail", "Request and task detail"), (9, "chain_audit", "Chain audit view"),
    (10, "audit", "Audit screen"), (11, "timelapse", "Timelapse"), (12, "channel_panel", "Channel panel"), (13, "archive_panel", "Archive panel"),
    (14, "source_panel", "Source panel"), (15, "room_board", "Room board"), (16, "long_form_panel", "Long-form panel (instructions, held files, routines, videos)"),
    (17, "reminders_panel", "Reminders panel"), (18, "control_skills", "Control room, Skills tab"), (19, "control_costs", "Control room, Costs tab"),
    (20, "control_connections", "Control room, Connections tab"), (21, "settings_popover", "Settings popover"), (22, "pair_phone", "Pair a phone dialog"),
    (23, "editor", "Editor"), (24, "setup_guide", "Setup guide"), (25, "guided_tour", "Guided tour"), (26, "phone_layout", "Phone layout"),
    (27, "demo_copy_frame", "Demo copy frame"), (28, "day_decisions", "Decisions agents took on a day"), (29, "inbox", "Inbox"),
]
# The state frames (a screen that draws its states as frames), the view frames and the holiday frames of the index board, by screen.
STATES = {3: ["s3-c-loading", "s3-c-empty", "s3-c-not-accepted", "s3-c-not-accepted-drawer", "s3-c-unreachable", "s3-c-no-canvas", "s3-c-unknown"]}
VIEWS = {2: ["s2-c-overview", "s2-c-half", "s2-c-fade", "s3-c-world", "s3-c-night", "s2-c-mark", "s3-c-mark-notready", "s2-c-night", "s2-p-overview", "s3-p-world", "s2-p-fade", "s2-p-375"],
         3: ["s3-c-projects", "s3-c-next", "s3-c-spend", "s3-c-places"], 4: ["s4-c-chat", "s4-p-chat"], 11: ["s11-c-mini", "s11-p-mini"],
         26: ["s26-p-projects", "s26-p-list", "s26-p-next", "s26-p-spend", "s26-p-places"]}
HOLIDAYS = {2: ["s2-c-christmas", "s2-c-carnival", "s2-c-dress-christmas", "s2-c-dress-carnival", "s2-c-dress-june", "s2-c-dress-halloween", "s2-c-dress-spring",
                "s2-c-dress-summer", "s2-c-dress-autumn", "s2-c-dress-winter"], 3: ["s3-c-christmas", "s3-c-halloween", "s3-c-carnival", "s3-c-junina", "s3-c-spring", "s3-c-summer", "s3-c-autumn", "s3-c-winter"],
            26: ["s26-p-christmas"]}


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# --- the page --------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_page_registers_the_29_screens_in_order_with_their_frames(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { SCREENS, layoutOf } from "@DEMO@/screens.js";
console.log(JSON.stringify({ screens: SCREENS, layouts: ["s3-c", "s3-p", "s4-c-chat", "s26-p-list", "s11-p-mini", "s26-c"].map(layoutOf) }));
""")
    assert [(s["n"], s["slug"], s["name"]) for s in out["screens"]] == SCREENS
    for screen in out["screens"]:
        n = screen["n"]
        assert screen["frames"] == [f"s{n}-c", f"s{n}-p"]
        assert screen.get("states", []) == STATES.get(n, []) and screen["views"] == VIEWS.get(n, []) and screen["holidays"] == HOLIDAYS.get(n, [])
    assert sum(len(s["views"]) for s in out["screens"]) == 25 and sum(len(s["holidays"]) for s in out["screens"]) == 19
    assert out["layouts"] == ["desk", "phone", "desk", "phone", "phone", "desk"]


def test_every_screen_has_its_demo_module_and_one_literal_import():
    text = (DEMO / "screens.js").read_text(encoding="utf-8")
    for _, slug, _ in SCREENS:
        assert (DEMO / f"screen-{slug}.js").is_file(), slug
        assert text.count(f'import("./screen-{slug}.js")') == 1, slug
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert len(re.findall(r"""\bimport\(["']""", code)) == len(SCREENS), "one import per screen, each naming its file"


def test_the_page_obeys_the_policy_and_loads_only_its_files():
    html = (DEMO / "screens.html").read_text(encoding="utf-8")
    assert """<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' blob:">""" in html
    assert re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) == [
        "../vendor/perfectui/perfectui.css", "../css/base.css", "../css/blocks.css", "../css/screens.css", "./screens-page.css"]
    assert html.count("<script") == 1 and '<script type="module" src="./screens.js"></script>' in html
    assert "<style" not in html and "style=" not in html and not re.search(r" on[a-z]+=", html)
    assert 'href="./gallery.html"' in html, "the page links back to the blocks' gallery"


def test_the_page_is_served_by_the_demo_build_and_not_by_the_service(tmp_path):
    service = st.load("service")
    held = types.SimpleNamespace(interface_dir=str(INTERFACE))
    assert service._static(held, "GET", "/demo/screens.html")[0] == 404
    out = tmp_path / "site"
    load_script("build_demo").build(out)
    names = ["demo/screens.html", "demo/screens.js", "demo/screens-page.css", "demo/screens-data.js", "css/screens.css", "js/screens/frame.js"]
    names += [f"demo/screen-{slug}.js" for _, slug, _ in SCREENS]
    for name in names:
        assert (out / name).is_file(), name


PAGE = r"""
import "@FAKE@";
import { buildScreens, loadScreen } from "@DEMO@/screens.js";
const main = document.createElement("main");
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", "ground"); n.textContent = layout; return n; };
const drawn = (text) => { const n = document.createElement("div"); n.setAttribute("class", "drawn"); n.textContent = text; return n; };
const MODULES = {
  inbox: { frames: ({ backdrop }) => ({ "s29-c": { el: drawn(backdrop("desk").textContent), caption: "1440 px, default" } }) },
  editor: { frames: () => { throw new Error("no editor yet"); } },
  guided_tour: {},
};
const load = (slug) => slug in MODULES ? Promise.resolve(MODULES[slug]) : (slug === "@STUB@" ? loadScreen(slug) : Promise.reject(new Error("missing")));
await buildScreens(main, { load, backdrop });
const frame = (id) => main.querySelector(`[data-frame="${id}"]`);
const read = (id) => ({ cls: frame(id).attrs.class, text: frame(id).textContent });
console.log(JSON.stringify({
  sections: [...main.querySelectorAll(".wb-spg-screen")].map((s) => [s.attrs.id, s.attrs["data-slug"], s.querySelector("h2").textContent]),
  contents: [...main.querySelectorAll(".wb-spg-contents a")].map((a) => [a.attrs.href, a.textContent]),
  frames: [...main.querySelectorAll(".wb-spg-frame")].map((f) => f.attrs["data-frame"]),
  boxes: ["s3-c", "s3-p", "s4-p-chat"].map((id) => frame(id).querySelector(".wb-spg-box").attrs.class),
  built: read("s29-c"), drawnText: frame("s29-c").querySelector(".drawn").textContent, other: read("s29-p"), failed: read("s23-c"), empty: read("s25-c"),
  stub: "@STUB@" ? read("s@STUB_N@-c") : null, missing: read("s1-c"),
  groups: [...main.querySelector("#screen-03").querySelectorAll(".wb-spg-group-label")].map((g) => g.textContent),
}));
"""


def stub_screen() -> tuple[int, str] | None:
    """The first screen whose demo module is still the stub (no code but `export {};`) and that the page test does not fake, or None once every
    screen is built. Read from the files, so that each screen's merge does not have to move the case by hand."""
    faked = {"entry_gate", "inbox", "editor", "guided_tour"}
    for n, slug, _ in SCREENS:
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", (DEMO / f"screen-{slug}.js").read_text(encoding="utf-8"), flags=re.S)
        if slug not in faked and code.strip() == "export {};":
            return n, slug
    return None


@needs_node
def test_the_page_draws_a_section_per_screen_and_shows_what_is_not_built(tmp_path):
    stub = stub_screen()
    out = node(tmp_path, PAGE.replace("@STUB_N@", str(stub[0]) if stub else "0").replace("@STUB@", stub[1] if stub else ""))
    assert out["sections"] == [[f"screen-{n:02d}", slug, f"SCREEN-{n} · {name}"] for n, slug, name in SCREENS]
    assert out["contents"] == [[f"#screen-{n:02d}", f"SCREEN-{n} · {name}"] for n, slug, name in SCREENS]
    expected = []
    for n, _, _ in SCREENS:
        expected += [f"s{n}-c", f"s{n}-p", *STATES.get(n, []), *VIEWS.get(n, []), *HOLIDAYS.get(n, [])]
    assert out["frames"] == expected and len(expected) == 109
    assert out["boxes"] == ["wb-spg-box is-desk", "wb-spg-box is-phone", "wb-spg-box is-phone"]
    assert out["built"] == {"cls": "wb-spg-frame is-built", "text": "desks29-c · 1440 px, default"}
    assert out["drawnText"] == "desk", "a module draws its frames over the backdrop the page passes"
    assert out["other"] == {"cls": "wb-spg-frame is-missing", "text": "not built yets29-p"}, "a frame the module does not draw is not built yet"
    assert out["failed"] == {"cls": "wb-spg-frame is-failed", "text": "could not be drawn: no editor yets23-c"}
    assert out["empty"]["cls"] == "wb-spg-frame is-missing", "a module with no frames is not built yet"
    if stub:
        assert out["stub"]["cls"] == "wb-spg-frame is-missing", "the stub module of a screen not built yet"
    assert out["missing"] == {"cls": "wb-spg-frame is-failed", "text": "could not be drawn: missings1-c"}, \
        "a listed module that fails to load (a syntax error, a bad import) is a failure, never read as not built yet"
    assert out["groups"] == ["States", "Views", "Holidays"]


# --- the frames ------------------------------------------------------------------------------------------------------------------

FRAMES = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const kids = (el) => el.children.map((c) => c.attrs.class);
const desk = createDesktopFrame({ backdrop, agentLook });
const order = kids(desk.el);
dressDesk(desk);
const drawer = document.createElement("section");
desk.setOverlay(drawer, "drawer");
const withDrawer = { overlay: desk.overlay.attrs.class, hidden: desk.overlay.hidden, holds: desk.overlay.children[0] === drawer };
desk.setOverlay(document.createElement("div"), "dialog");
const dialog = desk.overlay.attrs.class;
desk.setOverlay(null);
const cleared = { cls: desk.overlay.attrs.class, hidden: desk.overlay.hidden, kids: desk.overlay.children.length };
desk.setPanel("open");
const open = desk.el.attrs.class;
desk.setPanel("closed");
const closed = desk.el.attrs.class;
const bare = createDesktopFrame({ backdrop, parts: { follow: false, list: false, panel: false, toasts: false } });
const phone = createPhoneFrame({ backdrop, agentLook });
dressPhone(phone);
console.log(JSON.stringify({
  order, withDrawer, dialog, cleared, open, closed,
  world: desk.world.children[0].attrs.class, railPlaced: desk.rail.el.classList.contains("is-placed"),
  top: desk.top.el.textContent.includes("Northwind site"), follow: desk.follow.el.textContent.includes("Add the pricing page"),
  toasts: desk.toasts.el.children.length, list: desk.list.el.textContent.includes("Ada"),
  bare: kids(bare.el), bareParts: [bare.follow, bare.list, bare.panel, bare.toasts].map((p) => p === null), bareTop: bare.el.attrs.class,
  phone: kids(phone.el), phoneWorld: phone.shell.el.querySelector(".ground").attrs.class, phoneRow: phone.rail.rail.classList.contains("is-row"),
  phoneDrawer: phone.list !== null && !phone.shell.el.textContent.includes("Back to the city"),
  chromeFrozen: Object.isFrozen(CHROME),
}));
"""


@needs_node
def test_the_frames_compose_the_chrome_with_their_slots(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["order"] == ["wb-scr-world", "wb-scr-top", "wb-scr-follow", "wb-scr-list", out["order"][4], out["order"][5], out["order"][6], "wb-scr-panel",
                            "wb-scr-overlay"], "the world first, the overlay last, the bars, the list, the rail, the toasts, the controls and the panel between"
    assert "is-placed" in out["order"][4] and out["railPlaced"]
    assert out["world"] == "ground is-desk", "the world is the caller's backdrop"
    assert out["withDrawer"] == {"overlay": "wb-scr-overlay is-drawer", "hidden": False, "holds": True}
    assert out["dialog"] == "wb-scr-overlay is-dialog"
    assert out["cleared"] == {"cls": "wb-scr-overlay", "hidden": True, "kids": 0}
    assert out["open"] == "wb-scr-desk has-follow has-panel is-panel-open" and out["closed"] == "wb-scr-desk has-follow has-panel"
    assert out["top"] and out["follow"] and out["list"] and out["toasts"] == 1, "the default chrome of the demo fills every part"
    assert out["bare"][:2] == ["wb-scr-world", "wb-scr-top"] and out["bare"][-1] == "wb-scr-overlay" and len(out["bare"]) == 5
    assert out["bareParts"] == [True, True, True, True] and out["bareTop"] == "wb-scr-desk", "a part set to false is neither drawn nor returned"
    assert out["phone"] == [out["phone"][0], "wb-scr-overlay"] and "wb-blk-phone" in out["phone"][0]
    assert out["phoneWorld"] == "ground is-phone" and out["phoneRow"], "the phone's world is the backdrop, its rail a row"
    assert out["phoneDrawer"], "the list is made, and put in the shell's drawer only when the screen opens it"
    assert out["chromeFrozen"]


OPTIONS = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const backIn = (list) => { list.set({ ...CHROME.list, open: true }); return list.el.textContent.includes("Back to the city"); };
const plain = createPhoneFrame({ backdrop, agentLook });
const lifted = createPhoneFrame({ backdrop, agentLook, lift: 118 });
const cls = () => lifted.el.attrs.class;
const out = { plainWorld: plain.shell.el.querySelector(".ground").parent.attrs.class, liftedWorld: lifted.shell.el.querySelector(".ground").parent.attrs.class,
  frameWorld: lifted.world.attrs.class, lift: lifted.el.style.props["--wb-scr-lift"], before: cls() };
const sheet = lifted.shell.sheet;
const content = document.createElement("div");
sheet.open({ el: content, name: "Setup guide", kind: "panel" }); out.half = cls();
sheet.setPosition("full"); out.full = cls();
sheet.setPosition("half"); out.halfAgain = cls();
sheet.close(); out.closed = cls();
plain.shell.sheet.open({ el: document.createElement("div"), name: "x", kind: "panel" }); out.plainHalf = plain.el.attrs.class;
out.deskBack = [backIn(createDesktopFrame({ backdrop, agentLook }).list), backIn(createDesktopFrame({ backdrop, agentLook, listLayout: { back: false } }).list)];
const drawer = createPhoneFrame({ backdrop, agentLook, opens: true, listLayout: { drawer: true, back: false } });
out.phoneList = [drawer.list.el.attrs.class, backIn(drawer.list)];
drawer.setPhone(CHROME.phone); drawer.open("spend");
out.live = drawer.meters.el.textContent;
const bare = createPhoneFrame({ backdrop, agentLook, opens: true });
bare.setPhone({ ...CHROME.phone, live: null, notLive: 0 }); bare.open("spend");
out.noLive = bare.meters.el.textContent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_frames_options_lift_the_world_lay_out_the_list_and_pass_the_live_rate(tmp_path):
    out = node(tmp_path, OPTIONS)
    assert out["plainWorld"] == "wb-blk-pworld" and out["plainHalf"] == "wb-scr-phone", "without lift the world is put in the shell as it is, and never moves"
    assert out["liftedWorld"] == "wb-scr-pworld" and out["frameWorld"] == "ground is-phone" and out["lift"] == "118px"
    assert (out["before"], out["half"], out["full"], out["halfAgain"], out["closed"]) == (
        "wb-scr-phone", "wb-scr-phone is-lifted", "wb-scr-phone", "wb-scr-phone is-lifted", "wb-scr-phone"), "the world is lifted only while the sheet stands at half (R6-5)"
    assert out["deskBack"] == [True, False], "listLayout { back: false } leaves out Back to the city (R1-8)"
    assert out["phoneList"] == ["wb-blk wb-blk-ll-wrap is-drawer", False]
    assert out["live"].endswith("$0.04/min18k tok/min2 running runs not counted live"), "setPhone passes the live rate to the meters (R1-9)"
    assert "/min" not in out["noLive"]


HOOK = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame, shows, heldLast, backdropOf } from "@JS@/screens/frame.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const said = [];
const phone = createPhoneFrame({ backdrop, agentLook, handlers: { phone: { onSheetClose: () => said.push("handler") } } });
const off = phone.onSheetClose(() => said.push("hook a"));
phone.onSheetClose(() => said.push("hook b"));
const sheet = phone.shell.sheet;
const mine = document.createElement("div"), theirs = document.createElement("div");
sheet.open({ el: mine, name: "Mine", kind: "panel" });
const open = { shows: shows(phone, mine), other: shows(phone, theirs), held: heldLast(phone, mine) };
sheet.close();
const closed = { said: said.slice(), shows: shows(phone, mine), held: heldLast(phone, mine) };
said.length = 0;
sheet.open({ el: mine, name: "Mine", kind: "panel" });
sheet.open({ el: theirs, name: "Theirs", kind: "panel" });
const replaced = { mine: heldLast(phone, mine), theirs: heldLast(phone, theirs) };
off();
sheet.setPosition("collapsed");
const afterOff = said.slice();
said.length = 0;
const opens = createPhoneFrame({ backdrop, agentLook, opens: true });
opens.onSheetClose(() => said.push(`hook ${opens.opened()}`));
opens.setPhone(CHROME.phone);
opens.open("spend");
opens.shell.sheet.close();
const desk = createDesktopFrame({ backdrop, agentLook });
const node = document.createElement("section");
desk.setOverlay(node, "drawer");
const deskShows = [shows(desk, node), shows(desk, theirs)];
desk.setOverlay(null);
deskShows.push(shows(desk, node));
let missing = "";
try { backdropOf(undefined); } catch (error) { missing = error.message; }
console.log(JSON.stringify({ open, closed, replaced, afterOff, meters: said.slice(), deskShows, missing, same: backdropOf(backdrop) === backdrop }));
"""


@needs_node
def test_the_phone_frame_tells_its_hosted_screens_when_the_sheet_goes_down(tmp_path):
    out = node(tmp_path, HOOK)
    assert out["open"] == {"shows": True, "other": False, "held": True}
    assert out["closed"]["said"] == ["handler", "hook a", "hook b"], "the frame's own handler first, then every hook in the order they asked (H-1)"
    assert out["closed"]["shows"] is False and out["closed"]["held"] is True, "just after the sheet went down, it still says what it held last"
    assert out["replaced"] == {"mine": False, "theirs": True}, "once another content is opened, the first is no longer what the sheet held"
    assert out["afterOff"] == ["handler", "hook b"], "a hook taken away hears nothing more"
    assert out["meters"] == ["hook none"], "with `opens`, the meters the sheet held are closed before the hooks hear it"
    assert out["deskShows"] == [True, False, False], "on a computer, `shows` reads the overlay slot"
    assert out["missing"] == "a screen that builds its own frame needs a backdrop" and out["same"]


PANEL_FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/@SLUG@.js";
import { @NAME@ } from "@DEMO@/screen-@SLUG@.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const label = () => (document.activeElement && document.activeElement.attrs ? document.activeElement.attrs["aria-label"] || document.activeElement.textContent : null);
const out = {};
for (const layout of ["desk", "phone"]) {
  const s = createScreen({ layout, backdrop });
  // the page's first draw, with the focus nowhere: the panel opens and takes no focus
  document.activeElement = null;
  s.set({ @KEY@: @NAME@ });
  const first = document.activeElement;
  s.set({ @KEY@: null });
  // a press in the frame (a button of the chrome) opens it: the panel takes the focus
  const opener = s.frame.el.querySelectorAll("button").find((b) => !s.panel.el.contains(b));
  opener.focus();
  s.set({ @KEY@: @NAME@ });
  const opened = { label: label(), inPanel: s.panel.el.contains(document.activeElement) };
  s.set({ @KEY@: @NAME@ });
  const redrawn = s.panel.el.contains(document.activeElement);
  // Close: on a computer the focus goes back to the opener; on the phone the sheet's handle takes it
  s.panel.el.querySelectorAll("button").find((b) => b.attrs["aria-label"] === "Close").click();
  if (layout === "desk" || "@SLUG@" === "source_panel") s.set({ @KEY@: null });
  out[layout] = { first: first === null, opened, redrawn, back: document.activeElement === opener, grip: layout === "phone" && document.activeElement === s.frame.shell.sheet.grip };
}
console.log(JSON.stringify(out));
"""


def panel_focus(tmp_path, slug: str, key: str, name: str) -> dict:
    """Open a place panel the way the person does (a press in the frame) and close it; what the focus does, on a computer and on the phone (R4-5)."""
    return node(tmp_path, PANEL_FOCUS.replace("@SLUG@", slug).replace("@KEY@", key).replace("@NAME@", name))


def check_panel_focus(out: dict) -> None:
    for layout in ("desk", "phone"):
        o = out[layout]
        assert o["first"], f"{layout}: a panel drawn with the focus nowhere (the page's first draw) takes none"
        assert o["opened"]["inPanel"] and (o["opened"]["label"] == "Close" or o["opened"]["label"].startswith("Back to ")), \
            f"{layout}: a panel the person opens takes the focus, on its Back to <opener> when it has one, else on Close"
        assert o["redrawn"], f"{layout}: a redraw of the open panel keeps the focus in it"
    assert out["desk"]["back"], "closed on a computer, the panel gives the focus back to what opened it"
    assert out["phone"]["grip"], "closed on the phone, the focus stands on the sheet's handle"


HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/@SLUG@.js";
@IMPORT@
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const OPEN = () => (@OPEN@), CLOSED = () => (@CLOSED@);
const out = {};
for (const layout of ["desk", "phone"]) {
  const frame = layout === "desk" ? createDesktopFrame({ backdrop }) : createPhoneFrame({ backdrop });
  const calls = [];
  const s = createScreen({ frame, handlers: @HANDLERS@ });
  const content = () => @CONTENT@;
  const holding = () => (layout === "desk" ? frame.overlay.children[0] || null : (frame.shell.sheet.content() || { el: null }).el);
  const nested = frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
  s.set(OPEN());
  const placed = { holds: holding() === content(), place: layout === "desk" ? frame.overlay.attrs.class : frame.shell.sheet.position(), calls: calls.slice() };
  // another screen of the host takes the place: the sheet going down with its content and a closed model leave it alone
  const other = document.createElement("section");
  const putOther = () => (layout === "desk" ? frame.setOverlay(other, "drawer") : frame.shell.sheet.open({ el: other, name: "Other", kind: "panel" }));
  putOther();
  if (layout === "phone") frame.shell.sheet.close();
  const othersClose = calls.slice();
  putOther();
  s.set(CLOSED());
  const kept = holding() === other;
  // opened again, then closed by the person: the caller hears it once
  s.set(OPEN());
  const again = holding() === content();
  if (layout === "phone") frame.shell.sheet.close();
  else content().querySelectorAll("button").find((b) => b.attrs["aria-label"] === "Close" || b.textContent === "Close").click();
  out[layout] = { same: s.frame === frame && s.el === frame.el, nested, placed, othersClose, kept, again, closed: calls.slice(), empty: holding() === null };
}
console.log(JSON.stringify(out));
"""


def hosted(tmp_path, slug: str, imports: str, opened: str, closed: str, content: str, handlers: str) -> dict:
    """Build a screen in a frame it is given (decision D-2 of the interface plan, package H-1) on a computer and on the phone, and report what it did."""
    body = HOSTED
    for key, value in (("@SLUG@", slug), ("@IMPORT@", imports), ("@OPEN@", opened), ("@CLOSED@", closed), ("@CONTENT@", content), ("@HANDLERS@", handlers)):
        body = body.replace(key, value)
    return node(tmp_path, body)


def check_hosted(out: dict, desk_place: str = "wb-scr-overlay is-drawer", phone_place: str = "half") -> None:
    """Given a frame, the screen builds no second one, stands in its overlay or sheet, takes away only what it put there, and tells the caller once."""
    for layout, place in (("desk", desk_place), ("phone", phone_place)):
        o = out[layout]
        assert o["same"] and o["nested"] == 0, f"{layout}: given a frame, the screen builds none and returns the frame it was given"
        assert o["placed"]["holds"] and o["placed"]["place"] == place, f"{layout}: the content stands in the frame's overlay or sheet"
        assert o["placed"]["calls"] == [] and o["othersClose"] == [], f"{layout}: the sheet going down with another screen's content tells this one nothing"
        assert o["kept"], f"{layout}: a closed model takes away only what this screen put there, never another screen's content"
        assert o["again"], f"{layout}: opened again, it stands in its place again"
        assert o["closed"] == ["close"] and o["empty"], f"{layout}: closed by the person, the place is empty and the caller hears it once"


# --- the stylesheet --------------------------------------------------------------------------------------------------------------


def test_the_stylesheet_has_the_frame_then_one_section_per_screen_in_order():
    text = CSS.read_text(encoding="utf-8")
    headings = re.findall(r"(?m)^/\* --- (.*?) --- \*/$", text)
    assert headings[0].startswith("FRAME ")
    assert headings[1:] == [f"SCREEN-{n:02d} {name}" for n, _, name in SCREENS]
    sections = re.split(r"(?m)^/\* --- .*? --- \*/\n", text)[1:]
    for heading, body in zip(headings, sections):
        assert body.endswith("\n\n") and (not body.strip() or body.endswith("\n\n\n")), f"{heading}: a section ends with two blank lines"


def test_every_state_the_frame_sets_has_its_rule():
    text = CSS.read_text(encoding="utf-8")
    frame = text.split("/* --- FRAME ", 1)[1].split("/* --- SCREEN-01 ", 1)[0]
    code = (SCREENS_JS / "frame.js").read_text(encoding="utf-8")
    states = set(re.findall(r'classList\.toggle\("((?:has|is)-[a-z-]+)"', code))
    assert {"has-follow", "has-panel", "is-panel-open", "is-panel-hidden"} <= states
    for state in states:
        assert f".wb-scr-desk.{state} " in frame or f".wb-scr-desk:not(.{state}) " in frame or f".wb-scr-phone.{state} " in frame, \
            f"no rule of the FRAME section reads {state}"
    assert ".wb-scr-desk.is-panel-hidden { --wb-scr-bot: calc(var(--wb-edge) + 30px); }" in frame, "a hidden panel leaves room for its handle alone"
    assert ".wb-scr-phone.is-lifted .wb-scr-pworld { transform: translateY(calc(-1 * var(--wb-scr-lift, 0px))); }" in frame, "the world lifted over a half sheet"


def test_every_rule_of_the_stylesheet_is_one_line_in_the_namespace_with_tokens_only():
    text = re.sub(r"/\*.*?\*/", "", CSS.read_text(encoding="utf-8"), flags=re.S)
    for line in (ln for ln in text.splitlines() if ln.strip() and not ln.startswith(("@property --wb-cam-", "@property --wb-int-"))):   # the registered properties of the camera (WP-7) and of the interior (CITY-LOOK Z9) have no selector
        line = re.sub(r"^@media[^{]*\{\s*", "", line.strip())
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}( \})?", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-" in selector, f"{selector.strip()!r} is not in the wb-scr namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
    assert not re.search(r"\.wb-blk", CSS.read_text(encoding="utf-8")), "a screen never restyles a block by its classes"


# --- WP-7: the frames measure their parts into Habblaud's insets -----------------------------------------------------------------

MEASURE = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { agentLook, dressDesk } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const box = (n, o) => { n.getBoundingClientRect = () => ({ left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10, ...o }); };
const out = {};
const desk = createDesktopFrame({ backdrop, agentLook });
dressDesk(desk);   // the rail is hidden until it holds agents
const part = (cls) => desk.el.children.find((c) => c.attrs.class === cls);
const world = desk.world;
out.unmeasured = desk.measure(world);
box(world, { left: 0, top: 0, right: 1440, bottom: 900, width: 1440, height: 900 });
box(part("wb-scr-top"), { bottom: 56 });
box(part("wb-scr-follow"), { bottom: 116 });
box(part("wb-scr-list"), { right: 308 });
box(desk.rail.el, { left: 1362 });
box(part("wb-scr-panel"), { top: 700, bottom: 892, height: 192 });
out.desk = desk.measure(world);
const drawer = document.createElement("section");
box(drawer, { left: 982 });
desk.setOverlay(drawer, "drawer");
out.drawer = desk.measure(world);
desk.setOverlay(null);
out.closed = desk.measure(world);
const bare = createDesktopFrame({ backdrop, agentLook, parts: { top: false, follow: false, list: false, panel: false, rail: false, controls: false } });
box(bare.world, { left: 0, top: 0, right: 1440, bottom: 900, width: 1440, height: 900 });
out.bare = bare.measure(bare.world);
const phone = createPhoneFrame({ backdrop, agentLook });
const pw = document.createElement("div");
out.phoneUnmeasured = phone.measure(pw);
box(pw, { left: 0, top: 0, right: 390, bottom: 844, width: 390, height: 844 });
box(phone.shell.bar.el, { bottom: 48 });
box(phone.shell.spend.el, { bottom: 84 });
box(phone.shell.sheet.el, { top: 760 });
out.phone = phone.measure(pw);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_frames_measure_their_parts_into_habblauds_insets(tmp_path):
    out = node(tmp_path, MEASURE)
    assert out["unmeasured"] is None, "a world that cannot be measured gives none"
    assert out["desk"] == {"w": 1440, "h": 900, "insets": {"top": 124, "right": 86, "bottom": 208, "left": 316}}, \
        "the follow bar's bottom, the list's right, the rail's left (the right column) and the panel (the feed) with Habblaud's 8 px gap"
    assert out["drawer"]["insets"]["right"] == 466, "an open right-side panel is the drawer: the leftmost of the right parts"
    assert out["closed"]["insets"] == out["desk"]["insets"]
    assert out["bare"] == {"w": 1440, "h": 900, "insets": {"top": 8, "right": 0, "bottom": 0, "left": 0}}, "a frame with no part covers nothing but the gap"
    assert out["phoneUnmeasured"] is None
    assert out["phone"] == {"w": 390, "h": 844, "insets": {"top": 92, "right": 0, "bottom": 92, "left": 0}, "sheet": True}, "the phone's sheet is the drawer-as-sheet"


# --- the rules every screen module keeps -----------------------------------------------------------------------------------------

# ../office/stage.js: the scene engine (WP-2) holds no DOM, no timer and no clock of its own (the page injects them), so a screen may use it.
# ../office/walk.js: the mover (WP-3), pure like the stage: no DOM, no timer, no clock of its own.
# ../office/owl-trips.js: the owl's trips (WP-6), pure: no DOM, no timer, no clock of its own.
# ../office/handovers.js: the agents' hand-overs (WP-4), pure: no DOM, no timer, no clock of its own.
# ../office/idle.js: the idle life of the figures (WP-IDLE), pure: no DOM, no timer, no clock of its own.
# ../office/camera-control.js: the camera's driving (WP-7, ported from Habblaud), pure: no DOM, no timer, no clock of its own.
# ../office/viewport.js: the free area's measures (WP-7, ported from Habblaud), pure.
# ../office/overlay.js: the heads' placement (WP-CHAT, ported from Habblaud), pure: no DOM, no timer, no clock of its own.
# ../office/world-lod.js: the city world's levels, mips, mounting and settling, pure (CW1). ../office/loop.js: the frame scheduler, no page of its own (the city world's).
# ../office/city/sizes.js: the facade's yard rows and the building's box (CITY-LOOK), pure.
# ../office/idle-spots.js: the idle life's places from the building's plan (CITY-LOOK Z13: the interior finds its decor spots from the pieces), pure: no DOM, no timer, no clock.
# ../office/daylight.js: the ambient's colours and whether it is neutral, pure (the city world's tint and light layer).
# ../office/lighting.js: the light of the day and night cycle (WP-9, ported from Habblaud), pure: no DOM, no timer, no clock of its own (the frame and the time come in).
ALLOWED_IMPORTS = {"../dom.js", "../format.js", "../frame/icons.js", "../frame/arrows.js", "../office/stage.js", "../office/walk.js", "../office/owl-trips.js",
                   "../office/handovers.js", "../office/idle.js", "../office/camera-control.js", "../office/viewport.js", "../office/overlay.js", "../office/lighting.js", "../office/world-lod.js", "../office/loop.js", "../office/daylight.js", "../office/city/sizes.js", "../office/idle-spots.js"}
FORBIDDEN_WORDS = ("fetch(", "XMLHttpRequest", "api.js", "transport.js", "token.js", "localStorage", "sessionStorage", "document.cookie", "wb-blk")


def test_a_screen_imports_only_the_frame_helpers_the_blocks_and_the_screens():
    files = sorted(SCREENS_JS.glob("*.js"))
    assert SCREENS_JS / "frame.js" in files
    for path in files:
        text = path.read_text(encoding="utf-8")
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)   # a JSDoc type import names a module for the checker and loads nothing
        for target in re.findall(r"""(?:\bfrom\s*|\bimport\s*\(\s*|^import\s+)["']([^"']+)["']""", code, flags=re.M):
            assert target in ALLOWED_IMPORTS or re.fullmatch(r"\.\./blocks/[a-z-]+\.js|\./[a-z_-]+\.js", target), f"{path.name} imports {target}"
        for word in FORBIDDEN_WORDS:
            assert word not in text, f"{path.name} holds {word}"


def test_every_screen_module_and_the_page_are_type_checked():
    files = [*SCREENS_JS.glob("*.js"), DEMO / "screens.js", DEMO / "screens-data.js", *DEMO.glob("screen-*.js")]
    assert len(files) >= 3 + len(SCREENS)
    for path in files:
        assert path.read_text(encoding="utf-8").startswith("// @ts-check"), path.name
    config = json.loads((st.REPO / "scripts" / "typecheck" / "tsconfig.json").read_text(encoding="utf-8"))
    for pattern in ("../../interface/js/screens/**/*.js", "../../interface/demo/screens.js", "../../interface/demo/screens-data.js", "../../interface/demo/screen-*.js"):
        assert pattern in config["include"], pattern


def test_a_screen_module_and_its_demo_are_named_by_its_slug():
    slugs = {slug for _, slug, _ in SCREENS}
    for path in SCREENS_JS.glob("*.js"):
        assert path.stem == "frame" or path.stem in slugs or path.stem.split("-")[0] in slugs, f"{path.name}: a screen's files are named by its slug"
    for path in DEMO.glob("screen-*.js"):
        assert path.stem[len("screen-"):] in slugs or path.stem[len("screen-"):].split("-")[0] in slugs, path.name
