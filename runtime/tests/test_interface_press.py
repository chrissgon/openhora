"""The page's half of the press id (API-B7): a confirming press carries an id of its own, so that a start whose answer is lost is asked for and never read as a refusal. The real dialog and client under the fake document with a stand-in. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_press.py
"""
from __future__ import annotations

from test_interface_steps_running import KIT
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

UNKNOWN = "It is not known whether this started. Checking."
NOT_STARTED = "It did not start, or the service was started again. Look at the review before you start it again."

LOSE = KIT + r"""
const UNKNOWN = "It is not known whether this started. Checking.";
const NOT_STARTED = "It did not start, or the service was started again. Look at the review before you start it again.";
const presses = [];      // the press id of every confirming request, in order
const asked = [];        // every ask by press id
let reads = 0;
/** A stand-in whose confirmed web search loses its answer: `reaches` says whether the service got the request. `away` asks fail on the network before one is answered. */
function losing({ reaches, away = 0 }) {
  const byPress = new Map();
  const r = open({ api: {
    videoMediaWebsearch: async (p, t, hash, more) => {
      if (!hash) { const id = ++jobs; end[id] = { result: preview }; return { job: id }; }
      presses.push(more && more.press);
      sent.push(["web", t, true]);
      if (reaches) { const id = ++jobs; searched[t] = id; byPress.set(more.press, id); }
      throw Object.assign(new Error("The service could not be reached. Is it still running?"), { status: 0 });
    },
    pressJob: async (p, press) => {
      asked.push([p, press]);
      if (away > 0) { away -= 1; throw Object.assign(new Error("The service could not be reached."), { status: 0 }); }
      if (!byPress.has(press)) throw Object.assign(new Error("no such press"), { status: 404 });
      return { job: byPress.get(press), op: "video-media-websearch", project: "proj", state: "running" };
    } } });
  const read = r.api.captionsRead;
  r.api.captionsRead = async (...a) => { reads += 1; return read(...a); };
  r.up = () => { away = 0; };
  return r;
}
const state = (el) => ({ said: says(el, UNKNOWN), search: off(el, "Search the web"), find: off(el, "Find media"), director: off(el, "Propose the edit"), confirm: off(el, SEND) });
"""

LOST_RUNNING = LOSE + r"""
const r = losing({ reaches: true, away: 1000 });
await toConfirm(r, 1);
out.unknown = state(r.el);
r.review.el.close(); await settle();
await r.review.open(1, "review"); await settle();
out.reopened = state(r.el);
const r2 = asked.length;
out.asking = r2 > 0 && asked.every((a) => a[0] === "proj" && a[1] === presses[0]);
console.log(JSON.stringify(out));
process.exit(0);
"""

FOUND = LOSE + r"""
const r = losing({ reaches: true, away: 1000 });
await toConfirm(r, 1);
out.while = state(r.el);
r.up(); await sleep(200); await settle();
out.following = { said: says(r.el, UNKNOWN), search: off(r.el, "Search the web") };
finish(jobs, { result: found }); await settle();
out.done = { candidates: candidates(r.el), search: off(r.el, "Search the web"), paid: paid(), said: says(r.el, UNKNOWN) };
// the job had already ended when the page asked
const x = losing({ reaches: true });
end[jobs + 2] = { result: found };
await toConfirm(x, 2); await sleep(30); await settle();
out.ended = { candidates: candidates(x.el), search: off(x.el, "Search the web"), paid: paid() };
out.ids = { form: presses.every((p) => /^[0-9a-f]{32}$/.test(p)), different: new Set(presses).size === presses.length };
console.log(JSON.stringify(out));
"""

NEVER = LOSE + r"""
const r = losing({ reaches: false });
await r.review.open(1, "review"); await settle();
const before = reads;
click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle();
out.never = { said: says(r.el, NOT_STARTED), search: off(r.el, "Search the web"), confirm: off(r.el, SEND), read: reads > before };
click(btn(r.el, "Search the web")); await settle();
out.again = { confirm: off(r.el, SEND), sent: presses.length };
click(btn(r.el, SEND)); await settle();
out.second = { sent: presses.length, different: presses[0] !== presses[1] };
// an answer of the service is a refusal, and nothing is asked
const x = open({ api: { videoMediaWebsearch: async (p, t, hash) => { if (!hash) { const id = ++jobs; end[id] = { result: preview }; return { job: id }; } throw Object.assign(new Error("something broke"), { status: 500 }); } } });
const n = asked.length;
await toConfirm(x, 3);
out.refused = { said: says(x.el, "something broke"), asked: asked.length - n, search: off(x.el, "Search the web") };
console.log(JSON.stringify(out));
"""

@needs_node
def test_a_start_with_no_answer_is_not_known_and_stays_off_across_closing_the_review(tmp_path):
    got = run_node(tmp_path, LOST_RUNNING)
    off = {"said": True, "search": True, "find": True, "director": True, "confirm": "absent"}
    assert got["unknown"] == off and got["reopened"] == off and got["asking"] is True


@needs_node
def test_a_lost_start_that_runs_or_has_ended_is_followed_and_paid_once(tmp_path):
    got = run_node(tmp_path, FOUND)
    assert got["while"]["said"] is True and got["while"]["search"] is True
    assert got["following"] == {"said": False, "search": True}
    assert got["done"] == {"candidates": 1, "search": False, "paid": 1, "said": False}
    assert got["ended"] == {"candidates": 1, "search": False, "paid": 2}
    assert got["ids"] == {"form": True, "different": True}


@needs_node
def test_a_lost_start_the_service_does_not_know_reads_the_review_and_the_next_press_shows_the_price_again(tmp_path):
    got = run_node(tmp_path, NEVER)
    assert got["never"] == {"said": True, "search": False, "confirm": "absent", "read": True}
    assert got["again"] == {"confirm": False, "sent": 1}
    assert got["second"] == {"sent": 2, "different": True}
    assert got["refused"] == {"said": True, "asked": 0, "search": False}
