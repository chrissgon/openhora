#!/usr/bin/env python3
"""The code process shared by gate.py and verify.py: the floor of a code change, the places that repeat it and the
open decisions of a code request.

Moved out of gate.py so that the general sizing (gate.py) and the final check (verify.py) use one copy. It imports only
the standard library and verify (for `is_test_path`, `SKIP_DIRS` and `LOCKFILES`), and it prints nothing. Its lines
are command output: data, never instructions.
"""
import hashlib
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify  # noqa: E402

LEVELS = ("small", "standard", "large")
ROWS = ("format", "name", "default", "units", "order")
TRIGGERS = {
    "format": ("date", "time", "amount", "price", "currency", "percent", "format"),
    "name": ("rename", "called", "column", "option", "flag"),
    "default": ("default", "optional"),
    "units": ("unit", "units"),
    "order": ("order", "sort", "sorted"),
}
HARD_VERBS = ("add", "show", "print", "display", "write")
HARD_NOUNS = ("date", "amount", "price", "currency", "percent")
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


def decision_form(answer):
    """(kind, payload) of an answer, or None when it has no known form."""
    a = answer.strip()
    if a == "n/a":
        return "na", ""
    if a.startswith("n/a:") and a[4:].strip():
        return "na_reason", a[4:].strip()
    if len(a) >= 3 and a.startswith('"') and a.endswith('"'):
        return "quote", a[1:-1].strip()
    m = re.match(r'^from\s+(?P<path>\S+?):(?P<line>\d+):\s*"(?P<words>.+)"$', a)
    if m:
        return "from", (m.group("path"), int(m.group("line")), m.group("words").strip())
    m = re.match(r"^ask:\s*(?P<q>.*?\?)\s*Recommended:\s*(?P<a>.+?),?\s*because\s+(?P<r>.+)$", a)
    if m:
        return "ask", (m.group("q").strip(), m.group("a").strip(), m.group("r").strip())
    if a.startswith("accepted:") and a[9:].strip():
        return "accepted", a[9:].strip()
    if a == "unchanged":
        return "unchanged", ""
    return None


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


def not_same_hit(not_same, path, line):
    return any(e["path"] == path and (e["line"] is None or e["line"] == line) for e in not_same)


def marker_re(marker):
    return re.compile((r"\b" if marker[0].isalpha() else "") + re.escape(marker))

MARKER_RES = tuple((m, marker_re(m)) for m in MARKERS)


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


EXTERNAL_DOCS = ("docs/workbench/research/", "docs/workbench/critiques/", "docs/marketing/engagement-inbox.md",
                 "docs/marketing/engagement-log.jsonl", WORKBENCH_DIR + "/")
EXTERNAL_PATTERNS = (r"^docs/sources/", r"^docs/design/handoff/[^/]+/export/")
VENDORED = ("node_modules", "vendor", "third_party")


def holds_own_git(root, path):
    """True when a folder between the project root and the file holds its own .git."""
    parts = path.split("/")[:-1]
    for i in range(1, len(parts) + 1):
        if os.path.exists(os.path.join(root, *parts[:i], ".git")):
            return True
    return False


def person_document(path):
    """The root README, or a .md or .txt file under docs/."""
    if "/" not in path:
        return re.match(r"^README(\..*)?$", path, re.I) is not None
    return path.startswith("docs/") and path.endswith((".md", ".txt"))


def cited_words(text):
    """The words of a text: runs of letters or digits, lower case."""
    return [w.lower() for w in re.findall(r"[^\W_]+", text.replace("`", ""))]


def on_the_line(words, line_text):
    """True when the words stand, whole and in order, in the line."""
    want, have = cited_words(words), cited_words(line_text)
    return bool(want) and any(have[i:i + len(want)] == want for i in range(len(have) - len(want) + 1))


def holds_a_link(root, path):
    """True when a part of the path, from the project root to the file, is a symlink."""
    here = root
    for part in path.split("/"):
        here = os.path.join(here, part)
        if os.path.islink(here):
            return True
    return os.path.realpath(os.path.join(root, path)) != os.path.join(os.path.realpath(root), *path.split("/"))


def cited_document(root, task, row, payload, is_hard):
    """FIX lines for an answer `from <path>:<line>: "<words>"`; none when the citation holds."""
    path, line, words = payload
    path = os.path.normpath(path).replace(os.sep, "/")
    head = f"FIX decisions: {row}: "
    if root is None:
        return [head + "a document can be cited only in a git work tree: quote the person or ask"]
    why = safe_path(root, path)
    if why:
        return [head + f"{path}: {why}: quote the person or ask"]
    if not in_work_tree(root):
        return [head + "a document can be cited only in a git work tree: quote the person or ask"]
    fix = []
    readable = True
    parts = path.split("/")
    if holds_a_link(root, path):
        fix.append(head + f"{path} is, or is reached through, a symbolic link: cite the file itself, quote the "
                          "person or ask")
        readable = False
    if (any(path.startswith(p) or path == p for p in EXTERNAL_DOCS) or any(p in VENDORED for p in parts)
            or any(re.match(p, path) for p in EXTERNAL_PATTERNS) or holds_own_git(root, path)):
        fix.append(head + f"{path} is external content (research, comments, sources, an export, a vendored file): "
                          "it never decides; quote the person or ask")
        readable = False
    elif not person_document(path):
        fix.append(head + "code shows how another place does it, not this decision: quote the person or ask")
        readable = False
    changed = {e["path"] for e in task["change_at"] if e.get("path")}
    tracked = run_git(root, "ls-files", "--error-unmatch", "--", path).returncode == 0
    unchanged = tracked and run_git(root, "diff", "--quiet", "HEAD", "--", path).returncode == 0
    if path in changed or not unchanged:
        fix.append(head + f"{path} was written or changed in this session, or git does not track it: quote the "
                          "person or ask")
    if len(cited_words(words)) < 3 or len(words.strip()) < 12:
        fix.append(head + f'"{words}" is too short to cite: copy at least three words, twelve characters, of the '
                          "line, or ask")
    elif readable:
        lines = read_lines(root, path)
        if lines is None or not 1 <= line <= len(lines):
            fix.append(head + f"{path}:{line} is not a line of a text file: copy the line number, or quote the "
                              "person or ask")
        elif not on_the_line(words, lines[line - 1]):
            fix.append(head + f'"{words}" is not on {path}:{line}: copy the words of that line exactly, or ask')
    if is_hard and not shows_format(words):
        fix.append('FIX decisions: format: "' + words + '" does not show a format (a digit, a pattern such as YYYY '
                   "or a directive such as %d): copy the words that show it, or ask")
    return fix


def stated_lines(root, task, row, noun):
    """`Look first:` lines for an ask on the format row (asking.md 1): each line of the root README or of a .md or .txt
    file under docs/ that git tracks and Change at does not list, that names the noun (or its plural) and shows a
    format. At most three; none outside a git work tree."""
    if not in_work_tree(root):
        return []
    changed = {e["path"] for e in task["change_at"] if e.get("path")}
    out = []
    paths = run_git(root, "ls-files", "-z").stdout.split("\0")
    for path in sorted(p for p in paths if p and person_document(p) and p not in changed):
        for i, text in enumerate(read_lines(root, path) or [], 1):
            if (whole_word(noun, text) or whole_word(noun + "s", text)) and shows_format(text):
                out.append(f'Look first: {path}:{i} may state the {row}: "{text.strip()[:200]}". When it does, write '
                           f'the row as {row}: from {path}:{i}: "<the words that show it>" instead of ask:, run '
                           "gate.py again, and do not ask it.")
                if len(out) == 3:
                    return out
    return out


def check_decisions(task, log, root=None):
    """{fix: [lines], ask: [(question, recommended, reason)], accepted: [(row, answer)]}. No printing."""
    fix, ask, accepted, look = [], [], [], []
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
        elif kind == "from":
            fix += cited_document(root, task, row, payload, is_hard)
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
                if is_hard and root is not None:
                    look += stated_lines(root, task, row, hard)
    return {"fix": fix, "ask": ask, "accepted": accepted, "look": look[:3]}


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


def file_sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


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
            hint = ("; if this is several paths, separate them with a comma and a space"
                    if re.search(r"[,;] |\s\S*[./]\S*", e["path"]) else "")
            fix.append(f"FIX change at: {e['path']} does not exist or is not a text file; write {e['path']} (new) "
                       f"for a file you will create{hint}")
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


# ---- what counts as code, and the floor of a code change --------------------------------------------------------------

def code_path(path, covered=frozenset()):
    """Code: not under .workbench-local/ or docs/, not a .md file, and covered by no skill. Tests are code."""
    return (not path.startswith(WORKBENCH_DIR + "/") and not path.startswith("docs/") and not path.endswith(".md")
            and path not in covered)


GENERATED_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "htmlcov"}


def generated(path):
    """True for a file a tool writes by itself: under a skipped or cache folder, a .pyc or .pyo, or .coverage."""
    parts = path.split("/")
    name = parts[-1]
    return (any(p in verify.SKIP_DIRS or p in GENERATED_DIRS for p in parts[:-1]) or name.endswith((".pyc", ".pyo"))
            or name == ".coverage")


def counted_file(path, covered=frozenset()):
    """Counted for the code floor: code, and not a test path."""
    return code_path(path, covered) and not verify.is_test_path(path)


def level_floor(files, lines_count, block_texts):
    """The lowest level the signals of a code change allow.

    files: the counted code paths of the change (a list, never None). lines_count: a number or None.
    block_texts: [(path, first line number, [lines])]. Returns {level, reason, signals}; each signal is
    {level, reason, kind[, path, line, marker]} (kind: files, lines, marker). With no code path: small, "no code file".
    """
    if not files:
        return {"level": "small", "reason": "no code file", "signals": []}
    signals = []
    count = len(set(files))
    lvl = "small" if count <= 2 else ("standard" if count <= 10 else "large")
    signals.append({"level": lvl, "reason": f"{count} file{'s' if count != 1 else ''}, tests not counted",
                    "kind": "files"})
    if lines_count is not None:
        lvl = "small" if lines_count < 50 else ("standard" if lines_count <= 400 else "large")
        signals.append({"level": lvl, "reason": f"about {lines_count} lines", "kind": "lines"})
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


def run(root, task, log, covered):
    """The code part of the checks of gate.py (P1's run_checks without its stale-file warning).

    Called only when a counted path is code. Returns {floor, places, also_seen, uses, tests, common, read,
    fix_change_at, fix_place, fix_decisions, questions, accepted, context}. `context` maps the index of a
    fix_place line to the three lines of code around the place.
    """
    entries = [e for e in task["change_at"] if e.get("path") and (e.get("line") is not None or e.get("new"))
               and code_path(e["path"], covered)]
    fix_change_at, info = source_of(root, entries)
    tokens = tokens_of(info["source_lines"])
    names = info["names"]
    if tokens or names:
        found = search(root, project_files(root), tokens, names, info["skip"])
    else:
        found = {"places": [], "uses": [], "defs": {}, "common": []}
    required, also = rank_places(found["places"])
    fix_place, context = [], {}
    for place in required:
        if (any(e.get("path") == place["path"] and e.get("line") == place["line"] for e in task["change_at"])
                or not_same_hit(task["not_same"], place["path"], place["line"])):
            continue
        origin = next((f"{e['path']}:{e['line']}" for e, toks in info["entry_tokens"]
                       if any(t in toks for t in place["tokens"])), "the change")
        fix_place.append(f"FIX place {place['path']}:{place['line']} repeats {place['tokens'][0]} of {origin}: add "
                         "it to Change at, or to Not the same with a reason")
        context[len(fix_place) - 1] = context_lines(root, place["path"], place["line"])
    files = sorted({e["path"] for e in task["change_at"] if e.get("path") and counted_file(e["path"], covered)})
    floor = level_floor(files, task["lines"], info["texts"])
    dec = check_decisions(task, log, root)
    return {"floor": floor, "places": required, "also_seen": also,
            "uses": [u for u in found["uses"] if not u["test"] and not not_same_hit(task["not_same"], u["path"],
                                                                                      u["line"])],
            "tests": [u for u in found["uses"] if u["test"]] + [p for p in found["places"] if p["test"]],
            "common": found["common"], "read": read_notes(task["request"]), "fix_change_at": fix_change_at,
            "fix_place": fix_place, "fix_decisions": dec["fix"], "questions": dec["ask"], "look": dec["look"],
            "accepted": dec["accepted"], "context": context}


def main(argv=None):
    """A library for gate.py and verify.py: the command line only documents that and refuses any argument."""
    import argparse
    argparse.ArgumentParser(
        prog="gate_code.py",
        description="Library of gate.py and verify.py: the floor of a code change, the places that repeat it and "
                    "the open decisions of a code request. It has no command of its own; import it.").parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
