#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The changed lines of a card, for the person who is about to say yes (packages SHOW-CHANGES-1 and 2): a read, in the terminal and on the page.

  changes(project, pending_id, file=None)   what the change set of a card changes: its files, and their lines as a diff
  changes_text(found)                       the same as the text the terminal prints, in the project's language

What is shown is what is sent. The set is read through changeset.load(), which hashes every stored file again, and its hash must be the one
the card carries; for a pull request the card's document is read by its own hash, and its files, its removals and its commit must be the
set's. Each stored file is hashed once more when it is shown. The old text is the project's own, at the commit the change was made over. A difference is
a refusal, never the diff of something else.

It only reads: no file of the project is touched and no worktree is made. The two texts of one file go into a private temporary folder under two fixed
names, so that no name and no .gitattributes of the change can tell git to hide a line. Git runs with no setting of the person or the machine;
in the project it only names and prints stored objects, takes no replaced object and may fetch nothing.

Nothing is hidden without a word: a file that is no text gives its size and hash, a line of the old text that looks like it holds a key is replaced
and counted (a line the change adds is always shown: it was searched before, and a job could otherwise hide its own code), a character nobody can see is written as its code and its line is marked. No control character is ever in the result.

Sibling of runtime/ops.py, which exposes changes() under its name. It writes nothing and calls no model. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import changeset  # noqa: E402  (the same folder)
import effects  # noqa: E402
import hidden_text  # noqa: E402
import ops_core as core  # noqa: E402
import phrases  # noqa: E402
import workcopy  # noqa: E402

DIFF_MAX = 2_000_000      # bytes of all the lines together: over it, the list alone, and each file by --file
TIMEOUT = 120
HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
KEY_BEGINS, KEY_ENDS = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"), re.compile(r"-----END [A-Z ]*PRIVATE KEY")
# Why a file was refused (the words of runtime/changeset.py compute, a closed list: a test reads it there), as the person reads it.
WHY = {"credential format": "CHG_WHY_KEY", "a path the code provider does not take": "CHG_WHY_NAME", "another file has this name in another spelling": "CHG_WHY_TWICE",
       "not a regular file inside the copy": "CHG_WHY_KIND", "a tool's settings": "CHG_WHY_SETTINGS", changeset.PROTECTED: "CHG_WHY_PROTECTED",
       changeset.TOO_BIG: "CHG_WHY_BIG", "more paths than one commit of the code provider takes": "CHG_WHY_MANY"}
LINK, REPOSITORY = "120000", "160000"      # what was there and is no plain file, by git's mode
# In the project: never a replaced object, and never a fetch (a partial clone fetches what it lacks, through a program its settings name).
IN_PROJECT = ["--no-replace-objects", "-c", "protocol.allow=never", "-c", "safe.directory=*"]
DIFF = ["diff", "--no-index", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--text", "--unified=3", "--", "old", "new"]


def _refusal(ctx: dict, key: str, **fields) -> core.OpsError:
    return core.OpsError(phrases.text(key, ctx["cfg"], **fields), 1)


def _say(ctx: dict, key: str, **fields) -> str:
    """A sentence inside the answer: in the project's language, or in English for the page, which is in English (`english`)."""
    return phrases.en(key).format(**fields) if ctx.get("english") else phrases.text(key, ctx["cfg"], **fields)


def _coded(line: str) -> tuple:
    """(the line with every character nobody can see, or that is no plain blank, written as its code, how many there were). A byte that is no text is <0xE9>."""
    out, count = [], 0
    for char in line:
        if char == "\t" or (char.isprintable() and not hidden_text.HIDDEN.match(char)):
            out.append(char)
            continue
        point, count = ord(char), count + 1
        out.append(f"<0x{point - 0xDC00:02X}>" if 0xDC80 <= point <= 0xDCFF else f"<U+{point:04X}>")
    return "".join(out), count


# --- the change set of the card -------------------------------------------------------------------------------------------------


def _load(ctx: dict, pending_id: int, run_dir) -> dict:
    """The stored set of a run folder, every file hashed again."""
    if not isinstance(run_dir, str) or not os.path.isdir(run_dir):
        raise _refusal(ctx, "CHG_REFUSED_GONE", id=pending_id)
    try:
        made = changeset.load(run_dir)
    except (changeset.ChangesetError, OSError, ValueError, KeyError, TypeError, AttributeError):      # the last ones: a set whose form was changed
        raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=pending_id) from None
    if made is None:
        raise _refusal(ctx, "CHG_REFUSED_GONE", id=pending_id)
    return made


def _set_of(ctx: dict, item: dict) -> tuple:
    """(the change set the card is about, whether the card sends it)."""
    payload, number = item.get("payload") or {}, item["id"]
    if item["kind"] == "effect" and payload.get("changeset_dir"):
        try:
            doc = effects.read_document(payload.get("effect_file") or "", item.get("payload_sha256") or "")
        except (effects.EffectError, ValueError):
            raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=number) from None
        made = _load(ctx, number, os.path.dirname(payload["changeset_dir"]))
        files = sorted([f["path"], f["sha256"], bool(f["executable"])] for f in made["files"])
        if (doc.get("changeset_sha256") != made["sha256"] or doc.get("project_commit") != made.get("project_commit") or doc.get("removed") != sorted(made["removed"])
                or [[f["path"], f["sha256"], bool(f["executable"])] for f in doc.get("files") or []] != files):
            raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=number)
        return made, True
    summary = payload.get("changeset") or {}
    wanted = summary.get("sha256")
    fits = lambda made: made["sha256"] == wanted and summary.get("project_commit") in (None, made.get("project_commit"))      # noqa: E731  (None: a card made before SHOW-CHANGES-1)
    if not wanted or not (summary.get("files") or summary.get("removed") or summary.get("refused")):
        raise _refusal(ctx, "CHG_REFUSED_NONE", id=number)
    made = _load(ctx, number, payload.get("run_dir")) if summary.get("file") else _earlier(ctx, item, wanted, fits)
    if not fits(made):
        raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=number)
    return made, False


def _earlier(ctx: dict, item: dict, wanted: str, fits) -> dict:
    """The set of a card whose run changed nothing itself (a review): the newest one with that hash that a run of the request had stored by then,
    over the commit the card names."""
    other = None
    task = core._stored(ctx, ctx["store"].task_get, item["task_id"])
    runs = [r for t in core._stored(ctx, ctx["store"].tasks_list, task["parent_id"]) for r in core._stored(ctx, ctx["store"].task_runs_list, t["id"])]
    for run in sorted(runs, key=lambda r: r["id"], reverse=True):
        folder = run["run_dir"] or ""
        if run["id"] <= item["run_id"] and os.path.isfile(os.path.join(folder, changeset.FOLDER, changeset.JSON_FILE)):
            made = _load(ctx, item["id"], folder)
            if fits(made):
                return made
            other = other or (made if made["sha256"] == wanted else None)      # the same files over another commit: the caller refuses it
    if other is not None:
        return other
    raise _refusal(ctx, "CHG_REFUSED_GONE", id=item["id"])


# --- git, with nobody's settings -------------------------------------------------------------------------------------------------


def _git(args: list, folder: str, scratch: str) -> "subprocess.CompletedProcess":
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1", HOME=scratch, XDG_CONFIG_HOME=scratch,
               GIT_CEILING_DIRECTORIES=os.path.dirname(scratch), GIT_ALLOW_PROTOCOL="none", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_LITERAL_PATHSPECS="1", LC_ALL="C")
    return subprocess.run(["git", *args], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT, check=False)


def _in_commit(ctx: dict, commit: str, paths: list, scratch: str) -> dict:
    """{path: (mode, object, bytes or None)} of the paths the project's commit holds, folders left out."""
    project = ctx["cfg"]["project"]
    if _git([*IN_PROJECT, "cat-file", "-e", commit + "^{commit}"], project, scratch).returncode != 0:
        raise _refusal(ctx, "CHG_REFUSED_COMMIT", commit=commit)
    done = _git([*IN_PROJECT, "ls-tree", "-z", "-l", commit, "--", *paths], project, scratch)
    if done.returncode != 0:      # the sizes ask for the texts themselves, the names do not: a git may stop at one that is not there
        named = _git([*IN_PROJECT, "ls-tree", "-z", commit, "--", *paths], project, scratch)
        raise _refusal(ctx, "CHG_REFUSED_GIT" if named.returncode != 0 else "CHG_REFUSED_OLD_TEXT")
    found = {}
    for record in done.stdout.decode("utf-8", "surrogateescape").split("\0"):
        facts, _, path = record.partition("\t")
        if path:
            mode, kind, name, size = facts.split()
            if kind == "blob" and not size.isdigit():      # the project lacks the old text (a partial clone): never shown as if there had been none
                raise _refusal(ctx, "CHG_REFUSED_OLD_TEXT")
            if mode != "040000":
                found[path] = (mode, name, int(size) if size.isdigit() else None)
    return found


def _old_text(ctx: dict, entry, scratch: str) -> bytes:
    if entry[0] == REPOSITORY:      # another project: it has no text here, and _one says it
        return b""
    done = _git([*IN_PROJECT, "cat-file", "blob", entry[1]], ctx["cfg"]["project"], scratch)
    if done.returncode != 0:
        raise _refusal(ctx, "CHG_REFUSED_OLD_TEXT")
    return done.stdout


# --- the lines of one file -------------------------------------------------------------------------------------------------------


def _secret_lines(data: bytes, path: str) -> set:
    """The numbers of the lines of an old text that look like they hold a key: by themselves, inside the block of a private key, or all of a file
    whose name says that it holds one. Read on the whole text: a diff may begin in the middle of a block."""
    name, found, inside = path.rsplit("/", 1)[-1], set(), False
    whole = any(fnmatch.fnmatchcase(name, p) for p in workcopy.CREDENTIAL_NAMES) and name not in workcopy.CREDENTIAL_NAME_EXAMPLES
    for number, line in enumerate(data.decode("utf-8", "surrogateescape").split("\n"), 1):
        seen = hidden_text.HIDDEN.sub("", line)      # a key may be broken by a character nobody can see
        inside = inside or bool(KEY_BEGINS.search(seen))
        if whole or inside or workcopy.credential_findings(line) or (seen != line and workcopy.credential_findings(seen)):
            found.add(number)
        inside = inside and not KEY_ENDS.search(seen)
    return found


def _windows(texts: list) -> bool:
    """Whether every line of these texts ends in CR LF: said once and not on each line."""
    texts = [t for t in texts if b"\n" in t]
    return bool(texts) and all(t.count(b"\n") == t.count(b"\r\n") for t in texts)


def _lines(ctx: dict, old: bytes, new: bytes, path: str, scratch: str) -> dict:
    """{"lines", "added", "removed", "masked", "coded", "windows"} of one file: git's hunks, each line cleaned."""
    for name, data in (("old", old), ("new", new)):
        with open(os.path.join(scratch, name), "wb") as f:
            f.write(data)
    done = _git(DIFF, scratch, scratch)
    if done.returncode not in (0, 1) or (done.returncode == 1) != (old != new):
        raise _refusal(ctx, "CHG_REFUSED_GIT")
    secret = _secret_lines(old, path)      # the old side decides: a line the change adds is never hidden, whatever its file is called
    say = lambda key, **fields: _say(ctx, key, **fields)  # noqa: E731
    out = {"lines": [], "added": 0, "removed": 0, "masked": 0, "coded": 0, "windows": _windows([old, new])}
    at, begun, rows = 0, False, done.stdout.decode("utf-8", "surrogateescape").split("\n")[:-1]      # at: the number of the line in the old text
    for n, line in enumerate(rows):
        hunk = HUNK.match(line)
        if hunk:      # what git writes after the second @@ is a line of the file: left out, it was not looked at
            at, begun = int(hunk.group(1)), True
            out["lines"].append(hunk.group(0))
            continue
        if not begun:      # git's own heading, with the two fixed names
            continue
        sign, said = line[0], line[1:]
        if sign == "\\":
            out["lines"].append("\\ " + say("CHG_LINE_LAST"))      # git's only word here: the line above is the last one and has no line break
            continue
        hidden = sign != "+" and at in secret
        at += sign != "+"
        out["added"] += sign == "+"
        out["removed"] += sign == "-"
        if hidden:
            out["masked"] += 1
            out["lines"].append(f"{sign}[{say('CHG_LINE_MASKED')}]")
            continue
        ended = not rows[n + 1:n + 2] or not rows[n + 1].startswith("\\")      # git's word after a last line with no line break
        said, count = _coded(said[:-1] if out["windows"] and ended and said.endswith("\r") else said)
        out["lines"].append(sign + said)
        if count:      # no line of a file begins with a backslash here, so the mark cannot be one
            out["coded"] += 1
            out["lines"].append("\\ " + say("CHG_LINE_CODED", n=count))
    return out


def _one(ctx: dict, made: dict, item: dict, before, scratch: str) -> tuple:
    """(what the list says of one file, its part of the diff as lines)."""
    path, new = item["path"], b""
    if not item.get("gone"):
        with open(os.path.join(made["dir"], "files", *path.split("/")), "rb") as f:
            new = f.read()
        if hashlib.sha256(new).hexdigest() != item["sha256"]:      # changed since it was loaded
            raise changeset.ChangesetError("tampered", "a stored file changed")
    shown = hidden_text.line_path(path)
    was_executable = bool(before) and before[0] == "100755"
    fact = {"path": shown, "change": "removed" if item.get("gone") else "changed" if before else "new", "added": 0, "removed": 0, "binary": False,
            "executable": bool(item.get("executable")), "notes": []}
    heading = [f"diff {shown}", f"--- {shown if before else '/dev/null'}", f"+++ {'/dev/null' if item.get('gone') else shown}"]      # `diff `: no line of a file begins with a letter
    if before and before[0] == REPOSITORY:
        heading.append("\\ " + _say(ctx, "CHG_LINE_PROJECT", sha=before[1]))
    if before and before[0] == LINK:
        fact["notes"].append(["CHG_WAS_LINK", {}])
    if not item.get("gone") and fact["executable"] != was_executable:
        fact["notes"].append(["CHG_RUNS" if fact["executable"] else "CHG_RUNS_NO_MORE", {}])
    large = bool(before) and (before[2] or 0) > workcopy.SCAN_MAX
    old = b"" if not before or large else _old_text(ctx, before, scratch)
    if large or b"\0" in old or b"\0" in new:
        fact.update(added=None, removed=None, binary=not large)
        fact["notes"].append(["CHG_LARGE" if large else "CHG_BINARY", {}])
        if before and not large:
            fact["notes"].append(["CHG_BEFORE", {"bytes": len(old), "sha": hashlib.sha256(old).hexdigest()}])
        if not item.get("gone"):
            fact["notes"].append(["CHG_AFTER", {"bytes": len(new), "sha": item["sha256"]}])
        return fact, heading if len(heading) > 3 else []
    found = _lines(ctx, old, new, path, scratch)
    fact.update(added=found["added"], removed=found["removed"], masked=found["masked"], coded=found["coded"])
    if found["windows"]:
        fact["notes"].append(["CHG_WINDOWS", {}])
    return fact, [*heading, *found["lines"]] if found["lines"] or len(heading) > 3 else []


# --- the operation ---------------------------------------------------------------------------------------------------------------


def changes(project: str, pending_id: int, file: str | None = None, channel: str | None = None) -> dict:
    """What the change set of a card changes: {"pending_id", "sends" (whether the card sends the set, or only shows it), "changeset_sha256", "project_commit", "total" (files of the
    set), "files": [{"path", "change" ("new", "changed" or "removed"), "added", "removed" (lines; null for a file that is no text), "binary",
    "executable", "notes" ([key of a phrase, its fields])}], "refused": [{"path", "reason", "why" (the key of the reason's sentence, or null)}], "waiting" (the paths of the documents that wait outside the set), "masked", "coded"
    (lines), "words" ({key: the English sentence} of the texts a person reads: the page is in English, and says what the terminal says), "diff" (null when all of it is over DIFF_MAX: the list alone), "language"}. With `file`, that file alone, whatever its size. The card may be open or closed. It
    reads and records nothing, and approves nothing. `channel` "page": the sentences inside the answer are in English, as the page is; a refusal is in the project's
    language on every channel, as every refusal of the operations."""
    ctx = {**core.context(project), "english": channel == "page"}
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    made, sends = _set_of(ctx, item)
    commit = made.get("project_commit")
    if not isinstance(commit, str) or not changeset.COMMIT.fullmatch(commit):
        raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=pending_id)
    refused = [{"path": hidden_text.line_path(r["path"]), "reason": _coded(r["reason"])[0], "why": WHY.get(r["reason"])} for r in made.get("refused") or made.get("without") or []]
    every = sorted([*made["files"], *({"path": path, "gone": True} for path in made["removed"])], key=lambda f: f["path"])
    wanted = every if file is None else [f for f in every if file in (f["path"], hidden_text.shown_path(f["path"]), hidden_text.line_path(f["path"]))]
    if not wanted and file is not None:
        named = {hidden_text.shown_path(file), hidden_text.line_path(file)}
        why = next((r["reason"] for r in refused if r["path"] in named), None)
        key = "CHG_REFUSED_NO_FILE" if why is None else "CHG_REFUSED_FILE"
        raise _refusal(ctx, key, id=pending_id, path=hidden_text.line_path(file), **({} if why is None else {"reason": phrases.text(WHY[why], ctx["cfg"]) if why in WHY else why}))
    files, diff, size = [], [], 0
    try:
        with tempfile.TemporaryDirectory(prefix="openhora-changes-") as folder:      # made for this user alone (0700)
            scratch = os.path.realpath(folder)
            before = _in_commit(ctx, commit, [f["path"] for f in wanted], scratch) if wanted else {}
            for one in wanted:
                fact, lines = _one(ctx, made, one, before.get(one["path"]), scratch)
                files.append(fact)
                part = "\n".join(lines) + "\n" if lines else ""
                size += len(part.encode("utf-8"))
                diff = [*diff, part] if part and diff is not None else diff
                if size > DIFF_MAX and file is None:
                    diff = None      # never a part of it: the counts go on
    except changeset.ChangesetError:
        raise _refusal(ctx, "CHG_REFUSED_DIFFERENT", id=pending_id) from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise _refusal(ctx, "CHG_REFUSED_GIT") from None
    return {"pending_id": pending_id, "sends": sends, "changeset_sha256": made["sha256"], "project_commit": commit, "total": len(every), "files": files, "refused": refused,
            "waiting": [hidden_text.line_path(h["path"]) for h in (item.get("payload") or {}).get("held") or []],
            "masked": sum(f.get("masked", 0) for f in files), "coded": sum(f.get("coded", 0) for f in files), "diff": None if diff is None else "\n".join(diff),
            "words": {key: phrases.en(key) for key in phrases.TABLE["en"] if key.startswith("CHG_")}, "language": "en" if ctx["english"] else ctx["cfg"].get("language")}


def _printed(diff: str, say) -> list:
    """The lines of `diff` as a person reads them: its marks are said in words, and a line of a file keeps its sign. A line of a file begins with
    "+", "-" or a space, so a heading, a place and a word of ours are never one, and never taken for one."""
    out, skip = [], 0
    for line in diff.rstrip("\n").split("\n"):
        hunk = HUNK.fullmatch(line)
        if skip:      # the two lines right after a heading: the list says already what became of the file
            skip -= 1
        elif line.startswith("diff "):
            skip = 2
            out.append(say("CHG_FILE", path=line[5:]))
        elif hunk:      # the line in the new file, or in the old one when nothing is left of it
            out.append("\\ " + say("CHG_FROM_LINE", n=int(hunk.group(2)) or int(hunk.group(1))))
        else:
            out.append(line)
    return out


def changes_text(found: dict) -> str:
    """What the terminal prints of it: the list first, then the lines."""
    say = lambda key, **fields: phrases.text(key, {"language": found["language"]}, **fields)  # noqa: E731
    count = lambda key, n: say(key + ("_ONE" if n == 1 else ""), n=f"{n:,}")  # noqa: E731
    files, total = found["files"], found["total"]
    number = count("CHG_FILES", total) if len(files) == total else say("CHG_FILES_OF", n=len(files), total=total)
    out = [say("CHG_HEAD", id=found["pending_id"], files=number, added=count("CHG_ADDED", sum(f["added"] or 0 for f in files)), removed=count("CHG_REMOVED", sum(f["removed"] or 0 for f in files))),
           say("CHG_SET_SENT" if found["sends"] else "CHG_SET", sha=found["changeset_sha256"]), say("CHG_COMMIT", commit=found["project_commit"]), ""]
    rows = [(say("CHG_WORD_" + f["change"].upper()), f["path"], "; ".join([
        *([] if f["added"] is None else [" ".join(x for x in (f"+{f['added']}" if f["change"] != "removed" else "", f"-{f['removed']}" if f["change"] != "new" else "") if x)]),
        *(say(key, **fields) for key, fields in f["notes"])])) for f in files]
    rows += [(say("CHG_WORD_REFUSED"), r["path"] or say("CHG_WHOLE_SET"), say(WHY[r["reason"]]) if r["reason"] in WHY else r["reason"]) for r in found["refused"]]
    rows += [(say("CHG_WORD_WAITING"), path, "") for path in found["waiting"]]
    first, second = (max((len(row[n]) for row in rows), default=0) for n in (0, 1))
    out += [f"  {word:<{first}}  {path:<{min(second, 60)}}  {rest}".rstrip() for word, path, rest in rows]
    told = [say("CHG_NOT_TEXT_OF_REFUSED")] if found["refused"] else []
    told += [say("CHG_WAITING")] if found["waiting"] else []
    told += [say("CHG_MASKED", n=found["masked"])] if found["masked"] else []
    told += [say("CHG_CODED", n=found["coded"])] if found["coded"] else []
    told += [say("CHG_LONG")] if found["diff"] is None else []
    return "\n".join([*out, *([""] if told else []), *told, *(["", *_printed(found["diff"], say)] if found["diff"] else [])])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
