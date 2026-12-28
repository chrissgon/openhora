#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Move a project's misplaced files to the places contracts/project-layout.md gives them, after the person types
"move" in a terminal. What layout_check.py reports and this leaves where it is, is listed with its reason.

Usage:
  python3 scripts/layout_move.py <folder> [--list]
  python3 scripts/layout_move.py --help

--list   show what would move and what stays; never ask

A file moves only when its finding has one known place, the place is free and has no part to be chosen, and it
differs from it in more than letter case. Nothing is overwritten: the file gets its new name with a hard link, which
fails when the name exists, and only then loses the old one. Each folder is opened without following a link, so
nothing is written outside the project. At the first problem the rest stays. No document is edited, nothing is
committed, folders left empty stay. There is no flag that answers for the person. Nothing moves without
docs/workbench/state.md, or when it cannot be read: what is registered there would not be known.

Limits: a folder this makes gets the usual mode (0755 with the usual umask), also for a file that came from a folder
only its owner could open. Links written in other forms than Markdown's and src/href of HTML are not followed. In a project
without git, hidden folders are not searched for files that mention an old place.

exit codes: 0 moved, or nothing to move; 1 not moved, or stopped half way; 2 usage error or not a workbench
project. Everything is printed on stdout, diagnostics on stderr. Standard library only. Runs on Python 3.9, on a
system that can open a folder without following links (Linux, macOS).
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import os
import posixpath
import re
import stat
import sys
import urllib.parse

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_check as lc  # noqa: E402

WORD = "move"
MAX_MENTIONS = 20
SEARCHED_BYTES = 1 << 20
NOT_A_FILE_NOW = (errno.ENOENT, errno.ENOTDIR, errno.ELOOP)
SAFE = (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
        and {os.open, os.link, os.unlink, os.mkdir, os.stat} <= os.supports_dir_fd)

HEAD = "These files are not where the project keeps this kind of file. Nothing has moved yet."
NOW_IGNORED = "git keeps this file today and will ignore it there"
NOW_KEPT = "git ignores this file today and will keep it there"
UNCOMMITTED = "it has changes not committed yet"
MENTIONS = "these files mention the old place: {names}"
RELATIVE = "this file has links that will not work from there"
ASK = ("Do this when no work is running in the project and no approved post is waiting to go out. To move these "
       "{n} files, type \"move\" and press Enter. Any other answer moves nothing.")
DONE = "{n} files moved. The links inside the documents were not changed."
NOTHING = "Nothing moved."
STOPPED = ("Stopped at {file}: {reason}. {n} files had already moved; the others are where they were. "
           "Run this again to see what is left.")

TAKEN = "the place is taken"
CHANGED = "it changed since the list was shown"
LINKED = "a folder on the way is a link"
BOTH = "the file now has both names"
DOCUMENTS = (".md", ".markdown", ".html", ".htm")
# A Markdown link or image, a reference definition, src or href of HTML.
LINK = re.compile(r"""\]\(\s*(<[^<>\n]*>|[^)\s]+)|^ {0,3}\[[^\]\n]+\]:[ \t]*(<[^<>\n]*>|\S+)"""
                  r"""|\b(?:src|href)\s*=\s*(?:"([^"\n]*)"|'([^'\n]*)')""", re.M | re.I)


class Problem(Exception):
    """Why a file cannot be moved."""


# --- reaching a file without following a link -------------------------------------------------------------------

def open_folder(root_fd, parts, make=False):
    """A descriptor of the folder root/parts, each step opened without following a link; with make, the missing
    folders are made."""
    fd = os.dup(root_fd)
    try:
        for name in parts:
            if name in ("", ".", ".."):
                raise Problem("its place is not inside the project")
            if make:
                try:
                    os.mkdir(name, dir_fd=fd)
                except FileExistsError:
                    pass
            try:
                inner = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            except OSError:
                if stat.S_ISLNK(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                    raise Problem(LINKED) from None
                raise
            os.close(fd)
            fd = inner
    except BaseException:
        os.close(fd)
        raise
    return fd


def identity(folder_fd, name):
    """(device, inode) of an entry, of a link itself; None when there is none."""
    try:
        info = os.stat(name, dir_fd=folder_fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino


def signature(folder_fd, name):
    """(device, inode, sha256 of the content) of a regular file; None for anything else."""
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder_fd)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            return None
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return info.st_dev, info.st_ino, digest.hexdigest()


def seen_at(root_fd, rel):
    parts = rel.split("/")
    folder = open_folder(root_fd, parts[:-1])
    try:
        return signature(folder, parts[-1])
    finally:
        os.close(folder)


# --- the move ---------------------------------------------------------------------------------------------------

def give_new_name(old_fd, old, new_fd, new, held):
    """Link, then remove the old name. A name is removed only while the other one still holds the same file."""
    try:
        os.link(old, new, src_dir_fd=old_fd, dst_dir_fd=new_fd, follow_symlinks=False)
    except FileExistsError:
        raise Problem(TAKEN) from None
    except OSError as e:
        raise Problem(f"the disk did not let the file take its new name without risk ({e.strerror})") from None
    first, second = identity(old_fd, old), identity(new_fd, new)
    if first != held or second != held:
        if first is not None and first == second:
            os.unlink(new, dir_fd=new_fd)
            raise Problem(CHANGED)
        raise Problem(f"{CHANGED}; look at both the old and the new name")
    try:
        os.unlink(old, dir_fd=old_fd)
    except OSError as e:
        why = f"the old name could not be removed ({e.strerror})"
        if identity(old_fd, old) == identity(new_fd, new):
            try:
                os.unlink(new, dir_fd=new_fd)
            except OSError:
                why += f"; {BOTH}"
        raise Problem(why) from None


def move_one(root_fd, rel, place, shown_as):
    """Move one file, when it is still the file with the content that was shown."""
    old, new = rel.split("/"), place.split("/")
    fds = []
    try:
        try:
            fds.append(open_folder(root_fd, old[:-1]))
            now = signature(fds[0], old[-1])
        except OSError as e:
            if e.errno in NOT_A_FILE_NOW:
                raise Problem(CHANGED) from None
            raise
        if now != shown_as:
            raise Problem(CHANGED)
        fds.append(open_folder(root_fd, new[:-1], make=True))
        give_new_name(fds[0], old[-1], fds[1], new[-1], shown_as[:2])
    except OSError as e:
        raise Problem(e.strerror or str(e)) from None
    finally:
        for fd in fds:
            os.close(fd)


# --- what can move ----------------------------------------------------------------------------------------------

def why_it_stays(root, finding):
    """The reason a finding is not moved, or None."""
    path, place = finding["path"], finding["place"]
    if place is None:
        return f"no one place is known ({finding['reason']})"
    if path.lower() == place.lower():  # on some disks both names are one file
        return f"differs from its place in letter case only: {lc.shown(place)}"
    if "<" in place:
        return f"its place has a part to be chosen: {lc.shown(place)}"
    if finding["taken"] or os.path.lexists(os.path.join(root, place)):
        return f"{TAKEN}: {lc.shown(place)}"
    parts = place.split("/")
    for n in range(1, len(parts)):
        folder = "/".join(parts[:n])
        if folder != "docs" and lc.own_project(os.path.join(root, folder)):
            return f"its place is in a project inside this one: {lc.shown(place)}"
    return None


def sort_out(root, root_fd, data):
    """(moves, stays): [(path, place, what was seen)] and [(path, reason)]."""
    moves, stays = [], [(path, "it could not be read") for path in data["not_read"]]
    for finding in data["out_of_place"]:
        path, reason = finding["path"], why_it_stays(root, finding)
        if reason is None:
            try:
                held = seen_at(root_fd, path)
            except (OSError, Problem):
                held = None
            if held:
                moves.append((path, finding["place"], held))
                continue
            reason = "it could not be read"
        stays.append((path, reason))
    return moves, stays


# --- what is said under a file ----------------------------------------------------------------------------------

def git_at(root, rel):
    """(the nearest folder of rel that exists, rel from there): git then reads the repository that holds it."""
    parts = rel.split("/")
    n = len(parts) - 1
    while n and (not os.path.isdir(os.path.join(root, *parts[:n])) or lc.link_on_way(root, "/".join(parts[:n]))):
        n -= 1
    return os.path.join(root, *parts[:n]), "./" + "/".join(parts[n:])


def ignored(root, rel):
    """Whether git ignores the path; None when git cannot say."""
    folder, name = git_at(root, rel)
    r = lc.run_git(folder, ["check-ignore", "-q", "--", name])
    return {0: True, 1: False}.get(r.returncode) if r else None


def uncommitted(root, rel):
    """Whether git has a state of the file that no commit holds. Only commands that run no filter of the project; a
    file with a filter is not judged, since what git holds of it is not its bytes."""
    folder, name = git_at(root, rel)
    checked = lc.run_git(folder, ["check-attr", "-z", "filter", "--", name])
    if checked and checked.stdout.split(b"\0")[2:3] not in ([], [b"unspecified"], [b"unset"]):
        return False
    listed = lc.run_git(folder, ["--literal-pathspecs", "ls-files", "-s", "-z", "--", name])
    if not listed or listed.returncode != 0:
        return False
    entries = [e.split() for e in listed.stdout.split(b"\0") if e]
    if not entries:
        return ignored(root, rel) is False
    staged = entries[0][1]
    committed = lc.run_git(folder, ["rev-parse", "-q", "--verify", "HEAD:" + name])
    if len(entries) > 1 or not committed or committed.stdout.strip() != staged:
        return True
    worked = lc.run_git(folder, ["hash-object", "--no-filters", "--", name])
    if not worked or worked.stdout.strip() == staged:
        return False
    with open(os.path.join(folder, name), "rb") as f:  # a checkout with CRLF line ends is not a change
        text = f.read().replace(b"\r\n", b"\n")
    plain = lc.run_git(folder, ["hash-object", "--stdin"], text)
    return not plain or plain.stdout.strip() != staged


def texts(root):
    """(path, first bytes as text) of each file that may mention a place: what git lists, hidden folders too."""
    listed = lc.listing(root, lc.contract()["areas"], set(), set(), set())
    for rel in sorted(listed)[:lc.MAX_FILES]:
        if set(rel.split("/")) & set(lc.path_rule.DROPPED_DIRS):
            continue
        try:
            text = lc.read_head(root, rel, SEARCHED_BYTES)
        except OSError:
            continue
        if text:
            yield rel, text


def links(rel, text):
    """(path from the folder of rel, the path from the root it names) of each relative link of a document."""
    if not rel.lower().endswith(DOCUMENTS):
        return
    for found in LINK.finditer(text):
        target = next((g for g in found.groups() if g is not None), "").strip("<>")
        target = urllib.parse.unquote(re.split(r"[?#]", target)[0])
        if target and not target.startswith("/") and not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", target):
            yield target, posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))


def mentions(root, moves):
    """({old path: the files that name it}, the moved files whose own relative links would break)."""
    places = {old: new for old, new, _ in moves}
    forms = {old: re.compile(r"(?<![\w.-])" + re.escape(old) + r"(?![\w-]|\.\w)") for old in places}
    found, broken = {old: [] for old in forms}, set()
    for rel, text in texts(root):
        targets = list(links(rel, text))
        named = {there for _, there in targets}
        for old, form in forms.items():
            if rel != old and (old in named or old in text and form.search(text)):
                found[old].append(rel)
        if rel in places:
            folder = posixpath.dirname(places[rel])
            if any(posixpath.normpath(posixpath.join(folder, link)) != places.get(there, there)
                   for link, there in targets):
                broken.add(rel)
    return found, broken


def notes(root, old, new, named, broken):
    today, there = ignored(root, old), ignored(root, new)
    if today is False and there:
        yield NOW_IGNORED
    if today and there is False:
        yield NOW_KEPT
    if uncommitted(root, old):
        yield UNCOMMITTED
    if named:
        more = f" and {len(named) - MAX_MENTIONS} more" if len(named) > MAX_MENTIONS else ""
        yield MENTIONS.format(names=", ".join(map(lc.shown, named[:MAX_MENTIONS])) + more)
    if broken:
        yield RELATIVE


def show(root, moves, stays):
    if moves or stays:
        print(HEAD)
    named, broken = mentions(root, moves)
    for old, new, _ in moves:
        print(f"{lc.shown(old)} -> {lc.shown(new)}")
        for note in notes(root, old, new, named[old], old in broken):
            print(f"    {note}")
    if stays:
        print("stays:")
        for path, reason in stays:
            print(f"  {lc.shown(path)}: {reason}")
    if moves:
        print(lc.HINT)


# --- the command line -------------------------------------------------------------------------------------------

def said_yes(count):
    """Only the word, typed in a terminal."""
    if sys.stdin is None or not sys.stdin.isatty():
        return False
    print(ASK.format(n=count), flush=True)
    try:
        return sys.stdin.readline().rstrip("\r\n") == WORD
    except (KeyboardInterrupt, UnicodeError):
        return False


def state_of(root_fd, old, new, held):
    """What is true of a move now, read from both names: "moved", "both names" or "not moved"."""
    names = []
    for rel in (old, new):
        parts = rel.split("/")
        try:
            folder = open_folder(root_fd, parts[:-1])
            try:
                names.append(identity(folder, parts[-1]))
            finally:
                os.close(folder)
        except (OSError, Problem):
            names.append(None)
    if names[1] != held[:2]:
        return "not moved"
    return "both names" if names[0] == held[:2] else "moved"


def move_all(root, root_fd, moves):
    current = moves[0][0]
    try:
        for current, new, held in moves:
            move_one(root_fd, current, new, held)
    except (Problem, KeyboardInterrupt) as e:
        states = [state_of(root_fd, *move) for move in moves]
        for state, (old, new, _) in zip(states, moves):
            print(f"{state}: {lc.shown(old)} -> {lc.shown(new)}")
        reason = str(e) or "you stopped it"
        if "both names" in states and BOTH not in reason:
            reason += f"; {BOTH}"
        print(STOPPED.format(file=lc.shown(current), reason=reason, n=states.count("moved")))
        return 1
    done = len(moves)
    print(DONE.format(n=done))
    for folder in sorted({posixpath.dirname(old) for old, _, _ in moves}):
        if folder and not lc.link_on_way(root, folder):
            try:
                empty = not os.listdir(os.path.join(root, folder))
            except OSError:
                continue
            if empty:
                print(f"left empty: {lc.shown(folder)}/")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="layout_move.py", description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--list", action="store_true", help="show and never ask")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    if not SAFE:
        print("layout_move: this system cannot open a folder without following links, so nothing is moved here",
              file=sys.stderr)
        return 1
    try:
        data = lc.check_project(args.folder, join=False)
    except lc.Nothing as e:
        print(f"layout_move: {e}", file=sys.stderr)
        return 2
    except RecursionError:
        print("layout_move: the folders are nested too deep to be read", file=sys.stderr)
        return 1
    if not data["state"]:
        print(f"layout_move: this folder has no {lc.path_rule.STATE}, so nothing is moved; give the project's own "
              "folder", file=sys.stderr)
        return 2
    if lc.path_rule.STATE in data["not_read"]:
        print(f"layout_move: {lc.path_rule.STATE} could not be read, so what is registered there is not known",
              file=sys.stderr)
        print(NOTHING)
        return 1
    root = data["root"]
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        moves, stays = sort_out(root, root_fd, data)
        show(root, moves, stays)
        if not moves:
            print(NOTHING)
            return 0
        if args.list:
            return 1
        if not said_yes(len(moves)):
            print(NOTHING)
            return 1
        return move_all(root, root_fd, moves)
    finally:
        os.close(root_fd)


if __name__ == "__main__":
    sys.exit(main())
