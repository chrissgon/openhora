"""The page's half of "a confirm is bound to what was shown" (API-B7): every confirm sends the sha256 of the preview on the page; a stale answer is said, its new preview is
drawn and no second press is made for the person; a download is asked about before it starts; a review opened again reads the stored set and searches nothing. The real
dialog and client under the fake document with a stand-in. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_confirm_bound.py
"""
from __future__ import annotations

from test_interface_steps_running import KIT
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

BOUND = KIT + r"""
const H = (n) => String(n).repeat(64);
const shown = (n, message, more = {}) => ({ confirmed: false, message, sha256: H(n), ...more });
const stale = (n, message) => shown(n, message, { stale: "What would be sent changed. Read it again." });
const calls = [];
/** A stand-in of one paid or downloading call: `answers` in order, each the result of one job. */
const step = (name, answers) => async (...args) => { calls.push([name, ...args.slice(2).filter((a) => !(a && typeof a === "object"))]); const id = ++jobs; end[id] = { result: answers.shift() }; return { job: id }; };
const said = (el) => textOf(el);
"""

FIND = BOUND + r"""
const r = open({ api: { videoMediaFind: step("find", [shown(1, "Words: shop front."), stale(2, "Words: empty chairs."), found]) } });
await r.review.open(1, "review"); await settle();
click(btn(r.el, "Find media")); await settle();
click(btn(r.el, "Send the words and search")); await settle();
out.stale = { refusal: said(r.el).includes("What would be sent changed. Read it again."), words: byClass(r.el, "wb-cr-media-words").map(textOf), once: said(r.el).split("Words: empty chairs.").length - 1, candidates: candidates(r.el) };
click(btn(r.el, "Send the words and search")); await settle();
out.done = { calls: calls.map((c) => c[1] === undefined ? [c[0]] : c), candidates: candidates(r.el), refusal: said(r.el).includes("What would be sent changed.") };
const bare = open({ api: { videoMediaFind: step("find", [{ confirmed: false, message: "Words with no hash." }]) } });
await bare.review.open(2, "review"); await settle();
click(btn(bare.el, "Find media")); await settle();
out.bare = off(bare.el, "Send the words and search");
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_confirm_sends_the_sha256_shown_and_a_stale_answer_draws_the_new_preview_for_the_next_press(tmp_path):
    got = run_node(tmp_path, FIND)
    assert got["stale"] == {"refusal": True, "words": ["Words: empty chairs."], "once": 1, "candidates": 0}
    assert got["done"] == {"calls": [["find"], ["find", "1" * 64], ["find", "2" * 64]], "candidates": 1, "refusal": False}
    assert got["bare"] == "absent", "a preview with no sha256 has no button that confirms it"


FETCH = BOUND + r"""
const picked = { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] };
const done = { confirmed: true, sheet: "sheet.png", assets: [{ slot: "beat7", file: "asset-aaaaaaaaaaaa.png" }], message: "1 file." };
const r = open({ view: picked, api: { videoMediaFind: step("find", [shown(1, "Words."), found]),
  videoMediaFetchPicks: step("fetch", [shown(3, "1 file, at most 17 MB, from shelf."), done, shown(4, "Again."), stale(5, "2 files now."), done]) } });
await r.review.open(1, "review"); await settle();
click(btn(r.el, "Find media")); await settle(); click(btn(r.el, "Send the words and search")); await settle();
const pictures = () => tag(r.el, "img").filter((i) => /for slot|were picked/.test(i.attrs.alt || "")).length;
click(btn(r.el, "Fetch the picks")); await settle();
out.asked = { line: byClass(r.el, "wb-cr-fetch-words").map(textOf), button: off(r.el, "Download them") };
click(btn(r.el, "Download them")); await settle();
out.first = pictures();
click(btn(r.el, "Fetch the picks")); await settle();
out.before = pictures();
click(btn(r.el, "Download them")); await settle();
out.stale = { pictures: pictures(), line: byClass(r.el, "wb-cr-fetch-words").map(textOf), refusal: said(r.el).includes("What would be sent changed.") };
click(btn(r.el, "Download them")); await settle();
out.calls = calls.filter((c) => c[0] === "fetch");
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_download_is_shown_first_and_a_stale_one_keeps_the_pictures(tmp_path):
    got = run_node(tmp_path, FETCH)
    assert got["asked"] == {"line": ["1 file, at most 17 MB, from shelf."], "button": False}
    assert got["first"] == 2 and got["before"] == 2
    assert got["stale"] == {"pictures": 2, "line": ["2 files now."], "refusal": True}
    assert got["calls"] == [["fetch"], ["fetch", "3" * 64], ["fetch"], ["fetch", "4" * 64], ["fetch", "5" * 64]]


DIRECTOR_STALE = BOUND + r"""
const director = { ...DIRECTOR, revisable: true, revise_button: "Ask for changes", sent: "Old sentence.", sha256: H(6) };
let reads = 0;
const r = open({ api: { videoDirect: step("direct", [{ confirmed: false, stale: "What would be sent changed. Read it again.", sha256: H(7) }, { confirmed: true, message: "1 edit was applied." }]) } });
const read = r.api.captionsRead;
r.api.captionsRead = async () => { reads += 1; return { ...(await read()), director: reads === 1 ? director : { ...director, sent: "New sentence.", sha256: H(7) } }; };
await r.review.open(1, "review"); await settle();
type(byClass(r.el, "wb-cr-director-field")[0], "shorter cards");
click(btn(r.el, "Ask for changes")); await settle();
out.stale = { refusal: said(r.el).includes("What would be sent changed."), sent: byClass(r.el, "wb-cr-director-sent").map(textOf), kept: byClass(r.el, "wb-cr-director-field")[0].value, calls: calls.length };
click(btn(r.el, "Ask for changes")); await settle();
out.calls = calls;
out.after = byClass(r.el, "wb-cr-director-field")[0].value;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_stale_director_keeps_the_persons_words_and_the_next_press_sends_the_new_sha256(tmp_path):
    got = run_node(tmp_path, DIRECTOR_STALE)
    assert got["stale"] == {"refusal": True, "sent": ["New sentence."], "kept": "shorter cards", "calls": 1}
    assert got["calls"] == [["direct", "shorter cards", "6" * 64], ["direct", "shorter cards", "7" * 64]] and got["after"] == ""


REOPEN = BOUND + r"""
const MAY = [...allowed, "video-media-set"];
const stored = { task: 1, phase: "fetched", found: { ...found, sheet: null }, fetched: { confirmed: true, sheet: "sheet.png", assets: [{ slot: "beat7", file: "asset-aaaaaaaaaaaa.png" }], provided: ["Media provided by shelf."], message: "1 file." } };
const make2 = (set) => {
  const r = open({ view: { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] } });
  r.api.videoMediaSet = async (...args) => { calls.push(["set", args[1]]); return set(args[1]); };
  return createCaptionReview({ api: r.api, project: "proj", entry: () => ({ permissions: { allowed: MAY } }), host: () => "127.0.0.1", refresh: async () => {} });
};
const r = make2((task) => (task === 1 ? stored : { task, phase: "found", found, fetched: null }));
await r.open(1, "review"); await settle();
out.fetched = { candidates: candidates(r.el), pictures: tag(r.el, "img").filter((i) => /for slot|were picked/.test(i.attrs.alt || "")).length, provided: said(r.el).includes("Media provided by shelf.") };
r.el.close(); await settle();
await r.open(2, "review"); await settle();
out.found = { candidates: candidates(r.el), sheet: tag(r.el, "img").filter((i) => (i.attrs.alt || "").includes("candidates")).length };
out.paid = sent.filter((c) => c[0] !== "read").length;
const broken = make2(() => { throw new Error("no"); });
await broken.open(3, "review"); await settle();
out.broken = said(broken.el).includes("What was found before could not be read. Close this and open it again.");
out.gone = typeof (await import("@JS@/longform/lobby-captions.js")).fetchWords;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_review_opened_again_shows_what_was_found_and_fetched_and_searches_nothing(tmp_path):
    got = run_node(tmp_path, REOPEN)
    assert got["fetched"] == {"candidates": 1, "pictures": 2, "provided": True}
    assert got["found"] == {"candidates": 1, "sheet": 1}
    assert got["paid"] == 0 and got["broken"] is True


BODIES = r"""
import * as api from "@JS@/api.js";
import { setToken } from "@JS@/token.js";
const h = "a".repeat(64);
const seen = [];
globalThis.fetch = async (url, o = {}) => { seen.push([o.method || "GET", String(url).replace(/^.*\/projects\/p/, ""), o.body ? JSON.parse(o.body) : null]); return new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } }); };
setToken("t");
for (const call of [() => api.videoMediaFind("p", 1), () => api.videoMediaFind("p", 1, h), () => api.videoMediaFetchPicks("p", 1), () => api.videoMediaFetchPicks("p", 1, h),
  () => api.videoDirect("p", 1, "", h), () => api.videoDirect("p", 1, "w"), () => api.audioFind("p", "music", "calm"), () => api.audioFind("p", "music", "calm", h),
  () => api.audioStarter("p"), () => api.videoMediaSet("p", 1), () => api.videoMediaFind("p", 1, h, { press: "e".repeat(32) }), () => api.videoDirect("p", 1, "", h, { press: "e".repeat(32) }),
  () => api.videoMediaFind("p", 1, undefined, { press: "e".repeat(32) })]) await call();
console.log(JSON.stringify(seen));
"""


@needs_node
def test_the_client_confirms_only_with_a_sha256(tmp_path):
    h = "a" * 64
    assert run_node(tmp_path, BODIES) == [
        ["POST", "/videos/1/media/find", {}], ["POST", "/videos/1/media/find", {"confirm": True, "hash": h}],
        ["POST", "/videos/1/media/fetch-picks", {}], ["POST", "/videos/1/media/fetch-picks", {"hash": h}],
        ["POST", "/videos/1/direct", {"hash": h}], ["POST", "/videos/1/direct", {"revise": "w"}],
        ["POST", "/audio/find", {"kind": "music", "query": "calm"}], ["POST", "/audio/find", {"kind": "music", "query": "calm", "confirm": True, "hash": h}],
        ["POST", "/audio/starter", {}], ["GET", "/videos/1/media", None],
        ["POST", "/videos/1/media/find", {"confirm": True, "hash": h, "press": "e" * 32}], ["POST", "/videos/1/direct", {"hash": h, "press": "e" * 32}], ["POST", "/videos/1/media/find", {}]]


DIRECTOR_UNREAD = BOUND + r"""
const r = open({ api: { videoDirect: step("direct", [{ confirmed: false, message: "Sends the script.", sha256: H(7) }]) } });
const read = r.api.captionsRead;
r.api.captionsRead = async () => ({ ...(await read()), director: { ...DIRECTOR, sent: "Sends the script.", sha256: null } });
await r.review.open(1, "review"); await settle();
click(btn(r.el, DIRECTOR.button)); await settle();
const row = btn(r.el, DIRECTOR.button).parent;
out.said = [...row.walk()].some((n) => textOf(n) === "Nothing was sent. Read what would be sent and press the button again.");
out.calls = calls.length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_director_press_that_only_brings_a_preview_back_is_said_at_the_button(tmp_path):
    assert run_node(tmp_path, DIRECTOR_UNREAD) == {"said": True, "calls": 1}
