"""Tests for skills/brand-profile/scripts/check_profile.py. Offline; every name and number below is fictional.

Run: uv run --with pytest pytest skills/brand-profile/scripts/tests
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def run(rel: str, *args: str, cwd: Path | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / rel), *args], capture_output=True, text=True,
                          cwd=cwd, input=stdin, timeout=60)


CHECK_PROFILE = "skills/brand-profile/scripts/check_profile.py"


PROFILE_OK = "\n".join([
    "# Brand profile: Dana", "", "## Who they are", "- Staff engineer since 2019 [1]", "",
    "## Never expose", "- Employer [2]", "", "## Voice", "- Samples written by them:", "  > hello network [3]", "",
    "## Sources", "[1] Export, provided 2026-09-29.", "[2] User in chat, 2026-09-29.",
    "[3] Post, 2022-11-04, https://www.linkedin.com/feed/update/urn:li:activity:6994304183386443776/",
])


def test_check_profile_passes_a_clean_profile_and_ignores_ids_in_links(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(PROFILE_OK, encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc))
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_profile_reports_contact_data_refs_and_unmarked_samples(tmp_path):
    doc = tmp_path / "profile.md"
    bad = PROFILE_OK.replace("- Employer [2]", "- nothing listed").replace("- Employer", "") \
        .replace("- Samples written by them:", "- Samples:").replace("since 2019 [1]", "since 2019 [1][4], call +44 20 7946 0000")
    bad = bad.replace("## Never expose\n- nothing listed", "## Never expose\n")
    bad = bad.replace("[3] Post, 2022-11-04,", "[3] Post, undated,")
    doc.write_text(bad, encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc))
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["contact_data"] == ["line 4"]
    assert out["undefined"] == ["4"] and out["unused"] == ["2"]
    assert out["never_empty"] is True and out["samples_unmarked"] is True
    assert out["no_date"] == ["3"]  # digits inside the URL's activity id are not a date


LOCK_BLOCK = "\n".join([
    "### Sensitive-topics lock", "```sensitive-topics",
    '{"action": "never_reply_escalate_to_user", "topics": {"clients": {"keywords": ["Marlowe Freight"]}, '
    '"health": {"keywords": ["health"]}, "family": {"keywords": ["Family Trust", "family"], "exclude": ["family trust deed"]}}}',
    "```",
])


def with_lock(prose: str) -> str:
    return PROFILE_OK.replace("## Voice", prose + "\n" + LOCK_BLOCK + "\n\n## Voice")


def test_check_profile_reports_a_name_keyword_in_the_prose_without_printing_it(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(with_lock("- Proof: the dispatch tool built at Marlowe Freight [1]"), encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc))
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["exposed"] == [{"line": 9, "topic": "clients"}] and out["ok"] is False
    assert "Marlowe" not in r.stdout + r.stderr


def test_check_profile_ignores_a_name_inside_the_lock_and_a_word_keyword(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(with_lock("- Never: client names, health [2]"), encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc))
    assert r.returncode == 0, r.stdout
    assert json.loads(r.stdout)["exposed"] == []


def test_check_profile_applies_the_exclude_phrases_of_the_topic(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(with_lock("- Notes: see the family trust deed [1]"), encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc))
    assert json.loads(r.stdout)["exposed"] == []


def test_check_profile_names_in_flags_another_file_and_skips_the_profiles_own_lock(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(with_lock("- Never: client names [2]"), encoding="utf-8")
    voice = tmp_path / "voice.md"
    voice.write_text("# Voice\n\nWe shipped it with Marlowe Freight.\n", encoding="utf-8")
    r = run(CHECK_PROFILE, "--file", str(doc), "--names-in", str(voice))
    assert r.returncode == 1
    assert json.loads(r.stdout) == {"exposed": [{"line": 3, "topic": "clients"}], "ok": False}
    assert "Marlowe" not in r.stdout
    own = run(CHECK_PROFILE, "--file", str(doc), "--names-in", str(doc))
    assert own.returncode == 0 and json.loads(own.stdout) == {"exposed": [], "ok": True}


def test_check_profile_names_in_exit_2_on_a_missing_file_and_no_lock_gives_nothing(tmp_path):
    doc = tmp_path / "profile.md"
    doc.write_text(PROFILE_OK, encoding="utf-8")
    assert run(CHECK_PROFILE, "--file", str(doc), "--names-in", str(tmp_path / "none.md")).returncode == 2
    r = run(CHECK_PROFILE, "--file", str(doc), "--names-in", str(doc))
    assert r.returncode == 0 and json.loads(r.stdout)["exposed"] == []
