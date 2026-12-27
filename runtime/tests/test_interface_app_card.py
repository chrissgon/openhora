"""Tests of the decision card of the new page (package C-2 of the new interface): its model, `interface/js/app/models/card.js`, and its mount,
`interface/js/app/mount/card.js` (SCREEN-5 at `#/p/<id>/card/<decision>`, FLOW-4, FLOW-5).

The model is checked against the real operations' answers (`interface/js/mocks/fixtures/pending-<kind>.json`, written by `scripts/demo_fixtures.py`): the
names, ids, hashes and texts a case checks are read from the fixture files, never typed (the plan's section 6, rule 3b). The mount runs under Node in
the real shell (`js/app/main.js`) over the kit's fake document, with a fake client that answers from the same fixtures and records every call: each
handler calls the operation the plan's section 4 row 5 names, and nothing else. The exact-content guards of the approval are in
`test_interface_app_approvals_card.py`.

The prelude this file builds (`app_prelude`) is shared by the inbox's, the day's and the approval guards' tests.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_card.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
KINDS = ("plan", "effect", "acceptance", "question", "review")


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
ENTRY = PROJECTS["projects"][0]
PID = ENTRY["id"]
PENDING = fixture("pending")
ITEMS = {kind: fixture(f"pending-{kind}") for kind in KINDS}
PLAN_HASH = ITEMS["plan"]["payload"]["plan_sha256"]
EFFECT_HASH = ITEMS["effect"]["payload_sha256"]


def other_id(pid: str) -> str:
    """A second project's id, made from the fixture's (a 12-hex id that differs in its last character)."""
    return pid[:-1] + ("1" if pid[-1] != "1" else "2")


def items_of(*kinds: str, project: str = PID) -> dict:
    return {project: {str(ITEMS[k]["id"]): copy.deepcopy(ITEMS[k]) for k in kinds}}


def app_prelude(start: str, *, projects: dict | None = None, pending: dict | None = None, items: dict | None = None,
                failing: dict | None = None, job: dict | None = None, host: str = "127.0.0.1:8765", local: dict | None = None) -> str:
    """The real shell over a fake window, document and client. `pending` maps a project to its `GET …/pending` answer, `items` a project and a
    decision id to its `GET …/pending/{id}` answer; `failing` maps a client function to [status, word, message, next]; `job` is the state and result
    every followed job ends with; `local` the answers of a delivery's two local reads (`videoCredits`, `videoRenderScan`). A write resolves its
    decision in the fake service and leaves the project's pending list, as the service does."""
    answers = {name: fixture(name) for name in ("versions", "status", "agents", "costs", "flows")}
    answers["projects"] = projects or PROJECTS
    return r"""
import "@FAKE@";
import { createApp } from "@JS@/app/main.js";
import * as routes from "@JS@/app/routes.js";
const ANSWERS = """ + json.dumps(answers) + r""";
const PENDING = """ + json.dumps(pending if pending is not None else {PID: PENDING}) + r""";
const ITEMS = """ + json.dumps(items if items is not None else items_of(*KINDS)) + r""";
const FAILING = """ + json.dumps(failing or {}) + r""";
const JOB = """ + json.dumps(job or {"state": "done", "result": {"ok": True}}) + r""";
const START = """ + json.dumps(start) + r""";
const LOCAL = """ + json.dumps(local or {}) + r""";
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
let auth = null;
let writeHook = null;
let jobs = 0;
const clone = (v) => structuredClone(v);
const refuse = (name) => { const f = FAILING[name]; if (!f) return; const e = new ApiError(...f); if (e.status === 401 && auth) auth(); throw e; };
const RESOLUTION = { approve: "approved", reject: "rejected", answer: "answered", release: "released" };
const api = { onAuthFailure(fn) { auth = fn; }, onWrite(fn) { writeHook = fn; }, tokenFile: async () => ({ token_file: null, commands: {} }) };
for (const name of ["projects", "versions", "status", "agents", "costs", "flows"]) {
  api[name] = async (...args) => { calls.push([name, ...args]); refuse(name); return clone(ANSWERS[name]); };
}
api.pending = async (p) => { calls.push(["pending", p]); refuse("pending"); return clone(PENDING[p] || { pending: [] }); };
api.pendingItem = async (p, id) => {
  calls.push(["pendingItem", p, id]);
  refuse("pendingItem");
  const found = ITEMS[p] && ITEMS[p][String(id)];
  if (!found) throw new ApiError(404, "not_found", "no such route, project or file");
  return clone(found);
};
const write = (name, { decision = true, job = false } = {}) => async (p, id, ...rest) => {
  calls.push([name, p, id, ...rest]);
  try { refuse(name); } finally { if (FAILING[name] && writeHook) writeHook({ method: "POST" }); }
  if (decision && RESOLUTION[name] && ITEMS[p] && ITEMS[p][String(id)]) Object.assign(ITEMS[p][String(id)], { status: "resolved", resolution: RESOLUTION[name] });
  if (decision && PENDING[p]) PENDING[p].pending = PENDING[p].pending.filter((row) => row.id !== id);
  if (writeHook) writeHook({ method: "POST" });
  if (job) { jobs += 1; return { job: jobs, op: name, project: p, state: "running", result: null, error: null }; }
  return { ok: true };
};
api.approve = write("approve", { job: true });
api.reject = write("reject");
api.answer = write("answer");
api.release = write("release", { job: true });
api.route = write("route", { decision: false, job: true });
api.cancel = write("cancel", { decision: false });
api.handOver = write("handOver", { decision: false });
api.verdict = write("verdict", { decision: false });
api.pollJob = async (id) => { calls.push(["pollJob", id]); return { job: id, ...clone(JOB) }; };
api.videoCredits = async (p, id) => { calls.push(["videoCredits", p, id]); refuse("videoCredits"); return clone(LOCAL.videoCredits || { credits: [], provided: [], web: [], sounds: [] }); };
api.videoRenderScan = async (p, id) => { calls.push(["videoRenderScan", p, id]); refuse("videoRenderScan"); return clone(LOCAL.videoRenderScan || { status: "none", rows: [] }); };
const listeners = {};
const fire = (type, event) => (listeners[type] || []).slice().forEach((fn) => fn(event || {}));
const media = { matches: false, fns: [], addEventListener(type, fn) { this.fns.push(fn); }, removeEventListener() {} };
const entries = [START];
let index = 0;
const later = (fn) => Promise.resolve().then(fn);
const win = {
  location: {
    get hash() { return entries[index]; },
    set hash(v) { entries.splice(index + 1); entries.push(v); index += 1; later(() => fire("hashchange")); },
    host: """ + json.dumps(host) + r""",
    replace(v) { entries[index] = v; later(() => fire("hashchange")); },
  },
  history: { back() { if (index > 0) { index -= 1; later(() => { fire("popstate"); fire("hashchange"); }); } } },
  matchMedia: () => media,
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); }, removeEventListener() {},
  setTimeout: () => 0, clearTimeout() {},
};
const doc = { hidden: false, activeElement: null, addEventListener() {}, removeEventListener() {} };
const token = { getToken: () => "t".repeat(40), clearToken() {} };
const root = document.createElement("div");
const app = createApp({ root, window: win, document: doc, api, token });
const settle = async () => { for (let i = 0; i < 30; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (sel, node = root) => Array.from(node.querySelectorAll(sel));
const one = (sel, node = root) => node.querySelector(sel);
const card = () => one(".wb-blk-dcd");
const word = (w, node = root) => one(`[data-word="${w}"]`, node);
const writes = () => calls.filter((c) => ["approve", "reject", "answer", "release", "route", "cancel", "handOver", "verdict"].includes(c[0]));
const reads = (name) => calls.filter((c) => c[0] === name).length;
const type = (node, value) => { node.value = value; (node.listeners.input || []).forEach((fn) => fn({ target: node })); };
"""


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body)


# --- the model, against the fixtures ---------------------------------------------------------------------------------------------------------------


MODEL = r"""
import "@FAKE@";
import * as m from "@JS@/app/models/card.js";
const ITEMS = """ + json.dumps(ITEMS) + r""";
const now = new Date(Date.parse(ITEMS.plan.created_at) + 3 * 3600 * 1000);
const options = { projectName: "P", now };
"""


@needs_node
def test_the_model_of_each_kind_is_the_services_answer_with_the_hash_of_its_own_field(tmp_path):
    out = node(tmp_path, MODEL + r"""
const models = Object.fromEntries(Object.entries(ITEMS).map(([k, v]) => [k, m.cardOf(v, options)]));
console.log(JSON.stringify({ models, hashes: Object.fromEntries(Object.entries(ITEMS).map(([k, v]) => [k, m.hashOf(v)])) }))
""")
    models, plan = out["models"], ITEMS["plan"]
    assert out["hashes"] == {"plan": PLAN_HASH, "effect": EFFECT_HASH, "acceptance": "", "question": "", "review": ""}, \
        "a plan's hash is payload.plan_sha256, an effect's payload_sha256, every other kind carries none"
    for kind in KINDS:
        got, item = models[kind], ITEMS[kind]
        assert got["id"] == item["id"] and got["kind"] == item["kind"] and got["title"] == item["title"] and got["actions"] == item["actions"]
        assert got["projectName"] == "P" and got["age"] == "3 h" and got["withheld"] == [] and "resolved" not in got
    assert [r["skill"] for r in models["plan"]["plan"]["rows"]] == [t["skill"] for t in plan["payload"]["tasks"]]
    assert [r["agent"]["key"] for r in models["plan"]["plan"]["rows"]] == [t["agent"] for t in plan["payload"]["tasks"]]
    assert models["plan"]["plan"]["limits"].endswith(f"Language: {plan['payload']['project_language']}"), "the plan's language line ends the limits line"
    assert models["plan"]["plan"]["text"] == plan["body"] and models["plan"]["plan"]["waits"] == []
    assert models["effect"]["effect"] == {"variant": "publish", "text": ITEMS["effect"]["body"]}, "an effect's exact content is its body, whole"
    review = models["review"]["review"]
    assert review["returned"] == [p["path"] for p in ITEMS["review"]["payload"]["returned"]] and review["kept"] == [p["path"] for p in ITEMS["review"]["payload"]["kept"]]
    assert review["taskId"] == ITEMS["review"]["task_id"] and review["ending"] == ITEMS["review"]["payload"]["ending"] and review["maxBytes"] == 25 * 1024 * 1024
    assert models["question"]["text"] == ITEMS["question"]["body"] and models["question"]["agent"]["key"] == ITEMS["question"]["agent"]
    assert models["acceptance"]["agent"] == {"key": "planning", "name": "Reception", "state": "idle"}, "a decision with no agent is the reception's"


@needs_node
def test_a_pt_br_plan_draws_its_language_line_at_the_end_of_the_limits_line(tmp_path):
    out = node(tmp_path, MODEL + r"""
const plan = structuredClone(ITEMS.plan);
plan.payload.project_language = "pt-BR";
const whole = m.cardOf(plan, options).plan.limits;
const mixed = structuredClone(plan);
mixed.payload.tasks[1].language = "en";
const split = m.cardOf(mixed, options).plan.limits;
const older = structuredClone(plan);
delete older.payload.project_language;
console.log(JSON.stringify({ whole, split, older: m.cardOf(older, options).plan.limits }));
""")
    assert out["whole"].endswith("Language: pt-BR"), "a pt-BR plan's card names its language in the limits line (section 4 row 5, R3-10)"
    assert out["split"].endswith("Language: pt-BR for task 1; en (requested) for task 2")
    assert "Language" not in out["older"], "a plan that predates the field draws no language line"


@needs_node
def test_a_plan_or_an_effect_without_its_hash_draws_no_approve_word_and_an_acceptance_keeps_its_own(tmp_path):
    out = node(tmp_path, MODEL + r"""
const plan = structuredClone(ITEMS.plan); plan.payload.plan_sha256 = "";
const absent = structuredClone(ITEMS.plan); delete absent.payload.plan_sha256;
const other = structuredClone(ITEMS.plan); other.payload_sha256 = "a".repeat(64); other.payload.plan_sha256 = null;
const effect = structuredClone(ITEMS.effect); effect.payload_sha256 = null;
const short = structuredClone(ITEMS.effect); short.payload_sha256 = "abc";
console.log(JSON.stringify({
  plan: m.cardOf(plan, options).actions, absent: m.cardOf(absent, options).actions, other: [m.cardOf(other, options).actions, m.hashOf(other)],
  effect: m.cardOf(effect, options).actions, short: m.cardOf(short, options).actions, acceptance: m.cardOf(ITEMS.acceptance, options).actions,
}));
""")
    assert out["plan"] == ["rejected"] and out["absent"] == ["rejected"] and out["effect"] == ["rejected"] and out["short"] == ["rejected"]
    assert out["other"] == [["rejected"], ""], "a plan never takes an effect's field for its hash"
    assert out["acceptance"] == ITEMS["acceptance"]["actions"]


@needs_node
def test_the_policy_withholds_words_a_resolved_decision_draws_its_line_and_an_unrecognised_route_its_choice(tmp_path):
    out = node(tmp_path, MODEL + r"""
const can = (op, kind) => !(op === "approve" && kind === "plan");
const withheld = m.cardOf(ITEMS.plan, { ...options, can }).withheld;
const effectAsk = m.askOf({ ...ITEMS.effect, effect_word: "create" }, "approved");
const done = m.cardOf({ ...ITEMS.question, status: "resolved", resolution: "answered" }, { ...options, left: 2 });
const route = structuredClone(ITEMS.question); route.payload.actions = ["choose-flow", "cancel"];
const closed = m.cardOf(route, { ...options, flows: null, choosing: true }).route;
const open = m.cardOf(route, { ...options, flows: ["demo"], choosing: true }).route;
const routed = m.cardOf({ ...route, status: "resolved", resolution: "answered" }, { ...options, done: "route" }).resolved;
console.log(JSON.stringify({ withheld, effectAsk, done: [done.actions, done.resolved], closed, open, routed, routeActions: m.cardOf(route, options).actions }));
""")
    assert out["withheld"] == ["approved"] and out["effectAsk"] == ["approve", "effect:create"], "an effect's approval is covered by its word (POL-1)"
    assert out["done"] == [[], {"outcome": "answered", "left": 2}], "a resolved decision offers no word (Reopen waits for G-26)"
    assert out["closed"]["choosing"] is False and out["open"] == {"reply": ITEMS["question"]["body"], "choosing": True, "flows": ["demo"]}
    assert out["routed"]["outcome"] == "routed" and out["routeActions"] == []


@needs_node
def test_each_word_asks_one_request_and_a_failure_says_the_services_sentence(tmp_path):
    out = node(tmp_path, MODEL + r"""
const P = { hash: m.hashOf(ITEMS.plan) };
const route = structuredClone(ITEMS.question); route.payload.actions = ["choose-flow", "cancel"];
console.log(JSON.stringify({
  plan: m.requestOf(ITEMS.plan, "approved", { ...P, goAhead: ["profile"] }),
  planPlain: m.requestOf(ITEMS.plan, "approved", P),
  reject: m.requestOf(ITEMS.plan, "rejected", { ...P, note: "too wide" }),
  rejectAcceptance: m.requestOf(ITEMS.acceptance, "rejected", { hash: "", note: "x" }),
  accept: m.requestOf(ITEMS.acceptance, "accepted", { hash: "" }),
  answer: m.requestOf(ITEMS.question, "answered", { hash: "", answer: "Brazil" }),
  empty: m.requestOf(ITEMS.question, "answered", { hash: "", answer: "  " }),
  comment: m.requestOf(ITEMS.review, "answered", { hash: "", comment: "shorter" }),
  release: m.requestOf(ITEMS.review, "released", { hash: "" }),
  route: m.requestOf(route, "route", { hash: "", flow: "demo" }),
  cancel: m.requestOf(route, "cancel-request", { hash: "" }),
  unknown: m.requestOf(ITEMS.plan, "released", P),
  withheld: m.requestOf(ITEMS.question, "answered", { hash: "", answer: "a" }, (op) => op !== "answer"),
  failures: [m.failureOf({ name: "ApiError", status: 412, word: "not_configured", message: "m", next: "openhora accept-config" }, "approved"),
    m.failureOf({ status: 409, word: "busy" }), m.failureOf({ status: 409, word: "refused", message: "the decision is resolved" }), m.failureOf({ status: 0 })],
  job: [m.jobFailureOf({ state: "failed", error: { message: "the run failed" } }, "approved"), m.jobFailureOf({ state: "done", result: { routed: false, failure: { reason: "no flow" } } }, "route")],
}));
""")
    assert out["plan"] == {"request": {"call": "approve", "sha256": PLAN_HASH, "goAhead": ["profile"]}}
    assert out["planPlain"] == {"request": {"call": "approve", "sha256": PLAN_HASH}}
    assert out["reject"] == {"request": {"call": "reject", "note": "too wide"}} and out["rejectAcceptance"] == {"request": {"call": "reject"}}
    assert out["accept"] == {"request": {"call": "approve"}}, "an acceptance's approval carries no sha256"
    assert out["answer"] == {"request": {"call": "answer", "text": "Brazil"}} and out["empty"] is None
    assert out["comment"] == {"request": {"call": "answer", "text": "shorter"}} and out["release"] == {"request": {"call": "release"}}
    assert out["route"] == {"request": {"call": "route", "task": ITEMS["question"]["task_id"], "flow": "demo"}}
    assert out["cancel"] == {"request": {"call": "cancel", "task": ITEMS["question"]["task_id"]}} and out["unknown"] is None
    assert out["withheld"] == {"refusal": "The project's settings do not allow this on the page: answer."}
    f412, busy, refused, lost = out["failures"]
    assert f412["command"] == "openhora accept-config" and f412["word"] == "approved" and "wait to be accepted" in f412["text"]
    assert busy["text"].startswith("A model run is already going") and refused["text"] == "the decision is resolved" and "could not be reached" in lost["text"]
    assert out["job"][0] == {"text": "the run failed", "word": "approved"} and out["job"][1]["text"] == "The router could not run: no flow."


# --- the mount, in the shell -----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_card_route_draws_the_decision_in_the_drawer_and_reject_sends_reject_with_the_note(tmp_path):
    plan = ITEMS["plan"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{plan['id']}") + r"""
app.start();
await settle();
const exact = all(".wb-blk-dcd-exact").map((n) => n.textContent).join("");
const drawn = { overlay: app.state().overlay, hash: card().attrs["data-hash"], label: card().attrs["aria-label"], text: card().textContent.split(exact).join(""),
  exact, words: all("[data-word]", card()).map((b) => b.attrs["data-word"]) };
type(one(".wb-blk-dcd input"), "too wide");
word("rejected").click();
await settle();
console.log(JSON.stringify({ drawn, writes: writes(), resolved: Boolean(one(".wb-blk-dcd-resolved")), chip: one(".wb-blk-dcd-chip") ? one(".wb-blk-dcd-chip").textContent : "" }));
""")
    assert out["drawn"]["overlay"] == "card" and out["drawn"]["hash"] == PLAN_HASH and PLAN_HASH not in out["drawn"]["text"], \
        "the hash is bound to the card in its markup and never shown by the card (the service's own plan text, drawn whole, is the one place it stands)"
    assert out["drawn"]["exact"] == plan["body"], "Plan as text is the stored text, whole"
    assert out["drawn"]["label"] == f"Plan from Reception, {ENTRY['name']}" and set(out["drawn"]["words"]) == set(plan["actions"])
    assert out["writes"] == [["reject", PID, plan["id"], "too wide"]], "Reject sends reject with the note, and nothing else"
    assert out["resolved"] and out["chip"] == "Plan rejected", "the card is read again and draws its resolved line"


@needs_node
def test_a_question_sends_its_answer_a_review_its_release_and_its_verdict(tmp_path):
    q, r = ITEMS["question"], ITEMS["review"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{q['id']}") + r"""
app.start();
await settle();
word("answered").click();
await settle();
const none = writes().length;
type(one(".wb-blk-dcd textarea"), "Brazil");
word("answered").click();
await settle();
app.go(routes.cardHash(START.slice(4, 16), """ + str(r["id"]) + r"""));
await settle();
const verdict = one('[data-verdict="worked"]');
verdict.click();
await settle();
word("released").click();
await settle();
console.log(JSON.stringify({ none, writes: writes(), polled: reads("pollJob") }));
""")
    assert out["none"] == 0, "an empty answer sends nothing"
    assert out["writes"] == [["answer", PID, q["id"], "Brazil"], ["verdict", PID, r["run_id"], "worked"], ["release", PID, r["id"]]]
    assert out["polled"] == 1, "the release is a job, followed to its end"


@needs_node
def test_an_acceptance_approves_with_no_hash_and_a_412_draws_the_accept_command(tmp_path):
    a = ITEMS["acceptance"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{a['id']}", failing={
        "approve": [412, "not_configured", "the configuration is not accepted", "openhora accept-config --sha256 0"]}) + r"""
app.start();
await settle();
word("accepted").click();
await settle();
console.log(JSON.stringify({ writes: writes(), note: one(".wb-blk-dcd .wb-blk-note") ? one(".wb-blk-dcd .wb-blk-note").textContent : "",
  command: one(".wb-blk-dcd-command-code") ? one(".wb-blk-dcd-command-code").textContent : "", enabled: !word("accepted").disabled }));
""")
    assert out["writes"] == [["approve", PID, a["id"]]], "an acceptance's approval sends no sha256"
    assert "wait to be accepted" in out["note"] and out["command"] == "openhora accept-config --sha256 0" and out["enabled"], \
        "the 412 is said above the buttons with the accept command to copy, and the buttons stay enabled"


@needs_node
def test_close_goes_back_to_the_building_and_next_opens_the_oldest_other_decision_of_the_project(tmp_path):
    first, rows = ITEMS["plan"], PENDING["pending"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{first['id']}") + r"""
app.start();
await settle();
word("rejected").click();
await settle();
const next = one('.wb-blk-dcd-resolved') ? all("[data-word=next]")[0].textContent : "";
all("[data-word=next]")[0].click();
await settle();
const moved = win.location.hash;
one('.wb-blk-dcd button[aria-label="Close"]').click();
await settle();
console.log(JSON.stringify({ next, moved, closed: win.location.hash, overlay: app.state().overlay }));
""")
    others = sorted((r for r in rows if r["id"] != first["id"]), key=lambda r: (r["created_at"], r["id"]))
    assert out["next"] == f"Next decision ({len(others)} left)"
    assert out["moved"] == f"#/p/{PID}/card/{others[0]['id']}", "Next opens the oldest other open decision of the same project in place"
    assert out["closed"] == f"#/p/{PID}" and out["overlay"] is None, "Close goes back to the building"


@needs_node
def test_an_unrecognised_route_reads_the_flows_once_and_routes_with_the_one_chosen(tmp_path):
    q = copy.deepcopy(ITEMS["question"])
    q["payload"]["actions"] = ["choose-flow", "cancel"]
    flows = [f["flow"] for f in fixture("flows")["flows"] if not f.get("error")]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{q['id']}", items={PID: {str(q["id"]): q}}) + r"""
app.start();
await settle();
const before = reads("flows");
word("choose-flow").click();
await settle();
const options = all(".wb-blk-dcd select option").map((o) => o.attrs.value);
word("route").click();
await settle();
console.log(JSON.stringify({ before, after: reads("flows"), options, writes: writes() }));
""")
    assert out["before"] == 0 and out["after"] >= 1, "the flows are read when the person chooses to route, not before"
    assert out["options"] == flows and out["writes"] == [["route", PID, q["task_id"], {"flow": flows[0]}]]


@needs_node
def test_a_route_the_service_then_holds_as_decided_says_request_routed(tmp_path):
    q = copy.deepcopy(ITEMS["question"])
    q["payload"]["actions"] = ["choose-flow", "cancel"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{q['id']}", items={PID: {str(q["id"]): q}}) + r"""
const route = api.route;
api.route = async (...args) => { Object.assign(ITEMS[args[0]][""" + f'"{q["id"]}"' + r"""], { status: "resolved", resolution: "answered" }); return route(...args); };
app.start();
await settle();
word("choose-flow").click();
await settle();
word("route").click();
await settle();
console.log(JSON.stringify({ chip: one(".wb-blk-dcd-chip").textContent }));
""")
    assert out == {"chip": "Request routed"}


@needs_node
def test_a_decision_the_service_does_not_hold_says_so_and_a_link_has_no_opener(tmp_path):
    missing = max(int(k) for k in items_of(*KINDS)[PID]) + 1
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{missing}") + r"""
const held = api.pendingItem;
api.pendingItem = async (p, id) => { if (id === """ + str(missing) + r""") throw new ApiError(404, "not_found", "no such decision"); return held(p, id); };
app.start();
await settle();
const gone = { hash: win.location.hash, card: Boolean(card()), text: one(".wb-scr-overlay").textContent };
app.go(routes.cardHash(START.slice(4, 16), """ + str(ITEMS["effect"]["id"]) + r"""));
await settle();
console.log(JSON.stringify({ gone, back: all(".wb-blk-dcd-back").length, exact: one(".wb-blk-dcd-exact").textContent }));
""")
    assert out["gone"]["hash"] == f"#/p/{PID}/card/{missing}" and not out["gone"]["card"], "a 404 is a decision that is not there: the address stays"
    assert f"There is no decision #{missing} in this project." in out["gone"]["text"]
    assert out["back"] == 0, "a card opened from a link has no opener: Close only"
    assert out["exact"] == ITEMS["effect"]["body"], "an effect's exact content is drawn whole as a named tab stop"


@needs_node
def test_a_delivery_on_the_local_network_draws_no_approval(tmp_path):
    e = copy.deepcopy(ITEMS["effect"])
    e["effect_word"] = "deliver"
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{e['id']}", items={PID: {str(e["id"]): e}}, host="192.168.1.20:8765") + r"""
app.start();
await settle();
console.log(JSON.stringify({ words: all("[data-word]", card()).map((b) => b.attrs["data-word"]), text: card().textContent }));
""")
    assert out["words"] == ["rejected"] and "never from another device" in out["text"]


# --- a delivery's lines on this computer's own page, the bodies as Markdown, Escape over a typed field (review SEC-2, DEL-1, DEL-2, B2) ------------------

CREDITS = {"credits": ['"A shop" by ZQXAUTHORMARKER, CC BY 4.0'], "provided": ["Media provided by shelf (https://shelf.example/terms)"],
           "web": [{"page": "https://pages.example/g/1"}], "sounds": ["Music: calm-loop, own, licence: ZQXLICENCEMARKER, sha256 aaaaaaaaaaaa"],
           "sounds_sha256": "e" * 64}
SCAN = {"status": "checked", "rows": ['Text read by the computer, not checked: "<b>ZQXSCANMARKER</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"]}
MARKERS = ("ZQXAUTHORMARKER", "ZQXLICENCEMARKER", "ZQXSCANMARKER", "kiosk.example")


def delivery(**effect) -> dict:
    """The fixture's effect as a delivery whose document holds `effect` (pictures that need a credit, sounds, a scan)."""
    item = copy.deepcopy(ITEMS["effect"])
    item["effect_word"] = "deliver"
    item["payload"]["effect"] = effect
    return item


DELIVERY_RUN = r"""
app.start();
await settle();
const lists = all("ul.wb-blk-dcd-rows", card()).map((u) => all("li", u).map((n) => n.textContent));
const text = card().textContent;
const local = calls.filter((c) => c[0] === "videoCredits" || c[0] === "videoRenderScan");
const exact = one(".wb-blk-dcd-exact").textContent;
const approve = word("approved");
if (approve) approve.click();
await settle();
console.log(JSON.stringify({ lists, text, local, exact, bold: all("b", card()).length, writes: writes() }));
"""


def run_delivery(tmp_path, item: dict, **options) -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    return node(tmp_path, app_prelude(f"#/p/{PID}/card/{item['id']}", items={PID: {str(item["id"]): item}}, local={"videoCredits": CREDITS, "videoRenderScan": SCAN},
                                      **options) + DELIVERY_RUN)


@needs_node
def test_a_delivery_on_this_computers_page_reads_and_draws_its_credits_sounds_and_scan_rows_as_text(tmp_path):
    item = delivery(assets=1, audio=1, scan="checked")
    out = run_delivery(tmp_path, item)
    task = item["task_id"]
    assert out["local"] == [["videoCredits", PID, task], ["videoRenderScan", PID, task]], "each local read once, for the delivery's task"
    assert out["lists"] == [["Media provided by shelf (https://shelf.example/terms)", '"A shop" by ZQXAUTHORMARKER, CC BY 4.0', "Source page: https://pages.example/g/1"],
                            ["Music: calm-loop, own, licence: ZQXLICENCEMARKER, sha256 aaaaaaaaaaaa"],
                            ['Text read by the computer, not checked: "<b>ZQXSCANMARKER</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"]]
    assert "sha256 of these rows: " + "e" * 64 in out["text"] and out["bold"] == 0, "text, never markup"
    assert out["exact"] == item["body"] and not any(m in out["exact"] for m in MARKERS), "the delivery document is drawn whole, and holds none of the lines"
    assert out["writes"] == [["approve", PID, item["id"], EFFECT_HASH]], "the approval still sends the hash of the document drawn, and nothing else"


@needs_node
def test_a_delivery_reads_nothing_over_the_local_network_nothing_it_does_not_hold_and_nothing_the_policy_withholds(tmp_path):
    away = run_delivery(tmp_path / "away", delivery(assets=1, audio=1, scan="checked"), host="192.168.1.20:8765")
    assert away["local"] == [] and away["lists"] == [] and not any(m in away["text"] for m in MARKERS), "no read over the local network"
    none = run_delivery(tmp_path / "none", delivery())
    assert none["local"] == [] and none["lists"] == [], "no read for a delivery with no picture, no sound and no scan"
    sounds = run_delivery(tmp_path / "sounds", delivery(audio=2))
    assert [c[0] for c in sounds["local"]] == ["videoCredits"] and sounds["lists"] == [["Music: calm-loop, own, licence: ZQXLICENCEMARKER, sha256 aaaaaaaaaaaa"]], \
        "a delivery with sounds and no picture draws the sounds' lines and no picture credit"
    projects = copy.deepcopy(PROJECTS)
    projects["projects"][0]["permissions"] = {"channel": "page", "allowed": ["video-render-scan", "reject", "approve:effect:deliver"]}
    policy = run_delivery(tmp_path / "policy", delivery(assets=1, scan="checked"), projects=projects)
    assert [c[0] for c in policy["local"]] == ["videoRenderScan"] and len(policy["lists"]) == 1 and "ZQXAUTHORMARKER" not in policy["text"], \
        "the credits are not read where the policy withholds video-credits"


@needs_node
def test_a_question_body_is_drawn_as_markdown_and_plain_text_shows_it_as_it_came(tmp_path):
    q = copy.deepcopy(ITEMS["question"])
    q["body"] = "Which audience?\n\n1. Teachers\n2. Parents\n\n**Both** <img src=x onerror=alert(1)>"
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{q['id']}", items={PID: {str(q["id"]): q}}) + r"""
app.start();
await settle();
const rendered = { strong: all(".wb-blk-dcd-md strong").map((n) => n.textContent), items: all(".wb-blk-dcd-md li").map((n) => n.textContent),
  imgs: all("img", card()).length };
one(".wb-blk-dcd-plain").click();
await settle();
const plain = { text: one(".wb-blk-dcd-text.is-plain").textContent, strong: all("strong", card()).length };
console.log(JSON.stringify({ rendered, plain }));
""")
    assert out["rendered"] == {"strong": ["Both"], "items": ["Teachers", "Parents"], "imgs": 0}, "the body is rendered; raw HTML stays text"
    assert out["plain"] == {"text": q["body"], "strong": 0}, "Plain text shows the body exactly as it came"


@needs_node
def test_escape_in_a_typed_answer_keeps_the_card_and_the_draft_and_an_empty_one_closes_it(tmp_path):
    q = ITEMS["question"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{q['id']}") + r"""
app.start();
await settle();
const area = one(".wb-blk-dcd textarea");
type(area, "Brazil");
doc.activeElement = area;
// one press, as the browser delivers it: the card's own listeners first, then the shell's on the window
const press = () => {
  const event = { key: "Escape", target: area, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {} };
  (card().listeners.keydown || []).forEach((fn) => fn(event));
  const step = app.onKey(event);
  return step ? step.step : null;
};
const typed = { step: press() };
await settle();
Object.assign(typed, { hash: win.location.hash, card: Boolean(card()), draft: one(".wb-blk-dcd textarea") ? one(".wb-blk-dcd textarea").value : null });
type(area, "");
const emptied = { step: press() };
await settle();
Object.assign(emptied, { hash: win.location.hash, card: Boolean(card()) });
console.log(JSON.stringify({ typed, emptied, writes: writes() }));
""")
    assert out["typed"] == {"step": "field", "hash": f"#/p/{PID}/card/{q['id']}", "card": True, "draft": "Brazil"}, \
        "a typed answer keeps Escape: the card stays open with the draft, and the shell's field rule keeps the press too"
    assert out["emptied"] == {"step": None, "hash": f"#/p/{PID}", "card": False}, "with nothing typed Escape closes the card once, to its building"
    assert out["writes"] == []


@needs_node
def test_a_file_handed_over_goes_under_its_plain_name_and_the_card_says_so(tmp_path):
    r = ITEMS["review"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{r['id']}") + r"""
api.handOver = async (p, task, name, body) => {
  calls.push(["handOver", p, task, name, body]);
  return { task, path: `.workbench-local/drop/${task}/${name}`, bytes: 2, sha256: "0".repeat(64), web: true, note: "this file will be visible to a run with the open network" };
};
app.start();
await settle();
const input = one(".wb-blk-dcd-drop-in");
input.files = [{ name: "Relatório final (1).pdf", size: 2, arrayBuffer: async () => new Uint8Array([104, 105]).buffer }];
(input.listeners.change || []).forEach((fn) => fn({ target: input }));
await settle();
const first = card().textContent;
api.handOver = async (p, task, name, body) => {
  calls.push(["handOver", p, task, name, body]);
  return { task, path: `.workbench-local/drop/${task}/${name}`, bytes: 2, sha256: "0".repeat(64) };
};
const again = one(".wb-blk-dcd-drop-in");
again.files = [{ name: "notes.txt", size: 2, arrayBuffer: async () => new Uint8Array([104, 105]).buffer }];
(again.listeners.change || []).forEach((fn) => fn({ target: again }));
await settle();
console.log(JSON.stringify({ hand: calls.filter((c) => c[0] === "handOver"), first, second: card().textContent }));
""")
    assert out["hand"][0] == ["handOver", PID, r["task_id"], "Relatorio-final-1.pdf", "aGk="], out["hand"]
    assert out["hand"][1] == ["handOver", PID, r["task_id"], "notes.txt", "aGk="], out["hand"]
    assert "Handed over as Relatorio-final-1.pdf. Note: this file will be visible to a run with the open network." in out["first"]
    assert "Handed over" not in out["second"], "a name kept as it was draws no line"


@needs_node
def test_the_handed_line_names_a_changed_name_and_the_web_note(tmp_path):
    out = node(tmp_path, MODEL + r"""
console.log(JSON.stringify({
  same: m.handedLine({ path: "x/y/a.pdf" }, "a.pdf"),
  changed: m.handedLine({ path: "x/y/a.pdf" }, "á.pdf"),
  web: m.handedLine({ path: "x/a.pdf", web: true, note: "n" }, "a.pdf"),
  none: m.handedLine(null, "a.pdf"),
}));
""")
    assert out == {"same": None, "changed": "Handed over as a.pdf.", "web": "Note: n.", "none": None}, out


# --- the plan that will stop, the request a decision is for, a decision that is not there, and typed text (LIVE-FIX, issue 1298) --------------------------

MISSING = json.loads((Path(__file__).parent / "fixtures" / "pending-plan-missing.json").read_text(encoding="utf-8"))
STATUS = fixture("status")


@needs_node
def test_a_plan_says_which_task_will_stop_for_a_file_that_does_not_exist(tmp_path):
    titles = {t["key"]: t["title"] for t in MISSING["payload"]["tasks"]}
    cyc = copy.deepcopy(ITEMS["plan"])
    cyc["payload"]["cycles"] = [{"task_key": "market", "sentence": "s"}]
    out = node(tmp_path, MODEL + r"""
const MISSING = """ + json.dumps(MISSING) + r""";
const CYC = """ + json.dumps(cyc) + r""";
const plan = (v) => m.cardOf(v, options).plan;
console.log(JSON.stringify({ rows: plan(MISSING).missing, cycles: plan(MISSING).cycles, none: plan(ITEMS.plan).missing, noCycles: plan(ITEMS.plan).cycles, cyc: plan(CYC).cycles }));
""")
    assert out["rows"] == [{"task": titles["profile"], "file": "profile.md"}, {"task": titles["market"], "file": "idea.md"}], \
        "the task by its title and the file by its name, one row for each task and file"
    assert out["none"] == [] and out["noCycles"] is False and out["cycles"] is False and out["cyc"] is True


@needs_node
def test_the_request_of_a_decision_is_found_by_the_request_or_by_its_task(tmp_path):
    request = STATUS["requests"][0]
    task = request["tasks"][-1]["id"]
    out = node(tmp_path, r"""
import { requestNameOf, requestLineOf } from "@JS@/app/models/request-name.js";
const STATUS = """ + json.dumps(STATUS) + r""";
const R = """ + str(request["id"]) + r""";
console.log(JSON.stringify({ byRequest: requestNameOf(STATUS, R), byTask: requestNameOf(STATUS, """ + str(task) + r"""), none: requestNameOf(STATUS, 999), noStatus: requestNameOf(null, R),
  noTask: requestNameOf(STATUS, null), untitled: requestNameOf({ requests: [{ id: 1, title: "", tasks: [] }] }, 1), line: requestLineOf(STATUS, R), noLine: requestLineOf(STATUS, 999) }));
""")
    name = {"id": request["id"], "title": request["title"]}
    assert out["byRequest"] == name and out["byTask"] == name
    assert out["none"] is None and out["noStatus"] is None and out["noTask"] is None and out["untitled"] is None, "not found is never a guess"
    assert out["line"] == f"For request #{request['id']}: {request['title']}" and out["noLine"] is None


@needs_node
def test_a_decision_the_service_answers_409_for_also_says_that_it_is_not_there(tmp_path):
    missing = max(int(k) for k in items_of(*KINDS)[PID]) + 1
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{missing}", failing={"pendingItem": [409, "refused", f"no pending decision {missing}"]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ hash: win.location.hash, card: Boolean(card()), text: one(".wb-scr-overlay").textContent }));
""")
    assert out["hash"] == f"#/p/{PID}/card/{missing}" and not out["card"] and f"There is no decision #{missing} in this project." in out["text"], out


@needs_node
def test_a_typed_note_comes_back_on_the_same_card_after_the_token_is_asked_again(tmp_path):
    plan = ITEMS["plan"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{plan['id']}") + r"""
app.start();
await settle();
type(one(".wb-blk-dcd input"), "too wide");
auth();
await settle();
const gate = { card: Boolean(card()), text: root.textContent.includes("too wide") };
app.stop(); app.start();
await settle();
console.log(JSON.stringify({ gate, note: one(".wb-blk-dcd input").value }));
""")
    assert out["gate"] == {"card": False, "text": False}, "the gate takes the page away, and with it the card"
    assert out["note"] == "too wide", "the same card gets the typed text back"


@needs_node
def test_a_typed_note_never_reaches_another_decision_or_a_changed_one(tmp_path):
    plan = ITEMS["plan"]
    acceptance = ITEMS["acceptance"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{plan['id']}") + r"""
app.start();
await settle();
type(one(".wb-blk-dcd input"), "too wide");
auth();
await settle();
ITEMS[""" + json.dumps(PID) + r"""][""" + json.dumps(str(plan["id"])) + r"""].payload.plan_sha256 = "f".repeat(64);
app.stop(); app.start();
await settle();
const changed = one(".wb-blk-dcd input").value;
app.go(routes.cardHash(""" + json.dumps(PID) + r""", """ + str(acceptance["id"]) + r"""));
await settle();
console.log(JSON.stringify({ changed, other: one(".wb-blk-dcd textarea") ? one(".wb-blk-dcd textarea").value : one(".wb-blk-dcd input") ? one(".wb-blk-dcd input").value : "" }));
""")
    assert out == {"changed": "", "other": ""}


@needs_node
def test_a_minute_that_passes_does_not_put_an_older_text_back(tmp_path):
    q = ITEMS["question"]
    out = node(tmp_path, r"""
import "@FAKE@";
import { createDecision } from "@JS@/app/mount/card.js";
const ITEM = """ + json.dumps(q) + r""";
const kept = new Map();
const ctx = () => ({ reads: { use: () => ({ state: () => ({ value: ITEM, error: null, loaded: true }), release() {}, reload: async () => {} }), can: () => true, pending: () => null, project: () => null },
  api: { pendingItem: () => {} }, address: "127.0.0.1:1", chrome: null, typed: kept });
const extra = { projectName: "P", left: 0 };
const first = createDecision({ redraw() {}, onNext() {} });
first.aim(ctx(), "p", ITEM.id);
first.model(extra);
first.handlers.onTyped("answer", "Brazil");
first.dispose();
const again = createDecision({ redraw() {}, onNext() {} });
again.aim(ctx(), "p", ITEM.id);
const one = again.model(extra).typed;
again.handlers.onTyped("answer", "Brazil and Chile");
const two = again.model({ ...extra, now: new Date(Date.now() + 60000) }).typed;
console.log(JSON.stringify({ one, two: two === undefined ? null : two, kept: [...kept.values()] }));
""")
    assert out["one"] == {"answer": "Brazil"} and out["two"] is None, "typed text is given back once, never over what the person types next"
    assert out["kept"] == [{"answer": "Brazil and Chile"}]


# Two projects can hold a decision of the same id: the card is known by project and id.
OTHER = other_id(PID)


def two_projects() -> dict:
    """The projects answer with a second project beside the fixture's own."""
    answer = copy.deepcopy(PROJECTS)
    second = copy.deepcopy(ENTRY)
    second["id"], second["name"] = OTHER, "Second shop"
    answer["projects"] = [ENTRY, second]
    return answer


def two_prelude(start: str, *kinds: str) -> str:
    """Two projects whose decisions of the given kinds have the same ids and their own texts and hashes."""
    items = items_of(*kinds)
    items[OTHER] = {}
    for kind in kinds:
        first = items[PID][str(ITEMS[kind]["id"])]
        second = copy.deepcopy(first)
        second["title"], second["body"] = f"{kind} of the second", f"Body of the second {kind}"
        if kind == "plan":
            first["payload"]["waits"] = second["payload"]["waits"] = [{"task_key": "profile", "task_id": 2, "reason": "a file"}]
            second["payload"]["plan_sha256"] = "b" * 64
            second["payload"]["tasks"][0]["title"] = "Task of the second"
        items[OTHER][str(ITEMS[kind]["id"])] = second
    rows = [row for row in PENDING["pending"] if row["kind"] in kinds]
    pending = {PID: {**PENDING, "pending": rows}, OTHER: {**PENDING, "pending": rows}}
    return app_prelude(start, projects=two_projects(), items=items, pending=copy.deepcopy(pending)) + r"""
const A = """ + json.dumps(PID) + r""", B = """ + json.dumps(OTHER) + r""";
const field = () => (one(".wb-blk-dcd input[type=text]") || one(".wb-blk-dcd textarea") || {}).value ?? null;
const tick = () => one(".wb-blk-dcd input[type=checkbox]");
const shown = () => ({ title: one(".wb-blk-dcd-title").textContent, hash: card().attrs["data-hash"], field: field(), ticked: tick() ? Boolean(tick().checked) : null,
  other: card().textContent.includes("Task of the second") });
const press = async (w) => { word(w).click(); await settle(); };
"""


@needs_node
def test_a_note_and_a_tick_typed_on_one_project_never_reach_the_other_projects_decision_of_the_same_id(tmp_path):
    n = ITEMS["plan"]["id"]
    out = node(tmp_path, two_prelude(f"#/p/{PID}/card/{n}", "plan") + r"""
app.start(); await settle();
type(one(".wb-blk-dcd input[type=text]"), "Note for the first");
tick().checked = true; (tick().listeners.change || []).forEach((fn) => fn({ target: tick() }));
const first = shown();
one(".wb-blk-dcd-body").scrollTop = 40;
app.go(routes.cardHash(B, """ + str(n) + r""")); await settle();
const second = shown();
const place = one(".wb-blk-dcd-body").scrollTop || 0;
app.go(routes.cardHash(A, """ + str(n) + r""")); await settle();
const back = shown();
app.go(routes.cardHash(B, """ + str(n) + r""")); await settle();
await press("rejected");
console.log(JSON.stringify({ first, second, place, back, writes: writes() }));
""")
    assert out["first"]["field"] == "Note for the first" and out["first"]["ticked"] is True
    assert out["second"] == {"title": "plan of the second", "hash": "b" * 64, "field": "", "ticked": False, "other": True}
    assert out["place"] == 0, "the other project's card opens at its top"
    assert out["back"]["field"] == "Note for the first", "the first project's card gets its own note back"
    assert out["back"]["hash"] == PLAN_HASH and out["back"]["other"] is False
    assert [w[:3] for w in out["writes"]] == [["reject", OTHER, n]]
    assert "Note for the first" not in json.dumps(out["writes"])


@needs_node
def test_an_answer_typed_on_one_project_is_not_sent_to_the_other_projects_question_of_the_same_id(tmp_path):
    n = ITEMS["question"]["id"]
    out = node(tmp_path, two_prelude(f"#/p/{PID}/card/{n}", "question") + r"""
app.start(); await settle();
type(one(".wb-blk-dcd textarea"), "Answer for the first");
app.go(routes.cardHash(B, """ + str(n) + r""")); await settle();
const second = field();
await press("answered");
console.log(JSON.stringify({ second, writes: writes() }));
""")
    assert out == {"second": "", "writes": []}


@needs_node
def test_next_in_the_inbox_draws_the_other_projects_decision_of_the_same_id_with_nothing_of_the_one_before(tmp_path):
    n = ITEMS["plan"]["id"]
    out = node(tmp_path, two_prelude("#/inbox", "plan") + r"""
app.start(); await settle();
type(one(".wb-blk-dcd input[type=text]"), "Note for the first");
tick().checked = true; (tick().listeners.change || []).forEach((fn) => fn({ target: tick() }));
const first = shown();
await press("rejected");
all("button").find((b) => b.textContent.startsWith("Next decision")).click(); await settle();
const second = shown();
await press("rejected");
console.log(JSON.stringify({ first, second, writes: writes() }));
""")
    assert out["first"]["other"] is False and out["first"]["ticked"] is True
    assert out["second"] == {"title": "plan of the second", "hash": "b" * 64, "field": "", "ticked": False, "other": True}
    assert [w[1] for w in out["writes"]] == [PID, OTHER]
    assert out["writes"][1][3] in (None, ""), "the second rejection carries no note of the first"


def typed_run(tmp_path, body: str, **options):
    """A note typed on the plan's card, then `body`; `note()` reads the field of the card drawn now."""
    n = ITEMS["plan"]["id"]
    return node(tmp_path, app_prelude(f"#/p/{PID}/card/{n}", **options) + r"""
app.start(); await settle();
const P = """ + json.dumps(PID) + r""", N = """ + str(n) + r""";
const note = () => one(".wb-blk-dcd input[type=text]").value;
const again = async () => { auth(); await settle(); app.stop(); app.start(); await settle(); };
""" + body)


@needs_node
def test_a_typed_note_is_kept_under_the_hash_of_what_was_drawn_not_of_what_the_service_holds_since(tmp_path):
    out = typed_run(tmp_path, r"""
ITEMS[P][String(N)].payload.plan_sha256 = "f".repeat(64);
writeHook({ method: "POST" }); await settle();
const held = card().attrs["data-hash"];
type(one(".wb-blk-dcd input[type=text]"), "typed on the older plan");
await again();
console.log(JSON.stringify({ held, hash: card().attrs["data-hash"], note: note() }));
""")
    assert out == {"held": PLAN_HASH, "hash": "f" * 64, "note": ""}


@needs_node
def test_forget_the_token_takes_the_typed_note_with_it(tmp_path):
    out = typed_run(tmp_path, r"""
type(one(".wb-blk-dcd input[type=text]"), "forget me");
all("button").find((b) => b.textContent === "Forget the token").click(); await settle();
app.stop(); app.start(); await settle();
console.log(JSON.stringify({ note: note() }));
""")
    assert out == {"note": ""}


@needs_node
def test_a_note_that_was_sent_is_not_kept(tmp_path):
    out = typed_run(tmp_path, r"""
api.reject = async (...args) => { calls.push(["reject", ...args]); return { ok: true }; };     // the service takes it and the decision stays open
type(one(".wb-blk-dcd input[type=text]"), "sent once");
word("rejected").click(); await settle();
await again();
console.log(JSON.stringify({ sent: writes().map((w) => w[3]), note: note() }));
""")
    assert out == {"sent": ["sent once"], "note": ""}


@needs_node
def test_a_note_on_a_decision_resolved_elsewhere_is_not_kept(tmp_path):
    out = typed_run(tmp_path, r"""
type(one(".wb-blk-dcd input[type=text]"), "resolved meanwhile");
Object.assign(ITEMS[P][String(N)], { status: "resolved", resolution: "rejected" });
writeHook({ method: "POST" }); await settle();
Object.assign(ITEMS[P][String(N)], { status: "open", resolution: null });
await again();
console.log(JSON.stringify({ note: note() }));
""")
    assert out == {"note": ""}


@needs_node
def test_a_409_that_the_decision_is_not_there_is_never_drawn_as_a_failure(tmp_path):
    q = ITEMS["question"]
    out = node(tmp_path, r"""
import "@FAKE@";
import { createDecision } from "@JS@/app/mount/card.js";
const ROW = """ + json.dumps({k: q[k] for k in ("id", "kind", "title", "created_at")}) + r""";
const ctx = (error) => ({ reads: { use: () => ({ state: () => ({ value: undefined, error, loaded: true }), release() {}, reload: async () => {} }), can: () => true,
  pending: () => ({ value: { pending: [ROW] } }), project: () => null }, api: { pendingItem: () => {} }, address: "127.0.0.1:1", chrome: null });
const drawn = (error) => { const d = createDecision({ redraw() {}, onNext() {} }); d.aim(ctx(error), "p", ROW.id); return d.model({ projectName: "P", left: 0 }).failure; };
console.log(JSON.stringify({ gone: drawn({ status: 409, word: "refused", message: `no pending decision ${ROW.id}` }), other: Boolean(drawn({ status: 500, word: "internal", message: "boom" })) }));
""")
    assert out == {"gone": {"text": f"There is no decision #{q['id']} in this project."}, "other": True}


@needs_node
def test_the_days_figures_reach_the_spend_button_and_its_panel_on_a_computer_and_on_a_phone(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}") + r"""
app.start(); await settle();
const day = (sel) => (one(sel) ? one(sel).textContent : null);
const out = { desk: day(".wb-blk-spend-btn") };
media.matches = true; media.fns.forEach((fn) => fn()); await settle();
const button = one(".wb-blk-pspend-btn");
out.phone = button.textContent;
button.click(); await settle();
out.sheet = root.textContent.includes("Work ran today and no cost was recorded for it.");
console.log(JSON.stringify(out));
""")
    assert "today" in out["desk"] and "not known" not in out["desk"], out
    assert out["phone"] == out["desk"] and out["sheet"] is True, out
