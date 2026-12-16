#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The audio library of a project (package VQ-P5-2, decision 3 of the VQ-P5 spec): the person's own music and sound-effect files, kept in `<data_dir>/media-library/`,
beside the media store's `media/` folder and never inside it, so the store's sweep, its quota and its retention never see it. It is outside the project, outside git
and outside the workbench: a file of the library never enters a project's tree. A file is kept until the person removes it (`audio-remove`): there is no retention, no
sweep and no purge.

The folder holds the marker file `.openhora-media-library` (mode 0400, written once by `root_of`), the items' files `audio-<sha12>.wav` (mode 0400, never rewritten: the
name is the first 12 hexadecimal characters of the file's own sha256), the one index `library.json` (mode 0600, written whole by a temporary file and `os.replace`
under the lock `.library.lock`) and, while an import runs, a scratch folder `.scratch-<12 hex>/` (mode 0700) that the renderer's `audio-normalise` writes into and that is
removed when the import ends. Every path is opened with O_NOFOLLOW and through the descriptor of its folder.

The index is `{"version": 3, "items": [{id, kind, sha256, file, seconds, licence, source, source_sha256, added_at, author, credit, description, role}]}`:

  * `id`      `[a-z0-9-]{1,32}`, unique; derived from the file's name (folded to ASCII, cut, `-2`, `-3`... on a clash) or given by the person
  * `kind`    `music` (a bed) or `sfx` (a sound effect)
  * `sha256`  the sha256 of the normalised file (PCM 48 kHz stereo WAV, made by the renderer's container), and `file` is `audio-<sha12>.wav`
  * `seconds` the normalised file's length, at most 600
  * `licence` the person's own words, 1 to 120 printable characters; shown at the approval and at delivery
  * `source`  `own` for a file the person gave, else the name of the online source it was kept from (VQ-P5-3b); then `licence` is written by code: `<licence id>, <source> item <item id>`
  * `source_sha256` the sha256 of the file as the person gave it, so the same file imported twice is the same item (`replayed`), never a duplicate
  * `added_at` a UTC stamp
  * `author`, `credit` (index version 2, VQ-P5-3b) what the source said of the author (at most 100 characters) and the credit line its licence asks for (CC BY: at most 600 characters), null for the person's own file;
    `credit` is null for a CC0 or public-domain sound
  * `description`, `role` (index version 3, VQ-P5-4a) `description` is one printable line of at most 60 characters or null (the cleaned title of a sound kept from a source, the person's own
    words for an import, the pinned description of a starter sound); it is text a source or a person wrote and is never interpreted. `role` is a role name of the sound guide
    (`shared/references/video-sound.json`) or null; at most one item holds a given role, and setting a role on an item clears it on the item that held it, in the same index write.
    The library checks the form of a role; that it exists in the guide and has the item's kind is the operation's check (runtime/ops_audio.py). There is no migration: an index of version 1 or 2 is damaged

The same file imported twice (same `sha256` once normalised, or the same `source_sha256`) is the same item, whatever licence or id the second import names; the file of
another kind is refused (`exists_other_kind`). A quota (LIBRARY_QUOTA_BYTES) refuses an import that would pass it (`library_full`). The module stores and nothing else:
the normalisation is the renderer's (a container; the host never parses a stranger's media, VD4) and the approval of the sounds a video uses is runtime/audio_approval
(`runtime/ops_audio.py`). It decides nothing about who may remove an item: the caller checks that no unfinished video's approved audio names it (`audio_in_use`).

Errors are one class, `LibError(message, code)`; `code` is one of usage, not_found, exists_other_kind, library_full, busy, no_space, unreadable, refused. A message never holds
a licence or a path.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import errno
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import references  # noqa: E402  (the reference store: `in_reference`, a reference is never a sound of the library)

ROOT_NAME = "media-library"
MARKER = ".openhora-media-library"
MARKER_TEXT = b"openhora audio library: the person's own sounds, kept until the person removes them\n"
INDEX = "library.json"
LOCK = ".library.lock"
SCRATCH = re.compile(r"\.scratch-[0-9a-f]{12}")
FILE = re.compile(r"audio-[0-9a-f]{12}\.wav")
ID = re.compile(r"[a-z0-9-]{1,32}")      # = providers/renderer: the item id of `--audio ITEM=FILE`
SHA256 = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(r"[a-z][a-z0-9-]{0,31}")
OWN = "own"
KINDS = ("music", "sfx")
VERSION = 3      # VQ-P5-4a: the items gained `description` and `role` (VQ-P5-3b added `author` and `credit`); there is no legacy library, so an index of version 1 or 2 is damaged, never read as an old one
LIBRARY_QUOTA_BYTES = 2 << 30      # the whole folder, as the references' quota (runtime/references.py QUOTA_BYTES)
SOURCE_MAX_BYTES = 256 << 20      # the largest file an import reads
SECONDS_MAX = 600.0      # = the renderer's audio-normalise limit (`audio_too_long` over 600 s)
LICENCE_MAX = 120
_MADE = {}      # scratch path -> (st_dev, st_ino) of the folder `scratch()` made, for the blocks that are open now
SCRATCH_STALE_SECONDS = 3600      # a scratch folder older than this was left by an import that died
ITEMS_MAX = 500
JSON_LIMIT = 2 * 1024 * 1024
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
CODES = ("usage", "not_found", "exists_other_kind", "library_full", "busy", "no_space", "unreadable", "refused")
ITEM_KEYS = {"id", "kind", "sha256", "file", "seconds", "licence", "source", "source_sha256", "added_at", "author", "credit", "description", "role"}
DESCRIPTION_MAX = 60
ROLE = re.compile(r"[a-z][a-z0-9-]{0,23}")      # = runtime/sound_guide.py ROLE (a test compares)
AUTHOR_MAX = 100      # = runtime/media_stock.py credit_line: an author is cut to this
CREDIT_MAX = 600      # = runtime/media_stock.py CREDIT_MAX (a test compares)
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
DIRECTORY = getattr(os, "O_DIRECTORY", 0)


class LibError(Exception):
    """A refusal of the library. `code` is one of CODES; the message is for a person and never holds a licence or a path."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code


# --- names ---------------------------------------------------------------------------------------------------------------------------


def root_path(data_dir: str) -> str:
    """The folder of the library, `<data_dir>/media-library`, without making anything."""
    return os.path.join(data_dir, ROOT_NAME)


def root_of(data_dir: str) -> str:
    """The folder of the library, made (mode 0700) with its marker file (mode 0400, written once) when it is not there yet. A `media-library` that is a link, or anything but a real
    folder, is refused (`refused`) before anything is made or changed."""
    os.close(_open_root(data_dir, make=True))
    return root_path(data_dir)


def in_library(path) -> bool:
    """True when the real path, or any folder above it, holds a regular file named `.openhora-media-library`: the path is inside the library. A path that cannot be resolved
    is read as it was written (true)."""
    try:
        here = os.path.realpath(os.fspath(path))
    except (OSError, ValueError, TypeError):
        return True
    while True:
        try:
            if stat.S_ISREG(os.lstat(os.path.join(here, MARKER)).st_mode):
                return True
        except OSError:
            pass
        parent = os.path.dirname(here)
        if parent == here:
            return False
        here = parent


def stamp(now=None) -> str:
    return time.strftime(STAMP_FORMAT, time.gmtime(time.time() if now is None else now))


def check_id(value, field: str = "id") -> str:
    """The item id, or LibError (usage) when it is not `[a-z0-9-]{1,32}`."""
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise LibError(f"{field} is 1 to 32 characters: lowercase letters, digits and hyphens", "usage")
    return value


def check_kind(value) -> str:
    if value not in KINDS:
        raise LibError("the kind is music or sfx", "usage")
    return value


def check_licence(value) -> str:
    """The licence the person states, as given: 1 to 120 printable characters, no space at either end."""
    if not isinstance(value, str) or not 1 <= len(value) <= LICENCE_MAX or value != value.strip() or not value.isprintable():
        raise LibError(f"the licence is your own words: 1 to {LICENCE_MAX} printable characters", "usage")
    return value


def check_description(value):
    """The description a person states, as given: None, or one printable line of 1 to DESCRIPTION_MAX characters with no space at either end (LibError usage). It is data and is never interpreted."""
    if value is None:
        return None
    if not isinstance(value, str) or not 1 <= len(value) <= DESCRIPTION_MAX or value != value.strip() or not value.isprintable():
        raise LibError(f"the description is your own words: 1 to {DESCRIPTION_MAX} printable characters on one line", "usage")
    return value


def clean_description(text):
    """A description made of a text a source wrote (a title): its characters that are not printable become spaces, every run of spaces is one space, the result is cut to DESCRIPTION_MAX
    and stripped; None when nothing is left."""
    flat = "".join(c if c.isprintable() else " " for c in str(text or ""))
    return " ".join(flat.split())[:DESCRIPTION_MAX].strip() or None


def check_role(value):
    """The form of a role name, or LibError (usage): None, or `[a-z][a-z0-9-]{0,23}`. Whether the sound guide has the role and the kind it asks for is the caller's check."""
    if value is None:
        return None
    if not isinstance(value, str) or not ROLE.fullmatch(value):
        raise LibError("a role is 1 to 24 characters: lowercase letters, digits and hyphens, starting with a letter", "usage")
    return value


def derive_id(name: str, taken, kind: str = "sfx") -> str:
    """An id from a file's name: its stem folded to ASCII lowercase, every other run of characters one hyphen, cut to 32, `-2`, `-3`... on a clash with `taken`. A name with nothing
    left is the kind (`music` or `sfx`)."""
    stem = os.path.splitext(os.path.basename(str(name)))[0]
    folded = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode("ascii").lower()
    base = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")[:32].strip("-") or kind
    if base not in taken:
        return base
    n = 2
    while True:
        suffix = f"-{n}"
        candidate = base[:32 - len(suffix)].rstrip("-") + suffix
        if candidate not in taken:
            return candidate
        n += 1


def _is_num(value) -> bool:
    return type(value) in (int, float) and value == value and abs(value) != float("inf")


# --- descriptors: nothing is followed -------------------------------------------------------------------------------------------------


def _open_root(data_dir: str, *, make: bool = False) -> int:
    """A descriptor of the library's folder, opened without following a link. The folder is looked at with `lstat` first: a link, a file or any other thing that is not a real folder is
    `refused`, and nothing is made or changed in what it points to. With `make` the folder is made (0700) when it is not there, `fchmod` is applied through the descriptor, and the marker is
    written once through it (`dir_fd`); every later step of the caller goes through the same descriptor."""
    root = root_path(data_dir)
    not_real = LibError("the audio library's folder is not a real folder: remove it and import again", "refused")
    try:
        info = os.lstat(root)
    except FileNotFoundError:
        info = None
    except OSError:
        raise LibError("the audio library's folder cannot be opened", "unreadable") from None
    if info is not None and not stat.S_ISDIR(info.st_mode):
        raise not_real
    if info is None:
        if not make:
            raise LibError("there is no audio library yet", "not_found")
        try:
            os.makedirs(data_dir, exist_ok=True)
            os.mkdir(root, 0o700)
        except FileExistsError:
            pass      # made meanwhile; the open below refuses a link put there
        except OSError:
            raise LibError("the audio library's folder cannot be made", "unreadable") from None
    try:
        fd = os.open(root, os.O_RDONLY | DIRECTORY | NOFOLLOW)
    except FileNotFoundError:
        raise LibError("there is no audio library yet", "not_found") from None
    except OSError as e:
        if e.errno in (errno.ELOOP, errno.ENOTDIR):
            raise not_real from None
        raise LibError("the audio library's folder cannot be opened", "unreadable") from None
    try:
        if not stat.S_ISDIR(os.fstat(fd).st_mode):
            raise not_real
        if make:
            os.fchmod(fd, 0o700)
            try:
                mark = os.open(MARKER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW, 0o400, dir_fd=fd)
            except FileExistsError:
                mark = None
            if mark is not None:
                try:
                    os.write(mark, MARKER_TEXT)
                finally:
                    os.close(mark)
    except LibError:
        os.close(fd)
        raise
    except OSError:
        os.close(fd)
        raise LibError("the audio library's folder cannot be made", "unreadable") from None
    return fd


def _open_in(dfd: int, name: str, flags: int, mode: int = 0o600) -> int:
    return os.open(name, flags | NOFOLLOW, mode, dir_fd=dfd)


def _remove_tree(parent_fd: int, name: str) -> bool:
    """Remove a file, a link (the link itself) or a folder tree by name from the folder `parent_fd`, never following a link. True when it is gone."""
    try:
        info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    if not stat.S_ISDIR(info.st_mode):
        try:
            os.unlink(name, dir_fd=parent_fd)
            return True
        except OSError:
            return False
    try:
        sub = os.open(name, os.O_RDONLY | DIRECTORY | NOFOLLOW, dir_fd=parent_fd)
    except OSError:
        return False
    clean = True
    try:
        if not os.path.samestat(os.fstat(sub), info):
            return False
        with contextlib.suppress(OSError):
            os.fchmod(sub, 0o700)
        for child in os.listdir(sub):
            clean = _remove_tree(sub, child) and clean
    finally:
        os.close(sub)
    if not clean:
        return False
    try:
        os.rmdir(name, dir_fd=parent_fd)
        return True
    except OSError:
        return False


@contextlib.contextmanager
def _lock(dfd: int, *, wait: bool = True):
    """The exclusive lock of the library, opened without following a link. Without `wait`, a lock held by another process is `busy`."""
    try:
        fd = _open_in(dfd, LOCK, os.O_WRONLY | os.O_CREAT)
    except OSError:
        raise LibError("the audio library's lock cannot be taken", "unreadable") from None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            raise LibError("another command is working on the audio library now", "busy") from None
        yield
    finally:
        os.close(fd)


# --- the index -------------------------------------------------------------------------------------------------------------------------


def _check_item(item) -> dict:
    """The item, or LibError (unreadable) when a key or a type is not as the module text says."""
    def bad():
        raise LibError("the audio library's index is damaged", "unreadable")
    if not isinstance(item, dict) or set(item) != ITEM_KEYS:
        bad()
    if not (isinstance(item["id"], str) and ID.fullmatch(item["id"])) or item["kind"] not in KINDS:
        bad()
    if not (isinstance(item["sha256"], str) and SHA256.fullmatch(item["sha256"])) or item["file"] != f"audio-{item['sha256'][:12]}.wav":
        bad()
    if not (_is_num(item["seconds"]) and 0 < item["seconds"] <= SECONDS_MAX + 0.5):
        bad()
    try:
        check_licence(item["licence"])
    except LibError:
        bad()
    if not (isinstance(item["source"], str) and SOURCE.fullmatch(item["source"])):
        bad()
    if not (isinstance(item["source_sha256"], str) and SHA256.fullmatch(item["source_sha256"])):
        bad()
    if not (isinstance(item["added_at"], str) and STAMP.fullmatch(item["added_at"])):
        bad()
    for key, limit in (("author", AUTHOR_MAX), ("credit", CREDIT_MAX)):      # text a library wrote (or null): one printable line, capped
        if not (item[key] is None or (isinstance(item[key], str) and 1 <= len(item[key]) <= limit and item[key].isprintable() and item[key] == item[key].strip())):
            bad()
    if item["credit"] is not None and item["author"] is None:
        bad()      # a credit names its author
    try:      # VQ-P5-4a: text a source or a person wrote (or null), and a role's form
        check_description(item["description"])
        check_role(item["role"])
    except LibError:
        bad()
    return item


def _read_index(dfd: int) -> list:
    try:
        fd = _open_in(dfd, INDEX, os.O_RDONLY)
    except FileNotFoundError:
        return []
    except OSError:
        raise LibError("the audio library's index cannot be opened", "unreadable") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > JSON_LIMIT:
            raise LibError("the audio library's index is damaged", "unreadable")
        with os.fdopen(fd, "rb", closefd=False) as f:
            data = f.read(JSON_LIMIT + 1)
    finally:
        os.close(fd)
    try:
        doc = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise LibError("the audio library's index is damaged", "unreadable") from None
    if not isinstance(doc, dict) or set(doc) != {"version", "items"} or doc["version"] != VERSION or type(doc["version"]) is not int or not isinstance(doc["items"], list) \
            or len(doc["items"]) > ITEMS_MAX:
        raise LibError("the audio library's index is damaged", "unreadable")
    seen, roles = set(), set()
    for item in doc["items"]:
        _check_item(item)
        if item["id"] in seen or (item["role"] is not None and item["role"] in roles):      # an id, and a role, is held by one item
            raise LibError("the audio library's index is damaged", "unreadable")
        seen.add(item["id"])
        roles.add(item["role"])
    return doc["items"]


def _write_index(dfd: int, items: list) -> None:
    """Write the index whole: a temporary file, then `os.replace`, so a reader sees the old index or the new one and never half of one."""
    temporary = f".{INDEX}.part"
    try:
        fd = _open_in(dfd, temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    except OSError:
        raise LibError("the audio library's index cannot be written", "unreadable") from None
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(json.dumps({"version": VERSION, "items": items}, sort_keys=True).encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        with contextlib.suppress(OSError):
            os.unlink(temporary, dir_fd=dfd)
        if e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
            raise LibError("the disk is full", "no_space") from None
        raise LibError("the audio library's index cannot be written", "unreadable") from None
    finally:
        os.close(fd)
    os.replace(temporary, INDEX, src_dir_fd=dfd, dst_dir_fd=dfd)


def items(data_dir: str) -> list:
    """Every item of the library, in the order they were added; [] when there is no library yet. LibError (unreadable) for a damaged index."""
    try:
        dfd = _open_root(data_dir)
    except LibError as e:
        if e.code == "not_found":
            return []
        raise
    try:
        return _read_index(dfd)
    finally:
        os.close(dfd)


def get(data_dir: str, item_id) -> dict:
    """One item, or LibError (not_found)."""
    check_id(item_id)
    for item in items(data_dir):
        if item["id"] == item_id:
            return item
    raise LibError("there is no such sound in the library", "not_found")


def find_source(data_dir: str, source_sha256: str):
    """The item made from a file whose sha256 (as the person gave it) is `source_sha256`, or None."""
    return next((i for i in items(data_dir) if i["source_sha256"] == source_sha256), None)


def usage(data_dir: str) -> int:
    """The bytes of every regular file under the library's folder, counted with `lstat` (no link is followed)."""
    total, stack = 0, [root_path(data_dir)]
    try:
        if not stat.S_ISDIR(os.lstat(stack[0]).st_mode):      # a link in place of the folder is not followed
            return 0
    except OSError:
        return 0
    while stack:
        folder = stack.pop()
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISDIR(info.st_mode):
                if not SCRATCH.fullmatch(entry.name):      # a scratch folder holds the file being imported, which `add` counts once as `size`
                    stack.append(entry.path)
            elif stat.S_ISREG(info.st_mode):
                total += info.st_size
    return total


# --- the files of items ---------------------------------------------------------------------------------------------------------------


def _digest_fd(fd: int) -> str:
    digest = hashlib.sha256()
    with os.fdopen(fd, "rb", closefd=False) as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def hash_source(path: str) -> tuple:
    """(sha256, size) of a file the person names, read once through one descriptor: a link, a file that is not regular, a file in the library or in a reference store, or one over
    SOURCE_MAX_BYTES is refused (LibError usage, unreadable or refused). The path is the person's own and is never kept."""
    if not isinstance(path, str) or not path or "\x00" in path:
        raise LibError("give the path of a sound file on this computer", "usage")
    if in_library(path) or references.in_reference(path):
        raise LibError("that file is inside a store of this program: give your own file", "refused")
    try:
        fd = os.open(path, os.O_RDONLY | NOFOLLOW)
    except FileNotFoundError:
        raise LibError("that file is not there", "not_found") from None
    except OSError:
        raise LibError("that file cannot be read (a link is not followed)", "unreadable") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise LibError("that is not a plain file", "unreadable")
        if info.st_size > SOURCE_MAX_BYTES:
            raise LibError(f"that file is over {SOURCE_MAX_BYTES >> 20} MiB", "refused")
        return _digest_fd(fd), info.st_size
    finally:
        os.close(fd)


def path_of(data_dir: str, item: dict) -> str:
    """The absolute path of an item's file, for a render's `--audio ITEM=FILE`: a regular file with one link, opened without following a link (LibError not_found or unreadable)."""
    _check_item(item)
    dfd = _open_root(data_dir)
    try:
        try:
            info = os.stat(item["file"], dir_fd=dfd, follow_symlinks=False)
        except FileNotFoundError:
            raise LibError("that sound's file is not in the library", "not_found") from None
        except OSError:
            raise LibError("that sound's file cannot be read", "unreadable") from None
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise LibError("that sound's file is not a plain file", "unreadable")
    finally:
        os.close(dfd)
    return os.path.join(root_path(data_dir), item["file"])


def sha256_of(data_dir: str, item: dict) -> str:
    """The sha256 of an item's file as it is now, read in 1 MiB chunks from one descriptor (the check that it is still what was approved)."""
    _check_item(item)
    dfd = _open_root(data_dir)
    try:
        try:
            fd = _open_in(dfd, item["file"], os.O_RDONLY)
        except FileNotFoundError:
            raise LibError("that sound's file is not in the library", "not_found") from None
        except OSError:
            raise LibError("that sound's file cannot be read", "unreadable") from None
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise LibError("that sound's file is not a plain file", "unreadable")
            return _digest_fd(fd)
        finally:
            os.close(fd)
    finally:
        os.close(dfd)


@contextlib.contextmanager
def scratch(data_dir: str):
    """A scratch folder inside the library (`.scratch-<12 hex>`, mode 0700) for the renderer's normalised file; yields its absolute path and removes it when the block ends. At the start
    the scratch folders of earlier imports that were never cleaned (older than SCRATCH_STALE_SECONDS) are removed. Everything goes through the descriptor of the library's folder opened
    first, so a link put in place of the folder meanwhile is never followed."""
    dfd = _open_root(data_dir, make=True)
    name = f".scratch-{secrets.token_hex(6)}"
    try:
        _sweep_scratch(dfd)
        try:
            os.mkdir(name, 0o700, dir_fd=dfd)
            made = os.stat(name, dir_fd=dfd, follow_symlinks=False)
            held = os.open(name, os.O_RDONLY | DIRECTORY | NOFOLLOW, dir_fd=dfd)      # kept open until the block ends: while it is open the folder's inode cannot be given to another folder
        except OSError:
            raise LibError("the audio library's scratch folder cannot be made", "unreadable") from None
        path = os.path.join(root_path(data_dir), name)
        _MADE[path] = (made.st_dev, made.st_ino)      # what `add` compares the folder with before it keeps anything from it
        try:
            yield path
        finally:
            _MADE.pop(path, None)
            _remove_tree(dfd, name)
            os.close(held)
    finally:
        os.close(dfd)


def _sweep_scratch(dfd: int, now: float = None) -> int:
    """Remove the scratch folders of the library older than SCRATCH_STALE_SECONDS; returns how many went."""
    gone, limit = 0, (time.time() if now is None else now) - SCRATCH_STALE_SECONDS
    try:
        names = os.listdir(dfd)
    except OSError:
        return 0
    for name in names:
        if not SCRATCH.fullmatch(name):
            continue
        try:
            info = os.stat(name, dir_fd=dfd, follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISDIR(info.st_mode) and info.st_mtime < limit and _remove_tree(dfd, name):
            gone += 1
    return gone


def _open_scratch(dfd: int, scratch_path: str) -> int:
    """A descriptor of the scratch folder `scratch()` made, only when it is still that folder: the name under the library's descriptor is not a link and has the device and inode recorded at
    `mkdir`. Anything else (swapped for a link or for another folder meanwhile, or never made by `scratch()`) is `refused`."""
    name = os.path.basename(scratch_path)
    made = _MADE.get(scratch_path)
    refused = LibError("the scratch folder is not the one that was made for this import", "refused")
    if made is None or not SCRATCH.fullmatch(name):
        raise refused
    try:
        now = os.stat(name, dir_fd=dfd, follow_symlinks=False)
        sub = os.open(name, os.O_RDONLY | DIRECTORY | NOFOLLOW, dir_fd=dfd)
    except OSError:
        raise refused from None
    if not stat.S_ISDIR(now.st_mode) or (now.st_dev, now.st_ino) != made or (os.fstat(sub).st_dev, os.fstat(sub).st_ino) != made:
        os.close(sub)
        raise refused
    return sub


def add(data_dir: str, *, scratch_path: str, normalised: dict, kind: str, licence: str, source_sha256: str, item_id=None, name: str = "", source: str = OWN, now=None,
        author=None, credit=None, description=None, role=None, role_if_free=False) -> dict:
    """Store what the renderer's `audio-normalise` made in `scratch_path`: `normalised` is its answer (`file`, `sha256`, `seconds`; checked here, the file is hashed again).
    Returns {"item", "replayed": bool}. Under the library's lock: an item with the same sha256 (or the same `source_sha256`) is returned as it is, `replayed` true; the same file
    of another kind is `exists_other_kind`; a file that would pass the quota is `library_full`; an id that is already taken is `usage`. The file is moved into place (0400), then the
    index is written. `author` and `credit` (VQ-P5-3b) are what a source's candidate said and the credit line its licence asks for: null for the person's own file and for a CC0 or
    public-domain sound, which asks for no credit; the item is checked with them. `description` and `role` (VQ-P5-4a) are checked in form; a role another item holds moves to this one, in the
    same index write (the other item keeps everything else); with `role_if_free` it does not: a role another item holds stays with that item and the new item is kept with no role. The role of an item that is replayed is not touched: `set_role` is the call for that."""
    check_kind(kind)
    check_licence(licence)
    check_description(description)
    check_role(role)
    if not (isinstance(source, str) and SOURCE.fullmatch(source)) or not (isinstance(source_sha256, str) and SHA256.fullmatch(source_sha256)):
        raise LibError("the source is not valid", "usage")
    if item_id is not None:
        check_id(item_id)
    name_in = normalised.get("file") if isinstance(normalised, dict) else None
    digest, seconds = (normalised.get("sha256"), normalised.get("seconds")) if isinstance(normalised, dict) else (None, None)
    if not (isinstance(name_in, str) and FILE.fullmatch(name_in) and isinstance(digest, str) and SHA256.fullmatch(digest) and name_in == f"audio-{digest[:12]}.wav"
            and _is_num(seconds) and 0 < seconds <= SECONDS_MAX + 0.5):
        raise LibError("the renderer's answer for the sound is not what was expected", "refused")
    dfd = _open_root(data_dir, make=True)
    try:
        with _lock(dfd):
            current = _read_index(dfd)
            same = next((i for i in current if i["sha256"] == digest or i["source_sha256"] == source_sha256), None)
            if same is not None:
                if same["kind"] != kind:
                    raise LibError(f"that file is already in the library as {same['id']}, as a {'music bed' if same['kind'] == 'music' else 'sound effect'}", "exists_other_kind")
                return {"item": same, "replayed": True}
            if len(current) >= ITEMS_MAX:
                raise LibError(f"the library holds {ITEMS_MAX} sounds: remove one first", "library_full")
            taken = {i["id"] for i in current}
            if item_id is not None and item_id in taken:
                raise LibError(f"the id {item_id} is already in the library", "usage")
            if role_if_free and any(i["role"] == role for i in current):
                role = None
            chosen = item_id if item_id is not None else derive_id(name, taken, kind)
            item = {"id": chosen, "kind": kind, "sha256": digest, "file": name_in, "seconds": round(float(seconds), 3), "licence": licence, "source": source,
                    "source_sha256": source_sha256, "added_at": stamp(now), "author": author, "credit": credit, "description": description, "role": role}
            _check_item(item)
            # the item is checked before the file is renamed into the library: a refusal leaves nothing behind
            sub = _open_scratch(dfd, scratch_path)
            try:
                try:
                    fd = _open_in(sub, name_in, os.O_RDONLY)
                except OSError:
                    raise LibError("the renderer's normalised file is not there", "refused") from None
                try:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        raise LibError("the renderer's normalised file is not a plain file", "refused")
                    if _digest_fd(fd) != digest:
                        raise LibError("the renderer's normalised file is not the one it named", "refused")
                    size = info.st_size
                finally:
                    os.close(fd)
                if usage(data_dir) + size > LIBRARY_QUOTA_BYTES:
                    raise LibError("the audio library is full: remove a sound first", "library_full")
                try:
                    os.chmod(name_in, 0o400, dir_fd=sub, follow_symlinks=False)
                except (OSError, NotImplementedError):
                    fd = _open_in(sub, name_in, os.O_RDONLY)
                    try:
                        os.fchmod(fd, 0o400)
                    finally:
                        os.close(fd)
                try:
                    os.rename(name_in, name_in, src_dir_fd=sub, dst_dir_fd=dfd)
                except OSError as e:
                    if e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
                        raise LibError("the disk is full", "no_space") from None
                    raise LibError("the sound cannot be stored", "unreadable") from None
            finally:
                os.close(sub)
            try:
                _write_index(dfd, [dict(i, role=None) if role is not None and i["role"] == role else i for i in current] + [item])
            except LibError:
                with contextlib.suppress(OSError):
                    os.unlink(name_in, dir_fd=dfd)      # nothing refers to the file: it must not stay
                raise
            return {"item": item, "replayed": False}
    finally:
        os.close(dfd)


# --- what a search found and the listen copy (VQ-P5-3b) ----------------------------------------------------------------------------------------


FOUND = re.compile(r"\.found-[0-9a-f]{12}\.json")
LISTEN = re.compile(r"\.listen-[0-9a-f]{12}\.wav")
TEMP_SECONDS = 86400      # a find and a listen copy are swept after a day: nothing here is the person's until `audio-keep`
FOUND_LIMIT = 64 * 1024


def found_name(kind: str, query: str, nonce: str = "") -> str:
    """The file of a search: `.found-<sha12>.json`, sha12 the first 12 hexadecimal characters of the sha256 of the kind, a line break, the words and, when given, a line break and the `nonce`
    that makes one run of the search its own find (the id the person's later calls name)."""
    text = "%s\n%s" % (kind, query) + ("\n" + nonce if nonce else "")
    return ".found-%s.json" % hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def found_id(name: str) -> str:
    """The `<sha12>` of a find's file name."""
    return name[len(".found-"):-len(".json")]


def listen_name(digest: str) -> str:
    """The listen copy of a normalised file: `.listen-<sha12>.wav`, sha12 the first 12 hexadecimal characters of the normalised file's sha256."""
    if not (isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{12,64}", digest)):
        raise LibError("the sound's hash is not valid", "usage")
    return ".listen-%s.wav" % digest[:12]


def _sweep_temp(dfd: int, now: float = None) -> int:
    """Remove the finds and the listen copies older than TEMP_SECONDS; returns how many went."""
    gone, limit = 0, (time.time() if now is None else now) - TEMP_SECONDS
    try:
        names = os.listdir(dfd)
    except OSError:
        return 0
    for name in names:
        if not (FOUND.fullmatch(name) or LISTEN.fullmatch(name)):
            continue
        try:
            info = os.stat(name, dir_fd=dfd, follow_symlinks=False)
        except OSError:
            continue
        if info.st_mtime < limit and _remove_tree(dfd, name):
            gone += 1
    return gone


def _write_found_at(dfd: int, name: str, data: bytes) -> None:
    """The find's bytes, written whole by a temporary file and `os.replace` through the open library folder."""
    _sweep_temp(dfd)
    temporary = f"{name}.part"
    try:
        fd = _open_in(dfd, temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    except OSError:
        raise LibError("the find cannot be kept", "unreadable") from None
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        with contextlib.suppress(OSError):
            os.unlink(temporary, dir_fd=dfd)
        if e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
            raise LibError("the disk is full", "no_space") from None
        raise LibError("the find cannot be kept", "unreadable") from None
    finally:
        os.close(fd)
    os.replace(temporary, name, src_dir_fd=dfd, dst_dir_fd=dfd)


def _found_bytes(doc: dict) -> bytes:
    data = json.dumps(doc, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(data) > FOUND_LIMIT:
        raise LibError("the find is too large to keep", "refused")
    return data


def write_found(data_dir: str, name: str, doc: dict) -> None:
    """Keep what a search found (a JSON document, 0600, written whole by a temporary file and `os.replace`) as `name` in the library's folder; the finds and listen copies older than a
    day are swept first. `name` is `found_name(...)`."""
    if not FOUND.fullmatch(name or ""):
        raise LibError("that is not the name of a find", "usage")
    data = _found_bytes(doc)
    dfd = _open_root(data_dir, make=True)
    try:
        with _lock(dfd):
            _write_found_at(dfd, name, data)
    finally:
        os.close(dfd)


def set_listen(data_dir: str, name: str, handle: str, listen: dict) -> None:
    """Record `listen` on the candidate `handle` of the find `name`, as one step under the library's lock: the find is read again inside the lock, so two fetches at the same time keep both
    records. A find that is gone or has no such handle is `not_found`."""
    if not FOUND.fullmatch(name or ""):
        raise LibError("that is not the name of a find", "usage")
    dfd = _open_root(data_dir, make=True)
    try:
        with _lock(dfd):
            try:
                fd = _open_in(dfd, name, os.O_RDONLY)
            except OSError:
                raise LibError("the search is gone: search again", "not_found") from None
            try:
                with os.fdopen(fd, "rb", closefd=False) as f:
                    doc = json.loads(f.read(FOUND_LIMIT + 1).decode("utf-8"))
            except (OSError, ValueError, UnicodeDecodeError, RecursionError):
                raise LibError("the search is gone: search again", "not_found") from None
            finally:
                os.close(fd)
            rows = doc.get("candidates") if isinstance(doc, dict) and isinstance(doc.get("candidates"), list) else []
            if not any(isinstance(r, dict) and r.get("handle") == handle for r in rows):
                raise LibError("the search holds no such candidate", "not_found")
            doc["candidates"] = [dict(r, listen=listen) if isinstance(r, dict) and r.get("handle") == handle else r for r in rows]
            _write_found_at(dfd, name, _found_bytes(doc))
    finally:
        os.close(dfd)


def read_founds(data_dir: str, now: float = None) -> list:
    """[(name, document, file time)] of the finds younger than a day, newest first, as stored (the caller checks each document): a file that is not a plain file of the right size or not JSON is
    left out. [] when there is no library."""
    try:
        dfd = _open_root(data_dir)
    except LibError as e:
        if e.code == "not_found":
            return []
        raise
    out, limit = [], (time.time() if now is None else now) - TEMP_SECONDS
    try:
        for name in os.listdir(dfd):
            if not FOUND.fullmatch(name):
                continue
            try:
                fd = _open_in(dfd, name, os.O_RDONLY)
            except OSError:
                continue
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > FOUND_LIMIT or info.st_mtime < limit:
                    continue
                with os.fdopen(fd, "rb", closefd=False) as f:
                    doc = json.loads(f.read(FOUND_LIMIT + 1).decode("utf-8"))
            except (OSError, ValueError, UnicodeDecodeError, RecursionError):
                continue
            finally:
                os.close(fd)
            if isinstance(doc, dict):
                out.append((name, doc, info.st_mtime))
    finally:
        os.close(dfd)
    return sorted(out, key=lambda row: (row[2], row[0]), reverse=True)


def make_listen(data_dir: str, *, scratch_path: str, normalised: dict) -> str:
    """Keep the normalised file the renderer made in `scratch_path` as the listen copy `.listen-<sha12>.wav` (0400): checked as `add` checks it (the renderer's answer, a plain file with one link,
    its hash), moved into the library's folder, never over another file's content (the same sound again is the same copy). Returns the copy's name. The copy is not an item: it counts in the quota
    until it is swept (a day) or kept (`add_listen`)."""
    name_in = normalised.get("file") if isinstance(normalised, dict) else None
    digest, seconds = (normalised.get("sha256"), normalised.get("seconds")) if isinstance(normalised, dict) else (None, None)
    if not (isinstance(name_in, str) and FILE.fullmatch(name_in) and isinstance(digest, str) and SHA256.fullmatch(digest) and name_in == f"audio-{digest[:12]}.wav"
            and _is_num(seconds) and 0 < seconds <= SECONDS_MAX + 0.5):
        raise LibError("the renderer's answer for the sound is not what was expected", "refused")
    dfd = _open_root(data_dir, make=True)
    try:
        with _lock(dfd):
            _sweep_temp(dfd)
            sub = _open_scratch(dfd, scratch_path)
            try:
                try:
                    fd = _open_in(sub, name_in, os.O_RDONLY)
                except OSError:
                    raise LibError("the renderer's normalised file is not there", "refused") from None
                try:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or _digest_fd(fd) != digest:
                        raise LibError("the renderer's normalised file is not the one it named", "refused")
                    size = info.st_size
                finally:
                    os.close(fd)
                if usage(data_dir) + size > LIBRARY_QUOTA_BYTES:
                    raise LibError("the audio library is full: remove a sound first", "library_full")
                target = listen_name(digest)
                with contextlib.suppress(OSError):
                    os.chmod(name_in, 0o400, dir_fd=sub, follow_symlinks=False)
                with contextlib.suppress(OSError):
                    os.unlink(target, dir_fd=dfd)      # the same sound again replaces its copy (and renews its day)
                try:
                    os.rename(name_in, target, src_dir_fd=sub, dst_dir_fd=dfd)
                except OSError as e:
                    if e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
                        raise LibError("the disk is full", "no_space") from None
                    raise LibError("the listen copy cannot be kept", "unreadable") from None
            finally:
                os.close(sub)
            return target
    finally:
        os.close(dfd)


def listen_path(data_dir: str, digest: str) -> str:
    """The absolute path of a listen copy, a plain file with one link opened without following a link (LibError not_found or unreadable)."""
    name = listen_name(digest)
    dfd = _open_root(data_dir)
    try:
        try:
            info = os.stat(name, dir_fd=dfd, follow_symlinks=False)
        except FileNotFoundError:
            raise LibError("the listen copy is gone: fetch the sound again", "not_found") from None
        except OSError:
            raise LibError("the listen copy cannot be read", "unreadable") from None
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise LibError("the listen copy is not a plain file", "unreadable")
    finally:
        os.close(dfd)
    return os.path.join(root_path(data_dir), name)


def read_listen(data_dir: str, digest: str, limit: int = 160 << 20, now: float = None) -> bytes:
    """The bytes of a listen copy for the page's player (`digest` is the sound's sha256, or its first 12 characters), read through one descriptor and checked against it (LibError not_found, unreadable)."""
    name = listen_name(digest)
    dfd = _open_root(data_dir)
    try:
        try:
            fd = _open_in(dfd, name, os.O_RDONLY)
        except FileNotFoundError:
            raise LibError("the listen copy is gone: fetch the sound again", "not_found") from None
        except OSError:
            raise LibError("the listen copy cannot be read", "unreadable") from None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
                raise LibError("the listen copy is not a plain file", "unreadable")
            if info.st_mtime < (time.time() if now is None else now) - TEMP_SECONDS:      # a listen copy lives a day: an older one is removed and is gone
                os.close(fd)
                fd = None
                _remove_tree(dfd, name)
                raise LibError("the listen copy is gone: fetch the sound again", "not_found")
            with os.fdopen(fd, "rb", closefd=False) as f:
                data = f.read(limit + 1)
        finally:
            if fd is not None:
                os.close(fd)
    finally:
        os.close(dfd)
    if not hashlib.sha256(data).hexdigest().startswith(digest):
        raise LibError("the listen copy is not the sound that was fetched", "unreadable")
    return data


def restore_listen(data_dir: str, digest: str, scratch_path: str) -> dict:
    """Copy the listen copy of the sound whose normalised sha256 is `digest` into the scratch folder `scratch()` made, as `audio-<sha12>.wav` (the form `add` reads), after its hash has been
    checked again. Returns `{"file", "sha256"}`, the part of the renderer's answer `add` needs besides `seconds`, which the caller has."""
    data = read_listen(data_dir, digest)
    if hashlib.sha256(data).hexdigest() != digest:
        raise LibError("the listen copy is not the sound that was fetched", "unreadable")
    dfd = _open_root(data_dir)
    try:
        sub = _open_scratch(dfd, scratch_path)
        try:
            name = f"audio-{digest[:12]}.wav"
            try:
                fd = _open_in(sub, name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except OSError:
                raise LibError("the scratch folder cannot take the sound", "unreadable") from None
            try:
                with os.fdopen(fd, "wb", closefd=False) as f:
                    f.write(data)
                    f.flush()
            except OSError as e:
                if e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
                    raise LibError("the disk is full", "no_space") from None
                raise LibError("the scratch folder cannot take the sound", "unreadable") from None
            finally:
                os.close(fd)
        finally:
            os.close(sub)
    finally:
        os.close(dfd)
    return {"file": name, "sha256": digest}


def drop_listen(data_dir: str, digest: str) -> None:
    """Remove a listen copy when it is there (a link is removed, never followed)."""
    try:
        dfd = _open_root(data_dir)
    except LibError:
        return
    try:
        _remove_tree(dfd, listen_name(digest))
    finally:
        os.close(dfd)


@contextlib.contextmanager
def locked(data_dir: str):
    """The library's lock, held for a block of the caller's: whoever approves a set of sounds takes it while it reads the items and writes the approval, and `remove` takes it for its
    whole check, so an item cannot go between the two."""
    dfd = _open_root(data_dir)
    try:
        with _lock(dfd):
            yield
    finally:
        os.close(dfd)


def remove(data_dir: str, item_id, guard=None) -> dict:
    """Remove one item: the index is written without it first, then its file goes. Returns the item removed. LibError (not_found) for an id that is not there. `guard(item)`, when given,
    is called under the library's lock before anything is changed and may raise to refuse (the caller refuses an item an unfinished video's approved audio names)."""
    check_id(item_id)
    dfd = _open_root(data_dir)
    try:
        with _lock(dfd):
            current = _read_index(dfd)
            found = next((i for i in current if i["id"] == item_id), None)
            if found is None:
                raise LibError("there is no such sound in the library", "not_found")
            if guard is not None:
                guard(found)
            rest = [i for i in current if i["id"] != item_id]
            _write_index(dfd, rest)
            if not any(i["file"] == found["file"] for i in rest):
                with contextlib.suppress(OSError):
                    os.unlink(found["file"], dir_fd=dfd)
            return found
    finally:
        os.close(dfd)


def set_role(data_dir: str, item_id, role, guard=None) -> dict:
    """Give the item the role `role`, or clear its role when `role` is None, as one index write under the library's lock: the item that held the role loses it in the same write.
    Returns {"item": the item as it is now, "cleared": the id of the item that lost the role, or None}. LibError (not_found) for an id that is not there. `guard(item)`, when given, is called
    under the lock before anything is changed and may raise (the caller checks the role against the sound guide and the item's kind)."""
    check_id(item_id)
    check_role(role)
    dfd = _open_root(data_dir)
    try:
        with _lock(dfd):
            current = _read_index(dfd)
            found = next((i for i in current if i["id"] == item_id), None)
            if found is None:
                raise LibError("there is no such sound in the library", "not_found")
            if guard is not None:
                guard(found)
            lost = next((i["id"] for i in current if role is not None and i["role"] == role and i["id"] != item_id), None)
            changed = [dict(i, role=role) if i["id"] == item_id else dict(i, role=None) if i["id"] == lost else i for i in current]
            if changed != current:
                _write_index(dfd, changed)
            return {"item": next(i for i in changed if i["id"] == item_id), "cleared": lost}
    finally:
        os.close(dfd)


def listing(data_dir: str) -> list:
    """The items as a page and the terminal show them: id, kind, seconds, licence, source, added_at, description, role. No file name, no hash of the person's source, no file content."""
    return [{k: i[k] for k in ("id", "kind", "seconds", "licence", "source", "added_at", "description", "role")} for i in items(data_dir)]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
