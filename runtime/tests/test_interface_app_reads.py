"""Tests of the new page's read cache (interface/js/app/reads.js, package A-5 of the new interface's plan): a generic registration (a mount passes the
client function and its arguments, and a read this module does not name works), one coalesced reload at a time, each read once per reload, a "change"
reload that reads again only the reads of the project whose `/versions` entry moved, the read-family path (G-5) behind its flag, `can()` from the
permissions of `GET /projects`, the jobs followed with `api.pollJob` to their end, the states a failed read leaves, and the watcher built over the cache.
No browser, no service, no model: Node runs the real module over the real client (`api.js`) and a stand-in `fetch` that answers like the service and
records every request.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_reads.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

JS = st.REPO / "interface" / "js"
READS = JS / "app" / "reads.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the module is tested only by its text")

P = "3f9a1c07d2b4"     # fictional project ids, 12 lower-case hex characters as the service gives them
Q = "7c21e0b9a4f6"
R = "b0d4e6f81a23"

# A stand-in for the service behind `fetch`: `/versions` and `/projects` answer the state the test sets, `/jobs/<id>` answers the job's next state,
# any other path answers `answers[path]` (a {status, body}, or "network" for no answer) or, by default, a body that names the path and the request's
# number, so that each read answers something new. `hold` is a promise every request waits on while it is set; `down` makes every request fail.
KIT = r"""
import { setToken } from "@JS@/token.js";
export const P = "@P@", Q = "@Q@", R = "@R@";
export function service() {
  const s = { log: [], versions: {}, projects: [], answers: {}, jobs: {}, hold: null, down: false };
  globalThis.fetch = async (url) => {
    const path = url.replace(/^\/api\/v1/, "");
    s.log.push(path);
    if (s.hold) await s.hold;
    let given;
    if (s.down) given = "network";
    else if (path === "/versions") given = { status: 200, body: { versions: JSON.parse(JSON.stringify(s.versions)) } };
    else if (path === "/projects") given = { status: 200, body: { projects: JSON.parse(JSON.stringify(s.projects)) } };
    else if (path.startsWith("/jobs/")) { const list = s.jobs[path.slice(6)]; given = { status: 200, body: list.length > 1 ? list.shift() : list[0] }; }
    else given = s.answers[path] ?? { status: 200, body: { path, n: s.log.length } };
    if (given === "network") throw new TypeError("fetch failed");
    return { ok: given.status < 300, status: given.status, json: async () => given.body, headers: { get: () => null } };
  };
  return s;
}
/** The paths asked since `from`, each with how many times. */
export function asked(s, from = 0) {
  const out = {};
  for (const path of s.log.slice(from)) out[path] = (out[path] || 0) + 1;
  return out;
}
/** Wait (at most about 2 s) until `test()` holds. */
export async function until(test) {
  for (let i = 0; i < 400 && !test(); i++) await new Promise((r) => setTimeout(r, 5));
  return test();
}
setToken("t".repeat(64));
export const api = await import("@JS@/api.js");
export const reads = await import("@JS@/app/reads.js");
"""


def run_node(tmp_path: Path, body: str) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node over the kit and return what it printed."""
    kit = KIT.replace("@JS@", JS.as_uri()).replace("@P@", P).replace("@Q@", Q).replace("@R@", R)
    (tmp_path / "kit.mjs").write_text(kit, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text('import { P, Q, R, service, asked, until, api, reads } from "./kit.mjs";\n' + body, encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def accepted(project: str, **more) -> dict:
    return {"id": project, "name": f"Project {project[:4]}", "config": {"sha256": "0" * 64, "accepted": True}, **more}


# --- the module's text ---------------------------------------------------------------------------------------------------------------------------


def test_the_module_is_type_checked_and_names_no_read_but_the_project_list_and_the_pending_decisions():
    text = READS.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n")
    imports = re.findall(r'^import .* from "([^"]+)";$', text, re.M)
    assert imports == ["../api.js", "../format.js", "../permissions.js", "../watch.js"], \
        "it reads through the client and keeps time through the watcher only; format.js gives it the words of a failed read"
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert set(re.findall(r"\bapi\.(?!js\b)(\w+)", code)) == {"versions", "projects", "pending", "pollJob"}, \
        "the module names no read of its own but the chrome's two, the signal and the job poll: a mount registers every other read"
    assert "flows" not in text and "connections" not in text, "the reads these tests register are not named by the module"
    for word in ("setInterval", "setTimeout", "document", "window", "sessionStorage", "localStorage", "innerHTML"):
        assert not re.search(rf"\b{word}\b", text), f"the cache has no {word}: no DOM, no storage, no timer of its own"
    assert re.search(r"^export const FAMILIES = false;", text, re.M), "the read-family path (G-5) is off until PS-G5 turns it on"


# --- registration -------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_mount_registers_a_read_the_module_does_not_name_and_two_registrations_of_it_share_one_read(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 3 } };
const r = reads.createReads();
const seen = [];
r.subscribe((changed) => seen.push(...changed));
const a = r.use({ project: P, read: "flows" }, api.flows, P);
const b = r.use({ project: P, read: "flows" }, api.flows, P);
const ready = [await a.ready, await b.ready];
const first = asked(s);
const mark = s.log.length;
await r.reload("screen");
const whileHeld = asked(s, mark)[`/projects/${P}/flows`] || 0;
a.release();
const mark2 = s.log.length;
await r.reload("screen");
const afterOne = asked(s, mark2)[`/projects/${P}/flows`] || 0;
b.release();
const mark3 = s.log.length;
await r.reload("screen");
const afterBoth = asked(s, mark3)[`/projects/${P}/flows`] || 0;
console.log(JSON.stringify({ ids: [a.id, b.id], key: [a.project, a.read], ready, first, value: a.value, state: b.state(), notified: seen.includes(a.id),
  whileHeld, afterOne, afterBoth }));
""")
    assert out["ids"][0] == out["ids"][1] and out["key"] == [P, "flows"]
    assert out["ready"] == [True, True]
    assert out["first"] == {f"/projects/{P}/flows": 1}, "the registration reads at once, and the second registration of the same read asks nothing"
    assert out["value"]["path"] == f"/projects/{P}/flows" and out["state"]["loaded"] is True and out["state"]["error"] is None
    assert out["notified"], "the listeners hear of a read that answered"
    assert (out["whileHeld"], out["afterOne"], out["afterBoth"]) == (1, 1, 0), "a read is reloaded while anyone holds it, and never once released"


@needs_node
def test_a_peek_gives_a_held_or_parked_answer_and_reads_nothing_even_after_the_projects_mark_moved(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 3 } };
const r = reads.createReads();
const key = { project: P, read: "flows" };
const none = r.peek(key, P);
r.prefetch(key, api.flows, P);
await new Promise((resolve) => setTimeout(resolve, 30));
const mark = s.log.length;
const parked = r.peek(key, P);
s.versions = { [P]: { version: 4 } };
await r.reload("change");
const later = r.peek(key, P);
console.log(JSON.stringify({ none, parked, later, asked: asked(s, mark), bad: r.peek({}) }));
""")
    assert out["none"] is None and out["bad"] is None, "nothing cached, nothing to peek"
    assert out["parked"]["loaded"] is True and out["parked"]["value"]["path"] == f"/projects/{P}/flows", "a prefetched answer is peeked, parked or not"
    assert f"/projects/{P}/flows" not in out["asked"], "peeking and a later change of the mark ask nothing of a parked read (R2-m11)"
    assert out["later"] is not None


# --- the reload ---------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_reloads_run_one_at_a_time_and_the_calls_made_meanwhile_share_one_more(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
const r = reads.createReads();
let open;
s.hold = new Promise((resolve) => { open = resolve; });
const one = r.reload("screen");
const two = r.reload("screen");
const three = r.reload("write");
const joined = r.reload.join("screen");
s.hold = null;
open();
const results = await Promise.all([one, two, three, joined]);
console.log(JSON.stringify({ results, sameQueued: two === three && three === joined, firstAlone: one !== two, versions: asked(s)["/versions"], reloads: r.reloads() }));
""")
    assert out["results"] == [True, True, True, True]
    assert out["firstAlone"] and out["sameQueued"], "the calls made while a reload runs get the promise of the one queued after it"
    assert out["versions"] == 2 and out["reloads"] == 2, "three calls and a join during one reload make one more reload, not three"


@needs_node
def test_a_reload_reads_each_registered_read_once_and_the_pending_decisions_of_every_accepted_project(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = @PROJECTS@;
s.versions = { [P]: { version: 1 }, [Q]: { version: 7 }, [R]: { error: "not_configured" } };
const r = reads.createReads();
await r.reload("start");
const handles = [r.use({ project: P, read: "agents" }, api.agents, P), r.use({ project: Q, read: "agents" }, api.agents, Q),
  r.use({ project: P, read: "status" }, api.status, P), r.use({ project: Q, read: "costs" }, api.costs, Q, { since: "2026-12-01" })];
await Promise.all(handles.map((h) => h.ready));
const mark = s.log.length;
const ok = await r.reload("safety");
console.log(JSON.stringify({ ok, asked: asked(s, mark), pendingP: r.pending(P).loaded, pendingR: r.pending(R) }));
""".replace("@PROJECTS@", json.dumps([accepted(P), accepted(Q), {"id": R, "name": "Project b0d4", "config": {"sha256": "1" * 64, "accepted": False}}])))
    assert out["ok"] is True
    assert out["asked"] == {
        "/versions": 1, "/projects": 1, f"/projects/{P}/agents": 1, f"/projects/{Q}/agents": 1, f"/projects/{P}/status": 1,
        f"/projects/{Q}/costs?since=2026-12-01": 1, f"/projects/{P}/pending": 1, f"/projects/{Q}/pending": 1,
    }, "one read of each per reload, and no pending read of a project listed as not accepted"
    assert out["pendingP"] is True and out["pendingR"] is None


@needs_node
def test_a_moved_number_reads_again_only_that_projects_reads_and_the_project_list(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = @PROJECTS@;
s.versions = { [P]: { version: 1 }, [Q]: { version: 1 } };
const r = reads.createReads();
const handles = [r.use({ project: P, read: "agents" }, api.agents, P), r.use({ project: Q, read: "agents" }, api.agents, Q),
  r.use({ project: P, read: "status" }, api.status, P), r.use({ project: null, read: "service-wide" }, api.connections, Q)];
await r.reload("start");
await Promise.all(handles.map((h) => h.ready));
s.versions[P].version = 2;
let mark = s.log.length;
await r.reload("change");
const moved = asked(s, mark);
mark = s.log.length;
await r.reload("change");
const still = asked(s, mark);
s.versions[Q] = { error: "not_configured" };
mark = s.log.length;
await r.reload("change");
const toWord = asked(s, mark);
mark = s.log.length;
await r.reload("change");
const wordStays = asked(s, mark);
console.log(JSON.stringify({ moved, still, toWord, wordStays }));
""".replace("@PROJECTS@", json.dumps([accepted(P), accepted(Q)])))
    assert out["moved"] == {"/versions": 1, "/projects": 1, f"/projects/{Q}/connections": 1, f"/projects/{P}/agents": 1, f"/projects/{P}/status": 1,
                            f"/projects/{P}/pending": 1}, "v1: every read of the moved project, the cross-project reads, nothing of the other"
    assert out["still"] == {"/versions": 1}, "nothing moved: nothing is read again"
    assert out["toWord"] == {"/versions": 1, "/projects": 1, f"/projects/{Q}/connections": 1, f"/projects/{Q}/agents": 1, f"/projects/{Q}/pending": 1}, \
        "a number that becomes an error word reloads that project's reads (decision 33)"
    assert out["wordStays"] == {"/versions": 1}, "nothing while the word stays"


@needs_node
def test_the_read_families_narrow_a_change_only_behind_their_flag(tmp_path):
    out = run_node(tmp_path, r"""
const FAM = { tasks: 4, decisions: 2, costs: 9, profiles: 1, messages: 0 };
async function scenario(families) {
  const s = service();
  s.projects = [{ id: P, name: "North", config: { accepted: true } }];
  s.versions = { [P]: { version: 1, changed_at: "2026-12-19T10:00:00Z", families: { ...FAM }, day: "2026-12-19" } };
  const r = families === undefined ? reads.createReads() : reads.createReads({ families });
  const handles = [r.use({ project: P, read: "agents" }, api.agents, P), r.use({ project: P, read: "status" }, api.status, P),
    r.use({ project: P, read: "flows" }, api.flows, P), r.use({ project: P, read: "live" }, api.connections, P)];
  await r.reload("start");
  await Promise.all(handles.map((h) => h.ready));
  const steps = {};
  const step = async (name, change, reason = "change") => {
    change(s.versions[P]);
    const mark = s.log.length;
    await r.reload(reason);
    steps[name] = Object.keys(asked(s, mark)).filter((p) => p !== "/versions").map((p) => p.replace(`/projects/${P}/`, "").replace("connections", "live")).sort();
  };
  await step("costs", (v) => { v.version = 2; v.families.costs = 10; });
  await step("day", (v) => { v.day = "2026-12-20"; });
  await step("bare", (v) => { v.version = 3; });
  await step("decisions", (v) => { v.version = 4; v.families.decisions = 3; });
  await step("word", (v) => { delete v.version; delete v.families; delete v.day; v.error = "not_configured"; });
  await step("back", (v) => { delete v.error; Object.assign(v, { version: 5, families: { ...FAM }, day: "2026-12-20" }); });
  await step("safety", () => {}, "safety");
  return steps;
}
const keys = { v1: reads.signalKey({ versions: { [P]: { version: 1, families: FAM, day: "2026-12-19" } } }),
  v1Day: reads.signalKey({ versions: { [P]: { version: 1, families: FAM, day: "2026-12-20" } } }),
  famDay: reads.signalKey({ versions: { [P]: { version: 1, families: FAM, day: "2026-12-20" } } }, true),
  fam: reads.signalKey({ versions: { [P]: { version: 1, families: FAM, day: "2026-12-19" } } }, true) };
console.log(JSON.stringify({ flag: reads.FAMILIES, off: await scenario(undefined), on: await scenario(true), keys, marks: reads.READ_FAMILIES }));
""")
    everything = ["agents", "flows", "pending", "status"]
    assert out["flag"] is False
    off = out["off"]
    assert off["costs"] == ["/projects", *everything] and off["bare"] == ["/projects", *everything] and off["decisions"] == ["/projects", *everything], \
        "with the flag off (v1), a moved number reloads every read of the project, whatever family moved"
    assert off["day"] == [], "v1 compares the numbers only: a day turning waits for the safety reload"
    on = out["on"]
    assert on["costs"] == ["/projects", "agents", "flows"], "families: the reads that name `costs`, and the read missing from the map, and no other"
    assert on["day"] == ["agents"], "families: a day turning reloads the reads that count by day alone (EDGE-38)"
    assert on["bare"] == ["/projects", "flows"], "families: a global move with no family moved reloads no mapped read (decision 35), only the unmapped"
    assert on["decisions"] == ["/projects", "agents", "flows", "pending", "status"]
    assert on["word"] == ["/projects", *everything] and on["back"] == ["/projects", *everything], \
        "an entry that goes to or from an error word reloads every read of the project (decision 33)"
    for steps in (off, on):
        assert all("live" not in s for name, s in steps.items() if name != "safety"), "a `never` read is not driven by /versions"
        assert steps["safety"] == ["/projects", "agents", "flows", "live", "pending", "status"], "the safety reload reads everything, `never` included"
    keys = out["keys"]
    assert keys["v1"] == keys["v1Day"] and keys["fam"] != keys["famDay"], "the signal holds the families and the day only on the family path"
    assert out["marks"]["live"] == "never" and out["marks"]["pending"] == ["decisions"] and "day" in out["marks"]["agents"]


# --- permissions --------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_can_answers_from_the_permissions_of_the_project_list(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = @PROJECTS@;
s.versions = { [P]: { version: 1 }, [Q]: { version: 1 } };
const r = reads.createReads();
const before = r.can(P, "retry");
await r.reload("start");
console.log(JSON.stringify({ before, answers: [r.can(P, "retry"), r.can(P, "say"), r.can(P, "approve"), r.can(P, "approve", "plan"), r.can(P, "approve", "effect"),
  r.can(Q, "say"), r.can(R, "say")], project: r.project(P) && r.project(P).id, unknown: r.project(R), listed: r.projects().map((p) => p.id) }));
""".replace("@PROJECTS@", json.dumps([accepted(P, permissions={"channel": "page", "allowed": ["retry", "approve:plan"]}), accepted(Q, permissions=None)])))
    assert out["before"] is False, "nothing is allowed before the project list is read"
    assert out["answers"] == [True, False, True, True, False, True, False], \
        "the list decides; a null list (not accepted) allows what the service will refuse with its command; an unlisted project allows nothing"
    assert out["project"] == P and out["unknown"] is None and out["listed"] == [P, Q]


# --- jobs ---------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_job_is_polled_to_its_end_and_then_one_reload_reads_what_it_wrote(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
s.jobs.j1 = [{ job: "j1", op: "say", project: P, state: "running" }, { job: "j1", op: "say", project: P, state: "done", result: { line: 4 } }];
const r = reads.createReads();
await r.reload("start");
const updates = [];
const heard = [];
r.subscribe((changed) => heard.push(...changed));
const reloadsBefore = r.reloads();
const following = r.follow({ job: "j1", op: "say", project: P, state: "running" }, { every: 200, onUpdate: (j) => updates.push(j.state) });
const during = { mine: r.jobs(P).map((j) => j.job), other: r.jobs(Q).length };
const last = await following;
const order = s.log.filter((p) => p === "/jobs/j1" || p === "/versions");
const mark = s.log.length;
const already = await r.follow({ job: "j2", project: P, state: "done", result: {} });
console.log(JSON.stringify({ during, last, updates, after: r.jobs().length, order, reloads: r.reloads() - reloadsBefore, heard: heard.includes("job:j1"),
  already: already.state, alreadyAsked: asked(s, mark) }));
""")
    assert out["during"] == {"mine": ["j1"], "other": 0}, "a job followed is listed under its project while it runs"
    assert out["last"]["state"] == "done" and out["last"]["result"] == {"line": 4}
    assert out["updates"] == ["running", "done"] and out["after"] == 0 and out["heard"]
    assert out["order"][-3:] == ["/jobs/j1", "/jobs/j1", "/versions"], "the reload comes after the job's last poll, so it reads what the job wrote"
    assert out["reloads"] == 2 and out["already"] == "done"
    assert "/jobs/j2" not in out["alreadyAsked"] and out["alreadyAsked"]["/versions"] == 1, "a job already done is not asked again; its reload still runs"


# --- failures -----------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_failed_read_keeps_the_last_answer_and_only_a_lost_connection_or_a_failure_of_the_service_fails_the_reload(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
const r = reads.createReads();
const status = r.use({ project: P, read: "status" }, api.status, P);
await r.reload("start");
const first = status.value;
const out = {};
const path = `/projects/${P}/status`;
s.answers[path] = { status: 412, body: { error: "not_configured", message: "The configuration is not accepted.", next: "openhora accept-config" } };
out.notAccepted = { ok: await r.reload("safety"), state: status.state(), kept: JSON.stringify(status.value) === JSON.stringify(first) };
s.answers[path] = { status: 404, body: { error: "not_found", message: "no such route" } };
out.missing = { ok: await r.reload("safety"), word: status.state().error.word };
s.answers[path] = { status: 400, body: { error: "usage", message: "no such agent" } };
out.usage = { ok: await r.reload("safety"), word: status.state().error.word, failure: r.failure() };
s.answers[path] = { status: 409, body: { error: "refused", message: "busy reading" } };
out.conflict = { ok: await r.reload("safety"), word: status.state().error.word, failure: r.failure() };
s.answers[path] = { status: 429, body: { error: "busy", message: "too many" } };
out.busy = { ok: await r.reload("safety"), word: status.state().error.word };
s.answers[path] = { status: 500, body: { error: "internal", message: "it broke" } };
out.refused = { ok: await r.reload("safety"), word: status.state().error.word, failure: r.failure() };
s.down = true;
out.down = { ok: await r.reload("safety"), failure: r.failure(), kept: JSON.stringify(status.value) === JSON.stringify(first) };
s.down = false;
s.answers[path] = { status: 200, body: { requests: [] } };
out.back = { ok: await r.reload("recovered"), failure: r.failure(), state: status.state() };
console.log(JSON.stringify(out));
""")
    na = out["notAccepted"]
    assert na["ok"] is True and na["kept"] is True, "a 412 is a state the page draws: the reload is done and the last answer stays"
    assert na["state"]["error"] == {"status": 412, "word": "not_configured", "message": "The configuration is not accepted.", "next": "openhora accept-config"}
    assert out["missing"] == {"ok": True, "word": "not_found"}, "a read an older service lacks draws its not-available state"
    assert out["usage"] == {"ok": True, "word": "usage", "failure": None}, \
        "a 400 (an agent the configuration no longer holds) is an answer the page draws: one refused read does not fail the whole reload (B5)"
    assert out["conflict"] == {"ok": True, "word": "refused", "failure": None}, "a 409 too: reading again only repeats it"
    assert out["busy"] == {"ok": False, "word": "busy"}, "a 429 fails the reload: a later read may pass"
    assert out["refused"] == {"ok": False, "word": "internal", "failure": None}, "a failure of the service fails the reload; the service was reached"
    assert out["down"]["ok"] is False and out["down"]["kept"] is True
    assert out["down"]["failure"]["status"] == 0 and out["down"]["failure"]["word"] == "network", "the band reads that the service could not be reached"
    assert out["back"] == {"ok": True, "failure": None, "state": {"value": {"requests": []}, "error": None, "loaded": True}}


@needs_node
def test_a_reload_in_flight_when_the_page_stops_changes_nothing(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
const r = reads.createReads();
const h = r.use({ project: P, read: "agents" }, api.agents, P);
await h.ready;
const before = JSON.stringify(h.value);
let open;
s.hold = new Promise((resolve) => { open = resolve; });
const going = r.reload("screen");
r.stop();
s.hold = null;
open();
console.log(JSON.stringify({ ok: await going, same: JSON.stringify(h.value) === before }));
""")
    assert out == {"ok": False, "same": True}


# --- the watcher --------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_watcher_built_over_the_cache_reloads_the_moved_project_and_is_rebased_by_each_reload(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }, { id: Q, name: "South", config: { accepted: true } }];
s.versions = { [P]: { version: 1 }, [Q]: { version: 1 } };
const r = reads.createReads();
const handles = [r.use({ project: P, read: "agents" }, api.agents, P), r.use({ project: Q, read: "agents" }, api.agents, Q)];
let clock = 0;
const timers = [];
const w = r.watch({ hidden: () => false, setTimer: (fn, ms) => { timers.push({ fn, ms }); return timers.length; }, clearTimer: () => {}, now: () => clock });
await w.start();
await r.reload("start");
await Promise.all(handles.map((h) => h.ready));
const tick = async () => { const n = r.reloads(); const mark = s.log.length; clock += 1000; timers.pop().fn(); await until(() => timers.length > 0 && s.log.length > mark && (r.reloads() > n || s.log.length - mark === 1)); await new Promise((res) => setTimeout(res, 20)); return { asked: asked(s, mark), reloads: r.reloads() - n }; };
const quiet = await tick();
s.versions[Q].version = 2;
const moved = await tick();
const after = await tick();
r.stop();
console.log(JSON.stringify({ quiet, moved, after, every: timers.length ? timers[timers.length - 1].ms : null }));
""")
    assert out["quiet"] == {"asked": {"/versions": 1}, "reloads": 0}, "nothing moved: one read of the signal and no reload"
    assert out["moved"]["reloads"] == 1
    assert out["moved"]["asked"] == {"/versions": 2, "/projects": 1, f"/projects/{Q}/agents": 1, f"/projects/{Q}/pending": 1}, \
        "the watcher's change reloads the moved project's reads alone"
    assert out["after"] == {"asked": {"/versions": 1}, "reloads": 0}, "the reload rebased the watcher: the same change is not read twice"
    assert out["every"] == 1000


@needs_node
@pytest.mark.parametrize("first", [True, False], ids=["first-read", "later-read"])
def test_a_list_that_answers_a_project_late_is_read_again_after_the_retry_time(tmp_path, first):
    """A `late` entry is the project as it was last read (SERVICE-STARTS): it is not left drawn until the safety net."""
    out = run_node(tmp_path, r"""
const s = service();
const LATE = [{ id: P, name: "North", config: { accepted: true }, late: true }];
const NOW = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
s.projects = """ + ("LATE" if first else "NOW") + r""";
const r = reads.createReads();
const timers = [];
const w = r.watch({ hidden: () => false, setTimer: (fn, ms) => { timers.push({ fn, ms }); return timers.length; }, clearTimer: () => {}, now: () => 0 });
await w.start();
await r.reload("start");
if (""" + json.dumps(not first) + r""") { s.projects = LATE; s.versions[P].version = 2; await r.reload("change"); }
const wait = () => new Promise((res) => setTimeout(res, 40));
await wait();
const after = timers.filter((t) => t.ms === 10000).length;
s.projects = NOW;
const mark = s.log.length;
timers.splice(timers.findIndex((t) => t.ms === 10000), 1)[0].fn();
await wait();
r.stop();
console.log(JSON.stringify({ after, again: asked(s, mark)["/projects"] || 0, late: r.projects()[0].late === true, pace: Math.min(...timers.map((t) => t.ms)) }));
""")
    assert out == {"after": 1, "again": 1, "late": False, "pace": 1000}


@needs_node
def test_the_first_load_asks_the_change_signal_once(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
s.versions = { [P]: { version: 1 } };
const r = reads.createReads();
const watching = r.watch({ hidden: () => false, setTimer: () => 1, clearTimer: () => {}, now: () => 0 });
await watching.start();
await r.reload("start");
const first = asked(s)["/versions"];
await r.reload("start");
console.log(JSON.stringify({ first, next: asked(s)["/versions"] }));
watching.stop();
""")
    assert out == {"first": 1, "next": 2}, "a locked store holds each signal for seconds: one load asks once"
