"""The cost counter (hooks/cost_counter.py): per-session cost by model, skill and tool. Offline, planted transcripts."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "adapters/claude-code/hooks/cost_counter.py"
SID = "sess-1"
SECRET_TEXT = "the quarterly zebra manifest"


def run(stdin, cwd=None):
    return subprocess.run([sys.executable, str(HOOK), "stop"], input=stdin, capture_output=True, text=True,
                          cwd=cwd, timeout=30)


def asst(mid, model="claude-sonnet-5-5", content=None, **usage):
    u = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0}
    u.update(usage)
    return {"type": "assistant", "message": {"id": mid, "role": "assistant", "model": model,
                                              "content": content or [{"type": "text", "text": SECRET_TEXT}],
                                              "usage": u}}


def tool_use(tid, name, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def result(tid, text):
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid,
                                                                      "content": text}]}}


def write_jsonl(path, recs, extra=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in recs) + extra, encoding="utf-8")


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "proj"
    (p / ".workbench-local").mkdir(parents=True)
    return p


def stdin_for(proj, transcript):
    return json.dumps({"session_id": SID, "transcript_path": str(transcript), "cwd": str(proj)})


def out_of(proj):
    return json.loads((proj / ".workbench-local/costs" / f"{SID}.json").read_text())


def test_streamed_message_counts_once_with_largest_values(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("m1", input_tokens=10, output_tokens=1),
                    asst("m1", input_tokens=10, output_tokens=40, cache_read_input_tokens=5),
                    asst("m1", input_tokens=10, output_tokens=30, cache_read_input_tokens=5)])
    r = run(stdin_for(proj, t))
    assert r.returncode == 0 and r.stdout == ""
    m = out_of(proj)["by_model"]["claude-sonnet-5-5"]
    assert (m["input"], m["output"], m["cache_read"]) == (10, 40, 5)


def test_skill_attribution(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [
        asst("a", output_tokens=1),
        asst("b", output_tokens=2, content=[tool_use("u1", "Skill", skill="openhora:eng-implement")]),
        asst("c", output_tokens=4),
        asst("d", output_tokens=8, content=[tool_use("u2", "Read", file_path="/x/skills/brand-profile/SKILL.md")]),
        asst("e", output_tokens=16),
    ])
    sub = t.parent / SID / "subagents" / "agent-1.jsonl"
    write_jsonl(sub, [asst("s1", output_tokens=32),
                      asst("s2", output_tokens=64, content=[tool_use("u3", "Skill", skill="eng-implement")]),
                      asst("s3", output_tokens=128)])
    assert run(stdin_for(proj, t)).returncode == 0
    by = out_of(proj)["by_skill"]
    # a message that loads a skill belongs to the skill loaded before it
    assert by["none"]["output"] == 1 + 2
    assert by["eng-implement"]["output"] == 4 + 8 + 128
    assert by["brand-profile"]["output"] == 16
    assert by["subagent"]["output"] == 32 + 64


def test_by_tool_calls_and_result_chars(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", content=[tool_use("t1", "Bash", command="ls"), tool_use("t2", "Read", file_path="/a")]),
                    result("t1", "x" * 10),
                    asst("b", content=[tool_use("t3", "Bash", command="pwd")]),
                    result("t3", [{"type": "text", "text": "y" * 5}])])
    run(stdin_for(proj, t))
    bt = out_of(proj)["by_tool"]
    assert bt["Bash"] == {"calls": 2, "result_chars": 15}
    assert bt["Read"] == {"calls": 1, "result_chars": 0}


def test_costs_and_unknown_model(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    cc = {"ephemeral_5m_input_tokens": 1_000_000, "ephemeral_1h_input_tokens": 1_000_000}
    write_jsonl(t, [
        asst("a", input_tokens=1_000_000, output_tokens=1_000_000, cache_read_input_tokens=1_000_000, cache_creation=cc),
        asst("b", model="mystery-model", input_tokens=500),
        asst("c", model="<synthetic>", input_tokens=999),
        {"type": "assistant", "message": {"id": "d", "role": "assistant", "model": "claude-sonnet-5-5", "content": []}},
    ])
    run(stdin_for(proj, t))
    o = out_of(proj)
    # sonnet 5.5 in the repository table: 2 + 10 + 0.1 + 2.5 + 4 per million
    assert o["by_model"]["claude-sonnet-5-5"]["cost_usd"] == pytest.approx(18.6)
    assert o["by_model"]["claude-sonnet-5-5"]["cache_write_1h"] == 1_000_000
    assert o["total_usd"] == pytest.approx(18.6)
    assert o["cost_unknown"] == ["mystery-model"]
    assert o["by_model"]["mystery-model"]["input"] == 500
    assert "<synthetic>" not in o["by_model"]
    assert o["prices_sha256"] and len(o["prices_sha256"]) == 64


def test_cache_creation_without_split_is_5m(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", cache_creation_input_tokens=1_000_000)])
    run(stdin_for(proj, t))
    m = out_of(proj)["by_model"]["claude-sonnet-5-5"]
    assert m["cache_write_5m"] == 1_000_000 and m["cache_write_1h"] == 0
    assert m["cost_usd"] == pytest.approx(2.5)


def test_writes_nothing_without_project_markers(tmp_path):
    p = tmp_path / "bare"
    p.mkdir()
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", output_tokens=1)])
    r = run(stdin_for(p, t))
    assert r.returncode == 0 and r.stdout == ""
    assert not (p / ".workbench-local").exists()


def test_state_file_marker_and_gitignore_created_once(tmp_path):
    p = tmp_path / "proj2"
    (p / "docs/workbench").mkdir(parents=True)
    (p / "docs/workbench/state.md").write_text("# state\n")
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", output_tokens=1)])
    run(stdin_for(p, t))
    gi = p / ".workbench-local/costs/.gitignore"
    assert gi.read_text() == "*\n"
    gi.write_text("*\n# kept\n")
    run(stdin_for(p, t))
    assert gi.read_text() == "*\n# kept\n"


@pytest.mark.parametrize("stdin", ["", "not json", "[]", json.dumps({"session_id": SID}),
                                   json.dumps({"session_id": "../x", "transcript_path": "/nope", "cwd": "/tmp"})])
def test_bad_input_exits_zero_silently(stdin):
    r = run(stdin)
    assert r.returncode == 0 and r.stdout == ""


def test_missing_transcript_and_bad_lines(proj, tmp_path):
    assert run(stdin_for(proj, tmp_path / "missing.jsonl")).returncode == 0
    assert not (proj / ".workbench-local/costs").exists()
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", output_tokens=3)], extra="this is not json\n[1, 2]\n")
    r = run(stdin_for(proj, t))
    assert r.returncode == 0 and r.stdout == ""
    assert out_of(proj)["by_model"]["claude-sonnet-5-5"]["output"] == 3


def test_output_holds_no_transcript_text(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", output_tokens=3, content=[{"type": "text", "text": SECRET_TEXT},
                                                        tool_use("t1", "Bash", command="echo zebra-secret")]),
                    result("t1", "zebra result text")])
    run(stdin_for(proj, t))
    raw = (proj / ".workbench-local/costs" / f"{SID}.json").read_text()
    for s in ("zebra", "quarterly", "echo"):
        assert s not in raw


def test_help():
    r = subprocess.run([sys.executable, str(HOOK), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "Stop hook" in r.stdout


def test_request_id_fallback_counts_once(proj, tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    recs = []
    for out in (5, 20, 10):
        r = asst("x", output_tokens=out)
        del r["message"]["id"]
        r["requestId"] = "req-1"
        recs.append(r)
    write_jsonl(t, recs)
    run(stdin_for(proj, t))
    assert out_of(proj)["by_model"]["claude-sonnet-5-5"]["output"] == 20


def test_price_found_through_anthropic_prefix(proj, tmp_path):
    # the table's id is anthropic/claude-opus-5-5; the transcript's model id has no prefix (and no alias is needed)
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", model="claude-opus-5-5", input_tokens=1_000_000)])
    run(stdin_for(proj, t))
    o = out_of(proj)
    assert o["cost_unknown"] == [] and o["total_usd"] == pytest.approx(4.0)


def test_subagent_files_capped_at_50_newest_first(proj, tmp_path):
    import os
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("main", output_tokens=1)])
    for n in range(55):
        p = t.parent / SID / "subagents" / f"a{n:02d}.jsonl"
        write_jsonl(p, [asst(f"s{n}", output_tokens=1000)])
        os.utime(p, (1_000_000 + n, 1_000_000 + n))
    run(stdin_for(proj, t))
    o = out_of(proj)
    assert o["by_model"]["claude-sonnet-5-5"]["output"] == 1 + 50 * 1000  # the 5 oldest are left out


def test_missing_cwd_writes_nothing(tmp_path):
    t = tmp_path / "t" / f"{SID}.jsonl"
    write_jsonl(t, [asst("a", output_tokens=1)])
    gone = tmp_path / "does-not-exist"
    r = run(json.dumps({"session_id": SID, "transcript_path": str(t), "cwd": str(gone)}))
    assert r.returncode == 0 and r.stdout == ""
    assert not gone.exists()
