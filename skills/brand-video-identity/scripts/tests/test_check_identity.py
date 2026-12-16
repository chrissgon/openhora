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
from facts_kit import CUT_RATES, vid, write  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "check_identity.py"
SPEC = agg.load_tokens()
FAMILY_OF = {"cuts.": "Pacing", "transitions.": "Pacing", "speech.wpm": "Pacing", "speech.first_word_s": "Pacing", "speech.words_first_3s": "Hook",
             "format.": "Hook", "speech.": "Captions", "captions_on_screen": "Captions", "motion.": "Motion", "zoom.": "Motion", "colour.": "Colour", "audio.": "Sound",
             "source.": "Length"}


def family(key):
    return next(v for k, v in FAMILY_OF.items() if key.startswith(k))


def identity_of(aggregate, group=None):
    tokens = {key: chk.expected_token(t) for key, t in aggregate["tokens"].items()}
    return {"schema_version": 1, "sources": dict(aggregate["files"]), "group": group, "tokens": tokens}


def doc_of(identity, aggregate, open_lines="none", ready="yes", extra=None):
    """A document that satisfies every rule: each measured token in its family, each question in Open questions."""
    fam = {f: [] for f in chk.FAMILIES}
    for key, t in identity["tokens"].items():
        if t["status"] == "measured":
            boolean = aggregate["tokens"][key]["true_count"] is not None
            figure = f"{t['value']} of {t['n']}" if boolean else f"{t['value']}"
            fam[family(key)].append(f"- {key}: {figure} ({key}, {t['source']}, n={t['n']})")
        else:
            fam[family(key)].append(f"- {key}: {t['status']}, see Open questions" if t["status"] == "open" else f"- {key}: unknown, too few videos")
    out = ["# Video identity", "", "- Owner: brand-video-identity", f"- Ready: {ready}", "- Date: 2026-12-13", ""]
    for f, lines in fam.items():
        out += [f"## {f}", *lines, ""]
        if f == "Colour":
            out += ["- Primary #000000, display font Inter 600 (docs/brand/identity.md, line 7)", ""]
    s = identity["sources"]
    out += ["## Sources", f"Own videos: {s['own']}", f"Reference videos: {s['reference']}", "", "## Open questions", open_lines, "", "## Assumptions", "none", ""]
    return "\n".join(out) + (extra or "")


@pytest.fixture()
def good(tmp_path):
    for i in range(4):
        write(tmp_path / "facts", vid(i + 1), "reference", question=(i == 0))
    aggregate = agg.aggregate(tmp_path / "facts")
    identity = identity_of(aggregate)
    return aggregate, identity, doc_of(identity, aggregate)


def run(tmp_path, aggregate, identity, doc, extra=(), group_aggregate=None):
    for name, body in (("agg.json", aggregate), ("id.json", identity)):
        (tmp_path / name).write_text(json.dumps(body), encoding="utf-8")
    (tmp_path / "doc.md").write_text(doc, encoding="utf-8")
    args = [sys.executable, str(SCRIPT), "--identity", str(tmp_path / "id.json"), "--doc", str(tmp_path / "doc.md"), "--aggregate", str(tmp_path / "agg.json")]
    if group_aggregate is not None:
        (tmp_path / "group.json").write_text(json.dumps(group_aggregate), encoding="utf-8")
        args += ["--group-aggregate", str(tmp_path / "group.json")]
    return subprocess.run([*args, *extra], capture_output=True, text=True)


def has(problem_list, text):
    return any(text in p for p in problem_list)


def test_a_good_identity_passes_and_writes_its_report(tmp_path, good):
    aggregate, identity, doc = good
    done = run(tmp_path, aggregate, identity, doc, ["--report", str(tmp_path / "out" / "report.json")])
    assert done.returncode == 0, done.stdout
    printed = json.loads(done.stdout)
    assert printed["ok"] is True and printed["summary"].startswith("ok:") and printed["errors"] == []
    last = printed["summary"]
    report = json.loads((tmp_path / "out" / "report.json").read_text())
    assert report["ok"] is True and report["summary"] == last and report["errors"] == [] and report["script"] == "check_identity.py"
    assert set(report) == {"script", "date", "arguments", "ok", "summary", "errors", "counts"} and "--report" not in report["arguments"] and set(report["arguments"]) == {"--identity", "--doc", "--aggregate"}


def test_a_failing_check_exits_one_and_lists_the_problems(tmp_path, good):
    aggregate, identity, doc = good
    identity["tokens"]["cuts.per_minute"]["value"] = 5.0
    done = run(tmp_path, aggregate, identity, doc, ["--report", str(tmp_path / "r.json")])
    assert done.returncode == 1 and "cuts.per_minute: value is 5.0" in done.stdout
    assert json.loads((tmp_path / "r.json").read_text())["ok"] is False


def test_usage_errors_exit_two(tmp_path):
    done = subprocess.run([sys.executable, str(SCRIPT), "--identity", str(tmp_path / "none.json"), "--doc", "x", "--aggregate", "y"], capture_output=True, text=True)
    assert done.returncode == 2
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True).returncode == 2


def test_the_json_has_a_closed_schema(good):
    aggregate, identity, doc = good
    for mutate, text in (
        (lambda i: i.update(extra=1), "outside the schema"),
        (lambda i: i.update(schema_version=2), "schema_version is not 1"),
        (lambda i: i.update(schema_version=1.0), "schema_version is not 1"),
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
        assert has(chk.check_json(broken, aggregate, SPEC), text), text


def test_a_broken_entry_is_a_problem_never_a_crash(good):
    aggregate, identity, doc = good
    nulled = copy.deepcopy(identity)
    nulled["tokens"]["speech.wpm"]["value"] = None
    listed = copy.deepcopy(identity)
    listed["tokens"]["cuts.per_minute"] = [1, 2]
    for broken in (nulled, listed):
        assert chk.check_json(broken, aggregate, SPEC)
        assert chk.check_doc(doc, broken, aggregate)


def test_no_link_or_reference_id_in_the_json_or_the_document(good):
    aggregate, identity, doc = good
    broken = copy.deepcopy(identity)
    broken["tokens"]["speech.wpm"]["method"] = "https://clips.example/v/1"
    assert has(chk.check_json(broken, aggregate, SPEC), "link or a reference id")
    assert has(chk.check_doc(doc + "\nSee " + vid(1) + "\n", identity, aggregate), "link or a reference id")
    assert has(chk.check_doc(doc + "\nSee https://clips.example/x\n", identity, aggregate), "link or a reference id")


def test_every_number_is_the_aggregates(good):
    aggregate, identity, doc = good
    wrong = copy.deepcopy(aggregate)
    wrong["tokens"]["cuts.per_minute"]["value"] = 9.0
    assert has(chk.check_json(identity, wrong, SPEC), "cuts.per_minute: value")
    wrong = copy.deepcopy(aggregate)
    wrong["tokens"]["cuts.per_minute"]["n"] = 7
    assert has(chk.check_json(identity, wrong, SPEC), "cuts.per_minute: n is")
    zero = copy.deepcopy(identity)
    zero["tokens"]["zoom.events"]["value"] = 0
    assert has(chk.check_json(zero, aggregate, SPEC), "zoom.events: value is 0"), "a missing fact is never 0"


@pytest.fixture()
def split_case(tmp_path):
    for i, c in enumerate(CUT_RATES):
        write(tmp_path, vid(i + 1), "reference", cuts_pm=c)
    return agg.aggregate(tmp_path), tmp_path


OPEN_SPLIT = "OPEN-1: cuts.per_minute splits in two groups, 4 videos near 1.03 and 4 videos near 9.24. Recommended: none, you choose."


def test_a_split_token_has_no_value_is_open_and_needs_its_question(split_case):
    aggregate, _ = split_case
    identity = identity_of(aggregate)
    assert identity["tokens"]["cuts.per_minute"]["status"] == "open" and identity["tokens"]["cuts.per_minute"]["value"] is None
    assert chk.check_json(identity, aggregate, SPEC) == []
    good_doc = doc_of(identity, aggregate, OPEN_SPLIT, "no")
    assert chk.check_doc(good_doc, identity, aggregate) == []
    assert has(chk.check_doc(doc_of(identity, aggregate, "none", "no"), identity, aggregate), "no `OPEN-<n>` line")
    assert has(chk.check_doc(doc_of(identity, aggregate, OPEN_SPLIT, "yes"), identity, aggregate), "Ready: no")
    averaged = copy.deepcopy(identity)
    averaged["tokens"]["cuts.per_minute"].update(value=4.44, status="measured")
    assert has(chk.check_json(averaged, aggregate, SPEC), "cuts.per_minute")


def test_an_open_question_may_only_hold_figures_the_aggregate_printed(split_case):
    aggregate, _ = split_case
    identity = identity_of(aggregate)
    bad = "OPEN-1: use 4.44 cuts a minute (cuts.per_minute), the middle of both."
    problems = chk.check_doc(doc_of(identity, aggregate, bad, "yes"), identity, aggregate)
    assert has(problems, "4.44 is not a figure the aggregate printed") and has(problems, "Ready: no")
    assert has(chk.check_doc(doc_of(identity, aggregate, "OPEN-1: 4 videos near 1.03 and 4 near 9.24, about 30."), identity, aggregate), "without naming the token")


def test_a_gap_needs_its_question_too(tmp_path):
    for i, c in enumerate((1.8, 2.1, 2.4, 2.4, 2.7, 3.0)):
        write(tmp_path, vid(i + 1), "own", cuts_pm=c)
    for i, c in enumerate((9.0, 10.0, 11.0, 12.0)):
        write(tmp_path, vid(i + 10), "reference", cuts_pm=c)
    aggregate = agg.aggregate(tmp_path)
    assert aggregate["tokens"]["cuts.per_minute"]["gap"]
    identity = identity_of(aggregate)
    assert has(chk.check_doc(doc_of(identity, aggregate, "none", "no"), identity, aggregate), "no `OPEN-<n>` line")
    ok = "OPEN-1: cuts.per_minute is 2.4 in your 6 videos and 10.5 in the 4 references. Recommended: keep yours."
    assert chk.check_doc(doc_of(identity, aggregate, ok, "no"), identity, aggregate) == []


def test_a_settled_group_needs_both_aggregates(split_case):
    aggregate, folder = split_case
    ids = [vid(i) for i in (5, 6, 7, 8)]
    group_aggregate = agg.aggregate(folder, only=ids)
    group = {"token": "cuts.per_minute", "side": "upper", "videos": 4}
    identity = identity_of(group_aggregate, group)
    assert identity["tokens"]["cuts.per_minute"]["value"] == 9.24 and chk.check_json(identity, aggregate, SPEC, group_aggregate) == []
    assert has(chk.check_json(identity, aggregate, SPEC), "--group-aggregate was not given")
    assert has(chk.check_json(identity_of(group_aggregate), aggregate, SPEC, group_aggregate), "names no group")
    assert has(chk.check_json(identity, group_aggregate, SPEC, group_aggregate), "must be the run on every video")
    assert has(chk.check_json(identity_of(group_aggregate, {**group, "side": "lower"}), aggregate, SPEC, group_aggregate), "not exactly the videos of the chosen side")
    assert has(chk.check_json(identity_of(group_aggregate, {**group, "videos": 8}), aggregate, SPEC, group_aggregate), "group videos")
    assert has(chk.check_json(identity_of(group_aggregate, {**group, "side": "middle"}), aggregate, SPEC, group_aggregate), "side is not")
    assert has(chk.check_json(identity_of(group_aggregate, {**group, "token": "speech.wpm"}), aggregate, SPEC, group_aggregate), "had no split")
    assert has(chk.check_json(identity_of(group_aggregate, {"token": "cuts.per_minute"}), aggregate, SPEC, group_aggregate), "group is not null")
    other = agg.aggregate(folder, only=[vid(i) for i in (1, 2, 3, 4)])
    assert has(chk.check_json(identity, aggregate, SPEC, other), "not exactly the videos")


def test_a_chosen_group_of_two_videos_is_all_unknown(split_case):
    _, folder = split_case
    two = agg.aggregate(folder, only=[vid(1), vid(2)])
    assert all(t["status"] == "unknown" for t in two["tokens"].values())
    assert all(chk.expected_token(t)["status"] == "unknown" for t in two["tokens"].values())


def test_every_figure_of_the_document_cites_its_key(good):
    aggregate, identity, doc = good
    assert chk.check_doc(doc, identity, aggregate) == []
    p = lambda text: chk.check_doc(text, identity, aggregate)
    assert has(p(doc.replace(" (cuts.per_minute, reference, n=4)", " cuts a minute")), "figure with no citation")
    assert has(p(doc.replace("- cuts.per_minute: 4.0 (", "- cuts.per_minute: 5.0 (")), "cuts.per_minute is 5.0 here, 4.0 in the JSON")
    assert has(p(doc.replace("(speech.wpm, reference", "(speech.wpm, own")), "source is own")
    assert has(p(doc.replace("(speech.wpm, reference, n=4", "(speech.wpm, reference, n=3")), "n is 3")
    assert has(p(doc.replace("(speech.wpm,", "(speech.fast,")), "not a token")
    assert has(p(doc.replace("- zoom.events: unknown, too few videos", "- zoom.events: 3 (zoom.events, reference, n=4)")), "zoom.events, which is unknown")
    assert has(p(doc.replace("- speech.wpm: 179.0 (", "- speech.wpm: (")), "no figure before")


def test_every_figure_of_a_line_is_tied_to_a_citation(good):
    aggregate, identity, doc = good
    p = lambda text: chk.check_doc(text, identity, aggregate)
    assert has(p(doc.replace("- cuts.per_minute: 4.0 (", "- cuts.per_minute: 30, that is 4.0 (")), "more than one figure")
    assert has(p(doc.replace("## Hook", "- Use about 30cpm\n\n## Hook")), "figure with no citation")
    assert has(p(doc.replace("## Hook", "- Cuts a minute: 4.0 (cuts.per_minute, reference, n=4) and 12 more\n\n## Hook")), "figure with no citation")
    assert has(p(doc.replace("## Sources", "## Summary\nCut 30 times a minute.\n\n## Sources")), "not one of the template's")
    assert has(p(doc.replace("## Sources", "```\n99 cuts\n```\n\n## Sources")), "code fence")


def test_the_identity_citation_exempts_a_line_of_colours_and_fonts(good):
    aggregate, identity, doc = good
    assert "#000000, display font Inter 600 (docs/brand/identity.md, line 7)" in doc
    assert chk.check_doc(doc, identity, aggregate) == []
    bare = doc.replace(" (docs/brand/identity.md, line 7)", "")
    assert has(chk.check_doc(bare, identity, aggregate), "figure with no citation")
    assert has(chk.check_doc(doc.replace("line 7", "somewhere"), identity, aggregate), "figure with no citation")


def test_a_yes_or_no_token_is_written_k_of_n(good):
    aggregate, identity, doc = good
    assert "- format.hook.question: 1 of 4 (format.hook.question, reference, n=4)" in doc
    p = lambda text: chk.check_doc(text, identity, aggregate)
    assert has(p(doc.replace("1 of 4 (format.hook.question", "1 (format.hook.question")), 'with "of" in the document\'s language')
    assert has(p(doc.replace("1 of 4 (format.hook.question", "2 of 4 (format.hook.question")), "`1` and `4`")


def test_the_yes_or_no_form_takes_the_language_of_the_request(good):
    aggregate, identity, doc = good
    p = lambda text: chk.check_doc(text, identity, aggregate)
    base = "1 of 4 (format.hook.question"
    for ok in ("1 de 4 (format.hook.question", "1 de 4 videos (format.hook.question", "1 de 4 vídeos (format.hook.question", "1/4 (format.hook.question",
               "1 / 4 videos (format.hook.question", "1 sur 4 (format.hook.question"):
        assert p(doc.replace(base, ok)) == [], ok
    for bad in ("1 de 5 (format.hook.question", "2 de 4 (format.hook.question", "one of four (format.hook.question", "1 de 4 videos now (format.hook.question",
                "1 abcdefg 4 (format.hook.question", "1 de 4 vid3os (format.hook.question"):
        assert has(p(doc.replace(base, bad)), "format.hook.question is a yes-or-no token"), bad


def test_the_reason_of_an_unknown_line_may_hold_three_and_the_tokens_own_n(good):
    aggregate, identity, doc = good
    aggregate = copy.deepcopy(aggregate)
    aggregate["tokens"]["zoom.events"]["n"] = 2
    line = "- zoom.events: unknown, too few videos"
    assert line in doc
    p = lambda text: chk.check_doc(text, identity, aggregate)
    for ok in ("- zoom.events: unknown, fewer than three videos carry it", "- zoom.events: unknown, fewer than 3 videos carry it (2 do)",
               "- zoom.events: unknown, fewer than 3 videos carry it, only 2 have it"):
        assert p(doc.replace(line, ok)) == [], ok
    for bad in ("- zoom.events: unknown, fewer than 4.2 videos carry it", "- zoom.events: unknown, fewer than 3 videos carry it, only 5 have it",
                "- unknown token: fewer than 3 videos carry it", "- cuts.per_minute: unknown, fewer than 3 videos carry it"):
        assert has(p(doc.replace(line, bad)), "figure with no citation"), bad


def test_the_identity_citation_takes_a_line_or_a_range_of_lines(good):
    aggregate, identity, doc = good
    p = lambda text: chk.check_doc(text, identity, aggregate)
    cited = "- Primary #000000, display font Inter 600 (docs/brand/identity.md, line 7)"
    assert cited in doc
    assert p(doc.replace("line 7)", "lines 22 to 24)")) == []
    assert p(doc.replace("line 7)", "line 22)")) == []
    for bad in ("lines 22 24)", "lines 22-24)", "line 22 to 24)", "lines 22 to)", "lines to 24)"):
        assert p(doc.replace("line 7)", bad)), bad
    assert has(p(doc.replace(" (docs/brand/identity.md, line 7)", "")), "figure with no citation")
    # Today's behaviour, kept: a line of hex codes alone, with no citation, holds no figure for the check to refuse.
    assert p(doc.replace(cited, "- Primary #1F6F5C and accent #E0A526")) == []


def test_a_measured_token_must_be_stated(good):
    aggregate, identity, doc = good
    gone = "\n".join(l for l in doc.splitlines() if not l.startswith("- motion.energy_mean"))
    assert has(chk.check_doc(gone, identity, aggregate), "motion.energy_mean is not stated")


def test_the_sections_the_readiness_and_the_source_counts_are_checked(good):
    aggregate, identity, doc = good
    p = lambda text: chk.check_doc(text, identity, aggregate)
    assert has(p(doc.replace("## Colour", "## Palette")), "no section Colour")
    assert has(p(doc.replace("Reference videos: 4", "Reference videos: 3")), "says 3 reference videos, the JSON says 4")
    assert has(p(doc.replace("Own videos: 0", "Own: 0")), "no line `Own videos")
    assert has(p(doc.replace("- Ready: yes\n", "")), "no line `Ready")


def test_figures_in_sources_and_assumptions_and_the_header_are_free(good):
    aggregate, identity, doc = good
    free = doc.replace("## Assumptions\nnone\n", "## Assumptions\nAssumption: the 2026 refs are the latest 5.\n").replace("Own videos: 0", "Own videos: 0\nRun again after about 5 published videos.")
    assert chk.check_doc(free, identity, aggregate) == []


def test_a_negative_level_is_a_figure_and_a_wrong_sign_is_caught(tmp_path):
    for i in range(4):
        write(tmp_path / "facts", vid(i + 1), "reference", audio__bed_db_under_voice=-31.5)
    aggregate = agg.aggregate(tmp_path / "facts")
    identity = identity_of(aggregate)
    assert identity["tokens"]["audio.bed_db_under_voice"]["value"] == -31.5
    doc = doc_of(identity, aggregate)
    assert "-31.5 (audio.bed_db_under_voice, reference, n=4)" in doc
    assert chk.check_json(identity, aggregate, SPEC) == [] and chk.check_doc(doc, identity, aggregate) == []
    wrong = doc.replace("-31.5 (audio.bed_db_under_voice", "31.5 (audio.bed_db_under_voice")
    assert has(chk.check_doc(wrong, identity, aggregate), "audio.bed_db_under_voice is 31.5 here, -31.5 in the JSON")


def test_the_sound_section_is_required_and_sits_in_the_template():
    assert "Sound" in chk.FAMILIES and chk.FAMILIES.index("Sound") == chk.FAMILIES.index("Colour") + 1
    template = (Path(__file__).resolve().parents[2] / "assets" / "video-identity.template.md").read_text(encoding="utf-8")
    assert "## Sound" in template and all(t["key"] in template for t in SPEC["tokens"] if t["key"].startswith("audio."))
    assert template.index("## Colour") < template.index("## Sound") < template.index("## Length")
