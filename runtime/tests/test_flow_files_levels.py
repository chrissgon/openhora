"""The steps per level of the four code flows: the `by_level` key of each flow file (runtime/flow_files.py) and the
tables of skills/core-orchestrator/references/levels.md (`small`) and levels-large.md (`standard`, `large`), which a
session reads, say the same. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_files_levels.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REFS = REPO / "skills" / "core-orchestrator" / "references"
FILES = {"levels.md": ("small",), "levels-large.md": ("standard", "large")}
CODE_FLOWS = ("flows/fix-bug.json", "flows/code-change.json", "flows/improve-code.json", "flows/build-feature.json")
STEP = re.compile(r"^([a-z0-9]+(?:-[a-z0-9]+)*) \(([a-z0-9]+(?:-[a-z0-9]+)*)\)$")


def tables(name: str) -> dict:
    """{flow route: {level: [(key, skill)]}} from the `### flow-<name>` tables of one reference."""
    out, flow = {}, None
    for line in (REFS / name).read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            flow = line[4:].strip()
            out[flow] = {}
        elif flow and line.startswith("| ") and not line.startswith("| Level") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            steps = [STEP.match(s.strip()) for s in cells[1].split("→")]
            assert all(steps), f"{name} {flow} {cells[0]}: a step is not written `<key> (<skill>)`: {cells[1]!r}"
            out[flow][cells[0]] = [(m.group(1), m.group(2)) for m in steps]
    return out


def merged() -> dict:
    out = {}
    for name, levels in FILES.items():
        for flow, rows in tables(name).items():
            assert tuple(rows) == levels, f"{name} {flow}: the rows are {list(rows)}, not {list(levels)}"
            out.setdefault(flow, {}).update(rows)
    return out


def test_the_four_code_flows_have_levels_and_the_references_say_the_same_steps():
    found = merged()
    for path in CODE_FLOWS:
        data = json.loads((REPO / path).read_text(encoding="utf-8"))
        skill = {t["key"]: t["skill"] for t in data["tasks"]}
        route = "flow-" + data["flow"]
        assert "by_level" in data, f"{path} has no by_level"
        assert list(found.get(route, {})) == ["small", "standard", "large"], f"{route}: levels.md and levels-large.md do not give small, standard, large"
        for level, keys in data["by_level"].items():
            assert found[route][level] == [(k, skill[k]) for k in keys], f"{route} {level}: the references differ from {path}"


def test_every_table_of_the_references_is_a_flow_file_with_levels():
    with_levels = {"flow-" + p.stem for p in (REPO / "flows").glob("*.json")
                   if "by_level" in json.loads(p.read_text(encoding="utf-8"))}
    for name in FILES:
        assert set(tables(name)) == with_levels, name
