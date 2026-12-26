"""Tests that the page does not wait for the list of projects (PAGE-SPEED, #1510): with `GET /projects` held back or failing after it was read once, the
other reads are drawn, the reloads go on one after the other, and a decision that was taken is drawn from the answer of its own write. The real modules
over a stand-in client; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_list_held.py
"""
from __future__ import annotations

import test_interface_app_card as cards
import test_interface_app_keep_typed as typed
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


def held_page(decision: int) -> str:
    """The shell on a decision's card, read once; from then on the list never answers, and `gate` holds the decision's own read while it is set
    (`broken`: it fails)."""
    page = cards.app_prelude(f"#/p/{cards.PID}/card/{decision}")
    for name, line in (("projects", 'if (name === "projects" && held) { listed += 1; await new Promise(() => {}); }'),):
        page = page.replace("calls.push([name, ...args]); refuse(name);", f"calls.push([name, ...args]); {line} refuse(name);", 1)
    page = page.replace("api.pendingItem = async (p, id) => {", "api.pendingItem = async (p, id) => {\n  if (gate) await gate;\n  if (broken) throw new ApiError(500, \"internal\", \"internal error\");", 1)
    return "let held = false, listed = 0, gate = null, broken = false;\n" + page + r"""
app.start();
await settle();
held = true;
const shown = () => ({ chip: one(".wb-blk-dcd-chip") ? one(".wb-blk-dcd-chip").textContent : "", approve: Boolean(word("approved")) });
"""


@needs_node
def test_an_approval_is_drawn_from_its_own_answer_with_the_list_held_back(tmp_path):
    out = cards.node(tmp_path, held_page(cards.ITEMS["plan"]["id"]) + r"""
const before = reads("pending");
word("approved").click();
await settle();
console.log(JSON.stringify({ listed, ...shown(), pendingAgain: reads("pending") > before }));
""")
    assert out == {"listed": 1, "chip": "Plan approved", "approve": False, "pendingAgain": True}


@needs_node
def test_the_answer_stands_until_the_decision_is_read_again_and_what_is_read_wins(tmp_path):
    plan = cards.ITEMS["plan"]["id"]
    out = cards.node(tmp_path, held_page(plan) + r"""
let release; gate = new Promise((resolve) => { release = resolve; });
word("approved").click();
await settle();
const answered = shown();
Object.assign(ITEMS[""" + f'"{cards.PID}"]["{plan}"]' + r""", { status: "open", resolution: null });
release();
await settle();
console.log(JSON.stringify({ answered, read: shown() }));
""")
    assert out["answered"] == {"chip": "Plan approved", "approve": False}
    assert out["read"] == {"chip": "", "approve": True}, "a decision the service holds as open is drawn open"


@needs_node
def test_an_answer_that_is_refused_lost_slow_or_a_failed_job_never_draws_an_approval(tmp_path):
    job = 'api.approve = async (p) => ({ job: 1, op: "approve", project: p, state: "running", result: null, error: null });\n'
    cases = {
        "refused": 'api.approve = async () => { throw new ApiError(409, "refused", "The plan changed."); };',
        "lost": 'api.approve = async () => { throw new ApiError(0, "internal", "fetch failed"); };',
        "slow": "api.approve = () => new Promise(() => {});",
        "slow job": job + "api.pollJob = () => new Promise(() => {});",
        "failed job": job + 'api.pollJob = async (id) => ({ job: id, state: "failed", error: { message: "The plan was not approved." } });',
    }
    for name, stand_in in cases.items():
        # the read that follows the answer is held too: what is drawn is what the answer alone said
        out = cards.node(tmp_path, held_page(cards.ITEMS["plan"]["id"]) + stand_in + r"""
gate = new Promise(() => {});
word("approved").click();
await settle();
console.log(JSON.stringify(shown()));
""")
        assert out["chip"] == "", f"{name}: {out}"


@needs_node
def test_a_decision_answered_elsewhere_is_drawn_as_read(tmp_path):
    plan = cards.ITEMS["plan"]["id"]
    out = cards.node(tmp_path, held_page(plan) + r"""
api.approve = async (p, id) => { Object.assign(ITEMS[p][String(id)], { status: "resolved", resolution: "rejected" }); throw new ApiError(409, "refused", "Already decided."); };
word("approved").click();
await settle();
console.log(JSON.stringify(shown()));
""")
    assert out == {"chip": "Plan rejected", "approve": False}


@needs_node
def test_a_later_read_that_shows_the_decision_open_wins_when_the_first_one_failed(tmp_path):
    plan = cards.ITEMS["plan"]["id"]
    out = cards.node(tmp_path, held_page(plan) + r"""
const approve = api.approve;
api.approve = async (...args) => { broken = true; return approve(...args); };
word("approved").click();
await settle();
const answered = shown();
broken = false;
Object.assign(ITEMS[""" + f'"{cards.PID}"]["{plan}"]' + r""", { status: "open", resolution: null });
writeHook({ method: "POST" });
await settle();
console.log(JSON.stringify({ answered, later: shown() }));
""")
    assert out["answered"] == {"chip": "Plan approved", "approve": False}
    assert out["later"] == {"chip": "", "approve": True}


# the list answers once, then never: a Save and the reads after it go on (with the saved texts of KEEP-TYPED, #1494)
SAVE_HELD = r"""
let held = false, listed = 0;
const list = api.projects;
api.projects = (...args) => { if (held) { listed += 1; return new Promise(() => {}); } return list(...args); };
"""


@needs_node
def test_two_saves_of_a_profile_with_the_list_held_back_are_drawn_and_a_later_change_still_arrives(tmp_path):
    out = typed.drive(tmp_path, typed.PROFILE, r"""
await tab("Profile");
held = true;
const saved = async (words) => { type(profile(), words); await press("Save"); await again(); return { text: value(profile()).trim(), mark: said("Not saved yet.") }; };
const first = await saved("First save");
const second = await saved("Second save");
FILE[A] = { text: "Changed elsewhere", sha256: "c".repeat(64) };
await again();
console.log(JSON.stringify({ listed, first, second, later: value(profile()), bases: sent("profileSet").map((c) => c[4]), refused: said("changed since you read it") }));
""", extra=typed.SAVED + SAVE_HELD)
    assert out["listed"] == 1, out
    assert out["first"] == {"text": "First save", "mark": False} and out["second"] == {"text": "Second save", "mark": False}, out
    assert out["bases"] == ["a" * 64, "5" * 64] and out["later"] == "Changed elsewhere" and not out["refused"], out


@needs_node
def test_two_saves_of_the_instructions_with_the_list_held_back_are_drawn_and_a_later_change_still_arrives(tmp_path):
    out = typed.drive(tmp_path, typed.INSTRUCTIONS, r"""
held = true;
const saved = async (words_) => { type(area(), words_); await press_on("Save"); await again(); return { text: field().trim(), mark: words("Not saved yet.") }; };
const first = await saved("First save");
const second = await saved("Second save");
RULES[A] = { text: "Changed elsewhere", sha256: "c".repeat(64) };
await again();
console.log(JSON.stringify({ listed, first, second, later: field(), bases: sent("instructionsSet").map((c) => c[3]) }));
""", extra=typed.KEPT_INSTRUCTIONS + SAVE_HELD)
    assert out["listed"] == 1, out
    assert out["first"] == {"text": "First save", "mark": False} and out["second"] == {"text": "Second save", "mark": False}, out
    assert out["bases"] == ["a" * 64, "5" * 64] and out["later"] == "Changed elsewhere", out
