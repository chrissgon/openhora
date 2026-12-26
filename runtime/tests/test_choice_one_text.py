"""The choice of the work is one text in two places: the light router of the runtime (its tested list and its prompt)
and the skill core-orchestrator (its routing table and its code table). A difference of one word fails here. Offline.

The skill reads nothing from the runtime. A reworded line that both share asks for a new test of the light router and
one of the skill.

Not tied, so free to differ: the planned rows of the routing table, a built row that is not in the tested list (as
`ops-branch-sync`), and the ticket row of the code table.

Run: python3 -m pytest runtime/tests/test_choice_one_text.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
import simple_router as sr  # noqa: E402

SKILL = ROOT / "skills" / "core-orchestrator" / "SKILL.md"
ROUTING = ROOT / "skills" / "core-orchestrator" / "references" / "routing.md"

SHARED_RULE = ("- One deliverable: a skill. Several steps toward one result are one request, even when no flow covers "
               "them all: choose the flow that covers most of them, else the skill of the first step.")


def code_table():
    """{name: intent} of the rows of the table of step 3 of the skill."""
    body = SKILL.read_text(encoding="utf-8")
    step = body[body.index("- [ ] Step 3:"):body.index("- [ ] Step 4:")]
    rows = {}
    for line in step.splitlines():
        cells = [c.strip() for c in line.strip().split("|")]
        if len(cells) == 4 and not cells[0] and not cells[3] and cells[2] != "Skill" and set(cells[2]) - set("-"):
            rows[cells[2]] = cells[1]
    return rows


def test_the_routing_table_makes_the_tested_list():
    assert sr.lines_of_today(str(ROOT))["entries"] == sr.load_list()


def test_the_code_table_has_the_words_of_the_list():
    listed = {e["id"]: e["text"] for e in sr.load_list()}
    rows = code_table()
    shared = {name: intent for name, intent in rows.items() if name in listed}
    assert len(shared) >= 8
    assert shared == {name: listed[name] for name in shared}


def test_the_shared_rule_stands_in_both_and_in_step_2():
    assert SHARED_RULE in sr.PROMPT_HEAD.splitlines()
    assert SHARED_RULE in ROUTING.read_text(encoding="utf-8").splitlines()
    body = SKILL.read_text(encoding="utf-8")
    step = body[body.index("- [ ] Step 2:"):body.index("- [ ] Step 3:")]
    assert SHARED_RULE[2:] in step
