#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The records of a week published by hand (package PB29): one hand-over per post, and the ledger of the posts published by hand. Files in the project's data folder, never in
the project, and never a word of a post: a hand-over record holds a path, a key, closed words, times and the hash of an image (runtime/manual_document.py check_handover).

  <data dir>/handovers/<platform>/<content key>.json          the hand-over of one post: when it is due, what image it may carry, who it was sent to, its address
  <data dir>/published-by-hand/<platform>/<content key>.json  the ledger: the address the person sent back for a post, and when

  read(data_dir, platform, key)         the checked record, or None
  write(data_dir, record)               check the form, then write atomically (0600 in 0700 folders)
  records(data_dir, platform=None)      the valid records, sorted by `due_at`, at most PER_FOLDER of a platform
  publish(data_dir, platform, key, address, at)   write the ledger record; returns the address it replaced, or None
  published_since(data_dir, platform, since_iso)  [{"idempotency_key", "post_url", "published_at", "by_hand": True}] with `at` from `since` on

A file that is a link, is larger than MAX_FILE or is not a valid record is skipped and never read again as one. Folders and files are made 0700 and 0600.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import manual_document  # noqa: E402
import publish_document  # noqa: E402

FOLDER = "handovers"              # <data_dir>/handovers/<platform>/<content key>.json
LEDGER = "published-by-hand"      # <data_dir>/published-by-hand/<platform>/<content key>.json
MAX_FILE = 16384
PER_TICK = 20
PER_FOLDER = 200
LEDGER_KEYS = ("version", "key", "platform", "address", "at")


def _folder(data_dir: str, kind: str, platform: str) -> str:
    if not publish_document.PLATFORM.fullmatch(platform):
        raise ValueError("platform")
    return os.path.join(data_dir, kind, platform)


def _path(data_dir: str, kind: str, platform: str, key: str) -> str:
    if not publish_document.KEY.fullmatch(key):
        raise ValueError("key")
    return os.path.join(_folder(data_dir, kind, platform), key + ".json")


def _load(path: str):
    """The JSON of a file read without following a link, at most MAX_FILE bytes; None when it is not there or is not a regular file of that size."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        with os.fdopen(fd, "rb") as f:
            raw = f.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE:
            return None
        return json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return None


def _store(path: str, record: dict) -> None:
    """Write one record atomically: a temporary file in the same folder, 0600, renamed over its place; the folders are 0700."""
    folder = os.path.dirname(path)
    top = os.path.dirname(folder)
    for part in (os.path.dirname(top), top, folder):
        os.makedirs(part, mode=0o700, exist_ok=True)
    for part in (top, folder):
        os.chmod(part, 0o700)
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read(data_dir: str, platform: str, key: str):
    """The checked hand-over record of a post, or None when there is none or it is not a valid record."""
    try:
        found = _load(_path(data_dir, FOLDER, platform, key))
        return manual_document.check_handover(found) if found is not None else None
    except ValueError:
        return None


def write(data_dir: str, record: dict) -> str:
    """Check the record (ValueError when it is not the closed form) and write it. Returns the path."""
    manual_document.check_handover(record)
    path = _path(data_dir, FOLDER, record["platform"], record["key"])
    _store(path, record)
    return path


def records(data_dir: str, platform=None) -> list:
    """The valid hand-over records of a platform (or of every platform), sorted by `due_at` then id. A file that is a link, is too large, is not valid or whose name is not its
    record's key is skipped."""
    base = os.path.join(data_dir, FOLDER)
    try:
        platforms = [platform] if platform else sorted(os.listdir(base))
    except OSError:
        return []
    out = []
    for name in platforms:
        if not publish_document.PLATFORM.fullmatch(name):
            continue
        try:
            files = sorted(f for f in os.listdir(os.path.join(base, name)) if f.endswith(".json") and not f.startswith("."))[-PER_FOLDER:]      # the newest names
        except OSError:
            continue
        for filename in files:
            found = read(data_dir, name, filename[:-5])
            if found is not None:
                out.append(found)
    out.sort(key=lambda r: (manual_document._time(r["due_at"]), r["id"]))
    return out


def _ledger(data_dir: str, platform: str, key: str):
    found = _load(_path(data_dir, LEDGER, platform, key))
    if not isinstance(found, dict) or set(found) != set(LEDGER_KEYS) or found["version"] != 1 or found["key"] != key or found["platform"] != platform:
        return None
    if not isinstance(found["address"], str) or manual_document._time(found["at"]) is None:
        return None
    return found


def publish(data_dir: str, platform: str, key: str, address: str, at: str):
    """Write the ledger record of a post published by hand. Returns the address it replaced, or None when there was none."""
    if not isinstance(address, str) or not manual_document.ADDRESS_TOKEN.fullmatch(address) or manual_document._time(at) is None:
        raise ValueError("ledger record")
    before = _ledger(data_dir, platform, key)
    _store(_path(data_dir, LEDGER, platform, key), {"version": 1, "key": key, "platform": platform, "address": address, "at": at})
    return before["address"] if before else None


def published_since(data_dir: str, platform: str, since_iso: str) -> list:
    """The posts published by hand on `platform` since `since_iso`, as the provider's ledger lists its own plus `by_hand`: sorted by time then key."""
    since = manual_document._time(since_iso)
    folder = _folder(data_dir, LEDGER, platform)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json") and not n.startswith("."))[-PER_FOLDER:]
    except OSError:
        return []
    out = []
    for name in names:
        found = _ledger(data_dir, platform, name[:-5]) if publish_document.KEY.fullmatch(name[:-5]) else None
        at = manual_document._time(found["at"]) if found else None
        if found is None or at is None or (since is not None and at < since):
            continue
        out.append((at, found["key"], {"idempotency_key": found["key"], "post_url": found["address"], "published_at": found["at"], "by_hand": True}))
    out.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in out]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
