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


def test_referenced_files_exist_and_severity_table_present():
    refs = ROOT / "skills/eng-code-review/references"
    assert (refs / "bug-fix-checklist.md").is_file()
    perspectives = (refs / "perspectives.md").read_text(encoding="utf-8")
    assert "## Severity" in perspectives
    assert "| Severity | Give it when |" in perspectives
    assert "Severity table at the end of `perspectives.md`" in _working_rules()


def test_rule_1_unreadable_path_fallback():
    rule1 = re.search(r"^1\. (.*)$", _working_rules(), re.M).group(1)
    assert "gives no path, or the path cannot be read" in rule1
    assert "load `eng-code-review` instead" in rule1


def test_rule_6_no_root_case():
    text = _read("skills/core-orchestrator/references/levels-large.md")
    rule6 = [l for l in text.splitlines() if l.startswith("6. ")][0]
    assert "when neither is known, give no path" in rule6
    assert "never write the `<workbench root>` placeholder" in rule6
