"""The reviewer reads perspectives.md at a path the caller gives (EFF stage 2, item 3)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _working_rules():
    text = _read("agents/reviewer.md")
    section = text.split("## Working rules", 1)[1]
    return section.split("\n## ", 1)[0]


def test_reviewer_rule_1_reads_references_not_skill():
    rules = _working_rules()
    rule1 = re.search(r"^1\. (.*)$", rules, re.M).group(1)
    assert not rule1.startswith("Load `eng-code-review`")
    assert "references/perspectives.md" in rule1
    assert "references/bug-fix-checklist.md" in rule1
    assert "path the delegation message gives" in rule1


def test_reviewer_context_package_lists_perspectives_path():
    assert "the path of `perspectives.md`" in _working_rules()


def test_code_review_step_5_gives_perspectives_path():
    text = _read("skills/eng-code-review/SKILL.md")
    step5 = [l for l in text.splitlines() if l.startswith("- [ ] Step 5:")][0]
    assert "mktemp -d" in step5
    assert "references/perspectives.md" in step5.split("mktemp -d", 1)[1]


def test_orchestrator_rule_6_gives_absolute_path():
    text = _read("skills/core-orchestrator/references/levels-large.md")
    rule6 = [l for l in text.splitlines() if l.startswith("6. ")][0]
    assert "skills/eng-code-review/references/perspectives.md" in rule6
    assert "Workbench root:" in rule6
