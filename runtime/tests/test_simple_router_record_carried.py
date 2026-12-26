"""Lines of the light router's record that are carried from an earlier test, not drawn again.

The record (runtime/simple_router.json) has one "date" for each model. A model with lines of the test of 2026-12-25 and lines
of a later test says so inside its "found", which the loader does not check, so no tested file changes:

  "found": {..., "carried": {"date": "2026-12-25", "lines": [names of "found"], "pairs": the pairs of that test}}

The entry's "date" and "pairs" are then those of the later test, and "usage_mean" stays the carried one. A line in neither
test is left out. The fixture is the record of 2026-12-25 as it was. No model is called.

Run: uv run --with pytest pytest runtime/tests/test_simple_router_record_carried.py
"""
import copy
import json
import pathlib

import pytest

HERE = pathlib.Path(__file__).resolve().parent
OLD = json.loads((HERE / "fixtures" / "simple_router_record_2026-12-25.json").read_text(encoding="utf-8"))
SHIPPED = json.loads((HERE.parent / "simple_router.json").read_text(encoding="utf-8"))
OF_THE_ANSWERS = {"answers", "opinions"}      # measured on the text of quick_answer.py: never carried to another text


def problems(record: dict) -> list:
    """What a record says about the test of 2026-12-25 that is not true."""
    same_choice = all(record[k] == OLD[k] for k in ("router_sha256", "list_sha256"))
    same_answer = record["answer_sha256"] == OLD["answer_sha256"]
    found = []
    for model, entry in record["models"].items():
        old, carried = OLD["models"].get(model), entry["found"].get("carried")
        if carried is None:
            if same_choice and not same_answer and old and entry["date"] <= old["date"]:
                found.append(f"{model}: an old entry under a new text of the quick answer")
            continue
        if not same_choice or old is None or set(carried) != {"date", "lines", "pairs"}:
            found.append(f"{model}: nothing can be carried here")
            continue
        lines = carried["lines"]
        if (carried["date"], carried["pairs"]) != (old["date"], old["pairs"]) or entry["date"] < old["date"]:
            found.append(f"{model}: not the date or the pairs of the test it names")
        if not lines or len(set(lines)) != len(lines) or any(
                n not in old["found"] or entry["found"].get(n) != old["found"][n] for n in lines):
            found.append(f"{model}: a carried line that is not the line of that test")
        if not same_answer and OF_THE_ANSWERS & set(lines):
            found.append(f"{model}: an answer of another text is carried")
        if any(entry[k] != old[k] for k in ("adapter", "image", "usage_mean")):
            found.append(f"{model}: another adapter, image or usage than the carried test")
    return found


def test_a_band_kept_by_a_decision_says_what_was_missed():
    """A band that the figures do not give names the person's decision and the missed figure beside it."""
    kept = {m: e for m, e in SHIPPED["models"].items() if "decided" in e["found"]}
    assert set(kept) == {"claude-sonnet-5-5"}
    for entry in kept.values():
        decided = entry["found"]["decided"]
        assert set(decided) == {"date", "by", "by_the_limits", "missed"} and decided["date"] >= entry["date"]
        assert (decided["by"], decided["by_the_limits"], entry["band"]) == ("maintainer", "not reliable", "reliable")
        assert decided["missed"]
        for name, figure in decided["missed"].items():
            assert entry["found"][name] == figure["got"] < figure["limit"] <= figure["of"]


def carried_form() -> dict:
    """A record of the carried form with no new figure in it: a new text, and only the old lines that do not depend on it."""
    record = copy.deepcopy(OLD)
    record["answer_sha256"] = "0" * 64
    for entry in record["models"].values():
        old = entry["found"]
        lines = sorted(set(old) - OF_THE_ANSWERS)
        entry["found"] = dict({n: old[n] for n in lines}, carried={"date": entry["date"], "lines": lines, "pairs": entry["pairs"]})
        entry["pairs"] = 0
    return record


def test_the_shipped_record_says_nothing_false_about_the_earlier_test():
    assert problems(SHIPPED) == []


def test_the_loader_takes_the_carried_form(tmp_path):
    import simple_router
    path = tmp_path / "record.json"
    path.write_text(json.dumps(carried_form()), encoding="utf-8")
    assert simple_router.load(str(path)) == carried_form()
    assert problems(carried_form()) == []


def first(record):
    return record["models"][sorted(record["models"])[0]]


@pytest.mark.parametrize("change", [
    lambda r: r.update(router_sha256="1" * 64),
    lambda r: first(r)["found"].update(right=first(r)["found"]["right"] + 1),
    lambda r: first(r)["found"]["carried"].update(date="2026-12-26"),
    lambda r: (first(r)["found"].update(opinions=OLD["models"][sorted(r["models"])[0]]["found"]["opinions"]),
               first(r)["found"]["carried"]["lines"].append("opinions")),
    lambda r: first(r).update(image="sha256:other"),
    lambda r: r["models"].update(copy.deepcopy(OLD["models"])),
])
def test_a_false_carry_is_found(change):
    record = carried_form()
    change(record)
    assert problems(record)
