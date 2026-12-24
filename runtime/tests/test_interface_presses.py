"""One press, one request (API-B6): for each write that a control of the video pages sends, two fast presses send it once, and a refusal of the service
and a failed job each draw the service's own sentence and leave the control usable. The real modules under the fake document, with a stand-in client
that holds each answer until the run lets it go. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_presses.py
"""
from __future__ import annotations

from test_interface_captions import LOOKS_PRELUDE
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

# A stand-in call: it is recorded, and waits until the run answers it. `fail` refuses it; a job's end is `jobs.state`.
HELD = r"""
const sent = [];
let gate = null;
const jobs = { state: "done", result: { started: true } };
const held = (name, answer) => (...args) => { sent.push(name); return new Promise((resolve, reject) => { gate = { ok: () => resolve(answer(...args)), no: (text) => reject(Object.assign(new Error(text), { name: "ApiError", status: 409, word: "refused" })) }; }); };
const pollJob = async (id) => ({ id, state: jobs.state, result: jobs.result, error: jobs.state === "failed" ? { message: `job ${id} broke` } : null });
/** Press twice at once, then answer: how many requests went, the sentence drawn and whether the control (or the one that leads back to it) can be pressed. */
async function twice(name, button, how, root, back = button) {
  sent.length = 0;
  gate = null;
  const first = button();
  click(first); click(first);
  await settle();
  const one = sent.filter((n) => n === name).length;
  jobs.state = how === "job" ? "failed" : "done";
  if (how === "refusal") gate.no(`refused: ${name} is not allowed`); else gate.ok();
  await settle();
  const text = textOf(root);
  const again = back();
  return { sent: one, said: how === "refusal" ? text.includes(`refused: ${name} is not allowed`) : how === "job" ? text.includes("broke") : true, free: Boolean(again) && !again.disabled };
}
"""


@needs_node
def test_two_presses_save_one_edit_and_draw_one_picture_of_the_looks(tmp_path):
    body = LOOKS_PRELUDE.replace("const review = createCaptionReview({ api, project:", "Object.assign(api, o.hold || {});\n  const review = createCaptionReview({ api, project:") + HELD + r"""
for (const how of ["ok", "refusal"]) {
  const r = make({ still: "still-ffffffffffff.png", view: withLooks(looksOf()), hold: { captionsEdit: held("captionsEdit", () => ({})), pollJob } });
  await r.review.open(900, "review"); await settle();
  click(word(r.el, "a")); await settle();
  out[`edit ${how}`] = await twice("captionsEdit", () => btn(r.el, "Remove the word"), how, r.el);
}
for (const how of ["ok", "refusal", "job"]) {
  const r = make({ still: "still-ffffffffffff.png", view: withLooks(looksOf()), hold: { videoLookStills: held("videoLookStills", () => ({ job: "jl" })), pollJob } });
  await r.review.open(900, "review"); await settle();
  out[`looks ${how}`] = await twice("videoLookStills", () => btn(r.el, "Show the looks on my frame"), how, r.el);
}
console.log(JSON.stringify(out));
"""
    got = run_node(tmp_path, body)
    assert set(got) == {"edit ok", "edit refusal", "looks ok", "looks refusal", "looks job"}
    assert got == {name: {"sent": 1, "said": True, "free": True} for name in got}


SECTION = r"""
import { byClass, click, textOf } from "@FAKE@";
import { createVideos } from "@JS@/longform/lobby-videos.js";
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 0)); };
const tag = (root, name) => [...root.walk()].filter((n) => n.tagName === name.toUpperCase());
const labelled = (root, text) => tag(root, "button").find((b) => textOf(b) === text);
const fire = (node, type) => (node.listeners[type] || []).forEach((fn) => fn({ target: node }));
""" + HELD + r"""
const R = (media, task, task_state) => ({ media, created_at: "2026-10-04T09:00:00Z", updated_at: "2026-10-04T09:20:00Z", size: 10, type: "video/mp4", raw_kept: true, task, task_state, delivered_at: null });
const api = {
  mediaList: async () => ({ recordings: [R("a4000000aaaaaaaa", 4, "ready"), R("b5000000aaaaaaaa", null, null)], used_bytes: 0, quota_bytes: 10 }),
  artifacts: async () => ({ artifacts: [{ path: "docs/marketing/content/launch-day.md" }] }),
  videoChecklist: async () => ({ version: 1, title: "t", items: [], advice: "a" }),
  mediaIn: held("mediaIn", () => ({ media: "ee000000ffffffff" })),
  videoNew: held("videoNew", () => ({ job: 11 })),
  videoRun: held("videoRun", () => ({ job: 12 })),
  videoStoryboard: held("videoStoryboard", () => ({ job: 13 })),
  videoStoryboardFile: async () => new Blob(["p"]),
  pollJob,
};
const make = async () => {
  const section = createVideos({ api, project: "p", entry: () => null, refresh: async () => {}, host: () => "127.0.0.1" });
  section.update({ status: { pending: [] } }, true, 1);
  await settle();
  const select = tag(section.el, "select")[0];
  select.value = "docs/marketing/content/launch-day.md"; fire(select, "change");
  return section;
};
const itemOf = (section, media) => byClass(section.el, "wb-vd-item").find((n) => n.attrs["data-media"] === media);
for (const how of ["refusal", "job"]) {
  const a = await make();
  out[`start ${how}`] = await twice("videoNew", () => labelled(itemOf(a, "b5000000aaaaaaaa"), "Start"), how, a.el);
  const b = await make();
  out[`run ${how}`] = await twice("videoRun", () => labelled(itemOf(b, "a4000000aaaaaaaa"), "Run"), how, b.el);
  const c = await make();
  jobs.result = { sheet: "sheet.png", key: "k", beats: [] };
  out[`storyboard ${how}`] = await twice("videoStoryboard", () => labelled(c.el, "Draw the storyboard"), how, c.el);
  jobs.result = { started: true };
}
// the upload: a chosen file stays chosen after a refusal, so the same button sends it again
const d = await make();
const input = tag(d.el, "input")[0];
input.files = [{ size: 10, type: "video/mp4" }]; fire(input, "change");
out["upload refusal"] = await twice("mediaIn", () => labelled(d.el, "Upload and start"), "refusal", d.el);
console.log(JSON.stringify(out));
"""


@needs_node
def test_two_presses_start_run_draw_and_upload_once(tmp_path):
    got = run_node(tmp_path, "const out = {};\n" + SECTION)
    assert set(got) == {"start refusal", "start job", "run refusal", "run job", "storyboard refusal", "storyboard job", "upload refusal"}
    assert got == {name: {"sent": 1, "said": True, "free": True} for name in got}


# The writes of API-B6b: the dialog with a stand-in client that holds the one call under test and answers every other at once.
COSTLY = r"""
import { byClass, click, textOf } from "@FAKE@";
import { createCaptionReview } from "@JS@/longform/lobby-captions.js";
const proto = Object.getPrototypeOf(document.createElement("dialog"));
proto.showModal = function () { this.open = true; };
proto.close = function () { this.open = false; (this.listeners.close || []).forEach((fn) => fn({})); };
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 0)); };
const tag = (root, name) => [...root.walk()].filter((n) => n.tagName === name.toUpperCase());
const btn = (root, label) => tag(root, "button").find((b) => textOf(b) === label);
const type = (node, value) => { node.value = value; (node.listeners.input || []).forEach((fn) => fn({})); };
""" + HELD + r"""
const SHA = "b".repeat(64);
const view = { revision: 1, words: [{ index: 0, text: "Aster", segment: 0, chunk: 0 }], chunks: [{ chunk: 0, words: [0] }], retakes: [], beats: [], animations: [], counts: {},
  slots: [{ slot: "beat7", type: "image", description: "a shop", choice: "stock", search: "shop front", want: "image", pick: "shelf:item-1" }],
  audio: { library: { music: [{ id: "calm" }], sfx: [] }, events: {}, sfx: [], bed: { item: "calm" } } };
const found = { confirmed: true, message: "found", slots: [{ slot: "beat7", candidates: [{ pick: "shelf:item-1", source: "shelf", licence: "cc0-1.0", title: "A shop", col: 1 }] }] };
const results = {
  videoMediaFind: (p, t, confirm) => (confirm ? found : { confirmed: false, sha256: "c".repeat(64), message: "words" }),
  videoMediaWebsearch: () => ({ confirmed: false, sha256: "c".repeat(64), message: "web words", slots: [], skipped: [] }),
  videoMediaFetchPicks: (p, t, hash) => (!hash ? { confirmed: false, sha256: "c".repeat(64), message: "1 file." } : { confirmed: true, assets: [], sheet: "sheet.png", provided: [], message: "fetched" }),
  videoMediaScanExplain: () => ({ confirmed: false, sha256: "c".repeat(64), message: "text", confirm: "Send this text and explain it", slots: [], left_out: [] }),
  videoDirect: () => ({ confirmed: true, message: "proposed" }),
  audioFind: (p, kind, query, confirm) => (confirm ? { confirmed: true, find: "f".repeat(12), kind, candidates: [{ candidate: "c1", title: "Calm" }], refused: [], warnings: [] } : { confirmed: false, sha256: "c".repeat(64), kind, message: "words" }),
  audioFetch: (p, find, candidate, confirm) => (confirm ? { confirmed: true, fetched: true, warnings: [] } : { confirmed: false, sha256: "c".repeat(64), fetched: false, message: "words", warnings: [] }),
};
const answers = {
  videoMediaApprove: (p, t, hash) => ({ approved: Boolean(hash), sha256: "a".repeat(64), needs_own_approval: ["beat7"], set: { assets: [{ slot: "beat7", sha256: SHA }] }, explained: { available: true, button: "Explain the text found", slots: [] } }),
  videoMediaApproveAsset: (p, t, slot, sha256, confirm) => (confirm ? { approved: true } : { approved: false, file: `asset-${sha256.slice(0, 12)}.png`, warning: "w" }),
  videoAudioApprove: (p, t, hash) => ({ needed: true, approved: Boolean(hash), sha256: "c".repeat(64), set: {}, lines: [] }),
  videoDraftApprove: () => ({ approved: true }),
  audioKeep: (p, find, candidate, id, confirm) => ({ preview: { id: "calm-2", licence: "cc0-1.0" } }),
};
async function make(mode) {
  let holding = null;
  const ends = {};
  const api = {
    captionsRead: async () => ({ task: 900, mode, still: null, view: structuredClone(view), draft: mode === "draft" ? { sha256: "d" } : undefined,
      director: { available: true, button: "Propose the edit", sent: "s", items: {}, mark_labels: {}, not_applied: [] } }),
    videoWatch: async () => new Blob(["v"]), videoMediaFile: async () => new Blob(["p"]), audioListenFile: async () => new Blob(["a"]),
    pending: async () => ({ pending: [] }), pollJob: async (id) => (holding && jobs.state === "failed" ? pollJob(id) : { id, state: "done", result: ends[id] }),
  };
  for (const [name, answer] of Object.entries(results)) api[name] = async (...args) => { sent.push(name); ends[name] = answer(...args); return { job: name }; };
  for (const [name, answer] of Object.entries(answers)) api[name] = async (...args) => { sent.push(name); return answer(...args); };
  const review = createCaptionReview({ api, project: "p", entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
  await review.open(900, mode); await settle();
  /** From now on the call `name` is held until the run answers it; a job's answer is its start. */
  const hold = (name) => { holding = name; api[name] = held(name, name in results ? (...args) => { ends[name] = results[name](...args); return { job: name }; } : answers[name]); };
  return { root: review.el, hold };
}
const press = async (r, ...labels) => { for (const label of labels) { const b = btn(r.root, label); if (!b) throw new Error(`no button ${label}: ${tag(r.root, "button").map(textOf)}`); click(b); await settle(); } };
const words = async (r) => { type(tag(r.root, "input").find((i) => i.attrs["aria-label"] === "Words to search music online"), "calm"); };
const PICKED = ["Find media", "Send the words and search"];
const FETCHED = [...PICKED, "Fetch the picks", "Download them"];
const SCENES = {
  videoMediaFind: { steps: ["Find media"], label: "Send the words and search", back: "Find media", job: true },      // the preview is put away as it is sent
  videoMediaWebsearch: { steps: [], label: "Search the web", job: true },
  videoMediaFetchPicks: { steps: [...PICKED, "Fetch the picks"], label: "Download them", back: "Fetch the picks", job: true },
  videoMediaScanExplain: { steps: [...FETCHED, "Read the media set"], label: "Explain the text found", job: true },
  videoDirect: { steps: [], label: "Propose the edit", job: true },
  videoMediaApprove: { steps: [...FETCHED, "Read the media set"], label: "Approve the media" },
  videoMediaApproveAsset: { steps: [...FETCHED, "Read the media set", "Approve the media"], label: "Approve this file" },
  videoAudioApprove: { steps: ["Read the sounds"], label: "Approve these sounds" },
  videoDraftApprove: { steps: [], label: "Render it", mode: "draft" },
  audioFind: { steps: [], typed: true, label: "Find music", job: true },
  audioFetch: { steps: ["Find music", "Send the words and search"], typed: true, label: "Listen", job: true },
  audioKeep: { steps: ["Find music", "Send the words and search", "Listen", "Download to listen"], typed: true, label: "Keep" },
};
for (const [name, scene] of Object.entries(SCENES)) {
  for (const how of scene.job ? ["refusal", "job"] : ["refusal"]) {
    jobs.state = "done";
    const r = await make(scene.mode || "review");
    if (scene.typed) await words(r);
    await press(r, ...scene.steps);
    r.hold(name);
    out[`${name} ${how}`] = await twice(name, () => btn(r.root, scene.label), how, r.root, () => btn(r.root, scene.back || scene.label));
  }
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_two_presses_search_fetch_propose_and_approve_once(tmp_path):
    got = run_node(tmp_path, "const out = {};\n" + COSTLY)
    assert len(got) == 19 and len({name.split()[0] for name in got}) == 12
    assert got == {name: {"sent": 1, "said": True, "free": True} for name in got}


LAN = r"""
const out = {};
""" + COSTLY.split("for (const [name, scene]")[0].replace('host: () => "127.0.0.1"', 'host: () => "192.168.1.20"') + r"""
for (const mode of ["review", "draft"]) {
  const r = await make(mode);
  out[mode] = tag(r.root, "button").map(textOf);
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_over_the_local_network_no_control_the_service_refuses_is_drawn(tmp_path):
    got = run_node(tmp_path, LAN)
    refused = {"Find media", "Send the words and search", "Search the web", "Fetch the picks", "Approve the media", "Propose the edit", "Ask for changes", "Find music",
               "Find sound effects", "Read the sounds", "Show the looks on my frame", "Render it"}
    assert got["review"] and not refused & set(got["review"]) and not refused & set(got["draft"])
