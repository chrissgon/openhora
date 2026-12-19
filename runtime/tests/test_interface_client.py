"""Tests of the page's client (interface/js/api.js, with interface/js/token.js), kept with the modules: the version reads and the reload
after a write, the unauthenticated read of the token file's path, the job poll that pauses while the tab is hidden, the bodies of the
routes the client sends, the one network path, and the errors a refusal becomes. No browser, no model and no service: the modules run
under Node with a stand-in for `fetch`, and the static cases read the client's text against the service's routes.

The cases are copied from test files that are deleted with the old page (package X-1), by package K-2 of the new interface; each section
names the file it came from. A case that also drove a module of the old page keeps only its part over the client, and says so.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_client.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import JS, needs_node, run_plates_node as run_node

service = st.load("service")
P = "0123456789ab"


# --- the version reads and the reload after a write (from test_interface_live.py) -----------------------------------------------

CLIENT = r"""
import { setToken } from "@JS@/token.js";
import * as api from "@JS@/api.js";

setToken("t".repeat(40));
const seen = [];
let answer = { status: 200, body: {} };
let failNetwork = false;
globalThis.fetch = async (url, init) => {
  seen.push(`${init.method} ${url}`);
  if (failNetwork) throw new TypeError("failed to fetch");
  return { ok: answer.status < 400, status: answer.status, json: async () => answer.body };
};
const out = {};
const hooks = [];
api.onWrite((info) => hooks.push([info.method, info.status, seen.length]));

answer = { status: 200, body: { version: 3, changed_at: "x" } };
out.version = await api.version("0123456789ab");
out.versions = await api.versions();
out.afterReads = hooks.length;
answer = { status: 200, body: { request: 9 } };
await api.request("0123456789ab", { text: "hello" });
out.afterRequest = hooks.slice();
answer = { status: 202, body: { job: 4 } };
await api.route("0123456789ab", 9, {});
out.afterJob = hooks.slice(-1)[0];
answer = { status: 409, body: { error: "refused", message: "no" } };
try { await api.answer("0123456789ab", 5, { text: "x" }); } catch (e) { out.refused = e.status; }
out.afterRefused = hooks.slice(-1)[0];
failNetwork = true;
const before = hooks.length;
try { await api.request("0123456789ab", { text: "hello" }); } catch (e) { out.network = e.status; }
out.afterNetwork = hooks.length - before;
out.seen = seen;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_client_reads_the_version_and_calls_the_reload_after_a_write_answered_never_after_a_read(tmp_path):
    got = run_node(tmp_path, CLIENT)
    assert got["version"] == {"version": 3, "changed_at": "x"} and got["versions"] == {"version": 3, "changed_at": "x"}
    assert got["seen"][0] == f"GET /api/v1/projects/{P}/version" and got["seen"][1] == "GET /api/v1/versions"
    assert got["afterReads"] == 0, "a read is not a write"
    assert got["afterRequest"] == [["POST", 200, 3]], "called once the answer came back, not before the request left"
    assert got["afterJob"][:2] == ["POST", 202], "the start of a job is answered at once: the page reloads then and the job poll goes on"
    assert got["refused"] == 409 and got["afterRefused"][:2] == ["POST", 409], "a refusal says the state may have moved elsewhere: reload"
    assert got["network"] == 0 and got["afterNetwork"] == 0, "a request that got no answer changed nothing that is known"



# --- the token file's path: read without a token (from test_interface_token_prompt.py) ---------------------------------------------

TOKEN_FILE_API = r"""
import { setToken, clearToken } from "@JS@/token.js";
import * as api from "@JS@/api.js";

const out = {};
const seen = [];
let answer = { status: 200, body: { token_file: "/x", commands: { linux: "cat /x" } } };
globalThis.fetch = async (url, init) => {
  seen.push({ url, method: init.method, headers: init.headers, credentials: init.credentials, cache: init.cache, mode: init.mode, referrerPolicy: init.referrerPolicy });
  return { ok: answer.status < 300, status: answer.status, json: async () => answer.body };
};
let authFailures = 0;
api.onAuthFailure(() => { authFailures += 1; });

clearToken();
out.noToken = await api.tokenFile();
out.noTokenRequest = seen[0];
answer = { status: 404, body: { error: "not_found", message: "no such route, project or file" } };
try { await api.tokenFile(); out.rejected = null; } catch (e) { out.rejected = [e.name, e.status, e.word]; }
answer = { status: 200, body: { token_file: null, commands: null } };
out.nullAnswer = await api.tokenFile();
// with a token held the request is the same: no header, so the token never leaves for an unauthenticated route
setToken("t".repeat(64));
answer = { status: 200, body: { token_file: "/x", commands: {} } };
await api.tokenFile();
out.withToken = seen[seen.length - 1];
out.authFailures = authFailures;
await api.status("0123456789ab");
out.authenticated = seen[seen.length - 1];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_client_reads_the_token_file_route_without_a_token_and_never_sends_the_token_to_it(tmp_path):
    got = run_node(tmp_path, TOKEN_FILE_API)
    assert got["noToken"] == {"token_file": "/x", "commands": {"linux": "cat /x"}}
    request = got["noTokenRequest"]
    assert request["url"] == "/token-file" and request["method"] == "GET", "a same-origin path outside /api/v1, which holds no token"
    assert "Authorization" not in request["headers"] and request["headers"]["Accept"] == "application/json"
    assert (request["credentials"], request["cache"], request["mode"], request["referrerPolicy"]) == ("omit", "no-store", "same-origin", "same-origin")
    assert got["rejected"] == ["ApiError", 404, "not_found"], "an older service answers 404; the caller decides, the client does not ask for a token"
    assert got["nullAnswer"] == {"token_file": None, "commands": None}
    assert "Authorization" not in got["withToken"]["headers"], "even with a token held, the route gets no bearer header"
    assert got["authFailures"] == 0, "no token is not a failure of this read"
    assert got["authenticated"]["url"] == "/api/v1/projects/0123456789ab/status" and got["authenticated"]["headers"]["Authorization"] == "Bearer " + "t" * 64


# test_interface_token_prompt.py, test_the_client_names_the_services_route_and_the_page_spells_no_command: its part over the client. The
# rest of it read the old page's token prompt (views/token-prompt.js) and main.js, which are deleted with the old page.
def test_the_client_names_the_services_token_file_route_and_keeps_one_network_path():
    api = (JS / "api.js").read_text(encoding="utf-8")
    assert re.search(r'const TOKEN_FILE = "([^"]+)"', api).group(1) == service.TOKEN_FILE_ROUTE == "/token-file", "the client's path is the service's"
    assert len(re.findall(r"\btransport\(", api)) == 1 and not re.search(r"\bfetch\(", api), "still one way to reach the service"


# --- the job poll pauses while the tab is hidden (from test_interface_small_fixes.py) ----------------------------------------------


POLL = r"""
import { setToken } from "@JS@/token.js";

// A virtual clock: setTimeout and clearTimeout run on a time the test moves, so 5 seconds cost no real time.
let now = 0;
let timers = [];
let nextId = 1;
globalThis.setTimeout = (fn, ms) => { const t = { id: nextId++, at: now + (ms || 0), fn }; timers.push(t); return t.id; };
globalThis.clearTimeout = (id) => { timers = timers.filter((t) => t.id !== id); };
const flush = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
async function advance(ms) {
  const end = now + ms;
  for (;;) {
    await flush();
    const due = timers.filter((t) => t.at <= end).sort((a, b) => a.at - b.at)[0];
    if (!due) break;
    timers = timers.filter((t) => t !== due);
    now = due.at;
    due.fn();
  }
  now = end;
  await flush();
}

// A fake document: `hidden` and the visibilitychange listeners.
const listeners = [];
globalThis.document = {
  hidden: false,
  addEventListener(type, fn) { if (type === "visibilitychange") listeners.push(fn); },
  removeEventListener(type, fn) { const at = listeners.indexOf(fn); if (type === "visibilitychange" && at >= 0) listeners.splice(at, 1); },
};
const setHidden = async (hidden) => { document.hidden = hidden; [...listeners].forEach((fn) => fn({ type: "visibilitychange" })); await flush(); };

// A stand-in for fetch: the job runs until `endsAt` (on the virtual clock), then it is done.
let fetches = [];
let endsAt = Infinity;
globalThis.fetch = async (url, init) => {
  fetches.push(now);
  const state = now >= endsAt ? "done" : "running";
  return { ok: true, status: 200, json: async () => ({ job: 7, state, result: state === "done" ? { reply: "ok" } : null, error: null }) };
};
setToken("t".repeat(40));
const api = await import("@JS@/api.js");
const out = {};
const reset = () => { fetches = []; endsAt = Infinity; timers = []; };

// 1. hidden from the start: no request for 5 s; visible: one at once, then every second
reset(); document.hidden = true;
let settled = null;
const p1 = api.pollJob(7, 1000).then((j) => { settled = j.state; });
await advance(5000);
out.hiddenFetches = fetches.length;
out.listenersWhileHidden = listeners.length;
const returnAt = now;
await setHidden(false);
await advance(0);
out.atReturn = fetches.map((t) => t - returnAt);
await advance(3000);
out.afterThree = fetches.map((t) => t - returnAt);
endsAt = now;                      // the job ends now
await advance(1000);
await p1;
out.settled = settled;
out.listenersAfterEnd = listeners.length;

// 2. the tab hides while the poll sleeps: the sleep ends, nothing is asked while hidden; the job ends while hidden and
//    the first poll after the return sees it
reset(); document.hidden = false;
settled = null;
const p2 = api.pollJob(7, 1000).then((j) => { settled = j.state; });
await advance(0);
out.firstFetch = fetches.length;
await setHidden(true);
await advance(4000);
out.hiddenLater = fetches.length;     // still the one poll made before the tab was hidden
endsAt = now;                         // ends while hidden
await advance(2000);
out.stillHidden = fetches.length;
out.settledWhileHidden = settled;
const back = now;
await setHidden(false);
await advance(0);
await p2;
out.seenAtOnce = { fetches: fetches.length, at: fetches[fetches.length - 1] - back, settled };
out.listenersAfterSeen = listeners.length;

// 3. abort while hidden rejects at once and leaves no listener
reset(); document.hidden = true;
const abort = new AbortController();
let rejected = null;
const p3 = api.pollJob(7, 1000, { signal: abort.signal }).catch((e) => { rejected = e.name; });
await advance(2000);
out.abortBefore = [rejected, fetches.length, listeners.length];
abort.abort();
await flush();
out.abortAfter = [rejected, fetches.length, listeners.length];
await p3;

// 4. no document at all (a worker, a test): the poll runs as before
delete globalThis.document;
reset();
const start4 = now;
endsAt = now + 2000;
const p4 = api.pollJob(7, 1000);
await advance(3000);
out.noDocument = [(await p4).state, fetches.map((t) => t - start4)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_job_poll_pauses_while_the_tab_is_hidden_and_asks_at_once_on_return(tmp_path):
    out = run_node(tmp_path, POLL)
    # hidden for 5 s: no request, and the one listener the poll keeps while it waits
    assert out["hiddenFetches"] == 0, "no request while the tab is hidden"
    assert out["listenersWhileHidden"] == 1
    # visible: one request at once, then one every second
    assert out["atReturn"] == [0]
    assert out["afterThree"] == [0, 1000, 2000, 3000]
    assert out["settled"] == "done" and out["listenersAfterEnd"] == 0, "the promise settles with the job's end and the listener is gone"
    # a job that ends while hidden is seen by the first poll after the return
    assert out["firstFetch"] == 1 and out["hiddenLater"] == 1 and out["stillHidden"] == 1
    assert out["settledWhileHidden"] is None, "the poll has not settled while the tab is hidden"
    assert out["seenAtOnce"] == {"fetches": 2, "at": 0, "settled": "done"}
    assert out["listenersAfterSeen"] == 0
    # abort while paused rejects at once and leaves no listener
    assert out["abortBefore"] == [None, 0, 1]
    assert out["abortAfter"] == ["AbortError", 0, 0]
    # no document: unchanged behaviour
    assert out["noDocument"][0] == "done" and out["noDocument"][1][:3] == [0, 1000, 2000]


def test_the_poll_has_no_second_fetch_path():
    source = (JS / "api.js").read_text(encoding="utf-8")
    assert len(re.findall(r"\btransport\(", source)) == 1 and not re.search(r"\bfetch\(", source), "api.js keeps one network call"


# --- the parameters of a route, the file for a request and the save of a flow (from test_interface_flows.py) ----------------------

ROUTES_API = r"""
import { setToken } from "@JS@/token.js";

const seen = [];
globalThis.fetch = async (url, init) => { seen.push([init.method, url, init.body ? JSON.parse(init.body) : null]); return { ok: true, status: 200, json: async () => ({}) }; };
setToken("t".repeat(40));
const api = await import("@JS@/api.js");
await api.route("abc", 5, { flow: "survey", params: ["topic=dental", "survey=s.csv"] });
await api.route("abc", 5, { flow: "demo" });
await api.route("abc", 5, {});
await api.stageFile("abc", 5, "s.csv", "QQ==");
await api.flowSave("abc", { name: "my-flow", pendingId: 3, split: true });
await api.flowCheck("abc", "my-flow");
console.log(JSON.stringify(seen));
"""


@needs_node
def test_the_client_sends_the_parameters_of_a_route_the_file_for_a_request_and_the_save_of_a_flow(tmp_path):
    got = run_node(tmp_path, ROUTES_API)
    base = "/api/v1/projects/abc"
    assert got[0] == ["POST", f"{base}/requests/5/route", {"flow": "survey", "params": ["topic=dental", "survey=s.csv"]}]
    assert got[1] == ["POST", f"{base}/requests/5/route", {"flow": "demo"}], "no parameter: the body is what it always was"
    assert got[2] == ["POST", f"{base}/requests/5/route", {}]
    assert got[3] == ["POST", f"{base}/requests/5/files", {"name": "s.csv", "content_base64": "QQ=="}]
    assert got[4] == ["POST", f"{base}/flows", {"name": "my-flow", "pending_id": 3, "split": True}]
    assert got[5][:2] == ["GET", f"{base}/flows/my-flow/check"]


# --- the request, its route, a turn and the job poll, as the client sends them (from test_interface_lobby.py) ----------------------
# test_interface_lobby.py drove these sends through the old Lobby's `views/lobby-actions.js` (createRequest, routeRequest, sendTurn, waitFor),
# which is deleted with the old page. The cases below keep what the client itself does: the path, the method and the body of each send, the
# keys it leaves out, and the error a refusal becomes. Which send follows which is the new page's mount, tested with it.

CALLS = r"""
import { setToken } from "@JS@/token.js";
import * as api from "@JS@/api.js";

setToken("t".repeat(40));
const sent = [];
let script = [];
globalThis.fetch = async (url, init) => {
  sent.push({ method: init.method, url, body: init.body === undefined ? null : JSON.parse(init.body) });
  const next = script.shift();
  const answer = next || { status: 200, body: {} };
  return { ok: answer.status < 400, status: answer.status, json: async () => answer.body };
};
const out = {};

// 1. a request: the text and the title, and no flow key when none is given; then its route with the flow
script = [{ status: 200, body: { request: 14, state: "requested", next: "route" } }, { status: 202, body: { job: 7, op: "route", state: "running" } }];
out.request = await api.request("p1", "Add a sale page", { title: "Add a sale page" });
out.route = await api.route("p1", 14, { flow: "code-change" });
out.withFlowSent = sent.splice(0);

// 2. an empty title is not sent; a route with no flow sends an empty body
script = [{ status: 200, body: { request: 15 } }, { status: 202, body: { job: 8 } }];
await api.request("p1", "Plan the launch", { title: undefined });
await api.route("p1", 15, {});
out.noFlowSent = sent.splice(0);

// 3. `route` refused as busy: an ApiError with the word, the status and `busy`
script = [{ status: 409, body: { error: "busy", message: "job 3 is running for this project: a second one starts when it ends" } }];
try { await api.route("p1", 16, { flow: "brand" }); out.busy = false; } catch (e) { out.busy = [e.name, e.status, e.word, e.busy, e.message]; }
out.busySent = sent.splice(0);

// 4. `request` itself refused: it throws with the service's word
script = [{ status: 400, body: { error: "usage", message: "the request's text is empty" } }];
try { await api.request("p1", "x", {}); out.requestThrown = false; } catch (e) { out.requestThrown = [e.status, e.word, e.usage]; }
out.requestFailedSent = sent.splice(0).length;

// 5. a turn: the text exactly as typed, a command unchanged; a 409 busy is an ApiError with the word
script = [{ status: 202, body: { job: 10, op: "say", state: "running" } }];
out.turn = (await api.say("p1", "  /help \n and more  ")).job;
out.turnSent = sent.splice(0);
script = [{ status: 409, body: { error: "busy", message: "job 10 is running for this project: a second one starts when it ends" } }];
try { await api.say("p1", "second"); out.turnRefused = false; } catch (e) { out.turnRefused = [e.name, e.busy, e.status]; }
out.turnRefusedSent = sent.splice(0).length;

// 6. a job is asked for every second until it is done
script = [{ status: 200, body: { job: 10, state: "running" } }, { status: 200, body: { job: 10, state: "done", result: { reply: "ok" } } }];
const t0 = Date.now();
const done = await api.pollJob(10, 1000);
out.waited = { state: done.state, reply: done.result.reply, seconds: Math.round((Date.now() - t0) / 1000), urls: sent.splice(0).map((s) => s.url) };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_request_is_sent_with_its_text_and_title_and_no_flow_and_its_route_carries_the_flow(tmp_path):
    got = run_node(tmp_path, CALLS)
    first, second = got["withFlowSent"]
    assert first == {"method": "POST", "url": "/api/v1/projects/p1/requests", "body": {"text": "Add a sale page", "title": "Add a sale page"}}
    assert "flow" not in first["body"], "a request with a flow readies its tasks with no approval of the plan: the page never sends one with the request"
    assert second == {"method": "POST", "url": "/api/v1/projects/p1/requests/14/route", "body": {"flow": "code-change"}}
    assert got["request"]["request"] == 14 and got["route"]["job"] == 7
    first, second = got["noFlowSent"]
    assert first["body"] == {"text": "Plan the launch"} and "title" not in first["body"], "an empty title is not sent"
    assert second["url"].endswith("/requests/15/route") and second["body"] == {}, "no flow: route sends none either, the router plans it"


@needs_node
def test_a_busy_route_and_a_refused_request_are_errors_with_the_services_word(tmp_path):
    got = run_node(tmp_path, CALLS)
    assert got["busy"] == ["ApiError", 409, "busy", True, "job 3 is running for this project: a second one starts when it ends"]
    assert got["busySent"] == [{"method": "POST", "url": "/api/v1/projects/p1/requests/16/route", "body": {"flow": "brand"}}]
    assert got["requestThrown"] == [400, "usage", True] and got["requestFailedSent"] == 1


@needs_node
def test_a_turn_sends_the_text_as_typed_and_a_second_turn_while_one_runs_is_a_busy_error_and_a_job_is_polled_until_done(tmp_path):
    got = run_node(tmp_path, CALLS)
    assert got["turnSent"] == [{"method": "POST", "url": "/api/v1/projects/p1/conversation", "body": {"text": "  /help \n and more  "}}], \
        "the page builds no prompt, summary or plan: the text is exactly as typed, a line that starts with / included"
    assert got["turn"] == 10
    assert got["turnRefused"] == ["ApiError", True, 409] and got["turnRefusedSent"] == 1
    assert got["waited"]["state"] == "done" and got["waited"]["reply"] == "ok" and got["waited"]["urls"] == ["/api/v1/jobs/10", "/api/v1/jobs/10"]
    assert got["waited"]["seconds"] >= 1, "a running job is asked for again after its period, not at once"


# --- the stop of a running task (from test_interface_stop_task.py) ------------------------------------------------------------------
# Its other part drove the old Floor's task actions and cancel dialogs (floor/task-actions.js, floor/cards.js, views/lobby-model.js), which are
# deleted with the old page; that the brake is never withheld is in test_interface_kept_helpers.py (permissions.js).

STOP = r"""
import { setToken } from "@JS@/token.js";
import { stopTask } from "@JS@/api.js";

let url = null;
globalThis.fetch = async (u, init) => { url = [String(u), init && init.method]; return { ok: true, status: 200, json: async () => ({}) }; };
setToken("t".repeat(40));
await stopTask("0123456789ab", 7);
console.log(JSON.stringify({ url }));
"""


@needs_node
def test_the_client_posts_a_stop_to_the_stop_route(tmp_path):
    got = run_node(tmp_path, STOP)
    assert got["url"][0].endswith("/projects/0123456789ab/tasks/7/stop") and got["url"][1] == "POST"


# --- the routes the client sends and the shapes the service takes (from test_interface_adjustments.py, test_interface_language.py,
# test_interface_parallel.py) ------------------------------------------------------------------------------------------------------

# test_interface_adjustments.py, test_the_image_viewer_builds_no_markup_no_data_url_no_srcdoc_and_the_client_reads_the_bytes_through_its_one_fetch_path:
# its part over the client and the service. The part over the old Floor's viewer (floor/viewer.js) is deleted with it.
def test_the_client_reads_the_bytes_of_an_artifact_through_its_one_fetch_path_and_the_policy_shows_no_data_url():
    client = (JS / "api.js").read_text(encoding="utf-8")
    assert client.count("transport(") == 1 and "fetch(" not in client, "the client has one network path: transport.js"
    assert 'send("GET", `/projects/${enc(p)}/artifact/raw`' in client and "raw: true" in client
    route = next(r for r in service.ROUTES if r["pattern"] == "/projects/{p}/artifact/raw")
    assert route["method"] == "GET" and route["take"] == ("path",) and route["raw"] is True
    assert "img-src 'self' blob:" in service.CSP and "data:" not in service.CSP, "the page may show a blob it built and nothing from `data:`"


def test_every_route_the_adjustments_send_exists_and_the_sends_are_the_shapes_the_service_takes():
    client = (JS / "api.js").read_text(encoding="utf-8")
    routes = {(r["method"], r["pattern"]) for r in service.ROUTES}
    assert ("POST", "/projects/{p}/tasks/{id}/go-ahead") in routes and "/tasks/${enc(id)}/go-ahead" in client
    assert "go_ahead: goAhead" in client and "drop_after: dropAfter ? true : undefined" in client and "{ body: { text, flow, title, after, model, language }" in client
    ops = st.load("operations")
    approve = ops.by_name("approve")
    assert {"go_ahead"} <= {a["name"] for a in approve["args"]} and {a["name"]: a["kind"] for a in approve["args"]}["go_ahead"] == "list"
    assert "after" in {a["name"] for a in ops.by_name("request")["args"]}
    assert {"drop_after", "task_id"} == {a["name"] for a in ops.by_name("go-ahead")["args"]}
    assert "page" in ops.by_name("artifact-raw")["channels"]


# test_interface_language.py, test_the_client_and_the_form_name_the_language_the_service_takes: its part over the client. Its other parts read
# the old Lobby (views/lobby.js) and the old page's language module (language.js), which are deleted with the old page.
def test_the_client_sends_the_language_the_service_takes():
    client = (JS / "api.js").read_text(encoding="utf-8")
    assert "{ body: { text, flow, title, after, model, language }" in client


# test_interface_parallel.py, test_the_busy_slots_come_from_slots_held_of_max_parallel_and_the_page_never_writes_the_cap: its part over the
# client. Its other parts are the old Floor's model and plates (floor-model.js, model.js), which are deleted with the old page.
def test_the_client_never_writes_the_number_of_slots():
    api = (JS / "api.js").read_text(encoding="utf-8")
    assert "max_parallel" not in api, "the client sends no slot count: the agents read gives it, the configuration holds it"
