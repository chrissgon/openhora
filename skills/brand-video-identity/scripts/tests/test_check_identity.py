"""Offline tests of check_identity.py: the closed JSON schema, every number against the aggregate, every figure of the document against the JSON."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aggregate_facts as agg  # noqa: E402
import check_identity as chk  # noqa: E402
from facts_kit import vid, write  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "check_identity.py"
SPEC = agg.load_tokens()


def aggregate_of(folder, only=None):
    return agg.aggregate(folder, only)


def identity_of(aggregate, group=None):
    tokens = {key: chk.expected_token(t) for key, t in aggregate["tokens"].items()}
    return {"schema_version": 1, "sources": dict(aggregate["files"]), "group": group, "tokens": tokens}


DOC = """# Video identity

- Owner: brand-video-identity
- Date: 2026-12-13

## Pacing
- Cuts a minute: 4.0 (cuts.per_minute, reference, n=4)
- Words a minute: 179.0 (speech.wpm, reference, n=4)

## Hook
- Videos whose first beat is a question: 0 (format.hook.question, reference, n=4)

## Captions
- Words in a cue: 5.0 (speech.words_per_cue.p50, reference, n=4)

## Motion
- Zoom events: unknown, the measuring image has no stabiliser filter.

## Colour
- Saturation: 15.0 (colour.saturation_mean, reference, n=4)

## Length
- Seconds: 60.0 (source.duration_s, reference, n=4)

## Sources
Own videos: 0
Reference videos: 4

## Open questions
none

## Assumptions
none
"""


@pytest.fixture()
def good(tmp_path):
    for i in range(4):
        write(tmp_path / "facts", vid(i + 1), "reference")
    aggregate = aggregate_of(tmp_path / "facts")
    return aggregate, identity_of(aggregate), DOC


def run(tmp_path, aggregate, identity, doc, extra=()):
    paths = {}
    for name, body in (("agg.json", aggregate), ("id.json", identity)):
        (tmp_path / name).write_text(json.dumps(body), encoding="utf-8")
    (tmp_path / "doc.md").write_text(doc, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), "--identity", str(tmp_path / "id.json"), "--doc", str(tmp_path / "doc.md"), "--aggregate",
                           str(tmp_path / "agg.json"), *extra], capture_output=True, text=True)


def problems(aggregate, identity, doc):
    return chk.check_json(identity, aggregate, SPEC) + chk.check_doc(doc, identity)


def test_a_good_identity_passes_and_writes_its_report(tmp_path, good):
    aggregate, identity, doc = good
    done = run(tmp_path, aggregate, identity, doc, ["--report", str(tmp_path / "out" / "report.json")])
    assert done.returncode == 0, done.stdout
    last = done.stdout.strip().splitlines()[-1]
    assert last.startswith("ok:")
    report = json.loads((tmp_path / "out" / "report.json").read_text())
    assert report["ok"] is True and report["summary"] == last and report["errors"] == [] and report["script"] == "check_identity.py"
    assert set(report) == {"script", "date", "arguments", "ok", "summary", "errors", "counts"} and "report" not in report["arguments"]


def test_a_failing_check_exits_one_and_lists_the_problems(tmp_path, good):
    aggregate, identity, doc = good
    identity["tokens"]["cuts.per_minute"]["value"] = 5.0
    done = run(tmp_path, aggregate, identity, doc, ["--report", str(tmp_path / "r.json")])
    assert done.returncode == 1 and "cuts.per_minute: value is 5.0" in done.stdout and done.stdout.strip().splitlines()[-1] == "problems: 2"
    assert json.loads((tmp_path / "r.json").read_text())["ok"] is False


def test_usage_errors_exit_two(tmp_path, good):
    done = subprocess.run([sys.executable, str(SCRIPT), "--identity", str(tmp_path / "none.json"), "--doc", "x", "--aggregate", "y"], capture_output=True, text=True)
    assert done.returncode == 2
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True).returncode == 2


def test_the_json_has_a_closed_schema(good):
    aggregate, identity, doc = good
    for mutate, text in (
        (lambda i: i.update(extra=1), "outside the schema"),
        (lambda i: i.update(schema_version=2), "schema_version is not 1"),
        (lambda i: i["tokens"].pop("cuts.per_minute"), "token missing: cuts.per_minute"),
        (lambda i: i["tokens"].update(invented={"value": 1}), "outside the closed list: invented"),
        (lambda i: i["tokens"]["speech.wpm"].update(link="x"), "speech.wpm: not {value"),
        (lambda i: i["tokens"]["speech.wpm"].update(status="great"), "status is not"),
        (lambda i: i["tokens"]["speech.wpm"].update(method="my own method"), "method is not a closed word"),
        (lambda i: i.update(sources={"own": 1, "reference": 4}), "sources"),
        (lambda i: i.update(sources={"own": 0}), "sources is not"),
    ):
        broken = copy.deepcopy(identity)
        mutate(broken)
        assert any(text in p for p in chk.check_json(broken, aggregate, SPEC)), text


def test_no_link_or_reference_id_in_the_json_or_the_document(good):
    aggregate, identity, doc = good
    broken = copy.deepcopy(identity)
    broken["tokens"]["speech.wpm"]["method"] = "https://clips.example/v/1"
    assert any("link or a reference id" in p for p in chk.check_json(broken, aggregate, SPEC))
    assert any("link or a reference id" in p for p in chk.check_doc(doc + "\nSee " + vid(1) + "\n", identity))
    assert any("link or a reference id" in p for p in chk.check_doc(doc + "\nSee https://clips.example/x\n", identity))


def test_every_number_is_the_aggregates(good):
    aggregate, identity, doc = good
    wrong = copy.deepcopy(aggregate)
    wrong["tokens"]["cuts.per_minute"]["value"] = 9.0
    assert any("cuts.per_minute: value" in p for p in chk.check_json(identity, wrong, SPEC))
    wrong = copy.deepcopy(aggregate)
    wrong["tokens"]["cuts.per_minute"]["n"] = 7
    assert any("cuts.per_minute: n is" in p for p in chk.check_json(identity, wrong, SPEC))
    zero = copy.deepcopy(identity)
    zero["tokens"]["zoom.events"]["value"] = 0
    assert any("zoom.events: value is 0" in p for p in chk.check_json(zero, aggregate, SPEC)), "a missing fact is never 0"


def test_a_split_token_has_no_value_and_is_open(tmp_path):
    from facts_kit import CUT_RATES
    for i, c in enumerate(CUT_RATES):
        write(tmp_path, vid(i + 1), "reference", cuts_pm=c)
    aggregate = aggregate_of(tmp_path)
    identity = identity_of(aggregate)
    assert identity["tokens"]["cuts.per_minute"]["status"] == "open" and identity["tokens"]["cuts.per_minute"]["value"] is None
    assert chk.check_json(identity, aggregate, SPEC) == []
    averaged = copy.deepcopy(identity)
    averaged["tokens"]["cuts.per_minute"].update(value=4.44, status="measured")
    assert any("cuts.per_minute" in p for p in chk.check_json(averaged, aggregate, SPEC))


def test_a_settled_group_needs_the_aggregate_run_on_it(tmp_path):
    from facts_kit import CUT_RATES
    for i, c in enumerate(CUT_RATES):
        write(tmp_path, vid(i + 1), "reference", cuts_pm=c)
    ids = [vid(i) for i in (5, 6, 7, 8)]
    aggregate = aggregate_of(tmp_path, only=ids)
    group = {"token": "cuts.per_minute", "side": "upper", "videos": 4}
    identity = identity_of(aggregate, group)
    assert identity["tokens"]["cuts.per_minute"]["value"] == 9.24 and chk.check_json(identity, aggregate, SPEC) == []
    assert any("names no group" in p for p in chk.check_json(identity_of(aggregate), aggregate, SPEC))
    whole = aggregate_of(tmp_path)
    assert any("not run with --only" in p for p in chk.check_json(identity_of(whole, group), whole, SPEC))
    assert any("group side" in p for p in chk.check_json(identity_of(aggregate, {**group, "side": "middle"}), aggregate, SPEC))
    assert any("group videos" in p for p in chk.check_json(identity_of(aggregate, {**group, "videos": 8}), aggregate, SPEC))
    assert any("group is not null" in p for p in chk.check_json(identity_of(aggregate, {"token": "cuts.per_minute"}), aggregate, SPEC))


def test_every_figure_of_the_document_cites_its_key(good):
    aggregate, identity, doc = good
    assert chk.check_doc(doc, identity) == []
    bare = doc.replace("4.0 (cuts.per_minute, reference, n=4)", "4.0 cuts a minute")
    assert any("figure with no citation" in p for p in chk.check_doc(bare, identity))
    assert any("cuts.per_minute is 5.0 here, 4.0 in the JSON" in p for p in chk.check_doc(doc.replace("4.0 (cuts", "5.0 (cuts"), identity))
    assert any("source is own" in p for p in chk.check_doc(doc.replace("(speech.wpm, reference", "(speech.wpm, own"), identity))
    assert any("n is 3" in p for p in chk.check_doc(doc.replace("(speech.wpm, reference, n=4", "(speech.wpm, reference, n=3"), identity))
    assert any("not a token" in p for p in chk.check_doc(doc.replace("speech.wpm,", "speech.fast,"), identity))
    assert any("zoom.events, which is unknown" in p for p in chk.check_doc(doc.replace("unknown, the measuring", "3 (zoom.events, reference, n=4), the measuring"), identity))
    assert any("no figure before" in p for p in chk.check_doc(doc.replace("- Words a minute: 179.0 (speech", "- Words a minute: (speech"), identity))


def test_the_sections_and_the_source_counts_are_checked(good):
    aggregate, identity, doc = good
    assert any("no section Colour" in p for p in chk.check_doc(doc.replace("## Colour", "## Palette"), identity))
    assert any("says 3 reference videos, the JSON says 4" in p for p in chk.check_doc(doc.replace("Reference videos: 4", "Reference videos: 3"), identity))
    assert any("no line `Own videos" in p for p in chk.check_doc(doc.replace("Own videos: 0", "Own: 0"), identity))


def test_figures_outside_the_family_sections_and_in_code_are_free(good):
    aggregate, identity, doc = good
    assert chk.check_doc(doc.replace("none\n\n## Assumptions", "OPEN-1: the lower group (2 videos) at 1.0 a minute.\n\n## Assumptions"), identity) == []
    fenced = doc.replace("## Length", "## Length\n```\n99 cuts\n```")
    assert chk.check_doc(fenced, identity) == []
    assert any("figure after the last citation" in p for p in chk.check_doc(doc.replace("n=4)\n\n## Hook", "n=4) and 12 more\n\n## Hook"), identity))
