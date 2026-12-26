"""Tests of the phone layout's model and mount (package C-1 of the new interface): `interface/js/app/models/phone.js` and
`interface/js/app/mount/phone.js`, SCREEN-26 (every building route at 899 px wide or less), fed from the service's answers.

The model is pure and runs under Node over the demo fixtures: the shell's notice for the service's state (the plan's section 3.5), the follow bar only
while a request is tracked, the view the mount keeps, and the building in the phone's camera. The mount runs over the fake context of
`test_interface_app_building.py`: it draws the fixtures' world, the notices, a meter's link to the control room's Costs tab, keeps the view open across
draws of the same route and closes it on a move, draws no world for a project the list does not hold, and reads the project's status and agents only.
Last, the shell draws a building route at phone width through this mount. Names and ids come from the fixture files (the plan's section 6, rule 3b).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_phone.py
"""
from __future__ import annotations

import json

from test_interface_app_shell import prelude
from test_interface_app_building import AGENTS, JS_APP, PID, SHELL, fixture, needs_node, node, other_id, pure_module, run_node
from test_interface_app_building import node as building_node
from test_interface_app_world_mount import STAGE, two_projects

SECOND = other_id(PID)


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "phone.js", [])


@needs_node
def test_the_notice_the_follow_bar_the_view_and_the_city_form(tmp_path):
    out = node(tmp_path, r"""
import { dimmedOf, phoneOf } from "@JS@/app/models/phone.js";
import { CITY_TITLE } from "@JS@/app/models/chrome.js";
const s = (state, command = null) => ({ state, command, message: null });
const entry = FIX.projects.projects[0];
const ctx = ctxOf(`#/p/${entry.id}`);
const made = phoneOf({ place: "building", service: s("ready"), view: "list", chrome: ctx.chrome, panel: ctx.panel });
const noRequest = { ...ctx.chrome, follow: { ...ctx.chrome.follow, request: null } };
const withToast = { ...ctx.chrome, toasts: { ...ctx.chrome.toasts, items: [{ id: "x" }] } };
const cityCtx = ctxOf("#/city");
const city = phoneOf({ place: "city", service: s("ready"), chrome: { ...withToast, phone: cityCtx.chrome.phone }, panel: ctx.panel });
console.log(JSON.stringify({
  dims: [dimmedOf(s("unreachable")), dimmedOf(s("not-accepted", "accept it")), dimmedOf(s("not-accepted")), dimmedOf(s("ready")),
    dimmedOf(s("unknown-project")), dimmedOf(s("loading"))],
  view: made.model.view, dim: made.dim, follow: made.model.follow === ctx.chrome.follow || made.model.follow === null,
  tracked: Boolean(ctx.chrome.follow.request), title: made.model.phone.title === undefined,
  untracked: phoneOf({ place: "building", service: s("ready"), chrome: noRequest, panel: ctx.panel }).model.follow,
  defaultView: phoneOf({ service: s("ready"), chrome: ctx.chrome, panel: ctx.panel }).model.view,
  city: { title: city.model.phone.title, word: CITY_TITLE, follow: city.model.follow, items: city.model.toasts.items.length, projects: city.model.list.projects.length, listed: ctx.chrome.list.projects.length },
}));
""")
    assert out["dims"] == [True, True, True, False, False, False], \
        "the column is dimmed for the service unreachable and for a project not accepted (with or without its command); the notice itself is the toasts'"
    assert out["view"] == "list" and out["defaultView"] == "default" and out["dim"] is False
    assert out["follow"] and out["untracked"] is None, "the follow bar only while a request is tracked"
    assert out["title"] is True, "at a building the icon bar keeps the project's name"
    assert out["city"]["title"] == "City" == out["city"]["word"], "away from a project the title is City (7.6)"
    assert out["city"]["follow"] is None and out["city"]["items"] == 0, "the city's form has no follow bar and no decision toast"
    assert out["city"]["projects"] == out["city"]["listed"] > 0, "the projects are in the drawer"


PHONE_BOX = {"w": 390, "h": 760}


def phone_stage(tmp_path, start: str, body: str, listing: dict | None = None, pre: str = "") -> dict:
    """The world mount's stage (the fake clock, the world's box measured) with the phone base in its place, at 390 × 760."""
    text = STAGE.replace("@JS@/app/mount/world.js", "@JS@/app/mount/phone.js").replace("let opts = {};", 'let opts = { layout: "phone" };')
    text = text.replace("width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900", f"width: {PHONE_BOX['w']}, height: {PHONE_BOX['h']}, top: 0, left: 0, right: {PHONE_BOX['w']}, bottom: {PHONE_BOX['h']}")
    text = text.replace("LISTING", json.dumps(listing or two_projects())).replace("START", json.dumps(start)).replace("/*PRE*/", pre)
    return building_node(tmp_path, text + body)


@needs_node
def test_the_mount_draws_the_world_the_notices_and_the_meters_link_and_keeps_the_view(tmp_path):
    out = phone_stage(tmp_path, f"#/p/{PID}", r"""
const metered = (made) => { made.chrome = { ...made.chrome, phone: { ...made.chrome.phone, credentials: [{ name: "anthropic", unit: "usd", usdRecorded: 1, usdReserved: 0, runs: 1, limit: 10 }] } }; return made; };
const put2 = (hash, extra) => metered(put(hash, extra));
await tick(2500);
m.update(put2(`#/p/${PID}`));
const figures = all(m.el, "[data-agent]").map((n) => n.attrs["data-agent"]);
const world = Boolean(m.el.querySelector(".wb-scr-02-world"));
const spend = all(m.el, "button").find((b) => (b.attrs["aria-label"] || "").endsWith("Show every meter"));
spend.click();
const meters = all(m.el, ".wb-blk-meter-row").map((a) => a.attrs.href);
const spendView = m.el.attrs["data-view"];
m.update(put2(`#/p/${PID}`));
const spendKept = m.el.attrs["data-view"];
const list = all(m.el, "button").find((b) => b.attrs["aria-label"] === "Show the list");
list.click();
const opened = m.el.attrs["data-view"];
m.update(put2(`#/p/${PID}`));
const kept = m.el.attrs["data-view"];
m.update(put2(`#/p/${PID}/agent/planning`));
const moved = m.el.attrs["data-view"];
// the page puts the terminal toast in the chrome's toasts (main.js); the mount dims the column and the toasts place draws the notice
const withNotice = (service) => {
  const made = put2(`#/p/${PID}`, { service });
  made.chrome = { ...made.chrome, toasts: { ...made.chrome.toasts, notice: terminalNoticeOf(service, { project: PID, layout: "phone", address: made.address }) } };
  return made;
};
m.update(withNotice({ state: "unreachable", command: null, message: null }));
const lost = { dim: Boolean(m.el.querySelector(".wb-blk-phone.is-dim")), toast: termText(m.el) };
m.update(withNotice({ state: "not-accepted", command: "openhora accept-config --project /x", message: null }));
const refusedNotice = { dim: Boolean(m.el.querySelector(".wb-blk-phone.is-dim")), toast: termText(m.el) };
m.update(put2(`#/p/${PID}`));
const back = Boolean(m.el.querySelector(".wb-blk-phone.is-dim")) || Boolean(m.el.querySelector(".wb-blk-toast-term"));
opts = { layout: "phone", service: { state: "unknown-project", command: null, message: null } };
current = "#/p/ffffffffffff";
await tick(2500);
console.log(JSON.stringify({ figures, world, meters, spendView, spendKept, opened, kept, moved, lost, refusedNotice, back, focus: m.camera.stats().focus, log: log.slice(),
  costs: routes.controlHash(PID, "costs"), writes: writes() }));
""")
    assert out["world"], "the phone frame holds the world (7.6)"
    assert out["figures"] and set(out["figures"]) <= {a["name"] for a in AGENTS["agents"]}, "the fixtures' building, drawn by the world at its interior level"
    assert out["spendView"] == "spend" and out["spendKept"] == "spend", "every meter in the sheet, kept open across a draw of the same route"
    assert out["meters"] == [out["costs"]], "a meter's row links to the control room's Costs tab"
    assert out["opened"] == "list" and out["kept"] == "list" and out["moved"] == "default", \
        "the list drawer stays open across a draw of the same route and closes on a move to another"
    assert out["lost"]["dim"] and "Cannot reach the service at 127.0.0.1:8765." in out["lost"]["toast"] and "Try again" not in out["lost"]["toast"], \
        "the service unreachable: the column dimmed, the terminal toast in the toasts place with the address and no Try again (the phone polls)"
    assert out["refusedNotice"]["dim"] and "not accepted" in out["refusedNotice"]["toast"] and "openhora accept-config --project /x" in out["refusedNotice"]["toast"], \
        "a project not accepted: the toast with its command to copy"
    assert out["back"] is False, "when the state ends the column is clear and the toast leaves"
    assert out["focus"] is None and out["log"] == [], "a project the list does not hold: the camera fits the city, never another project's building, and the route is left alone"
    assert out["writes"] == []


@needs_node
def test_the_shell_draws_a_building_route_at_phone_width_through_the_mount(tmp_path):
    out = run_node(tmp_path, "const PHONE = true;\n" + SHELL.replace("__FIX__", json.dumps({n: fixture(n) for n in ("projects", "versions", "status", "agents", "pending", "costs")}))
                   .replace("__START__", json.dumps(f"#/p/{PID}")) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, phone: Boolean(root.querySelector(".wb-scr-26-phone")), world: Boolean(root.querySelector(".wb-scr-02-world")),
  city: Boolean(root.querySelector(".wb-scr-02-city.is-phone")) }));
""")
    assert out["base"] == "phone" and out["phone"]
    assert out["world"] and out["city"], "the world, in the phone layout's frame (the camera draws its interiors once the box is measured)"


@needs_node
def test_the_phone_base_hosts_the_world_in_its_city_form_with_at_most_four_interiors(tmp_path):
    import copy

    many = two_projects()
    for i in range(6):
        extra = copy.deepcopy(many["projects"][0])
        extra["id"] = f"{i + 1:012x}"[::-1].replace("0", "a")
        extra["name"] = f"Shop {i}"
        many["projects"].append(extra)
    out = phone_stage(tmp_path, "#/city", r"""
await tick(1500);
const st = m.camera.stats();
const titleOf = () => all(m.el, ".wb-blk-pbar button").map((b) => b.attrs.title).filter(Boolean);
const city = {
  zoom: st.zoom, world: Boolean(m.el.querySelector(".wb-scr-02-world")), phone: m.el.cls().includes("wb-scr-26-phone"), focus: st.focus,
  title: all(m.el, ".wb-blk-pbar-name, .wb-blk-pbar button").map((b) => (b.textContent || "").trim()).filter((t) => t === "City").length > 0,
  follow: Boolean(all(m.el, ".wb-scr-follow").find((n) => !n.hidden && n.children.length)), mounted: st.interiors,
};
current = `#/p/${A}`;
await tick(2500);
// a neighbourhood at the interior level's edge: the most mounted at any time over a wide zoom out and in
let most = 0;
for (let i = 0; i < 10; i++) { m.camera.key({ key: i < 5 ? "-" : "+", preventDefault() {} }, null); await tick(300); most = Math.max(most, m.camera.stats().mounted || 0); }
const inside = { focus: m.camera.stats().focus, zoom: m.camera.stats().zoom, most };
console.log(JSON.stringify({ city, inside }));
""", listing=many)
    c = out["city"]
    assert c["world"] and c["phone"] and c["focus"] is None and c["zoom"] < 1, "the phone's city is the world in the phone frame, fitted"
    assert c["title"], "the icon bar's title is City"
    assert out["inside"]["focus"] == PID and out["inside"]["zoom"] >= 0.5, "a project's route flies to its building at the phone's interior level, 1/2 (R15)"
    assert out["inside"]["most"] <= 4, "at most 4 interiors are ever mounted on the phone (7.3)"


@needs_node
def test_the_phone_keeps_its_view_of_the_camera_when_the_sheet_moves_and_the_city_hands_its_key_on(tmp_path):
    # the phone's sheet only clamps (decision 16): the person's zoom and centre stay when the sheet moves
    out = phone_stage(tmp_path, f"#/p/{PID}", r"""
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });   // reduced motion
let bottom = 92;
m.frame.measure = () => ({ w: 390, h: 760, insets: { top: 92, right: 0, bottom, left: 0 }, sheet: true });
m.camera.remeasure();
await tick(2500);
const view = () => { const s = m.camera.stats(); return { x: Math.round(s.x), y: Math.round(s.y), zoom: s.zoom }; };
m.camera.key({ key: "+", preventDefault() {} }, null); await tick(500);
for (let i = 0; i < 2; i++) { m.camera.key({ key: "ArrowLeft", preventDefault() {} }, null); advance(48); m.update(put()); }
await tick(500);
const start = view();
bottom = 420; m.frame.shell.sheet.setPosition("half"); await tick(300);
const half = view();
bottom = 92; m.frame.shell.sheet.setPosition("collapsed"); await tick(300);
const back = view();
// a moment with no project (review B1): the world stays attached and draws nothing, then the projects come back
opts = { layout: "phone", projects: [] };
m.update(put()); await tick(300);
const none = { world: Boolean(m.el.querySelector(".wb-scr-02-world")), figures: all(m.el, "[data-agent]").length };
opts = { layout: "phone" };
await tick(2500);
console.log(JSON.stringify({ start, half, back, none, figures: all(m.el, "[data-agent]").length }));
""")
    st = out["start"]
    for key in ("half", "back"):
        assert out[key]["zoom"] == st["zoom"], f"{key}: the sheet keeps the camera's zoom (decision 16)"
    assert out["none"]["world"] and out["none"]["figures"] == 0, "a moment with no project: the world stays attached and empty (review B1)"
    assert out["figures"] > 0, "and the building is drawn again when the projects return"


@needs_node
def test_f_follows_the_phones_drawer_agent_and_does_nothing_behind_a_dialog(tmp_path):
    out = phone_stage(tmp_path, f"#/p/{PID}/agent/planning", r"""
await tick(2000);
const dialog = { tagName: "DIV", closest: (sel) => (sel.includes("dialog") ? {} : null) };
console.log(JSON.stringify({ plain: m.camera.key({ key: "f" }, null), upper: m.camera.key({ key: "F" }, null), dialog: m.camera.key({ key: "f" }, dialog),
  typing: m.camera.key({ key: "f" }, { tagName: "INPUT" }) }));
""")
    assert out["plain"] == {"follow": "planning"} and out["upper"] == {"follow": "planning"}, "F follows the agent whose drawer is open"
    assert out["dialog"] is None and out["typing"] is None, "F does nothing behind a dialog, or in a field"


@needs_node
def test_the_cameras_face_on_the_phone_shows_a_room_and_an_agent_of_the_routes_project_only(tmp_path):
    # TOUR-STEPS's camera-face test, run on the phone's world (CW5b): with two buildings, the hooks act on the route's project
    out = phone_stage(tmp_path, f"#/p/{SECOND}", r"""
await tick(3000);
const before = m.camera.stats().focus;
const agent = m.camera.showAgent("ada");
const room = m.camera.showRoom("place:archive");
await tick(1500);
const after = m.camera.stats().focus;
current = "#/city";
await tick(2500);
console.log(JSON.stringify({ before, agent, room, after, none: [m.camera.showAgent("ada"), m.camera.showRoom("place:archive")], list: [m.showList(true), m.showList(true), m.showList(false), m.showList(false)] }));
""")
    assert out["before"] == SECOND and out["after"] == SECOND, "the camera stays in the route's building"
    assert out["agent"] is True and out["room"] is True
    assert out["none"] == [False, False], "no project in the route: nothing to show"
    assert out["list"] == [True, False, True, False], "the tour's list drawer: true only when the view changed"


@needs_node
def test_the_day_and_night_choice_reaches_the_phones_world(tmp_path):
    out = node(tmp_path, r"""
process.env.TZ = "Asia/Tokyo";
const { lightOf: dressLight } = await import("@JS@/app/dress.js");
const { browserClock } = await import("@JS@/app/mount/world.js");
const fallback = browserClock();
const lightOf = (daylight, clock) => dressLight(daylight === undefined ? "automatic" : daylight, clock, fallback);
const saoPaulo = { zone: "America/Sao_Paulo", offset_minutes: -180, now: "2026-12-21T15:00:00Z" };
console.log(JSON.stringify({
  browser: fallback.offset_minutes,
  night: lightOf("night", saoPaulo), day: lightOf("day", saoPaulo), automatic: lightOf("automatic", saoPaulo), auto: lightOf("auto", saoPaulo), unset: lightOf(undefined, saoPaulo),
  noRead: lightOf("night", null), noOffset: lightOf("night", { zone: "America/Sao_Paulo", now: "2026-12-21T15:00:00Z" }),
  keys: [JSON.stringify(lightOf("night", saoPaulo)) !== JSON.stringify(lightOf("day", saoPaulo))],
}));
""")

    assert out["browser"] == 540, "the test's browser is in Tokyo"
    assert out["night"] == {"mode": "night", "offset": -180}, "the choice and the runtime's zone, not the browser's"
    assert out["day"] == {"mode": "day", "offset": -180}
    assert out["automatic"] == {"mode": "auto", "offset": -180} and out["auto"] == {"mode": "auto", "offset": -180} and out["unset"] == {"mode": "auto", "offset": -180}
    assert out["noRead"] == {"mode": "night", "offset": 540}, "with no clock read, the browser's offset"
    assert out["noOffset"] == {"mode": "night", "offset": 540}, "a read that answered with no offset falls back to the browser's, field by field"
    assert out["keys"] == [True], "a change of the preference changes the light"


@needs_node
def test_the_next_step_card_is_away_while_the_list_covers_the_world(tmp_path):
    out = phone_stage(tmp_path, f"#/p/{PID}", r"""
await tick(3000);
const place = () => m.el.querySelector(".wb-scr-02-state");
const seen = () => [place().hidden, place().textContent];
const open = seen();
m.showList(true); m.update(put(current));
const listed = seen();
m.showList(false); m.update(put(current));
console.log(JSON.stringify({ open, listed, back: seen() }));
""", pre="STATES[`${A}|agents`] = answered({ agents: [] });")
    assert out["open"][0] is False and out["open"][1].startswith("This project has no agents yet.")
    assert out["listed"][0] is True and out["back"] == out["open"]


@needs_node
def test_the_phones_invitation_with_no_link_is_drawn_and_drawn_again(tmp_path):
    quiet = json.dumps({"requests": [], "pending": [], "held": []})
    out = phone_stage(tmp_path, f"#/p/{PID}", r"""
globalThis.SAY = false;
await tick(2500);
const at = m.el.querySelector(".wb-scr-02-state");
console.log(JSON.stringify({ text: at.hidden ? null : at.textContent, links: all(at, "a").length }));
""", pre=f"STATES[`${{A}}|status`] = answered({quiet}); STATES[`${{A}}|pending`] = answered({{ pending: [] }});")
    assert out == {"text": "Nothing was asked here yet.", "links": 0}, out
