"""The one exception to "a record of another list is no test": the maintainer keeps the light router's marks after the
line of a skill or flow that no longer exists left the tested list (decision of 2026-12-29).

Every model's "found" holds the same entry, so no file whose bytes are tested changes:

  "found": {..., "removed": {"by": "maintainer", "date": ..., "reason": ...,
                             "list_sha256": the list the figures were measured with, "now_list_sha256": the list of today,
                             "lines": [{"at": its place in the measured list, "id", "shape", "text"}]}}

The marks hold only when today's list is the measured one minus exactly those lines and none of them exists in the
checkout. Offline; no model is called.

Run: uv run --with pytest pytest runtime/tests/test_simple_router_record_removed.py
"""
import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
import ops_models  # noqa: E402
import simple_router as sr  # noqa: E402

SHIPPED = json.loads((ROOT / "runtime" / "simple_router.json").read_text(encoding="utf-8"))
LINES = json.loads((ROOT / "runtime" / "simple_router_list.json").read_text(encoding="utf-8"))["entries"]
MEASURED = "9b74bd7875343ad1fa301c15e135ef99a85a64ebf9a4f1e3eab42191fa5cd0ae"  # the list of the test of 2026-12-26
UNTESTED = ops_models.proof_rules.UNTESTED["band"]


def bands(tmp_path, monkeypatch, record=SHIPPED, lines=LINES, root=ROOT) -> dict:
    """{model of the record: the band the runtime reads} for this record, this list and this checkout."""
    listed = tmp_path / "list.json"
    listed.write_text(json.dumps({"version": 1, "entries": lines}), encoding="utf-8")
    written = tmp_path / "record.json"
    written.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(sr, "LIST", str(listed))
    monkeypatch.setattr(sr, "RECORD", str(written))
    monkeypatch.setattr(ops_models.core, "ROOT", str(root))
    pairs = ops_models.router_entry({})["pairs"]
    return {p["model"]: p["band"] for p in pairs if p["model"] in record["models"]}


def nothing_holds(got: dict) -> bool:
    return len(got) == len(SHIPPED["models"]) and set(got.values()) == {UNTESTED}


def changed(change) -> dict:
    """The shipped record with `change` made to the entry of every model."""
    record = copy.deepcopy(SHIPPED)
    for entry in record["models"].values():
        change(entry["found"]["removed"])
    return record


def test_the_shipped_marks_hold_without_the_line_that_left(tmp_path, monkeypatch):
    assert bands(tmp_path, monkeypatch) == {m: e["band"] for m, e in SHIPPED["models"].items()}
    assert SHIPPED["models"]["openrouter/openai/gpt-6-luna"]["band"] == "not reliable"
    removed = [e["found"]["removed"] for e in SHIPPED["models"].values()]
    assert all(r == removed[0] for r in removed)
    assert (removed[0]["by"], removed[0]["date"], removed[0]["list_sha256"]) == ("maintainer", "2026-12-29", MEASURED)
    assert [line["id"] for line in removed[0]["lines"]] == ["mkt-vote-round"]


@pytest.mark.parametrize("lines", [
    LINES + [{"id": "zz-new", "shape": "capability", "text": "A new one"}],
    [dict(LINES[0], text="Another text"), *LINES[1:]],
    LINES[1:],
], ids=["a-line-added", "a-text-changed", "another-line-gone"])
def test_another_list_is_no_test_even_with_its_hash_in_the_record(tmp_path, monkeypatch, lines):
    """The third hash, the measured one, is held by the pinned `MEASURED` of the test of the shipped marks."""
    path = tmp_path / "other.json"
    path.write_text(json.dumps({"version": 1, "entries": lines}), encoding="utf-8")
    now = sr.list_sha256(str(path))
    assert nothing_holds(bands(tmp_path, monkeypatch, lines=lines))                        # the record as it is
    record = changed(lambda r: r.update(now_list_sha256=now))
    record["list_sha256"] = now
    assert nothing_holds(bands(tmp_path, monkeypatch, record=record, lines=lines))         # and with both hashes moved


@pytest.mark.parametrize("change", [
    lambda r: r.update(by="someone"),
    lambda r: r.update(date=""),
    lambda r: r.update(reason=""),
    lambda r: r.update(list_sha256="0" * 64),
    lambda r: r.update(now_list_sha256="0" * 64),
    lambda r: r.update(lines=[]),
    lambda r: r["lines"][0].update(text="Another text"),
    lambda r: r["lines"][0].update(at=0),
    lambda r: r["lines"][0].update(at=-8),
    lambda r: r["lines"][0].update(at=True),
    lambda r: r["lines"].append(dict(r["lines"][0])),
    lambda r: r.pop("lines"),
], ids=["another-person", "no-date", "no-reason", "another-measured-hash", "another-hash-of-today", "no-line",
        "another-text", "another-place", "a-place-from-the-end", "a-bool-place", "a-line-twice", "no-lines-key"])
def test_a_wrong_entry_is_no_test(tmp_path, monkeypatch, change):
    assert nothing_holds(bands(tmp_path, monkeypatch, record=changed(change)))


@pytest.mark.parametrize("change", [
    lambda found: found.pop("removed"),
    lambda found: found["removed"].update(reason="Another reason"),
    lambda found: found.update(removed="yes"),
], ids=["one-model-without-it", "one-model-with-another", "not-an-object"])
def test_the_entry_is_the_same_on_every_model(tmp_path, monkeypatch, change):
    record = copy.deepcopy(SHIPPED)
    change(record["models"][sorted(record["models"])[0]]["found"])
    assert nothing_holds(bands(tmp_path, monkeypatch, record=record))


@pytest.mark.parametrize("found", [None, [], "text"], ids=["null", "a-list", "a-text"])
def test_a_model_whose_found_is_no_object_raises_nothing_and_marks_no_model_reliable(tmp_path, monkeypatch, found):
    record = copy.deepcopy(SHIPPED)
    record["models"][sorted(record["models"])[0]]["found"] = found
    got = bands(tmp_path, monkeypatch, record=record)
    assert len(got) == len(SHIPPED["models"]) and "reliable" not in got.values()


def test_a_skill_that_still_exists_keeps_no_mark(tmp_path, monkeypatch):
    skill = tmp_path / "checkout" / "skills" / "mkt-vote-round"
    skill.mkdir(parents=True)
    assert bands(tmp_path, monkeypatch, root=tmp_path / "checkout")["claude-haiku-5-5"] == "reliable"  # an empty folder
    (skill / "SKILL.md").write_text("---\nname: mkt-vote-round\n---\n", encoding="utf-8")
    assert nothing_holds(bands(tmp_path, monkeypatch, root=tmp_path / "checkout"))


@pytest.mark.parametrize("exists, holds", [(False, True), (True, False)], ids=["gone", "still-there"])
def test_a_flow_is_looked_for_as_a_flow_file(tmp_path, monkeypatch, exists, holds):
    line = {"id": "flow-old", "shape": "flow", "text": "An old flow"}
    lines = [e for e in LINES]
    path = tmp_path / "measured.json"
    path.write_text(json.dumps({"version": 1, "entries": [line, *lines]}), encoding="utf-8")
    measured = sr.list_sha256(str(path))
    record = changed(lambda r: r.update(list_sha256=measured, lines=[dict(line, at=0)]))
    if exists:
        (tmp_path / "checkout" / "flows").mkdir(parents=True)
        (tmp_path / "checkout" / "flows" / "old.json").write_text("{}", encoding="utf-8")
    got = bands(tmp_path, monkeypatch, record=record, lines=lines, root=tmp_path / "checkout")
    assert (got["claude-haiku-5-5"] == "reliable") is holds
    assert holds or nothing_holds(got)
