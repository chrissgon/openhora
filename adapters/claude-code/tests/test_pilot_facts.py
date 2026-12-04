"""Tests for the process-facts script (adapters/claude-code/pilot_facts.py). Offline, no model, fake transcripts in tmp_path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "adapters/claude-code/pilot_facts.py"
MODEL = "claude-opus-5-5"


def msg(mid, ts, inp=0, cr=0, w5=0, w1=0, blocks=(), side=False, model=MODEL, rid=None):
    usage = {"input_tokens": inp, "output_tokens": 5, "cache_read_input_tokens": cr,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
    return {"type": "assistant", "timestamp": ts, "isSidechain": side, "requestId": rid or "req_" + mid,
            "message": {"id": mid, "model": model, "usage": usage, "content": list(blocks)}}


def tool(tid, name, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def text(value):
    return {"type": "text", "text": value}


def write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n")
    return path


def run(*sessions):
    args = [a for s in sessions for a in ("--session", str(s))]
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def facts(*sessions):
    p = run(*sessions)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def one(tmp_path, lines):
    return facts(write(tmp_path / "s.jsonl", lines))


def test_main_messages_counts_distinct_ids(tmp_path):
    session = write(tmp_path / "s.jsonl", [
        msg("m1", "2026-12-04T10:00:00Z", inp=3),
        msg("m1", "2026-12-04T10:00:01Z", inp=3),
        msg("m2", "2026-12-04T10:00:02Z", inp=4),
        msg("m3", "2026-12-04T10:00:03Z", inp=4, model="<synthetic>"),
        msg("m4", "2026-12-04T10:00:04Z", inp=4, side=True),
        "not json"])
    write(tmp_path / "s" / "subagents" / "agent-1.jsonl", [msg("m9", "2026-12-04T10:00:05Z", inp=1)])
    out = facts(session)
    assert out["main_messages"] == 2 and out["files"] == 1


def test_first_prompt_tokens_of_first_message(tmp_path):
    out = one(tmp_path, [
        msg("m1", "2026-12-04T10:00:00Z", inp=2, cr=100, w5=10, w1=1),
        msg("m1", "2026-12-04T10:00:01Z", inp=3, cr=90, w5=20, w1=1),
        msg("m2", "2026-12-04T10:00:02Z", inp=999, cr=999, w5=999, w1=999)])
    assert out["first_prompt_tokens"] == 3 + 100 + 20 + 1
    assert one(tmp_path, [])["first_prompt_tokens"] == 0


def test_orchestrator_loaded_by_skill_or_read(tmp_path):
    def loaded(block):
        return one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block])])["orchestrator_loaded"]
    assert loaded(tool("t1", "Skill", skill="openhora:core-orchestrator")) is True
    assert loaded(tool("t1", "Skill", command="/core-orchestrator")) is True
    assert loaded(tool("t1", "Read", file_path="/x/skills/core-orchestrator/SKILL.md")) is True
    assert loaded(tool("t1", "Skill", skill="eng-root-cause")) is False
    assert loaded(tool("t1", "Read", file_path="/x/skills/core-orchestrator/references/levels.md")) is False


def test_orchestrator_first_after_reads_only(tmp_path):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[
        tool("t1", "Read", file_path="/p/a.py"), tool("t2", "Grep", pattern="x"), tool("t3", "Glob", pattern="*"),
        tool("t4", "Skill", skill="openhora:core-orchestrator"), tool("t5", "Bash", command="ls")])])
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is True


@pytest.mark.parametrize("before", [tool("t0", "Bash", command="ls"), tool("t0", "Edit", file_path="/p/a.py"),
                                    tool("t0", "Skill", skill="eng-root-cause")])
def test_orchestrator_first_false(tmp_path, before):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[before, tool("t1", "Skill", skill="core-orchestrator")])])
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is False
    none = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[before])])
    assert none["orchestrator_loaded"] is False and none["orchestrator_first"] is False


def test_level_line_values(tmp_path):
    def level(*texts):
        return one(tmp_path, [msg(f"m{i}", f"2026-12-04T10:00:0{i}Z", blocks=[text(t)]) for i, t in enumerate(texts)])["level_line"]
    assert level("Level: standard (security)") == "standard"
    assert level("intro\n**Level:** small") == "small"
    assert level("> Level: Large") == "large"
    assert level("Level: huge") == "other"
    assert level("no such line", "Flow: fix-bug") is None
    assert level("Level: large", "Level: small") == "large"


def test_card_shown_needs_both_lines_in_one_block(tmp_path):
    both = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Flow: fix-bug\nLevel: small\n1. do it")])])
    assert both["card_shown"] is True
    apart = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Flow: fix-bug")]),
                           msg("m2", "2026-12-04T10:00:01Z", blocks=[text("Level: small")])])
    assert apart["card_shown"] is False and apart["level_line"] == "small"


def test_deviation_lines_counted_once(tmp_path):
    block = text("Deviation: skipped the plan\nsome words\n**Deviation:** no tests\nDeviation:\n")
    once = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block])])
    twice = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block]),
                           msg("m1", "2026-12-04T10:00:01Z", blocks=[block])])
    assert once["deviation_lines"] == 2 and twice["deviation_lines"] == 2


def test_two_main_files_in_time_order(tmp_path):
    first = write(tmp_path / "z-first.jsonl", [
        msg("m1", "2026-12-04T10:00:00Z", inp=7, blocks=[text("Level: small"), tool("t1", "Bash", command="ls")]),
        msg("m2", "2026-12-04T10:00:01Z", blocks=[tool("t2", "Skill", skill="core-orchestrator")])])
    second = write(tmp_path / "a-second.jsonl", [
        msg("m2", "2026-12-04T10:05:00Z", blocks=[tool("t2", "Skill", skill="core-orchestrator")]),
        msg("m1", "2026-12-04T10:05:01Z", inp=7, blocks=[text("Level: small"), tool("t1", "Bash", command="ls")]),
        msg("m3", "2026-12-04T10:05:02Z", blocks=[text("Level: large")])])
    out = facts(second, first)
    assert out["files"] == 2 and out["main_messages"] == 3 and out["first_prompt_tokens"] == 7
    assert out["level_line"] == "small"
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is False  # the Bash of the first file came first
    assert facts(first, second) == out


def test_bad_input_exit_2(tmp_path):
    p = run(tmp_path / "missing.jsonl")
    assert p.returncode == 2 and "not a file" in p.stderr
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True).returncode == 2


def test_help():
    p = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert p.returncode == 0 and "--session" in p.stdout


def user_result(tid, body):
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": body}]}}


REPORT = ("## Findings\n- a.py:3 — `x` — breaks y — high — fix: z\n"
          "- b.py:9 — `q` — minor — low — fix: w")


def review_session(tmp_path, side=False, result=True):
    lines = [msg("m1", "2026-12-04T10:00:00Z", side=side, blocks=[
        tool("t1", "Agent", subagent_type="openhora:reviewer", prompt="P", description="D"),
        tool("t2", "Task", subagent_type="general-purpose")])]
    if result:
        lines.append(user_result("t1", REPORT))
        lines.append(user_result("t2", "- c — high — fix: no"))
    return write(tmp_path / "s.jsonl", lines)


def test_level_last(tmp_path):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Level: small"), text("Level: standard")])])
    assert out["level_line"] == "small" and out["level_last"] == "standard"
    assert one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("hello")])])["level_last"] is None


def test_review_starts_and_findings(tmp_path):
    out = facts(review_session(tmp_path))
    assert out["review_starts"] == 1
    assert out["review_findings"] == {"blocking": 0, "high": 1, "medium": 0, "low": 1}


def test_review_out_file(tmp_path):
    target = tmp_path / "reviews" / "r.json"
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(review_session(tmp_path)),
                        "--review-out", str(target)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert json.loads(target.read_text()) == [{"subagent_type": "openhora:reviewer", "description": "D", "prompt": "P",
                                               "report": REPORT}]


def test_no_review_gives_null(tmp_path):
    target = tmp_path / "r.json"
    session = write(tmp_path / "s.jsonl", [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("hi")])])
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(session), "--review-out", str(target)],
                       capture_output=True, text=True)
    out = json.loads(p.stdout)
    assert out["review_starts"] == 0 and out["review_findings"] is None
    assert json.loads(target.read_text()) == []


def test_review_call_without_result_gives_null_findings(tmp_path):
    out = facts(review_session(tmp_path, result=False))
    assert out["review_starts"] == 1 and out["review_findings"] is None


def test_sidechain_reviewer_ignored(tmp_path):
    out = facts(review_session(tmp_path, side=True))
    assert out["review_starts"] == 0 and out["review_findings"] is None


def test_review_findings_accept_blocker_major_minor_nit(tmp_path):
    report = ("- a.py:1 — `x` — y — **major** — fix: z\n"
              "- b.py:93 — `if data.get(\"version\") != 1:` — True == 1 — minor — fix: type check\n"
              "- c.py:2 — `q` — style — nit — fix: w")
    lines = [msg("m1", "2026-12-04T10:00:00Z", blocks=[tool("t1", "Agent", subagent_type="x:reviewer")]),
             user_result("t1", report)]
    out = facts(write(tmp_path / "s.jsonl", lines))
    assert out["review_findings"] == {"blocking": 0, "high": 1, "medium": 1, "low": 1}
