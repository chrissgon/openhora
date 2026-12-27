"""Tests of the audit screen (package C-5 of the new interface, drawn from its reads by package MOCK): its model (`interface/js/app/models/audit.js`)
and its mount (`interface/js/app/mount/audit.js`), a base of its own over SCREEN-10, `screens/audit.js` (FLOW-16).

The screen draws the record of messages between agents (`api.agentMessages`, G-33) read with the route's filters, newest first under each day's heading,
and the delegations in force with their ready Remove command (`api.delegations`, G-36). The answers here are the mock world's (`interface/js/mocks/
world.js`, the page's one fictional dataset, read through its own handler, never typed); the agent filter's values are the fixture's agents (read from
`interface/js/mocks/fixtures/agents.json`). It draws "loading" while the project list or the record is read; a record the service lacks the route of
(a 404 with no sentence of its own, or the service's default one) draws the plan's Q-1 sentence, "This needs a newer openhora service.", with no Try
again. The route's filters are kept and drawn on the bar; a choice replaces the route with the one that holds it; "Show older" reads the next page with
the cursor the last page gave. The mount reads the agents, the record and the delegations, and sends nothing; it draws the frame's chrome (the top bar
and the rail on a computer, the icon bar on a phone). Last, the shell opens the audit's route as its base.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_audit.py
"""
from __future__ import annotations

import json

from test_interface_app_chain import WORLD
from test_interface_app_detail import AGENTS, PID, PROJECTS, node, prelude, shown
from test_interface_blocks import needs_node

NOT_AVAILABLE = "This needs a newer openhora service."
CLARA = next(a["name"] for a in AGENTS["agents"] if a["name"] == "clara")     # an agent of the record with questions to and from it


def mount_prelude(**failing) -> str:
    """The mounts' prelude with the record and the delegations answering from the world (or failing as `failing` says, by client function)."""
    return prelude(failing=failing) + WORLD + r"""
const fromOr = (name, path) => async (p, query = {}) => { calls.push([name, p, query]); if (FAILING[name]) throw new ApiError(...FAILING[name]); return fromWorld(path, query); };
known.agentMessages = fromOr("agentMessages", "agent-messages");
known.delegations = async (p) => { calls.push(["delegations", p]); if (FAILING.delegations) throw new ApiError(...FAILING.delegations); return fromWorld("delegations"); };
await fromWorld("agent-messages");     // the world builds its state on its first answer: built before the mount reads, so a settle is enough
"""


@needs_node
def test_the_model_draws_the_record_newest_first_under_its_days_with_the_delegations_in_force(tmp_path):
    out = node(tmp_path, WORLD + r"""
import { auditView, dayOf, dayLabel } from "@JS@/app/models/audit.js";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const ready = { state: "ready", command: null, message: null };
const record = await fromWorld("agent-messages");
const dels = await fromWorld("delegations");
const states = new Map(AGENTS.agents.map((a) => [a.name, "idle"]));
const now = new Date();
const view = auditView({ project: "p", filters: { kind: "question" }, service: ready, agents: AGENTS, read: { loaded: true, value: record, error: null },
  delegations: { loaded: true, value: dels, error: null }, states, now });
console.log(JSON.stringify({ record, dels, view, labels: record.messages.map((m) => dayLabel(dayOf(m.created_at), now)),
  loading: auditView({ project: "p", filters: null, service: { state: "loading", command: null, message: null } }),
  reading: auditView({ project: "p", filters: null, service: ready }).state,
  empty: auditView({ project: "p", filters: null, service: ready, read: { loaded: true, value: { messages: [], next_before: null }, error: null } }).state }));
""")
    record, view = out["record"], out["view"]
    assert out["loading"]["state"] == "loading" and out["loading"]["days"] == [] and out["reading"] == "loading" and out["empty"] == "empty"
    assert view["state"] == "ready" and view["notice"] is None and view["chosen"] == {"kind": "question"}
    rows = sorted(record["messages"], key=lambda m: -m["id"])
    drawn = [m for day in view["days"] for m in day["messages"]]
    assert [m["text"] for m in drawn] == [r["text"] for r in rows], "every message of the read, newest first"
    assert [d["label"] for d in view["days"]] == list(dict.fromkeys(out["labels"])), "one heading per day, in the record's order"
    assert all(m["belongs"] == f"Chain {r['chain']}" for m, r in zip(drawn, rows))
    in_force = [d for d in out["dels"]["delegations"] if d["in_force"]]
    assert [(d["agent"]["id"], d["words"], d["command"]) for d in view["delegations"]] == [(d["agent"], d["words"], d["remove_command"]["command"]) for d in in_force]
    assert view["options"]["agent"] == [{"value": a["name"], "label": shown(a["name"]), "agent": a["name"]} for a in AGENTS["agents"]]
    assert [o["value"] for o in view["options"]["chain"]] == [f"chain:{c}" for c in sorted({r["chain"] for r in rows})]
    assert [o["value"] for o in view["options"]["level"]] == sorted({r["level"] for r in rows if r["level"]})
    assert view["older"] is False and view["before"] is None


@needs_node
def test_the_filters_are_sent_in_the_reads_form_and_a_chosen_value_stays_on_the_bar(tmp_path):
    out = node(tmp_path, r"""
import { auditView, queryOf } from "@JS@/app/models/audit.js";
const ready = { state: "ready", command: null, message: null };
const view = auditView({ project: "p", filters: { chain: "request:9", level: "N4", day: "2026-11-28" }, service: ready,
  read: { loaded: true, value: { messages: [], next_before: null }, error: null }, now: new Date(2026, 10, 30) });
console.log(JSON.stringify({ a: queryOf({ agent: "ada", chain: "chain:2", kind: "question" }), b: queryOf({ chain: "request:9", day: "2026-11-28" }),
  c: queryOf({ chain: "chain:x" }), d: queryOf(null), options: view.options, state: view.state }));
""")
    assert out["a"] == {"agent": "ada", "kind": "question", "chain": 2}
    assert out["b"] == {"day": "2026-11-28", "request": 9} and out["c"] == {} and out["d"] == {}
    assert out["state"] == "empty"
    assert out["options"]["chain"] == [{"value": "request:9", "label": "Request 9", "group": "request"}]
    assert out["options"]["level"] == [{"value": "N4", "label": "N4"}] and out["options"]["day"] == [{"value": "2026-11-28", "label": "Sat 28 Nov"}]


@needs_node
def test_a_record_the_service_lacks_says_not_available_and_older_pages_follow_the_cursor(tmp_path):
    out = node(tmp_path, WORLD + r"""
import { auditView } from "@JS@/app/models/audit.js";
const ready = { state: "ready", command: null, message: null };
const failed = (status, message) => auditView({ project: "p", filters: null, service: ready, read: { loaded: true, value: null, error: { status, word: "not_found", message } } });
const record = await fromWorld("agent-messages");
const first = { messages: record.messages.slice(0, 3), next_before: record.messages[2].id };
const second = { messages: record.messages.slice(3), next_before: null };
const one = auditView({ project: "p", filters: null, service: ready, read: { loaded: true, value: first, error: null } });
const two = auditView({ project: "p", filters: null, service: ready, read: { loaded: true, value: first, error: null }, older: [{ loaded: true, value: second, error: null }] });
const waiting = auditView({ project: "p", filters: null, service: ready, read: { loaded: true, value: first, error: null }, older: [{ loaded: false, value: undefined, error: null }] });
console.log(JSON.stringify({ route: failed(404, "no such route, project or file"), bare: failed(404, "not_found"), other: failed(500, "boom"),
  one: [one.older, one.before, one.days.flatMap((d) => d.messages).length], two: [two.older, two.before, two.days.flatMap((d) => d.messages).length],
  waiting: [waiting.older, waiting.before], total: record.messages.length }));
""")
    assert out["route"]["state"] == "error" and out["route"]["notice"] == {"kind": "newer", "text": NOT_AVAILABLE, "retry": False}
    assert out["bare"]["notice"] == {"kind": "newer", "text": NOT_AVAILABLE, "retry": False}
    assert out["other"]["state"] == "error" and out["other"]["notice"] == {"kind": "failed", "text": "This could not be read.", "retry": True}, "any other failure"
    assert out["one"][0] is True and out["one"][2] == 3
    assert out["two"] == [False, None, out["total"]], "the older page's rows follow, and its cursor (none) is the next"
    assert out["waiting"][0] is True, "an older page still read keeps the cursor of the last page that answered"


@needs_node
def test_the_mount_is_a_base_that_draws_the_record_the_delegations_and_the_filters_of_the_route(tmp_path):
    out = node(tmp_path, mount_prelude() + r"""
import { mount } from "@JS@/app/mount/audit.js";
const at = `#/p/${PID}/audit?agent=""" + CLARA + r"""&kind=question`;
const m = mount(context(at));
m.update(context(at));
await settle();
m.update(context(at));
const el = m.el;
const triggers = el.querySelectorAll(".wb-blk-au-trig").map((b) => b.attrs["aria-label"]);
const seen = { cls: el.attrs.class, full: Boolean(el.querySelector(".wb-scr-10-full")), top: el.querySelector(".wb-scr-top") ? el.querySelector(".wb-scr-top").textContent : "",
  failed: el.querySelectorAll(".wb-blk-tfail").length, rows: el.querySelectorAll(".wb-blk-au-item").map((r) => r.textContent),
  commands: el.querySelectorAll(".wb-blk-au-command-code").map((c) => c.textContent), triggers, frame: Boolean(m.frame) };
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
console.log(JSON.stringify({ seen, chose, escaped, afterEscape, registered, writes: calls.filter((c) => !["agents", "agentMessages", "delegations"].includes(c[0])), released,
  expected: await fromWorld("agent-messages", { agent: """ + json.dumps(CLARA) + r""", kind: "question" }), dels: await fromWorld("delegations") }));
""")
    seen = out["seen"]
    assert "wb-scr-10-desk" in seen["cls"] and seen["full"] and seen["frame"], "the full view under the top bar, in a frame of its own (D-2)"
    assert PROJECTS["projects"][0]["name"] in seen["top"], "the top bar names the project"
    assert seen["failed"] == 0
    expected = out["expected"]["messages"]
    assert expected and len(seen["rows"]) == len(expected), "the record read with the route's filters"
    assert all(m["text"] in row for m, row in zip(sorted(expected, key=lambda m: -m["id"]), seen["rows"]))
    assert seen["commands"] == [d["remove_command"]["command"] for d in out["dels"]["delegations"] if d["in_force"]]
    assert f"Agent: {shown(CLARA)}" in seen["triggers"] and "Kind: question" in seen["triggers"], "the route's filters stand on the bar"
    assert out["chose"] == [["replace", f"#/p/{PID}/audit?agent={CLARA}&kind=request"]], "a choice replaces the route with the one that holds it"
    assert out["escaped"] is True and out["afterEscape"] == [["close"]], "Escape in the view closes the screen once"
    assert out["registered"] == [[PID, "agents", PID], [PID, "agent-messages", PID, {"agent": CLARA, "kind": "question"}], [PID, "delegations", PID]]
    assert out["writes"] == [], "reads only; nothing is sent"
    assert sorted(out["released"]) == sorted([[PID, "agents"], [PID, "agent-messages"], [PID, "delegations"]])


@needs_node
def test_show_older_reads_the_next_page_with_the_cursor_and_a_new_filter_starts_again(tmp_path):
    out = node(tmp_path, mount_prelude() + r"""
import { mount } from "@JS@/app/mount/audit.js";
const all = await fromWorld("agent-messages");
known.agentMessages = async (p, query = {}) => {
  calls.push(["agentMessages", p, query]);
  if (query.before === undefined) return { messages: all.messages.slice(0, 2), next_before: all.messages[1].id };
  return { messages: all.messages.filter((m) => m.id < query.before), next_before: null };
};
const at = `#/p/${PID}/audit`;
const m = mount(context(at));
m.update(context(at));
await settle();
m.update(context(at));
const before = m.el.querySelectorAll(".wb-blk-au-item").length;
m.el.querySelector(".wb-blk-au-older").click();
await settle();
m.update(context(at));
const after = m.el.querySelectorAll(".wb-blk-au-item").length;
const button = Boolean(m.el.querySelector(".wb-blk-au-older"));
const pages = calls.filter((c) => c[0] === "agentMessages").map((c) => c[2]);
const other = `#/p/${PID}/audit?kind=question`;
m.update(context(other));
const reset = registered.filter((r) => r[1] === "agent-messages").length;
console.log(JSON.stringify({ before, after, button, pages, total: all.messages.length, reset, last: registered[registered.length - 1] }));
""")
    assert out["before"] == 2 and out["after"] == out["total"] and out["button"] is False
    assert out["pages"][0] == {} and out["pages"][1]["before"] is not None and len(out["pages"]) == 2, "one read per page, each once"
    assert out["last"] == [PID, "agent-messages", PID, {"kind": "question"}], "a new filter reads the newest page again, with no cursor"


@needs_node
def test_a_record_the_service_lacks_draws_the_not_available_sentence_and_loading_and_the_phone_sheet(tmp_path):
    out = node(tmp_path, mount_prelude(agentMessages=[404, "not_found", "no such route, project or file"], delegations=[404, "not_found", "no such route, project or file"]) + r"""
import { mount } from "@JS@/app/mount/audit.js";
const at = `#/p/${PID}/audit`;
const loading = { state: "loading", command: null, message: null };
const d = mount(context(at, { service: loading }));
d.update(context(at, { service: loading }));
const busy = d.el.querySelector(".wb-blk-au-view").attrs["aria-busy"];
const p = mount(context(at, { layout: "phone" }));
p.update(context(at, { layout: "phone" }));
await settle();
p.update(context(at, { layout: "phone" }));
const sheet = p.frame.shell.sheet.content();
console.log(JSON.stringify({ busy, phone: p.el.attrs.class, name: sheet.name, note: sheet.el.querySelector(".wb-blk-note-text").textContent,
  shown: sheet.el.querySelectorAll(".wb-blk-tfail button").filter((b) => !b.hidden).length }));
""")
    assert out["busy"] == "true", "loading while the project list is read"
    assert "wb-scr-10-phone" in out["phone"] and out["name"] == "Messages between agents" and out["note"] == NOT_AVAILABLE and out["shown"] == 0


@needs_node
def test_the_shell_draws_the_audit_route_as_its_own_base(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/audit") + r"""
// every client function the shell's prelude does not answer is a route this older service lacks: a 404 with the service's default sentence
const real = await import("@JS@/api.js");
for (const name of Object.keys(real)) if (name !== "threadsOpen" && !(name in api)) api[name] = async () => { throw new ApiError(404, "not_found", "no such route, project or file"); };
app.start();
await settle();
const s = app.state();
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, desk: Boolean(one(".wb-scr-10-desk")), note: one(".wb-blk-tfail .wb-blk-note-text").textContent }));
""")
    assert out == {"base": "audit", "overlay": None, "desk": True, "note": NOT_AVAILABLE}
