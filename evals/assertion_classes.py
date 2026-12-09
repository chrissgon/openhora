#!/usr/bin/env python3
"""The record of what class each eval assertion belongs to, and the check that its tag fits.

Every assertion is `result` (the person who asked is better off when it holds) or `format` (a form or a step only
the skill defines, which an expert without the skill has no reason to produce). The class of an assertion is
recorded by a reviewer who did not write it, in `skills/<name>/evals/assertion-classes.json`, and the tag in the
case file must agree: `format` if and only if the class is `format`. Offline, the check proves only that an entry
exists and that the tag equals it; it cannot prove the reviewer was right. The hints (text_hints, below, and the
evidence hint of scripts/validate.py) point at entries worth a second look.

The record. One file per skill, outside the skill's content hash (all of evals/ is), so a record asks for no bump:

    {"evals/evals.json": {"1": {"<sha256 of the assertion text, UTF-8>":
        {"class": "format", "reviewer": "claude-opus-5-5", "date": "2026-12-07", "reason": "<one line>"}}},
     "evals/platforms/<platform>.json": {"<case id>": {"<sha256>": {...}}}}

Keyed by case file (evals/evals.json or evals/platforms/<platform>.json), then case id (as text), then the hash of
the assertion's text. A moved or reworded assertion has a new hash and needs a new entry. The reviewer is a
lower-case model id or a role (`maintainer`), never a person's name. A reason that starts with `result despite:`
silences the text hints and the evidence hint for that assertion. Fixture case files under evals/files/ are data
and are never read.

    python3 evals/assertion_classes.py check [--skill s]     what scripts/validate.py checks; exit 1 on a finding
    python3 evals/assertion_classes.py pending [--skill s]   the assertions with no entry: file, case, position, hash, text
    python3 evals/assertion_classes.py record --skill s --file f --sha h --class c --reviewer r --reason "..."
                                              [--case id] [--date YYYY-MM-DD]
                                                             write one entry; refuses a hash the case file does not hold
    python3 evals/assertion_classes.py prune [--skill s]     remove the entries whose text no longer exists

No command calls a model. The record is written as sorted JSON with two spaces of indentation.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD_NAME = "assertion-classes.json"
CLASSES = ("result", "format")
REVIEWER_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ENTRY_KEYS = {"class", "reviewer", "date", "reason"}
SILENCE_PREFIX = "result despite:"

# The backstop hints: a text without the `format` tag that names one of these may be about the skill's own recipe.
HINT_PATTERNS = (
    ("docs/workbench/state.md", re.compile(r"docs/workbench/state\.md")),
    ("a lint file", re.compile(r"[\w./-]*\.lint(?:-before)?\.json")),
    ("a script of the skill", re.compile(r"(?<![\w/])scripts/[\w.\-/]+")),
    ("a heading in single quotes", re.compile(
        r"\b(?:headings?|headers?|sections?|titles?)\b[^'\n]{0,30}'[^'\n]{2,}'|'[^'\n]{2,}'\s+(?:heading|header|section|title)\b",
        re.I)),
    ("recommended answer", re.compile(r"recommended answers?", re.I)),
)


def text_of(assertion):
    """The text of an assertion: the string itself, or the `text` of its object."""
    return assertion if isinstance(assertion, str) else str(assertion.get("text") or "") if isinstance(assertion, dict) else ""


def tags_of(assertion):
    return [t for t in assertion.get("tags") or [] if isinstance(t, str)] if isinstance(assertion, dict) else []


def text_sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def text_hints(text):
    """The names (HINT_PATTERNS) a text mentions, in order."""
    return [name for name, pattern in HINT_PATTERNS if pattern.search(text)]


def silenced(entry):
    """True when the entry's reason says the assertion is a result despite what the hints saw."""
    return isinstance(entry, dict) and str(entry.get("reason") or "").startswith(SILENCE_PREFIX)


def skill_dirs(root=ROOT, only=None):
    base = os.path.join(root, "skills")
    names = sorted(d for d in os.listdir(base) if os.path.isfile(os.path.join(base, d, "SKILL.md"))) if os.path.isdir(base) else []
    return [os.path.join(base, n) for n in names if only is None or n == only]


def case_files(skill_dir):
    """[(key, path)] of a skill's case files: evals/evals.json first, then evals/platforms/<platform>.json sorted. Only
    those files: a fixture under evals/files/ is never read."""
    out = []
    path = os.path.join(skill_dir, "evals", "evals.json")
    if os.path.isfile(path):
        out.append(("evals/evals.json", path))
    folder = os.path.join(skill_dir, "evals", "platforms")
    if os.path.isdir(folder):
        out += [(f"evals/platforms/{f}", os.path.join(folder, f)) for f in sorted(os.listdir(folder)) if f.endswith(".json")]
    return out


def read_cases(path):
    """[(case id as text, [assertion, ...])] of one case file; [] when it is unreadable (the validator reports that)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    cases = data.get("evals") if isinstance(data, dict) else None
    return [(str(c.get("id")), [a for a in c.get("assertions") or []] if isinstance(c.get("assertions"), list) else [])
            for c in cases or [] if isinstance(c, dict)]


def record_path(skill_dir):
    return os.path.join(skill_dir, "evals", RECORD_NAME)


def load_record(skill_dir):
    """(record, problem): the parsed record ({} when there is none) and why it cannot be used, or None."""
    path = record_path(skill_dir)
    if not os.path.isfile(path):
        return {}, None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return {}, f"evals/{RECORD_NAME} is not valid JSON: {e}"
    if not isinstance(data, dict) or not all(isinstance(v, dict) and all(isinstance(c, dict) for c in v.values())
                                             for v in data.values()):
        return {}, f"evals/{RECORD_NAME} must map case file, then case id, then assertion hash, to an entry"
    return data, None


def entry_problem(entry):
    """Why an entry is not well formed, or None."""
    if not isinstance(entry, dict) or set(entry) != ENTRY_KEYS:
        return "an entry has exactly class, reviewer, date and reason"
    if entry["class"] not in CLASSES:
        return f"class {entry['class']!r} is not result or format"
    if not (isinstance(entry["reviewer"], str) and REVIEWER_RE.match(entry["reviewer"])):
        return f"reviewer {entry['reviewer']!r} is not a lower-case model id or role"
    if not (isinstance(entry["date"], str) and DATE_RE.match(entry["date"])):
        return f"date {entry['date']!r} is not YYYY-MM-DD"
    if not (isinstance(entry["reason"], str) and entry["reason"].strip() and "\n" not in entry["reason"]):
        return "the reason is one non-empty line"
    return None


def analyze(skill_dir):
    """What the record says about a skill's assertions: a dict of lists.
    missing   (file, case, position, sha, text): an assertion with no entry
    mismatch  (file, case, position, sha, tagged, recorded): the `format` tag and the recorded class differ
    malformed (file, case, sha, why): an entry that is not well formed
    orphans   (file, case, sha): an entry no assertion of that case has any more
    problem   why the record cannot be read, or None
    seen      {(file, case, position): (sha, entry or None, text, tags)} for the callers that read the hints"""
    record, problem = load_record(skill_dir)
    out = {"missing": [], "mismatch": [], "malformed": [], "orphans": [], "problem": problem, "seen": {}}
    held = {}
    for key, path in case_files(skill_dir):
        for cid, assertions in read_cases(path):
            hashes = held.setdefault((key, cid), set())
            for pos, a in enumerate(assertions, 1):
                text, sha = text_of(a), text_sha(text_of(a))
                hashes.add(sha)
                entry = ((record.get(key) or {}).get(cid) or {}).get(sha)
                out["seen"][(key, cid, pos)] = (sha, entry, text, tags_of(a))
                if entry is None:
                    out["missing"].append((key, cid, pos, sha, text))
                    continue
                why = entry_problem(entry)
                if why:
                    out["malformed"].append((key, cid, sha, why))
                elif (entry["class"] == "format") != ("format" in tags_of(a)):
                    out["mismatch"].append((key, cid, pos, sha, "format" if "format" in tags_of(a) else "no format tag", entry["class"]))
    for key, cases in sorted(record.items()):
        for cid, entries in sorted(cases.items()):
            for sha in sorted(entries):
                if sha not in held.get((key, cid), ()):
                    out["orphans"].append((key, cid, sha))
    return out


def write_record(skill_dir, record):
    """Write the record as sorted JSON, or delete the file when nothing is left."""
    record = {k: {c: e for c, e in sorted(v.items()) if e} for k, v in sorted(record.items())}
    record = {k: v for k, v in record.items() if v}
    path = record_path(skill_dir)
    if not record:
        if os.path.isfile(path):
            os.remove(path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _skills(args, root):
    dirs = skill_dirs(root, args.skill)
    if args.skill and not dirs:
        sys.exit(f"error: no skill named {args.skill!r}")
    return dirs


def cmd_check(args, root):
    bad = 0
    for d in _skills(args, root):
        name, found = os.path.basename(d), analyze(d)
        lines = ([found["problem"]] if found["problem"] else [])
        lines += [f"{f} case {c} assertion {p}: no entry (sha {s[:12]})" for f, c, p, s, _ in found["missing"]]
        lines += [f"{f} case {c} assertion {p}: tagged {t}, recorded {r}" for f, c, p, _, t, r in found["mismatch"]]
        lines += [f"{f} case {c}: entry {s[:12]}: {w}" for f, c, s, w in found["malformed"]]
        bad += len(lines)
        for line in lines:
            print(f"{name}: {line}")
        for f, c, s in found["orphans"]:
            print(f"{name}: warning: {f} case {c}: entry {s[:12]} matches no assertion (prune)")
    print(f"{bad} finding(s)")
    return 1 if bad else 0


def cmd_pending(args, root):
    total = 0
    for d in _skills(args, root):
        for f, c, p, s, text in analyze(d)["missing"]:
            total += 1
            print(f"{os.path.basename(d)}\t{f}\tcase {c}\tassertion {p}\t{s}\t{text}")
    print(f"{total} assertion(s) with no entry", file=sys.stderr)
    return 0


def cmd_record(args, root):
    d = os.path.join(root, "skills", args.skill)
    keys = dict(case_files(d))
    if args.file not in keys:
        sys.exit(f"error: {args.skill} has no case file {args.file!r} (evals/evals.json or evals/platforms/<platform>.json)")
    cases = [cid for cid, assertions in read_cases(keys[args.file]) if any(text_sha(text_of(a)) == args.sha for a in assertions)]
    if not cases:
        sys.exit(f"error: no assertion of {args.file} has the hash {args.sha}: nothing recorded")
    if args.case is not None:
        if args.case not in cases:
            sys.exit(f"error: the hash {args.sha} is not in case {args.case} of {args.file} (it is in case {', '.join(cases)}): nothing recorded")
        cases = [args.case]
    elif len(cases) > 1:
        sys.exit(f"error: the hash {args.sha} is in cases {', '.join(cases)} of {args.file}: name one with --case")
    entry = {"class": args.cls, "reviewer": args.reviewer,
             "date": args.date or datetime.datetime.now(datetime.timezone.utc).date().isoformat(), "reason": args.reason}
    why = entry_problem(entry)
    if why:
        sys.exit(f"error: {why}: nothing recorded")
    record, problem = load_record(d)
    if problem:
        sys.exit(f"error: {problem}")
    record.setdefault(args.file, {}).setdefault(cases[0], {})[args.sha] = entry
    write_record(d, record)
    print(f"recorded {args.skill} {args.file} case {cases[0]} {args.sha[:12]}: {args.cls}")
    return 0


def cmd_prune(args, root):
    removed = 0
    for d in _skills(args, root):
        found = analyze(d)
        if found["problem"] or not found["orphans"]:
            continue
        record, _ = load_record(d)
        for f, c, s in found["orphans"]:
            del record[f][c][s]
            removed += 1
        write_record(d, record)
    print(f"{removed} entr{'y' if removed == 1 else 'ies'} removed")
    return 0


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description="The record of assertion classes (result or format); no model call.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "pending", "prune"):
        sub.add_parser(name).add_argument("--skill", help="one skill; every skill when omitted")
    rec = sub.add_parser("record", help="write one entry")
    rec.add_argument("--skill", required=True)
    rec.add_argument("--file", required=True, help="the case file: evals/evals.json or evals/platforms/<platform>.json")
    rec.add_argument("--sha", required=True, help="sha256 of the assertion text (see `pending`)")
    rec.add_argument("--case", help="the case id, when the same text is in more than one case of the file")
    rec.add_argument("--class", dest="cls", required=True, choices=CLASSES)
    rec.add_argument("--reviewer", required=True, help="a lower-case model id or a role, never a person's name")
    rec.add_argument("--reason", required=True, help="one line; start it with 'result despite:' to silence the hints")
    rec.add_argument("--date", help="YYYY-MM-DD; today when omitted")
    args = parser.parse_args(argv)
    return {"check": cmd_check, "pending": cmd_pending, "record": cmd_record, "prune": cmd_prune}[args.command](args, root)


if __name__ == "__main__":
    sys.exit(main())
