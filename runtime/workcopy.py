#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What enters a run copy, and what comes back from it: the limits of the task runtime that decide which files
of a project a run sees (L1 to L6) and which files a run leaves come back (L7, L8, L12, L14).

What enters (entering()):
  L1  every run starts from a new copy, with the skill staged again: the lab facade makes a new run root and
      stages the skill on every attempt (runtime/lab.py), with the shared references it cites and, when it cites
      the platforms' folder, every platform's reference (lab.platforms_cited()), read-only; nothing here keeps
      a copy between runs
  L2  a run without the web sees the versioned files (git ls-files, with the person's git), the project's
      documents and state file under docs/, the machine files the skill declares, and the files the person
      handed over to this task (the file drop, runtime/drop.py; those of another task never). No other file
      outside git. The store, the runtime's data and its configuration never
  L3  a run with the web sees only the artifacts its skill declares (strict form: no allowance for web and
      code together is built; a handed-over file enters a web task only if drop.WEB_TASK_TAKES_DROP is true)
  L4  a path with a part that carries a tool's settings never enters, at any depth
  L5  the project's AGENTS.md enters only when the skill declares it, without the two lines the container
      cannot serve; when a protected path covers it and the skill is not of a code area, only its workbench
      section enters
  L6  no credential enters: a credential file by its name, a file too large to scan, a file whose text holds
      what looks like a credential
  L26 the sources folder never enters a run, even when it sits inside the project's tracked tree: the one thing of
      the sources a run sees is the copy of the converted text of each source its plan chose (decision D29), made when
      the task starts, at .workbench-local/sources/<source id>/ (runtime/sources.py task_copies); those copies are
      scanned again here, staged like the file drop and never brought back; and nothing a run leaves is written into the
      folder either (returning(): a path that is, or is inside, the folder is kept with the reason SOURCES_KEPT)

Every file left out is listed with its reason, except a path inside a folder the path rule drops.

What comes back (returning()), for a run that completed:
  L7  the destination of each file comes from the path rule (runtime/path_rule.py); a document bound to an
      approval, or a machine file the skill's manifest names, comes back as a machine file
  L8  only a regular file, with its real path inside the copy, comes back
  L12 a file that changed in the project since the copy was made is never overwritten; a code run never writes over a
      text its request did not write either: the new version waits for the yes (runtime/held_documents.py, #1486)
  L14 everything passes the credential scan before it leaves the copy; the reply the person reads is masked
      line by line (masked_reply())
Nothing is deleted in the project because a run deleted it. The state file comes back through
runtime/state_merge.py only.

Usage (a library): python3 runtime/workcopy.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import os
import re
import stat
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lab  # noqa: E402  (the same folder)
import load_once  # noqa: E402
import path_rule  # noqa: E402
import roles  # noqa: E402
import skill_meta  # noqa: E402
import sources  # noqa: E402  (the same folder: limit L26 asks it whether a path is inside the sources folder)
import state_merge  # noqa: E402

CODE_AREAS = tuple(roles.load()["code_areas"])  # runtime/roles.json
# Why a versioned file a document task changed stays in its run folder (ops_runs.code_task: only a code task makes a
# change set).
SOURCES_KEPT = "the sources folder is the runtime's: nothing a run leaves is written there"
TRACKED_KEPT = "a versioned file: only a code task brings one back, as a change set"
HELD_KEPT = "the project versions this file and the change set does not hold it"
NAME_KEPT = "a file of this name is never brought back"
LINKED_KEPT = "a folder on the way to this file is a link in the project: it is not written"
CHANGED_KEPT = "the project's file changed while the run was in progress"
UNREAD_KEPT = "the project's file cannot be read: it is not replaced"
UNWRITTEN_KEPT = "the project's file could not be written"
DELETED_KEPT = "the run deleted it; the project's file is left as it is"
SECTION_START = "<!-- workbench:start -->"
SECTION_END = "<!-- workbench:end -->"
REMOVED_OPENINGS = ("Recording a use, where no hook does it:", "Skill check:")
CREDENTIAL_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", ".netrc", ".npmrc",
                    ".pypirc")
CREDENTIAL_NAME_EXAMPLES = (".env.example", ".env.sample", ".env.template")
SCAN_MAX = 5 * 1024 * 1024
AGENTS_MD = "AGENTS.md"
# The credential formats the security scan and the skills' scripts share; loaded from this checkout, never from
# a root a test points elsewhere.
REDACT = os.path.join(os.path.dirname(HERE), "scripts", "redact.py")
LIST_NUMBER = re.compile(r"^\d+\.\s+")
UNSAFE_VALUE = re.compile(r"[<>{}$*]")


class CopyError(Exception):
    """The copy could not be built (git failed on a git checkout, the prepared folder cannot be written)."""


# What the runtime itself adds to the shared list of credential formats (limit L6, and L59 for the account tokens): the OAuth formats of the
# person's own Google account, the JSON keys of an account record (Google's and Microsoft's carry the same ones), and the assignment of an
# account token's name to a JSON record. The shared list (scripts/redact.py, a generated copy of shared/scripts/redact.py) is not changed:
# a change there reaches every skill that carries a copy. A key's value counts only when it has 16 or more characters and a digit, like the
# shared rule for a name assigned a literal (words and identifiers are not secrets), and is not a placeholder in angle brackets.
OAUTH_FORMATS = (
    ("Google OAuth client secret", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{16,}")),
    ("Google OAuth refresh token", re.compile(r"(?<![A-Za-z0-9_/-])1//0[A-Za-z0-9_-]{20,}")),
    ("Google OAuth access token", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}")),
    ("account token assigned a JSON record", re.compile(r"\b(?:GOOGLE|MICROSOFT)_ACCOUNT_TOKEN\b[\"']?\s*[:=]\s*[\"']?\{")),
)
OAUTH_KEY_VALUE = re.compile(r"[\"']?\b(refresh_token|client_secret|access_token)[\"']?\s*[:=]\s*\\?[\"']([^\"'\s\\]{16,})")


def _oauth_label(line: str):
    for label, rx in OAUTH_FORMATS:
        if rx.search(line):
            return label
    for m in OAUTH_KEY_VALUE.finditer(line):
        value = m.group(2)
        if any(c.isdigit() for c in value) and not UNSAFE_VALUE.search(value):
            return f"OAuth {m.group(1).replace('_', ' ')}"
    return None


def _redact():
    return load_once.load("workbench_runtime_redact", REDACT)


def credential_findings(text: str) -> list:
    """The labels of what looks like a credential in a text, one per line that has one; empty when none. Never
    the value."""
    redact = _redact()
    found = []
    for line in (text or "").splitlines():
        label = redact.token_label(line) or _oauth_label(line)
        if label is None:
            for value_label, value in redact.secret_values(line):
                if any(c.isdigit() for c in value) and not UNSAFE_VALUE.search(value):
                    label = value_label
                    break
        if label is not None:
            found.append(label)
    return found


def agents_md_for_run(text: str, mode: str) -> tuple:
    """(text for the run, removed): the project's AGENTS.md without the two lines the container cannot serve;
    with mode "section", only the workbench section. removed lists {"line", "after"} in order."""
    # Leaves at the change of the lab default list or of the grader (docs/backlog.md, T23): the two lines leave the copy in its base
    # commit; with a model that does not need them hidden, the file enters as it is.
    lines = (text or "").splitlines(keepends=True)
    bare = [line.rstrip("\r\n") for line in lines]
    start = bare.index(SECTION_START) if SECTION_START in bare else None
    end = None
    if start is not None:
        end = next((i for i in range(start + 1, len(bare)) if bare[i] == SECTION_END), None)
    if start is None or end is None:
        start = end = None
    if mode == "section" and start is None:
        return "", []
    kept, removed = [], []
    for i, line in enumerate(lines):
        inside = start is not None and start <= i <= end
        if mode == "section" and not inside:
            continue
        if inside and LIST_NUMBER.sub("", bare[i], count=1).startswith(REMOVED_OPENINGS):
            removed.append({"line": line, "after": kept[-1] if kept else None})
            continue
        kept.append(line)
    return "".join(kept), removed


def agents_md_restored(text: str, removed) -> str:
    """The inverse of agents_md_for_run on the way back: each removed line goes back after the line it followed."""
    lines = (text or "").splitlines(keepends=True)
    position, previous = 0, object()
    for item in removed:
        after = item["after"]
        if after == previous:
            at = position  # removed lines that were next to each other go back next to each other
        elif after is None:
            at = 0
        else:
            found = next((k for k in range(position, len(lines)) if lines[k] == after), None)
            at = len(lines) if found is None else found + 1
        lines.insert(at, item["line"])
        position, previous = at + 1, after
    return "".join(lines)


def _sha256(path: str):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def project_sha(target: str):
    """The sha256 of the project's file, None only when nothing is there; OSError when something is there and cannot be
    read (a folder, or what is no regular file, included): a file that cannot be read is never taken for absent."""
    try:
        os.lstat(target)
    except (FileNotFoundError, NotADirectoryError):
        return None
    if not stat.S_ISREG(os.stat(target).st_mode):      # asked before the opening: a pipe would block it
        raise OSError("not a regular file")
    with open(target, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _walk(project: str, folder: str) -> list:
    """Every path relative to the project under one folder of it, without following a link; links are listed
    too, so that the rules can name them."""
    out = []
    top = os.path.join(project, folder)
    if not os.path.isdir(top) or os.path.islink(top):
        return out
    for current, names, files in os.walk(top):
        names[:] = sorted(n for n in names if not os.path.islink(os.path.join(current, n)))
        links = [n for n in os.listdir(current) if os.path.islink(os.path.join(current, n)) and n not in files]
        for name in sorted(set(files) | set(links)):
            out.append(os.path.relpath(os.path.join(current, name), project).replace(os.sep, "/"))
    return out


def _versioned(project: str) -> tuple:
    """(paths git tracks, None) or ([], the left_out entry) when the project is not a git checkout."""
    if not os.path.exists(os.path.join(project, ".git")):
        return [], {"path": ".", "reason": "the project is not a git checkout: no versioned file enters"}
    try:
        done = subprocess.run(["git", "-C", project, "ls-files", "-z"], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        raise CopyError(f"git ls-files failed in {project}: {e}") from None
    if done.returncode != 0:
        raise CopyError(f"git ls-files failed in {project}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return [p for p in done.stdout.decode("utf-8", "surrogateescape").split("\0") if p], None


def _inside(project: str, rel: str) -> bool:
    real = os.path.realpath(os.path.join(project, *rel.split("/")))
    return real.startswith(project + os.sep)


def _under(real: str, folder: str) -> bool:
    return real == folder or real.startswith(folder + os.sep)


def credential_name(name: str) -> bool:
    """Whether a file's name alone says that it holds a key, in the one form a disk may read it (path_rule.on_disk)."""
    name = path_rule.on_disk(name)
    return any(fnmatch.fnmatchcase(name, p) for p in CREDENTIAL_NAMES) and name not in CREDENTIAL_NAME_EXAMPLES


def _never(project: str, rel: str, declared, cfg: dict, settings_names) -> str | None:
    """The reason a candidate never enters, by rules (a) to (h) of the plan; "" for a silent one (a dropped
    folder); None when it may enter as far as these rules go."""
    source = os.path.join(project, *rel.split("/"))
    real = os.path.realpath(source)
    parts = rel.split("/")
    if path_rule.fold(rel) == path_rule.CONFIG:
        return "the runtime's configuration never enters a run"
    if path_rule.fold(rel) == path_rule.INSTRUCTIONS:   # limit L40: the instructions reach a run in its prompt (runtime/instructions.py), never as a file
        return "the person's standing instructions reach a run in its prompt, not as a file"
    if path_rule.fold(rel) == path_rule.AGENTS_DIR or path_rule.fold(rel).startswith(path_rule.AGENTS_DIR + "/"):   # limit L40, AC1: a profile reaches the conversation lane only
        return "an agent's profile reaches the conversation lane only, never a run"
    if sources.inside(cfg, source) or sources.inside(cfg, real):
        return ""  # limit L26: silent, entering() lists the folder once
    if real == cfg["store_db"] or _under(real, cfg["data_dir"]):
        return "the store and the runtime's data never enter a run"
    if os.path.islink(source) or not os.path.isfile(source) or not _inside(project, rel):
        return "a link, or outside the project"
    # a name with a dot is asked in the form a disk may read it: the copy may be a folder of the machine's own disk
    if any(p in settings_names or (p.startswith(".") and path_rule.on_disk(p) in {n.casefold() for n in settings_names}) for p in parts):
        return "a tool's configuration"
    if any(p in path_rule.DROPPED_DIRS for p in parts):
        return ""
    if path_rule.fold(rel).startswith(path_rule.LOCAL_DIR) and not skill_meta.matches(declared, rel):
        return "work data the skill does not declare"
    if rel == AGENTS_MD and AGENTS_MD not in declared:
        return "the skill does not declare it"
    name = parts[-1]
    if credential_name(name):
        return "a credential file by its name"
    return None


def drop_errors() -> tuple:
    """The errors of reading a file: OSError, and the drop's own refusals (a link on the way). The drop module imports this one, so it is
    looked up when needed."""
    import drop
    return (OSError, drop.DropError)


HELD_A_KEY = "holds what looks like a credential"      # why a file is left out of a copy; the labels follow, never the value


def scan(data: bytes) -> str | None:
    """Why bytes may not leave or enter a copy: too large to scan, or what looks like a credential (with the labels,
    never the value); None when they may."""
    if len(data) > SCAN_MAX:
        return "too large to scan for credentials"
    found = credential_findings(data.decode("utf-8", errors="replace"))
    if found:
        return f"{HELD_A_KEY} ({', '.join(sorted(set(found)))})"
    return None


def entering(project: str, meta: dict, *, web: bool, cfg: dict, settings_names, prepared_dir: str,
             handed=(), sourced=(), recording=()) -> dict:
    """What one run sees of the project. Returns {"files": [(source, rel)], "base": {rel: sha256}, "left_out":
    [{"path", "reason"}], "kind": "artifacts" or "general", "agents_md": None, "whole" or "section", "tracked":
    [the relative paths of the files the project's git tracks that entered], "undeclared": for a run with the web, how many
    versioned files and docs/ documents and state file stayed out that a run without the web could receive (AGENTS.md not
    counted); 0 without the web, "withheld": {"tracked": [...], "untracked": [...]}, the paths of left_out whose file looks like it holds
    a key: the name of one that git does not track is the person's own, and goes into no prompt}.

    meta is skill_meta.declared() of the skill; cfg is project_config.load() of the project; settings_names
    is lab.settings_names(); prepared_dir is a private folder for files written for this run only. handed is
    [(source, rel)] of the files the person handed over to this task (runtime/drop.py, files()): they enter at
    their paths, after the credential scan; nothing else of the drop folder enters, whatever the task. sourced is
    [(source, rel)] of the copies of the sources the task's plan chose (runtime/sources.py task_copies): files already
    written to prepared_dir, at paths under .workbench-local/sources/; they are scanned again here and enter whatever the
    task's skill declares, and nothing else of the sources folder enters (limit L26). A copy that fails the scan or cannot be
    read raises CopyError: the task stops, it does not run without the source its plan chose. recording is [(source, rel)] of the two files
    `ops_media_recording.bind` wrote to prepared_dir (a recording's transcript and intonation, VQ-P8b): each rel must be one of path_rule.RECORDING_PATHS (else
    CopyError), the file is read without following a link (CopyError for a link or a file that is not regular), scanned like a source (CopyError when it fails), and it enters
    only when the skill declares that path in its inputs; a skill that declares neither gets nothing. Nothing of the project enters at those paths, whatever the project holds there."""
    project = os.path.realpath(project)
    declared = list(dict.fromkeys(meta["inputs"] + meta["outputs"] + meta["updates"]))
    settings_names = set(settings_names)
    kind = "artifacts" if web else "general"
    left_out, candidates, versioned = [], [], []
    if kind == "artifacts":
        for folder in ("docs", path_rule.LOCAL_DIR.rstrip("/")):
            candidates += [rel for rel in _walk(project, folder) if skill_meta.matches(declared, rel)]
    else:
        versioned, note = _versioned(project)
        if note:
            left_out.append(note)
        candidates += versioned
        for rel in _walk(project, "docs"):
            cls = path_rule.classify(rel)
            if cls in ("document", "state") or (cls == "machine" and skill_meta.matches(declared, rel)):
                candidates.append(rel)
            elif path_rule.fold(rel) in (path_rule.CONFIG, path_rule.INSTRUCTIONS) or path_rule.fold(rel).startswith(path_rule.AGENTS_DIR + "/") \
                    or os.path.islink(os.path.join(project, *rel.split("/"))):
                candidates.append(rel)  # listed with its reason, so that the person sees it was kept out
        candidates += _walk(project, path_rule.LOCAL_DIR.rstrip("/"))
    drop, taken = path_rule.DROP_DIR + "/", path_rule.SOURCES_DIR + "/"
    kept_out = path_rule.RECORDING_DIR + "/"      # the recording's copy is the runtime's own: a file of the project at these paths never enters (VQ-P8b)
    for rel in sorted({r for r in candidates if r.startswith(kept_out)}):
        left_out.append({"path": rel, "reason": "the recording's words enter a run only from the runtime (ops_media_recording.bind), never from the project"})
    candidates = [rel for rel in candidates if not rel.startswith(drop) and not rel.startswith(taken) and not rel.startswith(kept_out)]
    for source, rel in handed:
        if not rel.startswith(drop):
            raise CopyError(f"{rel} is not a path of the file drop")
        candidates.append(rel)
    handed_rels = {rel for _source, rel in handed}
    files, base = [], {}
    inside_project = _sources_inside(project, cfg)
    if inside_project:
        left_out.append({"path": inside_project, "reason": "the sources folder never enters a run: only the copies its plan chose do"})
    for rel in sorted(set(candidates)):
        if rel == AGENTS_MD and AGENTS_MD in declared:
            continue  # rule 5, below
        reason = _never(project, rel, declared + sorted(handed_rels), cfg, settings_names)
        data = None
        if reason is None:
            source = os.path.join(project, *rel.split("/"))
            try:
                if rel in handed_rels:   # the file drop is read through its descriptors, never by its path (limit L2)
                    import drop as the_drop
                    data = the_drop.read_dropped(project, rel, SCAN_MAX)
                else:
                    with open(source, "rb") as f:
                        data = f.read(SCAN_MAX + 1)
            except drop_errors() as e:
                reason = f"cannot be read: {getattr(e, 'strerror', None) or e}"
            else:
                reason = scan(data)
        if reason is None and rel in handed_rels:
            # the run receives the very bytes that were scanned, from a copy of them outside the project
            source = os.path.join(prepared_dir, *rel.split("/"))
            try:
                os.makedirs(os.path.dirname(source), mode=0o700, exist_ok=True)
                with open(source, "wb") as f:
                    f.write(data)
            except OSError as e:
                raise CopyError(f"the prepared folder {prepared_dir} cannot be written: {e.strerror}") from None
            files.append((source, rel))
            base[rel] = hashlib.sha256(data).hexdigest()
        elif reason is None:
            files.append((source, rel))
            base[rel] = _sha256(source)
        elif reason:
            left_out.append({"path": rel, "reason": reason})
    for source, rel in sourced:
        if not rel.startswith(taken) or ".." in rel.split("/"):
            raise CopyError(f"{rel} is not a path of the copies of the sources")
        try:
            with open(source, "rb") as f:
                data = f.read(SCAN_MAX + 1)
        except OSError as e:
            raise CopyError(f"the copy of a source, {rel}, cannot be read: {e.strerror}") from None
        reason = scan(data)
        if reason:   # the plan chose this source: a copy that fails the scan stops the task rather than reaching it without the source
            raise CopyError(f"the copy of a source, {rel}, {reason}: the task does not start; import a clean version of the source")
        files.append((source, rel))
        base[rel] = _sha256(source)
    prepared_real = os.path.realpath(prepared_dir)
    for source, rel in recording:
        if rel not in path_rule.RECORDING_PATHS:
            raise CopyError(f"{rel} is not a path of a recording's copy")
        if os.path.realpath(source) != os.path.join(prepared_real, *rel.split("/")):
            raise CopyError(f"the copy of a recording's words, {rel}, is not the file the binding wrote in the prepared folder")
        if rel not in meta["inputs"]:
            continue      # the skill does not declare that exact path (a glob or a folder does not count): it gets nothing
        try:
            fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except OSError as e:
            raise CopyError(f"the copy of a recording's words, {rel}, cannot be read: {e.strerror}") from None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise CopyError(f"the copy of a recording's words, {rel}, is not a regular file of one link")
            with os.fdopen(fd, "rb", closefd=False) as f:
                data = f.read(SCAN_MAX + 1)
        finally:
            os.close(fd)
        reason = scan(data)
        if reason:
            raise CopyError(f"the copy of a recording's words, {rel}, {reason}: the run does not start")
        files.append((source, rel))
        base[rel] = hashlib.sha256(data).hexdigest()      # the run is checked against this hash after the copy-in (ops_contained.execute)
    agents_md = None
    source = os.path.join(project, AGENTS_MD)
    if AGENTS_MD in declared and os.path.lexists(source):
        reason = _never(project, AGENTS_MD, declared, cfg, settings_names)
        if reason is None:
            protected = path_rule.matches(AGENTS_MD, cfg.get("protected_paths"))
            mode = "section" if protected and meta.get("area") not in CODE_AREAS else "whole"
            with open(source, encoding="utf-8", errors="replace") as f:
                text, _removed = agents_md_for_run(f.read(), mode)  # the removed lines stay in memory only
            reason = "protected, and it has no workbench section" if not text else scan(text.encode("utf-8"))
        if reason:
            left_out.append({"path": AGENTS_MD, "reason": reason})
        else:
            prepared = os.path.join(prepared_dir, AGENTS_MD)
            try:
                os.makedirs(prepared_dir, mode=0o700, exist_ok=True)
                with open(prepared, "w", encoding="utf-8") as f:
                    f.write(text)
            except OSError as e:
                raise CopyError(f"the prepared folder {prepared_dir} cannot be written: {e.strerror}") from None
            files.append((prepared, AGENTS_MD))
            base[AGENTS_MD] = _sha256(source)
            agents_md = mode
    files.sort(key=lambda item: item[1])
    tracked = sorted(set(versioned) & {rel for _source, rel in files})
    held = [item["path"] for item in left_out if item["reason"].startswith(HELD_A_KEY)]
    withheld = {"tracked": [p for p in held if p in set(versioned)], "untracked": [p for p in held if p not in set(versioned)]}
    undeclared = _undeclared(project, declared, cfg, settings_names, {rel for _source, rel in files}) if web else 0
    return {"files": files, "base": base, "left_out": left_out, "kind": kind, "agents_md": agents_md, "tracked": tracked,
            "undeclared": undeclared, "withheld": withheld}


def _undeclared(project: str, declared, cfg: dict, settings_names, entered) -> int:
    """How many versioned files and docs/ documents stayed out of a run with the web that a run without it could receive; 0
    when git cannot list the versioned files, since the count is only told and never stops a run."""
    try:
        candidates = set(_versioned(project)[0])
    except CopyError:
        return 0
    candidates.update(rel for rel in _walk(project, "docs") if path_rule.classify(rel) in ("document", "state"))
    runtime_own = (path_rule.DROP_DIR + "/", path_rule.SOURCES_DIR + "/", path_rule.RECORDING_DIR + "/")
    return sum(1 for rel in candidates - set(entered) - {AGENTS_MD}
               if not rel.startswith(runtime_own) and _never(project, rel, declared, cfg, settings_names) is None)


def _sources_inside(project: str, cfg: dict):
    """The sources folder's path relative to the project (with a closing "/"), when it sits inside the project; else None."""
    folder = cfg.get("sources_dir")
    real = os.path.realpath(project)
    if folder and os.path.realpath(folder).startswith(real + os.sep):
        return os.path.relpath(os.path.realpath(folder), real).replace(os.sep, "/") + "/"
    return None


def _project_inside(project: str, rel: str) -> bool:
    """True when the project's path rel is, or would be, a regular file inside the project: no link on the way."""
    target = os.path.join(project, *rel.split("/"))
    folder = os.path.dirname(target)
    while not os.path.exists(folder):
        folder = os.path.dirname(folder)
    real = os.path.realpath(folder)
    return not os.path.islink(target) and (real == project or real.startswith(project + os.sep))


PROTECTED_ALIAS = "the project's path is the runtime's configuration, the person's instructions or the flows folder under another spelling"


def _logical(project: str, target: str) -> str:
    """The project-relative path the disk will write for `target`: the real path of its nearest existing ancestor (every link on the way
    resolved) with the names that do not exist yet after it. `docs/wb/instructions.md`, where `docs/wb` is a link to `docs/workbench`,
    is `docs/workbench/instructions.md` whether or not the file is there."""
    tail, folder = [], target
    while not os.path.lexists(folder):
        folder, name = os.path.dirname(folder), os.path.basename(folder)
        tail.append(name)
    real = os.path.realpath(folder)
    return "/".join(os.path.relpath(real, project).split(os.sep) + tail[::-1]) if real != project else "/".join(tail[::-1])


def _protected_alias(project: str, target: str) -> bool:
    """Whether the project's path `target`, as the disk opens it, is a protected path that exists (the configuration, the person's
    instructions) or sits in the flows folder or the agents folder (the profiles), whatever its spelling: the same file by inode, or a file whose folder is the flows
    folder. The fold of the path rule catches the spellings it knows; this catches the ones a disk folds that it does not."""
    try:
        where = _logical(project, target)
        if path_rule.protected(where):
            return True      # the path the disk will write, through any link of a folder on the way, is a protected one (file absent or not)
        for protected in (path_rule.CONFIG, path_rule.INSTRUCTIONS, path_rule.FLOWS_DIR, path_rule.AGENTS_DIR):    # and the protected path may itself be reached through a link
            there = path_rule.fold(_logical(project, os.path.join(project, *protected.split("/"))))
            if path_rule.fold(where) == there or path_rule.fold(where).startswith(there + "/"):
                return True
        for protected in (path_rule.CONFIG, path_rule.INSTRUCTIONS):
            full = os.path.join(project, *protected.split("/"))
            if os.path.exists(full) and os.path.exists(target) and os.path.samefile(full, target):
                return True
        for name in (path_rule.FLOWS_DIR, path_rule.AGENTS_DIR):
            flows = os.path.join(project, *name.split("/"))
            if not os.path.isdir(flows):
                continue
            folder = target
            while True:
                parent = os.path.dirname(folder)
                if parent == folder or not folder.startswith(project + os.sep):
                    break
                if os.path.isdir(folder) and os.path.samefile(folder, flows):
                    return True
                folder = parent
    except OSError:
        return True      # a path the disk cannot be asked about is not brought back
    return False


NOT_WRITABLE = "the project's path is a folder, or has a file where a folder must be, or is a folder of another path of this return"


def _cannot_be_written(target: str, others) -> bool:
    """Whether writing the regular file `target` would fail or damage the project: it is a folder, a name on the way to it is a file, or it
    is the folder of, or inside, a path this return writes. Asked for every path before any is written."""
    if os.path.isdir(target):
        return True
    folder = os.path.dirname(target)
    while not os.path.lexists(folder):
        folder = os.path.dirname(folder)
    if not os.path.isdir(folder):
        return True
    return any(o == target or o.startswith(target + os.sep) or target.startswith(o + os.sep) for o in others)


def _write(target: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(target), exist_ok=True)
    temporary = f"{target}.{os.getpid()}.tmp"
    try:
        with open(temporary, "wb") as f:
            f.write(data)
        os.replace(temporary, target)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(temporary)
        raise


def returning(project: str, result: dict, base: dict, base_state, skill: str, *, cfg: dict, bound=(), versioned=(),
              tracked=(), withheld=None, record=None, held=(),
              linkless=False, mine=None, waiting=None) -> tuple:
    """(returned, kept, state_report): bring back what a completed run left, by the path rule. returned lists
    {"path", "class"} of what was written into the project; kept lists {"path", "class", "reason"} of what stays
    in the run folder only; state_report is the state file's merge report without its text ({"accepted",
    "rejected"}, runtime/state_merge.py), or None when the run did not change the state file or it was kept.

    The checks of one path, in order, the first that fails giving the reason: its class (L7), a regular file
    inside the copy (L8), the project's path is not a link and stays inside the project, the project's file is
    unchanged since the copy (L12; the state file is merged line by line instead, L10), the credential scan
    (L14). Nothing is deleted in the project. versioned lists the paths the path rule calls versioned (the change
    set's, runtime/changeset.py): they never come back as loose files and are not listed here. tracked lists the
    versioned paths of a run that makes no change set (a document task, ops_runs.code_task): one of them the run changed
    outside docs/ is kept, with the reason TRACKED_KEPT. cfg is the project's configuration (project_config.load()), required
    so that no caller can leave the check out ({} for a caller that has no sources folder): a returned path that is, or is inside, the sources folder is kept with the reason SOURCES_KEPT and never written (limit L26,
    the return direction: the folder is the runtime's, even when it sits inside the project). withheld is a reason, set when
    what the run changed could not be read (its change set could not be computed): nothing is written, and every created or
    changed path that is not ignored is kept with that reason, documents and the state file included. held lists, for a
    code run, the paths the project versions that the change set does not hold: they are kept (HELD_KEPT). With linkless,
    set for a code run, a file other than the state file with a link on the way to it is kept (LINKED_KEPT), asked right
    before it would be written. A name that
    path_rule.normal changes, or a .gitignore, is kept in every run (NAME_KEPT). record, when a list, gets one
    {"path", "before", "after"} for each file written: the sha256 the run started from (None for a new file) and the one written.

    mine, set for a code run, is {path: the sha256 values this request's runs wrote there}. A file other than the state file
    that was in the project, whose text is none of them, is not written: waiting gets {"path", "class", "before", "after",
    "data"} for it. When the run left that text as it was, nothing is written and nothing is recorded, so that the person's
    text is never taken for one the request wrote."""
    project = os.path.realpath(project)
    cwd, changes = result["cwd"], result["changes"]
    facts = {"staged": list(result["staged"]) + [path_rule.DROP_DIR, path_rule.SOURCES_DIR, path_rule.RECORDING_DIR], "bound": list(bound),
             "versioned": list(versioned)}
    returned, kept, state_report = [], [], None
    tracked, held = set(tracked), set(held)
    writes = []   # (rel, cls, target, bytes, report): every path is checked before any is written, so a return is whole or it is not made
    for rel in sorted(changes["created"] + changes["modified"]):
        cls = path_rule.classify(rel, facts)
        keep = lambda reason: kept.append({"path": rel, "class": cls, "reason": reason})
        if cls in ("ignored", "versioned"):
            continue  # a versioned path travels in the change set
        if withheld is not None:
            keep(withheld)
            continue
        target = os.path.join(project, *rel.split("/"))
        if path_rule.normal(rel) != rel or path_rule.fold(rel.rsplit("/", 1)[-1]) == ".gitignore":
            keep(NAME_KEPT)      # a run never plants a rule for the next one, or a name that is another path
            continue
        if rel in held:
            keep(HELD_KEPT)
            continue
        if sources.inside(cfg, target):   # before the class: whatever the path rule says of it, this folder is never written
            keep(SOURCES_KEPT)
            continue
        if cls not in path_rule.RETURNED:
            keep(TRACKED_KEPT if rel in tracked else "this class of path is not brought back yet")
            continue
        if not lab.readable(cwd, rel):
            keep("not a regular file inside the copy")
            continue
        if not _project_inside(project, rel):
            keep("the project's path is a link or leaves the project")
            continue
        if _protected_alias(project, target):
            keep(PROTECTED_ALIAS)   # the same file or folder as a protected path under another spelling (limit L40, and the configuration and the flows)
            continue
        if _cannot_be_written(target, [w[2] for w in writes]):
            keep(NOT_WRITABLE)
            continue
        # L12. The state file is held line by line instead: the merge starts from what the project has now.
        if cls != "state":
            try:
                now = project_sha(target)
            except OSError:
                keep(UNREAD_KEPT)
                continue
            if now != base.get(rel):
                keep(CHANGED_KEPT)
                continue
        source = os.path.join(cwd, *rel.split("/"))
        with open(source, "rb") as f:
            data = f.read(SCAN_MAX + 1)
        scanned = scan(data)
        if scanned:
            keep(scanned)
            continue
        if cls == "state":
            try:
                report = state_merge.merge_report(base_state, _read(target), data.decode("utf-8", errors="replace"),
                                                  skill)
            except state_merge.Conflict as e:
                keep(str(e))
                continue
            writes.append((rel, cls, target, report["text"].encode("utf-8"), report))
        else:
            writes.append((rel, cls, target, data, None))
    for rel, cls, target, data, report in writes:
        parts = rel.split("/")
        if linkless and cls != "state" and any(os.path.islink(os.path.join(project, *parts[:i])) for i in range(1, len(parts))):
            kept.append({"path": rel, "class": cls, "reason": LINKED_KEPT})
            continue
        before, after = base.get(rel), hashlib.sha256(data).hexdigest()
        if mine is not None and cls != "state" and before is not None and before not in mine.get(rel, ()):
            if after != before:
                waiting.append({"path": rel, "class": cls, "before": before, "after": after, "data": data})
            continue
        try:
            _write(target, data)
        except OSError:      # the others still go in, so that the record of what did is always made
            kept.append({"path": rel, "class": cls, "reason": UNWRITTEN_KEPT})
            continue
        if report is not None:
            state_report = {"accepted": report["accepted"], "rejected": report["rejected"]}
        returned.append({"path": rel, "class": cls})
        if record is not None:
            record.append({"path": rel, "before": before, "after": after})
    for rel in sorted(changes["deleted"]):
        cls = path_rule.classify(rel, facts)
        if cls not in ("ignored", "versioned"):
            kept.append({"path": rel, "class": cls, "reason": DELETED_KEPT})
    return returned, kept, state_report


def masked_reply(text: str) -> tuple:
    """(text, n): the reply with every line that has a finding of credential_findings() replaced by a marker that
    names the labels, never the value; n is the number of such lines. The run folder's response.md is left as
    it is: it stays on the person's machine."""
    lines = (text or "").split("\n")
    count = 0
    for i, line in enumerate(lines):
        found = credential_findings(line)
        if found:
            lines[i] = f"<line removed: it held what looks like a credential ({', '.join(sorted(set(found)))})>"
            count += 1
    return "\n".join(lines), count


def _read(path: str):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
