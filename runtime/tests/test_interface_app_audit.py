"""Tests of the audit screen (package C-5 of the new interface): its model (`interface/js/app/models/audit.js`) and its mount
(`interface/js/app/mount/audit.js`), a base of its own over SCREEN-10, `screens/audit.js` (FLOW-16).

The service has no read of the messages between agents (G-33) nor of the delegations (G-36): the screen draws "loading" while the project list is
read, then its error state worded as the plan's Q-1 answers it ("This needs a newer openhora service.", no command, no Try again). The route's filters
are kept and drawn on the bar; a choice replaces the route with the one that holds it. The agent filter's values are the fixture's agents (read from
`interface/demo/fixtures/agents.json`, never typed). The mount reads only `agents` and sends nothing; it draws the frame's chrome (the top bar and the
rail on a computer, the icon bar on a phone). Last, the shell opens the audit's route as its base.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_audit.py
"""
from __future__ import annotations

import json

from test_interface_app_detail import AGENTS, PID, PROJECTS, node, prelude, shown
from test_interface_blocks import needs_node

NOT_AVAILABLE = "This needs a newer openhora service."
FIRST = AGENTS["agents"][0]["name"]


@needs_node
def test_the_model_keeps_the_routes_filters_and_takes_the_agent_values_from_the_agents_read(tmp_path):
    out = node(tmp_path, r"""
import { auditView } from "@JS@/app/models/audit.js";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const ready = { state: "ready", command: null, message: null };
console.log(JSON.stringify({
  loading: auditView({ project: "p", filters: null, service: { state: "loading", command: null, message: null } }),
  error: auditView({ project: "p", filters: { agent: """ + json.dumps(FIRST) + r""", kind: "question" }, service: ready, agents: AGENTS }) }));
""")
    assert out["loading"] == {"project": "p", "state": "loading", "chosen": {}, "options": {}, "days": [], "delegations": [], "older": False}
    error = out["error"]
    assert error["state"] == "error" and error["chosen"] == {"agent": FIRST, "kind": "question"} and error["days"] == [] and error["delegations"] == []
    assert error["options"]["agent"] == [{"value": a["name"], "label": shown(a["name"]), "agent": a["name"]} for a in AGENTS["agents"]]


@needs_node
def test_the_mount_is_a_base_with_the_top_bar_and_rail_the_not_available_sentence_and_the_filters_of_the_route(tmp_path):
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/audit.js";
const at = `#/p/${PID}/audit?agent=""" + FIRST + r"""&kind=question`;
const m = mount(context(at));
m.update(context(at));
await settle();
m.update(context(at));
const el = m.el;

const triggers = el.querySelectorAll(".wb-blk-au-trig").map((b) => b.attrs["aria-label"]);
const seen = { cls: el.attrs.class, full: Boolean(el.querySelector(".wb-scr-10-full")), top: el.querySelector(".wb-scr-top") ? el.querySelector(".wb-scr-top").textContent : "",
  note: el.querySelector(".wb-blk-tfail .wb-blk-note-text").textContent, shownButtons: el.querySelectorAll(".wb-blk-tfail button").filter((b) => !b.hidden).length,
  triggers, frame: Boolean(m.frame) };
// choose another kind: the route that holds it replaces this one
const kind = el.querySelectorAll(".wb-blk-au-filter").find((f) => f.querySelector(".wb-blk-au-trig").attrs["aria-label"].startsWith("Kind"));
kind.querySelector(".wb-blk-au-trig").click();
const option = kind.querySelectorAll("[role=option]").find((o) => o.textContent === "request");
option.click();
const chose = nav.slice();
nav.length = 0;
const root = el.querySelector(".wb-scr-10-full").children[0];
const escaped = esc(root);
const afterEscape = nav.slice();
m.dispose();
console.log(JSON.stringify({ seen, chose, escaped, afterEscape, registered, writes: calls.filter((c) => c[0] !== "agents"), released }));
""")
    seen = out["seen"]
    assert "wb-scr-10-desk" in seen["cls"] and seen["full"] and seen["frame"], "the full view under the top bar, in a frame of its own (D-2)"
    assert PROJECTS["projects"][0]["name"] in seen["top"], "the top bar names the project"
    assert seen["note"] == NOT_AVAILABLE and seen["shownButtons"] == 0, "Q-1: one sentence, no Try again"
    assert f"Agent: {shown(FIRST)}" in seen["triggers"] and "Kind: question" in seen["triggers"], "the route's filters stand on the bar"
    assert out["chose"] == [["replace", f"#/p/{PID}/audit?agent={FIRST}&kind=request"]], "a choice replaces the route with the one that holds it"
    assert out["escaped"] is True and out["afterEscape"] == [["close"]], "Escape in the view closes the screen once"
    assert out["registered"] == [[PID, "agents", PID]] and out["writes"] == [], "the agents read only; nothing is sent"
    assert out["released"] == [[PID, "agents"]]


@needs_node
def test_the_mount_draws_loading_while_the_list_is_read_and_the_phone_sheet_at_full(tmp_path):
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/audit.js";
const at = `#/p/${PID}/audit`;
const loading = { state: "loading", command: null, message: null };
const d = mount(context(at, { service: loading }));
d.update(context(at, { service: loading }));
const busy = d.el.querySelector(".wb-blk-au-view").attrs["aria-busy"];
const p = mount(context(at, { layout: "phone" }));
p.update(context(at, { layout: "phone" }));
const sheet = p.frame.shell.sheet.content();
console.log(JSON.stringify({ busy, phone: p.el.attrs.class, name: sheet.name, note: sheet.el.querySelector(".wb-blk-note-text").textContent }));
""")
    assert out["busy"] == "true", "loading while the project list is read"
    assert "wb-scr-10-phone" in out["phone"] and out["name"] == "Messages between agents" and out["note"] == NOT_AVAILABLE


@needs_node
def test_the_shell_draws_the_audit_route_as_its_own_base(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/audit") + r"""
app.start();
await settle();
const s = app.state();
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, desk: Boolean(one(".wb-scr-10-desk")), note: one(".wb-blk-tfail .wb-blk-note-text").textContent }));
""")
    assert out == {"base": "audit", "overlay": None, "desk": True, "note": NOT_AVAILABLE}
