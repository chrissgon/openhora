"""The video review after its second review (API-B6, R1 to R5 and R7): a late refusal of one video's download changes nothing in another, a connection that came back
is no longer said to be lost, a deleted preview is not asked for, a held Tab moves on, three sentences are true, and the director's transitions are listed. The real
dialog under the fake document with a stand-in client. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_second_look.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from test_interface_steps_running import KIT
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import captions  # noqa: E402

DOWNLOADED = KIT + r"""
import { kept } from "@JS@/longform/steps-running.js";
const two = { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] };
const got = { confirmed: true, sheet: "sheet.png", assets: [{ slot: "beat7", file: "asset-aaaaaaaaaaaa.png" }], message: "1 file." };
const asked = [];
async function downloaded(task) {
  const r = open({ view: two });
  r.api.videoMediaFile = async (p, t, name) => { asked.push([t, name]); return new Blob(["png"]); };
  await r.review.open(task, "review"); await settle();
  click(btn(r.el, "Find media")); await settle(); click(btn(r.el, "Send the words and search")); await settle();
  finish(jobs, { result: found }); await settle();
  click(btn(r.el, "Fetch the picks")); await settle(); click(btn(r.el, "Download them")); await settle();
  finish(jobs, { result: got }); await settle();
  return r;
}
"""

LATE = DOWNLOADED + r"""
const r = await downloaded(1);
let refuse;
const listing = r.api.videoMediaFetchPicks;
r.api.videoMediaFetchPicks = (p, t, hash) => (hash ? new Promise((resolve, reject) => { refuse = reject; }) : listing(p, t));
click(btn(r.el, "Fetch the picks")); await settle(); click(btn(r.el, "Download them")); await settle();
r.review.el.close(); await settle();
await r.review.open(2, "review"); await settle();
r.api.videoMediaFind = async () => { throw new Error("refused here"); };
click(btn(r.el, "Find media")); await settle();
const before = sent.filter((c) => c[0] === "read").length;
refuse(new Error("source_off: not this source")); await settle();
out.late = { reads: sent.filter((c) => c[0] === "read").length - before, shown: tag(r.el, "img").filter((i) => /for slot|were picked/.test(i.attrs.alt || "")).length };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_late_refusal_of_a_download_changes_nothing_in_another_video(tmp_path):
    assert run_node(tmp_path, LATE)["late"] == {"reads": 0, "shown": 0}


REOPENED = DOWNLOADED + r"""
const r = await downloaded(1);
r.review.el.close(); await settle();
asked.length = 0;
// the stored set as the service holds it after the download: the preview sheet is gone
r.api.videoMediaSet = async (p, t) => ({ task: t, phase: "fetched", found: { ...found, sheet: null }, fetched: got });
await r.review.open(1, "review"); await settle();
out.asked = asked.map((c) => c[1]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_preview_sheet_a_download_deleted_is_not_asked_for(tmp_path):
    assert run_node(tmp_path, REOPENED)["asked"] == ["sheet.png", "asset-aaaaaaaaaaaa.png"]


POLLS = KIT + r"""
import { NOT_ANSWERED } from "@JS@/longform/steps-running.js";
async function walk(task, fail) {
  let n = 0;
  const r = open({ api: { pollJob: async (id, every, { onUpdate } = {}) => {
    n += 1;
    const status = fail(n);
    if (status !== null) throw Object.assign(new Error("the service's words"), { status });
    if (onUpdate) onUpdate({ job: id, state: "running" });
    return new Promise(() => {});
  } } });
  await r.review.open(task, "review"); await settle();
  click(btn(r.el, "Propose the edit")); await settle(); await sleep(40); await settle();
  return { lost: says(r.el, LOST), failed: says(r.el, NOT_ANSWERED), off: off(r.el, "Propose the edit"), kept: Boolean(running(keyOf("proj", task))), polls: n };
}
out.back = await walk(1, (n) => (n === 1 ? 0 : null));
out.broken = await walk(2, () => 500);
out.signedOut = await walk(3, () => 401);
console.log(JSON.stringify(out));
process.exit(0);
"""


@needs_node
def test_only_a_connection_that_is_lost_is_said_to_be_and_only_while_it_is(tmp_path):
    got = run_node(tmp_path, POLLS)
    assert got["back"] == {"lost": False, "failed": False, "off": True, "kept": True, "polls": 2}
    assert got["broken"]["lost"] is False and got["broken"]["failed"] is True and got["broken"]["off"] is True and got["broken"]["polls"] > 1
    assert got["signedOut"] == {"lost": False, "failed": False, "off": True, "kept": True, "polls": 1}, "the page asks for the sign-in; nothing is asked again here"


KEYS = KIT + r"""
const r = open();
await r.review.open(1, "review"); await settle();
const stopped = (key, repeat) => { let prevented = false; for (const fn of btn(r.el, "Search the web").listeners.keydown || []) fn({ key, repeat, preventDefault: () => { prevented = true; } }); return prevented; };
out.held = ["Enter", " ", "Tab", "ArrowDown", "PageDown"].map((k) => stopped(k, true));
out.once = [stopped("Enter", false), stopped(" ", false)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_only_a_held_enter_or_space_is_ignored(tmp_path):
    got = run_node(tmp_path, KEYS)
    assert got["held"] == [True, True, False, False, False] and got["once"] == [False, False]


GONE_AFTER = KIT + r"""
let reads = 0;
const r = open({ api: { pollJob: async () => { throw Object.assign(new Error("no such job"), { status: 404 }); } } });
const read = r.api.captionsRead;
r.api.captionsRead = async (...a) => { reads += 1; return read(...a); };
await r.review.open(900, "review"); await settle();
const before = reads;
click(btn(r.el, "Continue")); await settle();
out.gone = { said: says(r.el, GONE), reads: reads - before };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_review_is_said_to_be_read_again_only_when_it_was(tmp_path):
    got = run_node(tmp_path, GONE_AFTER)["gone"]
    assert got["said"] is True and got["reads"] >= 1, got


SOUNDS_KEPT = KIT + r"""
const bare = { ...view, audio: { bed: null, events: [], sfx: [], library: { music: [{ id: "bed-1" }], sfx: [] } } };
const r = open({ view: bare, api: { audioFind: async (p, kind, words, confirm) => { const id = ++jobs; end[id] = { result: confirm ? { confirmed: true, find: "f1", kind, message: "1 sound.", candidates: [{ candidate: "c1", title: "A", source: "shelf", licence: "cc0-1.0" }] } : { confirmed: false, sha256: "c".repeat(64), kind, message: "words" } }; return { job: id }; } } });
const x = make({ view: bare, allowed: [...allowed, "video-audio-approve", "audio-find"], director: DIRECTOR });
Object.assign(x.api, extra(), { audioFind: r.api.audioFind });
let show;
x.api.videoMediaFile = () => new Promise((resolve) => { show = () => resolve(new Blob(["png"])); });
const review = createCaptionReview({ api: x.api, project: "proj", entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
await review.open(5, "review"); await settle();
const field = tag(review.el, "input").find((i) => i.attrs["aria-label"] === "Words to search music online");
field.value = "rain"; (field.listeners.input || []).forEach((fn) => fn({}));
click(btn(review.el, "Find music")); await settle(); click(btn(review.el, "Send the words and search")); await settle();
out.found = candidates(review.el);
click(btn(review.el, "Read the media set")); await settle();
review.el.close(); await settle();
show(); await settle();
await review.open(5, "review"); await settle();
out.back = candidates(review.el);
console.log(JSON.stringify(out));
"""


@needs_node
def test_an_answer_that_arrives_after_the_close_forgets_no_sound(tmp_path):
    got = run_node(tmp_path, SOUNDS_KEPT)
    assert got["found"] == 1 and got["back"] == 1


LISTED = KIT + r"""
const effects = [{ id: "e1", kind: "punch", word_from: null, word_to: null, lost: true }];
const transitions = KINDS.map((kind, n) => (n === 0 ? { id: "t1", kind, beat: 2, lost: false } : { id: `t${n + 1}`, kind, word: n, lost: false }));
transitions.push({ id: "t9", kind: "dip", word: null, lost: true });
const r = open({ view: { ...view, effects, transitions } });
await r.review.open(1, "review"); await settle();
const list = tag(r.el, "ul").find((u) => u.attrs["aria-label"] === "Effects");
out.lines = list.children.map((li) => textOf(tag(li, "p")[0]));
click(btn(list.children[1], "Remove")); await settle();
out.sent = r.calls.filter((c) => c[0] === "edit").map((c) => c[4]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_lost_effect_and_every_transition_are_listed_in_words(tmp_path):
    got = run_node(tmp_path, LISTED.replace("KINDS", repr(list(captions.TRANSITION_KINDS))))
    names = ["Glitch", "Bloom", "Zoom blur", "Blur to a card", "Dip", "Slide", "Zoom"]
    assert len(captions.TRANSITION_KINDS) == len(names), "a new kind of transition needs a plain name"
    want = ["Zoom in: its words are gone", "Glitch transition at beat 2"]
    want += [f"{name} transition at word {n}" for n, name in enumerate(names) if n]
    want.append("Dip transition: its place is gone")
    assert got["lines"] == want
    assert got["sent"] == [[{"op": "transition", "id": "t1", "remove": True}]]
