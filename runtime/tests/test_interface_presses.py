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
/** Press twice at once, then answer: how many requests went, the sentence drawn and whether the same control can be pressed again. */
async function twice(name, button, how, root) {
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
  const again = button();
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
