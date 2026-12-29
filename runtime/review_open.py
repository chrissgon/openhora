#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What a review of the code left open, read by code from the review's own file, so that the card of the pull request says it (review-open).

  read(paths, texts)     {"open": n, "points": [{"number", "severity", "where", "what"}], "unread": [paths]} of the review files a run wrote: the first SHOWN
                         points, and the files where a point may stand that was not read; "unread" is [""] when the run wrote no file
  left(ctx, task)        what the document of a pull request holds of it: {"review_left": {"open", "points"[, "unread": the file or the folder to read]}},
                         or {} when the reviews of the request were read whole and left nothing open
  notes(doc)             the notes of that card (runtime/refusal_note.py, ON_APPROVAL), said in the person's language; the points stand in its body
                         (runtime/effect_pull_request.py)

A point is a row of a table under `## Findings`, in the form of the template of the review skill. The review that runs again after a repair writes its file
again in full, so its table holds what was open when it ended. The newest review of each review task that is done counts, whoever let it pass.

"Nothing open" is said only of what was read: a file with no point counts as read when its section is there, holds nothing but an empty table or words that
say "none", and its verdict is `approve`. Any other form is unread, never guessed.

A cell is text a model wrote: it is data. It is cut, put on one line, and left out when it holds a character nobody can see or what looks like a credential.
It opens, sends and writes nothing. Standard library only. Runs on Python 3.9: python3 runtime/review_open.py --help
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autonomy  # noqa: E402  (the same folder: the review skill)
import endings  # noqa: E402  (the verdict of a review file)
import hidden_text  # noqa: E402
import ops_core as core  # noqa: E402
import skill_meta  # noqa: E402
import workcopy  # noqa: E402  (the credential formats)

SHOWN = 10            # points the card names
TEXT_MAX = 120        # characters of one cell
FILE_MAX = 60         # characters of the file a sentence names: refusal_note.VALUE_MAX
NOTHING = ("", "-", "–", "—", "none", "n/a", "nenhum", "nenhuma")      # a cell that holds nothing
CELL = re.compile(r"(?<!\\)\|")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
NONE_FIRST = ("no", "none", "nothing", "n/a", "nenhum", "nenhuma", "nada", "there", "não")      # validate: allow english-only -- a word of a Portuguese review that the code must recognise
NONE_WORDS = frozenset(NONE_FIRST + tuple("finding findings issue issues problem problems point points achado achados problema problemas ponto pontos found open "
                                          "left was were is are to report in this the change em aberto foi encontrado encontrada "
                                          "there at any of severity blocking high medium low or não há".split()))      # validate: allow english-only -- a word of a Portuguese review that the code must recognise
LINE_OF_FILE = re.compile(r"\w:[0-9]")      # a place, `path:line`, or its start


def _cells(line: str) -> list:
    line = line.strip()
    return [c.strip() for c in CELL.split(line[1:-1] if line.endswith("|") and not line.endswith("\\|") else line[1:])]


def _short(cell: str) -> str:
    text = " ".join(cell.replace("\\|", "|").split())
    if hidden_text.refused(text) or workcopy.credential_findings(text):
        return ""
    return text if len(text) <= TEXT_MAX else text[:TEXT_MAX].rsplit(" ", 1)[0].rstrip(",;:.") + "..."


def _bare(cell: str) -> str:
    return cell.strip("*_` ").lower()


def _says_none(line: str) -> bool:
    """Whether a line of the section says that there is no finding. The whole line is judged: it holds marks alone, or it begins with a word of
    NONE_FIRST, is made of the words of NONE_WORDS alone, and one of them denies."""
    words = re.sub(r"[.:;,!()*_`>+-]", " ", line).lower().split()
    return not words or words[0] in NONE_FIRST and NONE_WORDS.issuperset(words) and not {"no", "none", "nothing", "n/a", "nenhum", "nenhuma", "nada", "não"}.isdisjoint(words)      # validate: allow english-only -- a word of a Portuguese review that the code must recognise


def _points(text: str) -> tuple:
    """(the points of one review file, whether its section was read whole)."""
    inside, seen, whole, columns, fence, out = False, False, True, None, "", []
    for line in (text or "").splitlines():
        mark = FENCE.match(line)
        if fence:
            if mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
                fence = ""
            continue
        if mark:
            fence, columns = mark.group(1), None
            whole = whole and not (inside and not out)
            continue
        if re.match(r"##? (?!\|)", line):      # `# | Severity` is the first line of a table without its outer bars
            inside, columns = line.rstrip().lower() == "## findings", None
            seen = seen or inside
            continue
        if not inside:
            continue
        if not line.strip().startswith("|"):
            columns = None      # the table ended: the next one has a header of its own
            whole = whole and (not line.strip() or _says_none(line) or bool(out) and not LINE_OF_FILE.search(line))      # a remark under the table, never a point in words
            continue
        cells = _cells(line)
        if columns is None or "severity" in (names := [_bare(c) for c in cells]) and "location" in names:
            columns = [_bare(c) for c in cells]
            if "severity" not in columns or "location" not in columns:
                whole = False      # another table: what its rows say is not known
            continue
        if "severity" not in columns or "location" not in columns or not "".join(cells).strip("-: "):
            continue
        row = dict(zip(columns, cells))
        severity, where = _bare(row["severity"]), row.get("location", "")
        even = len(cells) == len(columns)      # a bar inside a cell moves the ones after it: then only what stands before is said
        what = next((row[name] for name in columns if name.startswith("problem") and name in row), "")
        if severity in NOTHING and _bare(where) in NOTHING:
            whole = whole and (_bare(what) in NOTHING or _says_none(what))
            continue
        out.append({"number": _short(row.get("#", "")), "severity": "" if severity in NOTHING else _short(severity), "where": _short(where), "what": _short(what) if even else ""})
    return out, seen and whole and not (fence and inside)


def read(paths: list, texts: list) -> dict:
    points, unread = [], [] if texts else [""]
    for path, text in zip(paths, texts):
        found, whole = _points(text)
        points += found
        if not whole or (not found and endings.review_verdict([text]) != "approve"):
            unread.append(path)
    return {"open": len(points), "points": points[:SHOWN], "unread": unread}


def _file(unread: list) -> str:
    """The one file that was not read; the folder of the reviews when there are several, or when the name is not known or too long for a sentence."""
    folder = os.path.dirname(skill_meta.declared(os.path.join(core.ROOT, "skills", autonomy.REVIEW_SKILL))["outputs"][0]) + "/"
    return unread[0] if len(unread) == 1 and 0 < len(unread[0]) <= FILE_MAX and hidden_text.shown_path(unread[0]) == unread[0] else folder


def left(ctx: dict, task: dict) -> dict:
    total, points, unread = 0, [], []
    for row in core._stored(ctx, ctx["store"].tasks_list, task["parent_id"]):
        if row["skill"] != autonomy.REVIEW_SKILL or row["state"] != "done":
            continue
        said = [item["payload"] for item in core._stored(ctx, ctx["store"].pending_list, "resolved", row["id"])
                if item["kind"] == "review" and "verdict" in (item["payload"] or {})]
        found = (said[-1].get("review_open") if said else None) or {"open": 0, "points": [], "unread": [""]}      # a review recorded before this was not read
        total, points, unread = total + found["open"], points + found["points"], unread + found["unread"]
    if not total and not unread:
        return {}
    return {"review_left": {"open": total, "points": points[:SHOWN], **({"unread": _file(unread)} if unread else {})}}


def notes(doc: dict) -> list:
    found = doc.get("review_left") or {}
    return ([["REVIEW_LEFT_OPEN", {"count": str(found["open"])}]] if found.get("open") else []) + ([["REVIEW_LEFT_NOT_READ", {"file": found["unread"]}]] if found.get("unread") else [])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
