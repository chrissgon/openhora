"""The round-3 compile of the path B pilot (PILOT-R3-SPEC section 3): the closed targets of a project, the pick prompt and its parser, and the
compile of a pick into a project flow file, with a report. Pure and deterministic; standard library only, Python 3.9.
It calls no model, no runtime operation and no network; it reads the skills' declared facts and one git listing.

This is round 3's copy of round-2/compile.py, with three changes:
  1. every task it writes has "web": false, so each step sees the whole project;
  2. preset_fixes.json may add tasks to a flow ("add"): build-feature, fix-bug and improve-code get one fix step between the
     review and the pull request;
  3. a flow may have up to 30 tasks (MAX_NODES).

Usage:
  python3 evals/pilots/path-b/round-3/compile.py --project <dir> [--pick <id>]... [--accept <skill>]... [--name <flow>]
                                         [--targets] [--hidden] [--prompt --request <text>]

  --targets            print the closed list of targets of the project, as JSON
  --hidden             print the presets that do not compile alone on the project, as JSON {preset: code}
  --prompt --request   print the pick prompt for the request, with the documents the request names
  (neither)            print the compile of the picks (the flow file and its report), as JSON
  --pick <id>          a target id; repeat for each target (a new target is new:<template>=<slug>)
  --accept <skill>     accept the offered dependent of that name; repeat for each
  --name <flow>        the flow's name (default pb-x-0)

A refusal prints "Error: <code>: <message>" on stderr and exits 3; a usage error exits 2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(ROOT, "runtime"))
import flow_files  # noqa: E402
import skill_meta  # noqa: E402

MAX_NODES = 30
TASK_COST_USD = 1.0
TASK_TIMEOUT_S = 1800
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,48}")
STAND_IN = re.compile(r"\bor\b[^|]*?\b(the user|the user's|the person|the person's|the request)\b", re.I)
PER_TASK = ("<task>", "<change>", "<NNNN>", "<title>")        # placeholders never offered as new: and never pulled
EXCLUDED_DATA = ("docs/workbench/state.md", "docs/workbench/runtime.json")   # never a data edge, never a dependent trigger
PLACEHOLDER = re.compile(r"<[^<>/]*>")                         # runtime/plan.py PLACEHOLDER
WORKBENCH = "docs/workbench/"
PROCESS_TOKENS = ("<feature>", "<task>", "<change>")
KIND_ORDER = {"preset": 0, "doc": 1, "section": 2, "new": 3}
CODES = ("no-picks", "duplicate-pick", "not-a-member", "bad-slug", "slug-exists", "two-code-presets",
         "pr-without-review", "unmet-row", "order-conflict", "document-before-code-writes-tracked", "too-large", "two-slugs",
         "unknown-target")
PICK_CODES = ("no-targets-line", "no-reason-line", "empty", "not-a-member", "bad-slug", "slug-exists", "duplicate-pick", "unknown-target")
PROMPT_HEAD = ("You decide what a request changes in a project. Choose targets from the list below and nothing else.\n"
               "\n"
               "The request:\n")
PROMPT_TAIL = """
How to choose:
1. A preset is a whole process: it writes every document its line lists, and changes code when its line says so. Pick a preset only when the request asks for that whole process. When the request asks only for some of the documents a preset writes, pick their doc, section or new targets instead.
2. A doc target changes that whole document; a section target (path#heading) changes only that section.
3. A new target writes one new document. Write one new line for each document to be written, each with its own slug: copy the line and replace <slug> with a short name of lowercase letters, digits and hyphens.
4. Pick every target the request needs and none it does not need. Doc, section and new targets may be picked together with a preset.
5. Pick a doc or section target only when the request asks to change what that document says. A document the request only reads from is not a target, and neither is a document that another picked target only records something in: that target's own step records it.

Reply in exactly this form and nothing else:
Targets:
- <target>
- <target>
Reason: <one line>"""
NAMED_LINES = 60
NAMED_LINE_CHARS = 200
NAMED_TOTAL_CHARS = 6000
REPAIR_TAIL = "\n\nYour earlier reply was:\n{reply}\n\nIt was refused: {code}: {message}\nChoose again from the same list, and reply in the same form."


def _code_areas() -> tuple:
    with open(os.path.join(ROOT, "runtime", "roles.json"), encoding="utf-8") as f:
        return tuple(json.load(f)["code_areas"])


CODE_AREAS = _code_areas()


class CompileError(Exception):
    """A refusal of the compile; .code is one of CODES and .args[0] a one-line message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class PickError(Exception):
    """A reply that is not a valid pick; .code is one of PICK_CODES and .args[0] a one-line message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# ---- the artifact matching (byte for byte the runtime's plan.py) ---------------------------------------------

def normal(path) -> str:
    """A declared path with each placeholder read as a wildcard (runtime/plan.py normal)."""
    return PLACEHOLDER.sub("*", path)


def same_artifact(declared_input, declared_output) -> bool:
    """runtime/plan.py same_artifact: equal once placeholders are wildcards, or the input is a folder the output is under."""
    wanted = normal(declared_input)
    found = normal(declared_output)
    return found == wanted or (wanted.endswith("/") and found.startswith(wanted))


def _pattern(path: str):
    """A path as a regular expression: each placeholder stands for one or more characters of one segment."""
    return re.compile("[^/]+".join(re.escape(p) for p in PLACEHOLDER.split(path)))


def linked(w: str, r: str) -> bool:
    """True when the write w reaches the read r."""
    if same_artifact(r, w):
        return True
    if r.endswith("/") and w.startswith(r):
        return True
    return bool(_pattern(r).fullmatch(w) or _pattern(w).fullmatch(r))


def _bind(path: str, mapping: dict) -> str:
    for token, value in mapping.items():
        path = path.replace(token, value)
    return path


def _exists(path: str, files) -> bool:
    if path.endswith("/"):
        return any(f.startswith(path) for f in files)
    if PLACEHOLDER.search(path):
        rx = _pattern(path)
        return any(rx.fullmatch(f) for f in files)
    return path in files


# ---- the skills' facts ----------------------------------------------------------------------------------------

def skill_set(root=ROOT) -> list:
    """The names of the skills of the default pack: every skills/*/SKILL.md except the optional area asst-."""
    folder = os.path.join(root, "skills")
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted(n for n in names if not n.startswith("asst-") and os.path.isfile(os.path.join(folder, n, "SKILL.md")))


def _cells(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def required_cells(skill_md: str, declared_inputs: list) -> list:
    """flow_files.required_rows line by line, with the cell kept: [(artifact cell text, paths)], the paths in the order
    of their first occurrence in the cell (the longer path first on a tie)."""
    lines = skill_md.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == "## Inputs")
    except StopIteration:
        return []
    header, artifact, required, out = None, None, None, []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if header is not None:
                break
            continue
        cells = _cells(line)
        if header is None:
            header = [c.lower() for c in cells]
            if "artifact" not in header or "required" not in header:
                return []
            artifact, required = header.index("artifact"), header.index("required")
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        if len(cells) <= max(artifact, required) or cells[required].strip().lower() != "yes":
            continue
        cell = cells[artifact]
        paths = [p for p in declared_inputs if p in cell]
        if paths:
            out.append((cell, sorted(paths, key=lambda p: (cell.find(p), -len(p)))))
    return out


def pilot_rows(skill_md, declared_inputs) -> list:
    """The pilot's reading of the required rows (deviation D8): a row that offers "or the user's words" is a request
    stand-in and is dropped; the paths of a row joined by "and" (and no "or") are separate required rows; the paths of
    the other rows are alternatives. Returns a list of groups, each a list of alternative paths."""
    groups = []
    for cell, paths in required_cells(skill_md, declared_inputs):
        if STAND_IN.search(cell):
            continue
        current = [paths[0]]
        end = cell.find(paths[0]) + len(paths[0])
        for path in paths[1:]:
            at = cell.find(path)
            between = cell[end:at] if at >= end else ""
            if re.search(r"\band\b", between, re.I) and not re.search(r"\bor\b", between, re.I):
                groups.append(current)
                current = [path]
            else:
                current.append(path)
            end = max(end, at + len(path))
        groups.append(current)
    return groups


def facts(root=ROOT) -> dict:
    """{skill: {"declared", "rows", "runnable"}} for the skills of skill_set(root): declared is skill_meta.declared(...),
    rows is pilot_rows(...), and runnable is true when the skill has a runtime manifest (C1)."""
    out = {}
    for name in skill_set(root):
        folder = os.path.join(root, "skills", name)
        declared = skill_meta.declared(folder)
        with open(os.path.join(folder, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        out[name] = {"declared": declared, "rows": pilot_rows(text, declared["inputs"]),
                     "runnable": os.path.isfile(os.path.join(folder, "evals", "runtime-manifest.json"))}
    return out


# ---- the project ----------------------------------------------------------------------------------------------

def view_of(project) -> dict:
    """The one function that reads a project: {"files": {rel: sha256}, "tracked": [...], "headings": {rel: [...]},
    "flows": {name: parsed project flow file}}. Paths are relative, with forward slashes, and sorted; links are not
    followed and .git/ is left out."""
    project = os.fspath(project)
    files = {}
    for folder, dirs, names in os.walk(project, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != ".git" and not os.path.islink(os.path.join(folder, d)))
        for n in sorted(names):
            full = os.path.join(folder, n)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            rel = os.path.relpath(full, project).replace(os.sep, "/")
            with open(full, "rb") as f:
                files[rel] = hashlib.sha256(f.read()).hexdigest()
    tracked = []
    try:
        done = subprocess.run(["git", "-C", project, "ls-files", "-z"], capture_output=True, check=False)
        if done.returncode == 0:
            tracked = sorted(p for p in done.stdout.decode("utf-8", "replace").split("\0") if p)
    except OSError:
        tracked = []
    headings = {}
    for rel in sorted(files):
        if rel.endswith(".md") and (rel.startswith("docs/") or rel == "AGENTS.md"):
            with open(os.path.join(project, rel), encoding="utf-8", errors="replace") as f:
                headings[rel] = [line[3:].rstrip() for line in f.read().splitlines() if line.startswith("## ")]
    flows = {}
    prefix = flow_files.PROJECT_DIR + "/"
    for rel in sorted(files):
        if rel.startswith(prefix) and rel.endswith(".json") and "/" not in rel[len(prefix):]:
            full = os.path.join(project, rel)
            if os.path.getsize(full) > flow_files.PROJECT_FILE_BYTES:
                continue
            try:
                with open(full, encoding="utf-8") as f:
                    flows[rel[len(prefix):-len(".json")]] = json.load(f)
            except (OSError, ValueError):
                continue
    return {"files": dict(sorted(files.items())), "tracked": tracked, "headings": headings, "flows": flows}


# ---- the targets ----------------------------------------------------------------------------------------------

def _fixes() -> dict:
    with open(os.path.join(HERE, "preset_fixes.json"), encoding="utf-8") as f:
        return json.load(f)


def _fixed_tasks(name: str, data: dict) -> list:
    """The tasks of a flow, copied, with the fixes of preset_fixes.json applied for its name, in the fixed order.
    A fix has "add" (tasks the flow does not have), "depends_on" and "text" (by task key) and "order" (every key)."""
    tasks = [dict(t) for t in data["tasks"]]
    fix = _fixes().get(name)
    if not fix:
        return tasks
    added = [dict(t) for t in fix.get("add", [])]
    taken = {t["key"] for t in tasks} & {t["key"] for t in added}
    if taken:
        raise AssertionError(f"preset_fixes.json adds {sorted(taken)} to the flow {name}, which already has it")
    tasks += added
    by = {t["key"]: t for t in tasks}
    needed = set(fix.get("depends_on", {})) | set(fix.get("text", {})) | set(fix.get("order", []))
    if not needed <= set(by):
        raise AssertionError(f"preset_fixes.json names {sorted(needed - set(by))} of the flow {name}, which it does not have")
    for key, dependencies in fix.get("depends_on", {}).items():
        by[key]["depends_on"] = list(dependencies)
    for key, text in fix.get("text", {}).items():
        by[key]["text"] = text
    if fix.get("order"):
        tasks = [by[k] for k in fix["order"]]
    return tasks


def _presets(view: dict, root: str, F: dict) -> dict:
    """{name: {"title", "tasks"}} of the kept presets: no parameters, only skill tasks (known skills), and every
    ops-pull-request task depends directly on an eng-code-review task, after the fixes."""
    sources = []
    folder = os.path.join(root, "flows")
    if os.path.isdir(folder):
        for fn in sorted(os.listdir(folder)):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(folder, fn), encoding="utf-8") as f:
                        sources.append((fn[:-5], json.load(f)))
                except (OSError, ValueError):
                    continue
    seen = {n for n, _ in sources}
    for name, data in sorted((view.get("flows") or {}).items()):
        if not name.startswith("pb-") and name not in seen:
            sources.append((name, data))
    out = {}
    excluded = _fixes().get("_excluded", {})
    for name, data in sources:
        if name in excluded or not isinstance(data, dict) or "params" in data or flow_files.problems(data, name, root):
            continue
        if not all("skill" in t and t["skill"] in F for t in data["tasks"]):
            continue
        if not all(F[t["skill"]]["runnable"] for t in data["tasks"]):
            continue
        tasks = _fixed_tasks(name, data)
        skill_of = {t["key"]: t["skill"] for t in tasks}
        if all(any(skill_of.get(d) == "eng-code-review" for d in t.get("depends_on", []))
               for t in tasks if t["skill"] == "ops-pull-request"):
            out[name] = {"title": data["title"], "tasks": tasks}
    return out


def _owned_md(F: dict) -> list:
    """[(skill, declared output)] of the .md outputs outside docs/workbench/, in skill order. A path outside docs/
    is left out unless a code task owns it: the runtime never returns such a file of a document task to the project."""
    return [(s, o) for s in sorted(F) if F[s]["runnable"] for o in F[s]["declared"]["outputs"]
            if o.endswith(".md") and not o.startswith(WORKBENCH)
            and (o.startswith("docs/") or F[s]["declared"]["area"] in CODE_AREAS)]


DOC_SKIP = ("docs/workbench/", "docs/engineering/plans/", "docs/engineering/reviews/")


def _preset_note(title: str, tasks: list, F: dict, files: dict) -> str:
    """C4: "<title>. Writes <documents>." and, for a preset that changes code, what it does to the code."""
    docs = []
    for t in tasks:
        for out in F[t["skill"]]["declared"]["outputs"]:
            if (out.endswith(".md") and out.startswith("docs/") and not out.startswith(DOC_SKIP)
                    and "<NNNN>" not in out and out not in docs):
                docs.append(out)
    shown = [d + (" (exists)" if d in files else "") for d in docs]
    if not shown:
        listed = "no document"
    elif len(shown) == 1:
        listed = shown[0]
    else:
        listed = ", ".join(shown[:-1]) + " and " + shown[-1]
    skills = {t["skill"] for t in tasks}
    tail = (" Changes code; ends at a pull request." if "ops-pull-request" in skills
            else " Changes code." if "eng-implement" in skills else "")
    return f"{title.rstrip('.')}. Writes {listed}.{tail}"


def _raw_table(view: dict, root: str, F: dict) -> list:
    """The closed list with the facts compile needs: id, kind, note, and path, heading, template, owner, output."""
    files = view["files"]
    entries = []
    for name, preset in _presets(view, root, F).items():
        entries.append({"id": "preset:" + name, "kind": "preset",
                        "note": _preset_note(preset["title"], preset["tasks"], F, files)})
    owned = _owned_md(F)
    docs = {}
    for skill, out in owned:
        if not PLACEHOLDER.search(out):
            docs.setdefault(out, (skill, out))
    for rel in sorted(files):
        if rel.endswith(".md") and not rel.startswith(WORKBENCH) and rel not in docs:
            for skill, out in owned:
                if PLACEHOLDER.search(out) and _pattern(out).fullmatch(rel):
                    docs[rel] = (skill, out)
                    break
    for path, (skill, out) in sorted(docs.items()):
        here = path in files
        entries.append({"id": "doc:" + path, "kind": "doc", "note": "exists" if here else "missing",
                        "path": path, "owner": skill, "output": out})
        if here:
            for heading in dict.fromkeys(view["headings"].get(path, [])):
                entries.append({"id": f"doc:{path}#{heading}", "kind": "section", "note": "", "path": path,
                                "heading": heading, "owner": skill, "output": out})
    for skill, out in owned:
        if len(PLACEHOLDER.findall(out)) == 1 and not any(t in out for t in PER_TASK):
            entries.append({"id": f"new:{out}=<slug>", "kind": "new", "note": skill, "template": out, "owner": skill})
    return sorted(entries, key=lambda e: (KIND_ORDER[e["kind"]], e["id"]))


def _hidden(view: dict, root: str, F: dict, raw: list) -> dict:
    """C3: {preset name: code} of the presets that do not compile alone on the project."""
    out = {}
    for entry in raw:
        if entry["kind"] != "preset":
            continue
        try:
            _close(view, root, F, raw, [entry["id"]], (), "pb-x-0", set())
        except CompileError as e:
            out[entry["id"][7:]] = e.code
    return out


def _table(view: dict, root: str, F: dict) -> list:
    """The closed list of targets: the raw table without the presets that do not compile alone (C3)."""
    raw = _raw_table(view, root, F)
    hidden = _hidden(view, root, F, raw)
    return [e for e in raw if not (e["kind"] == "preset" and e["id"][7:] in hidden)]


def hidden_presets(view, root=ROOT) -> dict:
    """C3: {preset name: code of its refusal} for the presets that are not offered on the project."""
    F = facts(root)
    return _hidden(view, root, F, _raw_table(view, root, F))


def targets(view, root=ROOT) -> list:
    """The closed list of targets: [{"id", "kind", "note"}], sorted by kind (preset, doc, section, new) and id."""
    return [{"id": e["id"], "kind": e["kind"], "note": e["note"]} for e in _table(view, root, facts(root))]


# ---- the pick -------------------------------------------------------------------------------------------------

def named_documents(request, project, view) -> list:
    """C9: [(path, text)] of the documents of docs/ (not docs/workbench/) whose file name is made of request words."""
    words = set(re.findall(r"[a-z0-9]+", request.lower()))
    shown, total, over = [], 0, False
    for rel in sorted(view["files"]):
        if not (rel.endswith(".md") and rel.startswith("docs/") and not rel.startswith(WORKBENCH)):
            continue
        parts = [p for p in re.split(r"[-_.]", os.path.basename(rel)[:-3].lower()) if p]
        if not parts or not all(p in words or p + "s" in words for p in parts):
            continue
        if over:
            shown.append((rel, "(not shown: over the size limit)"))
            continue
        with open(os.path.join(os.fspath(project), rel), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()[:NAMED_LINES]
        text = "\n".join(line[:NAMED_LINE_CHARS] for line in lines)
        if total + len(text) > NAMED_TOTAL_CHARS:
            over = True
            shown.append((rel, "(not shown: over the size limit)"))
        else:
            total += len(text)
            shown.append((rel, text))
    return shown


def pick_prompt(request, target_list, documents=()) -> str:
    """The prompt of the pick call: the request and the closed list, the documents the request names, and the one
    form of the reply."""
    lines = [f"- {t['id']} — {t['note']}" if t["note"] else f"- {t['id']}" for t in target_list]
    named = ""
    if documents:
        named = ("\nThe documents the request names, as they are now (the first 60 lines of each):\n"
                 + "".join(f"\n### {path}\n{text}\n" for path, text in documents))
    return PROMPT_HEAD + f"{request}\n\nThe targets:\n" + "\n".join(lines) + "\n" + named + PROMPT_TAIL


def repair_prompt(request, target_list, reply, code, message, documents=()) -> str:
    """C7: the pick prompt followed by the refused reply and the refusal."""
    return pick_prompt(request, target_list, documents) + REPAIR_TAIL.format(reply=str(reply)[:2000], code=code, message=message)


def _member_code(item: str, target_list, view):
    """None when item is a member of the list, else the code of the refusal: not-a-member, bad-slug or slug-exists."""
    if item in {t["id"] for t in target_list if t["kind"] in ("preset", "doc", "section")}:
        return None
    outside = item[4:] if item.startswith(("doc:", "new:")) else ""
    if outside.endswith(".md") or ".md#" in outside or ".md=" in outside:
        if not outside.startswith("docs/"):
            return "unknown-target"
    if not item.startswith("new:") or "=" not in item:
        return "not-a-member"
    template, _, slug = item[4:].partition("=")
    if template not in {t["id"][4:-len("=<slug>")] for t in target_list if t["kind"] == "new"}:
        return "not-a-member"
    if not SLUG.fullmatch(slug):
        return "bad-slug"
    if PLACEHOLDER.sub(slug, template) in view["files"]:
        return "slug-exists"
    return None


def _cut_note(item: str, target_list, view) -> str:
    """The id of a bullet "<id> — <note>": the longest start that is a member, so an id that holds " — " (a heading)
    survives; when none is, the text before the first separator."""
    parts = item.split(" — ")
    for k in range(len(parts), 0, -1):
        candidate = " — ".join(parts[:k]).strip()
        if _member_code(candidate, target_list, view) is None:
            return candidate
    return parts[0].strip()


def parse_pick(reply, target_list, view) -> list:
    """The ids of a reply in the form of pick_prompt, in reply order; PickError when the reply is not that form or
    names something outside the list."""
    lines = [line for line in reply.splitlines() if not line.strip().startswith("```")]
    start = next((i for i, line in enumerate(lines) if line.strip() == "Targets:"), None)
    if start is None:
        raise PickError("no-targets-line", "the reply has no line 'Targets:'")
    items, closed = [], False
    for line in lines[start + 1:]:
        text = line.strip()
        if text.startswith("Reason:"):
            closed = True
            break
        if text.startswith("- "):
            items.append(_cut_note(text[2:].strip(), target_list, view))
    if not closed:
        raise PickError("no-reason-line", "the reply has no line 'Reason:' after the targets")
    if not items:
        raise PickError("empty", "the reply names no target")
    if len(set(items)) != len(items):
        raise PickError("duplicate-pick", "a target is named twice")
    for item in items:
        code = _member_code(item, target_list, view)
        if code:
            raise PickError(code, f"{item}: not a valid target ({code})")
    return items


# ---- the compile ----------------------------------------------------------------------------------------------

def _capture(template: str, path: str) -> dict:
    """The placeholders of a declared path bound to what a file at `path` has in their place."""
    tokens = PLACEHOLDER.findall(template)
    m = re.fullmatch("([^/]+)".join(re.escape(p) for p in PLACEHOLDER.split(template)), path)
    return dict(zip(tokens, m.groups())) if m else {}


def _io(F: dict, skill: str, mapping: dict) -> tuple:
    d = F[skill]["declared"]
    writes = []
    for p in d["outputs"] + d["updates"]:
        b = _bind(p, mapping)
        if b not in EXCLUDED_DATA and b not in writes:
            writes.append(b)
    reads = []
    for p in d["inputs"]:
        b = _bind(p, mapping)
        if b not in EXCLUDED_DATA and b not in reads:
            reads.append(b)
    return writes, reads


def _node(F, skill, key, title, text, tag, mapping, milestone=False, deps=(), extras=None) -> dict:
    writes, reads = _io(F, skill, mapping)
    return {"key": key, "skill": skill, "title": title, "text": text, "tag": tag, "milestone": milestone,
            "deps": list(deps), "map": mapping, "extras": dict(extras or {}), "writes": writes, "reads": reads}


def _reaches(constraints: set, start_key: str, goal: str) -> bool:
    """True when the constraints put start_key before goal, directly or through other tasks."""
    seen, todo = set(), [start_key]
    while todo:
        k = todo.pop()
        if k == goal:
            return True
        if k not in seen:
            seen.add(k)
            todo += [b for a, b in constraints if a == k]
    return False


def _topological(nodes: list, constraints: set, start: dict) -> list:
    """The nodes in an order where each constraint (a, b) puts a before b; the first free node by `start` goes first.
    A circle of constraints raises order-conflict."""
    left = {n["key"]: n for n in nodes}
    waiting = {k: {a for a, b in constraints if b == k and a in left} for k in left}
    out = []
    while left:
        free = sorted((k for k in left if not waiting[k]), key=lambda k: start[k])
        if not free:
            raise CompileError("order-conflict", "the tasks need each other in a circle: " + ", ".join(sorted(left)))
        k = free[0]
        out.append(left.pop(k))
        for w in waiting.values():
            w.discard(k)
    return out


def _soft_constraints(nodes: list, constraints: set) -> None:
    """C5: a writer before a reader of what it writes (any declared input), unless the reader also feeds the writer or
    the constraint would close a circle. Adds to constraints in place; the order of nodes decides the order of tries."""
    for b in nodes:
        for a in nodes:
            if a is b:
                continue
            a_feeds_b = any(linked(w, r) for w in a["writes"] for r in b["reads"])
            b_feeds_a = any(linked(w, r) for w in b["writes"] for r in a["reads"])
            if a_feeds_b and not b_feeds_a and not _reaches(constraints, b["key"], a["key"]):
                constraints.add((a["key"], b["key"]))


def _pin_met_rows(unmet: list, place: dict, constraints: set) -> None:
    """Pin the provider that the order met for each required row, so that the soft pass cannot move it behind its reader.
    The pins agree with the current order, so they never close a circle. Adds to constraints in place."""
    for b, providers in unmet:
        a = min((a for a in providers if place[a["key"]] < place[b["key"]]), key=lambda a: place[a["key"]])
        constraints.add((a["key"], b["key"]))


def compile(view, root, picks, accept=(), name="pb-x-0") -> dict:
    """Compile picks into a project flow file and its report: {"flow", "report"}. Raises CompileError.
    The order of the picks decides nothing: the picks are put in the order of the list of targets, and the tasks are
    ordered by what each one needs. A dependent that would be refused when accepted is not offered."""
    F = facts(root)
    table = _table(view, root, F)
    listing = [{"id": e["id"], "kind": e["kind"], "note": e["note"]} for e in table]
    picks = list(picks)
    if not picks:
        raise CompileError("no-picks", "no target is picked")
    if len(set(picks)) != len(picks):
        raise CompileError("duplicate-pick", "a target is picked twice")
    for item in picks:
        code = _member_code(item, listing, view)
        if code:
            raise CompileError(code, f"{item}: not a valid target ({code})")
    if not flow_files.NAME.fullmatch(name):
        raise CompileError("bad-slug", f"{name}: the flow name must be lowercase words joined by hyphens")
    rank = {e["id"]: (KIND_ORDER[e["kind"]], e["id"]) for e in table}
    picks.sort(key=lambda p: rank.get(p, (KIND_ORDER["new"], p)))
    base = _close(view, root, F, table, picks, (), name, set())
    blocked = set()
    for candidate in base["report"]["dependents"]:
        try:
            _close(view, root, F, table, picks, [candidate], name, set())
        except CompileError:
            blocked.add(candidate)
    out = _close(view, root, F, table, picks, accept, name, blocked) if (accept or blocked) else base
    out["report"]["dependents_refused"] = sorted(blocked)
    own = os.path.join(root, "flows")
    out["report"]["shadowed"] = sorted(n for n in (view.get("flows") or {}) if not n.startswith("pb-")
                                       and os.path.isfile(os.path.join(own, n + ".json")))
    return out


def _close(view, root, F, table, picks, accept, name, blocked) -> dict:
    """The closure of the picks, which are already checked and in their fixed order."""
    by_id = {e["id"]: e for e in table if e["kind"] != "new"}
    files = view["files"]
    presets = _presets(view, root, F)

    # 8.2 the process slug
    preset_names = [p[7:] for p in picks if p.startswith("preset:")]
    new_picks = []
    for p in picks:
        if p.startswith("new:"):
            template, _, slug = p[4:].partition("=")
            owner = next(e["owner"] for e in table if e["kind"] == "new" and e["template"] == template)
            new_picks.append({"id": p, "template": template, "slug": slug, "owner": owner, "into": None})
    for n in new_picks:
        for flow in preset_names:
            hit = next((t["key"] for t in presets[flow]["tasks"] if t["skill"] == n["owner"]), None)
            if hit:
                n["into"] = (flow, hit)
                break
    bound = [n for n in new_picks if n["into"]]
    if len(bound) > 1:
        raise CompileError("two-slugs", "more than one new document binds into a preset node: one process has one slug")
    slug = bound[0]["slug"] if bound else name
    process = {token: slug for token in PROCESS_TOKENS}

    # 8.3 the preset nodes
    multi = len(preset_names) > 1
    preset_nodes = []
    code_presets = 0
    for flow in preset_names:
        tasks = presets[flow]["tasks"]
        if any(F[t["skill"]]["declared"]["area"] in CODE_AREAS for t in tasks):
            code_presets += 1
        rename = (lambda k, f=flow: f"{f}-{k}") if multi else (lambda k: k)
        for t in tasks:
            text = t["text"]
            for token in PROCESS_TOKENS:
                text = text.replace(token, slug)
            mapping = dict(process)
            for n in bound:
                if n["into"] == (flow, t["key"]):
                    mapping.update({PLACEHOLDER.findall(n["template"])[0]: n["slug"]})
            extras = {k: t[k] for k in ("web", "sources", "draft_passes") if k in t}
            preset_nodes.append(_node(F, t["skill"], rename(t["key"]), t["title"], text, "preset", mapping,
                                      bool(t.get("milestone", False)), [rename(d) for d in t.get("depends_on", [])],
                                      extras))
    if code_presets > 1:
        raise CompileError("two-code-presets", "two picked presets each hold a code task")

    # 8.4 the named nodes
    named, counters = [], {"doc": 0, "new": 0}
    for p in picks:
        if p.startswith("preset:") or (p.startswith("new:") and next(n for n in new_picks if n["id"] == p)["into"]):
            continue
        if p.startswith("new:"):
            n = next(n for n in new_picks if n["id"] == p)
            counters["new"] += 1
            path = PLACEHOLDER.sub(n["slug"], n["template"])
            mapping = {PLACEHOLDER.findall(n["template"])[0]: n["slug"], "<task>": slug, "<change>": slug}
            named.append(_node(F, n["owner"], f"new-{counters['new']}", f"Write {path}", f"Write {path} for this request.",
                               "named", mapping))
            continue
        e = by_id[p]
        counters["doc"] += 1
        mapping = _capture(e["output"], e["path"]) if PLACEHOLDER.search(e["output"]) else {}
        if e["kind"] == "section":
            title = f"Update {e['heading']} in {e['path']}"
            text = (f"Update the section \"## {e['heading']}\" of {e['path']} for this request. Change only that "
                    f"section, and what must follow from it in the same document.")
        elif e["path"] in files:
            title = f"Update {e['path']}"
            text = (f"Update {e['path']} for this request. Change what the request needs and keep the rest of the "
                    f"document as it is.")
        else:
            title, text = f"Write {e['path']}", f"Write {e['path']} for this request."
        named.append(_node(F, e["owner"], f"doc-{counters['doc']}", title, text, "named", mapping))

    # 8.7 required rows and pulls (the preset and the named nodes first, then the dependents)
    pulled, dependent, resolving = [], [], set()

    def closure():
        return pulled + preset_nodes + named + dependent

    def owner_of(path):
        return next((s for s in sorted(F) if F[s]["runnable"] for o in F[s]["declared"]["outputs"] if same_artifact(path, o)), None)

    def met(bound_paths, node):
        others = [n for n in closure() if n is not node]
        return any(_exists(b, files) or any(linked(w, b) for o in others for w in o["writes"]) for b in bound_paths)

    def check_rows(node):
        for group in F[node["skill"]]["rows"]:
            bound_paths = [_bind(g, node["map"]) for g in group]
            if met(bound_paths, node):
                continue
            at = next((i for i, g in enumerate(group) if not any(t in g for t in PER_TASK) and owner_of(g)), None)
            if at is None:
                raise CompileError("unmet-row", f"{node['skill']}: no task can write {' or '.join(group)}")
            owner = owner_of(group[at])
            if owner in {n["skill"] for n in closure()} or owner == node["skill"] or owner in resolving:
                continue
            resolving.add(owner)
            path = bound_paths[at]
            mapping = dict(process)
            out = next((o for o in F[owner]["declared"]["outputs"] if same_artifact(group[at], o)), None)
            if out:
                mapping.update(_capture(out, path))
            pseudo = _node(F, owner, "", "", "", "pulled", mapping)
            check_rows(pseudo)
            pseudo.update({"title": f"Write {path}", "text": f"Write {path} so that the later tasks of this request have it."})
            pulled.append(pseudo)
            resolving.discard(owner)

    for node in preset_nodes + named:
        check_rows(node)

    # 8.6 the dependents
    in_closure = {n["skill"] for n in closure()}
    offered = {}
    for skill in sorted(F):
        if skill in in_closure or not F[skill]["runnable"]:
            continue
        reads = [r for r in F[skill]["declared"]["inputs"] if r not in EXCLUDED_DATA]
        written = sorted({w for n in closure() for w in n["writes"] for r in reads if linked(w, r)})
        owned_files = sorted(f for f in files if f.endswith(".md") and not f.startswith(WORKBENCH) and any(
            f == o or (PLACEHOLDER.search(o) and _pattern(o).fullmatch(f)) for o in F[skill]["declared"]["outputs"]))
        if written and owned_files and skill not in blocked:
            offered[skill] = (written, owned_files)
    accepted = sorted(s for s in set(accept) if s in offered)
    ignored = sorted(s for s in set(accept) if s not in offered)
    for i, skill in enumerate(accepted, 1):
        written, owned_files = offered[skill]
        text = (f"{', '.join(written)}, written by the earlier tasks of this request, changed. Bring "
                f"{', '.join(owned_files)} in line with it: change only what that change makes wrong.")
        dependent.append(_node(F, skill, f"dep-{i}", f"Bring {owned_files[0]} in line", text, "dependent", {}))
    for node in dependent:
        check_rows(node)

    # 8.8 order and size
    for i, node in enumerate(pulled, 1):
        node["key"] = f"pull-{i}"
    nodes = closure()
    if len(nodes) > MAX_NODES:
        raise CompileError("too-large", f"the closure has {len(nodes)} tasks; at most {MAX_NODES}")

    # the order: by what each task needs; the list order (pulled, preset, named, dependent) breaks ties
    start = {n["key"]: i for i, n in enumerate(nodes)}
    constraints = {(d, n["key"]) for n in nodes for d in n["deps"]}
    unmet = []
    for b in nodes:
        for group in F[b["skill"]]["rows"]:
            bound_paths = [_bind(g, b["map"]) for g in group]
            if any(_exists(p, files) for p in bound_paths):
                continue
            providers = [a for a in nodes if a is not b and any(linked(w, p) for w in a["writes"] for p in bound_paths)]
            if not providers:
                raise CompileError("unmet-row", f"{b['key']} ({b['skill']}) needs {' or '.join(bound_paths)}, "
                                                f"which no file and no task of this request provides")
            unmet.append((b, providers))
    for _ in range(len(unmet) + 1):
        nodes = _topological(nodes, constraints, start)
        place = {n["key"]: i for i, n in enumerate(nodes)}
        late = next(((b, providers) for b, providers in unmet
                     if not any(place[a["key"]] < place[b["key"]] for a in providers)), None)
        if late is None:
            break
        reader, providers = late
        for a in sorted(providers, key=lambda a: start[a["key"]]):
            if not _reaches(constraints, reader["key"], a["key"]):      # a constraint that would close a circle is skipped
                constraints.add((a["key"], reader["key"]))
                break
        else:
            raise CompileError("order-conflict", f"{reader['key']} needs a task that, in turn, needs {reader['key']}")
    else:
        raise CompileError("order-conflict", "the tasks need each other in a circle")
    _pin_met_rows(unmet, place, constraints)
    _soft_constraints(nodes, constraints)
    nodes = _topological(nodes, constraints, start)

    # 8.9 edges
    index = {n["key"]: i for i, n in enumerate(nodes)}
    for i, b in enumerate(nodes):
        keys = set(b["deps"])
        for a in nodes[:i]:
            if any(linked(w, r) for w in a["writes"] for r in b["reads"]):
                keys.add(a["key"])
        b["depends_on"] = sorted(keys, key=lambda k: index[k])

    # 8.10 refusals that look at the whole closure
    skill_of = {n["key"]: n["skill"] for n in nodes}
    for n in nodes:
        if n["skill"] == "ops-pull-request" and not any(skill_of[d] == "eng-code-review" for d in n["depends_on"]):
            raise CompileError("pr-without-review", f"{n['key']}: a pull request task must depend on a review task")
    tracked = set(view["tracked"])
    code_keys = [n["key"] for n in nodes if F[n["skill"]]["declared"]["area"] in CODE_AREAS]
    parents = {n["key"]: n["depends_on"] for n in nodes}

    def ancestors(key):
        seen, todo = set(), list(parents[key])
        while todo:
            k = todo.pop()
            if k not in seen:
                seen.add(k)
                todo += parents[k]
        return seen

    for n in nodes:
        if n["key"] in code_keys:
            continue
        hit = sorted(w for w in n["writes"] if w in tracked)
        # "before" means not ordered after by dependencies: the task could run before or with a code task
        if hit and not set(code_keys) <= ancestors(n["key"]):
            raise CompileError("document-before-code-writes-tracked",
                               f"{n['key']} ({n['skill']}) changes {hit[0]}, a versioned file, and is not ordered after every code task")

    # 8.11 the flow
    tasks = []
    for n in nodes:
        task = {"key": n["key"], "skill": n["skill"], "title": n["title"], "text": n["text"],
                "depends_on": n["depends_on"], "milestone": n["milestone"], "max_cost_usd": TASK_COST_USD,
                "timeout_seconds": TASK_TIMEOUT_S}
        task.update(n["extras"])
        task["web"] = False
        tasks.append(task)
    flow = {"flow": name, "title": f"Pilot B {name}", "tasks": tasks}
    found = flow_files.problems(flow, name, root)
    if found:
        raise AssertionError(f"the compile made a flow file that is not valid: {found}")

    # 8.12 the report
    side = sum(1 for n in nodes if F[n["skill"]]["declared"]["side_effects"])
    report = {
        "nodes": [{"key": n["key"], "skill": n["skill"], "tag": n["tag"], "area": F[n["skill"]]["declared"]["area"],
                   "milestone": n["milestone"], "writes": sorted(n["writes"])} for n in nodes],
        "slug": slug, "bound_new": sorted(n["id"] for n in bound), "dependents": sorted(offered), "accepted": accepted, "accept_ignored": ignored,
        "predicted_interruptions": 1 + sum(1 for n in nodes if n["milestone"]) + side + (1 if offered else 0),
        "skills": sorted({n["skill"] for n in nodes}),
        "closure_sha256": hashlib.sha256(json.dumps(flow, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }
    return {"flow": flow, "report": report}


# ---- the command ----------------------------------------------------------------------------------------------

class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"Error: usage: {message}", file=sys.stderr)
        raise SystemExit(2)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__.strip())
        return 0
    parser = _Parser(add_help=False)
    parser.add_argument("--project", required=True)
    parser.add_argument("--pick", action="append", default=[])
    parser.add_argument("--accept", action="append", default=[])
    parser.add_argument("--name", default="pb-x-0")
    parser.add_argument("--targets", action="store_true")
    parser.add_argument("--hidden", action="store_true")
    parser.add_argument("--prompt", action="store_true")
    parser.add_argument("--request")
    args = parser.parse_args(argv)
    if args.prompt and args.request is None:
        parser.error("--prompt needs --request")
    if not os.path.isdir(args.project):
        parser.error(f"--project {args.project} is not a folder")
    view = view_of(args.project)
    try:
        if args.targets:
            print(json.dumps(targets(view, ROOT), indent=1, sort_keys=True))
        elif args.hidden:
            print(json.dumps(hidden_presets(view, ROOT), indent=1, sort_keys=True))
        elif args.prompt:
            print(pick_prompt(args.request, targets(view, ROOT), named_documents(args.request, args.project, view)))
        else:
            print(json.dumps(compile(view, ROOT, args.pick, accept=args.accept, name=args.name), indent=1, sort_keys=True))
    except (CompileError, PickError) as e:
        print(f"Error: {e.code}: {e.args[0]}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
