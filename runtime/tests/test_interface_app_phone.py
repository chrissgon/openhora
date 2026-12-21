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

from test_interface_app_building import AGENTS, JS_APP, PID, SHELL, fixture, needs_node, node, other_id, pure_module, run_node


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "phone.js", ["../world.js", "../dress.js"])


@needs_node
def test_the_notice_the_follow_bar_the_view_and_the_world(tmp_path):
    out = node(tmp_path, r"""
import { noticeOf, phoneOf } from "@JS@/app/models/phone.js";
const s = (state, command = null) => ({ state, command, message: null });
const entry = FIX.projects.projects[0];
const own = { status: FIX.status, agents: FIX.agents, pending: FIX.pending };
const ctx = ctxOf(`#/p/${entry.id}`);
const made = phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", view: "list", chrome: ctx.chrome, panel: ctx.panel });
const noRequest = { ...ctx.chrome, follow: { ...ctx.chrome.follow, request: null } };
console.log(JSON.stringify({
  notices: [noticeOf(s("unreachable"), "a:1"), noticeOf(s("not-accepted", "accept it"), "a:1"), noticeOf(s("not-accepted"), "a:1"), noticeOf(s("ready"), "a:1"),
    noticeOf(s("unknown-project"), "a:1"), noticeOf(s("loading"), "a:1")],
  view: made.model.view, notice: made.notice, figures: made.world.figures.map((f) => f.id), follow: made.model.follow === ctx.chrome.follow || made.model.follow === null,
  tracked: Boolean(ctx.chrome.follow.request),
  untracked: phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", chrome: noRequest, panel: ctx.panel }).model.follow,
  unknown: phoneOf({ entry: null, reads: null, service: s("unknown-project"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).world,
  unread: phoneOf({ entry, reads: {}, service: s("loading"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).world,
  defaultView: phoneOf({ entry, reads: own, service: s("ready"), address: "a:1", chrome: ctx.chrome, panel: ctx.panel }).model.view,
}));
""")
    assert out["notices"] == [{"kind": "unreachable", "address": "a:1"}, {"kind": "not-accepted", "command": "accept it"}, None, None, None, None], \
        "the service unreachable names the address; a project not accepted gives the command once a 412 gave it; nothing else has a notice"
    assert out["view"] == "list" and out["defaultView"] == "default" and out["notice"] is None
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
const lost = text(m.el, ".wb-blk-pnotice");
m.update(ctx(`#/p/${P}`, { service: { state: "not-accepted", command: "openhora accept-config --project /x", message: null } }));
const refusedNotice = text(m.el, ".wb-blk-pnotice");
const U = OTHER;
m.update(ctx(`#/p/${U}`, { service: { state: "unknown-project", command: null, message: null } }));
console.log(JSON.stringify({ figures, meters, spendView, spendKept, opened, kept, moved, lost, refusedNotice, unknownFigures: all(m.el, "[data-agent]").length,
  costs: routes.controlHash(P, "costs"), used: reads.used, released: reads.released, writes: writes() }));
""".replace("OTHER", json.dumps(other_id(PID))))
    assert out["figures"] and set(out["figures"]) <= {a["name"] for a in AGENTS["agents"]}, "the fixtures' world in the phone's camera"
    assert out["spendView"] == "spend" and out["spendKept"] == "spend", "every meter in the sheet, kept open across a draw of the same route"
    assert out["meters"] == [out["costs"]], "a meter's row links to the control room's Costs tab"
    assert out["opened"] == "list" and out["kept"] == "list" and out["moved"] == "default", \
        "the list drawer stays open across a draw of the same route and closes on a move to another"
    assert "127.0.0.1:8765" in out["lost"] and "openhora accept-config --project /x" not in out["lost"]
    assert "not accepted" in out["refusedNotice"], "a project not accepted: the notice with its command to copy"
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
