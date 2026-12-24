"""What a video's costly, outgoing and approving presses show before they send (API-B6, R2 to R6): the sound search sends the words it previewed, a download
of the picked pictures says what and from where and takes a second press, the director cannot be asked for changes with no words, nothing is approved whose
picture is not on the page, and a job left running when the dialog closed is said and waited for. The real dialog under the fake document with a stand-in
client. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_video_confirms.py
"""
from __future__ import annotations

from test_interface_captions import PRELUDE
from test_interface_stock import DIALOG
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

SOUND = PRELUDE + r"""
const sent = [];
const api = {
  captionsRead: async () => ({ task: 900, mode: "review", still: null, view: { ...VIEW(), audio: {} } }),
  audioFind: async (p, kind, query, confirm) => { sent.push([kind, query, Boolean(confirm)]); return { job: confirm ? "found" : "preview" }; },
  pollJob: async (id) => ({ id, state: "done", result: id === "preview" ? { confirmed: false, sha256: "c".repeat(64), kind: "music", query: "calm", message: "These words will be sent to a shelf: calm." }
    : { confirmed: true, find: "f".repeat(12), kind: "music", query: "calm", candidates: [], refused: [], warnings: [], message: "Nothing." } }),
};
const review = createCaptionReview({ api, project: "proj", entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
await review.open(900, "review"); await settle();
const field = () => tag(review.el, "input").find((i) => i.attrs["aria-label"] === "Words to search music online");
type(field(), "calm"); click(btn(review.el, "Find music")); await settle();
type(field(), "loud");
click(btn(review.el, "Send the words and search")); await settle();
out.sent = sent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_sound_search_sends_the_words_it_previewed_and_not_what_was_typed_after(tmp_path):
    got = run_node(tmp_path, SOUND)
    assert got["sent"] == [["music", "calm", False], ["music", "calm", True]]


PICKS = DIALOG + r"""
const picked = (slot, source, n) => ({ ...SLOT, slot, choice: "stock", search: "shop front", want: "image", pick: `${source}:item-${n}` });
const view = { ...STOCK_VIEW(SLOT), slots: [picked("beat7", "shelf", 1), picked("beat8", "loft", 2)] };
const rows = view.slots.map((s) => ({ slot: s.slot, candidates: [{ pick: s.pick, source: s.pick.split(":")[0], licence: "cc0-1.0", title: "A shop", col: 1 }] }));
const r = makeStock({ view, rows });
await r.review.open(900, "review"); await settle();
click(btn(r.el, "Find media")); await settle(); click(btn(r.el, "Send the words and search")); await settle();
const fetched = () => r.calls.filter((c) => c[0] === "fetch").length;
click(btn(r.el, "Fetch the picks")); await settle();
out.first = { sent: fetched(), words: byClass(r.el, "wb-cr-fetch-words").map(textOf), confirm: labels(r.el).includes("Download them") };
click(btn(r.el, "Download them")); await settle();
out.second = { sent: fetched(), words: byClass(r.el, "wb-cr-fetch-words").length, confirm: labels(r.el).includes("Download them") };
// one pick: the singular
const one = makeStock({ view: { ...STOCK_VIEW(SLOT), slots: [picked("beat7", "shelf", 1)] }, rows: [rows[0]] });
await one.review.open(900, "review"); await settle();
click(btn(one.el, "Find media")); await settle(); click(btn(one.el, "Send the words and search")); await settle();
click(btn(one.el, "Fetch the picks")); await settle();
out.one = byClass(one.el, "wb-cr-fetch-words").map(textOf);
// no pick: no button
const none = makeStock({ view: { ...STOCK_VIEW(SLOT), slots: [{ ...SLOT, choice: "stock", search: "shop front", want: "image" }] } });
await none.review.open(900, "review"); await settle();
click(btn(none.el, "Find media")); await settle(); click(btn(none.el, "Send the words and search")); await settle();
out.none = labels(none.el).includes("Fetch the picks");
console.log(JSON.stringify(out));
"""


@needs_node
def test_fetching_the_picks_says_what_is_downloaded_and_from_where_and_takes_a_second_press(tmp_path):
    got = run_node(tmp_path, PICKS)
    assert got["first"] == {"sent": 0, "words": ["1 file, from shelf."], "confirm": True}, "the first press downloads nothing: the line is the service's"
    assert got["second"] == {"sent": 1, "words": 0, "confirm": False}
    assert got["one"] == ["1 file, from shelf."]
    assert got["none"] is False, "with no pick there is nothing to download, and no button"


DIRECTOR = PRELUDE + r"""
const r = make({ director: { available: true, revisable: true, button: "Propose the edit", revise_button: "Ask for changes", sent: "What is sent, and the cost.", items: {}, mark_labels: {}, not_applied: [] },
  runResult: { task: 900, message: "Done." } });
await r.review.open(900, "review"); await settle();
const asked = () => r.calls.filter((c) => c[0] === "direct").map((c) => c[3]);
const change = () => btn(r.el, "Ask for changes");
const field = () => byClass(r.el, "wb-cr-director-field")[0];
out.empty = [Boolean(change().disabled)];
click(change()); await settle();
type(field(), "   ");
out.empty.push(Boolean(change().disabled));
click(change()); await settle();
out.sentEmpty = asked();
type(field(), "shorter cards");
out.filled = Boolean(change().disabled);
click(change()); await settle();
out.sent = asked();
console.log(JSON.stringify(out));
"""


@needs_node
def test_changes_are_asked_of_the_director_only_with_words(tmp_path):
    got = run_node(tmp_path, DIRECTOR)
    assert got["empty"] == [True, True] and got["sentEmpty"] == [], "an empty field would start a whole new paid proposal"
    assert got["filled"] is False and got["sent"] == ["shorter cards"]


APPROVE = DIALOG + r"""
const SHA = "b".repeat(64);
let lost = new Set(["sheet.png", `asset-${SHA.slice(0, 12)}.png`]);
const extra = (clip) => (calls, results) => ({
  videoMediaFile: async (p, t, name) => { calls.push(["file", name]); if (lost.has(name)) throw Object.assign(new Error("no file"), { name: "ApiError", status: 409 }); return new Blob(["png"]); },
  videoMediaApprove: async (p, t, hash) => { calls.push(["approve", hash || null]); return { approved: Boolean(hash), sha256: HASH, credits: [], needs_own_approval: ["beat7"], set: { assets: [] } }; },
  videoMediaApproveAsset: async (p, t, slot, sha256, confirm) => { calls.push(["own", confirm || null]);
    return confirm ? { approved: true, slot, sha256 } : { approved: false, slot, sha256, file: clip ? "sheet.png" : `asset-${sha256.slice(0, 12)}.png`, warning: "A warning.", licence_claim: "" }; },
});
const withSha = (calls, results) => ({ ...extra(false)(calls, results), videoMediaApprove: async (p, t, hash) => { calls.push(["approve", hash || null]);
  return { approved: Boolean(hash), sha256: HASH, credits: [], needs_own_approval: ["beat7"], set: { assets: [{ slot: "beat7", sha256: SHA }] } }; } });
const clipSha = (calls, results) => ({ ...withSha(calls, results), videoMediaApproveAsset: extra(true)(calls, results).videoMediaApproveAsset });
const walk = async (r) => {
  await r.review.open(900, "review"); await settle();
  type(tag(byClass(r.el, "wb-cr-media-slot")[0], "input")[0], "shop front"); click(btn(r.el, "Use these words")); await settle();
  click(btn(r.el, "Find media")); await settle(); click(btn(r.el, "Send the words and search")); await settle();
  click(btn(byClass(r.el, "wb-cr-candidate")[0], "Pick this")); await settle(); click(btn(r.el, "Fetch the picks")); await settle(); click(btn(r.el, "Download them")); await settle();
  click(btn(r.el, "Read the media set")); await settle();
};
const CANNOT = "The picture could not be shown, so it cannot be approved here.";
const said = (r) => byClass(r.el, "wb-cr-no-picture").map(textOf);
const r = makeStock({ extraApi: withSha });
await walk(r);
out.lost = { approve: labels(r.el).includes("Approve the media"), said: said(r), retry: labels(r.el).includes("Try again"), sent: r.calls.filter((c) => c[0] === "approve") };
lost = new Set([`asset-${SHA.slice(0, 12)}.png`]);
click(btn(r.el, "Try again")); await settle();
out.back = { approve: labels(r.el).includes("Approve the media"), said: said(r) };
click(btn(r.el, "Approve the media")); await settle();
out.own = { approve: labels(r.el).includes("Approve this file"), said: said(r), sent: r.calls.filter((c) => c[0] === "own") };
lost = new Set();
click(btn(r.el, "Try again")); await settle();
out.ownBack = { approve: labels(r.el).includes("Approve this file"), said: said(r) };
// a clip is shown by the sheet of the set, and its sentence says so
const c = makeStock({ extraApi: clipSha });
await walk(c);
click(btn(c.el, "Approve the media")); await settle();
out.clip = { approve: labels(c.el).includes("Approve this file"), line: byClass(c.el, "wb-cr-own").map(textOf).join(" ").includes("This clip is not played here") };
out.cannot = CANNOT;
console.log(JSON.stringify(out));
"""


@needs_node
def test_nothing_is_approved_whose_picture_is_not_on_the_page(tmp_path):
    got = run_node(tmp_path, APPROVE)
    cannot = got["cannot"]
    assert got["lost"] == {"approve": False, "said": [cannot], "retry": True, "sent": [["approve", None]]}, "the set was read, and nothing can approve it unseen"
    assert got["back"] == {"approve": True, "said": []}
    assert got["own"] == {"approve": False, "said": [cannot], "sent": [["own", None]]}
    assert got["ownBack"] == {"approve": True, "said": []}
    assert got["clip"] == {"approve": True, "line": True}


LEFT = PRELUDE + r"""
let end = null;
const sent = [];
let asked = [];
const api = {
  captionsRead: async () => ({ task: 900, mode: "review", still: null, view: VIEW(), director: { available: true, button: "Propose the edit", sent: "s", items: {}, mark_labels: {}, not_applied: [] } }),
  videoDirect: async () => { sent.push("direct"); return { job: 7 }; },
  pollJob: (id, every, { signal } = {}) => { asked.push(id); return new Promise((resolve, reject) => {
    end = (state, result, error) => resolve({ id, state, result, error });
    if (signal) signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")), { once: true });
  }); },
};
const review = createCaptionReview({ api, project: "proj", entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
const LINE = "A step you started is still running. This page waits for it.";
const shown = () => ({ line: textOf(review.el).includes(LINE), off: Boolean(btn(review.el, "Propose the edit").disabled) });
await review.open(900, "review"); await settle();
click(btn(review.el, "Propose the edit")); await settle();
review.el.close(); await settle();
await review.open(900, "review"); await settle();
out.again = shown();
click(btn(review.el, "Propose the edit")); await settle();
out.sent = sent.length;
end("done", { confirmed: true, message: "3 edits were applied." }); await settle();
out.done = { ...shown(), said: textOf(review.el).includes("3 edits were applied."), asked: [...asked] };
// a job that fails after the dialog was closed says why
click(btn(review.el, "Propose the edit")); await settle();
review.el.close(); await settle();
await review.open(900, "review"); await settle();
end("failed", null, { message: "the model gave no answer" }); await settle();
out.failed = { ...shown(), said: textOf(review.el).includes("the model gave no answer") };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_step_left_running_when_the_dialog_closed_is_said_and_waited_for(tmp_path):
    got = run_node(tmp_path, LEFT)
    assert got["again"] == {"line": True, "off": True} and got["sent"] == 1, "no second start while the first runs"
    assert got["done"] == {"line": False, "off": False, "said": True, "asked": [7, 7]}
    assert got["failed"] == {"line": False, "off": False, "said": True}
