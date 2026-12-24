"""A video's presses belong to the project and the video they were made on (API-B6, correction A). The page's mount of the videos and the two kept modules
under the fake document with a stand-in client: a review left open over another project, a recording still going up when the project changes, a list that
answers late, and words typed for one video. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_video_projects.py
"""
from __future__ import annotations

from test_interface_app_longform import node, state_of
from test_interface_captions import PRELUDE
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

OTHER = "0a1b2c3d4e5f"
REC = {"media": "9f8e7d6c5b4a39281706", "created_at": "2026-12-10T10:00:00Z", "size": 10, "task": 4, "task_state": "waiting", "raw_kept": True, "delivered_at": None, "type": "video/mp4"}
STATUS = {"requests": [], "tasks": [], "pending": [{"id": 7, "task_id": 4, "kind": "question", "title": "Check the captions"}], "held": []}

# the client's calls of the videos that the harness of the long forms does not have
CLIENT = r"""
globalThis.location = { hostname: "127.0.0.1", host: "127.0.0.1:8765", hash: "", protocol: "http:" };
const proto = Object.getPrototypeOf(document.createElement("dialog"));
if (!proto.showModal) proto.showModal = function () { this.open = true; };
if (!proto.close) proto.close = function () { this.open = false; (this.listeners.close || []).forEach((f) => f({})); };
const OTHER = "@OTHER@";
const VIEW = { revision: 1, words: [{ index: 0, text: "Aster", segment: 0, chunk: 0 }], chunks: [{ chunk: 0, words: [0] }], retakes: [], beats: [], animations: [], counts: {},
  slots: [{ slot: "beat7", type: "image", description: "a shop", choice: "stock", search: "shop front", want: "image" }] };
const waits = {};
const gate = (name) => new Promise((resolve) => { waits[name] = resolve; });
Object.assign(api, {
  captionsRead: log("captionsRead", () => ({ task: 4, mode: "review", still: null, view: VIEW, director: { available: true, revisable: false, button: "Propose the edit", sent: "s", items: {}, mark_labels: {}, not_applied: [] } })),
  videoMediaWebsearch: log("videoMediaWebsearch", () => ({ job: 1 })),
  videoDirect: log("videoDirect", () => ({ job: 2 })),
  videoStoryboard: log("videoStoryboard", () => ({ job: 3 })),
  pollJob: async (id) => ({ id, state: "done", result: id === 1 ? { confirmed: false, message: "These words will be searched: shop front." } : {} }),
});
""".replace("@OTHER@", OTHER)


@needs_node
def test_a_review_left_open_is_closed_when_the_page_goes_to_another_project(tmp_path):
    got = node(tmp_path, state_of(tmp_path, "videos", media={"recordings": [REC], "used_bytes": 1, "quota_bytes": 10}, status=STATUS), CLIENT + r"""
press(panel(), "Check the captions"); await settle();
press(dialogOf(), "Search the web"); await settle();
const before = calls.length;
await go(`#/p/${OTHER}/object/videos/project`);
const open = Boolean(dialogOf());
if (open) { press(dialogOf(), "Send the words and search the web"); await settle(); }
console.log(JSON.stringify({ open, later: calls.slice(before).filter((c) => c[0].startsWith("videoMedia") || c[0] === "videoDirect").map((c) => c.slice(0, 2)) }));
""")
    assert got == {"open": False, "later": []}


ALONE = PRELUDE + r"""
const r = make({ director: { available: true, revisable: true, button: "Propose the edit", revise_button: "Ask for changes", sent: "s", items: {}, mark_labels: {}, not_applied: [] },
  view: { ...VIEW(), audio: {} }, allowed: [...ALL, "audio-find"] });
let at = "proj";
const review = createCaptionReview({ api: r.api, get project() { return at; }, entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
await review.open(900, "review"); await settle();
at = "other";
click(btn(review.el, "Propose the edit")); await settle();
click(btn(review.el, "Continue")); await settle();
out.named = [...new Set(r.calls.filter((c) => c[0] !== "poll").map((c) => c[1]))];
// the words typed for one video are not offered for another
at = "proj";
await review.open(900, "review"); await settle();
const field = () => byClass(review.el, "wb-cr-director-field")[0];
const sound = () => tag(review.el, "input").find((i) => i.attrs["aria-label"] === "Words to search music online");
type(field(), "cut the intro"); type(sound(), "calm piano");
review.el.close(); await settle();
await review.open(901, "review"); await settle();
out.other = { revise: field().value, off: Boolean(btn(review.el, "Ask for changes").disabled), sound: sound().value };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_review_keeps_the_project_it_was_opened_for_and_no_words_of_another_video(tmp_path):
    got = run_node(tmp_path, ALONE.replace("return { review, calls,", "return { api, review, calls,"))
    assert got["named"] == ["proj"], "every read, press and re-read names the project of the open"
    assert got["other"] == {"revise": "", "off": True, "sound": ""}


UPLOAD = CLIENT + r"""
api.artifacts = log("artifacts", () => ({ artifacts: [{ path: "docs/marketing/content/2027-11-02-aster-lane.md" }] }));
api.mediaIn = log("mediaIn", async () => { await gate("upload"); return { media: "abcdefabcdefabcd" }; });
api.videoNew = log("videoNew", () => ({ job: 5 }));
const section = () => panel().querySelector(".wb-vd-sec");
const find = (cls) => [...section().walk()].find((n) => (n.attrs.class || "").split(" ").includes(cls));
const choose = () => {
  const post = find("wb-vd-post"); post.value = "docs/marketing/content/2027-11-02-aster-lane.md"; (post.listeners.change || []).forEach((f) => f({}));
  const file = find("wb-vd-file"); file.files = [{ name: "take.mp4", size: 10, type: "video/mp4" }]; (file.listeners.change || []).forEach((f) => f({}));
};
choose(); await settle();
press(section(), "Upload and start"); await settle();
await go(`#/p/${OTHER}/object/videos/project`);
waits.upload(); await settle();
const note = textOf(find("wb-vd-note"));
const left = { post: find("wb-vd-post").value, off: Boolean(find("wb-vd-upload").disabled) };
// the storyboard drawn now is of the project on screen
choose(); await settle();
press(section(), "Draw the storyboard"); await settle();
console.log(JSON.stringify({ video: calls.filter((c) => c[0] === "videoNew").map((c) => c[1]), board: calls.filter((c) => c[0] === "videoStoryboard").map((c) => c[1]), note, left }));
"""


@needs_node
def test_a_recording_goes_to_the_project_it_was_sent_from_and_the_other_project_starts_clean(tmp_path):
    scenario = state_of(tmp_path, "videos", media={"recordings": [REC], "used_bytes": 1, "quota_bytes": 10}, status=STATUS)
    got = node(tmp_path, scenario, UPLOAD)
    assert got["video"] == [scenario["pid"]], "the video is started where the recording went"
    assert got["board"] == [OTHER]
    assert got["note"] == "" and got["left"] == {"post": "", "off": True}, "nothing of the first project stands over the second"


LATE = CLIENT + r"""
const rec = (media) => ({ recordings: [{ media, created_at: "2026-12-10T10:00:00Z", size: 10, task: 4, task_state: "waiting", raw_kept: true }], used_bytes: 1, quota_bytes: 10 });
let first = true;
api.mediaList = log("mediaList", async (p) => { if (p === S.pid) { if (first) { first = false; await gate("list"); } return rec("aaaaaaaaaaaaaaaa"); } return rec("bbbbbbbbbbbbbbbb"); });
m.dispose(); m = mount(ctx()); await settle(); m.update(ctx()); await settle();
await go(`#/p/${OTHER}/object/videos/project`);
if (waits.list) { waits.list(); await settle(); }
console.log(JSON.stringify({ list: textOf(panel().querySelector(".wb-vd-list")), held: Boolean(waits.list) }));
"""


@needs_node
def test_a_list_that_answers_late_is_not_shown_for_the_project_now_on_screen(tmp_path):
    got = node(tmp_path, state_of(tmp_path, "videos", status=STATUS), LATE)
    assert "aaaaaaaa" not in got["list"] and "bbbbbbbb" in got["list"], got
