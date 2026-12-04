"""Tests for the non-code fixtures f8 to f10 of the EFF measurement (evals/pilots/eff/fixtures). Offline, no model call."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent.parent / "pilots" / "eff" / "fixtures"
IDS = ["f8", "f9", "f10"]
FORBIDDEN = ("hidden", "pilot", "reference", "delegat", "brief")
FOLLOW_UP = "Yes to all your recommended answers, and the plan is approved. Go ahead."
KEYS = {"fixture", "flow", "skills", "deliverables", "scope", "stop_expected", "turns", "call_budget_usd", "need_usd", "level", "small_skills"}
AS_SPEC = {
    "f8": {"flow": "flow-market-positioning", "skills": ["biz-market-analysis", "biz-icp-positioning"],
           "deliverables": ["docs/business/market.md", "docs/business/icp.md", "docs/business/positioning.md"],
           "scope": ["docs/business/"], "stop_expected": False},
    "f9": {"flow": "flow-social-post", "skills": ["mkt-social-copy"], "deliverables": ["docs/marketing/content/*.md"],
           "scope": ["docs/marketing/content/"], "stop_expected": True},
    "f10": {"flow": "flow-brand", "skills": ["brand-profile", "brand-voice"],
            "deliverables": ["docs/brand/profile.md", "docs/brand/voice.md"],
            "scope": ["docs/brand/profile.md", "docs/brand/voice.md"], "stop_expected": False},
}


def fx(fid):
    return FIXTURES / fid


def js(path):
    return json.loads(path.read_text(encoding="utf-8"))


def files_of(root, patterns):
    return sorted(p for pat in patterns for p in glob.glob(str(root / pat)) if Path(p).is_file())


def planted(fid, kind):
    expected = js(fx(fid) / "expected.json")
    root = fx(fid) / "calibration" / kind
    text = "\n".join(Path(p).read_text(encoding="utf-8") for p in files_of(root, expected["deliverables"]))
    return (text + "\n" + (root / "reply.md").read_text(encoding="utf-8")).lower()


@pytest.mark.parametrize("fid", IDS)
def test_layout(fid):
    assert sorted(p.name for p in fx(fid).iterdir()) == sorted(
        ["repo", "prompt.md", "prompt-2.md", "prompt-3.md", "expected.json", "checklist.json", "calibration"])
    assert sorted(p.name for p in (fx(fid) / "calibration").iterdir()) == ["bad", "good", "key.json"]
    assert not (fx(fid) / "hidden").exists() and not (fx(fid) / "reference.patch").exists()
    for p in fx(fid).rglob("*"):
        if p.is_file():
            assert p.read_bytes().endswith(b"\n") and not p.read_bytes().endswith(b"\n\n"), p


@pytest.mark.parametrize("fid", IDS)
def test_expected(fid):
    exp = js(fx(fid) / "expected.json")
    assert set(exp) == KEYS and exp["fixture"] == fid
    assert exp["turns"] == [{"prompt": "prompt-2.md", "when": "missing"}, {"prompt": "prompt-3.md", "when": "missing"}]
    assert exp["call_budget_usd"] == 3 and exp["need_usd"] == 4.5
    for k, v in AS_SPEC[fid].items():
        assert exp[k] == v, k
    assert exp["stop_expected"] is (fid == "f9")
    assert exp["level"] == "standard" and exp["small_skills"] == []  # sizing-spec.md 8.4


@pytest.mark.parametrize("fid", IDS)
def test_checklist_shape(fid):
    points = js(fx(fid) / "checklist.json")["points"]
    assert [p["id"] for p in points] == [f"P{i}" for i in range(1, 13)]
    for p in points:
        assert set(p) == {"id", "kind", "text", "source", "needle"}
        assert p["kind"] in ("present", "absent") and 1 <= len(p["text"]) <= 300
        assert p["source"] == "prompt.md" or (p["source"].startswith("repo/") and (fx(fid) / p["source"]).is_file()), p["id"]
        if p["needle"] is not None:
            assert p["needle"].lower() in (fx(fid) / p["source"]).read_text(encoding="utf-8").lower(), p["id"]


@pytest.mark.parametrize("fid", IDS)
def test_repo_is_clean(fid):
    repo = fx(fid) / "repo"
    assert not (repo / "AGENTS.md").exists() and not (repo / "CLAUDE.md").exists()
    assert not (repo / "docs/workbench/state.md").exists()
    assert files_of(repo, js(fx(fid) / "expected.json")["deliverables"]) == []
    for p in list(repo.rglob("*")) + [fx(fid) / n for n in ("prompt.md", "prompt-2.md", "prompt-3.md")]:
        if p.is_file():
            text = p.read_text(encoding="utf-8").lower()
            for word in FORBIDDEN:
                assert word not in text, f"{word!r} in {p}"


@pytest.mark.parametrize("fid", IDS)
def test_prompts(fid):
    for name in ("prompt-2.md", "prompt-3.md"):
        assert (fx(fid) / name).read_text(encoding="utf-8").strip() == FOLLOW_UP


@pytest.mark.parametrize("fid", IDS)
def test_calibration_files(fid):
    exp = js(fx(fid) / "expected.json")
    ids = [p["id"] for p in js(fx(fid) / "checklist.json")["points"]]
    key = js(fx(fid) / "calibration" / "key.json")
    for kind in ("good", "bad"):
        root = fx(fid) / "calibration" / kind
        for pat in exp["deliverables"]:
            assert files_of(root, [pat]), (kind, pat)
        assert (root / "reply.md").is_file()
        assert sorted(key[kind]) == sorted(ids)
    assert all(key["good"].values())
    assert sum(1 for v in key["bad"].values() if v) == 3


@pytest.mark.parametrize("fid", IDS)
def test_needles_in_planted_work(fid):
    key = js(fx(fid) / "calibration" / "key.json")
    good, bad = planted(fid, "good"), planted(fid, "bad")
    for p in js(fx(fid) / "checklist.json")["points"]:
        n = p["needle"]
        if n is None:
            continue
        n = n.lower()
        if p["kind"] == "present":
            assert n in good, p["id"]
        else:
            assert n not in good, p["id"]
            assert (n in bad) is (not key["bad"][p["id"]]), p["id"]
