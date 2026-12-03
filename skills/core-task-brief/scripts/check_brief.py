#!/usr/bin/env python3
"""Check a task brief written from assets/brief.md.

Usage:
  python3 check_brief.py --brief <file> --project <dir> [--skills-dir <dir>] [--flow-task <flow>:<key>]

Prints {"ok": bool, "problems": [...]} on stdout. Exit 0: the brief passes. Exit 1: it has problems.
Exit 2: bad input (a message on stderr, nothing on stdout).

--skills-dir is the folder of skills the brief's Skill is looked up in. Without it the script uses
$WORKBENCH_ROOT/skills; with neither it exits 2 and says which to give. --flow-task reads
$WORKBENCH_ROOT/flows/<flow>.json directly (the script imports nothing from runtime/) and requires the
brief's Review to be at least the class of the first review task downstream of that flow task.
"""
import argparse
import json
import os
import re
import sys

KINDS = ("code", "content", "research", "asset")
REVIEWS = ("standard", "hard-limit")
REQUIRED = (
    "Task", "Kind", "Skill", "Anchors", "Change", "Invariants", "Acceptance",
    "Out of scope", "Stop if", "Review", "Assumptions",
)
KNOWN = REQUIRED + ("Run", "Result")
STATE_FILE = "docs/workbench/state.md"
FIRST_STOP = "an anchor does not match the code"
REVIEW_SKILLS = ("eng-code-review", "core-critique")
WINDOW = 3
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SPAN = re.compile(r"(`+)(.+?)\1")


class BadInput(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("check_brief.py: %s\n" % message)
        sys.exit(2)


def parse_sections(text):
    """Return ({heading: body}, [duplicate headings]) for the `## ` headings outside code fences."""
    sections, duplicates = {}, []
    current, buf, fence = None, [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
            fence = not fence
        if not fence and line.startswith("## "):
            if current is not None:
                sections[current] = "\n".join(buf)
            current, buf = line[3:].strip(), []
            if current in sections:
                duplicates.append(current)
            continue
        if current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf)
    return sections, duplicates


def lines_of(body):
    return [l.strip() for l in body.splitlines() if l.strip()]


def item_text(line):
    return re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line).strip()


def one_word(body):
    lines = lines_of(body)
    if len(lines) != 1:
        return None
    return lines[0].strip("` ")


def leading_word(body):
    lines = lines_of(body)
    if not lines:
        return None
    m = re.match(r"^[-*\s`]*([A-Za-z][A-Za-z-]*)(?=$|[\s:`*])", lines[0])
    return m.group(1) if m else None


def side_effects_of(skill_md):
    """The non-empty side effects a SKILL.md frontmatter declares, as a list of words."""
    with open(skill_md, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return None
    lines = m.group(1).splitlines()
    for i, line in enumerate(lines):
        mm = re.match(r"^\s*side_effects:\s*(.*)$", line)
        if not mm:
            continue
        value = mm.group(1).split("#")[0].strip()
        if value.startswith("["):
            return [w.strip(" \"'") for w in value.strip("[]").split(",") if w.strip(" \"'")]
        if value:
            return [value]
        found = []
        for nxt in lines[i + 1:]:
            item = re.match(r"^\s+-\s*(\S.*)$", nxt)
            if not item:
                break
            found.append(item.group(1).strip(" \"'"))
        return found
    return []


def check_skill(body, skills_dir, problems):
    name = one_word(body)
    if not name or not NAME.match(name):
        problems.append("Skill must be the name of one folder of the skills folder, found `%s`." % (name or ""))
        return
    md = os.path.join(skills_dir, name, "SKILL.md")
    if not os.path.isfile(md):
        problems.append("Skill `%s` is not a folder of the skills folder (%s has no SKILL.md)." % (name, name))
        return
    effects = side_effects_of(md)
    if effects is None:
        problems.append("Skill `%s` has no readable frontmatter, so its side effects cannot be checked." % name)
    elif effects:
        problems.append(
            "Skill `%s` declares a side effect (%s): a task with a side effect is never delegated." % (name, ", ".join(effects))
        )


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read().splitlines()


def check_anchors(body, kind, project, problems):
    items = [l for l in lines_of(body) if re.match(r"^(?:[-*+]|\d+[.)])\s", l)]
    if not items:
        problems.append("Anchors needs at least one item.")
        return
    if kind != "code":
        return
    root = os.path.realpath(project)
    for raw in items:
        item = item_text(raw)
        spans = [m.group(2) for m in SPAN.finditer(item)]
        where = re.match(r"^(.+):(\d+)$", spans[0].strip()) if spans else None
        if not where:
            problems.append("Anchor `%s` is not written `path:line`, then the line's current text." % item[:80])
            continue
        rel, number = where.group(1).strip(), int(where.group(2))
        quoted = spans[1] if len(spans) > 1 else None
        if quoted is None:
            m = re.search(r'"([^"]+)"', item[item.find(spans[0]) + len(spans[0]):])
            quoted = m.group(1) if m else None
        if not quoted or len(re.sub(r"\s", "", quoted)) < 3:
            problems.append("Anchor %s:%d must quote at least 3 non-space characters of the line." % (rel, number))
            continue
        target = os.path.realpath(os.path.join(root, rel))
        if os.path.isabs(rel) or not (target == root or target.startswith(root + os.sep)):
            problems.append("Anchor %s:%d is not a path inside the project." % (rel, number))
            continue
        if not os.path.isfile(target):
            problems.append("Anchor %s:%d: the file does not exist in the project." % (rel, number))
            continue
        file_lines = read_lines(target)
        lo, hi = max(1, number - WINDOW), min(len(file_lines), number + WINDOW)
        needle = quoted.strip()
        window = [file_lines[i - 1] for i in range(lo, hi + 1)] if lo <= hi else []
        if not any(needle in l for l in window):
            problems.append(
                "Anchor %s:%d: the quoted text is not within %d lines of line %d." % (rel, number, WINDOW, number)
            )


def check_result(body, kind, problems):
    lines = lines_of(body)
    if not lines:
        return
    if kind != "code":
        return
    pattern = re.compile(r"^-\s+Check:\s+`[^`]+`\s*(?:→|->)\s*before:\s*`[^`]*`;\s*after:\s*`[^`]+`\s*$")
    checks = [l for l in lines if l.startswith("- Check:")]
    if not checks:
        problems.append("Result of a code brief needs a line `- Check: `<command>` → before: `<text>`; after: `<text>``.")
    elif not any(pattern.match(l) for l in checks):
        problems.append(
            "Result Check line is malformed: it needs a command span, `before:` and a non-empty `after:` text."
        )


def check_run(body, problems):
    forms = (
        re.compile(r"^-\s+Attempt:\s+\d+$"),
        re.compile(r"^-\s+Model:\s+[A-Za-z0-9][A-Za-z0-9._:/@+-]*$"),
        re.compile(r"^-\s+Rerun:\s+(?:pending|passed|failed)$"),
        re.compile(r"^-\s+Changes requested:\s+attempt\s+\d+$"),
    )
    seen = {}
    for line in lines_of(body):
        if not any(f.match(line) for f in forms):
            problems.append("Run line is malformed: `%s`." % line[:80])
            continue
        key = line[1:].split(":")[0].strip()
        seen[key] = seen.get(key, 0) + 1
        if seen[key] == 2 and key in ("Attempt", "Model", "Rerun"):
            problems.append("Run has more than one %s line." % key)


def flow_review_class(flow_task, workbench_root):
    flow, _, key = flow_task.partition(":")
    if not NAME.match(flow) or not NAME.match(key):
        raise BadInput("--flow-task must be <flow>:<key>, both lowercase words joined by hyphens, got `%s`." % flow_task)
    path = os.path.join(workbench_root, "flows", flow + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as err:
        raise BadInput("cannot read the flow file %s: %s" % (path, err))
    tasks = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
        raise BadInput("%s has no list of tasks." % path)
    if key not in [t.get("key") for t in tasks]:
        raise BadInput("the flow `%s` has no task `%s`." % (flow, key))
    dist, frontier, d = {key: 0}, [key], 0
    while frontier:
        d += 1
        nxt = []
        for t in tasks:
            k = t.get("key")
            if k not in dist and any(x in frontier for x in (t.get("depends_on") or [])):
                dist[k] = d
                nxt.append(k)
        frontier = nxt
    best = None
    for t in tasks:
        k = t.get("key")
        if k in dist and k != key and t.get("skill") in REVIEW_SKILLS:
            cls = t.get("review") or "standard"
            rank = (dist[k], 0 if cls == "hard-limit" else 1)
            if best is None or rank < best[0]:
                best = (rank, k, cls)
    return (best[1], best[2]) if best else (None, None)


def check_brief(text, project, skills_dir, flow_task=None, workbench_root=None):
    problems = []
    sections, duplicates = parse_sections(text)
    for name in duplicates:
        problems.append("Section %s appears more than once." % name)
    for name in REQUIRED:
        if name not in sections:
            problems.append("Section %s is missing." % name)

    def body(name):
        return sections.get(name)

    if body("Task") is not None and len(lines_of(body("Task"))) != 1:
        problems.append("Task must be one non-empty line: what is delivered.")
    kind = None
    if body("Kind") is not None:
        word = one_word(body("Kind"))
        if word in KINDS:
            kind = word
        else:
            problems.append("Kind must be one of %s, found `%s`." % (", ".join(KINDS), word or ""))
    if body("Skill") is not None:
        check_skill(body("Skill"), skills_dir, problems)
    if body("Anchors") is not None:
        check_anchors(body("Anchors"), kind, project, problems)
    if body("Change") is not None and not lines_of(body("Change")):
        problems.append("Change is empty.")
    if body("Invariants") is not None and not any(re.match(r"^\d+[.)]\s+\S", l) for l in lines_of(body("Invariants"))):
        problems.append("Invariants needs at least one numbered item.")
    if body("Acceptance") is not None:
        acc = body("Acceptance")
        if not lines_of(acc):
            problems.append("Acceptance needs at least one criterion.")
        elif kind == "code" and not SPAN.search(acc):
            problems.append("Acceptance of a code brief needs at least one command in a code span.")
    if body("Out of scope") is not None:
        if not lines_of(body("Out of scope")):
            problems.append("Out of scope is empty.")
        elif STATE_FILE not in [item_text(l).strip("` ") for l in lines_of(body("Out of scope"))]:
            problems.append("Out of scope must list %s." % STATE_FILE)
    if body("Stop if") is not None:
        items = lines_of(body("Stop if"))
        if not items or FIRST_STOP not in item_text(items[0]).lower():
            problems.append("The first line of Stop if must be `%s`." % FIRST_STOP)
    review = None
    if body("Review") is not None:
        word = leading_word(body("Review"))
        if word in REVIEWS:
            review = word
        else:
            problems.append("Review must start with one of %s, found `%s`." % (", ".join(REVIEWS), word or ""))
    if body("Assumptions") is not None and not lines_of(body("Assumptions")):
        problems.append("Assumptions is empty: write the assumptions, or `none`.")
    if body("Run") is not None:
        check_run(body("Run"), problems)
    if body("Result") is not None:
        check_result(body("Result"), kind, problems)
    if flow_task and review == "standard":
        review_key, floor = flow_review_class(flow_task, workbench_root)
        if floor == "hard-limit":
            problems.append(
                "Review is standard, but the review task `%s` after `%s` is hard-limit: the brief may raise a class, never lower it."
                % (review_key, flow_task.partition(":")[2])
            )
    elif flow_task:
        flow_review_class(flow_task, workbench_root)
    return problems


def main(argv=None):
    ap = Parser(
        prog="check_brief.py",
        description="Check a task brief. Prints {\"ok\": bool, \"problems\": [...]}; exit 0 ok, 1 not ok, 2 bad input.",
    )
    ap.add_argument("--brief", required=True, metavar="<file>", help="the brief to check")
    ap.add_argument("--project", required=True, metavar="<dir>", help="the project the brief's anchors are read in")
    ap.add_argument("--skills-dir", metavar="<dir>", help="folder of skills; default $WORKBENCH_ROOT/skills")
    ap.add_argument("--flow-task", metavar="<flow>:<key>", help="check Review against the review task downstream of this flow task")
    args = ap.parse_args(argv)
    root = os.environ.get("WORKBENCH_ROOT")
    try:
        skills_dir = args.skills_dir or (os.path.join(root, "skills") if root else None)
        if not skills_dir:
            raise BadInput("give --skills-dir <dir>, or set WORKBENCH_ROOT so that the skills are $WORKBENCH_ROOT/skills.")
        if not os.path.isdir(skills_dir):
            raise BadInput("the skills folder %s is not a folder." % skills_dir)
        if not os.path.isdir(args.project):
            raise BadInput("the project %s is not a folder." % args.project)
        if args.flow_task and not root:
            raise BadInput("--flow-task reads $WORKBENCH_ROOT/flows/<flow>.json: set WORKBENCH_ROOT.")
        try:
            with open(args.brief, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as err:
            raise BadInput("cannot read the brief %s: %s" % (args.brief, err))
        problems = check_brief(text, args.project, skills_dir, args.flow_task, root)
    except BadInput as err:
        sys.stderr.write("check_brief.py: %s\n" % err)
        return 2
    print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
