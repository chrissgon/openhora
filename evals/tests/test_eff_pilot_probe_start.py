"""Tests for evals/pilots/eff/probe_start.py (EFF minimal stage 2, item 1): planted result lines and transcripts, no model call."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "evals/pilots/eff/probe_start.py"
FIXTURES = ["f1", "f2"]
PRICES = {"models": {"anthropic/claude-sonnet-5-5": {"aliases": ["claude-sonnet-5-5"], "cache_read_usd_per_mtok": 0.1,
                                                      "cache_write_usd_per_mtok": 2.5, "cache_write_1h_usd_per_mtok": 4}}}


def probe_mod():
    spec = importlib.util.spec_from_file_location("probe_start_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def line(arm, fx, rnd, read, w1h=0, w5m=0, inp=0, **over):
    base = {"pilot": 2, "stage": 2, "label": "base", "commit": "0123456789ab", "fixture": fx, "arm": arm, "round": rnd,
            "date": "2026-12-21", "adapter": "claude-code", "adapter_version": "9.9.9", "session_model": "claude-sonnet-5-5",
            "usage": {"claude-sonnet-5-5": {"input": 1, "output": 2, "cache_read": 3, "cache_write_5m": 4, "cache_write_1h": 5}},
            "cost_usd": 0.1, "cost_unknown": [], "prices_sha256": "a" * 64, "duration_s": 5.0, "hidden_passed": 3, "hidden_total": 3,
            "files_outside_scope": 0, "stopped": None, "interventions": 0, "subagents": 0, "main_messages": 4,
            "first_prompt_tokens": 20000, "deviation_lines": 0, "orchestrator_loaded": False, "orchestrator_first": False,
            "card_shown": False, "level_line": "small", "denials": 0, "status": "ok",
            "first_input": inp, "first_cache_read": read, "first_cache_write_5m": w5m, "first_cache_write_1h": w1h,
            "requested_model": "claude-sonnet-5-5"}
    base.update(over)
    return base


def transcript(work, label, arm, fx, rnd, skills="skill-a", stamp="t1", uid="u1", sid=None):
    sid = sid or f"sess-{arm}-{fx}-{rnd}"
    d = work / f"{label}-{arm}-{fx}-{rnd}" / "home" / ".claude" / "projects" / "-proj"
    d.mkdir(parents=True)
    ev = [{"type": "system", "subtype": "init", "uuid": uid, "sessionId": sid, "timestamp": stamp, "cwd": "/w"},
          {"type": "attachment", "attachment": {"type": "skill_listing", "content": skills}, "uuid": uid + "x", "sessionId": sid,
           "timestamp": stamp, "path": f"/w/{sid}/x"},
          {"type": "assistant", "uuid": "a", "message": {"content": "SECRET REPLY"}}]
    (d / f"{sid}.jsonl").write_text("\n".join(json.dumps(e) for e in ev) + "\n")
    (d / sid).mkdir()
    (d / sid / "subagents").mkdir()
    (d / sid / "subagents" / "agent-1.jsonl").write_text("{}\n")  # never read


def plant(tmp_path, a_read, e_read, e_w1h, e_w5m=0, fixtures=FIXTURES, skills_e3="skill-a"):
    """Rounds 1 to 3 of arms A and E for each fixture; the same read and write in every round."""
    work = tmp_path / "work"
    rows = []
    for arm, read, w1h, w5m in (("A", a_read, 1000, 0), ("E", e_read, e_w1h, e_w5m)):
        total = 100000
        for fx in fixtures:
            for rnd in (1, 2, 3):
                rows.append(line(arm, fx, rnd, read, w1h=w1h, w5m=w5m, inp=total - read - w1h - w5m))
                transcript(work, "base", arm, fx, rnd, skills=skills_e3 if (arm == "E" and rnd == 3) else "skill-a")
    path = tmp_path / "rounds.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps(PRICES))
    return path, work, prices


def run(mod, path, work, prices, capsys, fixtures="f1,f2", fmt="json"):
    code = mod.main(["--file", str(path), "--work", str(work), "--label", "base", "--fixtures", fixtures,
                     "--model", "claude-sonnet-5-5", "--prices", str(prices), "--format", fmt])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_harness_when_the_model_alone_does_not_reuse(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=20000, e_read=20000, e_w1h=40000)
    code, out, _ = run(probe_mod(), path, work, prices, capsys)
    rep = json.loads(out)
    assert code == 0 and rep["verdict"] == "harness" and rep["build"] is False and rep["R_A"] == 0.2


def test_reused_when_the_plugin_keeps_the_reuse(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=75000, e_w1h=2000)
    rep = json.loads(run(probe_mod(), path, work, prices, capsys)[1])
    assert rep["verdict"] == "reused" and rep["R_E"] == 0.75 and rep["build"] is False


def test_plugin_when_the_plugin_breaks_the_reuse_and_the_bound_is_a_cent(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=40000, e_w1h=50000)
    rep = json.loads(run(probe_mod(), path, work, prices, capsys)[1])
    # 50000 tokens * (4 - 0.1) / 1e6 = 0.195
    assert rep["verdict"] == "plugin" and rep["build"] is True and rep["bound_usd"] == pytest.approx(0.195)


def test_plugin_below_the_bound_is_not_built(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=40000, e_w1h=1000, e_w5m=1000)
    rep = json.loads(run(probe_mod(), path, work, prices, capsys)[1])
    # 2000 tokens * 3.9 / 1e6 = 0.0078
    assert rep["verdict"] == "plugin_below_bound" and rep["build"] is False and rep["bound_usd"] == pytest.approx(0.0078)


def test_the_margin_is_inclusive_and_round_1_is_apart(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=70000, e_w1h=1000)
    lines = [json.loads(l) for l in path.read_text().splitlines()]
    for l in lines:
        if l["round"] == 1:
            l["first_cache_read"] = 0  # round 1 is reported and never used in the rule
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    rep = json.loads(run(probe_mod(), path, work, prices, capsys)[1])
    assert rep["verdict"] == "reused" and rep["R_A"] == 0.8 and rep["R_E"] == 0.7
    assert any(e["round"] == 1 and e["reuse"] == 0.0 for e in rep["rounds"])


def test_zero_total_gives_null_reuse(tmp_path):
    mod = probe_mod()
    assert mod.reuse_of(line("A", "f1", 1, 0)) == (0, None)


def test_refuses_two_dates_for_one_arm_and_fixture(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=80000, e_w1h=0)
    lines = [json.loads(l) for l in path.read_text().splitlines()]
    lines[1]["date"] = "2026-12-22"
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    code, out, err = run(probe_mod(), path, work, prices, capsys)
    assert code == 2 and out == "" and "date or adapter_version" in err


def test_refuses_two_adapter_versions(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=80000, e_w1h=0)
    lines = [json.loads(l) for l in path.read_text().splitlines()]
    lines[2]["adapter_version"] = "9.9.8"
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    assert run(probe_mod(), path, work, prices, capsys)[0] == 2


def test_refuses_a_missing_transcript(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=80000, e_w1h=0)
    import shutil
    shutil.rmtree(work / "base-E-f2-2")
    code, _, err = run(probe_mod(), path, work, prices, capsys)
    assert code == 2 and "transcript" in err


def test_refuses_a_missing_round(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=80000, e_w1h=0)
    keep = [l for l in path.read_text().splitlines() if not ('"round": 3' in l and '"arm": "A"' in l and '"f1"' in l)]
    path.write_text("\n".join(keep) + "\n")
    assert run(probe_mod(), path, work, prices, capsys)[0] == 2


def test_an_event_differing_only_in_volatile_keys_hashes_equal(tmp_path):
    mod = probe_mod()
    transcript(tmp_path, "base", "E", "f1", 2, stamp="t1", uid="u1")
    transcript(tmp_path, "base", "E", "f1", 3, stamp="t2", uid="u2")
    a = mod.start_events(str(tmp_path), "base-E-f1-2")
    b = mod.start_events(str(tmp_path), "base-E-f1-3")
    assert [k for k, _ in a] == ["system:init", "attachment:skill_listing"]  # stops at the first assistant event
    assert mod.differing_kinds(a, b) == []


def test_a_differing_skill_listing_is_named_and_no_text_is_printed(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=40000, e_w1h=50000, skills_e3="skill-a skill-b")
    code, out, _ = run(probe_mod(), path, work, prices, capsys)
    rep = json.loads(out)
    assert rep["events"]["E-f1"]["differing_kinds"] == ["attachment:skill_listing"]
    assert rep["events"]["A-f1"]["differing_kinds"] == []
    assert "SECRET REPLY" not in out and "skill-b" not in out
    md = run(probe_mod(), path, work, prices, capsys, fmt="markdown")[1]
    assert "attachment:skill_listing" in md and "Verdict: plugin" in md


def test_a_price_entry_without_a_1h_write_is_refused(tmp_path, capsys):
    path, work, prices = plant(tmp_path, a_read=80000, e_read=80000, e_w1h=0)
    prices.write_text(json.dumps({"models": {"anthropic/claude-sonnet-5-5": {"aliases": ["claude-sonnet-5-5"], "cache_read_usd_per_mtok": 0.1}}}))
    assert run(probe_mod(), path, work, prices, capsys)[0] == 2
