#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Read-only: where a project's files are against contracts/project-layout.md, and whether a lab run wrote only
the paths its skill declares. Writes nothing, follows no link, prints no content of a file.

Usage:
  python3 scripts/layout_check.py project <folder> [--json]
  python3 scripts/layout_check.py run <folder>... [--skill <name>] [--json]
  python3 scripts/layout_check.py --help

project  checks a project that uses the workbench (it has docs/workbench/state.md, or a Markdown file whose
         "Owner:" line names a built skill). OUT OF PLACE is a finding; NO SLOT is a note. A document kept
         somewhere on purpose is registered in docs/workbench/state.md with core-project-init. Quiet: the project's
         source and other files outside docs/ with no Owner line of a skill (posts/ and content/ are also a site's
         own source), a file that is in some slot, hidden and ignored files (an area folder that core-project-init
         keeps out of git is still checked), links, and projects inside this one (counted). NOT JUDGED names the
         folders the contract does not settle: those of docs/ it has no name for, and a root folder named as an
         area (marketing/) when docs/ has no such area.
run      reads the facts.md of the with-skill runs below each folder of evals-workspace/ and reports the governed
         paths a run changed that the skill (the current version of this checkout) does not declare. What the other
         skills of the case ("skills" in its case file) declare is allowed too. Other Markdown files a run
         created are counted on one line, not judged.

Not reported by run, outside AGENTS.md and the contract's own folders of docs/, since the contract allows them to
every skill: "Project files that are the work itself (source, tests, documents, workflow files, rendered images) are
not declared" (section "Declaring artifacts"); "Work data that must outlive a session and is not an artifact ... goes
to `.workbench-local/`" (section "Rules", last item; a path there that a skill owns is an artifact, and is checked);
"End-user documentation under `docs/` ... is product content" (section "Existing projects").

exit codes: 0 checked, nothing out of place (notes may be printed); 1 at least one finding; 2 usage error or
nothing to check; 3 no finding, but something could not be read. Data on stdout, diagnostics on stderr.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import functools
import glob
import importlib.util
import json
import os
import posixpath
import re
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "runtime")]
import owner_table  # noqa: E402
import path_rule  # noqa: E402
import skill_meta  # noqa: E402
import validate  # noqa: E402

MAX_FILES = 200000
HEAD_BYTES = 4096
MAX_NAMES = 20  # names on one line that is not judged
GIT_TIMEOUT = 30
EXTENSIONS = (".md", ".json", ".jsonl", ".csv", ".xlsx", ".docx", ".pdf")
# The placeholders with a form of their own in the contract's vocabulary.
FORMS = {"<date>": r"\d{4}-\d{2}-\d{2}(?:-\d+)?", "<post>": r"\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*",
         "<NNNN>": r"\d{4}(?!-\d{2}-\d{2})"}
OWNER_RE = re.compile(r"^\s*(?:-\s*)?(?:\*\*)?Owner:?(?:\*\*)?:?\s*[`*]*([a-z0-9-]+)[`*]*\s*$")
# What a folder of brand pieces holds; a file of another kind there is more likely the project's source.
PIECES = (".md", ".html", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf")
# "pieces/" is a common folder name, so another area is read as this one only where the drift was seen.
FOLDER_FROM = {"docs/brand/pieces/": ("marketing",)}
NEVER_PREFIXES = ("README", "LICENSE", "CHANGELOG", "CONTRIBUTING")
HINT = "A document kept where it is on purpose is registered in docs/workbench/state.md with core-project-init."
SKIPPED_IN_RUN = ("cwd", "outputs", "scratch")
SKIPPED_PREFIXES_IN_RUN = ("grading", "failed-", "early-end-", "paused-", "before-resume-")


class Nothing(Exception):
    """Nothing to check, or a usage error: exit 2."""


# --- the contract ------------------------------------------------------------------------------------------------

def tree_slots(text):
    """(areas, slots) of the tree in the first code fence of the layout contract: the children of docs/ are the
    areas; a child with entries under it gives their names, and one without gives the files of its comment."""
    block = re.search(r"^```[^\n]*\n(.*?)^```", text, re.M | re.S)
    areas, slots, nested, in_docs, area = {}, set(), set(), False, None
    for line in (block.group(1) if block else "").splitlines():
        m = re.match(r"^([│ ]*)[├└]── (\S+)\s*(?:#\s*(.*))?$", line)
        if not m:
            continue
        depth, name, comment = len(m.group(1)) // 4, m.group(2), m.group(3) or ""
        if depth == 0:
            in_docs = name == "docs/"
        elif in_docs and depth == 1:
            area = name.rstrip("/")
            areas[area] = comment
        elif in_docs and depth == 2:
            nested.add(area)
            slots.add(f"docs/{area}/{name}")
    for name, comment in areas.items():
        if name not in nested:
            slots.update(f"docs/{name}/{token}" for token in comment_tokens(comment))
    return set(areas), slots


def comment_tokens(comment):
    depth, folder, previous, found = 0, "", "", []
    for raw in comment.split():
        inside = depth > 0 or raw.startswith("(")
        depth += raw.count("(") - raw.count(")")
        token = raw.lstrip("(").rstrip(",;:.)")
        if not token.endswith(("/",) + EXTENSIONS):
            continue
        if token in EXTENSIONS:  # a bare ".xlsx" takes the stem of the token before it
            token = posixpath.splitext(previous)[0] + token
        previous = token
        if not inside:
            head = token.rstrip("/").rpartition("/")[0]
            folder = head + "/" if head else ""
        found.append(folder + token if inside else token)
    return found


def contract():
    """What this checkout's contract and skills say: every slot under docs/, those with an owning skill, the
    areas, the skills' declarations."""
    skills = validate.declarations(ROOT)
    rows = owner_table.rows(skills)
    with open(os.path.join(ROOT, validate.LAYOUT), encoding="utf-8") as f:
        areas, tree = tree_slots(f.read())
    listed = validate.load_layout(validate.Report(), ROOT)["slots"]
    paths = {r[0] for r in rows} | {p.strip("`") for p, _ in listed} | tree
    return {"slots": sorted(p for p in paths if p.startswith("docs/")),
            "owned": {p for p, owners, _ in rows if owners and p.startswith("docs/")},
            "local": sorted(p for p, owners, _ in rows if owners and p.startswith(path_rule.LOCAL_DIR)),
            "areas": areas, "skills": {s["name"]: s for s in skills},
            "built": set(validate.built_skills(ROOT))}


def base_of(slot):
    return slot.rstrip("/").rpartition("/")[2]


def folder_of(path):
    return posixpath.dirname(path.rstrip("/"))


@functools.lru_cache(maxsize=None)
def pattern(slot):
    return skill_meta.pattern(slot)


def in_slot(slots, rel):
    """skill_meta.matches, with each pattern built once."""
    return any(pattern(s).match(rel) for s in slots)


def dated(slot):
    return not slot.endswith("/") and any(p in base_of(slot) for p in FORMS)


@functools.lru_cache(maxsize=None)
def strict(slot):
    """A slot as a pattern whose dated placeholders have their form; a folder wants something under it."""
    parts = re.split(r"(<[^<>/]*>)", slot)
    body = "".join(FORMS.get(p, "[^/]+") if skill_meta.PLACEHOLDER.fullmatch(p) else re.escape(p) for p in parts)
    return re.compile(body + (".+" if slot.endswith("/") else ""))


@functools.lru_cache(maxsize=None)
def any_case(slot):
    """(the literal parts of a slot, its pattern in any letter case)."""
    parts = re.split(r"(<[^<>/]*>)", slot)
    body = "".join("([^/]+)" if i % 2 else re.escape(p) for i, p in enumerate(parts))
    return parts[::2], re.compile(body + ("(.*)" if slot.endswith("/") else ""), re.I)


def other_case(slot, rel):
    """rel written as the slot spells it, when the two differ in letter case only; else None."""
    literal, form = any_case(slot)
    m = form.fullmatch(rel)
    if not m:
        return None
    held = list(m.groups())
    place = "".join(lit + (held.pop(0) if held else "") for lit in literal)
    return place + "".join(held)


# --- reading a project without following a link -----------------------------------------------------------------

def link_on_way(root, rel):
    """The first part of rel that is a symbolic link, or None."""
    parts = rel.split("/")
    for n in range(1, len(parts) + 1):
        if os.path.islink(os.path.join(root, *parts[:n])):
            return "/".join(parts[:n])
    return None


def read_head(root, rel, limit):
    """The first bytes of a regular file reached through no link, as text; None when there is none."""
    if link_on_way(root, rel):
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(os.path.join(root, rel), flags)
    except FileNotFoundError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        return os.read(fd, limit).decode("utf-8-sig", "replace")
    finally:
        os.close(fd)


def owner_of(root, rel, known):
    """The built skill the Owner line of a Markdown file names, or None. Raises OSError when it cannot be read."""
    if not rel.lower().endswith(".md"):
        return None
    for line in (read_head(root, rel, HEAD_BYTES) or "").split("\n")[:20]:
        m = OWNER_RE.match(line.rstrip("\r"))
        if m and m.group(1) in known["built"]:
            return m.group(1)
    return None


def out_of_sight(parts):
    """Hidden files and folders, and folders of dependencies."""
    return any(p.startswith(".") or p in path_rule.DROPPED_DIRS for p in parts)


def never_looked_at(rel):
    parts = rel.split("/")
    return (out_of_sight(parts) or parts[-1].startswith(NEVER_PREFIXES) or parts[-1] == "AGENTS.md")


def state_rows(root):
    """(slot, path) of the registrations of a project's state file; None when it has no state file. Raises OSError
    when there is one that cannot be read (no permission, a link, a special file)."""
    text = read_head(root, path_rule.STATE, 1 << 22)
    if text is None:
        if os.path.lexists(os.path.join(root, *path_rule.STATE.split("/"))) and not link_on_way(root, "docs"):
            raise OSError("not a regular file")
        return None
    spec = importlib.util.spec_from_file_location(
        "init_project", os.path.join(ROOT, "skills", "core-project-init", "scripts", "init_project.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = ((slot, path_rule.normal(path.strip())) for slot, path in module.registered_rows(text))
    return [(slot, path) for slot, path in rows if path]


# --- listing a project ------------------------------------------------------------------------------------------

def run_git(root, args, stdin=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    # The project's own git configuration must start no program: no protocol is allowed and no missing object is fetched.
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", LC_ALL="C")
    try:
        return subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=root, env=env, input=stdin,
                              capture_output=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None


def own_project(folder):
    return (os.path.lexists(os.path.join(folder, ".git"))
            or os.path.lexists(os.path.join(folder, *path_rule.STATE.split("/"))))


def walk(root, top, links, unread, skipped):
    """The paths of the files under root/top, without hidden and dependency folders, nested projects and links."""
    def failed(error):
        unread.add(os.path.relpath(error.filename, root).replace(os.sep, "/"))

    start = os.path.join(root, top) if top else root
    if top and os.path.islink(start):
        links.add(top)
        return
    for folder, dirs, files in os.walk(start, onerror=failed):
        keep = []
        for name in sorted(dirs):
            full = os.path.join(folder, name)
            if name.startswith(".") or name in path_rule.DROPPED_DIRS:
                continue
            if os.path.islink(full):
                links.add(os.path.relpath(full, root).replace(os.sep, "/"))
            elif own_project(full) and os.path.relpath(full, root) != "docs":
                skipped.add(os.path.relpath(full, root).replace(os.sep, "/"))
            else:
                keep.append(name)
        dirs[:] = keep
        for name in files:
            yield os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")


def ignored_elsewhere(root, rels, areas):
    """The files git ignores by a pattern that is not the workbench's own shape (docs or an area folder)."""
    if not rels:
        return set()
    r = run_git(root, ["check-ignore", "-z", "-v", "--stdin"], b"".join(os.fsencode(p) + b"\0" for p in rels))
    fields = [os.fsdecode(f) for f in r.stdout.split(b"\0")] if r else []
    ours = {"docs"} | {f"docs/{a}" for a in areas}
    return {fields[i + 3] for i in range(0, len(fields) - 3, 4)
            if re.sub(r"/\*\*?$", "", fields[i + 2]).strip("/") not in ours}


def listing(root, areas, links, unread, skipped):
    r = run_git(root, ["ls-files", "-z", "-co", "--exclude-standard"])
    # A folder its parent repository ignores (git lists nothing), and a core.worktree that names a folder elsewhere.
    hidden = r and run_git(root, ["check-ignore", "-q", "."])
    top = r and run_git(root, ["rev-parse", "--show-toplevel"])
    top = os.path.realpath(os.fsdecode(top.stdout).rstrip("\n")) if top and top.returncode == 0 else None
    if (r is None or r.returncode != 0 or (hidden is not None and hidden.returncode == 0)
            or top is None or os.path.commonpath([top, root]) != top):
        print("layout_check: git cannot list this folder, so ignored files could not be told", file=sys.stderr)
        return set(walk(root, "", links, unread, skipped))
    unread.update(p for p in re.findall(r"could not open directory '(.*?)/?'", os.fsdecode(r.stderr))
                  if not out_of_sight(p.split("/")))
    listed = {os.fsdecode(p).rstrip("/") for p in r.stdout.split(b"\0") if p}
    extra = [p for p in walk(root, "docs", links, unread, skipped) if p not in listed]
    return listed | (set(extra) - ignored_elsewhere(root, extra, areas))


def regular_files(root, rels, links, unread, skipped):
    """The listed paths that are looked at: regular files of this project, reached through no link."""
    found, nested = [], {}
    for rel in sorted(rels):
        parts = rel.split("/")
        if out_of_sight(parts):
            continue
        parents = ["/".join(parts[:n]) for n in range(1, len(parts))]
        link = next((p for p in parents if os.path.islink(os.path.join(root, p))), None)
        if link:
            links.add(link)
            continue
        for p in parents:  # docs/ kept in a repository of its own is still this project's
            if p not in nested:
                nested[p] = p != "docs" and own_project(os.path.join(root, p))
        inner = next((p for p in parents if nested[p]), None)
        if inner:
            skipped.add(inner)
            continue
        try:
            mode = os.lstat(os.path.join(root, rel)).st_mode
        except FileNotFoundError:
            continue
        except OSError:
            unread.add(rel)
            continue
        if stat.S_ISLNK(mode):
            links.add(rel)
        elif stat.S_ISREG(mode):
            if len(found) >= MAX_FILES:
                unread.add(f"(more than {MAX_FILES} files)")
                break
            found.append(rel)
    return found


# --- the verdict of one file ------------------------------------------------------------------------------------

def by_owner(rel, skill, known):
    """(place, slot, candidates) for a file whose Owner line names skill: the slot is the declared path that gave
    the place; no candidates when the skill declares none. A literal folder the skill owns (docs/brand/pieces/) is a
    candidate too: with it, the skill's one document is not the only answer."""
    declared = known["skills"].get(skill, {})
    for field in ("outputs", "updates"):
        candidates = sorted(p for p in declared.get(field, []) if p not in (path_rule.STATE, "AGENTS.md")
                            and (p.endswith(".md") or p.endswith("/") and not skill_meta.PLACEHOLDER.search(p)))
        if candidates:
            break
    name = posixpath.basename(rel)
    same = [c for c in candidates if base_of(c) == name]
    if len(same) == 1:
        return same[0], same[0], candidates
    fits = [c for c in candidates if dated(c) and strict(base_of(c)).fullmatch(name)]
    if len(fits) == 1:
        return posixpath.join(folder_of(fits[0]), name), fits[0], candidates
    if len(candidates) != 1:
        return None, "", candidates
    only = candidates[0]
    plain = re.fullmatch(r"(<[^<>/]*>)\.md", base_of(only))
    if plain and plain.group(1) not in FORMS:
        return posixpath.join(folder_of(only), posixpath.splitext(name)[0] + ".md"), only, candidates
    return only, only, candidates


def by_path(rel, known, beside=lambda area: True):
    """(place, reason, slot) of rules E2 to E5, or None. beside(area): whether the project has docs/<area>/, which
    makes a root folder of that name a second one and not the project's own."""
    slots, areas, parts = known["slots"], known["areas"], rel.split("/")
    if parts[0].lower() != "docs" and parts[0] not in areas:
        return None
    piece = rel.lower().endswith(PIECES)
    for slot in sorted(slots, key=lambda s: (len(skill_meta.PLACEHOLDER.findall(s)), s)):  # E2
        place = other_case(slot, rel)
        if place:
            return place, "same path, other letter case", slot
    for slot in slots if parts[0] in areas and beside(parts[0]) else ():  # E3: only what a skill owns
        if (slot in known["owned"] and (not slot.endswith("/") or piece and not skill_meta.PLACEHOLDER.search(slot))
                and strict(slot).fullmatch("docs/" + rel)):
            return "docs/" + rel, "docs/ is missing", slot
    if len(parts) < 3 or parts[0] != "docs" or parts[1] not in areas:
        return None
    rest, found = "/".join(parts[2:]), {}
    for slot in slots:  # E4: only a slot that cannot be another thing
        area = slot.split("/")[1]
        folder = piece and parts[1] in FOLDER_FROM.get(slot, ())
        name_in_folder = dated(slot) and not skill_meta.PLACEHOLDER.search(folder_of(slot))
        if area != parts[1] and (folder or name_in_folder) and strict(slot).fullmatch(f"docs/{area}/{rest}"):
            found[area] = (f"docs/{area}/{rest}", "another area's folder", slot)
    if len(found) == 1:
        return next(iter(found.values()))
    if len(parts) > 3:  # E5: the folder is named as the placeholder
        holder = f"<{parts[-2][:-1]}>"
        if parts[-2].endswith("s") and holder in FORMS:
            fits = [s for s in slots if s.startswith(f"docs/{parts[1]}/") and dated(s) and holder in base_of(s)
                    and strict(base_of(s)).fullmatch(parts[-1])]
            if len(fits) == 1:
                return posixpath.join(folder_of(fits[0]), parts[-1]), "folder named as the placeholder", fits[0]
    return None


def has_area(root, area):
    return os.path.isdir(os.path.join(root, "docs", area)) and not link_on_way(root, f"docs/{area}")


def in_area(parts, known):
    return len(parts) > 2 and parts[0] == "docs" and parts[1].lower() in known["areas"]


def verdict(root, rel, known, unread, beside=None):
    """None (in place or quiet), "note", or a finding {"place", "candidates", "reason", "slot"}."""
    if in_slot(known["slots"], rel):
        return None
    beside = beside or (lambda area: has_area(root, area))
    parts = rel.split("/")  # in its slot under a docs/ of a subfolder: a package, a fixture or a copy of a project
    if any(p == "docs" and n and in_slot(known["slots"], "/".join(parts[n:])) for n, p in enumerate(parts)):
        return None
    try:
        skill = owner_of(root, rel, known)  # E1
    except OSError:
        skill = None
        unread.add(rel)
    place, slot, candidates = by_owner(rel, skill, known) if skill else (None, "", [])
    hit = by_path(rel, known, beside)
    if hit and (hit[2] in candidates or not candidates):  # the path itself says which of the skill's places it is
        return {"place": hit[0], "candidates": [], "reason": hit[1], "slot": hit[2]}
    if candidates:
        if place and base_of(place) != parts[-1] and os.path.lexists(os.path.join(root, place)):
            return "note"  # another file, under another name, fills the slot: a copy or an older round
        declares = f", which declares {', '.join(candidates)}" if place is None else ""
        return {"place": place, "candidates": candidates if place is None else [],
                "reason": f"owner line names {skill}{declares}", "slot": slot}
    if in_area(parts, known) or (len(parts) > 1 and parts[0] in known["areas"] and rel.lower().endswith(".md")
                                 and has_area(root, parts[0])):
        return "note"
    return None


def is_taken(root, rel, place, rows):
    if place is None:
        return False
    if any(in_slot([slot], place) for slot, _ in rows):
        return True
    if link_on_way(root, posixpath.dirname(place) or "."):
        return True
    try:
        return not os.path.samestat(os.lstat(os.path.join(root, place)), os.lstat(os.path.join(root, rel)))
    except OSError:
        return os.path.lexists(os.path.join(root, place))


# --- project ----------------------------------------------------------------------------------------------------

def grouped(findings):
    """Findings of one source folder and one target folder of many files (a literal folder slot) are one line."""
    groups = {}
    for f in findings:
        slot, place = f.pop("slot"), f["place"]
        holder = slot.rstrip("/") if slot.endswith("/") else folder_of(slot)
        many = (place is not None and not f["taken"] and (slot.endswith("/") or dated(slot))
                and not skill_meta.PLACEHOLDER.search(holder + folder_of(place))
                and posixpath.basename(place) == posixpath.basename(f["path"]) and folder_of(f["path"]))
        key = (folder_of(f["path"]), folder_of(place), f["reason"]) if many else (f["path"],)
        groups.setdefault(key, []).append(f)
    out = []
    for key, members in groups.items():
        first = members[0]
        if len(members) > 1:
            first = dict(first, path=key[0] + "/", place=key[1] + "/")
        out.append(dict(first, files=len(members)))
    return out


def collapsed(noted, files, known):
    """A folder with no file in a slot is one line with its count."""
    held = {posixpath.dirname(p) for p in files if in_slot(known["slots"], p)}
    folders = {}
    for rel in noted:
        folders.setdefault(posixpath.dirname(rel), []).append(rel)
    out = []
    for folder, members in sorted(folders.items()):
        if len(members) > 1 and folder not in held:
            out.append({"path": folder + "/", "files": len(members)})
        else:
            out.extend({"path": p, "files": 1} for p in members)
    return out


def check_project(folder, join=True):
    """join=False: one finding for each file, where the default joins the files of one folder into one line."""
    root = os.path.realpath(folder)
    if not os.path.isdir(root):
        raise Nothing(f"not a folder: {shown(folder)}")
    if os.path.isfile(os.path.join(root, validate.LAYOUT)):
        raise Nothing("this is a checkout of the workbench (it holds the layout contract), not a project")
    known, links, unread, skipped = contract(), set(), set(), set()
    files = regular_files(root, listing(root, known["areas"], links, unread, skipped), links, unread, skipped)
    try:
        rows = state_rows(root)
        state, rows = rows is not None, rows or []
    except OSError:
        state, rows = True, []
        unread.add(path_rule.STATE)

    def named(rel):
        try:
            return owner_of(root, rel, known)
        except OSError:
            return None

    if not state and not any(named(p) for p in files):
        raise Nothing(f"not a workbench project: {shown(root)} (no {path_rule.STATE} and no Owner line of a skill)")
    registered = [path for _, path in rows]
    looked = [p for p in files if not never_looked_at(p)
              and not any(p == r or p.startswith(r + "/") for r in registered)]
    findings, noted, json_held = [], [], {posixpath.dirname(p) for p in looked
                                          if p.endswith(".md") and in_slot(known["slots"], p)}
    for rel in looked:
        v = verdict(root, rel, known, unread)
        if v == "note":
            if not (rel.lower().endswith((".json", ".yaml", ".yml")) and posixpath.dirname(rel) in json_held):
                noted.append(rel)
        elif v:
            findings.append({"path": rel, **v, "taken": is_taken(root, rel, v["place"], rows)})
    wanted = [f["place"] for f in findings]
    for f in findings:  # two files for one place: only one of them can have it
        f["taken"] = f["taken"] or (f["place"] is not None and "<" not in f["place"] and wanted.count(f["place"]) > 1)
    others = {}
    for rel in looked:
        parts = rel.split("/")
        if not rel.lower().endswith(".md"):
            continue
        if len(parts) > 2 and parts[0] == "docs" and not in_area(parts, known):
            others[f"docs/{parts[1]}/"] = others.get(f"docs/{parts[1]}/", 0) + 1
        elif len(parts) > 1 and parts[0] in known["areas"] and not has_area(root, parts[0]):
            others[parts[0] + "/"] = others.get(parts[0] + "/", 0) + 1
    return {"not_judged": [{"path": path, "files": n} for path, n in sorted(others.items())],
            "root": root, "out_of_place": grouped(findings) if join else [{**f, "files": 1} for f in findings],
            "no_slot": collapsed(noted, looked, known),
            "not_read": sorted(unread), "files": len(looked), "links_skipped": len(links),
            "projects_skipped": sorted(skipped), "state": state}


def shown(path):
    """A path as it is printed: JSON-escaped when it holds a character that is not printable."""
    return path if path.isprintable() else json.dumps(path)


def print_project(data):
    for f in data["out_of_place"]:
        place = shown(f["place"]) if f["place"] is not None else "?"
        count = f" ({f['files']} files)" if f["files"] > 1 else ""
        taken = "; the place is taken" if f["taken"] else ""
        print(f"OUT OF PLACE  {shown(f['path'])} -> {place}{count}  ({f['reason']}{taken})")
    for n in data["no_slot"]:
        count = f" ({n['files']} files)" if n["files"] > 1 else ""
        print(f"NO SLOT  {shown(n['path'])}{count}  (no slot in the contract)")
    if data["not_judged"]:
        named = [f"{shown(o['path'])} ({o['files']})" for o in data["not_judged"]]
        print("NOT JUDGED  folders the contract does not settle, with their Markdown files: "
              + ", ".join(named[:MAX_NAMES]) + (f" and {len(named) - MAX_NAMES} more" if len(named) > MAX_NAMES else ""))
    for path in data["not_read"]:
        print(f"NOT READ  {shown(path)}")
    print(f"checked {data['files']} file(s): {sum(f['files'] for f in data['out_of_place'])} out of place, "
          f"{sum(n['files'] for n in data['no_slot'])} with no slot, {len(data['not_read'])} not read, "
          f"{data['links_skipped']} link(s) skipped, {len(data['projects_skipped'])} project(s) inside it skipped")
    if any(not f["taken"] for f in data["out_of_place"]):
        print(HINT)


# --- run --------------------------------------------------------------------------------------------------------

def find_runs(folder, unread):
    """(run folder, has facts.md) of every with-skill run at or below folder; links are not followed."""
    for path, dirs, files in os.walk(folder, onerror=lambda e: unread.add(e.filename)):
        holds = {"outputs", "cwd"} & set(dirs)
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED_IN_RUN and not d.startswith(SKIPPED_PREFIXES_IN_RUN))
        name = os.path.basename(path)
        if re.fullmatch(r"run-\d+", name):
            name = os.path.basename(os.path.dirname(path))
        if name == "with_skill" or name.startswith("with_skill."):
            if "facts.md" in files or "facts.md" in dirs:
                yield path, True
            elif holds:
                yield path, False


def changes_of(run):
    """[(change, path)] of a run's facts.md, or None when it does not have the runner's headings."""
    try:
        text = read_head(run, "facts.md", 1 << 23)
    except OSError:
        return None
    headings, found, at = ("created:", "modified:", "deleted:", "unchanged inputs:"), [], -1
    for n, line in enumerate((text or "").split("\n")):
        if at + 1 < len(headings) and line == headings[at + 1]:
            at += 1
            if at == 3:  # the listing ends at the version control heading; anything else is a name with a line break
                rest = (text or "").split("\n")[n + 1:]
                end = next((x for x in rest if not x.startswith("- ")), "")
                return found if end.startswith("version control (") else None
        elif at >= 0 and line.startswith("- "):
            if line != "- (none)":
                found.append((headings[at][:-1], line[2:]))
        else:
            return None
    return None


def skill_of(run, given):
    """(skill, event folder or None) of a run folder."""
    parts = run.split(os.sep)
    at = next((i for i in range(len(parts) - 1, 0, -1) if re.fullmatch(r"iteration-\d+", parts[i])), None)
    skill = given or (parts[at - 1] if at else None)
    if not skill:
        raise Nothing(f"no iteration-<n> folder above {shown(run)}: name the skill with --skill")
    return skill, os.sep.join(parts[:at + 1]) if at else None


def declared_of(skill, known):
    if skill not in known["built"]:
        raise Nothing(f"unknown skill: {shown(skill)}")
    try:
        d = skill_meta.declared(os.path.join(ROOT, "skills", skill))
    except skill_meta.SkillError as e:
        raise Nothing(str(e)) from None
    return d["outputs"] + d["updates"], d["version"]


def event_version(event):
    try:
        data = json.loads(read_head(event, "event.json", 1 << 22) or "{}")
    except (OSError, ValueError):
        return None
    return data.get("version") if isinstance(data, dict) else None


def case_skills(skill, run):
    """The other skills the case of a run stages ("skills" of its case file in this checkout)."""
    case = next((p[5:] for p in reversed(run.split(os.sep)) if p.startswith("eval-")), None)
    folder, found = os.path.join(ROOT, "skills", skill, "evals"), set()
    for path in [os.path.join(folder, "evals.json"), *glob.glob(os.path.join(folder, "platforms", "*.json"))]:
        try:
            with open(path, encoding="utf-8") as f:
                cases = json.load(f).get("evals") or []
        except (OSError, ValueError):
            continue
        found.update(n for c in cases if str(c.get("id")) == case for n in c.get("skills") or [])
    return found


def covers(path, rel):
    return rel == path or rel.startswith(path + "/")


def fills(declared, slot):
    """Whether a registration of slot is of something the skill declares."""
    return in_slot(declared, slot) or slot in declared or slot.endswith("/") and any(d.startswith(slot) for d in declared)


def judged(cwd, change, rel, known, registered):
    """"undeclared" for a path the contract governs, "other" for another Markdown file the run created, else None."""
    if (rel == "AGENTS.md" or in_slot(known["slots"], rel) or in_slot(known["local"], rel)
            or in_area(rel.split("/"), known) or any(covers(path, rel) for path in registered)):
        return "undeclared"
    if change == "deleted" or never_looked_at(rel):
        return None
    if isinstance(verdict(cwd, rel, known, set(), lambda area: True), dict):
        return "undeclared"
    return "other" if change == "created" and rel.lower().endswith(".md") else None


def check_runs(folders, given):
    known, unread, runs = contract(), set(), {}
    for folder in folders:
        if not os.path.isdir(folder):
            raise Nothing(f"not a folder: {shown(folder)}")
        runs.update(find_runs(os.path.realpath(folder), unread))
    if not runs and not unread:
        raise Nothing("no with-skill run found")
    found, other, read, warned, unknown, own_state = {}, {}, 0, set(), [], []
    for run in sorted(runs):
        try:
            skill, event = skill_of(run, given)
            declared, version = declared_of(skill, known)
        except Nothing as e:  # the other runs are still read
            unknown.append(str(e))
            unread.add(run)
            continue
        for name in case_skills(skill, run) & known["built"]:
            declared = declared + declared_of(name, known)[0]
        then = event_version(event) if event else None
        if then and then != version and skill not in warned:
            warned.add(skill)
            print(f"layout_check: {skill}: an event ran version {shown(str(then))}; the declared lists are of the "
                  f"current version {version}", file=sys.stderr)
        changed = changes_of(run) if runs[run] else None
        if changed is None:
            unread.add(run)
            continue
        read += 1
        cwd = os.path.join(run, "cwd")
        try:
            rows = [] if os.path.islink(cwd) else state_rows(cwd) or []
        except OSError:
            rows = []
            unread.add(os.path.join(cwd, *path_rule.STATE.split("/")))
        if rows and any(path == path_rule.STATE for _, path in changed):
            own_state.append(run)
        for change, path in changed:
            rel = path_rule.normal(path)
            if rel is None:
                unread.add(run)
            elif not (in_slot(declared, rel) or any(covers(p, rel) and fills(declared, slot) for slot, p in rows)):
                what = judged(cwd, change, rel, known, [p for _, p in rows])
                if what:
                    (found if what == "undeclared" else other).setdefault((skill, rel, change), []).append(run)
    if unknown and not read and unread <= set(runs):
        raise Nothing(unknown[0])
    if own_state:
        print(f"layout_check: {len(own_state)} run(s) changed the state file whose registrations excuse a path: "
              f"{shown(own_state[0])}{'...' if len(own_state) > 1 else ''}", file=sys.stderr)
    for message in sorted(set(unknown)):
        print(f"layout_check: {message}", file=sys.stderr)
    return {"undeclared": [{"skill": s, "path": p, "change": c, "runs": r} for (s, p, c), r in sorted(found.items())],
            "not_judged": [{"skill": s, "path": p, "runs": len(r)} for (s, p, _), r in sorted(other.items())],
            "not_read": sorted(unread), "runs": read}


def print_runs(data):
    for u in data["undeclared"]:
        more = "..." if len(u["runs"]) > 1 else ""
        print(f"UNDECLARED  {u['skill']}: {shown(u['path'])}  "
              f"({u['change']} in {len(u['runs'])} run(s): {shown(u['runs'][0])}{more})")
    if data["not_judged"]:
        names = sorted({shown(o["path"]) for o in data["not_judged"]})
        print("NOT JUDGED  Markdown files created where the contract names no place: " + ", ".join(names[:MAX_NAMES])
              + (f" and {len(names) - MAX_NAMES} more" if len(names) > MAX_NAMES else ""))
    for path in data["not_read"]:
        print(f"NOT READ  {shown(path)}")
    print(f"{data['runs']} run(s) read: {len(data['undeclared'])} undeclared path(s), "
          f"{len(data['not_read'])} not read")


# --- the command line -------------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="layout_check.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    project = commands.add_parser("project", help="which files of a project are out of place")
    project.add_argument("folder")
    run = commands.add_parser("run", help="whether lab runs wrote only what their skill declares")
    run.add_argument("folders", nargs="+", metavar="folder")
    run.add_argument("--skill", help="the skill of the runs, when no iteration-<n> folder says it")
    for command in (project, run):
        command.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        if args.command == "project":
            data, key, write = check_project(args.folder), "out_of_place", print_project
        else:
            data, key, write = check_runs(args.folders, args.skill), "undeclared", print_runs
    except Nothing as e:
        print(f"layout_check: {e}", file=sys.stderr)
        return 2
    except RecursionError:
        print("layout_check: the folders are nested too deep to be read", file=sys.stderr)
        return 3
    if args.json:
        print(json.dumps(data, indent=1))
    else:
        write(data)
    return 1 if data[key] else 3 if data["not_read"] else 0


if __name__ == "__main__":
    sys.exit(main())
