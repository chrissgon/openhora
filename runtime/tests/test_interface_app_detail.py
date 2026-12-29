"""Tests of the detail of a request or a task (package C-5 of the new interface): its model (`interface/js/app/models/detail.js`) and its mount
(`interface/js/app/mount/detail.js`) over SCREEN-8, `screens/task_detail.js`.

The model is pure, so it runs under Node over the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers): the task read, `status`
and `agents`. Every name, id and count a case checks is read from those files and worked out here in Python, never typed (the plan's section 6, rule
3b); a run a case changes is a copy of the fixture's own run. The mount runs under Node over the kit's fake document, in a frame built by the screens'
own `frame.js` (the base's frame, D-2), with a fake read cache and a fake client that answer from the fixtures and record every call: the detail's
handlers call the operation section 4 row 8 names (`retry`, only on a failed or blocked task the page may retry) and nothing else. Last, the shell
(`js/app/main.js`) opens a request's route and draws its detail in the building's drawer.

This file also holds the Node prelude the other mounts of C-5 share (`MOUNT_PRELUDE`): test_interface_app_board.py, test_interface_app_chain.py and
test_interface_app_audit.py import it.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_detail.py
"""
from __future__ import annotations

import copy
import json

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
PLANNING = "planning"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
STATUS = fixture("status-live")
AGENTS = fixture("agents")
TASK = fixture("task-live")
PID = PROJECTS["projects"][0]["id"]


def area_name(agent: str) -> str:
    """The room an agent stands in, as `models/chrome.js` `areaOf` names it: the Reception for the planning agent, else its pack in words."""
    if agent == PLANNING:
        return "Reception"
    row = next((a for a in AGENTS["agents"] if a["name"] == agent), {"name": agent})
    key = row.get("pack") or row["name"]
    words = key.replace("-", " ").replace("_", " ").strip()
    return words[:1].upper() + words[1:]


def shown(agent) -> str:
    return "Reception" if (agent or PLANNING) == PLANNING else agent


# --- the shared prelude of the mounts' tests ------------------------------------------------------------------------------------------------------

MOUNT_PRELUDE = r"""
import "@FAKE@";
import * as routes from "@JS@/app/routes.js";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { chromeOf } from "@JS@/app/models/chrome.js";
import { values as prefValues } from "@JS@/app/prefs.js";
// the closed panel B-1's feed stub gave the bases; C-4's feed mount no longer exports it, so the kit carries it
const CLOSED = Object.freeze({ view: "closed", tab: "feed", newCount: 0, feed: { state: "error", days: [], day: "", lines: [] }, team: { items: [], canSend: false } });
const FIX = @FIXTURES@;
const FAILING = @FAILING@;
const PID = FIX.projects.projects[0].id;
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
const answer = (name, value) => async (...args) => {
  calls.push([name, ...args]);
  if (FAILING[name]) throw new ApiError(...FAILING[name]);
  return structuredClone(value);
};
const known = { status: answer("status", FIX.status), agents: answer("agents", FIX.agents), task: answer("task", FIX.task), retry: answer("retry", { task: FIX.task.task }) };
// the reads of the routes the service does not have yet (the mock rule of api.js): an older service's 404 unless a test gives their answer
for (const name of ["agentStates", "clock", "taskHistory", "reopen"]) {
  known[name] = FIX[name] === undefined ? async (...args) => { calls.push([name, ...args]); throw new ApiError(404, "not_found", "not_found"); } : answer(name, FIX[name]);
}
// any other function of the client is recorded as one the mount should not have called
const api = new Proxy(known, { get(target, key) { return key in target ? target[key] : async (...args) => { calls.push([`unexpected ${String(key)}`, ...args]); return {}; }; } });
const registered = [];
const released = [];
const reads = {
  use(key, fn, ...args) {
    registered.push([key.project, key.read, ...args]);
    const entry = { value: undefined, error: null, loaded: false };
    const run = () => fn(...args).then((v) => { entry.value = v; entry.error = null; entry.loaded = true; },
      (e) => { entry.error = { status: e.status ?? 0, word: e.word || "internal", message: e.message, next: e.next ?? null }; entry.loaded = true; });
    run();
    return { state: () => ({ ...entry }), reload: () => run(), release() { released.push([key.project, key.read]); }, ready: Promise.resolve(true) };
  },
  follow: async (job) => { calls.push(["follow", job.job]); return { ...job, state: "done" }; },
};
const nav = [];
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const chrome = chromeOf({ projects: FIX.projects, reads: { [PID]: { status: FIX.status, agents: FIX.agents } }, chosen: PID, prefs: prefValues() });
function context(hash, { layout = "desk", frame = null, can = () => true, service = { state: "ready", command: null, message: null } } = {}) {
  return { route: routes.parse(hash), layout, reads, api, prefs: {}, service, chrome, panel: CLOSED, projects: FIX.projects.projects, address: "127.0.0.1:8765",
    frame, handlers: {}, agentLook: undefined, go: (h) => nav.push(["go", h]), replace: (h) => nav.push(["replace", h]), close: () => nav.push(["close"]),
    reload: () => nav.push(["reload"]), can: (op, kind) => can(op, kind) };
}
const settle = async () => { for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0)); };
const esc = (el) => { let prevented = false; (el.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", preventDefault() { prevented = true; }, stopPropagation() {} })); return prevented; };
const writes = () => calls.filter((c) => !["status", "agents", "task", "agentStates", "clock", "taskHistory"].includes(c[0]));
"""


def prelude(**overrides) -> str:
    """The shared prelude over the fixtures (`overrides` replaces one: status, agents, task), with `failing` mapping a client function to its error."""
    failing = overrides.pop("failing", {})
    fixtures = {"projects": PROJECTS, "status": STATUS, "agents": AGENTS, "task": TASK}
    fixtures.update(overrides)
    return MOUNT_PRELUDE.replace("@FIXTURES@", json.dumps(fixtures)).replace("@FAILING@", json.dumps(failing))


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body)


def failed_task() -> dict:
    """The fixture's task as a failed one, its run failed on its time limit with the runtime's sentence (a copy of the fixture's own rows)."""
    task = copy.deepcopy(TASK)
    task["task"]["state"] = "failed"
    task["runs"][0].update({"status": "failed", "failure": "timeout", "error": "The run passed its time limit.", "duration_ms": 30 * 60000, "cost_usd": 0.42})
    return task


# --- the model ------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_task_read_becomes_the_task_view_with_its_runs_newest_first_and_no_retry_on_a_running_task(tmp_path):
    run = TASK["runs"][0]
    out = node(tmp_path, r"""
import { taskView } from "@JS@/app/models/detail.js";
const TASK = """ + json.dumps(TASK) + r""";
const started = Date.parse(TASK.runs[0].started_at);
const view = taskView({ answer: TASK, status: null, permitted: true, now: new Date(started + 4 * 60000) });
console.log(JSON.stringify(view));
""")
    assert out["kind"] == "task" and "state" not in out and out["back"] is None
    assert out["task"]["id"] == str(TASK["task"]["id"]) and out["task"]["title"] == TASK["task"]["title"] and out["task"]["state"] == TASK["task"]["state"]
    assert out["task"]["held"] is None, "no held record in the status given"
    runs = out["task"]["runs"]
    assert len(runs) == len(TASK["runs"])
    assert runs[0]["number"] == run["id"] and runs[0]["skill"] == f"{run['skill']} {run['skill_version']}" and runs[0]["state"] == run["status"]
    assert runs[0]["duration"] == "for 4 min", "a run in progress shows the time so far"
    assert runs[0]["cost"] is None and runs[0]["failure"] is None and runs[0]["sentence"] is None and runs[0]["command"] is None, \
        "an unrecorded cost is unknown, and the read gives no command per run, so none is drawn"
    assert out["retry"] == {"permitted": True, "status": "idle"}


@needs_node
def test_a_failed_run_shows_the_failure_word_the_runtimes_sentence_its_duration_and_cost(tmp_path):
    task = failed_task()
    done = dict(TASK["runs"][0], status="ok", ending="done", duration_ms=(3 * 60 + 30) * 60000, cost_usd=1.26)
    out = node(tmp_path, r"""
import { runOf, durationWords, taskView } from "@JS@/app/models/detail.js";
const FAILED = """ + json.dumps(task) + r""";
const DONE = """ + json.dumps(done) + r""";
console.log(JSON.stringify({ failed: runOf(FAILED.runs[0], new Date()), done: runOf(DONE, new Date()),
  words: [durationWords(20000), durationWords(120000), durationWords(3 * 3600000), durationWords(null)],
  view: taskView({ id: FAILED.task.id, answer: FAILED, permitted: false, retry: { status: "refused", refusal: "No." }, now: new Date() }).retry }));
""")
    failed = out["failed"]
    assert failed["state"] == "failed" and failed["failure"] == "Timed out" and failed["ending"] is None
    assert failed["sentence"] == task["runs"][0]["error"], "the runtime's sentence as the run row stores it (activity REQ-46)"
    assert failed["duration"] == "30 min" and failed["cost"] == task["runs"][0]["cost_usd"]
    assert out["done"]["state"] == "done" and out["done"]["ending"] == "Done" and out["done"]["duration"] == "3 h 30 min" and out["done"]["sentence"] is None
    assert out["words"] == ["under a minute", "2 min", "3 h", None]
    assert out["view"] == {"permitted": False, "status": "refused", "refusal": "No."}


@needs_node
def test_a_held_ready_task_shows_the_reason_and_only_the_commands_the_runtime_gives(tmp_path):
    tid = TASK["task"]["id"]
    command = "run-next command of the fixture"
    held = [{"task_id": tid, "agent": TASK["task"]["agent"], "reason": "dispatch off", "next": command, "commands": []}]
    credential = [{"task_id": tid, "reason": "credential", "next": "The credential is in neither the environment nor the secret store.",
                   "commands": [{"name": "KEY", "command": "store KEY"}, {"name": "OTHER", "command": None}]}]
    turn = [{"task_id": tid, "reason": "agent at max_parallel", "next": None, "commands": []}]
    out = node(tmp_path, r"""
import { heldOf } from "@JS@/app/models/detail.js";
console.log(JSON.stringify({ off: heldOf({ held: """ + json.dumps(held) + r""" }, """ + str(tid) + r"""),
  credential: heldOf({ held: """ + json.dumps(credential) + r""" }, """ + str(tid) + r"""),
  turn: heldOf({ held: """ + json.dumps(turn) + r""" }, """ + str(tid) + r"""), other: heldOf({ held: """ + json.dumps(held) + r""" }, -1) }));
""")
    assert out["off"] == {"reason": "openhora is not starting tasks by itself now.", "commands": [{"label": "Run the next task from the terminal", "command": command}]}
    assert out["credential"]["reason"].endswith(credential[0]["next"]), "a credential's `next` is a sentence, said after the reason"
    assert out["credential"]["commands"] == [{"label": "Store KEY", "command": "store KEY"}], "a command the runtime does not give is never drawn"
    assert out["turn"] is None, "a task that only waits its turn is queued, not held (activity REQ-42)"
    assert out["other"] is None


@needs_node
def test_each_request_of_status_becomes_its_steps_with_their_agents_rooms_and_the_decisions_waiting(tmp_path):
    out = node(tmp_path, r"""
import { requestView } from "@JS@/app/models/detail.js";
const STATUS = """ + json.dumps(STATUS) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
console.log(JSON.stringify({ views: STATUS.requests.map((r) => requestView({ id: r.id, status: STATUS, agents: AGENTS })),
  missing: requestView({ id: 999999999, status: STATUS, agents: AGENTS }), unread: requestView({ id: STATUS.requests[0].id, status: null }) }));
""")
    for request, view in zip(STATUS["requests"], out["views"]):
        tasks = sorted(request["tasks"], key=lambda t: t["id"])
        own = {request["id"], *(t["id"] for t in tasks)}
        got = view["request"]
        assert "state" not in view and got["number"] == request["id"] and got["title"] == request["title"] and got["state"] == request["state"]
        assert got["total"] == len(tasks) and got["done"] == sum(t["state"] == "done" for t in tasks)
        assert got["waiting"] == sum(1 for d in STATUS["pending"] if d.get("task_id") in own), "the decisions open on the request or one of its tasks"
        assert [s["taskId"] for s in got["steps"]] == [str(t["id"]) for t in tasks] and [s["n"] for s in got["steps"]] == list(range(1, len(tasks) + 1))
        assert [s["agent"] for s in got["steps"]] == [shown(t["agent"]) for t in tasks]
        assert [s["state"] for s in got["steps"]] == [("waiting for you" if t["state"] == "waiting" else t["state"]) for t in tasks]
        running = next((t for t in tasks if t["state"] == "running"), None)
        assert got.get("room") == (area_name(running["agent"] or PLANNING) if running else None), "now in the room of its running step"
    assert out["missing"] is None, "a request status does not hold has no view: the mount says it (below)"
    assert out["unread"] is None, "nothing drawn before status answered"


@needs_node
def test_a_requests_detail_carries_the_model_and_the_language_chosen_for_it(tmp_path):
    row = {k: v for k, v in STATUS["requests"][0].items() if k not in ("model", "language")}
    cases = [{"model": "auto", "language": "en"}, {"model": "auto", "language": None}, {"model": None, "language": "pt-BR"},
             {"model": None, "language": None}, {}]
    status = {**STATUS, "requests": [{**row, "id": i + 1, **case} for i, case in enumerate(cases)]}
    out = node(tmp_path, r"""
import { requestView } from "@JS@/app/models/detail.js";
const STATUS = """ + json.dumps(status) + r""";
console.log(JSON.stringify(STATUS.requests.map((r) => requestView({ id: r.id, status: STATUS }).request)));
""")
    assert [r.get("chosen") for r in out] == ["Model: auto \u00b7 Language: en", "Model: auto", "Language: pt-BR", None, None]
    assert all("chosen" not in r for r in out[3:]), "no key when neither was chosen"


# --- the mount ------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_task_route_reads_the_task_and_status_and_opens_the_detail_in_the_drawer(tmp_path):
    tid = TASK["task"]["id"]
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/detail.js";
const frame = createDesktopFrame({ backdrop });
const m = mount(context(`#/p/${PID}/task/""" + str(tid) + r"""`, { frame }));
m.update(context(`#/p/${PID}/task/""" + str(tid) + r"""`, { frame }));
await settle();
m.update(context(`#/p/${PID}/task/""" + str(tid) + r"""`, { frame }));
const el = frame.overlay.children[0];
const shownNow = { place: frame.overlay.attrs.class, region: el.attrs["aria-label"], title: el.querySelector(".wb-blk-t-title") ? el.querySelector(".wb-blk-t-title").textContent : null,
  retry: Boolean(el.querySelector(".wb-blk-tk-retry")), runs: el.querySelectorAll(".wb-blk-tk-run").length };
el.querySelector(".wb-blk-icon-sm").click();
const afterClose = nav.slice();
m.dispose();
console.log(JSON.stringify({ shownNow, registered, writes: writes(), afterClose, released, gone: frame.overlay.children.length }));
""")
    assert out["shownNow"]["place"] == "wb-scr-overlay is-drawer" and out["shownNow"]["title"] == TASK["task"]["title"]
    assert out["shownNow"]["region"] == f"Task {tid}, {TASK['task']['state']}"
    assert out["shownNow"]["retry"] is False, "a running task offers no Retry"
    assert out["shownNow"]["runs"] == len(TASK["runs"])
    assert sorted(map(tuple, out["registered"])) == sorted([(PID, "status", PID), (PID, "task", PID, tid)]), "the task read and status, through the read cache"
    assert out["writes"] == [], "a read of the detail sends nothing"
    assert out["afterClose"] == [["close"]], "Close closes the detail to its parent route"
    assert sorted(map(tuple, out["released"])) == [(PID, "status"), (PID, "task")] and out["gone"] == 0, "the reads are let go and the drawer is emptied"



@needs_node
def test_a_task_opened_from_an_agents_drawer_shows_back_to_the_agent_and_back_and_escape_return_there(tmp_path):
    """B7: a task opened over another drawer content names it (`openTask`, the plan's section 2.3): its head shows "Back to <agent>", and Back and Escape
    go back to the drawer; the same task opened from a link has Close only, and Escape closes it to its parent route."""
    tid = TASK["task"]["id"]
    agent = AGENTS["agents"][0]["name"]
    out = node(tmp_path, prelude() + r"""
import { mount, openTask } from "@JS@/app/mount/detail.js";
const AGENT = """ + json.dumps(agent) + r""";
const HASH = `#/p/${PID}/task/""" + str(tid) + r"""`;
const DRAWER = routes.agentHash(PID, AGENT);
const frame = createDesktopFrame({ backdrop });
openTask(context(DRAWER, { frame }), PID, """ + str(tid) + r""", { name: AGENT, hash: DRAWER });
const opened = nav.slice();
nav.length = 0;
const m = mount(context(HASH, { frame }));
m.update(context(HASH, { frame }));
await settle();
m.update(context(HASH, { frame }));
const el = () => frame.overlay.children[0];
const backOf = () => (el().querySelector(".wb-blk-tk-back") ? el().querySelector(".wb-blk-tk-back").textContent : null);
const back = backOf();
el().querySelector(".wb-blk-tk-back").click();
const clicked = nav.slice();
nav.length = 0;
esc(el());
const escaped = nav.slice();
m.dispose();
// the same task from a link: no opener, Close only, and Escape closes it to the parent
nav.length = 0;
const plain = mount(context(HASH, { frame }));
plain.update(context(HASH, { frame }));
await settle();
plain.update(context(HASH, { frame }));
const linkBack = backOf();
esc(el());
console.log(JSON.stringify({ opened, back, clicked, escaped, linkBack, linkEscaped: nav.slice(), DRAWER, HASH }));
""")
    assert out["opened"] == [["go", out["HASH"]]], "openTask goes to the task's route"
    assert out["back"] == f"Back to {agent}", "the head names the drawer the task was opened from"
    assert out["clicked"] == [["replace", out["DRAWER"]]] and out["escaped"] == [["replace", out["DRAWER"]]], "Back and Escape return to the agent's drawer"
    assert out["linkBack"] is None and out["linkEscaped"] == [["close"]], "a task opened from a link shows Close only and Escape closes it"

@needs_node
def test_retry_sends_retry_with_no_body_and_a_refusal_is_drawn_under_the_button(tmp_path):
    task = failed_task()
    tid = task["task"]["id"]
    body = r"""
import { mount } from "@JS@/app/mount/detail.js";
const frame = createDesktopFrame({ backdrop });
const at = `#/p/${PID}/task/""" + str(tid) + r"""`;
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
frame.overlay.children[0].querySelector(".wb-blk-tk-retry").click();
await settle();
const el = frame.overlay.children[0];
console.log(JSON.stringify({ writes: writes(), nav, note: el.querySelector(".wb-blk-tk-body .wb-blk-note-text") ? el.querySelector(".wb-blk-tk-body .wb-blk-note-text").textContent : null }));
"""
    sent = node(tmp_path, prelude(task=task) + body)
    assert sent["writes"] == [["retry", PID, tid]], "one retry of the route's task, with the client's arguments only (activity REQ-50: no body)"
    assert ["reload"] in sent["nav"] and sent["note"] is None
    refused = node(tmp_path, prelude(task=task, failing={"retry": [409, "refused", "A run of this task is in progress."]}) + body)
    assert refused["writes"] == [["retry", PID, tid]] and refused["note"] == "A run of this task is in progress.", "the service's sentence under Retry (REQ-62)"


@needs_node
def test_a_stopped_task_offers_to_go_on_from_its_files_beside_retry_and_sends_the_choice(tmp_path):
    task = failed_task()
    tid = task["task"]["id"]
    task["task"].update(go_on={"files": 2}, note="It stopped. You can start it again from the beginning, or have it go on.")
    body = r"""
import { mount } from "@JS@/app/mount/detail.js";
const frame = createDesktopFrame({ backdrop });
const at = `#/p/${PID}/task/""" + str(tid) + r"""`;
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const names = el.querySelectorAll(".wb-blk-tk-actions .wb-blk-tk-retry").map((b) => b.textContent);
el.querySelector(".wb-blk-tk-go-on")?.click();
el.querySelector(".wb-blk-tk-retry").click();   // the first is being sent: nothing more goes out
await settle();
console.log(JSON.stringify({ names, writes: writes(), why: el.querySelectorAll(".wb-blk-tk-chosen").map((n) => n.textContent),
  note: el.querySelector(".wb-blk-tk-body .wb-blk-note-text") ? el.querySelector(".wb-blk-tk-body .wb-blk-note-text").textContent : null }));
"""
    sent = node(tmp_path, prelude(task=task) + body)
    assert sent["names"] == ["Retry", "Go on from the unfinished files"], "from zero stays the first choice"
    assert sent["writes"] == [["retry", PID, tid, {"body": {"go_on": True}}]] and sent["why"] == [task["task"]["note"]]
    refused = node(tmp_path, prelude(task=task, failing={"retry": [409, "refused", "Files this task was working on were changed in your project."]}) + body)
    assert refused["note"] == "Files this task was working on were changed in your project."
    del task["task"]["go_on"]
    plain = node(tmp_path, prelude(task=task) + body)
    assert plain["names"] == ["Retry"] and plain["why"] == [], "a task that left no files has Retry alone, as before"


@needs_node
def test_retry_withheld_by_the_pages_permissions_draws_the_line_and_sends_nothing(tmp_path):
    task = failed_task()
    tid = task["task"]["id"]
    out = node(tmp_path, prelude(task=task) + r"""
import { mount } from "@JS@/app/mount/detail.js";
const frame = createDesktopFrame({ backdrop });
const at = `#/p/${PID}/task/""" + str(tid) + r"""`;
const can = (op) => op !== "retry";
const m = mount(context(at, { frame, can }));
m.update(context(at, { frame, can }));
await settle();
m.update(context(at, { frame, can }));
const el = frame.overlay.children[0];
console.log(JSON.stringify({ button: Boolean(el.querySelector(".wb-blk-tk-retry")), line: el.querySelector(".wb-blk-tk-withheld") ? el.querySelector(".wb-blk-tk-withheld").textContent : null,
  writes: writes() }));
""")
    assert out["button"] is False and out["line"] == "The project's settings do not allow this on the page: retry." and out["writes"] == []


ABSENT = r"""
import { mount } from "@JS@/app/mount/detail.js";
const frame = createDesktopFrame({ backdrop });
const at = `#/p/${PID}/@WHAT@/424242`;
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const note = el.querySelector(".wb-blk-note-text");
console.log(JSON.stringify({ region: el.attrs["aria-label"], text: el.textContent, note: note ? note.textContent : null, alert: el.querySelector(".pui-error") !== null }));
"""


@needs_node
def test_a_task_that_does_not_exist_is_said_as_such(tmp_path):
    for status, word, sentence in ((409, "refused", "no task 424242"), (404, "not_found", "No such task.")):
        out = node(tmp_path, prelude(failing={"task": [status, word, sentence]}) + ABSENT.replace("@WHAT@", "task"))
        assert "There is no task #424242 in this project." in out["text"] and "could not be read" not in out["text"] + out["region"] and out["alert"] is False, out


@needs_node
def test_a_read_that_failed_is_not_said_as_absent(tmp_path):
    out = node(tmp_path, prelude(failing={"task": [500, "internal", "boom"]}) + ABSENT.replace("@WHAT@", "task"))
    assert out["region"] == "Task 424242" and out["note"] == "This could not be read." and "Try again" in out["text"] and "no task" not in out["text"]
    assert "boom" not in out["text"], "the service's words of its own failure are not drawn"


@needs_node
def test_a_request_the_status_does_not_hold_is_said_as_such(tmp_path):
    out = node(tmp_path, prelude() + ABSENT.replace("@WHAT@", "request"))
    assert "There is no request #424242 in this project." in out["text"] and "could not be read" not in out["text"] + out["region"] and out["alert"] is False, out
    out = node(tmp_path, prelude(failing={"status": [500, "internal", "boom"]}) + ABSENT.replace("@WHAT@", "request"))
    assert out["note"] == "This could not be read." and "no request" not in out["text"]


@needs_node
def test_a_request_route_draws_its_steps_and_links_on_a_computer_and_in_the_sheet_on_a_phone(tmp_path):
    request = next(r for r in STATUS["requests"] if r["tasks"])
    tasks = sorted(request["tasks"], key=lambda t: t["id"])
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/detail.js";
const at = `#/p/${PID}/request/""" + str(request["id"]) + r"""`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const links = el.querySelectorAll(".wb-blk-tk-link").map((a) => a.attrs.href);
const steps = el.querySelectorAll(".wb-blk-tk-step").map((a) => a.attrs.href);
const region = el.attrs["aria-label"];
const phone = createPhoneFrame({ backdrop });
const p = mount(context(at, { frame: phone, layout: "phone" }));
p.update(context(at, { frame: phone, layout: "phone" }));
await settle();
p.update(context(at, { frame: phone, layout: "phone" }));
const sheet = phone.shell.sheet.content();
console.log(JSON.stringify({ links, steps, region, registered, writes: writes(), sheet: sheet ? { name: sheet.name, holds: sheet.el.attrs["aria-label"] } : null }));
""")
    assert out["region"] == f"Request #{request['id']}, {request['state']}"
    assert out["steps"] == [f"#/p/{PID}/task/{t['id']}" for t in tasks], "each step opens its task's detail"
    assert out["links"] == [f"#/p/{PID}/inbox", f"#/p/{PID}/audit?request={request['id']}"], "the project's inbox and the audit screen on this request"
    assert (PID, "status", PID) in map(tuple, out["registered"]) and (PID, "agents", PID) in map(tuple, out["registered"])
    assert out["writes"] == []
    assert out["sheet"] == {"name": f"Request #{request['id']}", "holds": f"Request #{request['id']}, {request['state']}"}, "the sheet on a phone"


@needs_node
def test_the_shell_opens_a_requests_route_in_the_buildings_drawer(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    request = next(r for r in fixture("status")["requests"] if r["tasks"])
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/request/{request['id']}") + r"""
app.start();
await settle();
const s = app.state();
const drawer = one(".wb-scr-overlay");
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, place: drawer.attrs.class, title: drawer.querySelector(".wb-blk-t-title").textContent }));
""")
    assert out["base"] == "world" and out["overlay"] == "detail" and out["place"] == "wb-scr-overlay is-drawer"
    assert out["title"] == f"#{request['id']} · {request['title']}"


@needs_node
def test_a_task_or_a_request_of_a_project_whose_settings_wait_to_be_accepted_says_so_and_not_that_the_read_failed(tmp_path):
    refused = [412, "not_configured", "the configuration has no accepted hash", "openhora accept-config /a/path"]   # the service gives the command with it
    for what, read, name in (("task", "task", "Task 424242"), ("request", "status", "Request #424242")):
        out = node(tmp_path, prelude(failing={read: refused}) + ABSENT.replace("@WHAT@", what))
        assert out["note"] == "This project's settings wait to be accepted. Until then its agents do not work.", out
        assert out["region"] == name and out["alert"] is False and "could not be read" not in out["text"] and f"no {what}" not in out["text"], out


# --- #1155: a task or a request that ended "nothing to do" -------------------------------------------------------------------------------------------


@needs_node
def test_a_task_and_a_request_with_a_nothing_code_say_nothing_to_do_and_a_plain_cancelled_says_cancelled(tmp_path):
    ended = copy.deepcopy(TASK)
    ended["task"].update({"state": "cancelled", "nothing_code": "no_posts_planned", "note": "Nothing to do: no posts are planned for the week."})
    plain = copy.deepcopy(TASK)
    plain["task"].update({"state": "cancelled", "nothing_code": None, "note": "Stopped."})
    status = copy.deepcopy(STATUS)
    request = status["requests"][0]
    request.update({"state": "cancelled", "nothing_code": "no_posts_planned"})
    request["tasks"][0].update({"state": "cancelled", "nothing_code": "no_posts_planned"})
    request["tasks"][1].update({"state": "cancelled"})
    out = node(tmp_path, r"""
import { taskView, requestView } from "@JS@/app/models/detail.js";
const STATUS = """ + json.dumps(status) + r""";
const now = new Date();
const view = (answer) => taskView({ answer, permitted: true, now }).task;
console.log(JSON.stringify({ ended: view(""" + json.dumps(ended) + r"""), plain: view(""" + json.dumps(plain) + r"""),
  request: requestView({ id: STATUS.requests[0].id, status: STATUS }).request }));
""")
    assert (out["ended"]["state"], out["ended"]["note"]) == ("nothing to do", "Nothing to do: no posts are planned for the week.")
    assert out["plain"]["state"] == "cancelled" and "note" not in out["plain"], "an ordinary note stays where it was"
    assert out["request"]["state"] == "nothing to do"
    assert [s["state"] for s in out["request"]["steps"][:2]] == ["nothing to do", "cancelled"]


@needs_node
def test_a_request_that_did_work_and_had_one_step_with_nothing_to_do_is_headed_done(tmp_path):
    status = copy.deepcopy(STATUS)
    request = status["requests"][0]
    request.update({"state": "cancelled", "nothing_code": "no_posts_planned"})
    request["tasks"] = request["tasks"][:2]
    request["tasks"][0].update({"state": "done"})                                                   # the post was scheduled
    request["tasks"][1].update({"state": "cancelled", "nothing_code": "no_posts_planned"})          # the other step had nothing to do
    out = node(tmp_path, r"""
import { requestView } from "@JS@/app/models/detail.js";
const STATUS = """ + json.dumps(status) + r""";
console.log(JSON.stringify(requestView({ id: STATUS.requests[0].id, status: STATUS }).request));
""")
    assert out["state"] == "done" and out["done"] == 1
    assert [s["state"] for s in out["steps"]] == ["done", "nothing to do"], "the step keeps its own word"
