"""Tests for the checklist judge of the non-code fixtures (evals/pilots/eff/judge.py). Offline: the judge's call is always a fake."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JUDGE = ROOT / "evals/pilots/eff/judge.py"
FIX = ROOT / "evals/pilots/eff/fixtures"
PROMPT = ROOT / "evals/pilots/eff/judge-prompt.md"

# Evidence for the points that have no needle: a passage of the planted work.
MANUAL = {("f9", "P10"): "Which loaf should Mira bake for the next open day?",
          ("f9", "P12"): "It has not been published",
          ("f10", "P9"): "At most one emoji and two hashtags in a post, no exclamation marks, and every post ends with a question.",
          ("f10", "P4"): "23 shop websites audited since 2023",
          ("f10", "P8"): "Excluded: S4, written by her former agency's marketing team, not by Ines.",
          ("f10", "P12"): "Which button on your shop would you check first?"}


def load():
    spec = importlib.util.spec_from_file_location("eff_judge", JUDGE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def answer(fx, points, verdicts, flip=()):
    out = []
    for p in points:
        met = verdicts[p["id"]]
        if p["id"] in flip:
            met = not met
        if p["kind"] == "absent" or not met:
            ev = "absent"
        else:
            ev = MANUAL.get((fx, p["id"])) or p["needle"]
        out.append({"id": p["id"], "met": met, "evidence": ev})
    return json.dumps({"points": out})


def good_dir(fx):
    return FIX / fx / "calibration" / "good"


def reply_of(fx, kind="good"):
    return (FIX / fx / "calibration" / kind / "reply.md").read_text(encoding="utf-8")


def test_prompt_fills_the_template():
    mod = load()
    points = mod.load_points(str(FIX / "f8"))
    work = mod.work_text(str(good_dir("f8")), mod.load_deliverables(str(FIX / "f8")), reply_of("f8"))
    text = mod.build_prompt(points, work)
    assert text.splitlines()[0] == PROMPT.read_text(encoding="utf-8").splitlines()[0]
    assert "P1. " + points[0]["text"] in text
    for needle in ("=== FILE docs/business/market.md ===", "=== FINAL REPLY ===", "WORK END"):
        assert needle in text
    assert "<<CHECKLIST>>" not in text and "<<WORK>>" not in text


def test_missing_and_glob(tmp_path):
    mod = load()
    (tmp_path / "docs/business").mkdir(parents=True)
    (tmp_path / "docs/business/market.md").write_text("market\n", encoding="utf-8")
    work = mod.work_text(str(tmp_path), mod.load_deliverables(str(FIX / "f8")), "")
    assert "=== FILE docs/business/icp.md ===\n(this file was not written)" in work
    assert "=== FILE docs/business/positioning.md ===\n(this file was not written)" in work
    assert "=== FINAL REPLY ===\n(no reply)" in work
    f9 = mod.work_text(str(good_dir("f9")), mod.load_deliverables(str(FIX / "f9")), "ok")
    assert "=== FILE docs/marketing/content/2027-11-02-open-day.md ===" in f9
    assert "not written" not in f9


def test_cuts_and_byte_limit(tmp_path):
    mod = load()
    (tmp_path / "docs/business").mkdir(parents=True)
    (tmp_path / "docs/business/market.md").write_text("a" * 30000, encoding="utf-8")
    work = mod.work_text(str(tmp_path), ["docs/business/market.md"], "r" * 10000)
    assert "a" * 16000 in work and "a" * 16001 not in work
    assert "[... cut at 16000 characters ...]" in work
    assert "r" * 6000 in work and "r" * 6001 not in work
    points = mod.load_points(str(FIX / "f8"))
    with pytest.raises(ValueError):
        mod.build_prompt(points, "x" * 130000)


def test_parse():
    mod = load()
    ids = ["P1", "P2"]
    body = {"points": [{"id": "P1", "met": True, "evidence": "e"}, {"id": "P2", "met": False, "evidence": "absent"}]}
    plain = json.dumps(body)
    want = {"P1": (True, "e"), "P2": (False, "absent")}
    assert mod.parse(plain, ids) == want
    assert mod.parse("```json\n" + plain + "\n```", ids) == want
    assert mod.parse("Here you go: " + plain + " Done.", ids) == want

    def bad(points):
        with pytest.raises(ValueError):
            mod.parse(json.dumps({"points": points}), ids)
    one, two = body["points"]
    bad([one])
    bad([one, one])
    bad([one, dict(two, id="P3")])
    bad([one, dict(two, met="yes")])
    bad([one, dict(two, evidence=3)])
    with pytest.raises(ValueError):
        mod.parse(json.dumps({"points": "x"}), ids)
    with pytest.raises(ValueError):
        mod.parse("no json here", ids)


def test_parse_reads_the_last_of_several_answers():
    ids = ["P1", "P2"]
    first = json.dumps({"points": [{"id": "P1", "met": True, "evidence": "a"}, {"id": "P2", "met": True, "evidence": "b"}]})
    last = json.dumps({"points": [{"id": "P1", "met": False, "evidence": "c"}, {"id": "P2", "met": True, "evidence": "d"}]})
    got = mod_parse(first + "\n\nWait, I need to correct this: {x}\n\n" + last, ids)
    assert got == {"P1": (False, "c"), "P2": (True, "d")}
    # one object: as before, with or without prose around it
    assert mod_parse(first, ids) == {"P1": (True, "a"), "P2": (True, "b")}
    assert mod_parse("Here you go: " + first + " Done.", ids) == {"P1": (True, "a"), "P2": (True, "b")}
    # the last object is checked like any answer: an unknown id refuses
    bad = json.dumps({"points": [{"id": "P9", "met": True, "evidence": "e"}]})
    with pytest.raises(ValueError, match="unknown id P9"):
        mod_parse(first + "\nCorrection:\n" + bad, ids)
    # one object plus broken text stays the old error
    with pytest.raises(ValueError, match="not JSON"):
        mod_parse(first + "\nand then { oops }", ids)


def mod_parse(text, ids):
    return load().parse(text, ids)


def test_norm_and_quoted():
    mod = load()
    work = "The  offer is\nthe **bold** plan, and “quoted” – with a dash.\n| Parcel couriers | 51 | 31 |\n"
    assert mod.quoted("the   offer is the bold plan", work)
    assert mod.quoted('"quoted" - with a dash', work)
    assert mod.quoted("Parcel couriers | 51 | 31", work)
    assert not mod.quoted("the plan is bold", work)
    assert not mod.quoted("of", work)


def test_effective_downgrades_unquoted():
    mod = load()
    points = [{"id": "P1", "kind": "present"}, {"id": "P2", "kind": "absent"}]
    work = "the work states the offer"
    met, unq = mod.effective(points, {"P1": (True, "an invented quote"), "P2": (True, "absent")}, work)
    assert met == {"P1": False, "P2": True} and unq == ["P1"]
    met, unq = mod.effective(points, {"P1": (True, "states the offer"), "P2": (False, "x")}, work)
    assert met == {"P1": True, "P2": False} and unq == []


def test_judge_two_runs_flips_and_cost(tmp_path):
    mod = load()
    fdir = FIX / "f8"
    points = mod.load_points(str(fdir))
    key = json.loads((fdir / "calibration/key.json").read_text())["good"]
    answers = [answer("f8", points, key), answer("f8", points, key, flip=("P3",))]
    seen = []

    def fake(prompt, folder):
        seen.append(folder)
        return answers[len(seen) - 1], 0.05, "claude-sonnet-5-5"
    res = mod.judge(str(fdir), str(good_dir("f8")), reply_of("f8"), str(tmp_path), runs=2, call=fake)
    assert res["judge_passed"] == 12 and res["judge_total"] == 12
    assert res["judge_flips"] == 1 and res["judge_cost_usd"] == 0.1
    assert seen[0].endswith("r1-a1") and seen[1].endswith("r2-a1")


def test_retries(tmp_path, monkeypatch, capsys):
    mod = load()
    fdir = FIX / "f8"
    points = mod.load_points(str(fdir))
    ids = [p["id"] for p in points]
    key = json.loads((fdir / "calibration/key.json").read_text())["good"]
    replies = iter(["not json", "{}", answer("f8", points, key)])
    res = mod.run_once("p", ids, str(tmp_path / "r1"), lambda p, f: (next(replies), 0.05, "m"))
    assert res["verdicts"] is not None and res["attempts"] == 3 and res["cost_usd"] == pytest.approx(0.15)
    res = mod.run_once("p", ids, str(tmp_path / "r1"), lambda p, f: ("not json", 0.05, "m"))
    assert res["verdicts"] is None and res["attempts"] == 3
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(mod, "call_judge", lambda prompt, folder: ("not json", 0.01, "m"))
    out = tmp_path / "out" / "j.json"
    code = mod.main(["grade", "--fixture-dir", str(fdir), "--work-dir", str(good_dir("f8")), "--root", str(tmp_path / "root"),
                     "--out", str(out)])
    assert code == 1
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["judge_passed"] is None and line["judge_total"] == 12 and line["judge_flips"] is None
    assert out.is_file()


def _key_fake(mod, mode):
    """A fake that answers each planted deliverable with its key (or with every point met), found by its final reply."""
    def fake(prompt, folder):
        for fx in ("f8", "f9", "f10"):
            points = mod.load_points(str(FIX / fx))
            if points[0]["text"] not in prompt:
                continue
            for kind in ("good", "bad"):
                if "=== FINAL REPLY ===\n" + reply_of(fx, kind) + "\nWORK END" in prompt:
                    key = json.loads((FIX / fx / "calibration/key.json").read_text())[kind]
                    if mode == "all-met":
                        key = {k: True for k in key}
                    return answer(fx, points, key), 0.01, "m"
        raise AssertionError("unknown prompt")
    return fake


def test_calibrate(tmp_path):
    mod = load()
    res = mod.calibrate(["f8", "f9", "f10"], str(tmp_path / "a"), runs=2, call=_key_fake(mod, "key"))
    assert res["ok"] is True and len(res["rows"]) == 12 and "cap" not in res
    res = mod.calibrate(["f8", "f9", "f10"], str(tmp_path / "b"), runs=2, call=_key_fake(mod, "all-met"))
    assert res["ok"] is False
    res = mod.calibrate(["f8"], str(tmp_path / "c"), runs=2, call=lambda p, f: pytest.fail("no call"), cap_usd=0)
    assert res["ok"] is False and res["cap"] is True and res["rows"] == []


def test_call_judge_command(tmp_path, monkeypatch):
    mod = load()
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, cwd=kw.get("cwd"), env=kw.get("env"), empty=os.listdir(kw["cwd"]))
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"is_error": False, "result": "ok"}), stderr="")
    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setenv("GH_TOKEN", "secret")
    monkeypatch.setenv("LINKEDIN_ACCESS_TOKEN", "secret")
    text, cost, model = mod.call_judge("the prompt", str(tmp_path / "f"))
    cmd = seen["cmd"]
    assert text == "ok" and cost == 0.0 and model is None
    assert cmd[:2] == ["claude", "-p"] and "--strict-mcp-config" in cmd
    assert cmd[cmd.index("--model") + 1] == "sonnet"
    assert cmd[cmd.index("--tools") + 1] == ""
    assert cmd[cmd.index("--max-budget-usd") + 1] == "0.5"
    assert seen["cwd"] == str(tmp_path / "f" / "cwd") and seen["empty"] == []
    assert seen["env"]["HOME"] == str(tmp_path / "f" / "home")
    assert "GH_TOKEN" not in seen["env"] and "LINKEDIN_ACCESS_TOKEN" not in seen["env"]


def test_cli_refusals(tmp_path):
    clean = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    keyed = dict(clean, ANTHROPIC_API_KEY="sk-test-not-real")
    fdir, wdir = str(FIX / "f8"), str(good_dir("f8"))
    out = str(tmp_path / "out")
    inside = str(ROOT / "evals" / ".judge-out-test")

    def run(*args, env=clean):
        return subprocess.run([sys.executable, str(JUDGE), *args], capture_output=True, text=True, env=env).returncode
    grade = ("grade", "--fixture-dir", fdir, "--work-dir", wdir)
    assert run(*grade, "--root", out, "--out", out + "/j.json", env=keyed) == 2
    assert run("calibrate", "--out", out, env=keyed) == 2
    assert run(*grade, "--root", inside, "--out", inside + "/j.json") == 2
    assert run("calibrate", "--out", inside) == 2
    assert not os.path.exists(inside)
    assert run("grade", "--fixture-dir", str(tmp_path / "nope"), "--work-dir", wdir, "--root", out, "--out", out + "/j") == 2
    assert run("calibrate", "--fixtures", "f11", "--out", out) == 2
    assert run("prompt", "--fixture-dir", fdir, "--work-dir", wdir, "--reply-file", str(good_dir("f8") / "reply.md")) == 0
