"""Tests of the delegation hook of the Claude Code adapter (spec DLG, acceptance criterion 6).

Offline, no model and no harness: the hook is run as the harness runs it, a command with the event's JSON on
standard input, against a plugin folder built in a temporary folder (the real core-task-brief and eng-implement
skills linked into it) and a fixture project. The five cases of the criterion, plus the guard cases around them.

Run: python3 scripts/test_slots.py -- uv run --with pytest pytest -q adapters/claude-code/tests/test_claude_code_delegation_hook.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "adapters/claude-code/hooks/delegation_hook.py"
HOOKS_JSON = ROOT / "adapters/claude-code/hooks/hooks.json"
TYPE = "openhora:implementer"
BRIEF_REL = "docs/workbench/tasks/totals-implement.md"

SOURCE = "def total(rows):\n    return sum(r.amount for r in rows)\n"

GOOD = """# Brief: totals

- Owner: core-task-brief
- Language: en
- Status: draft
- Date: 2030-01-02

## Task
Make `total` skip rows with no amount.

## Kind
code

## Skill
eng-implement

## Anchors
- `src/report.py:2` — `    return sum(r.amount for r in rows)`

## Change
In `src/report.py`, `total` ignores rows whose amount is None.

## Invariants
1. `total([])` still returns 0.

## Acceptance
- `python3 -m pytest tests/test_report.py -q` → all tests pass

## Out of scope
- `docs/workbench/state.md`
- everything outside `src/report.py`

## Stop if
- an anchor does not match the code

## Review
standard: no entry of references/review-classes.md applies

## Assumptions
none
"""


@pytest.fixture
def env(tmp_path):
    plugin = tmp_path / "plugin"
    (plugin / ".claude-plugin").mkdir(parents=True)
    shutil.copy(ROOT / "adapters/claude-code/plugin.json", plugin / ".claude-plugin/plugin.json")
    (plugin / "skills").mkdir()
    for name in ("core-task-brief", "eng-implement"):
        (plugin / "skills" / name).symlink_to(ROOT / "skills" / name)
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "src/report.py").write_text(SOURCE, encoding="utf-8")
    (project / "docs/workbench/tasks").mkdir(parents=True)
    (project / BRIEF_REL).write_text(GOOD, encoding="utf-8")
    (project / "docs/workbench/state.md").write_text("# State\n\n- Step: one\n", encoding="utf-8")
    return {"plugin": plugin, "project": project, "state": tmp_path / "hook-state", "tmp": tmp_path}


def run_hook(env, event_name, payload, plugin=True, extra_env=None):
    cmd = [sys.executable, str(HOOK), event_name] + (["--plugin-root", str(env["plugin"])] if plugin else [])
    environ = {"PATH": os.environ["PATH"], "OPENHORA_HOOK_STATE_DIR": str(env["state"]), **(extra_env or {})}
    return subprocess.run(cmd, input=json.dumps(payload) if not isinstance(payload, str) else payload,
                          capture_output=True, text=True, env=environ, timeout=120)


def pre(env, prompt, tool_use_id="toolu_1", subagent_type=TYPE, tool_name="Agent"):
    return {"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_use_id": tool_use_id,
            "cwd": str(env["project"]), "session_id": "s1",
            "tool_input": {"subagent_type": subagent_type, "prompt": prompt, "description": "implement"}}


def post(env, tool_use_id="toolu_1", subagent_type=TYPE, name="PostToolUse"):
    return {"hook_event_name": name, "tool_name": "Agent", "tool_use_id": tool_use_id, "cwd": str(env["project"]),
            "tool_input": {"subagent_type": subagent_type, "prompt": "x"}, "tool_response": {}}


def decision(result):
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None, ""
    out = json.loads(result.stdout)["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]


# Case 1: no brief.
def test_blocks_an_implementer_start_with_no_brief(env):
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Make total skip empty rows. Work in src/report.py.")))
    assert verdict == "deny"
    assert "core-task-brief" in reason and "No brief path" in reason


def test_blocks_a_path_that_names_no_file(env):
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Brief: docs/workbench/tasks/missing.md")))
    assert verdict == "deny" and "docs/workbench/tasks/missing.md" in reason


# Case 2: a failing brief, with the checker's problems.
def test_blocks_a_failing_brief_and_gives_the_checkers_problems(env):
    (env["project"] / BRIEF_REL).write_text(GOOD.replace("## Stop if\n- an anchor does not match the code\n\n", ""),
                                            encoding="utf-8")
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Run the brief %s." % BRIEF_REL)))
    assert verdict == "deny"
    assert "Section Stop if is missing" in reason and BRIEF_REL in reason
    assert not env["state"].exists() or not list(env["state"].glob("*.json"))  # nothing stored for a refused start


# Case 3: a valid brief passes, and the hash is stored.
def test_lets_a_valid_brief_through_and_stores_the_hash(env):
    result = run_hook(env, "pre-tool", pre(env, "Implement the task in `%s`; report in its Result." % BRIEF_REL))
    assert result.returncode == 0 and result.stdout == ""
    assert len(list(env["state"].glob("*.json"))) == 1


def test_accepts_an_absolute_brief_path_and_the_older_tool_name(env):
    prompt = "Brief: %s." % (env["project"] / BRIEF_REL)
    result = run_hook(env, "pre-tool", pre(env, prompt, tool_name="Task"))
    assert result.returncode == 0 and result.stdout == ""


def test_every_brief_named_must_pass(env):
    (env["project"] / "docs/workbench/tasks/bad.md").write_text("# nothing\n", encoding="utf-8")
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Do %s then %s" % (BRIEF_REL, "docs/workbench/tasks/bad.md"))))
    assert verdict == "deny" and "docs/workbench/tasks/bad.md" in reason and "Section Task is missing" in reason


# Case 4: other agent types and other tools are untouched.
@pytest.mark.parametrize("kind", ["general-purpose", "implementer", "reviewer", "openhora:reviewer", "other:implementer", ""])
def test_ignores_other_subagent_kinds(env, kind):
    for event, payload in (("pre-tool", pre(env, "no brief at all", subagent_type=kind)),
                           ("post-tool", post(env, subagent_type=kind))):
        result = run_hook(env, event, payload)
        assert result.returncode == 0 and result.stdout == ""
    assert not env["state"].exists() or not list(env["state"].glob("*.json"))


def test_ignores_other_tools_and_unreadable_events(env):
    payload = pre(env, "no brief", tool_name="Bash")
    assert run_hook(env, "pre-tool", payload).stdout == ""
    for text in ("", "not json", "[]", "{}"):
        result = run_hook(env, "pre-tool", text)
        assert result.returncode == 0 and result.stdout == ""


# Case 5: a change of the state file across a run.
def run_across(env, change):
    assert run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL)).stdout == ""
    change()
    return run_hook(env, "post-tool", post(env))


def reported(result):
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)
    assert "Do not walk on" in out["systemMessage"]
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "docs/workbench/state.md" in out["hookSpecificOutput"]["additionalContext"]


def test_reports_a_changed_state_file(env):
    state = env["project"] / "docs/workbench/state.md"
    reported(run_across(env, lambda: state.write_text("# State\n\n- Step: two\n", encoding="utf-8")))


def test_is_silent_when_the_state_file_is_unchanged(env):
    result = run_across(env, lambda: None)
    assert result.returncode == 0 and result.stdout == ""
    assert not list(env["state"].glob("*.json"))  # the stored hash is spent


def test_reports_a_change_when_the_state_file_is_git_ignored(env):
    project = env["project"]
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    (project / ".gitignore").write_text("docs/workbench/state.md\n", encoding="utf-8")
    ignored = subprocess.run(["git", "check-ignore", "docs/workbench/state.md"], cwd=project, capture_output=True, text=True)
    assert ignored.stdout.strip() == "docs/workbench/state.md"
    reported(run_across(env, lambda: (project / "docs/workbench/state.md").write_text("changed\n", encoding="utf-8")))


def test_reports_a_change_when_the_state_file_was_already_dirty(env):
    project = env["project"]
    state = project / "docs/workbench/state.md"
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-qm", "base"]):
        subprocess.run(["git", *cmd], cwd=project, check=True, capture_output=True)
    state.write_text("# State\n\n- Step: dirty before the run\n", encoding="utf-8")
    dirty = subprocess.run(["git", "status", "--porcelain", "docs/workbench/state.md"], cwd=project, capture_output=True, text=True)
    assert dirty.stdout.strip().startswith("M")
    assert run_across(env, lambda: None).stdout == ""  # dirty and unchanged: nothing to report
    reported(run_across(env, lambda: state.write_text("# State\n\n- Step: dirty and then changed\n", encoding="utf-8")))


def test_reports_a_state_file_created_or_removed_across_a_run(env):
    state = env["project"] / "docs/workbench/state.md"
    reported(run_across(env, state.unlink))
    reported(run_across(env, lambda: state.write_text("new\n", encoding="utf-8")))


def test_a_state_file_absent_throughout_is_not_a_change(env):
    (env["project"] / "docs/workbench/state.md").unlink()
    assert run_across(env, lambda: None).stdout == ""


def test_the_hash_is_kept_by_tool_use_id(env):
    state = env["project"] / "docs/workbench/state.md"
    assert run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL, tool_use_id="toolu_a")).stdout == ""
    state.write_text("changed\n", encoding="utf-8")
    assert run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL, tool_use_id="toolu_b")).stdout == ""
    assert run_hook(env, "post-tool", post(env, tool_use_id="toolu_b")).stdout == ""  # started after the change
    reported(run_hook(env, "post-tool", post(env, tool_use_id="toolu_a")))
    assert run_hook(env, "post-tool", post(env, tool_use_id="toolu_a")).stdout == ""  # spent


def test_a_failed_run_is_compared_too(env):
    state = env["project"] / "docs/workbench/state.md"
    assert run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL)).stdout == ""
    state.write_text("changed\n", encoding="utf-8")
    out = json.loads(run_hook(env, "post-tool", post(env, name="PostToolUseFailure")).stdout)
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUseFailure"


# Fail closed.
def test_fails_closed_when_the_checker_is_not_installed(env):
    (env["plugin"] / "skills/core-task-brief").unlink()
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL)))
    assert verdict == "deny" and "not installed" in reason


def test_fails_closed_when_the_checker_cannot_run(env):
    (env["project"] / "docs/workbench/tasks/folder.md").mkdir()  # the checker exits 2: a brief it cannot read
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Brief docs/workbench/tasks/folder.md")))
    assert verdict == "deny" and "could not run" in reason


def test_fails_closed_when_the_hash_cannot_be_stored(env):
    blocker = env["tmp"] / "not-a-folder"
    blocker.write_text("x", encoding="utf-8")
    env["state"] = blocker
    verdict, reason = decision(run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL)))
    assert verdict == "deny"


def test_fails_closed_without_a_plugin_root(env):
    result = run_hook(env, "pre-tool", pre(env, "Brief %s" % BRIEF_REL), plugin=False)
    assert decision(result)[0] == "deny"


# The session start and the hook file.
def test_session_start_exports_the_adapter_unless_it_is_set(env, tmp_path):
    target = tmp_path / "envfile"
    run_hook(env, "session-start", "", extra_env={"CLAUDE_ENV_FILE": str(target)})
    assert target.read_text(encoding="utf-8") == "export WORKBENCH_ADAPTER=claude-code\n"
    other = tmp_path / "envfile2"
    run_hook(env, "session-start", "", extra_env={"CLAUDE_ENV_FILE": str(other), "WORKBENCH_ADAPTER": "agents-dir"})
    assert not other.exists()
    assert run_hook(env, "session-start", "").returncode == 0  # no env file: nothing to do


def test_hooks_json_wires_the_four_events_to_the_script():
    hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]
    assert set(hooks) == {"SessionStart", "PreToolUse", "PostToolUse", "PostToolUseFailure"}
    for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        assert hooks[event][0]["matcher"] == "Agent|Task"
    for event, entries in hooks.items():
        command = entries[0]["hooks"][0]["command"]
        assert "${CLAUDE_PLUGIN_ROOT}/hooks/delegation_hook.py" in command and "--plugin-root" in command


def test_the_build_carries_the_hooks_through_the_plugin_folder(tmp_path):
    build = ROOT / "adapters/claude-code/build/default"
    was_there = build.exists()
    try:
        subprocess.run([sys.executable, str(ROOT / "adapters/claude-code/build.py"), "--pack", "default"], check=True,
                       capture_output=True)
        assert (build / "hooks/hooks.json").is_file() and (build / "hooks/delegation_hook.py").is_file()
    finally:
        if not was_there:
            subprocess.run([sys.executable, str(ROOT / "adapters/claude-code/build.py"), "--clean"], capture_output=True)
