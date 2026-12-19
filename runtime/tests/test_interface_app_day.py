"""Tests of the decisions agents took on one day, in the new page (package C-2 of the new interface): its model, `interface/js/app/models/day.js`,
and its mount, `interface/js/app/mount/day.js` (SCREEN-28 at `#/p/<id>/agent-decisions/<day>`, FLOW-34 up to its gaps G-25 and G-26).

The day's list needs the activity summary read (G-25), which the service does not have yet: the list stands in the drawer and says the one sentence of a
part with no read (decision Q-1), never invented data, and the mount asks the client for nothing of its own. The mount runs in the real shell over the
kit's fake document, with the fake client of `test_interface_app_card.py`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_day.py
"""
from __future__ import annotations

import json

from test_interface_app_card import PID, app_prelude, node
from test_interface_blocks import needs_node

DAY = "2026-11-02"


@needs_node
def test_the_model_draws_the_blocks_error_state_until_the_summary_read_lands(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as m from "@JS@/app/models/day.js";
console.log(JSON.stringify({ view: m.dayOf(""" + json.dumps(DAY) + r"""), read: m.SUMMARY_READ, newer: m.NEWER }));
""")
    assert out["view"] == {"state": "error", "day": DAY} and out["read"] is False
    assert out["newer"] == "This needs a newer openhora service."


@needs_node
def test_the_day_route_says_the_read_is_not_there_yet_reads_nothing_of_its_own_and_closes_to_the_building(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/agent-decisions/{DAY}") + r"""
const mark = () => calls.map((c) => c[0]);
app.start();
await settle();
const text = root.textContent;
const asked = [...new Set(mark())].sort();
const closeButton = all('button[aria-label="Close"]')[0];
closeButton.click();
await settle();
console.log(JSON.stringify({ text: text.includes("This needs a newer openhora service."), failed: text.includes("The read failed."),
  heading: text.includes("Decisions agents took on"), asked, hash: win.location.hash, overlay: app.state().overlay }));
""")
    assert out["heading"] and out["text"] and not out["failed"], "the list says the read is not there yet, with the sentence of Q-1 and no command"
    assert not set(out["asked"]) - {"projects", "versions", "status", "agents", "costs", "pending"}, \
        "the day's list asks the client for nothing of its own (the shell's reads only)"
    assert out["hash"] == f"#/p/{PID}" and out["overlay"] is None, "Close goes back to the building"
