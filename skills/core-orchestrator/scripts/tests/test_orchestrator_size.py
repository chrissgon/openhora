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
    assert len(text.split()) <= 3170


def test_the_router_description_stays_under_its_character_ceiling():
    text, _ = validate.split_frontmatter(str(SKILL))
    description = validate.load_yaml(text)["description"]
    assert len(description) <= 1024
