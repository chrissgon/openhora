"""The page's part of the draft of a video (package VQ-P11-2): the label under the draft, the "Render it" button, the notice and no draft over the local network, the call of the new write and
its name in the permissions. The pure part is run with Node over the real module; the structure of the dialog is read from its source. No browser, no service. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_draft.py
"""
from __future__ import annotations

import pytest

from interface_kit import INTERFACE, needs_node, run_lobby_node as run_node  # noqa: F401

MODEL = r"""
import * as m from "@JS@/longform/lobby-captions-model.js";
const out = {};
out.label = m.DRAFT_LABEL;
out.lan = m.DRAFT_LAN;
out.edit = [m.canEdit("draft"), m.canEdit("review"), m.canEdit("gate"), m.canEdit(null), m.canEdit("done")];
out.line = [m.draftLine({ seconds: 8, size: 3145728 }), m.draftLine({ seconds: "x", size: -1 }), m.draftLine(null), m.draftLine({ seconds: 12.34 })];
console.log(JSON.stringify(out));
"""


def source(*names):
    return (INTERFACE / "js" / "/".join(names)).read_text(encoding="utf-8")


@needs_node
def test_the_label_the_edit_modes_and_the_line_of_the_draft(tmp_path):
    got = run_node(tmp_path, MODEL)
    assert got["label"] == "draft: smaller and faster than the final video; changes are asked here"
    assert got["lan"] == "The draft is watched and approved only on the page opened where the platform runs."
    assert got["edit"] == [True, True, True, False, False]
    assert got["line"] == ["8 s, 3.1 MB", "", "", "12.3 s"]


DIALOG = r"""
import { createHash } from "node:crypto";
import { waitFor } from "@FAKE@";
const digest = crypto.subtle.digest.bind(crypto.subtle);      // a digest of a loaded machine may be slow: @DELAY@ ms here
crypto.subtle.digest = async (...args) => { await new Promise((r) => setTimeout(r, @DELAY@)); return digest(...args); };
const sha = (text) => createHash("sha256").update(text).digest("hex");
const state = { bytes: "the first draft", served: "", refuse: null, named: null };
function makeDraft(options = {}) {
  const calls = [];
  const o = { host: "127.0.0.1", mode: "draft", ...options };
  const api = {
    captionsRead: async (p, t) => { calls.push(["read"]); return { task: t, media: "a1b2c3d4", mode: o.mode, still: null, draft: { name: "draft-0123456789ab.mp4", sha256: "0".repeat(64), size: 3145728, seconds: 8, approved: false }, view: VIEW() }; },
    videoWatch: async () => { calls.push(["watch"]); state.served = state.bytes; return new Blob([state.bytes], { type: "video/mp4" }); },
    videoDraftApprove: async (p, t, hash) => {
      calls.push(["approve", hash]);
      if (state.refuse) throw Object.assign(new Error(state.refuse), { name: "ApiError", status: 409, word: "refused" });
      return { approved: true, sha256: hash };
    },
    videoStill: async () => new Blob(["png"]), videoCatalogue: async () => ({ blocks: [] }),
    pending: async () => ({ pending: [{ id: 40, kind: "question", task_id: 900 }, { id: 41, kind: "question", task_id: 900 }, { id: 43, kind: "effect", task_id: 900 }] }),
    pendingItem: async (p, id) => ({ id, payload: { draft_sha256: id === 40 ? "f".repeat(64) : (state.named || sha(state.served)) } }),
    answer: async (p, id, text) => { calls.push(["answer", id, text]); return {}; },
    videoRun: async () => { calls.push(["run"]); return { job: "j1" }; },
    pollJob: async (id) => ({ id, state: "done", result: { started: true } }),
  };
  const review = createCaptionReview({ api, project: "proj", entry: () => null, host: () => o.host, refresh: async () => {} });
  return { review, calls, el: review.el };
}
const out = {};
// the draft is drawn only after a digest of its bytes (blobSha256), which no number of turns bounds
const drawn = async (r, more = () => true) => {
  await waitFor(() => labels(r.el).includes("Render it") && more(), () => textOf(r.el));
  await settle();
};

// the draft is waiting: the label, the video of the draft and the button
const a = makeDraft();
await a.review.open(900, "draft"); await drawn(a);
const video = tag(a.el, "video")[0];
out.drawn = { video: Boolean(video), label: video && video.attrs["aria-label"], text: textOf(a.el).includes("draft: smaller and faster than the final video; changes are asked here"),
  button: labels(a.el).includes("Render it"), continueButton: labels(a.el).includes("Continue"), watched: a.calls.filter((c) => c[0] === "watch").length };

// Render it approves the hash of the bytes that are on screen, then answers and runs
a.calls.length = 0;
click(btn(a.el, "Render it")); await settle();
out.render = a.calls.filter((c) => c[0] !== "read" && c[0] !== "watch");
out.shown = sha("the first draft");

// the draft changed between the load and the click: the service refuses the old hash, the page says so and loads the new draft
state.bytes = "the second draft"; state.refuse = "stale_hash: that is not the draft this video waits at";
const b = makeDraft();
await b.review.open(900, "draft"); await drawn(b);
state.bytes = "the third draft";
click(btn(b.el, "Render it"));
await drawn(b, () => textOf(b.el).includes("A newer draft was made"));
out.stale = { approves: b.calls.filter((c) => c[0] === "approve"), answered: b.calls.some((c) => c[0] === "answer" || c[0] === "run"), notice: textOf(b.el).includes("A newer draft was made"),
  watches: b.calls.filter((c) => c[0] === "watch").length, open: b.el.open };
out.second = sha("the second draft");

// two questions are open and one names another draft: the one that names the approved draft is answered, never the first
// (checked in the first scenario: its answer is 41, not 40)

// the open question names another draft than the one on screen: nothing is answered and the current draft is loaded
state.bytes = "the fourth draft"; state.named = "e".repeat(64);
const c = makeDraft();
await c.review.open(900, "draft"); await drawn(c);
click(btn(c.el, "Render it"));
await drawn(c, () => textOf(c.el).includes("A newer draft was made"));
out.other = { approves: c.calls.filter((x) => x[0] === "approve").length, answered: c.calls.some((x) => x[0] === "answer" || x[0] === "run"), notice: textOf(c.el).includes("A newer draft was made"), watches: c.calls.filter((x) => x[0] === "watch").length };
state.named = null;

// over the local network: the notice, no draft API call and no button
state.refuse = null;
const lan = makeDraft({ host: "192.168.1.20" });
await lan.review.open(900, "draft"); await settle();
out.lan = { notice: textOf(lan.el).includes("watched and approved only on the page opened where the platform runs"), calls: lan.calls.filter((c) => c[0] === "watch" || c[0] === "approve").length,
  video: tag(lan.el, "video").length, button: labels(lan.el).includes("Render it") };

// not at the draft: no draft section
const review = makeDraft({ mode: "review" });
await review.review.open(900, "review"); await settle();
out.review = { video: tag(review.el, "video").length, button: labels(review.el).includes("Render it"), watched: review.calls.filter((c) => c[0] === "watch").length };
console.log(JSON.stringify(out));
"""


@needs_node
@pytest.mark.parametrize("delay", [0, 100], ids=["digest-at-once", "digest-after-100-ms"])
def test_the_dialog_at_the_draft_draws_the_label_the_video_and_render_it_and_approves_the_hash_that_was_shown(tmp_path, delay):
    from test_interface_captions import PRELUDE
    got = run_node(tmp_path, PRELUDE.replace("const out = {};\n", "") + DIALOG.replace("@DELAY@", str(delay)))
    assert got["drawn"] == {"video": True, "label": "draft: smaller and faster than the final video; changes are asked here", "text": True, "button": True, "continueButton": False, "watched": 1}
    assert got["render"][0] == ["approve", got["shown"]]
    assert got["render"][1] == ["answer", 41, "continue"], "the question that names the approved draft is answered, not the first open one"
    assert [c[0] for c in got["render"]][:3] == ["approve", "answer", "run"], "approve the shown draft, then answer, then run"
    assert got["stale"]["approves"] == [["approve", got["second"]]], "the hash approved is the one of the bytes loaded, never one read again at the click"
    assert got["stale"]["answered"] is False and got["stale"]["notice"] is True and got["stale"]["watches"] == 2 and got["stale"]["open"] is True
    assert got["other"] == {"approves": 1, "answered": False, "notice": True, "watches": 2}
    assert got["lan"] == {"notice": True, "calls": 0, "video": 0, "button": False}
    assert got["review"] == {"video": 0, "button": False, "watched": 0}


def test_the_api_and_the_permissions_name_the_new_write_and_the_list_names_the_draft_state():
    assert '/videos/${enc(id)}/draft/approve' in source("api.js") and 'videoDraftApprove: "video-draft-approve"' in source("permissions.js")
    assert "Look at the draft" in source("longform", "lobby-video-model.js") and "Look at the draft" in source("longform", "lobby-videos.js")


# The busy notice of a job that failed as busy was the old Lobby's (views/lobby-model.js), deleted with the old page (X-1).
