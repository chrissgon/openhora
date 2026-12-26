"""KEEP-TYPED (issue 1494): a Save pressed again before the read of the first one sends the hash the first answer gave, so an ordinary second Save is
taken and a text someone put back meanwhile is never written over. And what a new routine says stays in view when its list grows.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_keep_typed_twice.py
"""
from __future__ import annotations

import pytest

from test_interface_app_keep_typed import INSTRUCTIONS, KEPT_INSTRUCTIONS, PROFILE, ROUTINES_ROUTE, SAVED, drive
from test_interface_app_keep_typed_reads import ROUTINE, SNAP
from test_interface_blocks import needs_node

# the service's answer to a write carries the hash of what it wrote
ANSWERS = r"""
const hashed = (name, at) => { const real = api[name]; if (real) api[name] = async (...a) => { await real(...a); return { sha256: at() }; }; };
hashed("profileSet", () => FILE[A].sha256);
hashed("memoryEdit", () => MEM[A][0].sha256);
hashed("instructionsSet", () => RULES[A].sha256);
let ends = async () => {};
// how the read after the first Save fares: not come while the second is pressed, failed, or come after it
const reading = (how) => { if (how === "failed") { failing = 99; ends = async () => { failing = 0; }; } else ends = holdReads(); };
const after = async (how) => { if (how !== "held") { await ends(); await again(); } };
"""

# the list of routines as the service would answer it, one read of it held on demand
LIST = r"""
const list = [];
let held = null;
const real_ = api.routines;
api.routines = async (p, q) => { if (q && q.id !== undefined) return real_(p, q); const found = list.slice(); if (held) await held; return { routines: found }; };
"""

PLACES = {
    "profile": (PROFILE, SAVED, r"""
await tab("Profile");
const save = async (words) => { type(profile(), words); await press("Save"); };
const file = () => FILE[A].text.trim(), shown = () => value(profile()).trim();
const putBack = () => elsewhere(old_, "a");
const told = (w) => chatText().includes(w);
const first = old_;
"""),
    "memory": (PROFILE, SAVED, r"""
await tab("Profile");
const save = async (words) => { await edit(); type(memoryField(), words); await saveMemory(); };
const file = () => MEM[A][0].text, shown = () => (memoryField() ? value(memoryField()) : null);
const putBack = () => { MEM[A][0] = { id: 1, sha256: "1".repeat(64), text: "Memory of the first" }; };
const told = (w) => chatText().includes(w);
const first = "Memory of the first";
"""),
    "instructions": (INSTRUCTIONS, KEPT_INSTRUCTIONS, r"""
const save = async (words) => { type(area(), words); await press_on("Save"); };
const file = () => RULES[A].text.trim(), shown = () => value(area()).trim();
const putBack = () => { RULES[A] = { text: "Instructions of the first", sha256: "a".repeat(64) }; };
const told = (w) => words(w);
const first = "Instructions of the first";
"""),
}
HOWS = ("held", "failed", "late")


def run(tmp_path, place, body):
    route, extra, own = PLACES[place]
    return drive(tmp_path, route, own + body, extra=extra + SNAP + ANSWERS)


@needs_node
@pytest.mark.parametrize("how", HOWS)
@pytest.mark.parametrize("place", PLACES)
def test_a_second_save_before_the_read_is_taken(tmp_path, place, how):
    out = run(tmp_path, place, f'const HOW = "{how}";\n' + r"""
reading(HOW);
await save("First words");
await save("Second words");
const taken = file();
await after(HOW);
console.log(JSON.stringify({ taken, file: file(), why: told("changed since you read") }));
""")
    assert out == {"taken": "Second words", "file": "Second words", "why": False}, out


@needs_node
@pytest.mark.parametrize("how", HOWS)
@pytest.mark.parametrize("place", PLACES)
def test_a_text_put_back_between_two_saves_is_not_written_over(tmp_path, place, how):
    out = run(tmp_path, place, f'const HOW = "{how}";\n' + r"""
reading(HOW);
await save("First words");
putBack();
await save("Second words");
const kept = file() === first;
await after(HOW);
console.log(JSON.stringify({ kept, file: file() === first, field: HOW === "held" ? null : shown(), note: HOW === "held" ? null : told(CHANGED) }));
""")
    seen = how != "held"
    assert out == {"kept": True, "file": True, "field": "Second words" if seen else None, "note": True if seen else None}, out


@needs_node
def test_what_a_new_routine_says_stays_in_view_when_its_list_grows(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
const rows = () => all(".wb-blk-pl-filerow").length;
const scrolled = [];
Node.prototype.scrollIntoView = function () { if (this.textContent.includes("Created as a draft")) scrolled.push(rows()); };
let done;
api.routineCreate = () => new Promise((r) => { done = r; });
fill(MINE); await press_on(CREATE);
await gone();
let go_; held = new Promise((r) => { go_ = r; });
list.push({ id: 7, name: "mine", flow: "survey", schedule: "day 08:00", state: "draft" });
done({}); await settle();
await routines_(); 
const before = rows();
held = null; go_(); await settle(); await again(); await settle();
console.log(JSON.stringify({ before, rows: rows(), last: scrolled.at(-1) ?? null }));
""", extra=ROUTINE + LIST)
    assert out["rows"] > out["before"] and out["last"] == out["rows"], out
