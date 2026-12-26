"""Size of skills/core-orchestrator/SKILL.md: the router is loaded on every standard and large run, so its text and
its description have a ceiling. Offline.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests/test_orchestrator_size.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
SKILL = REPO_ROOT / "skills" / "core-orchestrator" / "SKILL.md"
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import validate  # noqa: E402


def test_the_router_text_stays_under_its_word_ceiling():
    text = SKILL.read_text(encoding="utf-8")
    # 3170 until 2026-12-09; the battery fixes (6.1.0: load first, the plan on every route, the ticket row) took it
    # to 3254 words, and the maintainer allows a skill to grow minimally for its best score. 6.6.0 (2026-12-16): the
    # description says how to find gate.py, since a file-pattern search skips the hidden skills folder (3268 words).
    # 6.7.0 (2026-12-17): step 9 lets Stop rule 2 alone reach the card of a code route, so a large change still
    # shows its plan (3279 words).
    # 6.8.0 (2026-12-26): the shape table became three lines, and the plan check, step 9's Plan: clause and the
    # Plan: line's checks moved to the references read in their case; step 2 carries the rule of one deliverable and several steps,
    # which a code request reads nowhere else (3131 words).
    assert len(text.split()) <= 3131


def test_the_router_description_stays_under_its_character_ceiling():
    text, _ = validate.split_frontmatter(str(SKILL))
    description = validate.load_yaml(text)["description"]
    assert len(description) <= 1024
