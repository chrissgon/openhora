"""Tests that a line typed to an agent is drawn from the answer of its own write (PAGE-SPEED, #1510): before the conversation is read again, once when it
is, never doubled or removed by a read asked before the send, and as "not sent" when its job failed. The harness of test_interface_app_drawer.py, with one
store of typed text for the page; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_sent_line.py
"""
from __future__ import annotations

from test_interface_app_card import other_id
from test_interface_app_drawer import HARNESS, PID, PLANNING, WRITES, data, needs_node, run_node
import json

LINE = "Please check the pricing page."
OTHER_PROJECT = other_id(PID)

# The service: a `say` answers with a running job; `finish(n, state, words)` ends it, `lose(n)` fails its poll; `store(project, text)` puts a line of the
# person in that project's conversation; a read answers what was there when it was ASKED, and waits while `holdReads` holds; `failing` makes it fail.
SERVICE = r"""
import { createUnsent } from "@JS@/app/unsent.js";
const UNSENT = createUnsent();
const jobs = {}, said = {};
let count = 0, newest = 9000, gate = null, failing = false;
const holdReads = () => { let go; gate = new Promise((r) => { go = r; }); return async () => { gate = null; go(); await settle(); }; };
const store = (text, project = PID, role = "user") => { (said[project] ||= []).push({ id: ++newest, role, text, created_at: "2026-10-01T10:00:00Z" }); };
const finish = async (n, state = "done", message = "") => { jobs[n].resolve({ job: String(n), state, ...(message ? { error: { message } } : {}) }); await settle(); };
const lose = async (n) => { jobs[n].reject(new Error("the poll failed")); await settle(); };
"""
PLANT = r"""(api, answers) => {
  api.pollJob = (id) => new Promise((resolve, reject) => { jobs[id] = { resolve, reject }; });
  api.conversation = async (project, options) => {
    calls.push(["conversation", project, options]);
    const found = structuredClone({ ...answers.conversation, messages: [...answers.conversation.messages, ...(said[project] || [])] });
    if (gate) await gate;
    if (failing) throw Object.assign(new Error("read failed"), { name: "ApiError", status: 500 });
    return found;
  };
  return { ...api, say: (...args) => { calls.push(["say", ...args]); count += 1; return Promise.resolve({ job: count, state: "running" }); } };
}"""

PAGE = r"""
const composer = () => drawer().querySelector(".wb-blk-agd-composer");
const field = () => composer().querySelector("textarea");
const drawn = async () => { await settle(); mounted.update(ctx()); await settle(); };
const read = async () => { await reads.reload("write"); await drawn(); };
const send = async (text) => { field().value = text; (field().listeners.input || []).forEach((fn) => fn({})); composer().querySelector("button").click(); await drawn(); };
const times = (text = "Please check the pricing page.") => body().textContent.split(text).length - 1;
const unsent = () => times("not sent");
await tab("Chat");
"""


def drive(tmp_path, body: str, *, answers: dict | None = None) -> dict:
    consts = {"DATA": answers or data(), "PID": PID, "AGENT": PLANNING, "WRITES": WRITES, "CANNOT": [], "GAPS": None, "OTHER": OTHER_PROJECT}
    head = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + SERVICE + f"const PLANT = {PLANT};\n"
    script = HARNESS.replace('import * as routes from "@JS@/app/routes.js";\n', 'import * as routes from "@JS@/app/routes.js";\n' + head, 1)
    script = script.replace("const ctx = () => ({", "const ctx = () => ({ unsent: UNSENT,", 1)
    return run_node(tmp_path, script + PAGE + body + "\nconsole.log(JSON.stringify(out));\n")


@needs_node
def test_a_sent_line_is_drawn_at_once_and_once_when_the_conversation_holds_it(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
out.sent = { times: times(), field: field().value, unsent: unsent() };
store("Please check the pricing page.");
await read();
out.read = times();
said[PID] = [];
await read();
out.erased = times();
""")
    assert out["sent"] == {"times": 1, "field": "", "unsent": 0}
    assert out["read"] == 1, "the stored line takes its place"
    assert out["erased"] == 0, "a line that was read is kept no longer: a conversation erased later does not bring it back"


@needs_node
def test_a_read_asked_before_the_send_neither_removes_nor_doubles_the_line(tmp_path):
    out = drive(tmp_path, r"""
let release = holdReads();
reads.reload("write"); await settle();          // asked before the send: it does not hold the line
gate = null;
await send("Please check the pricing page.");
await release(); await drawn();
out.without = times();
// asked before the send, answered with the line already stored: drawn once
release = holdReads();
store("Please check the pricing page.");
reads.reload("write"); await settle();
gate = null;
await release(); await drawn();
out.with = times();
""")
    assert out == {"without": 1, "with": 1}


@needs_node
def test_a_read_held_from_before_the_send_that_holds_the_line_does_not_end_the_waiting(tmp_path):
    out = drive(tmp_path, r"""
store("Please check the pricing page.");       // an older line with the same words, stored but not drawn when Send was pressed
const release = holdReads();
reads.reload("write"); await settle();
gate = null;
await send("Please check the pricing page.");
said[PID] = [];
await release(); await drawn();                // the older read answers: it may neither take the line's place for good nor remove it
out.older = times();
await read();
out.next = times();
""")
    assert out == {"older": 1, "next": 1}


@needs_node
def test_the_same_words_sent_twice_are_two_lines_until_the_job_of_each_ends(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
await send("Please check the pricing page.");
out.sent = times();
store("Please check the pricing page.");
await read();
out.one = times();
await read();
out.again = times();
store("Please check the pricing page.");
await read();
out.two = times();
await finish(1); await finish(2); await read();
out.ended = times();
""")
    assert out == {"sent": 2, "one": 2, "again": 2, "two": 2, "ended": 2}


@needs_node
def test_line_breaks_and_a_cleaned_control_character_are_the_same_line(tmp_path):
    out = drive(tmp_path, r"""
await send("  First line\r\nsecond\u0001line  ");
store("First line\nsecond line");
await read();
out.times = times("First line");
""")
    assert out == {"times": 1}


@needs_node
def test_a_line_the_service_stores_in_other_words_is_dropped_by_a_read_after_its_job(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
out.sent = times();
store("(a reminder)");                          // what the service keeps of a private line, or a text it cut
await finish(1); await drawn();
out.done = { typed: times(), kept: times("(a reminder)") };
""")
    assert out == {"sent": 1, "done": {"typed": 0, "kept": 1}}


@needs_node
def test_a_job_that_ends_done_does_not_remove_the_line_before_a_read_after_it(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
failing = true;                                  // the reads asked after the job's end do not come
await finish(1); await drawn(); await read();
out.failed = times();
failing = false;
store("Please check the pricing page.");
await read();
out.read = times();
""")
    assert out == {"failed": 1, "read": 1}


@needs_node
def test_a_sent_line_whose_job_failed_is_drawn_once_as_not_sent(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
await finish(1, "failed", "The model call failed."); await drawn();
out.failed = { times: times(), unsent: unsent(), why: times("The model call failed.") };
// stored before the job failed: the stored line, once, not answered
await send("Look at the delivery dates.");
store("Look at the delivery dates.");
await finish(2, "failed", "The model call failed."); await drawn();
out.stored = { times: times("Look at the delivery dates."), answered: times("not answered") };
""")
    assert out["failed"]["times"] == 1 and out["failed"]["unsent"] == 1 and out["failed"]["why"] >= 1
    assert out["stored"] == {"times": 1, "answered": 1}


@needs_node
def test_a_line_over_the_limit_is_drawn_once_as_not_sent(tmp_path):
    out = drive(tmp_path, r"""
const long = "a".repeat(8001);
await send(long);
out.sent = times(long);
await finish(1, "failed", "This text is too long."); await drawn();
out.failed = { times: times(long), unsent: unsent() };
""")
    assert out == {"sent": 1, "failed": {"times": 1, "unsent": 1}}


@needs_node
def test_a_refused_line_and_a_lost_answer_are_drawn_once(tmp_path):
    out = drive(tmp_path, r"""
const slow = [];
const real = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => (ms < 60000 ? real(fn, ms, ...rest) : (slow.push(fn), 0));
client.say = () => Promise.reject(Object.assign(new Error("The service refused it."), { name: "ApiError", status: 409 }));
await send("Look at the delivery dates.");
out.refused = { times: times("Look at the delivery dates."), unsent: unsent() };
client.say = () => new Promise(() => {});
await send("Please check the pricing page.");
slow.pop()(); await drawn();
store("Please check the pricing page.");
field().value = ""; (field().listeners.input || []).forEach((fn) => fn({}));
await read();
out.lost = { times: times(), unsent: unsent(), said: times("No answer came.") };
""")
    assert out == {"refused": {"times": 1, "unsent": 1}, "lost": {"times": 1, "unsent": 1, "said": 0}}


@needs_node
def test_a_line_whose_job_could_not_be_followed_is_left_to_the_read(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
store("Please check the pricing page.");
await lose(1); await drawn();
out.times = times();
out.unsent = unsent();
""")
    assert out == {"times": 1, "unsent": 0}


@needs_node
def test_a_line_of_one_project_is_not_drawn_in_another(tmp_path):
    answers = data()
    answers["projects"]["projects"].append({**answers["projects"]["projects"][0], "id": OTHER_PROJECT, "name": "Candle shop"})
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
const go = async (project) => { route = routes.parse(routes.agentHash(project, AGENT)); await drawn(); await reads.reload("write"); await drawn(); await tab("Chat"); await drawn(); };
await go(OTHER);
out.other = times();
await send("Please check the pricing page.");
store("Please check the pricing page.", OTHER);
await read();
await go(PID);
out.first = times();
await finish(1); await finish(2); await read();
out.ended = times();
""", answers=answers)
    assert out == {"other": 0, "first": 1, "ended": 0}, "the first project's service stored nothing: after its job the read is what stands"


@needs_node
def test_the_drawer_closed_and_opened_and_the_page_reloaded(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
mounted.dispose();
let again = mount(ctx());
await settle();
const reopen = async () => { again.update(ctx()); await settle(); byText(drawer(), "Chat").click(); await settle(); again.update(ctx()); await settle(); };
await reopen();
out.opened = times();
again.dispose();
store("Please check the pricing page.");
await finish(1);
again = mount(ctx());
await settle();
await reads.reload("write");
await reopen();
out.ended = times();
said[PID] = [];
await reads.reload("write");
await reopen();
out.erased = times();
again.dispose();
// the page reloaded: a new store, so only what the conversation holds
UNSENT.forget();
again = mount(ctx());
await settle();
await reopen();
out.reloaded = times();
""")
    assert out == {"opened": 1, "ended": 1, "erased": 0, "reloaded": 0}


@needs_node
def test_the_same_words_sent_again_and_failed_are_not_taken_for_the_first(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
await send("Please check the pricing page.");
store("Please check the pricing page.");
await read();
await finish(1); await finish(2, "failed", "The model call failed."); await drawn();
out.times = times();
out.unsent = unsent();
""")
    assert out == {"times": 2, "unsent": 1}, "the first is stored, the second was not"


@needs_node
def test_a_failed_job_is_said_at_once_while_the_reads_after_it_are_held(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
let release = holdReads();
await finish(1, "failed", "The model call failed."); for (let i = 0; i < 5; i++) await drawn();
out.held = { unsent: unsent(), why: times("The model call failed.") >= 1 };
await release(); await drawn();
out.released = { times: times(), unsent: unsent() };
// stored by the service before the job failed: "not sent" only until the read that holds it
await send("Look at the delivery dates.");
store("Look at the delivery dates.");
release = holdReads();
await finish(2, "failed", "The model call failed."); for (let i = 0; i < 5; i++) await drawn();
await release(); await drawn();
out.stored = { times: times("Look at the delivery dates."), answered: times("not answered") };
""")
    assert out == {"held": {"unsent": 1, "why": True}, "released": {"times": 1, "unsent": 1}, "stored": {"times": 1, "answered": 1}}


@needs_node
def test_a_lost_poll_of_a_line_the_next_read_lacks_gives_the_line_back(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
failing = true;                                  // no read comes: the line stays, not yet judged
await lose(1); for (let i = 0; i < 5; i++) await drawn();
out.unread = { times: times(), unsent: unsent() };
failing = false;
await read();
out.back = { times: times(), unsent: unsent(), said: times("No answer came.") >= 1, discard: !!byText(body(), "Discard") };
store("Please check the pricing page.");         // it had arrived after all
await read();
out.arrived = { times: times(), unsent: unsent(), said: times("No answer came.") };
""")
    assert out["unread"] == {"times": 1, "unsent": 0}
    assert out["back"] == {"times": 1, "unsent": 1, "said": True, "discard": True}
    assert out["arrived"] == {"times": 1, "unsent": 0, "said": 0}


@needs_node
def test_a_failed_line_is_not_taken_for_the_same_words_sent_after_it(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
await send("Please check the pricing page.");
await finish(1, "failed", "The model call failed."); await drawn();
out.failed = { times: times(), unsent: unsent() };
store("Please check the pricing page.");         // the second's line, its job still running
await read();
out.second = { times: times(), unsent: unsent(), answered: times("not answered") };
""")
    assert out == {"failed": {"times": 2, "unsent": 1}, "second": {"times": 2, "unsent": 1, "answered": 0}}


@needs_node
def test_a_given_back_line_the_service_stored_after_all_is_that_one_line(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
await lose(1); await drawn();
out.given = { times: times(), unsent: unsent() };
store("Please check the pricing page.");         // stored late
await read();
store("Here is the page.", PID, "assistant");    // and answered
await read(); await drawn();
out.late = { times: times(), unsent: unsent(), said: times("No answer came.") };
// stored and answered between the read that lacked it and the next
await send("Look at the delivery dates.");
await lose(2); await drawn();
store("Look at the delivery dates."); store("Here are the dates.", PID, "assistant");
await read(); await drawn();
out.between = { times: times("Look at the delivery dates."), unsent: unsent(), said: times("No answer came.") };
""")
    assert out["given"] == {"times": 1, "unsent": 1}
    assert out["late"] == {"times": 1, "unsent": 0, "said": 0}
    assert out["between"] == {"times": 1, "unsent": 0, "said": 0}


@needs_node
def test_a_given_back_line_is_not_taken_for_the_same_words_sent_after_it(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
await send("Please check the pricing page.");
await lose(1); await drawn();
store("Please check the pricing page.");         // the second's line, its job still running
await read(); await read();
out.second = { times: times(), unsent: unsent() };
""")
    assert out["second"] == {"times": 2, "unsent": 1}


@needs_node
def test_a_lost_poll_ends_the_sending(tmp_path):
    out = drive(tmp_path, r"""
const onWay = () => Boolean(UNSENT.get(UNSENT.key(PID, "chat", AGENT))?.onWay);
await send("Please check the pricing page.");
out.before = onWay();
await lose(1); await drawn();
out.after = onWay();
""")
    assert out == {"before": True, "after": False}


@needs_node
def test_an_answer_without_a_job_is_drawn_until_a_read_after_it(tmp_path):
    out = drive(tmp_path, r"""
client.say = () => Promise.resolve({});
failing = true;
await send("Please check the pricing page.");
out.sent = { times: times(), unsent: unsent(), onWay: Boolean(UNSENT.get(UNSENT.key(PID, "chat", AGENT))?.onWay) };
failing = false;
await read();
out.read = times();
""")
    assert out == {"sent": {"times": 1, "unsent": 0, "onWay": False}, "read": 0}


@needs_node
def test_a_stored_line_of_a_failed_job_is_read_at_once_though_a_reload_hangs(tmp_path):
    out = drive(tmp_path, r"""
reads.subscribe(() => { Promise.resolve().then(() => mounted.update(ctx())); });
await send("Please check the pricing page.");
reads.use({ project: PID, read: "slow" }, () => new Promise(() => {}));
reads.reload("write"); await settle();           // a reload that does not end: the job's own waits behind it
store("Please check the pricing page.");
await finish(1, "failed", "The model call failed."); for (let i = 0; i < 10; i++) await drawn();
out.times = times(); out.unsent = unsent(); out.answered = times("not answered");
""")
    assert out == {"times": 1, "unsent": 0, "answered": 1}


@needs_node
def test_discarding_a_failed_line_while_another_is_on_its_way_leaves_no_failure_sentence(tmp_path):
    out = drive(tmp_path, r"""
await send("Please check the pricing page.");
await send("Look at the delivery dates.");
await finish(1, "failed", "The model call failed."); await drawn();
out.said = times("The model call failed.") >= 1;
byText(body(), "Discard").click(); await drawn();
out.after = { why: times("The model call failed."), first: times(), second: times("Look at the delivery dates.") };
""")
    assert out == {"said": True, "after": {"why": 0, "first": 0, "second": 1}}


@needs_node
def test_each_stored_text_is_cleaned_once_however_many_lines_are_kept(tmp_path):
    script = r"""
import { chatOf } from "@JS@/app/models/drawer.js";
const messages = Array.from({ length: 100 }, (_, i) => ({ id: i + 1, role: "user", text: `stored ${i}` }));
const unsent = Array.from({ length: 40 }, (_, i) => ({ text: `line ${i}`, after: 0, ...(i % 2 ? { sent: 1 } : {}) }));
let cleaned = 0;
const real = String.prototype.replace;
String.prototype.replace = function (find, put) { if (find instanceof RegExp && find.source === "\\r\\n?") cleaned += 1; return real.call(this, find, put); };
chatOf("planning", { value: { messages }, error: null }, unsent);
String.prototype.replace = real;
console.log(JSON.stringify({ cleaned }));
"""
    assert run_node(tmp_path, script)["cleaned"] <= 140, "one cleaning per stored message and per kept line"
