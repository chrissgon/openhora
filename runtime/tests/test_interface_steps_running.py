"""A video's step that runs, and what it brings back (API-B6, corrections B and C): a lost connection never frees a paid button, only the end of the job or the
service not knowing it does; closing the review loses nothing that was paid for; a preview is put away as it is sent. The real dialog and
js/longform/steps-running.js under the fake document with a stand-in client. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_steps_running.py
"""
from __future__ import annotations

from test_interface_captions import PRELUDE
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

KIT = PRELUDE + r"""
import { keyOf, running, LOST, GONE } from "@JS@/longform/steps-running.js";
import { STEP_LINE } from "@JS@/longform/lobby-captions.js";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const view = { ...VIEW(), slots: [{ slot: "beat7", type: "image", description: "a shop", choice: "stock", search: "shop front", want: "image" }] };
const allowed = [...ALL, "video-media-find", "video-media-websearch", "video-media-fetch-picks", "video-media-approve", "video-media-sheet-file", "video-media-scan-explain"];
const found = { confirmed: true, message: "1 found.", sheet: "sheet-preview.png", slots: [{ slot: "beat7", candidates: [{ col: 1, pick: "shelf:item-1", source: "shelf", licence: "cc0-1.0", title: "A shop" }] }] };
const preview = { confirmed: false, sha256: "c".repeat(64), message: "These words will be searched: shop front." };
const listed = { confirmed: false, sha256: "d".repeat(64), message: "1 file, from shelf." };
const DIRECTOR = { available: true, revisable: false, button: "Propose the edit", sent: "s", items: {}, mark_labels: {}, not_applied: [] };
const sent = [];
const polls = [];
/** The stand-in: each confirm starts a job; `end[job]` answers its poll, which waits while there is no answer. */
const end = {};
const waiting = {};
let jobs = 0;
let lost = 0;
const finish = (id, answer) => { end[id] = answer; if (waiting[id]) waiting[id](); };
const pollJob = (id, every, { signal } = {}) => new Promise((resolve, reject) => {
  polls.push(id);
  const answer = () => {
    if (lost > 0) { lost -= 1; reject(Object.assign(new Error("The service could not be reached."), { status: 0 })); return; }
    const got = end[id];
    if (got === 404) reject(Object.assign(new Error("no such job"), { status: 404 }));
    else resolve({ job: id, state: "done", ...got });
  };
  if (signal) signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")), { once: true });
  if (end[id] !== undefined || lost > 0) answer(); else waiting[id] = answer;
});
const searched = {};
/** The stored set as the service holds it: what the last confirmed search of the video answered. */
const videoMediaSet = async (p, t) => { const got = (end[searched[t]] || {}).result; return got && got.confirmed ? { task: t, phase: "found", found: got, fetched: null } : { task: t, phase: "none", found: null, fetched: null }; };
const start = (name, immediate) => async (p, t, confirm) => {
  sent.push([name, t, Boolean(confirm)]);
  const id = ++jobs;
  if (confirm && (name === "web" || name === "find")) searched[t] = id;
  if (immediate && !confirm) end[id] = { result: immediate };
  return { job: id };
};
const extra = () => ({ pollJob, videoMediaSet, videoMediaWebsearch: start("web", preview), videoMediaFind: start("find", preview), videoDirect: start("direct"),
  videoMediaFetchPicks: start("fetch", listed), videoMediaFile: async () => new Blob(["png"]), videoMediaApprove: async () => { sent.push(["read"]); return { approved: false, sha256: "a".repeat(64), set: { assets: [] } }; } });
function open(options = {}) {
  const base = make({ view: options.view || view, allowed, director: DIRECTOR });
  Object.assign(base.api, extra(), options.api || {});
  const review = createCaptionReview({ api: base.api, project: "proj", entry: () => null, host: () => "127.0.0.1", refresh: async () => {}, retryMs: 5 });
  return { ...base, review, el: review.el };
}
const off = (el, label) => { const b = btn(el, label); return b ? Boolean(b.disabled) : "absent"; };
const paid = () => sent.filter((c) => c[0] === "web" && c[2] === true).length;
const says = (el, line) => textOf(el).includes(line);
const candidates = (el) => byClass(el, "wb-cr-candidate").length;
const SEND = "Send the words and search the web";
const toConfirm = async (r, task) => { await r.review.open(task, "review"); await settle(); click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle(); };
"""
KIT = KIT.replace("return { review, calls, refreshed", "return { api, review, calls, refreshed")

LOSING = KIT + r"""
const r = open();
await r.review.open(1, "review"); await settle();
click(btn(r.el, "Search the web")); await settle();
click(btn(r.el, SEND)); await settle();
const job = jobs;
const line = byClass(r.el, "wb-cr-running");
out.running = { line: line.map(textOf), role: line.map((n) => n.attrs.role), busy: tag(r.el, "section").filter((s) => s.attrs["aria-busy"] === "true").length, confirm: off(r.el, SEND) };
// the connection goes while the job runs, twice over
r.review.el.close(); await settle(); lost = 2;
await r.review.open(1, "review"); await settle();
out.lost = { said: says(r.el, LOST), confirm: off(r.el, SEND), search: off(r.el, "Search the web"), director: off(r.el, "Propose the edit") };
await sleep(60); await settle();
finish(job, { result: found }); await settle();
out.back = { said: says(r.el, LOST), candidates: candidates(r.el), search: off(r.el, "Search the web"), paid: paid(), line: byClass(r.el, "wb-cr-running").length };
// a job that failed after it was paid for: the preview is gone, a second run needs a new one
click(btn(r.el, "Search the web")); await settle(); click(btn(r.el, SEND)); await settle();
finish(jobs, { state: "failed", error: { message: "web_failed: the search gave nothing" } }); await settle();
out.failed = { confirm: off(r.el, SEND), said: says(r.el, "web_failed"), paid: paid() };
// the service no longer knows the job, or answers with another one's
for (const [name, answer] of [["gone", 404], ["other", { op: "video-new", result: {} }], ["elsewhere", { op: "video-media-websearch", project: "other", result: found }]]) {
  const x = open();
  await toConfirm(x, { gone: 2, other: 3, elsewhere: 4 }[name]);
  finish(jobs, answer); await settle();
  out[name] = { said: says(x.el, GONE), search: off(x.el, "Search the web"), candidates: candidates(x.el), kept: Boolean(running(keyOf("proj", { gone: 2, other: 3, elsewhere: 4 }[name]))) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_only_the_end_of_a_job_or_a_service_that_does_not_know_it_frees_a_paid_button(tmp_path):
    got = run_node(tmp_path, LOSING)
    assert got["running"] == {"line": ["This step is running. It can take a few minutes."], "role": ["status"], "busy": 1, "confirm": "absent"}, "the preview is put away as it is sent"
    assert got["lost"] == {"said": True, "confirm": "absent", "search": True, "director": True}
    assert got["back"] == {"said": False, "candidates": 1, "search": False, "paid": 1, "line": 0}
    assert got["failed"] == {"confirm": "absent", "said": True, "paid": 2}
    for name in ("gone", "other", "elsewhere"):
        assert got[name] == {"said": True, "search": False, "candidates": 0, "kept": False}, name


CLOSING = KIT + r"""
// the end comes while the dialog is closed: the first poll on reopening brings it, and the candidates are drawn as if it had stayed open
const r = open();
await toConfirm(r, 1);
r.review.el.close(); await settle();
finish(jobs, { result: found });
await r.review.open(1, "review"); await settle();
out.reopened = { candidates: candidates(r.el), sheet: tag(r.el, "img").filter((i) => i.attrs.alt === "The candidates, drawn on a sheet").length, fetch: off(r.el, "Fetch the picks") === "absent", sent: paid() };
// closed again after it was drawn, and by another mount of the page: nothing is asked again and nothing is lost
r.review.el.close(); await settle();
const again = open();
await again.review.open(1, "review"); await settle();
out.again = { candidates: candidates(again.el), paid: paid(), polls: polls.length, preview: off(again.el, SEND) };
// closed while the request is on its way: no poll is left behind, and the step is kept
let answer;
const slow = open({ api: { videoDirect: () => { sent.push(["direct"]); return new Promise((resolve) => { answer = resolve; }); } } });
await slow.review.open(2, "review"); await settle();
click(btn(slow.el, "Propose the edit")); await settle();
slow.review.el.close(); await settle();
const before = polls.length;
answer({ job: 90 }); await settle();
out.onItsWay = { polls: polls.length - before, kept: Boolean(running(keyOf("proj", 2))) };
const back = open();
await back.review.open(2, "review"); await settle();
out.back = { director: off(back.el, "Propose the edit"), polls: polls.slice(before) };
finish(90, { result: { confirmed: true, message: "1 edit was applied." } }); await settle();
out.done = { director: off(back.el, "Propose the edit"), said: says(back.el, "1 edit was applied.") };
// a set downloaded before this page was open can be read
const fresh = open();
await fresh.review.open(3, "review"); await settle();
out.read = off(fresh.el, "Read the media set");
// a preview with no words draws no button that sends them
const empty = open({ api: { videoMediaWebsearch: async () => { end[++jobs] = { result: {} }; return { job: jobs }; } } });
await empty.review.open(4, "review"); await settle();
click(btn(empty.el, "Search the web")); await settle();
out.empty = off(empty.el, SEND);
console.log(JSON.stringify(out));
"""


@needs_node
def test_closing_the_review_loses_nothing_that_was_paid_for(tmp_path):
    got = run_node(tmp_path, CLOSING)
    assert got["reopened"] == {"candidates": 1, "sheet": 1, "fetch": True, "sent": 1}, "with no pick yet there is nothing to fetch"
    assert got["reopened"]["sent"] == 1
    assert got["again"] == {"candidates": 1, "paid": 1, "polls": 3, "preview": "absent"}, got["again"]
    assert got["onItsWay"] == {"polls": 0, "kept": True}
    assert got["back"] == {"director": True, "polls": [90]}
    assert got["done"] == {"director": False, "said": True}
    assert got["read"] is False and got["empty"] == "absent"
