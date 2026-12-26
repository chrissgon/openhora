"""Step 5's plan check says to skip it on a route to a skill of step 3's code table, because no such skill has a row
in references/needs.md. This keeps that true when a row is added later. Offline.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests/test_orchestrator_needs_code_rows.py
"""
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]


def table_skills(text, header_first_cell, start=0):
    """The first-column cells of the markdown table whose header row starts with `header_first_cell`."""
    lines = text.splitlines()[start:]
    out, inside = [], False
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else None
        if not inside:
            if cells and cells[0] == header_first_cell:
                inside = True
            continue
        if cells is None:
            break
        if set(cells[0]) <= set("-: "):
            continue
        out.append(cells)
    return out


def test_no_skill_of_the_code_table_has_a_row_in_needs():
    body = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    step3 = body[body.index("- [ ] Step 3:"):body.index("- [ ] Step 4:")]
    code = {r[1].replace("(planned)", "").strip() for r in table_skills(step3, "Intent")}
    needs = (SKILL_DIR / "references" / "needs.md").read_text(encoding="utf-8")
    rows = {r[0] for r in table_skills(needs, "Skill")}
    assert code and rows
    assert not code & rows
