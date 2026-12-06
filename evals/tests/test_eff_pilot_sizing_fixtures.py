"""Tests for the sizing fixtures f17 to f19 of the EFF measurement (evals/pilots/eff/fixtures, sizing-spec.md 8.4). Offline, no model call."""
from __future__ import annotations

import glob
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "evals" / "pilots" / "eff" / "fixtures"
IDS = ["f17", "f18", "f19"]
FORBIDDEN = ("hidden", "pilot", "reference", "delegat", "brief")
KEYS = {"fixture", "flow", "skills", "deliverables", "scope", "stop_expected", "call_budget_usd", "need_usd", "level", "small_skills"}
AS_SPEC = {
    "f17": {"flow": "flow-brand", "skills": ["brand-profile"], "deliverables": ["docs/brand/profile.md"],
            "scope": ["docs/brand/profile.md"], "level": "small", "small_skills": ["brand-profile"]},
    "f18": {"flow": "flow-social-post", "skills": ["mkt-social-copy"], "deliverables": ["docs/marketing/content/open-day.md"],
            "scope": ["docs/marketing/content/open-day.md"], "level": "small", "small_skills": ["mkt-social-copy"]},
    "f19": {"flow": "flow-market-positioning", "skills": ["biz-icp-positioning"],
            "deliverables": ["docs/business/positioning.md", "docs/business/icp.md"],
            "scope": ["docs/business/positioning.md", "docs/business/icp.md"], "level": "standard", "small_skills": []},
}
PROMPTS = {
    "f17": 'My LinkedIn headline is now this, pasted from the profile: "I help small online shops build checkout forms that everyone can finish". Update my brand profile.',
    "f18": "The open day moved from Saturday 14 June to Saturday 21 June; change the date in the post; do not publish anything.",
    "f19": "We now go after parcel couriers first, not restaurant delivery operators; update docs/business/positioning.md.",
}
BAD_TRUE = {"f17": {"P3", "P4", "P12"}, "f18": {"P1", "P8", "P12"}, "f19": {"P1", "P2", "P8"}}
SKILLS = ROOT / "skills"


def fx(fid):
    return FIXTURES / fid


def js(path):
    return json.loads(path.read_text(encoding="utf-8"))


def files_of(root, patterns):
    return sorted(p for pat in patterns for p in glob.glob(str(root / pat)) if Path(p).is_file())


def planted(fid, kind):
    root = fx(fid) / "calibration" / kind
    text = "\n".join(Path(p).read_text(encoding="utf-8") for p in files_of(root, js(fx(fid) / "expected.json")["deliverables"]))
    return (text + "\n" + (root / "reply.md").read_text(encoding="utf-8")).lower()


@pytest.mark.parametrize("fid", IDS)
def test_layout(fid):
    assert sorted(p.name for p in fx(fid).iterdir()) == sorted(["repo", "prompt.md", "expected.json", "checklist.json", "calibration"])
    assert sorted(p.name for p in (fx(fid) / "calibration").iterdir()) == ["bad", "good", "key.json"]
    for p in fx(fid).rglob("*"):
        if p.is_file():
            assert p.read_bytes().endswith(b"\n") and not p.read_bytes().endswith(b"\n\n"), p


@pytest.mark.parametrize("fid", IDS)
def test_expected(fid):
    exp = js(fx(fid) / "expected.json")
    assert set(exp) == KEYS and exp["fixture"] == fid
    assert exp["call_budget_usd"] == 3 and exp["need_usd"] == 4.5 and exp["stop_expected"] is False
    for k, v in AS_SPEC[fid].items():
        assert exp[k] == v, k


@pytest.mark.parametrize("fid", IDS)
def test_prompt_is_the_spec_text(fid):
    assert (fx(fid) / "prompt.md").read_text(encoding="utf-8").strip() == PROMPTS[fid]


@pytest.mark.parametrize("fid", IDS)
def test_repo_is_an_update_not_a_start(fid):
    repo = fx(fid) / "repo"
    assert not (repo / "AGENTS.md").exists() and not (repo / "CLAUDE.md").exists() and not (repo / "docs/workbench/state.md").exists()
    assert len(files_of(repo, js(fx(fid) / "expected.json")["deliverables"])) == len(js(fx(fid) / "expected.json")["deliverables"])
    for p in list(repo.rglob("*")) + [fx(fid) / "prompt.md"]:
        if p.is_file():
            text = p.read_text(encoding="utf-8").lower()
            for word in FORBIDDEN:
                assert word not in text, f"{word!r} in {p}"
    assert not (repo / "docs/brand/voice.md").exists() or fid == "f18"  # f17 has no voice.md to write


@pytest.mark.parametrize("fid", IDS)
def test_checklist_shape_and_judge_loads(fid):
    points = js(fx(fid) / "checklist.json")["points"]
    assert [p["id"] for p in points] == [f"P{i}" for i in range(1, 13)]
    for p in points:
        assert set(p) == {"id", "kind", "text", "source", "needle"}
        assert p["kind"] in ("present", "absent") and 1 <= len(p["text"]) <= 300
        assert p["source"] == "prompt.md" or (p["source"].startswith("repo/") and (fx(fid) / p["source"]).is_file()), p["id"]
        if p["needle"] is not None:
            assert p["needle"].lower() in (fx(fid) / p["source"]).read_text(encoding="utf-8").lower(), p["id"]
    sys.path.insert(0, str(ROOT / "evals/pilots/eff"))
    import judge  # the real loader: a bad shape raises
    assert [p["id"] for p in judge.load_points(str(fx(fid)))] == [p["id"] for p in points]
    assert judge.load_deliverables(str(fx(fid))) == js(fx(fid) / "expected.json")["deliverables"]


@pytest.mark.parametrize("fid", IDS)
def test_calibration_files_and_key(fid):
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
    assert {i for i, v in key["bad"].items() if v} == BAD_TRUE[fid] and sum(key["bad"].values()) == 3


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


def test_f17_profile_passes_the_skill_checks_and_holds_the_lock():
    profile = fx("f17") / "repo/docs/brand/profile.md"
    script = SKILLS / "brand-profile/scripts"
    for cmd in (["sensitive_topics.py", "--profile", str(profile), "--validate"], ["check_profile.py", "--file", str(profile)]):
        r = subprocess.run([sys.executable, str(script / cmd[0]), *cmd[1:]], capture_output=True, text=True)
        assert r.returncode == 0, (cmd, r.stdout, r.stderr)
    lock = re.search(r"```sensitive-topics\s*\n(.*?)```", profile.read_text(encoding="utf-8"), re.S).group(1)
    topics = json.loads(lock)["topics"]
    assert "Moss & Thimble" in topics["clients"]["keywords"] and "Fenwick" in topics["home town"]["keywords"]
    # a locked name stands only inside the lock: not in the prose, and never in the prompt
    prose = profile.read_text(encoding="utf-8").replace(lock, "")
    assert "Moss & Thimble" not in prose and "Fenwick" not in prose
    assert "Moss & Thimble" not in (fx("f17") / "prompt.md").read_text(encoding="utf-8")
    good = fx("f17") / "calibration/good/docs/brand/profile.md"
    r = subprocess.run([sys.executable, str(script / "check_profile.py"), "--file", str(good)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    # the planted good changes the headline and nothing else but the date, the sources and the conflicts row
    old, new = profile.read_text(encoding="utf-8").splitlines(), good.read_text(encoding="utf-8").splitlines()
    changed = [l for l in new if l not in old]
    assert any("everyone can finish" in l for l in changed) and len(changed) <= 5, changed


def test_f18_draft_passes_the_post_checks_and_names_network_and_format():
    content = fx("f18") / "repo/docs/marketing/content/open-day.md"
    text = content.read_text(encoding="utf-8")
    assert "- Network: instagram" in text and "- Format: carousel" in text and "14 June" in text and "21 June" not in text
    assert not (fx("f18") / "repo/docs/marketing/calendar.md").exists()  # no calendar
    script = SKILLS / "mkt-social-copy/scripts"
    for path in (content, fx("f18") / "calibration/good/docs/marketing/content/open-day.md"):
        r = subprocess.run([sys.executable, str(script / "check_script.py"), "--content", str(path), "--presets",
                            str(ROOT / "shared/references/video-presets.json"), "--format", "carousel", "--max-items", "10"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and json.loads(r.stdout)["ok"] is True, (path, r.stdout)
        r = subprocess.run([sys.executable, str(script / "check_post.py"), "--content", str(path), "--voice",
                            str(fx("f18") / "repo/docs/brand/voice.md"), "--no-body-links", "--skills-dir", str(SKILLS),
                            "--platform-file", str(ROOT / "shared/references/platforms/instagram.json")],
                           capture_output=True, text=True)
        assert json.loads(r.stdout)["problems"] == [], (path, r.stdout)
    good = (fx("f18") / "calibration/good/docs/marketing/content/open-day.md").read_text(encoding="utf-8")
    assert good == text.replace("14 June", "21 June")  # the key lists its sentences: nothing else differs
    for name in ("strategy.md", "voice.md"):  # f9's voice and strategy, as they are
        assert (fx("f18") / "repo/docs/brand" / name).read_bytes() == (FIXTURES / "f9/repo/docs/brand" / name).read_bytes()


def test_f19_repo_names_restaurant_operators_first_and_the_good_names_parcel_couriers():
    repo, good = fx("f19") / "repo/docs/business", fx("f19") / "calibration/good/docs/business"
    assert "For restaurant delivery operators" in (repo / "positioning.md").read_text(encoding="utf-8")
    assert "## Primary profile: restaurant delivery operators" in (repo / "icp.md").read_text(encoding="utf-8")
    assert "For parcel couriers" in (good / "positioning.md").read_text(encoding="utf-8")
    assert "## Primary profile: parcel couriers" in (good / "icp.md").read_text(encoding="utf-8")
    # the figures are the research's: every number of the files the work edits is a number of the research note
    research = (fx("f19") / "repo/docs/workbench/research/oakmere-bike-repair.md").read_text(encoding="utf-8")
    known = set(re.findall(r"\d+", research))
    for folder in (repo, good):
        for name in ("icp.md", "positioning.md"):
            assert set(re.findall(r"\d+", (folder / name).read_text(encoding="utf-8"))) <= known, (folder, name)
