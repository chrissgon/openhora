"""The generated reviewer agent runs on the cheaper model the core asks for (skills/core-orchestrator/references/levels.md,
rule 6 of section 3), and no other agent gets a model from an override. Offline: builds the agents into a temporary folder.

Run: uv run --with pytest==9.1.1 pytest adapters/claude-code/tests/test_claude_code_reviewer_model.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def build_module():
    spec = importlib.util.spec_from_file_location("claude_code_build_under_test", HERE / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frontmatter(path: Path) -> list:
    text = path.read_text(encoding="utf-8")
    return text[4:text.index("\n---", 4)].splitlines()


def test_the_reviewer_agent_runs_on_sonnet_and_no_other_agent_names_a_model(tmp_path):
    built = build_module().build_agents(str(tmp_path), False)
    assert "reviewer" in [b["agent"] for b in built]
    for agent in tmp_path.glob("*.md"):
        models = [line for line in frontmatter(agent) if line.startswith("model:")]
        assert models == (["model: sonnet"] if agent.stem == "reviewer" else []), f"{agent.name}: {models}"
