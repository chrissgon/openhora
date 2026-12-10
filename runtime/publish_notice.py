#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The notices of the job that publishes a post (package PB18, REQ-15 and REQ-16): what the job left (runtime/publish_job.py writes one record per
firing into <data dir>/publish-notices/pending/), read and checked here, and said in the phrase table's words.

A record is a closed JSON object (NOTICE_KEYS): the key, the platform, the slot, the status (`published`, `failed`, `missed`), a closed code, the post's
address as the publisher printed it (only when it is in the platform's form), how the first comment went, the hash the person approved and the time.
It holds no text of the post. The messaging bridge sends each as a notice, with no button, to the listed senders (runtime/messaging_publish.py), and then
moves the file to `sent/` (`mark_sent`). A file that is not a valid record is left where it is and never sent.

  valid(record)          whether the record is one the job writes
  pending(data_dir)      [(path, record)] of the valid records waiting, oldest first
  mark_sent(data_dir, path)   move the file to sent/ (the one place a record leaves pending/)
  key_of(record, cfg)    the phrase-table key and fields of the notice: published (with its address), missed (with the question) or failed (with the code and the next step)

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FOLDER = "publish-notices"
NOTICE_KEYS = ("version", "key", "platform", "slot", "status", "code", "post_url", "first_comment", "approved_sha256", "at")
STATUS = ("published", "failed", "missed")
CODES = ("not_configured", "already_published", "outcome_unknown", "snapshot_changed", "provider_failed", "missed", "too_early", "account_changed")
FIRST_COMMENT = (None, "none", "posted", "failed")
KEY = re.compile(r"[a-z0-9][a-z0-9.-]{0,79}")
SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_FILE = 4096
PER_TICK = 20


def valid(record) -> bool:
    """Whether `record` is exactly what publish_job.py writes: its keys, closed words, a key that is a name, no field longer than a line."""
    if not isinstance(record, dict) or set(record) != set(NOTICE_KEYS) or record["version"] != 1:
        return False
    if not isinstance(record["key"], str) or not KEY.fullmatch(record["key"]) or record["status"] not in STATUS:
        return False
    if record["code"] is not None and record["code"] not in CODES:
        return False
    if (record["status"] == "published") != (record["code"] is None) or record["first_comment"] not in FIRST_COMMENT:
        return False
    if record["status"] == "missed" and record["code"] != "missed":
        return False
    for field in ("platform", "slot", "approved_sha256", "at"):
        if not isinstance(record[field], str) or not record[field] or len(record[field]) > 80 or re.search(r"[\x00-\x1f\x7f]", record[field]):
            return False
    url = record["post_url"]
    if url is not None and (not isinstance(url, str) or not url.startswith("https://") or len(url) > 500 or re.search(r"[\x00-\x20\x7f]", url)):
        return False
    return bool(SHA256.fullmatch(record["approved_sha256"]))


def folder(data_dir: str) -> str:
    return os.path.join(data_dir, FOLDER)


def pending(data_dir: str) -> list:
    """The valid records waiting, oldest first, at most PER_TICK. A file that is a link, too large or not a valid record is skipped."""
    where = os.path.join(folder(data_dir), "pending")
    try:
        names = sorted(n for n in os.listdir(where) if n.endswith(".json") and not n.startswith("."))
    except OSError:
        return []
    out = []
    for name in names:
        path = os.path.join(where, name)
        try:
            if os.path.islink(path) or os.path.getsize(path) > MAX_FILE:
                continue
            with open(path, encoding="utf-8") as f:
                record = json.load(f)
        except (OSError, ValueError):
            continue
        if valid(record):
            out.append((path, record))
        if len(out) >= PER_TICK:
            break
    return out


def mark_sent(data_dir: str, path: str) -> None:
    """Move a record from pending/ to sent/ (OSError when it cannot: the record is then sent again at the next tick)."""
    target = os.path.join(folder(data_dir), "sent")
    os.makedirs(target, mode=0o700, exist_ok=True)
    os.replace(path, os.path.join(target, os.path.basename(path)))


def phrase(record: dict) -> tuple:
    """(the phrase key, its fields) of the notice a record is said with."""
    fields = {"post_key": record["key"], "slot": record["slot"], "platform": record["platform"]}
    if record["status"] == "published":
        extra = "_NO_URL" if not record["post_url"] else ""
        fields["url"] = record["post_url"] or ""
        return "PUB_NOTICE_PUBLISHED" + extra + ("_COMMENT_FAILED" if record["first_comment"] == "failed" else ""), fields
    if record["status"] == "missed":
        return "PUB_NOTICE_MISSED", fields
    fields["code"] = record["code"]
    return "PUB_NOTICE_FAILED", fields


def next_key(record: dict) -> str:
    """The phrase key of the next step a failure states (REQ-16): one per closed code."""
    return "PUB_NEXT_" + record["code"].upper()


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
