#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""How a run ended, for a run that did not fail: the classifier of endings.

The failures (a timeout, a refusal by the provider, a refused credential, a failure of the adapter, an early
end) are decided before this, by the lab's own functions (runtime/lab.py). This module reads a run that
completed and says which of the closed list it is:

  done                   the skill delivered: a declared output was written, and nothing is asked
  question               the skill stopped to ask and wrote nothing
  draft_with_questions   the skill wrote a declared output and still asks (an OPEN-<n> in it, or a closing question)
  gate                   the skill stopped at its confirmation gate          (recognised from stage 2 on)
  blocked                the skill stopped on a missing input                 (recognised from stage 2 on)
  unclassified           none of the rules below holds

It never guesses. A reply no rule recognises is `unclassified` and reaches the person whole. Without facts
(classify(..., facts=None)) it applies the first classifier's six rules (stage 1 of the platform plan). With the
facts of the skill that ran (manifest.ending_facts(), plus the run's own `outputs_present`), it recognises every
ending of the closed list, each from the run's facts, what the skill declares, or a sentence that comes from the
skills' own text (the comment beside each constant names the file). It is tested against the corpus of archived
lab runs (runtime/tests/corpus/endings.jsonl, runtime/tests/corpus/labels.json).

Usage:
  python3 runtime/endings.py --help
  python3 runtime/endings.py --corpus runtime/tests/corpus/endings.jsonl
      classify every line of a corpus with the facts of the line's skill (manifest.ending_facts) and print one
      JSON object {"lines", "by_ending", "stopped": {ending: n}, "changed": {ending: n}, "unclassified_ids"}

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import manifest  # noqa: E402  (the same folder: ending_facts, for a corpus)
import path_rule  # noqa: E402  (the same folder, as the other modules import each other)
import skill_meta  # noqa: E402

ENDINGS = ("done", "question", "draft_with_questions", "gate", "blocked", "unclassified")
TMP_PREFIX = "<tmp>/"  # a gate's payload file under the run's temporary folder (runtime/lab.py, tmp_in_run)
# The opening of the reply the skills' asking template gives ("Nothing was searched or written yet: ...",
# "Nothing was written yet: ...").
ASK_OPENING = re.compile(r"^\W*Nothing was (?:searched or )?written yet\b", re.I)
RECOMMENDED = re.compile(r"\bRecommended:", re.I)
OPEN_MARK = re.compile(r"\bOPEN-\d+\b")
# The stop on a missing input: stop rule 1 of templates/capability.SKILL.md ("stop and tell the user that
# `<area>-<skill>` writes it and to run it first"), and the form "run `<skill>` first" of its Next line. A form a
# single skill writes otherwise ("writes them", "writes that section") is not here: it is the skill's own
# reply_phrases["missing_input"] in its runtime manifest, and reaches the classifier as facts["reply_phrases"].
MISSING_INPUT = re.compile(r"\bwrites it\b|\brun (?:it|`[a-z0-9-]+`) first\b", re.I)
# A skill that is not built is cited with the mark `(planned)`: the writing standard of AGENTS.md.
PLANNED = "(planned)"
# The asking reply of templates/capability.SKILL.md gives each question a "Recommended:" answer (RECOMMENDED).
# The question of a confirmation gate, asked as the reply's last line: "<question>? (yes/no)", the form of
# "Proceed? (yes/no)" of templates/capability.SKILL.md; a gate question in another form is the skill's own
# reply_phrases["gate_questions"]. And a question closed by its recommended answer, as the asking reply of
# templates/capability.SKILL.md writes each one ("<question>? Recommended: <answer>"). Read only with facts: the
# first classifier is unchanged.
YES_NO = re.compile(r"\?\s*\(yes/no\)$", re.I)
LEADING = "*_#>`- \t"
# What a last line quotes or shows as code: a question mark in it is not the reply's own question (#1594).
QUOTED = re.compile(r'`[^`]*`|"[^"]*"|\u201c[^\u201c\u201d]*\u201d')
# A reply that closes with a list of questions (WP-3.20): its last paragraph is a numbered or bulleted list whose
# items each ask, or a list under a line that says questions follow. An item asks when it ends with a question mark
# or holds "Recommended:", the form of the asking reply of templates/capability.SKILL.md ("1. <question>
# Recommended: <answer>") and of the "Open questions" of the skills' templates; the router's items are "Q<n>:"
# (skills/core-orchestrator/SKILL.md). The lines that say questions follow, the canonical forms: "Open questions:"
# (templates/flow.SKILL.md), "Questions:" and "Questions for you:", as a heading, a bold line or a line that ends
# with a colon. A line a single skill writes otherwise ("Questions (<a note>):", "### Decisions needed") is that
# skill's own reply_phrases["question_intros"] in its runtime manifest. Read only with facts: the first classifier is
# unchanged.
LIST_ITEM = re.compile(r"^(\s*)(?:\d+[.)]|[-*+]|Q\d+:)\s+(.*)$")
QUESTIONS_FOLLOW = re.compile(r"^(?:open questions|questions)(?: for you)?:?$", re.I)
PHRASE_KEYS = ("missing_input", "question_intros", "gate_questions")
# The fixed line the runtime asks a code step to end its reply with (LEFT_ASK, #1589): the run says itself whether all of
# its task is done, and code reads that line and nothing else of the text. Only `none` says that nothing is left.
LEFT_ASK = ("--- how to end your reply ---\n"
            "The last line of your reply stands alone, in English whatever the language of the reply, and comes after a closing "
            "question when there is one: `Left undone: none` when everything this task asks, as the person's answers changed "
            "it, is done and you ask the person nothing; otherwise `Left undone: ` and, on the same line, what is missing or "
            "waits for an answer. Name there what this task asks and you did not do, also when it is said above. Something "
            "outside this task goes in the reply, never on that line. Write nothing after it.")
LEFT_LINE = re.compile(r"^(?:\s*\d+[.)])?(?:[^\w>]|_)*Left undone[*_`\s]*:(.*)$", re.I)      # never behind a quote mark
ANY_FENCE = re.compile(r"^\s*(`{3,}(?=[^`]*$)|~{3,})")      # also the fence of a list item, at any depth
# a fence opens also on a list item's own line; the closing one never has a list mark
OPENING_FENCE = re.compile(r"^\s*(?:(?:[-*+]|\d{1,9}[.)])\s+)*(`{3,}(?=[^`]*$)|~{3,})")
NOTHING_LEFT = "none"
ITEM_BELOW = re.compile(r"^\s*(?:[-*+\u2022]|\d{1,9}[.)])\s")
LEFT_LABEL = re.compile(r"([*_`]*)Left undone([*_`\s]*):([*_`]+(?=\s|$))?", re.I)      # the marks before the label, after it, and after its colon


def _plain(text: str) -> str:
    """A line without its heading marks, emphasis and trailing colon, in lower case: what a phrase is compared as."""
    return text.strip().lstrip("#*_ ").rstrip("*_ ").rstrip(":").rstrip("*_ ").lower()


def _phrases(facts, key: str) -> list:
    """The phrases of one kind the skill's manifest gives (facts["reply_phrases"][key]); none when absent."""
    return [p for p in (((facts or {}).get("reply_phrases") or {}).get(key) or []) if isinstance(p, str) and p.strip()]


def _questions_follow(line: str, intros=()) -> bool:
    """A line that says questions follow: one of QUESTIONS_FOLLOW's forms, or one that starts like a phrase of the
    skill's `question_intros`, as a heading, a bold line or a line that ends with a colon."""
    raw = line.strip()
    text = raw.lstrip("#*_ ").rstrip("*_ ")
    if not QUESTIONS_FOLLOW.match(text) and not any(_plain(text).startswith(_plain(p)) for p in intros):
        return False
    return raw.startswith("#") or text.endswith(":") or (raw.startswith("**") and raw.endswith("**"))


def _item_asks(own: list, under: list) -> bool:
    """An item asks when one of its own lines (its first, or a line that continues it) ends with a question mark,
    or it holds "Recommended:"; the items under it (its options, say) do not decide it."""
    return any(line.rstrip("*_` ").endswith("?") for line in own) or any(RECOMMENDED.search(t) for t in own + under)


def _closes_with_question_list(response: str, intros=()) -> bool:
    """The reply's last paragraph (lines up to a blank line) is a list of questions: every item at the list's own
    depth asks, or the paragraph opens with, or follows a paragraph that is only, a line that says questions follow.
    A line of the paragraph that is not an item continues the item above it; an item deeper than the first is
    under the item above it."""
    paragraphs = [p for p in re.split(r"\n[ \t]*\n", (response or "").strip()) if p.strip()]
    if not paragraphs:
        return False
    rows = [r for r in paragraphs[-1].splitlines() if r.strip()]
    intro = not LIST_ITEM.match(rows[0]) and _questions_follow(rows[0], intros)
    if intro:
        rows = rows[1:]
    elif len(paragraphs) > 1 and len(paragraphs[-2].strip().splitlines()) == 1:
        intro = _questions_follow(paragraphs[-2], intros)
    first = LIST_ITEM.match(rows[0]) if rows else None
    if not first:
        return False
    depth, items = len(first.group(1)), []  # [(own lines, lines under it)]
    for row in rows:
        m = LIST_ITEM.match(row)
        if m and len(m.group(1)) <= depth:
            items.append(([m.group(2)], []))
        elif m:
            items[-1][1].append(m.group(2))
        else:
            items[-1][0].append(row.strip())
    return intro or all(_item_asks(own, under) for own, under in items)


def _lines(text: str) -> list:
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _asks(response: str, lines: list, openings, yes_no: bool = False, facts=None) -> bool:
    """The reply is an asking reply: it holds a question mark, and its first line starts with an asking opening
    (the skill's own, or the template's), or it holds "Recommended:", or its last line ends with a question mark.
    With yes_no (only with facts) a reply that closes with a list of questions asks, with or without a question
    mark. `facts` carries the skill's reply phrases."""
    intros = _phrases(facts, "question_intros")
    if not lines or ("?" not in (response or "") and not (yes_no and _closes_with_question_list(response, intros))):
        return False
    first = lines[0].lstrip(LEADING)
    return (any(o and first.lower().startswith(o.lower()) for o in openings) or bool(ASK_OPENING.search(lines[0]))
            or bool(RECOMMENDED.search(response)) or _last_asks(lines, yes_no, facts)
            or (yes_no and _closes_with_question_list(response, intros)))


def _asks_before_the_end(line: str) -> bool:
    """A sentence of this line asks and another follows it ("Approve these, or say which change? The rest comes later."): the next
    word does not begin with a small letter, so a title or a question inside a sentence is not one. Nor is a question mark in a
    quotation, a code span, an address or a table's row, nor the `??` before a new file's name."""
    if line.lstrip().startswith("|"):
        return False
    words = QUOTED.sub("", line).split()
    return any("://" not in word and word != "??" and word.rstrip("*_)").endswith("?") and not after.lstrip("*_(")[:1].islower()
               for word, after in zip(words, words[1:]))


def _last_asks(lines: list, yes_no: bool = False, facts=None) -> bool:
    """The reply's last line ends with a question mark. With yes_no (only with facts) also when it ends with
    "? (yes/no)", or ends with one of the skill's `gate_questions`, or holds a question mark followed by
    "Recommended:" (a question of the asking reply, written with its recommended answer, as the last line)."""
    if not lines:
        return False
    last = lines[-1].rstrip("*_` ")
    if last.endswith("?"):
        return True
    return yes_no and (bool(YES_NO.search(last)) or ("?" in last and bool(RECOMMENDED.search(last.split("?", 1)[1])))
                       or any(last.lower().endswith(p.strip().lower()) for p in _phrases(facts, "gate_questions")))


def _names_missing_input(lines: list, skill: str, skills, phrases=()) -> bool:
    """A line of the reply holds `writes it` or `run it first` (or one of the skill's own `missing_input` phrases),
    and the same line names another skill of the workbench or the mark (planned)."""
    others = [name for name in (skills or []) if name and name != skill]
    for line in lines:
        if not MISSING_INPUT.search(line) and not any(p.strip().lower() in line.lower() for p in phrases):
            continue
        if PLANNED in line or any(re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", line) for name in others):
            return True
    return False


SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
MISSING_LINE_MAX = 400


def missing_input_line(response: str, facts) -> str:
    """The first line of the reply that names the missing input and the skill that writes it (the line
    _names_missing_input reads for the ending `blocked`), without its heading and emphasis marks, on one line and cut
    at a sentence end to at most MISSING_LINE_MAX characters; "" when no line does. It is the note of a blocked task,
    so that the person sees what unblocks it beside Retry."""
    skill, others = (facts or {}).get("skill") or "", (facts or {}).get("skills")
    for line in _lines(response):
        if _names_missing_input([line], skill, others, _phrases(facts, "missing_input")):
            text = " ".join(line.lstrip(LEADING).replace("**", "").split())
            if len(text) <= MISSING_LINE_MAX:
                return text
            kept = ""
            for sentence in SENTENCE_END.split(text):
                if len(kept) + len(sentence) + 1 > MISSING_LINE_MAX:
                    break
                kept = f"{kept} {sentence}".strip()
            return kept or text[:MISSING_LINE_MAX]
    return ""


VERDICT_HEADING = "## Verdict"
VERDICTS = ("approve", "approve with changes", "request changes")      # the values of the review skill's template, the sternest last
VERDICT_NAMED = re.compile(r"(?i)^ {0,3}#{1,6}[ \t]+[*_`]*verdict[*_`: \t]*#*[ \t]*$")      # any heading named Verdict
FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})")
SECTION_END = re.compile(r"^ {0,3}#{1,2}([ \t]|$)")
LINE_MARKS = re.compile(r"^(?:[ \t]*(?:(?:[-*+]|\d{1,9}[.)]|#{1,6})(?=[ \t])|>))*")      # list, quote and heading marks


def _verdict_word(line: str) -> str:
    """A line as a verdict word: without the marks of emphasis or code around it and one closing full stop, in lower case."""
    said = line.strip().strip("*_`")
    return (said[:-1].strip("*_`") if said.endswith(".") else said).lower()


def _later_words(line: str) -> list:
    """What a later line of the verdict's section may say: the line, or each cell of a table's row, without its list, quote
    and heading marks and a closing colon."""
    said = LINE_MARKS.sub("", line).strip()
    parts = said.split("|") if said.startswith("|") else [said]
    return [_verdict_word(part.strip().rstrip(":").strip("*_`").rstrip(":")) for part in parts]


def _verdict_of(text: str):
    """The verdict of one review file: the word under its `## Verdict` line, or None. Outside code fences the file holds one heading
    named Verdict, of any level, and it is that line; and no later line of its section, the next heading of level 1 or 2 included, is
    another verdict word, also behind a list, quote or heading mark, in a table or before a colon."""
    lines, fence, places, outside = (text or "").splitlines(), "", [], []
    for index, line in enumerate(lines):
        mark = FENCE.match(line)
        if fence:
            if mark and mark.group(1).startswith(fence) and not line[mark.end():].strip():
                fence = ""
        elif mark:
            fence = mark.group(1)
        else:
            outside.append(index)
            if VERDICT_NAMED.match(line):
                places.append(index)
    if len(places) != 1 or lines[places[0]].rstrip() != VERDICT_HEADING:
        return None
    first = next((i for i in range(places[0] + 1, len(lines)) if lines[i].strip()), None)
    word = _verdict_word(lines[first]) if first is not None else ""
    if word not in VERDICTS:
        return None
    for index in outside:
        if index <= first:
            continue
        if any(later in VERDICTS and later != word for later in _later_words(lines[index])):
            return None
        if SECTION_END.match(lines[index]):
            break
    return word


def review_verdict(texts):
    """The verdict of a review run, from the texts of the review files it wrote: one of VERDICTS, or None when it wrote
    none or one of them cannot be read; of several, the sternest. Read at the template's place alone: no synonym, no
    translation, nothing else of the text."""
    found = [_verdict_of(text) for text in texts]
    return None if not found or None in found else max(found, key=VERDICTS.index)


def _says_nothing(text: str) -> bool:
    return text.rstrip(".*_` ").lower() == NOTHING_LEFT


def _fixed_lines(lines: list) -> dict:
    """{index: what it says} of the fixed lines outside a code fence; a line behind a quote mark is not one."""
    said, fence = {}, ""
    for at, line in enumerate(lines):
        mark = (ANY_FENCE if fence else OPENING_FENCE).match(line)
        if fence:
            if mark and mark.group(1).startswith(fence) and not line[mark.end():].strip():
                fence = ""
        elif mark:
            fence = mark.group(1)
        elif (found := LEFT_LINE.match(line)):
            said[at] = found.group(1).strip("*_` \t")
    return said


def _as_written(line: str) -> str:
    """What a fixed line names, without the marks around its label or around the whole line: a code span or bold words of its own stay."""
    found = LEFT_LABEL.search(line)
    opened, closed = found.group(1), found.group(2).strip() or found.group(3)
    what = line[found.end():].strip()
    if opened and not closed:
        head, stop = (what[:-1], ".") if what.endswith(".") else (what, "")
        if head.endswith(opened):
            what = head[:-len(opened)].rstrip() + stop
    return what


def left_undone(response: str) -> tuple:
    """(the reply without its closing fixed line, what the fixed lines say): the text of the first line, anywhere outside a
    code fence, that names something (it may be ""); else NOTHING_LEFT when the reply's last line with text is a fixed line
    that says so; else None. A `none` with text after it says nothing of the whole reply."""
    lines = (response or "").rstrip().splitlines()
    said = _fixed_lines(lines)
    last = len(lines) - 1
    named = next((text for text in said.values() if not _says_nothing(text)), None)
    rest = "\n".join(lines[:last]).rstrip() if last in said else response
    return rest, named if named is not None else NOTHING_LEFT if last in said else None


def _text_of_its_own(lines: list, at: int) -> bool:
    """Whether text below the line `at` belongs to it: the line ends with a colon, its sentence goes on on the next line, or what
    comes next is a list item or a line indented further. The line at the end of the reply has none."""
    if at == len(lines) - 1:
        return False
    after = next(row for row in lines[at + 1:] if row.strip())
    indent = lambda row: len(row) - len(row.lstrip())  # noqa: E731
    return lines[at].rstrip("*_` \t").endswith(":") or bool(lines[at + 1].strip()) or bool(ITEM_BELOW.match(after)) or indent(after) > indent(lines[at])


def shown(response: str) -> tuple:
    """(the reply as its card shows it, the line it ends with that names what is left). A closing `none` is taken off, unless
    the reply is nothing else. The line that names something is written in its plain form as the last line, because the note on
    the card says that the end of the text tells what is missing. It is taken from where it stood, so that it stands once,
    unless text that belongs to it follows: then the reply stays as it is and the last line is a copy. Another line that names
    something else stays where it is. The line is "" when nothing is named, or nothing after the colon."""
    rest, left = left_undone(response)
    if left is None:
        return response, ""
    if left == NOTHING_LEFT:
        return (rest if rest.strip() else response), ""
    lines = response.rstrip().splitlines()
    said, last = _fixed_lines(lines), len(lines) - 1
    if not left:      # nothing after the colon: what is missing may stand below it, so the line stays in place
        return (response if last in said and not _says_nothing(said[last]) else rest), ""
    if last in said and _says_nothing(said[last]):      # the closing `none` is taken off, and is no text of another line
        lines = rest.rstrip().splitlines()
    named = [at for at, text in said.items() if text == left and at < len(lines)]
    line = f"Left undone: {_as_written(lines[named[0]])}"
    taken = {at for at in named if not _text_of_its_own(lines, at)}
    kept = []
    for at, row in enumerate(lines):      # without the blank line that the taken one leaves double
        if at not in taken and (row.strip() or at - 1 not in taken or (kept and kept[-1].strip())):
            kept.append(row)
    return "\n\n".join(part for part in ("\n".join(kept).rstrip(), line) if part), line


def classify(response: str, changes: dict, outputs_written, outputs_missing, output_texts, *, facts=None) -> tuple:
    """(ending, why) of a completed run.

    response         the reply, whole
    changes          {"created", "modified", "deleted", "unchanged"}: what the run did to its copy
    outputs_written  the declared outputs of the skill among the files the run created or modified
    outputs_missing  the declared outputs without a placeholder that the copy does not hold after the run
    output_texts     the text of each path of outputs_written that is a text file, in the same order
    facts            None (the first classifier), or {"skill", "asking_openings", "fixed_output", "side_effects",
                     "gate_payload", "skills", "reply_phrases", "one_of_outputs"} from manifest.ending_facts(), and optionally
                     "outputs_present": the declared outputs without a placeholder that the run's copy held,
                     unchanged, after the run; reply_phrases (absent means none) are the skill's own phrases
                     for a missing input, the line that says questions follow and the question of its gate

    Without facts, the first that holds:
    1. No file was created, modified or deleted, the reply holds a question mark, and either its first line is
       the asking template's opening, or it holds "Recommended:", or its last line ends with a question mark:
       `question`.
    2. No file changed and rule 1 does not hold: `unclassified`.
    3. No declared output was written: `unclassified`.
    4. A written output holds OPEN-<n>, or the reply's last line ends with a question mark:
       `draft_with_questions`.
    5. A declared output is missing: `unclassified`.
    6. Otherwise: `done`.

    With facts, the first that holds:
    1. No file changed; a line holds "writes it" or "run it first" and, on the same line, another skill of
       facts["skills"] or "(planned)"; and the reply does not hold "Recommended:": `blocked`.
    2. facts["gate_payload"] is set, a created or modified path matches it, and the reply's last line ends with a
       question mark: `gate`. A payload under "<tmp>/" (a file the skill writes in a folder it makes under the
       temporary folder) is matched by its last part against facts["gate_files"], the files found under the run's
       returned temporary folder.
    3. No file changed, or no declared output was written and every changed path is the state file (path_rule.STATE)
       or lies under the local folder (path_rule.LOCAL_DIR), and the reply asks (rule 1 above, with the skill's
       own asking openings too): `question`. Such a run that asks nothing goes on to rules 6 and 7.
    4. No file changed; a declared output is already in the copy (facts["outputs_present"]); the reply does not
       open with an asking opening, does not hold "Recommended:", and its last line does not end with a question
       mark: `done` (nothing was left to write: the delivery is the document already there).
    5. No file changed: `unclassified`.
    6. No declared output was written, facts["fixed_output"] is false, and the reply's last line does not end
       with a question mark: `done` (the skill's work is the project's own files).
    7. No declared output was written: `unclassified`.
    8. A written output holds OPEN-<n>, or the reply's last line ends with a question mark:
       `draft_with_questions`.
    9. A declared output without a placeholder is missing: `unclassified`. When the run wrote one path of a group of
       facts["one_of_outputs"], the other paths of that group are not missing; a path that was only there already
       does not count, and a path the run deleted stays missing.
    10. Otherwise: `done`.

    With facts, "the reply's last line ends with a question mark" also holds when the reply closes with a list of
    questions (_closes_with_question_list, WP-3.20): its last paragraph is a numbered or bulleted list whose items
    each end with a question mark or hold "Recommended:", or a list under a line that says questions follow. Where
    rule 4, 6 or 10 would answer `done`, a sentence of the last line that asks with others after it (_asks_before_the_end,
    #1594) makes it `unclassified` (4 and 6) or `draft_with_questions` (10). No other ending moves.

    With facts["asks_left"] (the run was given LEFT_ASK, #1589) the reply is read without its fixed line and without
    the rule of #1594, and only `done` changes: it stays `done` when the reply ends with `none` and no line names anything; it is `draft_with_questions` when a
    line names what is left; and it is `unclassified` when neither holds, since the run was asked and did not say."""
    if (facts or {}).get("asks_left"):
        rest, left = left_undone(response)
        ending, why = classify(rest, changes, outputs_written, outputs_missing, output_texts, facts={**facts, "asks_left": False, "line_decides": True})
        if ending != "done" or left == NOTHING_LEFT:
            return ending, why
        if left is None:
            return "unclassified", "the reply does not say, in its fixed line, whether anything of the task is left undone"
        return "draft_with_questions", "the reply says, in its fixed line, that part of the task is left undone"
    lines = _lines(response)
    last_asks = _last_asks(lines)
    changed = list(changes.get("created") or []) + list(changes.get("modified") or []) + list(changes.get("deleted") or [])
    if facts is None:
        if not changed:
            if _asks(response, lines, ()):
                return "question", "no file changed and the reply asks"
            return "unclassified", "no file changed and the reply is not recognised as a question"
        if not outputs_written:
            return "unclassified", "files changed, none of them a declared output of the skill"
        if any(OPEN_MARK.search(text or "") for text in output_texts) or last_asks:
            return "draft_with_questions", "a declared output was written and a question is open"
        if outputs_missing:
            return "unclassified", "a declared output was written and another is missing: " + ", ".join(outputs_missing)
        return "done", "every declared output is there and nothing is asked"

    openings = list(facts.get("asking_openings") or [])
    intros = _phrases(facts, "question_intros")
    last_asks = _last_asks(lines, yes_no=True, facts=facts) or _closes_with_question_list(response, intros)
    if not changed and _names_missing_input(lines, facts.get("skill") or "", facts.get("skills"),
                                            _phrases(facts, "missing_input")) \
            and not RECOMMENDED.search(response or ""):
        return "blocked", "no file changed and the reply names a missing input and the skill that writes it"
    payload = facts.get("gate_payload")
    if payload and last_asks:
        left = list(changes.get("created") or []) + list(changes.get("modified") or [])
        if payload.startswith(TMP_PREFIX):
            name = payload.rsplit("/", 1)[-1]
            seen = any(p.rsplit("/", 1)[-1] == name for p in facts.get("gate_files") or [])
        else:
            seen = any(skill_meta.matches([payload], p) for p in left)
        if seen:
            return "gate", "the run wrote the file of its confirmation gate and asks for approval"
    # For telling `question` from the other endings, a change limited to the state file and to working files under the
    # local folder counts as having written nothing (WP-2.13, #882): the skills write their open questions and decisions
    # in the state file when they stop to ask, and one measures into a working file before its stop rules.
    state_only = bool(changed) and not outputs_written and all(
        p == path_rule.STATE or p.startswith(path_rule.LOCAL_DIR) for p in changed)
    if (not changed or state_only) and _asks(response, lines, openings, yes_no=True, facts=facts):
        if state_only and any(p != path_rule.STATE for p in changed):
            return "question", "only working files and the state file changed and the reply asks"
        return "question", ("only the state file changed and the reply asks" if state_only
                            else "no file changed and the reply asks")
    # Read only where `done` would be returned (#1594), and never where the run's fixed line decides (#1589).
    asks_early = bool(lines) and not facts.get("line_decides") and _asks_before_the_end(lines[-1])
    if not changed:
        first = lines[0].lstrip(LEADING).lower() if lines else ""
        opens_asking = bool(lines) and (bool(ASK_OPENING.search(lines[0]))
                                        or any(o and first.startswith(o.lower()) for o in openings))
        if facts.get("outputs_present") and lines and not last_asks and not opens_asking \
                and not RECOMMENDED.search(response or "") and not asks_early:
            return "done", "no file changed, a declared output is already there, and the reply asks nothing"
        return "unclassified", "no file changed and the reply is not recognised as a question"
    if not outputs_written:
        if not facts.get("fixed_output") and not last_asks and not asks_early:
            return "done", "the skill declares no fixed output; files changed and nothing is asked"
        return "unclassified", "files changed, none of them a declared output of the skill"
    if any(OPEN_MARK.search(text or "") for text in output_texts) or last_asks:
        return "draft_with_questions", "a declared output was written and a question is open"
    spared = {p for group in facts.get("one_of_outputs") or [] if set(group) & set(outputs_written) for p in group}
    spared -= set(changes.get("deleted") or [])
    outputs_missing = [p for p in outputs_missing if p not in spared]
    if outputs_missing:
        return "unclassified", "a declared output was written and another is missing: " + ", ".join(outputs_missing)
    if asks_early:
        return "draft_with_questions", "every declared output is there and the reply asks before its last sentence"
    return "done", "every declared output is there and nothing is asked"


def corpus_counts(corpus: str, root: str = ROOT) -> dict:
    """Classify every line of a corpus file with the facts of the line's skill (manifest.ending_facts). A corpus
    line does not record what the run's copy held, so no line has `outputs_present`."""
    facts_of, out = {}, {"lines": 0, "by_ending": {}, "stopped": {}, "changed": {}, "unclassified_ids": []}
    with open(corpus, encoding="ascii") as f:
        for raw in f:
            line = json.loads(raw)
            if line["skill"] not in facts_of:
                facts_of[line["skill"]] = manifest.ending_facts(root, line["skill"])
            ending = classify_line(line, facts_of[line["skill"]])[0]
            out["lines"] += 1
            out["by_ending"][ending] = out["by_ending"].get(ending, 0) + 1
            side = "stopped" if line["stopped"] else "changed"
            out[side][ending] = out[side].get(ending, 0) + 1
            if ending == "unclassified":
                out["unclassified_ids"].append(line["id"])
    for key in ("by_ending", "stopped", "changed"):
        out[key] = dict(sorted(out[key].items()))
    return out


def classify_line(line: dict, facts: dict) -> tuple:
    """(ending, why) of one corpus line, with the facts of its skill. The corpus keeps no output's text, so an
    OPEN-<n> inside a written output is not seen; a missing output is not known either."""
    changes = {"created": line["created"], "modified": line["modified"], "deleted": line["deleted"], "unchanged": []}
    return classify(line["response"], changes, line["outputs_written"], [], [], facts=facts)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "--corpus":
        try:
            print(json.dumps(corpus_counts(argv[1])))
        except (OSError, ValueError, KeyError) as e:
            print(f"error: the corpus cannot be read: {e}", file=sys.stderr)
            return 1
        return 0
    print(__doc__.strip(), file=sys.stdout if argv in (["--help"], ["-h"]) else sys.stderr)
    return 0 if argv in (["--help"], ["-h"]) else 2


if __name__ == "__main__":
    sys.exit(main())
