"""The skill hook (hooks/skill_gate.py): it blocks an edit at small until the chosen skill is loaded. Offline."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "adapters/claude-code/hooks/skill_gate.py"
BUILD = ROOT / "adapters/claude-code/build.py"
# The literals of the sizing spec, 2.2, held here as the hook holds them.
LEVEL_RE = r"^Level:[ \t]*(small|standard|large)\b"
SKILL_RE = r"^Skill:[ \t]*(?:[A-Za-z0-9_-]+:)?([a-z0-9][a-z0-9-]*)[ \t]*$"
BLOCK = ("openhora: the task file chose the skill {name} at small; load it before you change a file "
         "(use the skill, or read its SKILL.md), then make this change again. "
         "When the task file is not for the person's current request, run gate.py first.")


def task_text(level="small", skill="brand-profile"):
    return f"# Task\nRequest: change the profile\nChange at: docs/brand/profile.md\nLevel: {level}\nSkill: {skill}\n"


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "proj"
    (p / ".workbench-local").mkdir(parents=True)
    return p


def write_task(proj, text=None, result="GO", sha=None):
    text = task_text() if text is None else text
    (proj / ".workbench-local" / "task.md").write_text(text, encoding="utf-8")
    digest = sha or hashlib.sha256(text.encode()).hexdigest()
    (proj / ".workbench-local" / "gate.json").write_text(
        json.dumps({"result": "FIX", "task_sha256": "x"}) + "\n" + json.dumps({"result": result, "task_sha256": digest}) + "\n\n",
        encoding="utf-8")


def transcript(path, *calls):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": n, "input": i}]}}) for n, i in calls]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run(proj, *, target=None, cwd=None, transcript_path=None, stdin=None):
    data = {"cwd": str(cwd or proj), "tool_input": {"file_path": str(target or proj / "notes.txt")},
            "transcript_path": str(transcript_path) if transcript_path else None}
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
    return subprocess.run([sys.executable, str(HOOK), "pre-tool"], input=stdin if stdin is not None else json.dumps(data),
                          capture_output=True, text=True, env=env, timeout=30)


def allowed(r):
    assert r.returncode == 0 and r.stdout == "" and r.stderr == "", r.stderr


def test_the_regexes_are_the_spec_literals():
    src = HOOK.read_text(encoding="utf-8")
    assert f'LEVEL_RE = r"{LEVEL_RE}"' in src and f'SKILL_RE = r"{SKILL_RE}"' in src


def test_help():
    r = subprocess.run([sys.executable, str(HOOK), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "PreToolUse" in r.stdout


def test_no_task_file(proj):
    allowed(run(proj))


def test_a_target_under_workbench_local(proj):
    write_task(proj)
    allowed(run(proj, target=proj / ".workbench-local" / "task.md"))


def test_a_fix_record_or_another_hash_allows(proj):
    write_task(proj, result="FIX")
    allowed(run(proj))
    write_task(proj, sha="0" * 64)
    allowed(run(proj))


def test_standard_allows(proj):
    write_task(proj, task_text(level="standard", skill="none"))
    allowed(run(proj))


def test_small_with_skill_none_allows(proj):
    write_task(proj, task_text(skill="none"))
    allowed(run(proj))


def test_no_load_blocks(proj, tmp_path):
    write_task(proj)
    r = run(proj, transcript_path=transcript(tmp_path / "t.jsonl"))
    assert r.returncode == 2 and r.stderr.strip() == BLOCK.format(name="brand-profile") and r.stdout == ""


def test_the_block_names_the_plugin_root_when_set(proj, tmp_path):
    write_task(proj)
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": "/plug"}
    r = subprocess.run([sys.executable, str(HOOK), "pre-tool"], input=json.dumps({"cwd": str(proj), "tool_input": {"file_path": "x"}}),
                       capture_output=True, text=True, env=env)
    assert r.returncode == 2 and "read /plug/skills/brand-profile/SKILL.md" in r.stderr


def test_a_plugin_prefix_in_the_task_file_blocks_the_same(proj, tmp_path):
    write_task(proj, task_text(skill="openhora:brand-profile"))
    r = run(proj, transcript_path=transcript(tmp_path / "t.jsonl"))
    assert r.returncode == 2 and r.stderr.strip() == BLOCK.format(name="brand-profile")


@pytest.mark.parametrize("value", ["openhora:brand-profile", "/openhora:brand-profile", "brand-profile"])
def test_a_skill_call_loads(proj, tmp_path, value):
    write_task(proj)
    allowed(run(proj, transcript_path=transcript(tmp_path / "t.jsonl", ("Skill", {"skill": value}))))


def test_a_skill_call_with_command_loads(proj, tmp_path):
    write_task(proj)
    allowed(run(proj, transcript_path=transcript(tmp_path / "t.jsonl", ("Skill", {"command": "/openhora:brand-profile"}))))


def test_a_read_of_the_skill_file_loads(proj, tmp_path):
    write_task(proj)
    allowed(run(proj, transcript_path=transcript(tmp_path / "t.jsonl", ("Read", {"file_path": "/x/skills/brand-profile/SKILL.md"}))))


def test_another_skill_does_not_load(proj, tmp_path):
    write_task(proj)
    r = run(proj, transcript_path=transcript(tmp_path / "t.jsonl", ("Skill", {"skill": "brand-voice"}),
                                              ("Read", {"file_path": "/x/skills/xbrand-profile/SKILL.md"})))
    assert r.returncode == 2


def test_a_subagent_transcript_sees_the_main_one(proj, tmp_path):
    write_task(proj)
    main = tmp_path / "s" / "abc.jsonl"
    transcript(main, ("Skill", {"skill": "openhora:brand-profile"}))
    sub = transcript(tmp_path / "s" / "abc" / "subagents" / "agent-1.jsonl")
    allowed(run(proj, transcript_path=sub))


def test_cwd_in_a_subfolder_reads_the_top_level_task(proj, tmp_path):
    subprocess.run(["git", "init", "-q", str(proj)], check=True)
    write_task(proj)
    sub = proj / "a" / "b"
    sub.mkdir(parents=True)
    r = run(proj, cwd=sub, transcript_path=transcript(tmp_path / "t.jsonl"))
    assert r.returncode == 2


@pytest.mark.parametrize("stdin", ["not json", "[1]", ""])
def test_malformed_input_fails_open(proj, stdin):
    r = run(proj, stdin=stdin)
    assert r.returncode == 0 and r.stderr.strip().endswith("not checked") and r.stderr.startswith("openhora skill hook:")


def test_the_build_links_hooks_and_writes_no_pack_file():
    # build.py builds inside its own adapter's ignored build folder; the test cleans it after.
    r = subprocess.run([sys.executable, str(BUILD), "--pack", "default"], capture_output=True, text=True, timeout=120)
    try:
        assert r.returncode == 0, r.stderr
        built = ROOT / "adapters/claude-code/build/default"
        assert (built / "hooks").is_symlink() and (built / "hooks/hooks.json").is_file()
        assert (built / "hooks/skill_gate.py").is_file()
        assert not (built / "pack.txt").exists()
        assert json.loads((built / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]["matcher"] == \
            "Edit|Write|MultiEdit|NotebookEdit"
    finally:
        subprocess.run([sys.executable, str(BUILD), "--clean"], capture_output=True, text=True)


def test_a_crlf_task_file_still_blocks(proj, tmp_path):
    write_task(proj, task_text().replace("\n", "\r\n"))
    r = run(proj, transcript_path=transcript(tmp_path / "t.jsonl"))
    assert r.returncode == 2 and r.stderr.strip() == BLOCK.format(name="brand-profile")


def test_a_slash_command_message_of_the_person_counts_as_loaded(proj, tmp_path):
    write_task(proj)
    t = tmp_path / "t.jsonl"
    t.write_text(json.dumps({"type": "user", "message": {"role": "user", "content":
        "<command-message>openhora:brand-profile</command-message>\n<command-name>/openhora:brand-profile</command-name>"}})
        + "\n", encoding="utf-8")
    allowed(run(proj, transcript_path=t))
    t.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": [
        {"type": "text", "text": "<command-name>/openhora:brand-voice</command-name>"}]}}) + "\n", encoding="utf-8")
    assert run(proj, transcript_path=t).returncode == 2


def test_the_main_transcript_with_the_load_only_in_a_subagent_file_allows(proj, tmp_path):
    write_task(proj)
    main = transcript(tmp_path / "s" / "sess.jsonl")
    transcript(tmp_path / "s" / "sess" / "subagents" / "agent-1.jsonl", ("Skill", {"skill": "openhora:brand-profile"}))
    allowed(run(proj, transcript_path=main))


def test_the_agent_transcript_path_is_read_when_present(proj, tmp_path):
    write_task(proj)
    main = transcript(tmp_path / "t.jsonl")
    agent = transcript(tmp_path / "elsewhere" / "agent.jsonl", ("Skill", {"skill": "brand-profile"}))
    data = {"cwd": str(proj), "tool_input": {"file_path": str(proj / "notes.txt")}, "transcript_path": str(main),
            "agent_transcript_path": str(agent)}
    allowed(run(proj, stdin=json.dumps(data)))
    del data["agent_transcript_path"]
    assert run(proj, stdin=json.dumps(data)).returncode == 2


def test_a_target_outside_the_project_is_allowed(proj, tmp_path):
    write_task(proj)
    allowed(run(proj, target=tmp_path / "elsewhere" / "plan.md", transcript_path=transcript(tmp_path / "t.jsonl")))
