"""The activity driver of the page's mock world (interface/js/mocks/world-activity.js, WP-12).

What is checked, under Node over the real world (no browser, no service, no model):
  - nothing moves before a beat has passed, and one beat moves one project's agent through queued, working, waiting and idle;
  - a steps, agent messages, a review wait and its release, and on every second cycle a failed run appear in the answers, in their shapes;
  - the same clock gives the same world; a long absence plays at most CATCH_UP beats and never touches the world's own rows;
  - the person's change wins over a beat; reset restarts the driver and setActivity(false) stops it;
  - the page's client (api.js over mocks/index.js) runs the driver only while `versions` is mocked, and never once its line is deleted;
  - the driver is off in the test session and in the demo, and it keeps no timer of its own.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_mock_activity.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_interface_mocks import SHAPES, check_shape, skeleton_of

REPO = Path(__file__).resolve().parents[2]
JS = REPO / "interface" / "js"
ACTIVITY = JS / "mocks" / "world-activity.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

PRELUDE = r"""
const JS = "@JS@";
const { createWorld } = await import(`${JS}/mocks/world.js`);
let T = Date.parse("2027-03-10T09:00:00Z");
const clock = () => T;
const world = createWorld({ now: clock, later: () => 0, cancelLater: () => {} });
const off = createWorld({ now: clock, later: () => 0, cancelLater: () => {}, activity: false });
const versions = (w = world) => w.handle("GET", "/api/v1/versions");
const at = async (ms, w = world) => { T += ms; await versions(w); };
const snap = (w = world) => w.dump();
const out = {};
"""


def run_js(tmp_path: Path, body: str, env_extra: dict = None, prelude: str = PRELUDE) -> dict:
    script = tmp_path / "activity.mjs"
    script.write_text((prelude + body + "\nconsole.log(JSON.stringify(out));\n").replace("@JS@", JS.as_uri()), encoding="utf-8")
    env = dict(os.environ)
    env.pop("OPENHORA_MOCKS", None)
    env.pop("OPENHORA_MOCK_ACTIVITY", None)
    env.update(env_extra or {})
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def driven_ids(snapshot: dict, pid: str) -> list:
    return sorted(int(key.split(":")[1]) for key in snapshot["projects"][pid]["gap"]["driven"])


# --- the cycle, in the answers ----------------------------------------------------------------------------------------------------------------


@needs_node
def test_nothing_moves_before_time_passes_and_one_beat_moves_one_project(tmp_path):
    body = """
await versions();
let d = await snap();
const [A, B] = Object.keys(d.projects);
out.quiet = d.projects[A].tasks.some((t) => t.id >= 9000) || d.projects[B].tasks.some((t) => t.id >= 9000);
const v0 = { a: d.projects[A].version, b: d.projects[B].version };
await at(6000);
d = await snap();
const p = d.projects[A];
out.first = p.tasks.filter((t) => t.id >= 9000).map((t) => [t.id, t.state, t.agent]);
out.chain = p.gap.chains.filter((c) => c.id >= 9000).map((c) => c.id);
out.msg = p.gap.messages.filter((m) => m.id >= 9000).map((m) => [m.id, m.kind, m.sender, m.receiver]);
out.dv = { a: p.version - v0.a, b: d.projects[B].version - v0.b };
out.area = p.agents.filter((a) => a.name !== "planning").map((a) => a.name);
out.onB = d.projects[B].tasks.some((t) => t.id >= 9000);
"""
    got = run_js(tmp_path, body)
    assert got["quiet"] is False
    worker = got["area"][0]
    assert got["first"] == [[9000, "planned", None], [9001, "ready", worker]]
    assert got["chain"] == [9000]
    assert got["msg"] == [[9001, "request", "planning", worker]]
    assert got["dv"] == {"a": 1, "b": 0}
    assert got["onB"] is False


@needs_node
def test_a_full_cycle_runs_the_agent_through_working_waiting_and_idle(tmp_path):
    body = """
await versions();
const pid = Object.keys((await snap()).projects)[0];
const states = [];
let worker = null;
for (let i = 0; i < 8; i += 1) {
  await at(6000);
  const r = (await world.handle("GET", `/api/v1/projects/${pid}/agent-states`)).body;
  if (worker === null) worker = r.agents.find((a) => a.agent !== "planning").agent;
  states.push(r.agents.find((a) => a.agent === worker).state);
  if (i === 2) out.doing = (await world.handle("GET", `/api/v1/projects/${pid}/doing-now`)).body.events.filter((e) => e.agent === worker).map((e) => e.kind);
  if (i === 4) out.messages = (await world.handle("GET", `/api/v1/projects/${pid}/agent-messages`)).body.messages.filter((m) => m.id >= 9000).map((m) => [m.id, m.kind, m.answers]);
  if (i === 5) out.open5 = (await world.handle("GET", `/api/v1/projects/${pid}/pending`)).body.pending.filter((p) => p.id >= 9000).map((p) => [p.id, p.kind]);
  if (i === 6) out.open6 = (await world.handle("GET", `/api/v1/projects/${pid}/pending`)).body.pending.filter((p) => p.id >= 9000).map((p) => p.id);
}
out.states = states;
"""
    got = run_js(tmp_path, body)
    assert got["states"] == ["queued", "working", "working", "working", "working", "waiting", "idle", "idle"]
    assert {"reading", "writing"} <= set(got["doing"])
    assert got["messages"] == [[9003, "delivery", 9002], [9002, "question", None], [9001, "request", None]]
    assert got["open5"] == [[9001, "review"]]
    assert got["open6"] == []


@needs_node
def test_every_second_cycle_ends_with_a_failed_run(tmp_path):
    body = """
await versions();
const [A, B] = Object.keys((await snap()).projects);
for (let i = 0; i < 16; i += 1) await at(6000);
const d = await snap();
out.a = { tasks: d.projects[A].tasks.filter((t) => t.id >= 9000).map((t) => t.id) };
out.b = {
  failed: d.projects[B].tasks.filter((t) => t.id >= 9000 && t.state === "failed").map((t) => t.id),
  run: d.projects[B].runs.filter((r) => r.id === 9012).map((r) => [r.status, r.failure]),
};
const status = (await world.handle("GET", `/api/v1/projects/${B}/status`)).body;
out.status = JSON.stringify(status).includes('"id":9012');
"""
    got = run_js(tmp_path, body)
    assert 9002 not in got["a"]["tasks"]
    assert got["b"]["failed"] == [9012]
    assert got["b"]["run"] == [["failed", "adapter"]]
    assert got["status"] is True


@needs_node
def test_the_same_clock_gives_the_same_world(tmp_path):
    body2 = """
const a = createWorld({ now: clock, later: () => 0, cancelLater: () => {} });
const b = createWorld({ now: clock, later: () => 0, cancelLater: () => {} });
await versions(a); await versions(b);
for (let i = 0; i < 12; i += 1) { T += 6000; await versions(a); await versions(b); }
out.same = JSON.stringify(await snap(a)) === JSON.stringify(await snap(b));
"""
    got2 = run_js(tmp_path, body2)
    assert got2["same"] is True


@needs_node
def test_a_long_absence_plays_at_most_one_cycle_and_never_touches_the_worlds_own_rows(tmp_path):
    body = """
await versions();
let d = await snap();
const [A] = Object.keys(d.projects);
const own = (x) => JSON.stringify({
  tasks: x.projects[A].tasks.filter((t) => t.id < 9000), runs: x.projects[A].runs.filter((r) => r.id < 9000),
  pending: x.projects[A].pending.filter((p) => p.id < 9000), messages: x.projects[A].gap.messages.filter((m) => m.id < 9000),
  next: x.projects[A].next,
});
out.before = own(d);
await at(600000);
d = await snap();
out.after = own(d);
out.driven = d.projects[A].gap.driven;
out.ids = d.projects[A].tasks.filter((t) => t.id >= 9000).map((t) => t.id);
"""
    got = run_js(tmp_path, body)
    assert got["before"] == got["after"]
    # 600 s of the clock: beat 99 is the last due; CATCH_UP plays beats 92..99, which are cycle 11 (beats 4..7) and cycle 12 (beats 0..3)
    assert got["ids"] == [9120, 9121]


@needs_node
def test_the_driven_rows_stay_bounded_over_a_hundred_cycles(tmp_path):
    body = """
const BEATS = 8; // world-activity.js:21
await versions();                              // the origin: nothing is due yet
const count = (d) => Object.fromEntries(Object.entries(d.projects).map(([k, P]) => [k, {
  tasks: P.tasks.filter((x) => x.id >= 9000).length, runs: P.runs.filter((x) => x.id >= 9000).length,
  pending: P.pending.filter((x) => x.id >= 9000).length, messages: (P.gap.messages || []).filter((x) => x.id >= 9000).length,
  chains: (P.gap.chains || []).filter((x) => x.id >= 9000).length, steps: (P.gap.steps || []).filter((x) => x.task >= 9000).length,
  driven: (P.gap.driven || []).length }]));
for (let k = 1; k <= 97 * BEATS; k += 1) {
  T += 6000; await versions();                 // after k steps, beats 0 to k - 1 are played
  if (k === 49 * BEATS) out.first = count(await snap());    // cycles 0 to 48 complete
}
out.second = count(await snap());                            // cycles 0 to 96 complete
"""
    got = run_js(tmp_path, body)
    assert got["first"] == got["second"], "the rows the driver adds do not grow with the cycles"
    assert any(v > 0 for P in got["first"].values() for v in P.values()), "the driver ran"


@needs_node
def test_a_beat_that_throws_turns_the_driver_off_and_the_world_still_answers(tmp_path):
    body = """
const { createActivity, BEAT_MS } = await import(`${JS}/mocks/world-activity.js`);
const driver = createActivity();
const bad = new Proxy({}, { get() { throw new Error("a bad row"); } });
const state = { projects: { x: bad } };
let touched = 0;
const ctx = { now: () => T };
driver.play(ctx, state, () => { touched += 1; });            // the origin
T += 2 * BEAT_MS;
try { driver.play(ctx, state, () => { touched += 1; }); out.threw = false; } catch { out.threw = true; }
out.on = driver.on;
T += 2 * BEAT_MS;
driver.play(ctx, state, () => { touched += 1; });
out.touched = touched;
out.status = (await versions()).status;
"""
    got = run_js(tmp_path, body)
    assert got["threw"] is False and got["on"] is False and got["touched"] == 0
    assert got["status"] == 200


@needs_node
def test_the_persons_change_wins(tmp_path):
    body = """
await versions();
const pid = Object.keys((await snap()).projects)[0];
await at(6000);
await world.handle("POST", `/api/v1/projects/${pid}/requests/9000/cancel`, new URLSearchParams(), {});
for (let i = 0; i < 7; i += 1) await at(6000);
const d = await snap();
const p = d.projects[pid];
out.child = p.tasks.filter((t) => t.id >= 9000).map((t) => [t.id, t.state]);
out.runs = p.runs.filter((r) => r.id >= 9000).map((r) => r.id);
out.pending = p.pending.filter((x) => x.id >= 9000).map((x) => x.id);
"""
    got = run_js(tmp_path, body)
    assert [9001, "cancelled"] in got["child"]
    assert got["runs"] == []
    assert got["pending"] == []


@needs_node
def test_reset_restarts_the_driver_and_set_activity_off_stops_it(tmp_path):
    body = """
await versions();
for (let i = 0; i < 3; i += 1) await at(6000);
await world.reset();
out.afterReset = Object.values((await snap()).projects).map((p) => p.gap.driven.length);
await versions();
await at(6000);
out.restarted = Object.values((await snap()).projects).some((p) => p.tasks.some((t) => t.id === 9000));
const count = async () => Object.values((await snap()).projects).reduce((n, p) => n + p.gap.driven.length, 0);
world.setActivity(false);
const before = await count();
await at(60000);
out.stopped = (await count()) === before;
"""
    got = run_js(tmp_path, body)
    assert got["afterReset"] == [0, 0, 0]
    assert got["restarted"] is True
    assert got["stopped"] is True


def _keys_match(on, ref, where="$"):
    """The answer keeps the keys of the answer without the driver, at every depth both give."""
    if isinstance(on, dict) and isinstance(ref, dict):
        assert set(on) == set(ref), f"{where}: keys {sorted(set(on) ^ set(ref))}"
        for key in on:
            _keys_match(on[key], ref[key], f"{where}.{key}")
    elif isinstance(on, list) and isinstance(ref, list) and on and ref:
        _keys_match(on[0], ref[0], f"{where}[]")


@needs_node
def test_the_answers_keep_their_shapes_with_the_driver_on(tmp_path):
    body = """
await versions(); await versions(off);
for (let i = 0; i < 16; i += 1) { await at(6000); await at(6000, off); }
const pid = Object.keys((await snap()).projects)[0];
const reads = ["status", "pending", "agent-states", "doing-now", "agent-messages", "chains/9000", "timeline"];
const q = new URLSearchParams("day=today");
for (const r of reads) {
  const path = `/api/v1/projects/${pid}/${r}`;
  const query = r === "timeline" ? q : new URLSearchParams();
  out[r] = { on: (await world.handle("GET", path, query)).body, off: (await off.handle("GET", path, query)).body };
}
"""
    got = run_js(tmp_path, body)
    for name, key in (("agentStates", "agent-states"), ("doingNow", "doing-now"), ("agentMessages", "agent-messages"), ("chain", "chains/9000"), ("timeline", "timeline")):
        if key in got:
            check_shape(got[key]["on"], SHAPES[name]["answer"], name)
    for key in ("status", "pending", "agent-states", "doing-now", "agent-messages", "timeline"):
        _keys_match(got[key]["on"], got[key]["off"], key)


# API-B1 deleted the `versions` line of the table: these runs put it back, since the driver plays only on the world's `/versions` answer.
VERSIONS_MOCKED = 'const { CHECKED } = await import("@JS@/mocks/index.js"); MOCKS.versions = CHECKED;'


def _client_script(extra_setup: str, body: str) -> str:
    return f"""
import {{ setToken }} from "@JS@/token.js";
const seen = [];
globalThis.fetch = async (url, init) => {{
  seen.push(url);
  return new Response(JSON.stringify({{ versions: {{}} }}), {{ status: 200, headers: {{ "Content-Type": "application/json" }} }});
}};
setToken("{'t' * 64}");
let T = Date.parse("2027-03-10T09:00:00Z");
Date.now = () => T;
const api = await import("@JS@/api.js");
const {{ MOCKS }} = await import("@JS@/mocks/index.js");
const {{ world }} = await import("@JS@/mocks/instance.js");
const out = {{}};
{extra_setup}
{body}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_driver_never_plays_once_versions_is_live(tmp_path):
    body = """
await api.versions();
T += 60000;
await api.versions();
const d = await world.dump();
out.mockedDriven = Object.values(d.projects).some((p) => p.gap.driven.length > 0);
"""
    script = tmp_path / "live_on.mjs"
    script.write_text(_client_script(VERSIONS_MOCKED, body).replace("@JS@", JS.as_uri()), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("OPENHORA_MOCKS", "OPENHORA_MOCK_ACTIVITY")}
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120, env=env)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["mockedDriven"] is True

    body2 = """
await api.versions();
T += 60000;
await api.versions();
const d = await world.dump();
out.liveDriven = Object.values(d.projects).some((p) => p.tasks.some((t) => t.id >= 9000));
out.versionCalls = seen.filter((u) => u.endsWith("/api/v1/versions")).length;
"""
    script2 = tmp_path / "live_off.mjs"
    script2.write_text(_client_script("delete MOCKS.versions;", body2).replace("@JS@", JS.as_uri()), encoding="utf-8")
    done2 = subprocess.run([NODE, str(script2)], capture_output=True, text=True, timeout=120, env=env)
    assert done2.returncode == 0, done2.stderr
    got = json.loads(done2.stdout.strip().splitlines()[-1])
    assert got["liveDriven"] is False
    assert got["versionCalls"] == 2


@needs_node
def test_the_switch_is_off_in_the_tests_and_in_the_demo(tmp_path):
    conftest = (REPO / "runtime" / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert 'os.environ["OPENHORA_MOCK_ACTIVITY"] = "off"' in conftest
    boot = (REPO / "interface" / "demo" / "boot.js").read_text(encoding="utf-8")
    assert "world.setActivity(false);" in boot
    body = """
await api.versions();
T += 60000;
await api.versions();
const d = await world.dump();
out.driven = Object.values(d.projects).some((p) => p.gap.driven.length > 0);
"""
    script = tmp_path / "switch_off.mjs"
    script.write_text(_client_script(VERSIONS_MOCKED, body).replace("@JS@", JS.as_uri()), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("OPENHORA_MOCKS", "OPENHORA_MOCK_ACTIVITY")}
    env["OPENHORA_MOCK_ACTIVITY"] = "off"
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120, env=env)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["driven"] is False


def test_the_driver_keeps_no_timer():
    source = ACTIVITY.read_text(encoding="utf-8")
    for word in ("setInterval", "setTimeout", "requestAnimationFrame", "Date.now", "new Date(", "Math.random", "fetch(", "document", "window"):
        assert word not in source, f"world-activity.js must not use {word}"


@needs_node
def test_the_demos_status_row_of_a_request_says_the_language_chosen_for_it(tmp_path):
    out = run_js(tmp_path, r"""
const { status } = await import(`${JS}/mocks/world-reads.js`);
const ctx = { now: () => Date.parse("2026-05-12T13:30:00Z") };
const P = Object.values((await world.dump()).projects).find((p) => status(ctx, p).requests.length);
const id = status(ctx, P).requests[0].id;
const row = () => status(ctx, P).requests.find((r) => r.id === id);
out.without = row().language;
P.tasks.find((t) => t.id === id).language = "pt-BR";
out.with = row().language;
""")
    assert out == {"without": None, "with": "pt-BR"}
