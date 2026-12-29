"""An agent that is told to load a skill can load it: Claude Code gives no list of skills to an agent whose tools leave out `Skill`,
so the build must hold it for every body that says "Load `<skill>`". Offline: builds the agents into a temporary folder.

Run: uv run --with pytest==9.1.1 pytest adapters/claude-code/tests/test_claude_code_agent_skills.py
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
LOADS = re.compile(r"\bLoad `[a-z0-9-]+`")
MISSING = 'When a skill named here is not installed, say so in the first line of "Summary" and do the work by this file.'
TOOLS = {
    "implementer": "Read, Grep, Glob, Write, Edit, Bash, Skill",
    "researcher": "WebSearch, WebFetch, Read, Grep, Glob, Write, Skill",
    "reviewer": "Read, Grep, Glob, Skill",
}


def build_module():
    spec = importlib.util.spec_from_file_location("claude_code_build_for_agent_skills", HERE / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def agents(tmp_path_factory) -> dict:
    """Each built agent: its tools, as a list, and its body."""
    out = tmp_path_factory.mktemp("agents")
    found = {}
    for built in build_module().build_agents(str(out), False):
        text = (out / f"{built['agent']}.md").read_text(encoding="utf-8")
        end = text.index("\n---", 4)
        tools = [line[len("tools: "):] for line in text[4:end].splitlines() if line.startswith("tools: ")]
        found[built["agent"]] = (tools[0].split(", ") if tools else None, text[end + 4:])
    return found


def test_every_agent_told_to_load_a_skill_has_the_tool_that_loads_it(agents):
    told = {name: tools for name, (tools, body) in agents.items() if LOADS.search(body)}
    assert set(TOOLS) <= set(told), "the three agents are no longer found by their text"
    assert [name for name, tools in told.items() if tools is not None and "Skill" not in tools] == []


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_the_exact_tools_and_what_to_do_without_the_skill(agents, name):
    tools, body = agents[name]
    assert ", ".join(tools) == TOOLS[name]
    rule = [line for line in body.splitlines() if line.startswith("1. ")]
    assert len(rule) == 1 and rule[0].endswith(MISSING)


def test_the_social_manager_keeps_its_three_tools(agents):
    assert agents["social-manager"][0] == ["Read", "Glob", "Grep"]
