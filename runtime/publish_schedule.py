#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What an approval of a post schedules (package PB18): the snapshot files of the approved post, the command file of the one job that publishes
them (runtime/publish_job.py), the id of that job, and the question that is asked when a slot has passed. It calls no provider and publishes
nothing: runtime/effect_publish.py `execute` holds the seam that reaches the scheduler, and the job is the only code that publishes.

The snapshot. When the approval is executed, the post has just been built again from the content file and compared with the approved document
(runtime/effect_publish.py), so the files of that build are the approved post. They are copied, byte for byte and checked against the hashes of the
document (`text_sha256`, `comment_sha256`, `image.sha256`), into a private folder of the runtime's data folder named by the approval's hash:
`<data dir>/publish-jobs/<key>/<first 16 characters of the approved hash>/` (0700; files 0600). The command file names those files in its snapshot,
so the scheduler copies them again into the job's own folder and hashes them: the job runs on copies nobody can edit, and checks them against the
document's hashes once more when it fires. The image has a second check: the job reads the file the project holds at `image.source` again at the
slot, and its sha256 must be the document's `image.sha256`.

The job's id is `publish-<key>`, so one key has one job at a time (the scheduler refuses an id that is still scheduled), and the keys of the
publisher's ledger and of the publishing skill's own jobs are the same key.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effects  # noqa: E402

JOB_SCRIPT = "publish_job.py"
SYSTEM_PYTHON = "/usr/bin/python3"      # the scheduler hashes argv[0]: the system interpreter by its fixed path does not change with a package upgrade
FOLDER = "publish-jobs"
NOTICES = "publish-notices"
GRACE_MINUTES = 15      # the job's `grace_minutes` and the job's own bound: later than this after the slot, nothing is published (NFR-5)
TIMEOUT_MINUTES = 20
LEAD_SECONDS = 120      # a slot that is nearer than this (or past) is late: the job could not be set in time, so nothing is scheduled
ID_MAX = 63             # the scheduler's id rule: [a-z0-9][a-z0-9.-]{0,62}
LATE_QUESTION = ("The slot of this post ({slot}) has passed or is too near to schedule, so nothing was scheduled and nothing was published. "
                 "Publish now, or at the next free slot of the week? To publish now, or at another time, change the slot in the content file "
                 "({content}), then start the task again: you are asked about the post as it will go out.")
MISSED_QUESTION = ("The post {key} was not published: it was due at {slot} and could not be published within {grace} minutes of it. "
                   "Publish now, or at the next free slot of the week? Change the slot in the content file, then start the task again.")


class LateError(effects.EffectError):
    """The slot has passed (or is too near): the approval arrived late. Nothing is scheduled, nothing is published, and the decision is answered
    with the question (REQ-30)."""

    def __init__(self, doc: dict):
        super().__init__("late", f"the slot {doc['slot']} has passed or is too near to schedule")
        self.answer = LATE_QUESTION.format(slot=doc["slot"], content=doc["content"])


def slot_time(slot: str):
    """The slot as an aware datetime, or None."""
    try:
        when = datetime.datetime.fromisoformat(slot.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return when if when.tzinfo is not None else None


def is_late(slot: str, now) -> bool:
    """Whether the slot is past or nearer than LEAD_SECONDS (a slot that cannot be read is late too: nothing is scheduled on a guess)."""
    when = slot_time(slot)
    return when is None or when - now < datetime.timedelta(seconds=LEAD_SECONDS)


def job_id(key: str) -> str:
    """The id of the key's job: `publish-<key>`, or, for a key too long for the scheduler's rule, its first 40 characters and 8 of its hash."""
    plain = f"publish-{key}"
    if len(plain) <= ID_MAX:
        return plain
    return f"publish-{key[:40].rstrip('.-')}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:8]}"


def snapshot_folder(data_dir: str, key: str, digest: str) -> str:
    return os.path.join(data_dir, FOLDER, key, digest[:16])


def _private(path: str) -> None:
    os.makedirs(path, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)


def write_snapshot(data_dir: str, doc: dict, built, digest: str) -> dict:
    """Copy the built files into the approval's folder and return {"text", "comment", "image"} (absolute paths, or None). The bytes of each are
    checked against the document's hashes before and after the copy: EffectError `deviation` when one differs, with nothing scheduled."""
    folder = snapshot_folder(data_dir, doc["idempotency_key"], digest)
    path = data_dir
    for part in (FOLDER, doc["idempotency_key"], digest[:16]):
        path = os.path.join(path, part)
        _private(path)
    wanted = [("text", "post.txt", doc["text_sha256"]), ("comment", "comment.txt", doc["comment_sha256"]),
              ("image", doc["image"]["name"] if doc["image"] else None, doc["image"]["sha256"] if doc["image"] else None)]
    out = {}
    for what, name, expected in wanted:
        source = built.paths[what]
        if source is None:
            if expected is not None:
                raise effects.EffectError("deviation", f"the {what} of the post is not the approved one: nothing is scheduled")
            out[what] = None
            continue
        with open(source, "rb") as f:
            data = f.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise effects.EffectError("deviation", f"the {what} of the post is not the approved one: nothing is scheduled")
        target = os.path.join(folder, name)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(target, 0o600)
        out[what] = target
    return out


def command_file(doc: dict, files: dict, digest: str, *, root: str, project: str, data_dir: str, publisher: str, launcher: list, folders=()) -> dict:
    """The scheduler's command file of the one job. Every file the job reads is in the snapshot, except the three places the job only writes or
    must read as they are NOW: the ledger and the notices folder (`outputs`: the scheduler leaves those arguments as they are), and the project's
    image, which is given as a project folder and a relative path, never as a file the scheduler could swap for a copy."""
    job = os.path.join(root, "runtime", JOB_SCRIPT)
    platform_file = os.path.join(root, "shared", "references", "platforms", f"{doc['platform']}.json")
    resolver = os.path.join(root, "providers", "secrets", "resolver.py")
    notices = os.path.join(data_dir, NOTICES)
    _private(notices)
    python = SYSTEM_PYTHON if os.path.exists(SYSTEM_PYTHON) else sys.executable
    argv = [python, job, "--key", doc["idempotency_key"], "--platform", doc["platform"], "--slot", doc["slot"], "--platform-file", platform_file,
            "--publisher", publisher, "--text-file", files["text"], "--text-sha256", doc["text_sha256"], "--notices", notices,
            "--approved-sha256", digest]
    snapshot = [job, platform_file, publisher, resolver, files["text"]]
    for word in launcher:
        argv.append(f"--launcher={word}")
    if files["comment"]:
        argv += ["--comment-file", files["comment"], "--comment-sha256", doc["comment_sha256"]]
        snapshot.append(files["comment"])
    if files["image"]:
        argv += ["--image", files["image"], "--image-sha256", doc["image"]["sha256"], "--image-source", doc["image"]["source"], "--project", project]
        snapshot.append(files["image"])
    if doc["person_urn"]:
        argv += ["--person-urn", doc["person_urn"]]
    outputs = [notices]
    if doc["ledger"]:
        argv += ["--ledger", doc["ledger"]]
        outputs.append(doc["ledger"])
    for folder in folders:      # runtime.json's "path": the folders to put first on the job's PATH, so that uv resolves under the scheduler's short one
        argv += ["--path", folder]
    return {"argv": argv, "cwd": root, "snapshot": snapshot, "outputs": outputs, "grace_minutes": GRACE_MINUTES, "timeout_minutes": TIMEOUT_MINUTES}


def write_command_file(folder: str, job: dict) -> str:
    """The command file, next to the snapshot (0600). Returns its path."""
    path = os.path.join(folder, "job.json")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(job, f, indent=1)
        f.write("\n")
    os.chmod(path, 0o600)
    return path




if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
