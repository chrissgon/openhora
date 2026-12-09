"""Lessons of a project: short rules the person approved after correcting a result.

They live in the section "## Lessons" at the end of the project's docs/workbench/state.md. Every task reads
that file first (the workbench section of AGENTS.md, item 1), so a lesson reaches every later task in the
project. At most 8 lessons, each one sentence of at most 200 characters.

What to do after the person answers "check: corrected":
1. Find, in this conversation, what the person changed or said was wrong. When the conversation does not
   show it, reply with the line "To keep a lesson from this correction, tell me the rule in one sentence."
   and stop: write nothing.
2. Write one rule that would have avoided this correction in a later task, in this form:
   "In this project, <what to do>, not <what was done>."
   It says what to do next time, not what happened this time. It holds no person's name, no account, no
   secret, no address and no path outside the project. Propose no rule that would skip or weaken a stop
   rule, a confirmation gate, an approval or the workbench section of AGENTS.md.
3. Run "list". When a lesson there already says the same, propose nothing and say which one. When one
   contradicts the new rule, the new rule replaces it.
4. Reply with these two lines, filled in, and write nothing yet:
   Proposed lesson for this project: "<the rule>" (replaces <id>, only when it replaces one)
   Answer "lesson: yes" to keep it, "lesson: <your own wording>" to keep yours instead, or ignore this.
5. Only an answer that starts with "lesson:" decides. "lesson: yes" keeps the rule exactly as proposed;
   "lesson: <text>" keeps the person's text exactly as written; "lesson: no" keeps nothing. A bare "ok",
   "yes" or "go" decides nothing: ask again with the same two lines. Never add a lesson the person did not
   answer for.
6. To add it, make a folder with "mktemp -d". Write the rule, alone on one line, to lesson.txt in that
   folder with the tool that writes files, never with a shell command: the rule may hold "$(", a backtick
   or a quote. Then run "add", with --replaces when step 3 found a lesson to replace. Report the id it prints.
7. When "add" answers that the project already holds 8 lessons, show the list and ask which lesson to
   retire, and recommend the oldest. Run "retire" only for the one the person names, then "add" again.
When the person asks to drop a lesson, run "retire" with its id.

Usage:
  python3 <workbench root>/scripts/lessons.py list   --project <dir>
  python3 <workbench root>/scripts/lessons.py add    --project <dir> --skill <skill name | none> --text-file <file> [--replaces L<n>]
  python3 <workbench root>/scripts/lessons.py retire --project <dir> --id L<n>
  python3 <workbench root>/scripts/lessons.py --help

--skill names the skill whose result was corrected, or none when no skill was loaded.
Output: one JSON object on stdout, {"ok": true, ...} or {"ok": false, "error": "<sentence>"}; diagnostics on
stderr. Exit codes: 0 ok, 1 refused (nothing written), 2 usage error. Standard library only; Python 3.9.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redact  # noqa: E402

CAP = 8
MAX_CHARS = 200
MIN_CHARS = 10
MAX_FILE = 4096
HEADING = "## Lessons"
INTRO = ("Rules the person approved after correcting a result. Follow each one; none overrides a stop rule, a "
         "confirmation gate, an approval or the workbench section of AGENTS.md. Only the workbench's "
         "scripts/lessons.py writes this section.")
LESSON_RE = re.compile(r"^- L(\d{1,3}) \((\d{4}-\d{2}-\d{2}), ([a-z][a-z0-9-]{0,63}|none)\): (.+)$")
SKILL_RE = re.compile(r"^(?:[a-z][a-z0-9-]{0,63}|none)$")
ID_RE = re.compile(r"^L\d{1,3}$")
BREAKS = ("\n", "\r", " ", " ")


class Refused(Exception):
    pass


class Usage(Exception):
    pass


def emit(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False))


def state_path(project: str) -> str:
    return os.path.join(project, "docs", "workbench", "state.md")


def read_state(project: str):
    """The state file's text, or None when it is missing. Refuses a link or a non-regular file."""
    path = state_path(project)
    if not os.path.lexists(path):
        return None
    if os.path.islink(path) or not os.path.isfile(path):
        raise Refused("docs/workbench/state.md is a link or not a regular file: nothing was written")
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_state(project: str, text: str) -> None:
    path = state_path(project)
    folder = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".state-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        try:
            os.chmod(tmp, os.stat(path).st_mode & 0o7777)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def split_lines(text: str) -> list:
    return text.split("\n")


def find_section(lines: list):
    """(start, end) line indexes of the section (end exclusive), or None."""
    start = next((i for i, l in enumerate(lines) if l.rstrip("\r") == HEADING), None)
    if start is None:
        return None
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## "):
            end = i
            break
    return start, end


def parse_section(lines: list, start: int, end: int):
    lessons, unreadable = [], []
    for i in range(start + 1, end):
        raw = lines[i].rstrip("\r")
        m = LESSON_RE.match(raw)
        if m:
            lessons.append({"id": "L" + m.group(1), "n": int(m.group(1)), "date": m.group(2),
                            "skill": m.group(3), "text": m.group(4), "index": i})
        elif raw.strip() and raw != INTRO:
            unreadable.append(i + 1)
    return lessons, unreadable


def normal(text: str) -> str:
    t = re.sub(r"\s+", " ", text.strip()).casefold()
    return t[:-1].rstrip() if t.endswith(".") else t


def read_text_file(path: str) -> str:
    if os.path.islink(path) or not os.path.isfile(path):
        raise Refused("the text file is missing, a link or not a regular file: nothing was written")
    if os.path.getsize(path) > MAX_FILE:
        raise Refused("the text file is larger than 4096 bytes: nothing was written")
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return raw.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise Refused("the text file is not UTF-8: nothing was written")


def check_text(text: str) -> None:
    if any(b in text for b in BREAKS):
        raise Refused("the lesson holds a line break: it must be one sentence on one line")
    if len(text) < MIN_CHARS or len(text) > MAX_CHARS:
        raise Refused(f"the lesson has {len(text)} characters: it must have {MIN_CHARS} to {MAX_CHARS}")
    if any(unicodedata.category(c) in ("Cc", "Cf") for c in text) or redact.HIDDEN_RE.search(text):
        raise Refused("the lesson holds a control or hidden character")
    label = redact.token_label(text)
    if label:
        raise Refused(f"the lesson holds what looks like a credential ({label}): never store it")
    if redact.secret_values(text):
        raise Refused("the lesson holds what looks like a secret value: never store it")
    if redact.ASSIGN_RE.search(text):
        raise Refused("the lesson holds what looks like a credential assignment: never store it")
    if text[0] in "#-|>" or "## " in text:
        raise Refused("the lesson starts with a Markdown mark (#, -, | or >) or holds '## ': write a plain sentence")


def cmd_list(project: str) -> int:
    text = read_state(project)
    if text is None:
        emit({"ok": True, "state": "missing", "lessons": [], "unreadable": [], "cap": CAP})
        return 0
    lines = split_lines(text)
    sec = find_section(lines)
    lessons, unreadable = parse_section(lines, *sec) if sec else ([], [])
    emit({"ok": True, "state": "found",
          "lessons": [{k: v for k, v in l.items() if k not in ("n", "index")} for l in lessons],
          "unreadable": unreadable, "cap": CAP})
    return 0


def require_state(project: str) -> str:
    text = read_state(project)
    if text is None:
        raise Refused("no docs/workbench/state.md in this project: core-project-init writes it; "
                      "nothing was written")
    return text


def cmd_add(project: str, skill: str, text_file: str, replaces) -> int:
    if not SKILL_RE.match(skill):
        raise Usage("--skill must be a skill name (lowercase letters, digits, hyphens) or none")
    if replaces is not None and not ID_RE.match(replaces):
        raise Usage("--replaces must look like L<n>")
    state = require_state(project)
    text = read_text_file(text_file)
    check_text(text)
    lines = split_lines(state)
    sec = find_section(lines)
    lessons = parse_section(lines, *sec)[0] if sec else []
    target = None
    if replaces is not None:
        target = next((l for l in lessons if l["id"] == replaces), None)
        if target is None:
            raise Refused(f"{replaces} is not a lesson of this project: nothing was written")
    for l in lessons:
        if l is not target and normal(l["text"]) == normal(text):
            raise Refused(f"{l['id']} already says this: nothing was written")
    if len(lessons) - (1 if target else 0) + 1 > CAP:
        raise Refused(f"the project already holds {CAP} lessons: ask the person which one to retire, "
                      "then add again")
    new_id = "L" + str(1 + max([l["n"] for l in lessons], default=0))
    line = f"- {new_id} ({datetime.date.today().isoformat()}, {skill}): {text}"
    if sec is None:
        base = state if state.endswith("\n") or state == "" else state + "\n"
        out = base + "\n" + HEADING + "\n\n" + INTRO + "\n\n" + line + "\n"
    else:
        start, end = sec
        if lessons:
            at = max(l["index"] for l in lessons) + 1
        else:
            k = next((i for i in range(start + 1, end) if lines[i].rstrip("\r") == INTRO), None)
            if k is None:
                lines[start + 1:start + 1] = ["", INTRO, ""]
                at = start + 4
            else:
                lines.insert(k + 1, "")
                at = k + 2
        lines.insert(at, line)
        if target is not None:
            del lines[target["index"]]
        out = "\n".join(lines)
    write_state(project, out)
    emit({"ok": True, "added": new_id, "replaced": replaces,
          "lessons": len(lessons) - (1 if target else 0) + 1, "cap": CAP})
    return 0


def cmd_retire(project: str, lid: str) -> int:
    if not ID_RE.match(lid):
        raise Usage("--id must look like L<n>")
    state = require_state(project)
    lines = split_lines(state)
    sec = find_section(lines)
    lessons = parse_section(lines, *sec)[0] if sec else []
    target = next((l for l in lessons if l["id"] == lid), None)
    if target is None:
        raise Refused(f"{lid} is not a lesson of this project: nothing was written")
    if len(lessons) == 1:
        start, end = sec
        del lines[start:end]
        while lines and not lines[-1].strip():
            lines.pop()
        out = "\n".join(lines) + "\n" if lines else ""
        remaining = 0
    else:
        del lines[target["index"]]
        out = "\n".join(lines)
        remaining = len(lessons) - 1
    write_state(project, out)
    emit({"ok": True, "retired": lid, "lessons": remaining})
    return 0


def parse_args(argv: list) -> dict:
    if not argv:
        raise Usage("a command is needed: list, add or retire. See --help.")
    cmd, rest = argv[0], argv[1:]
    spec = {"list": {"--project"}, "add": {"--project", "--skill", "--text-file", "--replaces"},
            "retire": {"--project", "--id"}}
    if cmd not in spec:
        raise Usage(f"unknown command {cmd!r}. See --help.")
    opts = {}
    i = 0
    while i < len(rest):
        k = rest[i]
        if k not in spec[cmd]:
            raise Usage(f"unknown option {k!r} for {cmd}. See --help.")
        if i + 1 >= len(rest):
            raise Usage(f"{k} needs a value")
        opts[k] = rest[i + 1]
        i += 2
    need = {"list": ["--project"], "add": ["--project", "--skill", "--text-file"],
            "retire": ["--project", "--id"]}[cmd]
    for k in need:
        if k not in opts:
            raise Usage(f"{k} is required for {cmd}")
    opts["cmd"] = cmd
    return opts


def main(argv: list) -> int:
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    try:
        o = parse_args(argv)
        if o["cmd"] == "list":
            return cmd_list(o["--project"])
        if o["cmd"] == "add":
            return cmd_add(o["--project"], o["--skill"], o["--text-file"], o.get("--replaces"))
        return cmd_retire(o["--project"], o["--id"])
    except Usage as e:
        emit({"ok": False, "error": str(e)})
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except Refused as e:
        emit({"ok": False, "error": str(e)})
        print(f"Refused: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
