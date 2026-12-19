"""The page's part of the recording checklist (package VQ-P10c): the pure function `checklistOpen`, the block (`longform/video-checklist.js`), and its place in the
Videos section (above the upload, open while no video has started and folded after, the person's own toggle winning, nothing drawn without the policy, a refused read
leaving it hidden). Run with Node over the real modules, a fake document and a stand-in client. No browser, no service, no model. Every name below is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_checklist.py
"""
from __future__ import annotations

import pytest

from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401  (the Node runner and the fake document the Lobby's tests use)

MODEL = r"""
import { checklistOpen } from "@JS@/longform/lobby-video-model.js";

const out = {};
out.none = [checklistOpen(null), checklistOpen(undefined), checklistOpen("x"), checklistOpen({}), checklistOpen({ recordings: "no" })];
out.empty = checklistOpen({ recordings: [] });
out.noTask = checklistOpen({ recordings: [{ media: "a", task: null }, { media: "b" }] });
out.started = checklistOpen({ recordings: [{ media: "a", task: null }, { media: "b", task: 3 }] });
out.zero = checklistOpen({ recordings: [{ media: "a", task: 0 }] });
console.log(JSON.stringify(out));
"""

BLOCK = r"""
import { byClass, textOf } from "@FAKE@";
import { createChecklist } from "@JS@/longform/video-checklist.js";

const out = {};
const block = createChecklist();
const walk = (node, found = []) => { found.push(node); (node.children || []).forEach((c) => walk(c, found)); return found; };
out.before = { hidden: block.el.hidden, tag: block.el.tagName, cls: block.el.attrs.class };
block.draw(null);
out.nothing = block.el.hidden;
block.draw({ version: 1, title: "Before you record", items: [], advice: "x" });
out.noItems = block.el.hidden;
const planted = "A <b>bold</b> item";
block.draw({ version: 3, title: "Before you record", items: ["One", planted, "Three", "Four"], advice: "Advice here." });
const lis = walk(block.el).filter((n) => n.tagName === "LI");
out.drawn = { hidden: block.el.hidden, summary: textOf(byClass(block.el, "wb-summary")[0]), items: lis.map(textOf), advice: textOf(byClass(block.el, "wb-steps-note")[0]), version: block.el.dataset.version,
  elements: walk(block.el).filter((n) => n.tagName === "B").length, ol: walk(block.el).filter((n) => n.tagName === "OL").length };
block.open(true);
out.openTrue = block.el.open;
block.open(false);
out.openFalse = block.el.open;
block.draw(null);
out.hiddenAgain = block.el.hidden;
console.log(JSON.stringify(out));
"""

SECTION = r"""
import { byClass, textOf } from "@FAKE@";
import { createVideos } from "@JS@/longform/lobby-videos.js";

const settle = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 0)); };
const R = (media, task) => ({ media, created_at: "2026-10-01T09:00:00Z", updated_at: "2026-10-01T09:20:00Z", size: 1000, type: "video/mp4", raw_kept: true, task, task_state: task ? "ready" : null, delivered_at: null });
let recordings = [R("b5000000aaaaaaaa", null)];
let refuse = false;
const calls = [];
const api = {
  mediaList: async () => { calls.push("mediaList"); return { recordings, used_bytes: 1, quota_bytes: 2 }; },
  artifacts: async () => ({ artifacts: [] }),
  videoChecklist: async () => { calls.push("videoChecklist"); if (refuse) throw Object.assign(new Error("not allowed"), { name: "ApiError", status: 403 }); return { version: 1, title: "Before you record", items: ["One", "Two", "Three", "Four"], advice: "Advice." }; },
};
let policy = null;
const make = () => createVideos({ api, project: "p", entry: () => policy, refresh: async () => {}, host: () => "127.0.0.1" });
const kids = (section) => section.el.children.map((c) => c.attrs.class || c.tagName);
const block = (section) => section.el.children.find((c) => (c.attrs.class || "").includes("wb-vd-checklist"));
const count = (name) => calls.filter((c) => c === name).length;
const out = {};

const fresh = make();
fresh.update({ status: { pending: [] } }, true, 1);
await settle();
const b = block(fresh);
const order = kids(fresh);
out.place = { afterLead: order.indexOf(b.attrs.class), lead: order.findIndex((c) => c.includes("wb-steps-line")), form: order.findIndex((c) => c.includes("wb-vd-form")) };
out.first = { hidden: b.hidden, open: b.open, reads: count("videoChecklist"), error: textOf(byClass(fresh.el, "wb-vd-error")[0]) };
// the person folds it, and a later reload stamp reads the list again: it stays as the person left it
b.open = false;
recordings = [R("b5000000aaaaaaaa", null)];
fresh.update({ status: { pending: [] } }, true, 2);
await settle();
out.afterFold = { open: b.open, reads: count("videoChecklist") };
b.open = true;
recordings = [R("b5000000aaaaaaaa", 4)];
fresh.update({ status: { pending: [] } }, true, 3);
await settle();
out.afterOpen = b.open;
// not shown: the block goes, and the first decision is made again when the section comes back
fresh.update(null, false, 4);
out.gone = b.hidden;
fresh.update({ status: { pending: [] } }, true, 5);
await settle();
out.back = { hidden: b.hidden, open: b.open };

// a project with a started video: folded
calls.length = 0;
recordings = [R("c6000000aaaaaaaa", 7)];
const started = make();
started.update({ status: { pending: [] } }, true, 1);
await settle();
out.started = { hidden: block(started).hidden, open: block(started).open };

// the policy without the operation: no block and no call
calls.length = 0;
policy = { permissions: { allowed: ["media-list", "video-new"] } };
const permissions = await import("@JS@/permissions.js");
const allowed = permissions.can(policy, "video-checklist");
const bare = make();
bare.update({ status: { pending: [] } }, true, 1);
await settle();
out.policy = { allowed, hidden: block(bare).hidden, reads: count("videoChecklist") };
policy = null;

// a refused read leaves the block hidden and the error line empty
calls.length = 0;
refuse = true;
recordings = [R("d7000000aaaaaaaa", null)];
const denied = make();
denied.update({ status: { pending: [] } }, true, 1);
await settle();
out.refused = { hidden: block(denied).hidden, error: textOf(byClass(denied.el, "wb-vd-error")[0]), errorHidden: byClass(denied.el, "wb-vd-error")[0].hidden, reads: count("videoChecklist") };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_block_starts_open_only_while_no_recording_has_a_task(tmp_path):
    got = run_node(tmp_path, MODEL)
    assert got == {"none": [None, None, None, None, None], "empty": True, "noTask": True, "started": False, "zero": False}


@needs_node
def test_the_block_is_hidden_before_an_answer_and_draws_text_only(tmp_path):
    got = run_node(tmp_path, BLOCK)
    assert got["before"] == {"hidden": True, "tag": "DETAILS", "cls": "wb-disclosure wb-vd-checklist"}
    assert got["nothing"] is True and got["noItems"] is True
    assert got["drawn"] == {"hidden": False, "summary": "Before you record", "items": ["One", "A <b>bold</b> item", "Three", "Four"], "advice": "Advice here.", "version": "3",
                            "elements": 0, "ol": 1}, "a tag in an item is text, never an element"
    assert got["openTrue"] is True and got["openFalse"] is False and got["hiddenAgain"] is True


@needs_node
def test_the_section_places_the_block_above_the_upload_and_decides_its_state_once(tmp_path):
    got = run_node(tmp_path, SECTION)
    assert 0 <= got["place"]["lead"] < got["place"]["afterLead"] < got["place"]["form"] and got["place"]["afterLead"] == got["place"]["lead"] + 1
    assert got["first"] == {"hidden": False, "open": True, "reads": 1, "error": ""}, "open while no video has started"
    assert got["afterFold"]["open"] is False and got["afterFold"]["reads"] == 2, "the person's fold wins over a reload of the list"
    assert got["afterOpen"] is True, "the person's own toggle also stays when a video has started"
    assert got["gone"] is True and got["back"] == {"hidden": False, "open": False}, "the decision is made again after the section was hidden: a video has started"
    assert got["started"] == {"hidden": False, "open": False}


@needs_node
def test_without_the_policy_no_block_is_drawn_and_a_refused_read_stays_quiet(tmp_path):
    got = run_node(tmp_path, SECTION)
    assert got["policy"]["allowed"] is False and got["policy"]["hidden"] is True and got["policy"]["reads"] == 0
    assert got["refused"] == {"hidden": True, "error": "", "errorHidden": True, "reads": 1}
