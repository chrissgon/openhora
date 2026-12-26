"""The page's half of the press id (API-B7): a confirming press carries an id of its own, so that a start whose answer is lost is asked for and never read as a refusal. And
where a preview, a refusal and the list of picks stand. The real dialog and client under the fake document with a stand-in. No browser, no service, no model. Every name is invented.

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

PLACE = BUSY = KIT + r"""
const H = (n) => String(n).repeat(64);
const BUSY = "A search or a download is already running here. Wait for it to end, then try again.";
const STALE = "What would be sent changed. Read it again.";
const order = (el) => [...el.walk()];
const before = (el, text, label) => { const all = order(el); return all.findIndex((n) => textOf(n) === text) < all.indexOf(btn(el, label)); };
/** True when the line stands in the row of the button. */
const at = (el, text, label) => { const row = btn(el, label).parent; return [...row.walk()].some((n) => textOf(n) === text); };
const job = (result) => { const id = ++jobs; end[id] = result; return { job: id }; };
const two = { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] };
let answers = [];
const r = open({ view: two, api: {
  videoMediaWebsearch: async () => { const a = answers.shift(); if (a.throws) throw Object.assign(new Error(a.throws), { status: 409 }); return job(a); },
  videoMediaFind: async () => job(answers.shift()),
  videoMediaFetchPicks: async () => job(answers.shift()),
} });
await r.review.open(1, "review"); await settle();
answers = [{ result: preview }];
click(btn(r.el, "Search the web")); await settle();
out.web = before(r.el, preview.message, SEND);
answers = [{ throws: BUSY }];
click(btn(r.el, SEND)); await settle();
out.busy = { at: at(r.el, BUSY, "Search the web"), once: textOf(r.el).split(BUSY).length - 1 };
answers = [{ result: preview }, { state: "failed", error: { message: "web_failed: the search gave nothing" } }];
click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle();
out.failed = { at: at(r.el, "web_failed: the search gave nothing", "Search the web"), busyGone: !says(r.el, BUSY) };
answers = [{ result: preview }, { result: { ...preview, stale: STALE, sha256: H(2) } }];
click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle();
out.stale = { at: at(r.el, STALE, SEND), order: before(r.el, preview.message, SEND) };
answers = [{ result: preview }];
click(btn(r.el, "Find media")); await settle();
out.find = before(r.el, preview.message, "Send the words and search");
// the picks are named, one line each, between the sentence and the button
answers = [{ result: found }];
click(btn(r.el, "Send the words and search")); await settle();
answers = [{ throws: BUSY }];
r.api.videoMediaFetchPicks = async () => { const a = answers.shift(); if (a.throws) throw Object.assign(new Error(a.throws), { status: 409 }); return job(a); };
click(btn(r.el, "Fetch the picks")); await settle();
out.fetchBusy = at(r.el, BUSY, "Fetch the picks");
const picks = [{ slot: "beat7", pick: "shelf:item-1", source: "shelf", kind: "image", title: "A shop\u202e front" }, { slot: "beat8", pick: "loft:item-2", source: "loft", kind: "image", title: "" }];
answers = [{ result: { ...listed, picks } }];
click(btn(r.el, "Fetch the picks")); await settle();
out.picks = byClass(r.el, "wb-cr-fetch-pick").map(textOf);
out.marks = byClass(r.el, "wb-blk-dcd-hid").map((n) => n.attrs["data-mark"] ? 1 : 0);      // a hidden character of a title from outside is drawn as a mark
out.between = before(r.el, listed.message, "Download them") && order(r.el).indexOf(byClass(r.el, "wb-cr-fetch-pick")[1]) < order(r.el).indexOf(btn(r.el, "Download them"));
console.log(JSON.stringify(out));
"""

REREAD = KIT + r"""
const two = { ...view, slots: [view.slots[0], { ...view.slots[0], slot: "beat8", search: "old chairs" }] };
let now = two;
const r = open({ view: two, api: { videoMediaWebsearch: async (p, t, hash) => {
  const id = ++jobs;
  if (hash) { now = { ...two, revision: two.revision + 1, slots: [{ ...two.slots[0], search: "other words" }, two.slots[1]] }; end[id] = { result: { ...preview, message: "Now: other words.", stale: "Changed.", sha256: "e".repeat(64) } }; }
  else end[id] = { result: preview };
  return { job: id };
} } });
const read = r.api.captionsRead;
r.api.captionsRead = async (...a) => ({ ...(await read(...a)), view: now });
await r.review.open(1, "review"); await settle();
const field = (slot) => order().find((n) => n.attrs && n.attrs["aria-label"] === `Search words for ${slot}`);
const order = () => [...r.el.walk()];
type(field("beat8"), "typed and not sent");
click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle();
out.fields = [field("beat7").value, field("beat8").value];
out.preview = { words: byClass(r.el, "wb-cr-web-words").map(textOf), confirm: off(r.el, SEND) };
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


@needs_node
def test_the_price_stands_above_its_button_a_failure_at_the_pressed_one_and_the_picks_are_named(tmp_path):
    got = run_node(tmp_path, PLACE)
    assert got["web"] is True and got["find"] is True
    assert got["busy"] == {"at": True, "once": 1}
    assert got["failed"] == {"at": True, "busyGone": True}
    assert got["stale"] == {"at": True, "order": True}
    assert got["picks"] == ["beat7: A shop front, from shelf (shelf:item-1)", "beat8: loft:item-2, from loft"]
    assert got["between"] is True and got["fetchBusy"] is True and got["marks"] == [1]


@needs_node
def test_after_a_stale_answer_the_review_is_read_again_and_typed_words_stay(tmp_path):
    got = run_node(tmp_path, REREAD)
    assert got["fields"] == ["other words", "typed and not sent"]
    assert got["preview"] == {"words": ["Now: other words."], "confirm": False}


TITLES = KIT + r"""
allowed.push("video-audio-approve", "audio-find");
const BIDI = "\u202e";
const stock = { col: 1, pick: "shelf:item-1", source: "shelf", licence: "cc0-1.0", width: 800, height: 600, title: `A shop${BIDI} front` };
const page = { col: 2, pick: "web:item-2", source: "web", licence: "unverified", title: "A door", page_host: "a page", licence_claim: `free${BIDI} to use`, preview: true };
const sound = { candidate: "c1", title: `Calm${BIDI} tune`, author: "Rin", licence: "cc0-1.0", source: "loft", seconds: 3 };
const r = open({ api: {
  videoMediaFind: async () => { const id = ++jobs; end[id] = { result: { ...found, slots: [{ slot: "beat7", candidates: [stock, page] }] } }; return { job: id }; },
  audioFind: async () => { const id = ++jobs; end[id] = { result: { confirmed: true, kind: "music", find: "f1", candidates: [sound] } }; return { job: id }; },
} });
await r.review.open(1, "review"); await settle();
click(btn(r.el, "Find media")); await settle();
const words = [...r.el.walk()].find((n) => n.attrs && n.attrs["aria-label"] === "Words to search music online");
type(words, "calm");
click(btn(r.el, "Find music")); await settle();
const marked = (start) => byClass(r.el, "wb-cr-line").concat(byClass(r.el, "wb-cr-web")).filter((n) => textOf(n).startsWith(start))
  .map((n) => ({ text: textOf(n), marks: byClass(n, "wb-blk-dcd-hid").length, held: byClass(n, "wb-blk-dcd-hid").map((m) => m.children[0].textContent), translate: n.attrs.translate || null }));
console.log(JSON.stringify({ picture: marked("Picture 1:"), claim: marked("Claimed by the page"), sound: marked("c1:") }));
"""


@needs_node
def test_a_hidden_character_in_the_title_of_a_candidate_or_of_a_found_sound_is_drawn_as_a_mark(tmp_path):
    got = run_node(tmp_path, TITLES)
    for name, lines in got.items():
        assert [(line["marks"], line["translate"]) for line in lines] == [(1, "no")], (name, lines)
        assert lines[0]["held"] == ["\u202e"], "the character itself is kept, inside its mark"

