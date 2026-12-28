"""Tests of the decisions agents took on one day, in the new page (package C-2 of the new interface): its model, `interface/js/app/models/day.js`,
and its mount, `interface/js/app/mount/day.js` (SCREEN-28 at `#/p/<id>/agent-decisions/<day>`, FLOW-34 up to its gap G-26).

The day's list is the activity summary read (G-25), each item's kind and title its decision's read (the one its card makes), the times in the runtime's
zone (the clock read, G-6). A service without the summary read draws the list's error state with the one sentence of a part with no read (decision
Q-1), never invented data; any other failure the block's own sentence. The mount runs in the real shell over the kit's fake document, with the fake
client of `test_interface_app_feed.py`, whose service answers the gap reads in their designs' shapes.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_day.py
"""
from __future__ import annotations

import json

from test_interface_app_feed import A1, DAY, PID, SUMMARY, prelude
from test_interface_blocks import needs_node, run_node

ITEM = {"id": 52, "task_id": 41, "kind": "review", "title": "Write the pricing copy: done", "status": "resolved"}
DELEGATED = {**SUMMARY, "delegated_total": 11, "delegated_lines": 10,
             "delegated_beyond": [{"decision": 60, "task": 44, "resolving_agent": A1, "delegation": "copy-reviews", "at": f"{DAY}T11:05:00.000Z"}]}


@needs_node
def test_the_model_draws_the_summarys_items_with_their_decisions_words_and_the_missing_read_as_q1(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as m from "@JS@/app/models/day.js";
const ok = (value) => ({ value, error: null, loaded: true });
const err = (status, word, message) => ({ value: undefined, error: { status, word, message, next: null }, loaded: true });
const asked = { value: undefined, error: null, loaded: false };
const D = """ + json.dumps(DAY) + r""";
const summary = ok(""" + json.dumps(DELEGATED) + r""");
console.log(JSON.stringify({
  loading: m.dayOf(D), asked: m.dayOf(D, { summary: asked }), itemsAsked: m.dayOf(D, { summary, items: { "52": asked } }),
  ready: m.dayOf(D, { summary, items: { "52": ok(""" + json.dumps(ITEM) + r"""), "60": err(500, "internal", "it broke") }, offset: 60 }),
  missing: m.dayOf(D, { summary: err(404, "not_found", "") }), failed: m.dayOf(D, { summary: err(500, "internal", "it broke") }),
  ids: m.decisionsOf(""" + json.dumps(DELEGATED) + r"""), newer: m.NEWER, read: m.SUMMARY_READ,
}));
""")
    assert out["loading"] == {"state": "loading", "day": DAY} and out["asked"]["state"] == "loading" and out["itemsAsked"]["state"] == "loading"
    assert out["ids"] == [52, 60] and out["read"] is True
    ready = out["ready"]
    assert ready["state"] == "ready" and ready["delegatedTotal"] == 11
    assert ready["reviews"] == [{"id": 52, "kind": "review", "title": "Write the pricing copy: done", "time": "10:30", "task": "#41"}], \
        "the decision's own kind and title, the time in the runtime's zone"
    assert ready["delegated"] == [{"id": 60, "kind": "decision", "title": "Decision 60", "time": "12:05", "agent": A1, "delegation": "copy-reviews"}], \
        "a decision whose read failed is named by its number, never by an invented title"
    assert out["missing"] == {"state": "error", "day": DAY, "said": {"kind": "newer", "text": out["newer"], "retry": False}}
    assert out["newer"] == "This needs a newer openhora service."
    assert out["failed"] == {"state": "error", "day": DAY, "said": {"kind": "failed", "text": "This could not be read.", "retry": True}}


def day_prelude(**kwargs) -> str:
    return prelude(f"#/p/{PID}/agent-decisions/{DAY}", **kwargs) + r"""
const ITEM = """ + json.dumps(ITEM) + r""";
api.pendingItem = async (p, id) => { calls.push(["pendingItem", p, id]); if (id !== ITEM.id) throw new ApiError(404, "not_found", "no such decision"); return structuredClone(ITEM); };
"""


@needs_node
def test_the_day_route_lists_the_summarys_decisions_reading_each_once_and_an_item_opens_its_card(tmp_path):
    out = run_node(tmp_path, day_prelude() + r"""
app.start();
await settle();
app.drawNow();
await settle();
const page = root.textContent;
const reads = { summary: named("activitySummary").map((c) => c.slice(1)), items: named("pendingItem").map((c) => c.slice(1)), clock: named("clock").length };
const row = all(root, ".wb-blk-tk-row")[0];
const rowName = row ? row.attrs["aria-label"] : null;
row.click();
await settle();
const card = win.location.hash;
const itemsAfter = named("pendingItem").length;
console.log(JSON.stringify({ heading: page.includes("Decisions agents took on"), title: page.includes("Write the pricing copy: done"), reads, rowName, card, itemsAfter,
  cardHash: routes.cardHash(P, 52), writes: writes().filter((c) => c[0] !== "pendingItem") }));
""")
    assert out["heading"] and out["title"], "the list draws the reviews approved between agents, with each decision's title"
    assert out["reads"] == {"summary": [[PID, DAY]], "items": [[PID, 52]], "clock": 1}, "the summary, each decision and the clock, each read once"
    assert out["rowName"] and "09:30" in out["rowName"] and "task #41" in out["rowName"]
    assert out["card"].startswith(out["cardHash"]), "an item opens its decision's card"
    assert out["itemsAfter"] == 1, "the card reads nothing the list read already"
    assert out["writes"] == []


@needs_node
def test_a_service_without_the_summary_read_says_so_with_the_sentence_of_q1_and_closes_to_the_building(tmp_path):
    out = run_node(tmp_path, day_prelude(failing={"activitySummary": [404, "not_found", ""]}) + r"""
app.start();
await settle();
const page = root.textContent;
const closeButton = all(root, 'button[aria-label="Close"]')[0];
closeButton.click();
await settle();
console.log(JSON.stringify({ text: page.includes("This needs a newer openhora service."), failed: page.includes("This could not be read."),
  heading: page.includes("Decisions agents took on"), hash: win.location.hash, overlay: app.state().overlay }))
""")
    assert out["heading"] and out["text"] and not out["failed"], "the list says the read is not there, with the sentence of Q-1 and no command"
    assert out["hash"] == f"#/p/{PID}" and out["overlay"] is None, "Close goes back to the building"


@needs_node
def test_a_failed_summary_read_says_the_blocks_own_sentence(tmp_path):
    out = run_node(tmp_path, day_prelude(failing={"activitySummary": [500, "internal", "it broke"]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ failed: root.textContent.includes("This could not be read."), newer: root.textContent.includes("This needs a newer openhora service.") }));
""")
    assert out == {"failed": True, "newer": False}
