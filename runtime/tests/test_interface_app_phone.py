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


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "phone.js", ["../world.js", "../dress.js"])


@needs_node
def test_the_notice_the_follow_bar_the_view_and_the_world(tmp_path):
    out = node(tmp_path, r"""
import { dimmedOf, phoneOf } from "@JS@/app/models/phone.js";
const s = (state, command = null) => ({ state, command, message: null });
const entry = FIX.projects.projects[0];
const own = { status: FIX.status, agents: FIX.agents, pending: FIX.pending };
const ctx = ctxOf(`#/p/${entry.id}`);
const made = phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", view: "list", chrome: ctx.chrome, panel: ctx.panel });
const noRequest = { ...ctx.chrome, follow: { ...ctx.chrome.follow, request: null } };
console.log(JSON.stringify({
  dims: [dimmedOf(s("unreachable")), dimmedOf(s("not-accepted", "accept it")), dimmedOf(s("not-accepted")), dimmedOf(s("ready")),
    dimmedOf(s("unknown-project")), dimmedOf(s("loading"))],
  view: made.model.view, dim: made.dim, figures: made.world.figures.map((f) => f.id), follow: made.model.follow === ctx.chrome.follow || made.model.follow === null,
  tracked: Boolean(ctx.chrome.follow.request),
  untracked: phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", chrome: noRequest, panel: ctx.panel }).model.follow,
  unknown: phoneOf({ entry: null, reads: null, service: s("unknown-project"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).world,
  unread: phoneOf({ entry, reads: {}, service: s("loading"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).world,
  defaultView: phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).model.view,
}));
""")
    assert out["dims"] == [True, True, True, False, False, False], \
        "the column is dimmed for the service unreachable and for a project not accepted (with or without its command); the notice itself is the toasts'"
    assert out["view"] == "list" and out["defaultView"] == "default" and out["dim"] is False
    assert sorted(out["figures"]) == sorted(a["name"] for a in AGENTS["agents"]), "the building in the phone's camera holds every agent of the fixtures"
    assert out["follow"] and out["untracked"] is None, "the follow bar only while a request is tracked"
    assert out["unknown"] is None and out["unread"] is None, "no world for a project the list does not hold, or before its agents answered"


@needs_node
def test_the_mount_draws_the_world_the_notices_and_the_meters_link_and_keeps_the_view(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/phone.js";
const P = FIX.projects.projects[0].id;
const ctx = (hash, extra = {}) => {
  const made = ctxOf(hash, { layout: "phone", ...extra });
  made.chrome = { ...made.chrome, phone: { ...made.chrome.phone, credentials: [{ name: "anthropic", unit: "usd", usdRecorded: 1, usdReserved: 0, runs: 1, limit: 10 }] } };
  return made;
};
const m = mount(ctx(`#/p/${P}`));
m.update(ctx(`#/p/${P}`));
await settle();
const figures = all(m.el, "[data-agent]").map((n) => n.attrs["data-agent"]);
const spend = all(m.el, "button").find((b) => (b.attrs["aria-label"] || "").endsWith("Show every meter"));
spend.click();
const meters = all(m.el, ".wb-blk-meter-row").map((a) => a.attrs.href);
const spendView = m.el.attrs["data-view"];
m.update(ctx(`#/p/${P}`));
const spendKept = m.el.attrs["data-view"];
const list = all(m.el, "button").find((b) => b.attrs["aria-label"] === "Show the list");
list.click();
const opened = m.el.attrs["data-view"];
m.update(ctx(`#/p/${P}`));
const kept = m.el.attrs["data-view"];
m.update(ctx(`#/p/${P}/agent/planning`));
const moved = m.el.attrs["data-view"];
m.update(ctx(`#/p/${P}`, { service: { state: "unreachable", command: null, message: null } }));
// the page puts the terminal toast in the chrome's toasts (main.js); the mount dims the column and the toasts place draws the notice
const withNotice = (service) => {
  const made = ctx(`#/p/${P}`, { service });
  const notice = terminalNoticeOf(service, { project: P, layout: "phone", address: made.address });
  made.chrome = { ...made.chrome, toasts: { ...made.chrome.toasts, notice } };
  return made;
};
m.update(withNotice({ state: "unreachable", command: null, message: null }));
const lost = { dim: Boolean(m.el.querySelector(".wb-blk-phone.is-dim")), toast: text(m.el, ".wb-blk-toast-term") };
m.update(withNotice({ state: "not-accepted", command: "openhora accept-config --project /x", message: null }));
const refusedNotice = { dim: Boolean(m.el.querySelector(".wb-blk-phone.is-dim")), toast: text(m.el, ".wb-blk-toast-term") };
m.update(ctx(`#/p/${P}`));
const back = Boolean(m.el.querySelector(".wb-blk-phone.is-dim")) || Boolean(m.el.querySelector(".wb-blk-toast-term"));
const U = OTHER;
m.update(ctx(`#/p/${U}`, { service: { state: "unknown-project", command: null, message: null } }));
console.log(JSON.stringify({ figures, meters, spendView, spendKept, opened, kept, moved, lost, refusedNotice, back, unknownFigures: all(m.el, "[data-agent]").length,
  costs: routes.controlHash(P, "costs"), used: reads.used, released: reads.released, writes: writes() }));
""".replace("OTHER", json.dumps(other_id(PID))))
    assert out["figures"] and set(out["figures"]) <= {a["name"] for a in AGENTS["agents"]}, "the fixtures' world in the phone's camera"
    assert out["spendView"] == "spend" and out["spendKept"] == "spend", "every meter in the sheet, kept open across a draw of the same route"
    assert out["meters"] == [out["costs"]], "a meter's row links to the control room's Costs tab"
    assert out["opened"] == "list" and out["kept"] == "list" and out["moved"] == "default", \
        "the list drawer stays open across a draw of the same route and closes on a move to another"
    assert out["lost"]["dim"] and "Cannot reach the service at 127.0.0.1:8765." in out["lost"]["toast"] and "Try again" not in out["lost"]["toast"], \
        "the service unreachable: the column dimmed, the terminal toast in the toasts place with the address and no Try again (the phone polls)"
    assert out["refusedNotice"]["dim"] and "not accepted" in out["refusedNotice"]["toast"] and "openhora accept-config --project /x" in out["refusedNotice"]["toast"], \
        "a project not accepted: the toast with its command to copy"
    assert out["back"] is False, "when the state ends the column is clear and the toast leaves"
    assert out["unknownFigures"] == 0, "a project the list does not hold: no world, never the earlier project's"
    assert sorted(out["used"]) == sorted([f"{PID}|status", f"{PID}|agents", f"{other_id(PID)}|status", f"{other_id(PID)}|agents"])
    assert sorted(out["released"]) == sorted([f"{PID}|status", f"{PID}|agents"]) and out["writes"] == []


@needs_node
def test_the_shell_draws_a_building_route_at_phone_width_through_the_mount(tmp_path):
    out = run_node(tmp_path, "const PHONE = true;\n" + SHELL.replace("__FIX__", json.dumps({n: fixture(n) for n in ("projects", "versions", "status", "agents", "pending", "costs")}))
                   .replace("__START__", json.dumps(f"#/p/{PID}")) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, phone: Boolean(root.querySelector(".wb-scr-26-phone")),
  figures: all(root, "[data-agent]").map((n) => n.attrs["data-agent"]) }));
""")
    assert out["base"] == "phone" and out["phone"]
    assert out["figures"] and set(out["figures"]) <= {a["name"] for a in AGENTS["agents"]}


@needs_node
def test_the_phone_keeps_its_world_and_its_view_and_the_city_hands_its_key_on(tmp_path):
    # the phone's sheet only clamps (decision 16), and the world survives a moment with no project (review B1); the harness exposes no control, so the
    # camera is read from its layer's custom properties (--wb-cam-x, --wb-cam-y and --wb-cam-s), which hold the camera's centre and zoom
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/phone.js";
const P = FIX.projects.projects[0].id;
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });   // reduced motion: every move lands in its call
let bottom = 92;
const SIZE = { w: 390, h: 844 };
const m = mount(ctxOf(`#/p/${P}`, { layout: "phone" }));
m.frame.measure = () => ({ ...SIZE, insets: { top: 92, right: 0, bottom, left: 0 }, sheet: true });
m.update(ctxOf(`#/p/${P}`, { layout: "phone" }));
await settle();
const layer = () => m.el.querySelector(".wb-scr-03-cam");
const view = () => { const l = layer(); return { x: l.style.props["--wb-cam-x"], y: l.style.props["--wb-cam-y"], s: l.style.props["--wb-cam-s"], art: m.el.querySelector("canvas").getAttribute("class") }; };
// the person takes the camera: zoomed in twice and panned, so that it is nowhere near the overview
m.camera.key({ key: "+" }, null); m.camera.key({ key: "+" }, null);
for (let i = 0; i < 3; i++) m.camera.key({ key: "ArrowLeft" }, null);
const start = view();
bottom = 420;
m.frame.shell.sheet.setPosition("half");
const half = view();
bottom = 640;
m.frame.shell.sheet.setPosition("full");
const full = view();
bottom = 92;
m.frame.shell.sheet.setPosition("collapsed");
const back = view();
m.camera.key({ key: "0" }, null);
const overview = view();
// B1: a moment with no project, then the fixtures' entry
m.update(ctxOf(`#/p/${P}`, { layout: "phone", projects: [] }));
const none = { layer: Boolean(layer()), attached: layer() && m.el.querySelector(".wb-scr-03-world") !== null, figures: all(m.el, "[data-agent]").length };
m.update(ctxOf(`#/p/${P}`, { layout: "phone" }));
await settle();
const world = m.el.querySelector(".wb-scr-03-world");
const inLayer = all(layer(), "[data-agent]").length;
console.log(JSON.stringify({ start, half, full, back, overview, none, parent: Boolean(world && layer() && world.children.includes(layer())), figures: all(m.el, "[data-agent]").length, inLayer }));
""")
    st = out["start"]
    assert st["art"] != out["overview"]["art"] or st["x"] != out["overview"]["x"], "the person's view is not the overview"
    for key in ("half", "full", "back"):
        v = out[key]
        assert v["x"] == st["x"] and v["art"] == st["art"] and v["s"] == st["s"], f"{key}: the sheet keeps the camera's centre and zoom (decision 16); only the clamp may move it"
        assert v["y"] != out["overview"]["y"] or v["x"] != out["overview"]["x"], f"{key}: the sheet did not frame the building again"
    assert out["none"]["layer"] and out["none"]["figures"] == 0, "a moment with no project: the layer stays attached and empty (review B1)"
    assert out["parent"] and out["figures"] > 0 and out["figures"] == out["inLayer"], "the layer is a child of the world's element, and the figures are found under it"

    # the city hands its key on (the move-in): the building mount's first context has `from == "city"`, observed by the move-in's start, a layer scaled
    # below 1 until the move ends; the same route opened directly starts at rest
    moved = run_node(tmp_path, prelude("#/city") + r"""
import { FakeNode } from "@FAKE@";
const SIZE = [1440, 900];
FakeNode.prototype.getBoundingClientRect = function () {
  const cls = ((this.getAttribute && this.getAttribute("class")) || "").split(" ");
  const none = { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
  return cls.includes("wb-scr-03-world") ? { left: 0, top: 0, right: SIZE[0], bottom: SIZE[1], width: SIZE[0], height: SIZE[1] } : none;
};
const P = ANSWERS.projects.projects[0].id;
const layer = () => root.querySelector(".wb-scr-03-cam");
app.start();
await settle();
app.go(routes.buildingHash(P));
await settle();
console.log(JSON.stringify({ s: layer() ? layer().style.props["--wb-cam-s"] : null }));
""")
    direct = run_node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { FakeNode } from "@FAKE@";
const SIZE = [1440, 900];
FakeNode.prototype.getBoundingClientRect = function () {
  const cls = ((this.getAttribute && this.getAttribute("class")) || "").split(" ");
  const none = { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
  return cls.includes("wb-scr-03-world") ? { left: 0, top: 0, right: SIZE[0], bottom: SIZE[1], width: SIZE[0], height: SIZE[1] } : none;
};
const layer = () => root.querySelector(".wb-scr-03-cam");
app.start();
await settle();
console.log(JSON.stringify({ s: layer() ? layer().style.props["--wb-cam-s"] : null }));
""")
    phone_moved = run_node(tmp_path, prelude("#/city", matches=True) + r"""
import { FakeNode } from "@FAKE@";
const SIZE = [390, 844];
FakeNode.prototype.getBoundingClientRect = function () {
  const cls = ((this.getAttribute && this.getAttribute("class")) || "").split(" ");
  const none = { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
  return cls.includes("wb-scr-03-world") ? { left: 0, top: 0, right: SIZE[0], bottom: SIZE[1], width: SIZE[0], height: SIZE[1] } : none;
};
const P = ANSWERS.projects.projects[0].id;
const layer = () => root.querySelector(".wb-scr-03-cam");
app.start();
await settle();
app.go(routes.buildingHash(P));
await settle();
console.log(JSON.stringify({ s: layer() ? layer().style.props["--wb-cam-s"] : null, base: app.state().base }));
""")
    assert direct["s"] == "1", "a building opened directly starts at rest"
    assert moved["s"] is not None and float(moved["s"]) < 1, "from the city, the building mount's first context has from == city, and the camera's move-in starts (test 6 owns the move)"
    assert phone_moved["base"] == "phone" and phone_moved["s"] is not None and float(phone_moved["s"]) < 1, "the same on the phone layout"


@needs_node
def test_f_follows_the_phones_drawer_agent_and_does_nothing_behind_a_dialog(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/phone.js";
const P = FIX.projects.projects[0].id;
const ctx = () => ctxOf(`#/p/${P}/agent/planning`, { layout: "phone" });
const m = mount(ctx());
m.update(ctx());
await settle();
const dialog = { tagName: "DIV", closest: (sel) => (sel.includes("dialog") ? {} : null) };
console.log(JSON.stringify({ plain: m.camera.key({ key: "f" }, null), upper: m.camera.key({ key: "F" }, null), dialog: m.camera.key({ key: "f" }, dialog),
  typing: m.camera.key({ key: "f" }, { tagName: "INPUT" }) }));
""")
    assert out["plain"] == {"follow": "planning"} and out["upper"] == {"follow": "planning"}, "F follows the agent whose drawer is open"
    assert out["dialog"] is None and out["typing"] is None, "F does nothing behind a dialog, or in a field"


@needs_node
def test_the_day_and_night_choice_reaches_the_phones_world(tmp_path):
    out = node(tmp_path, r"""
process.env.TZ = "Asia/Tokyo";
const { phoneOf } = await import("@JS@/app/models/phone.js");
const { browserClock } = await import("@JS@/app/mount/building.js");
const entry = FIX.projects.projects[0];
const own = { status: FIX.status, agents: FIX.agents, pending: FIX.pending };
const ctx = ctxOf(`#/p/${entry.id}`);
const fallback = browserClock();
const lightOf = (daylight, clock) => phoneOf({ entry, reads: { ...own, ...(clock ? { clock } : {}) }, service: READY, address: "a:1", chrome: ctx.chrome, panel: ctx.panel, ...(daylight === undefined ? {} : { daylight }), fallbackClock: fallback }).world.light;
const saoPaulo = { zone: "America/Sao_Paulo", offset_minutes: -180, now: "2026-12-21T15:00:00Z" };
globalThis.matchMedia = () => ({ matches: true });   // reduced motion: the light jumps to its target, so no frame is needed
const { mount } = await import("@JS@/app/mount/phone.js");
const keyOf = (m) => { const n = m.el.querySelector('[data-light="map"]'); return n ? n.getAttribute("data-light-key") : null; };
prefs.set("daylight", "day");
const mounted = mount(ctxOf(`#/p/${entry.id}`, { layout: "phone" }));
mounted.update(ctxOf(`#/p/${entry.id}`, { layout: "phone" }));
await settle();
const dayKey = keyOf(mounted);
prefs.set("daylight", "night");
mounted.update(ctxOf(`#/p/${entry.id}`, { layout: "phone" }));
const nightKey = keyOf(mounted);
const drawn = [dayKey, nightKey];
console.log(JSON.stringify({
  browser: fallback.offset_minutes,
  night: lightOf("night", saoPaulo), day: lightOf("day", saoPaulo), automatic: lightOf("automatic", saoPaulo), auto: lightOf("auto", saoPaulo), unset: lightOf(undefined, saoPaulo),
  noRead: lightOf("night", null), noOffset: lightOf("night", { zone: "America/Sao_Paulo", now: "2026-12-21T15:00:00Z" }),
  keys: [JSON.stringify(lightOf("night", saoPaulo)) !== JSON.stringify(lightOf("day", saoPaulo))],
  drawn,
}));
""")

    assert out["browser"] == 540, "the test's browser is in Tokyo"
    assert out["night"] == {"mode": "night", "offset": -180}, "the choice and the runtime's zone, not the browser's"
    assert out["day"] == {"mode": "day", "offset": -180}
    assert out["automatic"] == {"mode": "auto", "offset": -180} and out["auto"] == {"mode": "auto", "offset": -180} and out["unset"] == {"mode": "auto", "offset": -180}
    assert out["noRead"] == {"mode": "night", "offset": 540}, "with no clock read, the browser's offset"
    assert out["noOffset"] == {"mode": "night", "offset": 540}, "a read that answered with no offset falls back to the browser's, field by field"
    assert out["keys"] == [True], "a change of the preference changes what the mount draws"
    assert out["drawn"][0] != out["drawn"][1] and out["drawn"][0] is not None and out["drawn"][1] is not None, "the mount sets the screen again with the new light after a preference change"
