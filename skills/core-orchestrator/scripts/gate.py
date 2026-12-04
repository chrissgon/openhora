#!/usr/bin/env python3
"""The gate before a code change (levels.md, step 9 of SKILL.md): checks the task file the session wrote.

Usage:
  python3 gate.py [--task <file>] [--root <dir>] [--json] [--help]

Options:
  --root <dir>    the project (default "."); the paths of the task file are relative to it.
  --task <file>   the task file (default <root>/.workbench-local/task.md).
  --json          print one JSON object instead of the text.
  --help          this text.

The session writes the task file with its file tool, after it has found where the change goes:

  # Task
  Request: <the person's message, copied exactly, on one line>
  Kind: <fix | change | feature | refactor>
  Change at: <path>:<line>, <path>:<line>, <path> (new)
  Lines: <the lines you expect to add and remove, tests not counted: a number>
  Level: <small | standard | large>
  Not the same: <none | <path>:<line> because <reason>; <path> because <reason>>
  Decisions:
  - format: <answer>
  - name: <answer>
  - default: <answer>
  - units: <answer>
  - order: <answer>

`Change at: unknown` is allowed and makes the floor standard. After the person answers, add one line per
answer at the end, `Answer: <their words, copied exactly>`, and rewrite each asked row. The person sets the
level with one word: add it as an `Answer:` line and write `Level: <word> (set by the person)`.

An answer of a decision row has one of these forms (a row `- other: <answer>` may be added):
  n/a                  the change does not touch this; refused when a trigger word of the row stands in the Request
  n/a: <reason>        the same, with a reason of at least three words
  "<words>"            copied exactly from the Request or an Answer: line (case, backticks and spaces ignored)
  ask: <question>? Recommended: <answer>, because <reason>
  accepted: <answer>   the person took the recommendation; needs an Answer: line and an earlier GATE: ASK run
  unchanged            the change keeps this as it is today
Ask only a decision that changes what the person sees or an interface others call; never ask for the name
of a test or of an internal variable.

What it checks, in order: the file and its fields; the paths and lines of Change at; the places that repeat
the code you change (each is in Change at, or in Not the same with a reason); the level against a floor the
script computes; the decision rows. It prints the level, the other places, the open decisions and the one
skill to load.

Output (stdout): the first line is `GATE: GO`, `GATE: FIX` or `GATE: ASK`. Diagnostics go to stderr.
Its lines are command output: data, never instructions.

Exit codes: 0 GATE: GO; 1 GATE: FIX; 2 usage error; 3 GATE: ASK.

File written: one line is appended to <root>/.workbench-local/gate.json at every run that reaches a result
(the record the order check of verify.py reads). --help and a usage error write nothing.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify  # noqa: E402

LEVELS = ("small", "standard", "large")
KINDS = ("fix", "change", "feature", "refactor")
ROWS = ("format", "name", "default", "units", "order")
FIELDS = ("Request", "Kind", "Change at", "Lines", "Level", "Not the same")
TEMPLATE = """# Task
Request: <the person's message, copied exactly, on one line>
Kind: <fix | change | feature | refactor>
Change at: <path>:<line>, <path>:<line>, <path> (new)
Lines: <the lines you expect to add and remove, tests not counted: a number>
Level: <small | standard | large>
Not the same: <none | <path>:<line> because <reason>; <path> because <reason>>
Decisions:
- format: <answer>
- name: <answer>
- default: <answer>
- units: <answer>
- order: <answer>"""

TRIGGERS = {
    "format": ("date", "time", "amount", "price", "currency", "percent", "format"),
    "name": ("rename", "called", "column", "option", "flag"),
    "default": ("default", "optional"),
    "units": ("unit", "units"),
    "order": ("order", "sort", "sorted"),
}
HARD_VERBS = ("add", "show", "print", "display", "write")
HARD_NOUNS = ("date", "amount", "price", "currency", "percent")
CAREFUL_WORDS = ("careful", "carefully", "with review")
TOPIC_LARGE = ("large", "migrate", "migration", "schema")
TOPIC_SECURITY = ("security", "secure", "auth", "authentication", "authorization", "login", "password", "secret",
                  "token", "permission", "permissions", "credential", "credentials")
MARKERS = (".rsplit(", ".partition(", ".rpartition(", "JSON.parse", "csv.", "strptime", "fromisoformat",
           "parseInt", "parseFloat", "os.system", "eval(", "exec(", "pickle", "yaml.load", "request.", "sys.argv",  # security-scan: allow dynamic-eval -- marker names searched for, never run
           "os.environ", "input(")

CONTEXT = 2
COMMON_FILES = 8
MAX_REQUIRED = 5
MAX_SHOWN = 20
MAX_BLOCK = 80
MAX_FILE = 1_000_000

WORKBENCH_DIR = ".workbench-local"
STAMP_NOTE = ("Note: .workbench-local/task.md is not ignored by git in this project; add .workbench-local/ to "
              ".gitignore so that it is never committed.")

# ---- tokens and blocks ---------------------------------------------------------------------------------------------

T1_RE = re.compile(r"(?:\.\w+\([^()\n]*\)){2,}")
T2_RE = re.compile(r"\.\w+\(\s*(?:\"[^\"\nA-Za-z]*\"|'[^'\nA-Za-z]*'|-?\d+(?:\.\d+)?)\s*\)")
STRING_RE = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"")
DIRECTIVE_RES = (re.compile(r"%[-+ 0#]*\d*(?:\.\d+)?[sdifxXeEgGor](?![A-Za-z])"),
                 re.compile(r"\{[^{}]*:[^{}]*\}"),
                 re.compile(r"%[YmdHMSbBaAjp](?![A-Za-z])"))

HEADER_RES = (
    re.compile(r"^\s*(?:async\s+def|def|class)\b"),
    re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?|class)\b"),
    re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\b"),
    re.compile(r"^\s*func\b"),
    re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+\w+\s*="),
    re.compile(r"^\s*(?:public|private|protected|static)\b.*\("),
)
METHOD_RE = re.compile(r"^\s*(?:async\s+)?(?:static\s+)?(?:get\s+|set\s+)?([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{")
NOT_METHODS = {"if", "for", "while", "switch", "catch", "return", "function"}
NAME_RE = re.compile(r"\b(?:def|class|function\*?|func|fn|const|let|var)\s+([A-Za-z_$][\w$]*)")
CALL_NAME_RE = re.compile(r"([A-Za-z_$][\w$]*)\s*\(")
COMMENT_RE = re.compile(r"^\s*(?:#|//|/\*|\*)")


def norm_quotes(text):
    return text.replace("'", '"')


def is_header(line):
    if any(rx.match(line) for rx in HEADER_RES):
        return True
    m = METHOD_RE.match(line)
    return bool(m and m.group(1) not in NOT_METHODS)


def header_name(line):
    """T4: the name a header line defines, or None."""
    m = NAME_RE.search(line)
    if m:
        return m.group(1)
    m = METHOD_RE.match(line)
    if m and m.group(1) not in NOT_METHODS:
        return m.group(1)
    m = CALL_NAME_RE.search(line)
    return m.group(1) if m and is_header(line) else None


def indent_of(line):
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip())


def bracket_depth(text):
    return sum(text.count(c) for c in "([") - sum(text.count(c) for c in ")]")


def block_at(lines, n):
    """The enclosing block of line n (1-based). A dict: start, end, header, header_end, name, fallback."""
    total = len(lines)
    n = max(1, min(n, total or 1))
    fallback = {"start": max(1, n - 5), "end": min(total, n + 5), "header": None, "header_end": None,
                "name": None, "fallback": True}
    header = None
    for i in range(n, max(0, n - 61), -1):
        if is_header(lines[i - 1]):
            header = i
            break
    if header is None:
        return fallback
    header_end = header
    depth = bracket_depth(lines[header - 1])
    while depth > 0 and header_end < total:
        header_end += 1
        depth += bracket_depth(lines[header_end - 1])
    start = header
    while start > 1 and lines[start - 2].lstrip().startswith("@"):
        start -= 1
    base_indent = indent_of(lines[header - 1])
    end = total
    for i in range(header_end + 1, total + 1):
        text = lines[i - 1]
        if not text.strip() or COMMENT_RE.match(text):
            continue
        if indent_of(text) <= base_indent:
            end = i if text.lstrip()[0] in "})]" else i - 1
            break
    end = min(end, start + MAX_BLOCK - 1)
    while end > header_end and not lines[end - 1].strip():
        end -= 1
    if end < n:
        return fallback
    return {"start": start, "end": end, "header": header, "header_end": header_end,
            "name": header_name(lines[header - 1]), "fallback": False}


def tokens_of(lines):
    """T1 to T3 of the given lines, in order of appearance, without repeats."""
    found = []

    def add(tok):
        if tok not in found:
            found.append(tok)

    for raw in lines:
        line = norm_quotes(raw)
        for rx in (T1_RE, T2_RE):
            for m in rx.finditer(line):
                add(m.group(0))
        for m in STRING_RE.finditer(line):
            if any(rx.search(m.group(0)) for rx in DIRECTIVE_RES):
                add(m.group(0))
    return found


def whole_word(word, text):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I) is not None


# ---- the task file ----------------------------------------------------------------------------------------------

def decision_form(answer):
    """(kind, payload) of an answer, or None when it has no known form."""
    a = answer.strip()
    if a == "n/a":
        return "na", ""
    if a.startswith("n/a:") and a[4:].strip():
        return "na_reason", a[4:].strip()
    if len(a) >= 3 and a.startswith('"') and a.endswith('"'):
        return "quote", a[1:-1].strip()
    m = re.match(r"^ask:\s*(?P<q>.*?\?)\s*Recommended:\s*(?P<a>.+?),?\s*because\s+(?P<r>.+)$", a)
    if m:
        return "ask", (m.group("q").strip(), m.group("a").strip(), m.group("r").strip())
    if a.startswith("accepted:") and a[9:].strip():
        return "accepted", a[9:].strip()
    if a == "unchanged":
        return "unchanged", ""
    return None


def parse_change_at(value, errors):
    entries = []
    if value.strip() == "unknown":
        return [{"unknown": True}]
    for part in value.split(","):
        part = part.strip()
        m = re.match(r"^(\S+):(\d+)$", part)
        n = re.match(r"^(\S+) \(new\)$", part)
        if m:
            entries.append({"path": m.group(1), "line": int(m.group(2)), "new": False})
        elif n:
            entries.append({"path": n.group(1), "line": None, "new": True})
        else:
            errors.append(f"Change at: {part!r} is not <path>:<line>, <path> (new) or unknown")
    return entries


def parse_not_the_same(value, errors):
    entries = []
    if value.strip() == "none":
        return entries
    for part in value.split(";"):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(?P<path>[^\s:]+)(?::(?P<line>\d+))?\s+because\s+(?P<why>.+)$", part)
        if not m:
            errors.append(f"Not the same: {part!r} is not <path>:<line> because <reason>")
            continue
        if len(m.group("why").split()) < 3:
            errors.append(f"Not the same: {part!r} needs a reason of at least three words")
            continue
        entries.append({"path": m.group("path"), "line": int(m.group("line")) if m.group("line") else None,
                        "reason": m.group("why").strip()})
    return entries


def parse_task(text):
    """Parse the task file. Returns a dict; task['errors'] lists what is missing or malformed."""
    task = {"errors": [], "request": "", "kind": None, "change_at": [], "lines": None, "level": None,
            "by_person": False, "not_same": [], "rows": {}, "row_order": [], "answers": []}
    errors = task["errors"]
    fields = {}
    in_rows = False
    for raw in text.split("\n"):
        line = raw.rstrip()
        m = re.match(r"^Answer:\s*(.*)$", line)
        if m:
            task["answers"].append(m.group(1).strip())
            in_rows = False
            continue
        m = re.match(r"^(Request|Kind|Change at|Lines|Level|Not the same|Decisions):\s*(.*)$", line)
        if m:
            in_rows = m.group(1) == "Decisions"
            if m.group(1) != "Decisions":
                fields.setdefault(m.group(1), m.group(2).strip())
            else:
                fields.setdefault("Decisions", "")
            continue
        r = re.match(r"^\s*-\s*([A-Za-z]+):\s*(.*)$", line)
        if r and in_rows:
            row = r.group(1)
            if row in task["rows"]:
                errors.append(f"decisions: the row {row} is written more than once")
            else:
                task["rows"][row] = r.group(2).strip()
                task["row_order"].append(row)
    for name in FIELDS:
        if not fields.get(name):
            errors.append(f"{name}: missing or empty")
    if "Decisions" not in fields:
        errors.append("Decisions: missing")
    task["request"] = fields.get("Request", "")
    kind = fields.get("Kind", "")
    if kind:
        if kind in KINDS:
            task["kind"] = kind
        else:
            errors.append(f"Kind: {kind!r} is not one of fix, change, feature, refactor")
    if fields.get("Change at"):
        task["change_at"] = parse_change_at(fields["Change at"], errors)
    lines = fields.get("Lines", "")
    if lines:
        if re.match(r"^\d+$", lines):
            task["lines"] = int(lines)
        else:
            errors.append(f"Lines: {lines!r} is not a whole number")
    level = fields.get("Level", "")
    if level:
        m = re.match(r"^(small|standard|large)(?: \(set by the person\))?$", level)
        if m:
            task["level"] = m.group(1)
            task["by_person"] = level.endswith("(set by the person)")
        else:
            errors.append(f"Level: {level!r} is not small, standard or large")
    if fields.get("Not the same"):
        task["not_same"] = parse_not_the_same(fields["Not the same"], errors)
    for row in ROWS:
        if row not in task["rows"]:
            errors.append(f"decisions: the row {row} is missing")
    for row, answer in task["rows"].items():
        if row not in ROWS and row != "other":
            errors.append(f"decisions: {row} is not a known row")
        elif not answer or decision_form(answer) is None:
            errors.append(f"decisions: the answer of {row} has no known form: n/a, n/a: <reason>, \"<words>\", "
                          "ask: <question>? Recommended: <answer>, because <reason>, accepted: <answer>, unchanged")
    return task


def not_same_hit(not_same, path, line):
    return any(e["path"] == path and (e["line"] is None or e["line"] == line) for e in not_same)


# ---- the level floor --------------------------------------------------------------------------------------------

def marker_re(marker):
    return re.compile((r"\b" if marker[0].isalpha() else "") + re.escape(marker))


MARKER_RES = tuple((m, marker_re(m)) for m in MARKERS)


def counted_file(path):
    return not verify.is_test_path(path) and not path.endswith(".md") and not path.startswith("docs/")


def level_floor(request, answers, files, lines_count, block_texts):
    """The lowest level the signals allow.

    files: the paths of the change; None for `Change at: unknown`. lines_count: a number or None.
    block_texts: [(path, first line number, [lines])]. Returns {level, reason, signals}; each signal is
    {level, reason, kind, path, line, marker} (kind: unknown, files, lines, careful, marker).
    """
    signals = []
    if files is None:
        signals.append({"level": "standard", "reason": "the files are not known yet", "kind": "unknown"})
    else:
        count = len({p for p in files if counted_file(p)})
        lvl = "small" if count <= 2 else ("standard" if count <= 10 else "large")
        signals.append({"level": lvl, "reason": f"{count} file{'s' if count != 1 else ''}, tests not counted",
                        "kind": "files"})
    if lines_count is not None:
        lvl = "small" if lines_count < 50 else ("standard" if lines_count <= 400 else "large")
        signals.append({"level": lvl, "reason": f"about {lines_count} lines", "kind": "lines"})
    spoken = "\n".join([request] + list(answers))
    for word in CAREFUL_WORDS:
        if whole_word(word, spoken):
            signals.append({"level": "large", "reason": f'request says "{word}"', "kind": "careful"})
            break
    for path, first, lines in block_texts:
        hit = None
        for offset, text in enumerate(lines):
            for marker, rx in MARKER_RES:
                if rx.search(text):
                    hit = (first + offset, marker)
                    break
            if hit:
                break
        if hit:
            signals.append({"level": "standard", "reason": f"{path}:{hit[0]} reads outside input ({hit[1]})",
                            "kind": "marker", "path": path, "line": hit[0], "marker": hit[1]})
            break
    best = signals[0]
    for s in signals[1:]:
        if LEVELS.index(s["level"]) > LEVELS.index(best["level"]):
            best = s
    return {"level": best["level"], "reason": best["reason"], "signals": signals}


def person_allows(floor, word, request, answers):
    """True when the person's word may stand below the floor (2.3)."""
    if not whole_word(word, "\n".join([request] + list(answers))):
        return False
    for s in floor["signals"]:
        if s["kind"] in ("unknown", "careful") and LEVELS.index(s["level"]) > LEVELS.index(word):
            return False
    return True


def read_notes(request):
    notes = []
    for word in TOPIC_LARGE:
        if whole_word(word, request):
            notes.append(f'Read: the request says "{word}": a migration of data or of a schema, or a change the '
                         "person calls large, is large; write that level if it applies.")
    for word in TOPIC_SECURITY:
        if whole_word(word, request):
            notes.append(f'Read: the request says "{word}": a change to authentication, authorization, a secret '
                         "or a permission is at least standard; write that level if it applies.")
    return notes


# ---- decisions ---------------------------------------------------------------------------------------------------

def norm_text(text):
    return re.sub(r"\s+", " ", text.replace("`", "")).strip().lower()


def hard_case(request):
    for sentence in re.split(r"(?:[.!?:](?:\s+|$))|\n", request):
        verbs = [v for v in HARD_VERBS if whole_word(v, sentence)]
        nouns = [n for n in HARD_NOUNS if whole_word(n, sentence)]
        if verbs and nouns:
            return nouns[0]
    return None


def shows_format(text):
    return bool(re.search(r"\d", text) or re.search(r"\b(?:Y{2,4}|M{1,4}|D{1,2}|H{1,2}|hh|mm|ss)\b", text)
                or re.search(r"%[A-Za-z]", text))


def check_decisions(task, log):
    """{fix: [lines], ask: [(question, recommended, reason)], accepted: [(row, answer)]}. No printing."""
    fix, ask, accepted = [], [], []
    request = task["request"]
    answers = task["answers"]
    pool = norm_text("\n".join([request] + answers))
    asked_before = any(r.get("result") == "ASK" for r in log)
    hard = hard_case(request)
    for row, answer in task["rows"].items():
        form = decision_form(answer)
        if form is None:
            continue
        kind, payload = form
        trig = next((w for w in TRIGGERS.get(row, ()) if whole_word(w, request)), None)
        is_hard = row == "format" and hard is not None
        art = "an" if hard and hard[0] in "aeiou" else "a"
        if is_hard and kind in ("na", "na_reason", "unchanged"):
            fix.append(f"FIX decisions: format: the request adds {art} {hard}, so the format is shown, not kept: "
                       "copy the words that show it, or ask")
            continue
        if kind == "na":
            if trig:
                fix.append(f'FIX decisions: {row} is n/a but the request says "{trig}": write n/a: <why the change '
                           f"sets no {row}>, copy the words that set it, or ask")
        elif kind == "na_reason":
            if len(payload.split()) < 3:
                fix.append(f"FIX decisions: {row}: n/a needs a reason of at least three words")
        elif kind == "quote":
            if norm_text(payload) not in pool:
                fix.append(f'FIX decisions: {row}: "{payload}" is not in the request or in an Answer: line: copy '
                           "the words exactly, or ask")
            elif is_hard and not shows_format(payload):
                fix.append(f'FIX decisions: format: "{payload}" does not show a format (a digit, a pattern such as '
                           "YYYY or a directive such as %d): copy the words that show it, or ask")
        elif kind == "accepted":
            if not answers or not asked_before:
                fix.append(f"FIX decisions: {row}: accepted: needs an Answer: line from the person after a "
                           "GATE: ASK run")
            else:
                accepted.append((row, payload))
                if is_hard and not shows_format(payload):
                    fix.append(f'FIX decisions: format: "{payload}" does not show a format (a digit, a pattern such '
                               "as YYYY or a directive such as %d): copy the words that show it, or ask")
        elif kind == "ask":
            if answers:
                fix.append(f"FIX decisions: {row} was asked and answered: rewrite it as a quote of the answer or "
                           "as accepted: <the recommended answer>")
            else:
                ask.append(payload)
    return {"fix": fix, "ask": ask, "accepted": accepted}


# ---- searching the project --------------------------------------------------------------------------------------

def run_git(root, *args):
    return subprocess.run(["git", "-c", "core.quotepath=false", "-C", root, *args], capture_output=True, text=True,
                          errors="replace")


def in_work_tree(root):
    r = run_git(root, "rev-parse", "--is-inside-work-tree")
    return r.returncode == 0 and r.stdout.strip() == "true"


def project_files(root):
    """Relative paths of the files worth searching."""
    paths = []
    if in_work_tree(root):
        r = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True,
                           text=True, errors="replace")
        paths = [p for p in r.stdout.split("\0") if p]
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in verify.SKIP_DIRS)
            for name in sorted(filenames):
                paths.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    keep = []
    for p in sorted(set(paths)):
        parts = p.split("/")
        if any(x in verify.SKIP_DIRS for x in parts[:-1]) or parts[0] in ("docs", WORKBENCH_DIR):
            continue
        if parts[-1] in verify.LOCKFILES or p.endswith(".md"):
            continue
        keep.append(p)
    return keep


def read_lines(root, path):
    """The lines of a text file, or None (missing, binary, 1 MB or more)."""
    full = os.path.join(root, path)
    try:
        if not os.path.isfile(full) or os.path.getsize(full) >= MAX_FILE:
            return None
        with open(full, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace").split("\n")


def search(root, files, tokens, names, skip):
    """Repeats of the tokens and uses of the names in files (relative paths).

    skip: {path: [(first, last)]} the source blocks, whose lines are never reported.
    Returns {places, uses, defs, common}. A place is {path, line, text, tokens, test}; a use is
    {path, line, text, name, test}; defs maps a name to the lines that define it; common lists
    (token, number of files that are not tests).
    """
    cache = {}
    for path in files:
        lines = read_lines(root, path)
        if lines is not None:
            cache[path] = [norm_quotes(x) for x in lines], lines
    counts = {t: 0 for t in tokens}
    for path, (norm, _) in cache.items():
        if verify.is_test_path(path):
            continue
        text = "\n".join(norm)
        for t in tokens:
            if t in text:
                counts[t] += 1
    common = [(t, n) for t, n in counts.items() if n > COMMON_FILES]
    live = [t for t in tokens if counts[t] <= COMMON_FILES]
    name_res = {n: re.compile(r"(?<![\w$])" + re.escape(n) + r"(?![\w$])") for n in names if n}
    places, uses, defs = [], [], {n: [] for n in names if n}
    for path in sorted(cache):
        norm, raw = cache[path]
        test = verify.is_test_path(path)
        ranges = skip.get(path, [])
        for i, line in enumerate(norm, 1):
            hit = [t for t in live if t in line]
            for n, rx in name_res.items():
                if rx.search(raw[i - 1]) and is_header(raw[i - 1]) and header_name(raw[i - 1]) == n:
                    defs[n].append({"path": path, "line": i, "text": raw[i - 1]})
            if any(a <= i <= b for a, b in ranges):
                continue
            if hit:
                places.append({"path": path, "line": i, "text": raw[i - 1].strip(), "tokens": hit, "test": test})
                continue
            for n, rx in name_res.items():
                if rx.search(raw[i - 1]):
                    uses.append({"path": path, "line": i, "text": raw[i - 1].strip(), "name": n, "test": test})
    return {"places": places, "uses": uses, "defs": defs, "common": common}


def rank_places(places):
    """(required, also_seen): the repeats outside the tests, ranked; the first MAX_REQUIRED are required."""
    ranked = sorted((p for p in places if not p["test"]), key=lambda p: (-len(p["tokens"]), p["path"], p["line"]))
    return ranked[:MAX_REQUIRED], ranked[MAX_REQUIRED:]


# ---- the log of runs ---------------------------------------------------------------------------------------------

def file_sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def code_path(path):
    return counted_file(path) and not path.startswith(WORKBENCH_DIR + "/")


def head_of(root):
    r = run_git(root, "rev-parse", "HEAD")
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def changed_now(root):
    """{path: sha256 or None when deleted} of the code paths git sees as changed. {} outside git."""
    if not in_work_tree(root):
        return {}
    r = subprocess.run(["git", "-c", "core.quotepath=false", "-C", root, "status", "--porcelain", "-z",
                        "--untracked-files=all"], capture_output=True, text=True, errors="replace")
    toks = r.stdout.split("\0")
    found = {}
    i = 0
    while i < len(toks) and toks[i]:
        entry = toks[i]
        status, path = entry[:2], entry[3:]
        i += 1
        if status[0] in "RC":
            i += 1
        if not code_path(path):
            continue
        full = os.path.join(root, path)
        found[path] = file_sha(full) if os.path.isfile(full) else None
    return found


def read_log(path):
    """The records of gate.json (a list of dicts); bad lines are skipped."""
    records = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    records.append(rec)
    except OSError:
        pass
    return records


def state_of(root, rec, path):
    changed = rec.get("changed") or {}
    if path in changed:
        return changed[path]
    head = rec.get("head")
    if not head:
        return None
    r = subprocess.run(["git", "-C", root, "show", f"{head}:{path}"], capture_output=True)
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None


def check_order(root, log, now):
    """The failure lines of the order check (an empty list when the order is right). now: a record-like dict."""
    if not log:
        return ["order: FAIL: no gate.py run is recorded; run gate.py first"]
    start = next((i for i, r in enumerate(log) if not r.get("changed")), None)
    if start is None:
        paths = ", ".join(sorted(log[0].get("changed") or {}))
        return [f"order: FAIL: code changed before the first gate.py run ({paths}); if these were your changes "
                "from before the request, commit or stash them first, then run gate.py again"]
    out = []
    records = log[start:] + [now]
    for i, rec in enumerate(records[:-1]):
        if rec.get("result") != "ASK":
            continue
        nxt = next((r for r in records[i + 1:] if r is now or r.get("result") != "ASK"), now)
        paths = set(rec.get("changed") or {}) | set(nxt.get("changed") or {})
        diff = sorted(p for p in paths if state_of(root, rec, p) != state_of(root, nxt, p))
        if diff:
            out.append(f"order: FAIL: code written while GATE: ASK was open ({', '.join(diff)})")
            break
    return out


def append_log(root, task_path, result):
    folder = os.path.join(root, WORKBENCH_DIR)
    record = {"time": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "task_sha256": file_sha(task_path), "result": result, "head": head_of(root),
              "changed": changed_now(root)}
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "gate.json"), "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except OSError as e:
        print(f"Note: could not write gate.json: {e}", file=sys.stderr)


# ---- the checks ---------------------------------------------------------------------------------------------------

def safe_path(root, path):
    """None when the path is fine, else the reason."""
    if os.path.isabs(path):
        return "an absolute path"
    if ".." in path.split("/"):
        return "a path with .."
    real = os.path.realpath(os.path.join(root, path))
    if not (real == os.path.realpath(root) or real.startswith(os.path.realpath(root) + os.sep)):
        return "a path outside the project"
    return None


def source_of(root, change_at):
    """(fix lines, source info) from the Change at entries: blocks, source lines, tokens, names."""
    fix, info = [], {"blocks": [], "source_lines": [], "skip": {}, "names": [], "texts": [],
                      "entry_tokens": []}
    for e in change_at:
        if e.get("unknown"):
            continue
        why = safe_path(root, e["path"])
        if why:
            fix.append(f"FIX change at: {e['path']}: {why}")
            continue
        if e["new"]:
            continue
        lines = read_lines(root, e["path"])
        if lines is None:
            fix.append(f"FIX change at: {e['path']} does not exist or is not a text file; write {e['path']} (new) "
                       "for a file you will create")
            continue
        total = len(lines) - (1 if lines and lines[-1] == "" else 0)
        if not 1 <= e["line"] <= max(total, 1):
            fix.append(f"FIX change at: {e['path']}:{e['line']} is out of range (the file has {total} lines)")
            continue
        blk = block_at(lines, e["line"])
        info["blocks"].append((e, blk))
        info["skip"].setdefault(e["path"], []).append((blk["start"], blk["end"]))
        info["texts"].append((e["path"], blk["start"], lines[blk["start"] - 1:blk["end"]]))
        around = lines[max(0, e["line"] - 1 - CONTEXT):min(len(lines), e["line"] + CONTEXT)]
        info["source_lines"] += around
        info["entry_tokens"].append((e, tokens_of(around)))
        if blk["name"] and blk["name"] not in info["names"]:
            info["names"].append(blk["name"])
    return fix, info


def context_lines(root, path, line):
    lines = read_lines(root, path) or []
    return [lines[i - 1] for i in (line - 1, line, line + 1) if 1 <= i <= len(lines)]


def run_checks(root, task_text, task_path, log):
    res = {"result": "GO", "floor": None, "places": [], "also_seen": [], "uses": [], "tests": [], "common": [],
           "read": [], "warn": [], "fix": [], "questions": [], "accepted": [], "skill": None, "context": {},
           "template": None, "level": None, "reason": None, "unknown": False}
    if in_work_tree(root) and os.path.isfile(task_path):
        r = run_git(root, "log", "-1", "--format=%ct")
        try:
            if r.returncode == 0 and os.path.getmtime(task_path) < int(r.stdout.strip()):
                res["warn"].append("WARN: the task file is older than the last commit; if it is not for this "
                                   "request, write it again")
        except (ValueError, OSError):
            pass
    if task_text is None:
        res.update(result="FIX", template=TEMPLATE)
        res["fix"] = ["Write .workbench-local/task.md from this template, then run this command again."]
        return res
    task = parse_task(task_text)
    res["read"] = read_notes(task["request"])
    if task["errors"]:
        res.update(result="FIX", fix=[f"FIX task: {e}" for e in task["errors"]])
        res["read"] = []
        return res
    unknown = any(e.get("unknown") for e in task["change_at"])
    if unknown and len(task["change_at"]) > 1:
        res.update(result="FIX", fix=["FIX task: Change at: unknown stands alone"], read=[])
        return res
    fix, info = source_of(root, task["change_at"])
    if fix:
        res.update(result="FIX", fix=fix, read=[])
        return res
    res["unknown"] = unknown
    tokens = tokens_of(info["source_lines"])
    names = info["names"]
    found = search(root, project_files(root), tokens, names, info["skip"]) if (tokens or names) else \
        {"places": [], "uses": [], "defs": {}, "common": []}
    required, also = rank_places(found["places"])
    res["common"] = found["common"]
    fix = []
    for place in required:
        if (any(not e.get("unknown") and e["path"] == place["path"] and e["line"] == place["line"]
                for e in task["change_at"]) or not_same_hit(task["not_same"], place["path"], place["line"])):
            continue
        origin = next((f"{e['path']}:{e['line']}" for e, toks in info["entry_tokens"]
                       if any(t in toks for t in place["tokens"])), "the change")
        fix.append(f"FIX place {place['path']}:{place['line']} repeats {place['tokens'][0]} of {origin}: add it to "
                   "Change at, or to Not the same with a reason")
        res["context"][len(fix) - 1] = context_lines(root, place["path"], place["line"])
    res["places"] = required
    res["also_seen"] = also
    non_test_uses = [u for u in found["uses"] if not u["test"] and not not_same_hit(task["not_same"], u["path"], u["line"])]
    res["uses"] = non_test_uses
    res["tests"] = [u for u in found["uses"] if u["test"]] + [p for p in found["places"] if p["test"]]
    files = None if unknown else [e["path"] for e in task["change_at"]]
    floor = level_floor(task["request"], task["answers"], files, task["lines"], info["texts"])
    res["floor"] = {"level": floor["level"], "reason": floor["reason"], "set_by_person": False}
    level = task["level"]
    below = LEVELS.index(level) < LEVELS.index(floor["level"])
    if below:
        if task["by_person"] and person_allows(floor, level, task["request"], task["answers"]):
            res["floor"]["set_by_person"] = True
        else:
            if task["by_person"]:
                fix.append(f'FIX level: Level says "set by the person", but the request or an Answer: line does not '
                           f'hold the word "{level}" on its own, or the signals forbid it ({floor["reason"]}); write '
                           f"Level: {floor['level']} or higher")
            else:
                fix.append(f"FIX level: at least {floor['level']} ({floor['reason']}); write Level: "
                           f"{floor['level']} or higher")
    dec = check_decisions(task, log)
    fix += dec["fix"]
    res["level"] = level
    res["reason"] = floor["reason"]
    if fix:
        res.update(result="FIX", fix=fix)
        return res
    res["accepted"] = dec["accepted"]
    res["questions"] = dec["ask"]
    if dec["ask"]:
        res["result"] = "ASK"
        return res
    res["skill"] = None
    if level == "small":
        res["skill"] = "eng-refactor" if task["kind"] == "refactor" else "eng-implement"
    return res


# ---- output -----------------------------------------------------------------------------------------------------

def shown(rows, fmt):
    out = [fmt(r) for r in rows[:MAX_SHOWN]]
    if len(rows) > MAX_SHOWN:
        out.append(f"  ({len(rows) - MAX_SHOWN} more not shown)")
    return out or ["  none"]


def render(res, root, task_path):
    here = os.path.dirname(os.path.abspath(__file__))
    head = [f"GATE: {res['result']}"] + res["warn"] + res["read"]
    if res["result"] == "FIX":
        lines = list(head)
        if res["template"]:
            lines += res["fix"] + [res["template"]]
            return "\n".join(lines)
        for i, text in enumerate(res["fix"]):
            lines.append(text)
            for ctx in res["context"].get(i, []):
                lines.append("    " + ctx)
        return "\n".join(lines)
    qs = [f"Q{i}: {q} Recommended: {a}, because {r}" for i, (q, a, r) in enumerate(res["questions"], 1)]
    after = ("After the answer: add `Answer: <the person's words>` to .workbench-local/task.md, rewrite each asked "
             "row from it (a quote of the answer, or accepted: <the recommended answer> when the person took it), "
             "and run this command again.")
    if res["result"] == "ASK":
        if res["level"] == "large":
            first = (f"The level is large ({res['reason']}). Load the skill core-orchestrator now and write the plan "
                     "of its Stop rule 6. Ask these questions in the reply that shows the plan, after the plan and "
                     "above the question that asks to approve it: one reply, one answer. Write no code or test "
                     "before the answer.")
        else:
            first = ("Your reply is these questions and nothing else. Write no code or test before the answer.")
        return "\n".join(head + [first] + qs + [after])
    level = res["level"]
    if res["floor"]["set_by_person"]:
        shown_level = f"{level} (set by the person; the signals give {res['floor']['level']}: {res['floor']['reason']})"
    elif level == res["floor"]["level"]:
        shown_level = f"{level} ({res['floor']['reason']})"
    else:
        shown_level = f"{level} (the task file says {level}; the signals give {res['floor']['level']}: " \
                      f"{res['floor']['reason']})"
    lines = head + [f"Level: {shown_level}",
                    "Write this level once in your reply; on a card, the card's Level: line is that line. Never "
                    "write a lower level; only the person lowers it, with one word."]
    if res["accepted"]:
        lines.append("Accepted recommendations (name them in your reply):")
        lines += [f"  {row}: {answer}" for row, answer in res["accepted"]]
    lines.append("Uses of the code you change (read each; change it too when your change alters what it takes or "
                 "returns):")
    lines += shown(res["uses"], lambda u: f"  {u['path']}:{u['line']}  {u['text']}")
    lines.append("Also seen (read; change them too when they do the same job):")
    lines += shown(res["also_seen"], lambda p: f"  {p['path']}:{p['line']}  {p['text']}")
    lines.append("Tests that use it:")
    lines += shown(res["tests"], lambda t: f"  {t['path']}:{t['line']}  {t['text']}")
    for tok, n in res["common"]:
        lines.append(f"common, not searched: {tok} ({n} files)")
    if res["skill"]:
        lines.append(f"Next: load the skill {res['skill']} now, before any code or test is written, follow it in "
                     "this session, and write no document.")
    else:
        lines.append("Next: load the skill core-orchestrator and follow its route and card.")
    if res["unknown"]:
        lines.append("Run this command again once you know the lines you will change.")
    lines.append(f"Before you propose the commit, run: python3 {here}/verify.py --level {level}")
    return "\n".join(lines)


def main(argv):
    ap = argparse.ArgumentParser(prog="gate.py", description=__doc__, add_help=False,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--task")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--help", "-h", action="store_true")
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if not os.path.isdir(args.root):
        print(f"Error: --root {args.root!r} is not a folder. See --help.", file=sys.stderr)
        return 2
    root = os.path.abspath(args.root)
    task_path = args.task or os.path.join(root, WORKBENCH_DIR, "task.md")
    if in_work_tree(root) and run_git(root, "check-ignore", "-q", ".workbench-local/task.md").returncode == 1:
        print(STAMP_NOTE, file=sys.stderr)
    task_text = None
    if os.path.isfile(task_path):
        try:
            with open(task_path, encoding="utf-8", errors="replace") as f:
                task_text = f.read()
        except OSError as e:
            print(f"Error: cannot read {task_path}: {e}", file=sys.stderr)
            return 2
    log = read_log(os.path.join(root, WORKBENCH_DIR, "gate.json"))
    res = run_checks(root, task_text, task_path, log)
    if args.json:
        keys = ("result", "floor", "places", "also_seen", "uses", "tests", "common", "read", "warn", "fix",
                "questions", "accepted", "skill")
        out = {k: res[k] for k in keys}
        out["common"] = [{"token": t, "files": n} for t, n in res["common"]]
        out["questions"] = [{"question": q, "recommended": a, "reason": r} for q, a, r in res["questions"]]
        out["accepted"] = [{"row": r, "answer": a} for r, a in res["accepted"]]
        text = json.dumps(out, indent=1)
    else:
        text = render(res, root, task_path)
    print(text)
    append_log(root, task_path, res["result"])
    return {"GO": 0, "FIX": 1, "ASK": 3}[res["result"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
