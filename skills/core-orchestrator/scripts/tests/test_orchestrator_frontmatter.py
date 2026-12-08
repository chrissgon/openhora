"""Tests for skills/core-orchestrator/scripts/frontmatter.py (the skills a path belongs to, the step skills, the pack).
Offline.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests
"""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
REPO_ROOT = HERE.parents[3]
SKILLS = REPO_ROOT / "skills"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import frontmatter  # noqa: E402
import select_skills  # noqa: E402
import skill_catalog  # noqa: E402
import validate  # noqa: E402


def test_read_equals_validate_on_every_skill():
    assert sorted(p.name for p in SKILLS.iterdir() if (p / "SKILL.md").is_file())
    for path in sorted(SKILLS.glob("*/SKILL.md")):
        text, _ = validate.split_frontmatter(str(path))
        expected = validate.load_yaml(text)
        got = frontmatter.read(path)
        assert got == expected, path
        meta, listed = expected["metadata"], frontmatter.skills(SKILLS)[path.parent.name]
        assert listed["area"] == meta.get("area") and listed["kind"] == meta.get("kind")
        for key in ("outputs", "updates", "side_effects"):
            assert listed[key] == (meta.get(key) or []), (path, key)
        assert listed["description"] == " ".join(str(expected["description"]).split())


def test_covers_the_rows_of_f36():
    covers = frontmatter.covers
    assert covers("docs/brand/profile.md", "docs/brand/profile.md")
    assert not covers("docs/brand/profile.md", "docs/brand/voice.md")
    assert covers("docs/engineering/adr/<NNNN>-<title>.md", "docs/engineering/adr/0001-x.md")
    assert not covers("docs/engineering/adr/<NNNN>-<title>.md", "docs/engineering/adr/sub/0001-x.md")
    assert covers("docs/marketing/content/<post>.md", "docs/marketing/content/open-day.md")
    assert covers("docs/marketing/", "docs/marketing/calendar.md")
    skills = frontmatter.skills(SKILLS)

    def owners(path):
        return sorted(n for n, v in skills.items() if any(covers(i, path) for i in v["outputs"] + v["updates"]))

    assert owners("docs/brand/profile.md") == ["brand-profile"]
    assert owners("docs/brand/voice.md") == ["brand-voice"]
    assert owners("docs/marketing/content/open-day.md") == ["mkt-social-copy", "mkt-vote-round"]
    assert owners("docs/business/market.md") == ["biz-market-analysis"]
    assert owners("docs/product/backlog.md") == ["eng-implement", "product-backlog"]
    assert owners("README.md") == []
    assert len([n for n in owners("docs/workbench/state.md") if n != "core-orchestrator"]) == 35


def test_first_sentence_and_list_line_match_the_catalog():
    for name, v in frontmatter.skills(SKILLS).items():
        assert frontmatter.first_sentence(v["description"]) == skill_catalog.first_sentence(v["description"]), name
    d = ("Use this skill first, before reading the code, whenever someone asks to implement a change. It writes the "
         "smallest one.")
    assert frontmatter.list_line("x", "engineering", d) == "- x (engineering): Whenever someone asks to implement a change."
    assert frontmatter.list_line("y", "brand", "Writes a profile. It asks.") == "- y (brand): Writes a profile."


def test_short_list_total_is_the_measured_one():
    skills = frontmatter.skills(SKILLS)
    names, pack = frontmatter.in_pack(SKILLS)
    step = [n for n, v in skills.items() if n != "core-orchestrator" and v["kind"] == "capability"
            and not v["side_effects"] and n in names]
    assert pack == "default" and len(step) == 42
    assert sum(len(frontmatter.list_line(n, skills[n]["area"], skills[n]["description"])) + 1 for n in step) == 8739


def test_in_pack_default_and_all(monkeypatch):
    monkeypatch.delenv("WORKBENCH_PACK", raising=False)
    names, pack = frontmatter.in_pack(SKILLS)
    assert pack == "default" and names == set(select_skills.resolve(pack="default"))
    monkeypatch.setenv("WORKBENCH_PACK", "all")
    names, pack = frontmatter.in_pack(SKILLS)
    assert pack == "all" and "asst-answer" in names


def test_in_pack_outside_a_checkout(tmp_path):
    (tmp_path / "skills").mkdir()
    assert frontmatter.in_pack(tmp_path / "skills") == (None, "")


def test_the_copies_of_validate_and_select_skills_agree():
    text = "a: 1\nb: [x, y]\nc: >\n  one\n  two\nd:\n  - p\n  - q\ne:\n  f: g\n"
    assert frontmatter.parse_yaml_subset(text) == validate.parse_yaml_subset(text)
    assert frontmatter.split_frontmatter("---\na: 1\n---\nbody\n") == ("a: 1", "\nbody\n")
    assert frontmatter.split_frontmatter("no front\n") == (None, "no front\n")


def test_covers_a_folder_item_with_a_placeholder():
    covers = frontmatter.covers
    assert covers("docs/design/handoff/<screen>/export/", "docs/design/handoff/login/export/a.png")
    assert covers("docs/design/results/<artifact>/", "docs/design/results/hero/v1/a.png")
    assert not covers("docs/design/handoff/<screen>/export/", "docs/design/handoff/login/other/a.png")
    assert covers("docs/design/", "docs/design/x/y.md") and not covers("docs/design/", "docs/other.md")
