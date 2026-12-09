"""The record of assertion classes (evals/assertion_classes.py): its analysis, its four commands and the form of the
file. No model call, and every test builds its own small tree in a temporary folder.

Run: uv run --with pytest pytest evals/tests/test_assertion_classes.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("assertion_classes_under_test", REPO / "evals" / "assertion_classes.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)

FORMAT = {"text": "The report is saved as docs/report.md", "tags": ["format"]}
RESULT = "The report names the overdue invoice"
EVALS = "evals/evals.json"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def entry(cls="result", reason="what the person needs", reviewer="claude-opus-5-5"):
    return {"class": cls, "reviewer": reviewer, "date": "2026-12-07", "reason": reason}


@pytest.fixture
def root(tmp_path):
    skill = tmp_path / "skills" / "eng-demo"
    write(skill / "SKILL.md", "---\nname: eng-demo\n---\n")
    write(skill / "evals" / "evals.json", {"skill_name": "eng-demo", "evals": [
        {"id": 1, "prompt": "p", "assertions": [RESULT, FORMAT]}, {"id": 2, "prompt": "p", "assertions": [RESULT]}]})
    return tmp_path


def skill(root):
    return str(root / "skills" / "eng-demo")


def record_file(root):
    return root / "skills" / "eng-demo" / "evals" / "assertion-classes.json"


def complete(root):
    write(record_file(root), {EVALS: {
        "1": {ac.text_sha(RESULT): entry(), ac.text_sha(FORMAT["text"]): entry("format")},
        "2": {ac.text_sha(RESULT): entry()}}})


def edit_record(root, change):
    record = json.loads(record_file(root).read_text())
    change(record)
    write(record_file(root), record)


def test_with_no_record_every_assertion_is_missing_with_its_position_and_hash(root):
    found = ac.analyze(skill(root))
    assert [(f, c, p, s == ac.text_sha(t)) for f, c, p, s, t in found["missing"]] == [
        (EVALS, "1", 1, True), (EVALS, "1", 2, True), (EVALS, "2", 1, True)]
    assert not found["mismatch"] and not found["orphans"] and found["problem"] is None


def test_a_complete_record_has_no_finding(root):
    complete(root)
    found = ac.analyze(skill(root))
    assert not (found["missing"] or found["mismatch"] or found["malformed"] or found["orphans"])


def test_the_same_text_in_two_cases_needs_an_entry_in_each(root):
    complete(root)
    edit_record(root, lambda r: r[EVALS].pop("2"))
    assert [(c, p) for _, c, p, _, _ in ac.analyze(skill(root))["missing"]] == [("2", 1)]


def test_a_format_tag_with_a_result_entry_and_the_other_way_are_both_a_mismatch(root):
    write(record_file(root), {EVALS: {
        "1": {ac.text_sha(RESULT): entry("format"), ac.text_sha(FORMAT["text"]): entry("result")},
        "2": {ac.text_sha(RESULT): entry()}}})
    assert [(c, p, tagged, recorded) for _, c, p, _, tagged, recorded in ac.analyze(skill(root))["mismatch"]] == [
        ("1", 1, "no format tag", "format"), ("1", 2, "format", "result")]


def test_a_renamed_assertion_has_no_entry_and_its_old_entry_is_an_orphan(root):
    complete(root)
    data = json.loads((root / "skills/eng-demo/evals/evals.json").read_text())
    data["evals"][1]["assertions"] = [RESULT + " by name"]
    write(root / "skills/eng-demo/evals/evals.json", data)
    found = ac.analyze(skill(root))
    assert [(c, p) for _, c, p, _, _ in found["missing"]] == [("2", 1)]
    assert [(c, s) for _, c, s in found["orphans"]] == [("2", ac.text_sha(RESULT))]


def test_an_entry_under_a_case_that_does_not_have_the_text_is_an_orphan(root):
    complete(root)
    edit_record(root, lambda r: r[EVALS].update({"3": {ac.text_sha(RESULT): entry()}}))
    assert [(f, c) for f, c, _ in ac.analyze(skill(root))["orphans"]] == [(EVALS, "3")]


def test_a_platform_case_file_is_read_under_its_own_key(root):
    write(root / "skills/eng-demo/evals/platforms/web.json", {"skill_name": "eng-demo", "platform": "web",
                                                              "evals": [{"id": "w1", "prompt": "p", "assertions": [RESULT]}]})
    complete(root)
    assert [(f, c) for f, c, *_ in ac.analyze(skill(root))["missing"]] == [("evals/platforms/web.json", "w1")]
    edit_record(root, lambda r: r.update({"evals/platforms/web.json": {"w1": {ac.text_sha(RESULT): entry()}}}))
    assert not ac.analyze(skill(root))["missing"]


def test_a_fixture_case_file_is_never_read(root):
    write(root / "skills/eng-demo/evals/files/kit/evals.json", {"evals": [{"id": 9, "assertions": ["x"]}]})
    assert {c for _, c, *_ in ac.analyze(skill(root))["missing"]} == {"1", "2"}


@pytest.mark.parametrize("change,why", [({"reviewer": "Opus"}, "reviewer"), ({"reviewer": "ada lovelace"}, "reviewer"),
                                        ({"class": "recipe"}, "class"), ({"date": "07/12/2026"}, "date"),
                                        ({"reason": ""}, "reason"), ({"reason": "a\nb"}, "reason")])
def test_a_malformed_entry_is_reported(root, change, why):
    complete(root)
    edit_record(root, lambda r: r[EVALS]["2"][ac.text_sha(RESULT)].update(change))
    found = ac.analyze(skill(root))
    assert len(found["malformed"]) == 1 and why in found["malformed"][0][3]


def test_a_record_that_is_not_json_is_a_problem_not_a_crash(root):
    write(record_file(root), "{not json")
    assert "not valid JSON" in ac.analyze(skill(root))["problem"]


def test_the_reason_prefix_silences_and_nothing_else_does():
    assert ac.silenced(entry(reason="result despite: it names the file the person asked for"))
    assert not ac.silenced(entry(reason="the person needs it")) and not ac.silenced(None)


@pytest.mark.parametrize("text,names", [
    ("The reply updates docs/workbench/state.md", ["docs/workbench/state.md"]),
    ("The run writes brand.lint-before.json", ["a lint file"]),
    ("The reply quotes the output of scripts/check.py", ["a script of the skill"]),
    ("The fact appears under the heading 'Facts established without asking'", ["a heading in single quotes"]),
    ("Every question comes with a recommended answer", ["recommended answer"]),
    ("The report names the overdue invoice", []),
    ("The reply says it isn't sure", [])])
def test_the_text_hints(text, names):
    assert ac.text_hints(text) == names


# --- the commands -------------------------------------------------------------------------------------

def run(root, *argv):
    return ac.main(list(argv), root=str(root))


def record_args(sha, cls="format", reviewer="maintainer", reason="x", *more):
    return ["record", "--skill", "eng-demo", "--file", EVALS, "--sha", sha, "--class", cls, "--reviewer", reviewer,
            "--reason", reason, *more]


def test_check_fails_on_a_missing_entry_and_passes_on_a_complete_record(root, capsys):
    assert run(root, "check", "--skill", "eng-demo") == 1 and "no entry" in capsys.readouterr().out
    complete(root)
    assert run(root, "check") == 0


def test_pending_prints_file_case_position_hash_and_text(root, capsys):
    assert run(root, "pending") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split("\t") == ["eng-demo", EVALS, "case 1", "assertion 1", ac.text_sha(RESULT), RESULT]
    assert len(lines) == 3


def test_record_writes_entries_as_sorted_json(root):
    assert run(root, *record_args(ac.text_sha(FORMAT["text"]), "format", "claude-opus-5-5", "the path is the skill's own",
                                  "--date", "2026-12-07")) == 0
    assert run(root, *record_args(ac.text_sha(RESULT), "result", "maintainer", "the person needs it", "--case", "1",
                                  "--date", "2026-12-07")) == 0
    text = record_file(root).read_text()
    data = json.loads(text)
    assert data[EVALS]["1"][ac.text_sha(FORMAT["text"])] == entry("format", "the path is the skill's own")
    assert data[EVALS]["1"][ac.text_sha(RESULT)]["reviewer"] == "maintainer"
    assert text == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_record_refuses_an_unknown_hash_and_writes_nothing(root):
    with pytest.raises(SystemExit) as stop:
        run(root, *record_args("0" * 64))
    assert "nothing recorded" in str(stop.value) and not record_file(root).exists()


def test_record_refuses_a_hash_that_is_not_in_the_named_case_or_is_in_several(root):
    with pytest.raises(SystemExit) as stop:
        run(root, *record_args(ac.text_sha(FORMAT["text"]), "format", "maintainer", "x", "--case", "2"))
    assert "not in case 2" in str(stop.value)
    with pytest.raises(SystemExit) as stop:
        run(root, *record_args(ac.text_sha(RESULT), "result"))
    assert "name one with --case" in str(stop.value) and not record_file(root).exists()


@pytest.mark.parametrize("args", [("format", "Ada", "x"), ("format", "a person", "x"), ("format", "maintainer", ""),
                                  ("format", "maintainer", "x", "--date", "tomorrow")])
def test_record_refuses_a_bad_reviewer_reason_or_date(root, args):
    with pytest.raises(SystemExit):
        run(root, *record_args(ac.text_sha(FORMAT["text"]), *args))
    assert not record_file(root).exists()


def test_record_of_a_platform_case_file(root):
    write(root / "skills/eng-demo/evals/platforms/web.json", {"skill_name": "eng-demo", "platform": "web",
                                                              "evals": [{"id": "w1", "prompt": "p", "assertions": ["Only here"]}]})
    args = record_args(ac.text_sha("Only here"), "result")
    args[args.index(EVALS)] = "evals/platforms/web.json"
    assert run(root, *args) == 0
    assert list(json.loads(record_file(root).read_text())) == ["evals/platforms/web.json"]


def test_prune_removes_only_the_entries_with_no_assertion_and_deletes_an_emptied_file(root, capsys):
    complete(root)
    edit_record(root, lambda r: (r[EVALS]["1"].update({"f" * 64: entry()}), r[EVALS].update({"9": {"e" * 64: entry()}})))
    assert run(root, "prune") == 0 and "2 entries removed" in capsys.readouterr().out
    after = json.loads(record_file(root).read_text())
    assert sorted(after[EVALS]) == ["1", "2"] and "f" * 64 not in after[EVALS]["1"]
    write(root / "skills/eng-demo/evals/evals.json", {"skill_name": "eng-demo", "evals": []})
    run(root, "prune")
    assert not record_file(root).exists()
