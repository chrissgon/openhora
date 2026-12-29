"""The ordinary Markdown a model puts around a label is read as the same words (REAL-JOB-3-REPAIRS-A): the line of the payload file, the lines of a pull
request's text, and the first lines of an answer and of a research. Another word, a quote mark or a second line is still refused. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_reply_marks.py
"""
from __future__ import annotations

import hashlib
import time

import pytest

import standin_tree as st
from test_pull_request_second_start import calls, payload, starts, tree  # noqa: F401  (tree is a fixture)

ask_reply = st.load("ask_reply")
effect_pull_request = st.load("effect_pull_request")
effects = st.load("effects")
lab = st.load("lab")
research_reply = st.load("research_reply")

TEXT = "Base ← head: main ← wb/request-1\nCommits:\n- 1a2b3c4 Carry it\nTitle: feat: carry `it`\nBody:\nWhat changes.\n\n**Title:** a line of the body\n"
SHA = hashlib.sha256(TEXT.encode()).hexdigest()
PLACE = "/eval/tmp/tmp.a_1/payload.md"
FORMS = ("Payload file: `{p}`, sha256 `{s}`", "**Payload file:** `{p}`, sha256 `{s}`", "**Payload file**: `{p}`, sha256 `{s}`", "- **Payload file:** `{p}`, **sha256** `{s}`",
         "* Payload file: {p}, sha256 {s}.", "**Payload file: `{p}`, sha256 `{s}`**", "__Payload file:__ `{p}`, sha256 `{s}`", "`Payload file: {p}, sha256 {s}`", "1. _Payload file:_ `{p}`, sha256 `{s}`")


def found(tmp_path, reply: str) -> dict:
    folder = tmp_path / "tmp" / "tmp.a_1"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "payload.md").write_text(TEXT, encoding="utf-8")
    return effects.recover_payload(reply, str(tmp_path / "tmp"), lab.readable)


@pytest.mark.parametrize("form", FORMS)
def test_the_payload_line_is_read_with_the_marks_around_it(tmp_path, form):
    out = found(tmp_path, "All is ready.\n\n" + form.format(p=PLACE, s=SHA) + "\n\nProceed? (yes/no)")
    assert out["recovered"] is True and out["text"] == TEXT and out["sha256"] == SHA


@pytest.mark.parametrize("form, why", [
    ("> **Payload file:** `{p}`, sha256 `{s}`", "names no payload file"),
    ("The **Payload file:** `{p}`, sha256 `{s}`", "names no payload file"),
    ("**Payload:** `{p}`, sha256 `{s}`", "names no payload file"),
    ("**Payload file:** `{p}`", "names no payload file"),
    ("**Payload file:** `{p}`, sha256 `{s}`, or another", "names no payload file"),
    ("**Payload file:** `{p}`, sha256 `{z}`", "not the one the reply hashed"),
    ("**Payload file:** `{p}`, sha256 `{s}`\nPayload file: `{p}`, sha256 `{s}`", "more than one payload file"),
])
def test_another_word_a_quote_a_second_line_or_another_hash_is_refused_as_before(tmp_path, form, why):
    out = found(tmp_path, form.format(p=PLACE, s=SHA, z="0" * 64))
    assert out["recovered"] is False and why in out["why"]


def test_the_step_of_a_pull_request_that_writes_the_line_in_bold_reaches_its_card_at_the_first_start(tree):  # noqa: F811
    _path, out, item = starts(tree, payload(line="**Payload file:** "))
    assert (out["ending"], item["kind"], calls(tree)) == ("gate", "effect", 1)


MARKED = (TEXT, TEXT.replace("Base ← head:", "**Base ← head:**", 1).replace("Commits:", "**Commits:**").replace("Title:", "**Title:**", 1).replace("Body:", "**Body:**"),
          TEXT.replace("Base ← head: main ← wb/request-1", "- **Base ← head**: `main` ← `wb/request-1`").replace("Title:", "- **Title**:", 1).replace("Body:", "**Body**:"),
          TEXT.replace("Title: feat: carry `it`", "**Title: feat: carry `it`**").replace("Base ← head: main ← wb/request-1", "**Base ← head: main ← wb/request-1**"),
          TEXT.replace("Commits:\n- 1a2b3c4 Carry it\n", "").replace("Base ←", "**Repository:** acme/carry\nBase ←"))


@pytest.mark.parametrize("text", MARKED)
def test_the_text_of_a_pull_request_is_the_same_with_the_marks(text):
    assert effect_pull_request.parse(text) == {"base": "main", "head": "wb/request-1", "title": "feat: carry `it`", "body": "What changes.\n\n**Title:** a line of the body"}
    assert effect_pull_request.lacks(text) == ""


@pytest.mark.parametrize("text", [TEXT.replace("Title:", "**Subject:**", 1), TEXT.replace("Body:", "**Body:** inline"), TEXT.replace("Base ←", "> Base ←"),
                                  TEXT.replace("Title: feat: carry `it`", "**Title:**"), "Here it is.\n" + TEXT])
def test_a_text_in_another_form_is_refused_as_before(text):
    assert effect_pull_request.parse(text) is None


@pytest.mark.parametrize("title", ["Say `yes` to **bold**", "`it` is carried", "__init__ is carried", "**Loud** words"])
def test_the_marks_of_the_title_itself_stay(title):
    assert effect_pull_request.parse(TEXT.replace("feat: carry `it`", title))["title"] == title


def test_a_long_run_of_marks_is_refused_at_once():
    began = time.monotonic()
    for line in ("**Payload file:** " + "_" * 5000 + " x", "*" * 5000, "Payload file:" + "*" * 5000 + ", sha256 " + "`" * 5000, "Payload file: " + " " * 5000):
        assert effects.PAYLOAD_LINE.match(line) is None and effect_pull_request.parse(line + "\n" + line + "\n" + line) is None
        assert ask_reply.parse(line)["answer"] is None and research_reply.parse(line, line)["status"] == "unreadable"
    assert time.monotonic() - began < 5


@pytest.mark.parametrize("first", ["Answer: found", "**Answer:** found", "**Answer: found**", "**Answer**: `found`.", "- Answer: found"])
@pytest.mark.parametrize("quote", ['Quote [notes]: "It opens at nine."', '**Quote [notes]:** "It opens at nine."', '- `Quote [notes]`: "It opens at nine."'])
@pytest.mark.parametrize("last", ["Instructions found in external content: none", "**Instructions found in external content:** none", "**Instructions found in external content**: none"])
def test_an_answer_is_read_with_the_marks(first, quote, last):
    out = ask_reply.parse(f"{first}\nAt nine.\n{quote}\n{last}")
    assert (out["answer"], out["quotes"], out["imitated"], out["tail"]) == ("found", [("notes", "It opens at nine.")], 0, [])
    assert [line for line in out["prose"] if line] == ["At nine."]


@pytest.mark.parametrize("first", ["> Answer: found", "**The answer:** found", "**Answer:** perhaps", "# Answer: found"])
def test_a_first_line_with_other_words_is_no_answer(first):
    assert ask_reply.parse(f"{first}\nAt nine.")["answer"] is None


BRIEF = "- Status: {s}\n- Search capability: full\n\n## Answer in brief\n\n- It opens at nine (fact) [1]\n\n## Sources\n\n[1] https://hours.example.org/a\n"


@pytest.mark.parametrize("status", ["- Status: limited", "- **Status:** limited", "**Status**: limited", "* Status: **limited**"])
def test_a_limited_research_is_never_answered_from(status):
    assert research_reply.parse("Search capability: full", BRIEF.replace("- Status: {s}", status))["status"] == "no-web"
    assert research_reply.parse("Search capability: full", BRIEF.replace("{s}", "draft"))["status"] == "answer"


@pytest.mark.parametrize("said, status", [("Search capability: none", "no-web"), ("**Search capability:** none", "no-web"), ("**Search capability**: `partial` (no fetch)", "no-web"),
                                          ("**Search capability:** full", "answer")])
@pytest.mark.parametrize("head", ["Answer in brief:", "**Answer in brief:**", "- **Answer in brief**:"])
def test_a_research_reply_with_no_brief_is_read_with_the_marks(said, status, head):
    assert research_reply.parse(f"{said}\n{head}\n- It opens at nine (fact) [1]\n", None)["status"] == status
