"""The build maps the core's metadata.effort (light, standard, deep) to Claude Code's effort key; an override's own
effort wins; an agent without the key gets none. Offline: builds into temporary folders.

Run: uv run --with pytest==9.1.1 pytest adapters/claude-code/tests/test_claude_code_agent_effort.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]


def build_module():
    spec = importlib.util.spec_from_file_location("claude_code_build_effort_under_test", HERE / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frontmatter(path: Path) -> list:
    text = path.read_text(encoding="utf-8")
    return text[4:text.index("\n---", 4)].splitlines()


def setup(tmp_path, monkeypatch, effort, override=None):
    mod = build_module()
    core, overrides, out = tmp_path / "agents", tmp_path / "overrides", tmp_path / "out"
    for d in (core, overrides, out):
        d.mkdir()
    line = f"  effort: {effort}\n" if effort else ""
    (core / "demo.md").write_text(
        f"---\nname: demo\ndescription: >\n  A demo.\nmetadata:\n  skills: []\n  version: \"0.1.0\"\n{line}---\n\n# Demo\n",
        encoding="utf-8")
    if override:
        (overrides / "demo.yaml").write_text(override, encoding="utf-8")
    monkeypatch.setattr(mod, "CORE_AGENTS", str(core))
    monkeypatch.setattr(mod, "OVERRIDES", str(overrides))
    return mod, out


@pytest.mark.parametrize("word,mapped", [("light", "low"), ("standard", "medium"), ("deep", "high")])
def test_each_word_maps_to_its_value(tmp_path, monkeypatch, word, mapped):
    mod, out = setup(tmp_path, monkeypatch, word)
    built = mod.build_agents(str(out), False)
    assert built == [{"agent": "demo", "overrides": 0, "effort": mapped}]
    assert [l for l in frontmatter(out / "demo.md") if l.startswith("effort:")] == [f"effort: {mapped}"]


def test_an_override_effort_wins_and_is_written_once(tmp_path, monkeypatch):
    mod, out = setup(tmp_path, monkeypatch, "light", override="effort: high\n")
    built = mod.build_agents(str(out), False)
    assert built[0]["effort"] == "high"
    assert [l for l in frontmatter(out / "demo.md") if l.startswith("effort:")] == ["effort: high"]


def test_an_agent_without_effort_gets_no_line(tmp_path, monkeypatch):
    mod, out = setup(tmp_path, monkeypatch, None)
    built = mod.build_agents(str(out), False)
    assert built[0]["effort"] is None
    assert not [l for l in frontmatter(out / "demo.md") if l.startswith("effort:")]


def test_the_built_reviewer_holds_medium(tmp_path):
    build_module().build_agents(str(tmp_path), False)
    assert "effort: medium" in frontmatter(tmp_path / "reviewer.md")


def test_a_list_effort_writes_no_line_and_does_not_crash(tmp_path, monkeypatch):
    mod, out = setup(tmp_path, monkeypatch, "[light]")
    built = mod.build_agents(str(out), False)
    assert built[0]["effort"] is None
    assert not [l for l in frontmatter(out / "demo.md") if l.startswith("effort:")]
