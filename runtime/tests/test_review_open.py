"""The card of a pull request says what the review of the work left open (review-open): how many points, and each one shortly, read by code from the
review's own file. Offline, on the stand-in tree of test_send_back.py; every name is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_review_open.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_effects import CODE
from test_send_back import IMPLEMENT, flow_of, go, opened, release_all, repairing, reviews, start, tasks, tree  # noqa: F401  (tree: the fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")
review_open = st.load("review_open")
effect_pull_request = st.load("effect_pull_request")

HEAD = "| # | Severity | Perspective | Location | Evidence | Problem and impact | Fix |\n|---|----------|---|---|---|---|---|\n"


def row(n, severity="medium", where="src/app.py:1", what="the empty group is not shown", evidence="`v1`") -> str:
    return f"| {n} | {severity} | tests | {where} | {evidence} | {what} | show it |"


def review(rows: list, verdict: str = "approve with changes") -> str:
    return "# Code review: change\n\n## Findings\n" + HEAD + "".join(r + "\n" for r in rows) + f"\n## Verdict\n{verdict}\n\nConditions: none\n"


def card(tree, text: str, language: str = "en", mode: str = "autonomous") -> dict:  # noqa: F811
    """The card of the pull request of a request whose review wrote `text`."""
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    reviews(tree, 1, text)
    path, _request = start(tree, flow_of(tree, "fix-bug", gate=True), mode, code=CODE, language=language)
    if mode == "supervised":
        release_all(path)
    go(path)
    found = [i for i in opened(path) if i["kind"] == "effect"]
    assert len(found) == 1, [(i["kind"], i["title"]) for i in opened(path)]
    return found[0]


def document(item: dict) -> dict:
    return json.loads(Path(item["payload"]["effect_file"]).read_text())


def test_the_card_says_how_many_points_the_review_left_open_and_names_them(tree):  # noqa: F811
    item = card(tree, review([row(n, "medium" if n < 9 else "low", f"src/app.py:{n}") for n in range(1, 13)]))
    note = phrases.en("REVIEW_LEFT_OPEN").format(count="12")
    assert item["body"].startswith(note + "\n\n") and item["payload"]["notes"] == [["REVIEW_LEFT_OPEN", {"count": "12"}]]
    listed = item["body"].split("Left open by the review (12):\n")[1].split("\n\n")[0].split("\n")
    assert listed[0] == "- 1 (medium) src/app.py:1: the empty group is not shown" and listed[9].startswith("- 10 (low)") and listed[10:] == ["- and 2 more"]
    assert item["body"].index("Left open by the review") < item["body"].index("Repository:"), "it is read before the text of the pull request"
    assert document(item)["review_left"]["open"] == 12, "the hash of the yes covers it"


def test_the_card_says_it_in_the_language_of_the_person(tree):  # noqa: F811
    item = card(tree, review([row(1)]), language="pt-BR")
    said = refusal_note.decision(item, {"language": "pt-BR"}, "pt-BR")["body"]
    assert said.startswith(phrases.text("REVIEW_LEFT_OPEN", {"language": "pt-BR"}, count="1") + "\n\n")
    assert "- 1 (medium) src/app.py:1" in said and phrases.en("REVIEW_LEFT_OPEN").format(count="1") not in said


def test_a_review_that_leaves_nothing_open_changes_no_card(tree):  # noqa: F811
    item = card(tree, review([], "approve"))
    assert "review_left" not in document(item) and "notes" not in item["payload"] and "review" not in item["body"].split("Repository:")[0]


def test_a_review_let_pass_by_the_person_says_what_it_asked_for(tree):  # noqa: F811
    item = card(tree, review([row(1, "blocking"), row(2)], "request changes"), mode="supervised")
    assert "- 1 (blocking) src/app.py:1" in item["body"] and document(item)["review_left"]["open"] == 2


def test_what_the_repair_closed_is_not_said_to_be_open(tree):  # noqa: F811
    path, _request = repairing(tree, gate=True, code=CODE)
    reviews(tree, 1, review([row(1, "high"), row(2, "high"), row(3)], "request changes"))
    reviews(tree, 2, review([row(1, "low", "src/app.py:2", "a name is unclear")]))
    go(path)
    item = next(i for i in opened(path) if i["kind"] == "effect")
    assert document(item)["review_left"] == {"open": 1, "points": [{"number": "1", "severity": "low", "where": "src/app.py:2", "what": "a name is unclear"}]}


FILE = "docs/engineering/reviews/change.md"


def test_a_review_whose_points_cannot_be_read_names_its_file(tree):  # noqa: F811
    item = card(tree, "# Code review: change\n\n## Findings\nThree things are left, see the reply.\n\n## Verdict\napprove with changes\n", language="pt-BR")
    assert item["body"].startswith(phrases.en("REVIEW_LEFT_NOT_READ").format(file=FILE) + "\n\n")
    assert document(item)["review_left"] == {"open": 0, "points": [], "unread": FILE}
    said = refusal_note.decision(item, {"language": "pt-BR"}, "pt-BR")["body"]
    assert said.startswith(phrases.text("REVIEW_LEFT_NOT_READ", {"language": "pt-BR"}, file=FILE) + "\n\n")


def test_a_review_read_in_part_says_both(tree):  # noqa: F811
    item = card(tree, review([row(1)]).replace("\n## Verdict", "\n| File | Problem |\n|---|---|\n| src/app.py | another |\n\n## Verdict"))
    assert [n[0] for n in item["payload"]["notes"]] == ["REVIEW_LEFT_OPEN", "REVIEW_LEFT_NOT_READ"]
    assert document(item)["review_left"]["unread"] == FILE and "- 1 (medium) src/app.py:1" in item["body"]


def test_an_approval_whose_table_is_not_in_the_form_is_not_said_to_be_clean(tree):  # noqa: F811
    item = card(tree, review([row(1, "high")], "approve").replace("## Findings", "## Achados"))
    assert [n[0] for n in item["payload"]["notes"]] == ["REVIEW_LEFT_NOT_READ"]


def test_a_review_recorded_before_this_says_that_it_was_not_read(tree):  # noqa: F811
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    path, request = start(tree, flow_of(tree, "fix-bug"), "autonomous")
    reviews(tree, 1, review([row(1)]))
    go(path)
    ctx, rows = ops_core.context(path), tasks(path, request)
    task = rows["review"]
    assert review_open.left(ctx, task)["review_left"]["open"] == 1
    for verdict in ("approve with changes", "approve"):      # the folder: the name of the file is not known
        ctx["conn"].execute("UPDATE pending_decisions SET payload = ? WHERE task_id = ?", (json.dumps({"verdict": verdict}), task["id"]))
        ctx["conn"].commit()
        assert review_open.left(ctx, task)["review_left"] == {"open": 0, "points": [], "unread": "docs/engineering/reviews/"}


# --- the reading of a table ---


def read(*texts: str) -> dict:
    return review_open.read([f"r{n}.md" for n in range(1, len(texts) + 1)], list(texts))


def points(*rows: str) -> list:
    return read(review(list(rows)))["points"]


def test_a_bar_inside_a_cell_does_not_move_the_others():
    assert points(row(1, evidence="`a: str \\| None`", what="a \\| b fails"))[0]["what"] == "a | b fails"
    assert points(row(1, evidence="`a | b`"))[0] == {"number": "1", "severity": "medium", "where": "src/app.py:1", "what": ""}


def test_only_the_rows_of_the_findings_table_are_points():
    text = review([row(1, "**High**"), row("-", "none", "", ""), row("", "", "", "")]).replace(
        "\n## Verdict", "\nThe fix of 1 was tried.\n\n```text\n" + row(8) + "\n```\n\n## Checked\n" + HEAD + row(9) + "\n\n## Verdict")
    found = read(text)
    assert found["open"] == 1 and found["points"][0]["severity"] == "high" and found["unread"] == []


HIGH = row(1, "high")
BODY = "## Findings\n" + HEAD + HIGH + "\n"


@pytest.mark.parametrize("section", [
    BODY.replace("## Findings", "## Findings:"), BODY.replace("## Findings", "## Findings (2)"), BODY.replace("## Findings", "### Findings"),
    BODY.replace("## Findings", "## Achados"), BODY.replace("Location", "File"), BODY.replace("Severity", "Level"),
    "## Findings\n- high, src/app.py:1: the empty group is not shown\n", "## Findings\n1. No check of the empty group, src/app.py:1\n",
    "## Findings\nNothing checks the empty group.\n", "## Findings\nNo findings but one: the empty group (src/app.py:1).\n",
    BODY.replace("\n| ", "\n").replace(" |\n", "\n"), "```text\nout\n\n" + BODY, "## Findings\n```text\n" + HEAD + HIGH + "\n```\n",
    "## Findings\n```text\n" + HEAD + HIGH + "\n", "## Findings\n### High\nthe empty group is not shown\n",
    "## Findings\n" + HEAD + "| 1 | | tests | | `v1` | the empty group is not shown | show it |\n",
    "## Findings\nNo findings. The change is small and tested.\n", "## Findings\nNo issues found, but the export loses data on an empty list.\n",
    "## Findings\nNo findings. One concern: an empty password signs in.\n"])
def test_an_approval_is_never_said_to_leave_nothing_when_a_finding_was_not_read(section):
    found = read(f"# Code review: change\n\n{section}\n## Verdict\napprove\n")
    assert found == {"open": 0, "points": [], "unread": ["r1.md"]}


def test_a_heading_of_a_column_in_bold_is_read():
    assert read(review([HIGH], "approve").replace("Severity", "**Severity**"))["open"] == 1


@pytest.mark.parametrize("section", ["", HEAD, HEAD + row("-", "none", "-", "none") + "\n", "none\n", "None.\n", "- none\n", "No findings.\n", "**No findings.**\n", "Nenhum achado.\n",
                                     "n/a\n", "No findings at any severity.\n",
                                     "No blocking, high, medium or low findings.\n", "There are no findings.\n", "Não há achados.\n", "(none)\n", "none\n---\n"])      # validate: allow english-only -- a word of a Portuguese review that the code must recognise
def test_an_approval_with_nothing_open_stays_silent(section):
    assert read(f"# Code review: change\n\n## Findings\n{section}\n## Verdict\napprove\n") == {"open": 0, "points": [], "unread": []}
    assert read(f"# Code review: change\n\n## Findings\n{section}\n## Verdict\napprove with changes\n")["unread"] == ["r1.md"], "it says that something is open"


def test_each_file_answers_for_itself():
    bad, clean = review([HIGH], "approve").replace("## Findings", "## Achados"), review([], "approve")
    assert read(bad, review([row(2)])) == {"open": 1, "points": points(row(2)), "unread": ["r1.md"]}
    assert read(clean, review([row(2)]))["unread"] == [] and read(review([row(1)]), review([row(1)]))["open"] == 2
    assert read() == {"open": 0, "points": [], "unread": [""]}, "the run wrote no review"


def test_a_row_with_a_place_and_no_severity_is_a_point():
    assert points(row(1, ""))[0] == {"number": "1", "severity": "", "where": "src/app.py:1", "what": "the empty group is not shown"}


@pytest.mark.parametrize("between", ["", "\n", "\nAnd two small ones:\n\n", "\n### Low\n\n"])
def test_a_second_table_is_read_by_its_own_header(between):
    second = "| Severity | Location | # | Problem |\n|---|---|---|---|\n| low | src/b.py:2 | 2 | a name is unclear |"
    found = read(review([row(1), *([between] if between.strip() else [""] if between else []), second]))
    assert found["open"] == 2 and found["points"][1] == {"number": "2", "severity": "low", "where": "src/b.py:2", "what": "a name is unclear"}
    assert found["unread"] == []


def test_a_point_in_words_under_the_table_is_said_to_be_unread():
    assert read(review([row(1), "", "- high, src/b.py:9: the save is lost"]))["unread"] == ["r1.md"]


def test_a_cell_is_data_it_is_cut_and_what_should_not_be_seen_is_left_out():
    long = points(row(1, what="word " * 100))[0]["what"]
    assert len(long) <= review_open.TEXT_MAX + 3 and long.endswith("word...")
    assert points(row(1, what="turned \u202e over"))[0]["what"] == ""
    assert points(row(1, what="the key " + "ghp_" + "a1B2" * 9 + " is there"))[0]["what"] == ""
    assert len(read(review([row(n) for n in range(40)]))["points"]) == review_open.SHOWN


def test_no_other_note_is_said_on_an_approval():
    for notes in ([["RUN_FILES_NOT_SEEN", {}]], [["REVIEW_LEFT_OPEN", {"count": "1"}], ["RUN_FILES_NOT_SEEN", {}]], [["REVIEW_LEFT_OPEN", {}]], [[]]):
        item = {"kind": "effect", "body": "text", "payload": {"notes": notes}}
        assert refusal_note.decision(item, {"language": "pt-BR"}, "pt-BR") == item
