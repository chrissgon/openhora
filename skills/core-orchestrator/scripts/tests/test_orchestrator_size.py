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
    # 2026-12-20 (EFF stage 2, item 2): step 4 says how to find out that a skill is installed and how to load one
    # the session does not list (3301 words).
    # 2026-12-21 (review of #1245): a flow route skips the script, a flow's step skills are loaded one by one
    # (3326 words).
    assert len(text.split()) <= 3326


def test_the_router_description_stays_under_its_character_ceiling():
    text, _ = validate.split_frontmatter(str(SKILL))
    description = validate.load_yaml(text)["description"]
    assert len(description) <= 1024
