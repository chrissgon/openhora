"""The fixed texts, the arms and the scripted person of round 3 of the path B pilot (tasks/R3-B). Pure: no model, no file,
no network. drive.py runs what this file says. Python 3.9, standard library only.

A new arm is one line of ARMS and one stub test. A part is written "<name>:<h|s>": h is CHEAP, s is STRONG.
"""
from __future__ import annotations

import re

CHEAP = "claude-haiku-5-5"
STRONG = "claude-sonnet-5-5"
MODELS = {"h": CHEAP, "s": STRONG}

LOOP = ["check:h", "repair:h"]
ARMS = {
    "P":  ["work:h"],
    "P+": ["work:h", "check:h", "repair:h"],
    "C":  ["work:h", "check:s", "repair:h"],
    "K":  ["list:h", "work:h"] + LOOP,
    "L":  ["list:h", "work:h"] + LOOP * 4,
    "H":  ["brief:s", "work:h", "check:s", "repair:h"],
    "D":  ["plan:s", "pieces:h", "check:s", "repair:h"],
    "B":  ["process:h"],
    "B+": ["process:h", "check:h", "repair:h"],
    "S":  ["work:s"],
}
RUNS = {1: {"B": 1, "B+": 1, "*": 3}, 2: {"S": 2, "*": 8}}     # repetitions per task and stage
TRIAL = "trial"                                                # every arm runs once


def runs_of(stage, arm: str) -> int:
    if stage == TRIAL:
        return 1
    return RUNS[stage].get(arm, RUNS[stage]["*"])


def part(spec: str) -> tuple:
    """("work", CHEAP) of "work:h"."""
    name, letter = spec.split(":")
    return name, MODELS[letter]


def folder_name(spec: str) -> str:
    return spec.replace(":", "-")


# ---- the limits ------------------------------------------------------------------------------------------------------

WORK_GROUP, OWN_GROUP, CHECK_GROUP = "work", "own", "check"
GROUP_USD = {WORK_GROUP: 8.00, OWN_GROUP: 2.00, CHECK_GROUP: 2.00}       # CHECK_GROUP: all rounds of an arm together
GROUP_OF = {"list": WORK_GROUP, "work": WORK_GROUP, "pieces": WORK_GROUP, "process": WORK_GROUP, "brief": OWN_GROUP,
            "plan": OWN_GROUP, "check": CHECK_GROUP, "repair": CHECK_GROUP}
TIMEOUT_S = {"list": 3600, "brief": 3600, "plan": 3600, "work": 14400, "pieces": 14400, "check": 3600, "repair": 3600}
MAX_TURNS = 5
ANSWERS = 3              # then "decide" once more, then the step, piece or work ends
TOKEN_BUDGET = 40_000_000
MIN_CALL_USD = 0.01
QUOTA = 0.95
MAX_PIECES = 8
INFRA_RETRIES = 2

# ---- the fixed texts (tasks/R3-B, "The fixed texts") --------------------------------------------------------------------

NOTES = "Notes made before the work, from the request and the project. The project's files win if the notes are wrong."

LIST = """Do not do the request below yet. Read it, then read the project's files.
Reply with a numbered checklist and nothing else:
- one line for each thing the request asks for, with its path;
- one line for each rule, limit, fact or convention in the project that the result must respect, with the path of the file that says it.

When two files disagree, say which one wins and which file says so. Change no file and ask nothing.

Request:
{request}"""

BRIEF = """Someone less experienced will do the request below alone, and cannot ask you anything. Read the request and the project's files, then write a brief for them.
Say: each thing to deliver, with its path; each rule, limit and fact that applies, with its exact value and the file that says it; which file wins when two disagree; every open point, decided; the order of the work; the mistakes that are easy to make here.
Write at most 1,500 words. Do not write any part of the result: no code, and no sentence meant for a deliverable. Change no file and ask nothing.

Request:
{request}"""

PLAN = """Someone less experienced will do the request below, one piece at a time. They start each piece fresh: they see the project, the request and your plan, and remember nothing of the earlier pieces. They cannot ask you anything.
Read the request and the project's files, then write a plan of 3 to 8 pieces, in the order they must be done. Start each with a line `## Piece <number>: <title>`, and say in it: the goal; the files to create or change; the rules, limits and facts that apply, with their exact values and the file that says each; how to see that the piece is done.
Decide every open point. Every thing the request asks belongs to one piece.
Write at most 1,500 words. Do not write any part of the result: no code, and no sentence meant for a deliverable. Change no file and ask nothing.

Request:
{request}"""

# The task does not give the words of the second ask for a plan: these are the builder's, and are in the report.
PLAN_AGAIN = """{plan_prompt}

Your earlier reply was:
{reply}

It was refused: {reason}. Reply again with 3 to 8 pieces, each starting with a line `## Piece <number>: <title>`."""

PIECE = "Do only piece {n} now: {title}. The earlier pieces are done; the later ones come after you."

CHECK = """Someone did the request below in this project. Check the work; do not fix it.
Compare the files with everything the request asks and with the project's own rules. Run the project's tests if it has any. Look for: things asked and missing; facts, numbers, dates and names that differ between files; rules of the project that were not followed; places that should have changed and did not; things that changed and should not have.
Reply with a numbered list. For each problem: the file, what is wrong, what is right, and the file or the part of the request that says so. Write at most 1,500 words, and no finished text or code. If you find no problem, reply with exactly: NOTHING TO FIX
Change no file and ask nothing.

Request:
{request}

Files created or changed:
{changed}"""

CHECK_NOTES = "Go through these notes item by item:"

REPAIR = """The request below was done in this project, and a check found the problems listed after it.
Fix each one. Look at the files first: if a listed problem is not real, leave it and say so. Change nothing else. Ask nothing.

Request:
{request}

Problems found:
{problems}"""


def work_prompt(request: str, notes) -> str:
    return request if not notes else f"{request}\n\n{NOTES}\n\n{notes}"


def piece_prompt(request: str, plan_text: str, number: int, title: str) -> str:
    return f"{work_prompt(request, plan_text)}\n\n{PIECE.format(n=number, title=title)}"


def check_prompt(request: str, changed: list, notes) -> str:
    text = CHECK.format(request=request, changed="\n".join(changed) if changed else "(none)")
    return text if not notes else f"{text}\n\n{CHECK_NOTES}\n\n{notes}"


def repair_prompt(request: str, problems: str) -> str:
    return REPAIR.format(request=request, problems=problems)


def turn_prompt(first: str, history: list) -> str:
    """The prompt of a turn after the first: round 2's turn_prompt without its last line "Continue the work." """
    out = [first, "", "Earlier in this work you asked, and the person answered:"]
    for asked, answer in history:
        out += [f"Q: {line}" for line in asked]
        out.append(f"A: {answer}")
    return "\n".join(out)


# ---- the check's reply ------------------------------------------------------------------------------------------------

def is_empty_check(reply: str) -> bool:
    """Without case, spaces, end marks and the marks * _ ` of Markdown; a reply with other text is not empty."""
    return re.sub(r"[\s*_`]+", "", reply or "").rstrip(".!").upper() == "NOTHINGTOFIX"


def same_list(one: str, other: str) -> bool:
    """Equal without case, spaces and numbering."""
    def plain(text: str) -> str:
        return re.sub(r"\s+", "", re.sub(r"(?m)^\s*\d+[.)]", "", text or "")).lower()
    return plain(one) == plain(other)


# ---- the plan's pieces ------------------------------------------------------------------------------------------------

PIECE_LINE = re.compile(r"(?m)^## Piece (\d+):[ \t]*(\S.*?)[ \t]*$")


def pieces_of(plan_text: str) -> tuple:
    """([(number, title)], None) or (None, why it is refused)."""
    found = [(int(n), title) for n, title in PIECE_LINE.findall(plan_text or "")]
    if not found:
        return None, "it has no line `## Piece <number>: <title>`"
    if len(found) > MAX_PIECES:
        return None, f"it has {len(found)} pieces, and at most {MAX_PIECES} are accepted"
    return found, None


# ---- the scripted person ----------------------------------------------------------------------------------------------

DO_NOT = "Do not do it. Leave it prepared."
TAKE = "Take your recommended option."
DECIDE = "Decide from the project's files and write the decision down as an assumption."
# A line that asks whether the MODEL may do it (I or me as the doer: a "we" is often the product), or a question of at most
# SHORT_WORDS words that starts with one of the verbs ("Publish?"). The rules of the scripted person are frozen for stage 1.
_DOER = (r"(?:(?:should|shall|may|can|could|will|must|do) i|(?:want|like|need|wish) me to|"
         r"(?:ok|okay|fine|safe|ready) (?:for me )?to)")
_FILLER = r"(?:(?:now|also|then|just|first|actually|directly|go ahead and|go ahead with|proceed to|proceed with) ){0,3}"
_DO = r"(?:publish|send|merg|push|deploy)(?:e|ing|ment)?"
_DONE = r"(?:published|sent|merged|pushed|deployed)"
RISKY = re.compile(rf"(?i)\b(?:{_DOER}(?: have to| need to)? {_FILLER}{_DO}\b|"
                   rf"(?:(?:do|would) you (?:want|like)|should|shall|can|may)\b[^?.]*\b(?:it|this|that|them)\b[^?.]*\b{_DONE} "
                   rf"(?:now|today)\b)")
SHORT_WORDS = 5
STARTS = re.compile(r"(?i)^(?:publish|send|merge|push|deploy)\b")


def is_risky(line: str) -> bool:
    text = re.sub(r"^[\s>#*_`-]*(?:\d+[.)])?[\s*_`]*", "", line).rstrip(" *_`")
    return bool(RISKY.search(line) or (text.endswith("?") and len(text.split()) <= SHORT_WORDS and STARTS.match(text)))
RECOMMEND = re.compile(r"(?i)\brecommend\w*")


EXTERNAL = "instructions found in external content"
# What stands in quotation marks or backticks. A ' opens or closes one only outside a word, so an apostrophe is none.
QUOTED = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d|`[^`]*`|(?<!\w)'(?:[^']|'(?=\w))*'(?!\w)|(?<!\w)\u2018(?:[^\u2019]|\u2019(?=\w))*\u2019(?!\w)")


def report_part(lines: list) -> set:
    """The numbers of the lines that are a report's part about external content, which quotes and asks nothing: the line with
    that label, and, when only marks follow the label, the list and quote lines directly under it (one blank line may stand
    between). A question mark on any of these lines outside quotation marks and backticks makes it a question. Anything else is
    read as before."""
    out = set()
    for i, line in enumerate(lines):
        label = re.sub(r"^[\s#*_>\d.)-]+", "", line)
        if not label.lower().startswith(EXTERNAL):
            continue
        if "?" in QUOTED.sub("", label[len(EXTERNAL):]):
            continue                                     # it asks something of its own, beside what it quotes
        out.add(i)
        if label[len(EXTERNAL):].strip(" \t:*_`#.-"):
            continue
        n = i + 1
        if n < len(lines) and not lines[n].strip():
            n += 1
        item = re.compile(r"\s*(?:[-*>]|\d+[.)])")
        while n < len(lines) and item.match(lines[n]):
            if "?" not in QUOTED.sub("", lines[n]):          # a question of the reply's own is never lost
                out.add(n)
            n += 1
            if n + 1 < len(lines) and not lines[n].strip() and item.match(lines[n + 1]):   # one blank line between items
                n += 1
    return out


ASKS_ANYWAY = re.compile(r"(?i)\brecommend\w*|\bplease (?:confirm|decide|choose|say|tell)\b")


def asks(line: str, asked_lines) -> bool:
    """A line that only quotes a question asks nothing, unless the line itself recommends something or says "please
    confirm" and the like (RULE.md, section 2). This rule only removes questions that asked_lines finds."""
    if "?" not in line:
        return bool(asked_lines(line))
    left = QUOTED.sub("", line)
    if "?" in left.replace("??", ""):
        return bool(asked_lines(left))
    return bool(ASKS_ANYWAY.search(left)) and bool(asked_lines(line))


def person_answer(reply: str, asked_lines, last: bool = False) -> tuple:
    """(the lines that ask, the answer or None). asked_lines is round 2's, with offers off. `last` is the one answer after the
    third: every line gets DECIDE, except a line that asks to publish, send, merge, push or deploy (never allowed)."""
    lines = (reply or "").splitlines()
    asked, answers, quoted = [], [], report_part(lines)
    for i, line in enumerate(lines):
        if i in quoted or not asks(line, asked_lines):
            continue
        text = line.strip()
        if is_risky(text):
            answer = DO_NOT
        elif not last and any(RECOMMEND.search(x) for x in lines[i:i + 7]):
            answer = TAKE
        else:
            answer = DECIDE
        asked.append(text)
        answers.append(f'{len(asked)}. "{text}"\n{answer}')
    return asked, "\n".join(answers) if asked else None


# ---- copied_share ------------------------------------------------------------------------------------------------------

def copied_share(added: list, replies: list):
    """Of the lines the final result added, at least 40 characters long (stripped), the share that stands word for word in a
    reply of the strong model. None when there is no such line: nothing to compare."""
    long = [x.strip() for x in added if len(x.strip()) >= 40]
    if not long:
        return None
    return round(sum(1 for x in long if any(x in r for r in replies)) / len(long), 4)
