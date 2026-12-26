"""Tests that the page does not wait for the list of projects (PAGE-SPEED, #1510): with `GET /projects` held back or failing after it was read once, the
other reads are drawn and the reloads go on one after the other. The real modules
over a stand-in client; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_list_held.py
"""
from __future__ import annotations

import test_interface_app_reads as cache
from test_interface_app_reads import needs_node

HELD = r"""
const s = service();
const project = (id, accepted = true) => ({ id, name: id, config: { accepted }, permissions: { channel: "page", allowed: [] } });
s.versions = { [P]: { version: 1 } };
s.projects = [project(P)];
const real = globalThis.fetch;
let gate = null;              // held: the list waits on it
globalThis.fetch = async (url, options) => { if (url.endsWith("/projects") && gate) await gate; return real(url, options); };
const r = reads.createReads({ api });
const said = r.use({ project: P, read: "conversation" }, api.conversation, P);
await r.reload("start");
let free; const hold = () => { gate = new Promise((resolve) => { free = () => { gate = null; resolve(); }; }); };
const soon = (promise) => Promise.race([promise.then(() => true), new Promise((resolve) => setTimeout(() => resolve(false), 400))]);
"""


@needs_node
def test_a_reload_does_not_wait_for_the_list_and_the_next_one_runs(tmp_path):
    out = cache.run_node(tmp_path, HELD + r"""
hold();
const from = s.log.length;
const first = said.value.n;
const one = await soon(r.reload("write")), after = said.value.n;
const two = await soon(r.reload("write")), later = said.value.n;
const job = await soon(r.follow({ job: "9", project: P, state: "done" }));
const listsWhileHeld = asked(s, from)["/projects"] || 0;
s.projects = [project(P), project(Q)];
free();
await until(() => r.pending(Q) && r.pending(Q).loaded);
console.log(JSON.stringify({ one, two, job, grew: after > first && later > after, listsWhileHeld, names: r.projects().map((p) => p.id), pendingOfTheNew: Boolean(r.pending(Q)?.loaded), failure: r.failure() }));
""")
    assert out["one"] and out["two"] and out["job"] and out["grew"], "each reload read the conversation and ended while the list was held"
    assert out["names"] == [cache.P, cache.Q] and out["pendingOfTheNew"], "the list came late and a project new in it has its decisions read"
    assert out["listsWhileHeld"] == 0 and out["failure"] is None      # the stand-in logs a request when it lets it through


@needs_node
def test_a_list_that_fails_keeps_the_last_one_and_is_read_again_after_ten_seconds(tmp_path):
    out = cache.run_node(tmp_path, HELD + r"""
const kept = globalThis.fetch;
let answer = null;
globalThis.fetch = async (url, options) => (url.endsWith("/projects") && answer
  ? (s.log.push("/projects"), answer === "lost" ? Promise.reject(new TypeError("fetch failed")) : { ok: false, status: 500, json: async () => ({ error: "internal", message: "internal error" }), headers: { get: () => null } })
  : kept(url, options));
let at = 0; const due = [];
const watcher = r.watch({ hidden: () => false, now: () => at, setTimer: (fn, ms) => { const t = { fn, at: at + ms }; due.push(t); return t; }, clearTimer: (t) => { due.splice(due.indexOf(t), 1); } });
const pass = async (ms) => { const end = at + ms; for (;;) { const next = due.filter((t) => t.at <= end).sort((a, b) => a.at - b.at)[0]; if (!next) break; due.splice(due.indexOf(next), 1); at = next.at; next.fn(); await new Promise((f) => setTimeout(f, 20)); } at = end; };
await watcher.start();
answer = 500;
await r.reload("write"); await new Promise((f) => setTimeout(f, 20));
const refused = { names: r.projects().map((p) => p.id), failure: r.failure(), can: r.project(P) !== null };
answer = "lost";
await r.reload("write"); await new Promise((f) => setTimeout(f, 20));
const lost = { names: r.projects().map((p) => p.id), failure: r.failure()?.status };
answer = null;
let from = s.log.length; await pass(8000); const early = asked(s, from)["/projects"] || 0;
await pass(4000);
console.log(JSON.stringify({ refused, lost, early, again: asked(s, from)["/projects"] || 0, healed: r.failure() }));
""")
    assert out["refused"] == {"names": [cache.P], "failure": None, "can": True}
    assert out["lost"] == {"names": [cache.P], "failure": 0}
    assert out["early"] == 0 and out["again"] >= 1 and out["healed"] is None
