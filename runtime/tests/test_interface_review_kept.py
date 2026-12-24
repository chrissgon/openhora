"""What the video review keeps (API-B6, correction F): a typed caption the service refused as out of date, the keyboard's place after a press, and five guarantees that
nothing tested: the person's own approval of a web file only under the picture of its sha256, a step let go when its job ends, a lock that is one video's, a late answer
drawn nowhere, and no earlier download shown while a new one runs. The real dialog under the fake document. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_review_kept.py
"""
from __future__ import annotations

from test_interface_steps_running import KIT
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

OWN = KIT + r"""
const SHA = "c".repeat(64);
const approved = (file) => { const r = open(); r.api.videoMediaApprove = async () => ({ approved: true, sha256: "a".repeat(64), needs_own_approval: ["beat7"], set: { assets: [{ slot: "beat7", sha256: SHA }] } });
  r.api.videoMediaApproveAsset = async () => ({ approved: false, file, warning: "w" }); return r; };
for (const [name, file] of [["same", `asset-${SHA.slice(0, 12)}.png`], ["another", `asset-${"d".repeat(12)}.png`]]) {
  const r = approved(file);
  await r.review.open(1, "review"); await settle();
  click(btn(r.el, "Read the media set")); await settle();
  out[name] = { button: off(r.el, "Approve this file"), picture: tag(r.el, "img").filter((i) => i.attrs.alt === "The file for slot beat7").length };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_web_file_is_approved_only_under_the_picture_of_its_sha256(tmp_path):
    got = run_node(tmp_path, OWN)
    assert got == {"same": {"button": False, "picture": 1}, "another": {"button": "absent", "picture": 0}}


STEPS = KIT + r"""
// a poll that ignores the dialog's abort: its answer comes after another video was opened
const held = [];
const r = open({ api: { pollJob: (id) => new Promise((resolve) => held.push((result) => resolve({ job: id, state: "done", result }))) } });
await r.review.open(1, "review"); await settle();
click(btn(r.el, "Propose the edit")); await settle();
out.locked = off(r.el, "Propose the edit");
r.review.el.close(); await settle();
await r.review.open(2, "review"); await settle();
out.other = off(r.el, "Propose the edit");      // the lock is the first video's
// the first video is opened again, which waits for its step, then left for the second: the end comes to a dialog that shows another video
r.review.el.close(); await settle();
await r.review.open(1, "review"); await settle();
r.review.el.close(); await settle();
await r.review.open(2, "review"); await settle();
for (const answer of held.splice(0)) answer({ message: "1 edit was applied." });
await settle();
out.late = { said: says(r.el, "1 edit was applied."), free: off(r.el, "Propose the edit") };
// the end of a job lets go of the step
const x = open();
await x.review.open(3, "review"); await settle();
click(btn(x.el, "Propose the edit")); await settle();
out.kept = Boolean(running(keyOf("proj", 3)));
finish(jobs, { result: { confirmed: true, message: "done" } }); await settle();
out.freed = Boolean(running(keyOf("proj", 3)));
// a second download keeps what stands until it is done: a stale answer would have deleted nothing
const two = { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] };
const y = open({ view: two });
await y.review.open(4, "review"); await settle();
const run = async () => { click(btn(y.el, "Fetch the picks")); await settle(); click(btn(y.el, "Download them")); await settle(); };
const pictures = () => tag(y.el, "img").filter((i) => /for slot|were picked/.test(i.attrs.alt || "")).length;
click(btn(y.el, "Find media")); await settle(); click(btn(y.el, "Send the words and search")); await settle(); finish(jobs, { result: found }); await settle();
await run(); finish(jobs, { result: { confirmed: true, sheet: "sheet.png", assets: [{ slot: "beat7", file: "asset-aaaaaaaaaaaa.png" }], message: "1 file." } }); await settle();
click(btn(y.el, "Read the media set")); await settle();
out.first = { pictures: pictures(), approve: off(y.el, "Approve the media") };
await run();
out.second = { pictures: pictures(), approve: off(y.el, "Approve the media"), missing: byClass(y.el, "wb-cr-no-picture").length };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_step_locks_one_video_is_let_go_at_its_end_and_draws_nothing_late(tmp_path):
    got = run_node(tmp_path, STEPS)
    assert got["locked"] is True and got["other"] is False
    assert got["late"] == {"said": False, "free": False}
    assert got["kept"] is True and got["freed"] is False
    assert got["first"] == {"pictures": 2, "approve": False}, got
    assert got["second"] == {"pictures": 2, "approve": True, "missing": 0}, "the earlier set stays, its approval off, until the download is done or has failed"


STALE = KIT + r"""
const r = open();
const wordIn = (el, w) => [...el.walk()].find((n) => n.tagName === "BUTTON" && textOf(n) === w);
let fail = true;
const read = r.api.captionsRead;
let reads = 0;
r.api.captionsRead = async (...a) => { reads += 1; if (reads > 1 && fail) throw new Error("The service could not be reached."); return read(...a); };
r.api.captionsEdit = async () => { throw Object.assign(new Error("refused: stale_revision revision"), { name: "ApiError", status: 409, word: "refused" }); };
await r.review.open(1, "review"); await settle();
click(wordIn(r.el, "Aster")); await settle();
const field = tag(r.el, "input")[0];
field.value = "Astir"; (field.listeners.input || []).forEach((fn) => fn({}));
click(btn(r.el, "Save the word")); await settle();
out.failed = { kept: byClass(r.el, "wb-cr-typed").map(textOf), retry: off(r.el, "Try again") };
fail = false;
click(btn(r.el, "Try again")); await settle();
out.back = { kept: byClass(r.el, "wb-cr-typed").map(textOf), words: byClass(r.el, "wb-cr-words").length > 0 };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_caption_typed_over_captions_that_changed_is_kept_and_a_failed_read_can_be_tried_again(tmp_path):
    got = run_node(tmp_path, STALE)
    assert got["failed"] == {"kept": ["What you typed: Astir"], "retry": False}
    assert got["back"] == {"kept": ["What you typed: Astir"], "words": True}


FOCUS = KIT + r"""
const two = { ...view, slots: [{ ...view.slots[0], pick: "shelf:item-1" }] };
const r = open({ view: two });
await r.review.open(1, "review"); await settle();
const at = () => (globalThis.__focused ? textOf(globalThis.__focused) : null);
const press = async (label) => { globalThis.__focused = null; click(btn(r.el, label)); await settle(); };
await press("Find media"); finish(jobs, { result: preview }); await settle();
out.preview = at();
await press("Send the words and search"); finish(jobs, { result: found }); await settle();
out.sent = at();
await press("Fetch the picks");
out.fetch = at();
out.roles = byClass(r.el, "wb-cr-fetch-words").map((n) => n.attrs.role);
r.api.videoMediaFile = async () => { throw new Error("not there"); };
await press("Read the media set");
out.read = at();
out.picture = byClass(r.el, "wb-cr-no-picture").map((n) => n.attrs.role);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_keyboard_keeps_its_place_and_what_appears_is_read_out(tmp_path):
    got = run_node(tmp_path, FOCUS)
    assert got["preview"] == "Find media" and got["sent"] == "Find media"
    assert got["fetch"] == "Download them" and got["read"] == "Read the media set"
    assert got["roles"] == ["status"] and got["picture"] == ["status"], got


HELD_KEY = KIT + r"""
const r = open();
await r.review.open(1, "review"); await settle();
const stopped = (repeat) => { let prevented = false; for (const fn of btn(r.el, "Search the web").listeners.keydown || []) fn({ key: "Enter", repeat, preventDefault: () => { prevented = true; } }); return prevented; };
out.held = [stopped(false), stopped(true)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_held_key_presses_a_button_once(tmp_path):
    assert run_node(tmp_path, HELD_KEY)["held"] == [False, True], "a held Enter would press the next button the keyboard is moved to, the second press of a download included"
