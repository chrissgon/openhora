"""Tests for the pilot's usage script (adapters/claude-code/pilot_usage.py). Offline, no model, fake transcripts in tmp_path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "adapters/claude-code/pilot_usage.py"


def assistant(model, mid, ts, inp=0, out=0, cr=0, cw=None, split=None, rid=None, content=None, side=False):
    usage = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr}
    if cw is not None:
        usage["cache_creation_input_tokens"] = cw
    if split:
        usage["cache_creation"] = {"ephemeral_5m_input_tokens": split[0], "ephemeral_1h_input_tokens": split[1]}
    return {"type": "assistant", "timestamp": ts, "isSidechain": side, "requestId": rid or "req_" + mid,
            "message": {"model": model, "id": mid, "usage": usage, "content": content or []}}


def write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n")


def run(session, *extra):
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(session), *extra], capture_output=True, text=True)
    return p


def prices(tmp_path):
    f = tmp_path / "prices.json"
    f.write_text(json.dumps({"models": {
        "anthropic/claude-sonnet-5-5": {"aliases": ["claude-sonnet-5-5"], "input_usd_per_mtok": 2, "output_usd_per_mtok": 10,
                                        "cache_read_usd_per_mtok": 0.2, "cache_write_usd_per_mtok": 2.5},
        "vendor/cheap": {"aliases": ["cheap-1"], "input_usd_per_mtok": 1, "output_usd_per_mtok": 1,
                         "cache_read_usd_per_mtok": 1, "cache_write_usd_per_mtok": 1}}}))
    return f


def test_full_transcript(tmp_path):
    task = {"type": "tool_use", "id": "t1", "name": "Task", "input": {"subagent_type": "builder"}}
    agent = {"type": "tool_use", "id": "t2", "name": "Agent", "input": {"subagent_type": "reviewer"}}
    agent2 = {"type": "tool_use", "id": "t3", "name": "Agent", "input": {"subagent_type": "builder"}}
    refused = {"type": "user", "timestamp": "2026-12-03T10:00:30Z", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": json.dumps({"ok": False, "problems": ["x"]})}]}}
    passed = {"type": "user", "timestamp": "2026-12-03T10:00:31Z", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t2", "content": [{"type": "text", "text": '{"ok": true}'}]}]}}
    main = tmp_path / "abc.jsonl"
    write(main, [
        {"type": "queue-operation", "timestamp": "2026-12-03T10:00:00Z"},
        assistant("claude-sonnet-5-5", "m1", "2026-12-03T10:00:10Z", inp=2, out=1, cr=100, split=(0, 50), cw=50, content=[task]),
        assistant("claude-sonnet-5-5", "m1", "2026-12-03T10:00:11Z", inp=2, out=40, cr=100, split=(0, 50), cw=50, content=[task]),
        assistant("claude-sonnet-5-5", "m2", "2026-12-03T10:00:20Z", inp=10, out=5, cw=20, content=[agent, agent2]),
        assistant("<synthetic>", "m3", "2026-12-03T10:00:21Z", inp=999, out=999),
        {"type": "assistant", "timestamp": "2026-12-03T10:00:22Z", "message": {"model": "claude-sonnet-5-5", "id": "m4"}},
        "this is not json",
        refused, passed,
        assistant("unpriced-model", "m5", "2026-12-03T10:01:00Z", inp=7, out=7),
    ])
    write(tmp_path / "abc" / "subagents" / "agent-1.jsonl", [
        assistant("cheap-1", "s1", "2026-12-03T10:00:40Z", inp=1000, out=500, cr=200, split=(30, 70), side=True),
    ])
    p = run(main, "--prices", str(prices(tmp_path)))
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["usage"]["claude-sonnet-5-5"] == {"input": 12, "output": 45, "cache_read": 100, "cache_write_5m": 20, "cache_write_1h": 50}
    assert r["usage"]["cheap-1"] == {"input": 1000, "output": 500, "cache_read": 200, "cache_write_5m": 30, "cache_write_1h": 70}
    assert r["usage"]["unpriced-model"]["input"] == 7 and "<synthetic>" not in r["usage"]
    sonnet = (12 * 2 + 45 * 10 + 100 * 0.2 + 20 * 2.5 + 50 * 2.5) / 1e6  # no 1-hour price in this entry: 1-hour writes at the 5-minute price
    cheap = (1000 + 500 + 200 + 100) / 1e6
    assert r["cost_usd"] == pytest.approx(sonnet + cheap, abs=1e-9)
    assert r["cost_unknown"] == ["unpriced-model"]
    assert r["cache_write_priced_as"] == "5m and 1h"
    assert r["duration_s"] == 60
    assert r["subagent_starts"] == {"builder": 2, "reviewer": 1}
    assert r["briefs_refused"] == 1
    assert r["skipped_lines"] == 1 and r["files"] == 2
    import hashlib
    assert r["prices_sha256"] == hashlib.sha256((tmp_path / "prices.json").read_bytes()).hexdigest()


def test_one_hour_writes_are_priced_at_the_entry_one_hour_price(tmp_path):
    main = tmp_path / "abc.jsonl"
    write(main, [assistant("claude-sonnet-5-5", "m1", "2026-12-03T10:00:10Z", inp=10, out=5, cr=100, split=(20, 50), cw=70)])
    f = tmp_path / "prices.json"
    f.write_text(json.dumps({"models": {"anthropic/claude-sonnet-5-5": {
        "aliases": ["claude-sonnet-5-5"], "input_usd_per_mtok": 2, "output_usd_per_mtok": 10, "cache_read_usd_per_mtok": 0.2,
        "cache_write_usd_per_mtok": 2.5, "cache_write_1h_usd_per_mtok": 4}}}))
    r = json.loads(run(main, "--prices", str(f)).stdout)
    assert r["cost_usd"] == pytest.approx((10 * 2 + 5 * 10 + 100 * 0.2 + 20 * 2.5 + 50 * 4) / 1e6, abs=1e-9)
    assert r["cost_unknown"] == []


def test_one_hour_writes_without_a_one_hour_price_take_the_five_minute_price(tmp_path):
    main = tmp_path / "abc.jsonl"
    write(main, [assistant("claude-sonnet-5-5", "m1", "2026-12-03T10:00:10Z", inp=10, out=5, cr=100, split=(20, 50), cw=70)])
    r = json.loads(run(main, "--prices", str(prices(tmp_path))).stdout)
    assert r["cost_usd"] == pytest.approx((10 * 2 + 5 * 10 + 100 * 0.2 + 70 * 2.5) / 1e6, abs=1e-9)


def test_only_one_hour_writes_and_no_cache_write_price_is_unknown(tmp_path):
    main = tmp_path / "abc.jsonl"
    write(main, [assistant("claude-sonnet-5-5", "m1", "2026-12-03T10:00:10Z", inp=10, split=(0, 50), cw=50)])
    f = tmp_path / "prices.json"
    f.write_text(json.dumps({"models": {"claude-sonnet-5-5": {"input_usd_per_mtok": 2}}}))
    assert json.loads(run(main, "--prices", str(f)).stdout)["cost_unknown"] == ["claude-sonnet-5-5"]


def test_sidechain_lines_in_main_and_request_id_fallback(tmp_path):
    main = tmp_path / "s.jsonl"
    a = assistant("claude-sonnet-5-5", "x", "2026-12-03T10:00:00Z", inp=5, out=1, side=True)
    del a["message"]["id"]
    b = dict(a, message=dict(a["message"], usage={"input_tokens": 5, "output_tokens": 9}))
    write(main, [a, b])
    r = json.loads(run(main, "--prices", str(prices(tmp_path))).stdout)
    assert r["usage"]["claude-sonnet-5-5"]["output"] == 9 and r["usage"]["claude-sonnet-5-5"]["input"] == 5


def test_no_split_counts_as_5m(tmp_path):
    main = tmp_path / "s.jsonl"
    write(main, [assistant("claude-sonnet-5-5", "a", "2026-12-03T10:00:00Z", cw=33)])
    r = json.loads(run(main, "--prices", str(prices(tmp_path))).stdout)
    assert r["usage"]["claude-sonnet-5-5"]["cache_write_5m"] == 33 and r["usage"]["claude-sonnet-5-5"]["cache_write_1h"] == 0


def test_bad_input_exit_2(tmp_path):
    p = run(tmp_path / "missing.jsonl")
    assert p.returncode == 2 and p.stdout == ""


def test_help():
    p = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert p.returncode == 0 and "--session" in p.stdout


def test_transcript_shaped_like_the_harness_writes_it(tmp_path):
    """One assistant line with the harness's usage shape (extra keys, a 1-hour-only cache write): the figures come out as written."""
    line = {"type": "assistant", "timestamp": "2026-12-03T04:16:57.145Z", "isSidechain": False, "requestId": "req_1",
            "message": {"model": "claude-sonnet-5-5", "id": "msg_1", "content": [{"type": "text", "text": "ok"}],
                        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 18201, "cache_read_input_tokens": 13918,
                                  "output_tokens": 4, "output_tokens_details": {"thinking_tokens": 0},
                                  "server_tool_use": {"web_search_requests": 0}, "service_tier": "standard",
                                  "cache_creation": {"ephemeral_1h_input_tokens": 18201, "ephemeral_5m_input_tokens": 0},
                                  "iterations": [{"input_tokens": 2, "output_tokens": 4}]}}}
    main = tmp_path / "s.jsonl"
    write(main, [{"type": "attachment", "timestamp": "2026-12-03T04:16:56.054Z"}, line, {"type": "last-prompt"}])
    r = json.loads(run(main, "--prices", str(prices(tmp_path))).stdout)
    assert r["usage"] == {"claude-sonnet-5-5": {"input": 2, "output": 4, "cache_read": 13918, "cache_write_5m": 0,
                                                "cache_write_1h": 18201}}
    assert r["duration_s"] == pytest.approx(1.091)


def test_price_lookup_agrees_with_the_runtime_table():
    """The script reads the price file on its own (the layer map keeps adapters from importing the runtime): same answers."""
    sys.path.insert(0, str(ROOT / "runtime"))
    import prices as runtime_prices
    sys.path.insert(0, str(ROOT / "adapters/claude-code"))
    import pilot_usage
    path = ROOT / "runtime/prices.json"
    table, mine = runtime_prices.load(str(path)), pilot_usage.load_prices(path.read_bytes())
    usage = {"input": 1000, "output": 2000, "cache_read": 3000, "cache_write": 4000}
    for model in list(table["models"]) + ["no-such-model"]:
        names = [model] + list(table["models"].get(model, {}).get("aliases") or [])
        for name in names:
            assert pilot_usage.expected_cost(usage, pilot_usage.price_of(mine, name)) == \
                runtime_prices.expected_cost(usage, runtime_prices.price_of(table, [name]))


HOOK_TEXT = ("PreToolUse:Agent hook error: The implementer starts only from a brief that passes core-task-brief's checker. "
             "Write the brief, fix what is listed, and start the implementer again.\n- problem one\n- problem two")


def result(tid, text, error=False):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tid, "is_error": error, "content": text}]}}


def refused_count(tmp_path, main_lines, sub_lines=None):
    main = tmp_path / "r.jsonl"
    write(main, main_lines)
    if sub_lines:
        write(tmp_path / "r" / "subagents" / "agent-1.jsonl", sub_lines)
    p = run(main, "--prices", str(prices(tmp_path)))
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["briefs_refused"]


def test_hook_refusal_counts_once_per_tool_use(tmp_path):
    # a duplicate streaming line of the same result does not double count; the subagent transcript counts too
    n = refused_count(tmp_path, [result("h1", HOOK_TEXT, True), result("h1", HOOK_TEXT, True),
                                 result("h2", [{"type": "text", "text": "  " + HOOK_TEXT}], True)],
                      [result("h3", HOOK_TEXT, True)])
    assert n == 3


def test_generic_ok_false_does_not_count(tmp_path):
    assert refused_count(tmp_path, [result("g1", json.dumps({"ok": False})),
                                    result("g2", json.dumps({"ok": False, "errors": ["x"]})),
                                    result("g3", "PreToolUse:Agent hook error: some other hook said no")]) == 0


def test_check_brief_answer_with_problems_counts(tmp_path):
    assert refused_count(tmp_path, [result("c1", json.dumps({"ok": False, "problems": ["no scope"]})),
                                    result("c2", json.dumps({"ok": True, "problems": []}))]) == 1


def test_allowed_implementer_start_counts_zero(tmp_path):
    assert refused_count(tmp_path, [result("a1", "Agent started: implementer done."),
                                    result("a2", [{"type": "text", "text": "ok"}])]) == 0
