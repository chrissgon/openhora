"""Tests of `instructions_present`, the optional key of a field evidence line that says whether the project's instructions
were in the run's prompt (the reliability model, section 7; INSTRUCTIONS): its closed form, the split of the field columns,
and, over the real repository, that the key moves no score, band, cause, gate or signal. The helpers are
test_field_language's. No model is called and nothing is written into the repository.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_field_instructions.py
"""
from __future__ import annotations

import collections
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("test_field_language_for_instructions", Path(__file__).with_name("test_field_language.py"))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
B, es, root, repo, figures = F.B, F.es, F.root, F.repo, F.figures  # root and repo are fixtures
KEY = "instructions_present"


def saying(lines, value, key=KEY):
    return [dict(line, **{key: value}) if value is not None else dict(line) for line in lines]


def field_of(root, repo, lines):
    B.field(repo, lines)
    B.git(root, "add", "-A")
    B.git(root, "commit", "-q", "-m", "field")
    return B.band(root, repo, authors=es.evidence_authors(str(root)))["models"]["s-model"]["field"]


@pytest.mark.parametrize("value", [True, False])
def test_a_field_line_may_say_whether_the_instructions_were_present(value):
    for line in saying(B.use(1, "worked"), value):
        assert es.field_line_problems(line, {"s-model"}) == []
        assert es.field_line_problems({**line, "language_set": not value}, {"s-model"}) == []


@pytest.mark.parametrize("bad", ["Never name a competitor.", "a" * 64, "true", 1, 0, None, [True], {"length": 40}])
def test_the_key_is_a_bool_and_the_refusal_never_repeats_the_value(bad):
    for line in B.use(1, "worked"):
        assert es.field_line_problems({**line, KEY: bad}, {"s-model"}) == ["instructions_present must be true or false"]


def test_the_field_columns_are_split_by_the_key_and_the_three_groups_add_up(root, repo):
    field = field_of(root, repo, saying(B.use(1, "worked") + B.use(2), True) + saying(B.use(3, "failed"), False) + B.use(4, "corrected"))
    assert field[KEY] == {"true": figures(2, 1, 1.0), "false": figures(1, 1, 0.0), "unknown": figures(1, 1, 0.5)}
    assert {k: field[k] for k in ("uses", "judged", "mean")} == figures(4, 3, 0.5)
    assert field["language_set"]["unknown"] == figures(4, 3, 0.5)


def test_the_two_splits_are_independent(root, repo):
    """Each line is counted once in each split, by that split's own key, and once in the totals."""
    lines = saying(saying(B.use(1, "worked"), True), False, "language_set") + saying(B.use(2, "failed"), True, "language_set")
    field = field_of(root, repo, lines + saying(B.use(3), False))
    empty = figures(0, 0, None)
    assert field == {"uses": 3, "judged": 2, "mean": 0.5,
                     "language_set": {"true": figures(1, 1, 0.0), "false": figures(1, 1, 1.0), "unknown": figures(1, 0, None)},
                     KEY: {"true": figures(1, 1, 1.0), "false": figures(1, 0, None), "unknown": figures(1, 1, 0.0)}}
    assert empty not in field[KEY].values()


def without_key(value):
    """value without any "instructions_present" key."""
    if isinstance(value, dict):
        return {k: without_key(v) for k, v in value.items() if k != KEY}
    return [without_key(v) for v in value] if isinstance(value, list) else value


def test_the_key_moves_nothing_on_any_skill_of_the_repository(tmp_path):
    """With the field signal on for every skill, the status is the same with the key absent, true and false, but for its
    own split."""
    status, lead = F.statuses(tmp_path, saying), es.subject_model(es.load_gate(str(F.REPO)))
    absent, true, false = (status(value, True) for value in (None, True, False))
    assert [r["skill"] for r in absent["skills"] if not r["field"]["on"]] == []
    assert without_key(absent) == without_key(true) == without_key(false)
    for result, group in ((absent, "unknown"), (true, "true"), (false, "false")):
        for r in result["skills"]:
            field = r["models"][lead]["field"]
            assert field[KEY][group]["judged"] >= 3
            assert all(field[k] == sum(g[k] for g in field[KEY].values()) for k in ("uses", "judged"))


def test_a_status_reads_each_lab_file_once_to_find_the_owners(tmp_path, monkeypatch):
    """With the field signal on for every skill, so that each skill and model needs the repository's owners, one status
    asks of each lab file whether it is a dropped test's record once at most. A count, not a time."""
    status, real, calls = F.statuses(tmp_path, saying), es.is_dropped_record, collections.Counter()

    def counted(path):
        calls[path] += 1
        return real(path)

    monkeypatch.setattr(es, "is_dropped_record", counted)
    status(None, True)
    assert calls and max(calls.values()) == 1, f"{sum(calls.values())} reads of {len(calls)} lab files"
