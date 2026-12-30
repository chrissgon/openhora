#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The effect kind of a commit of files to a branch, made by the code provider under a standing approval.

It is the policy-path kind registered under the side-effect word `push` (runtime/effects.py KINDS): a handler writes
an effect document of that kind and hands it to ops.execute_under_policy, which checks the standing approval and runs
the code provider's commit-files. This module answers what the operation asks of a kind (the names are listed at the
head of runtime/effects.py): that it may run under a policy, the class of provider, the platform to resolve it with
(none: the code provider takes the configuration's), the effect the approval is checked against, the verb and its
arguments, the line that says what was done, and the check of the exact content (policy_judgement).

The document. Beside effects.EFFECT_KEYS it holds the two keys of DOCUMENT_KEYS, and nothing else:

  args             the provider's own flags, each followed by its value: --repo, --branch and --message-file once, --file
                   <repository path>=<absolute local path> once per file. No other flag, no `--flag=value` form
  target           <repo>@<branch>, those of the args
  files            the repository paths of the --file arguments, each once
  files_sha256     {repository path: the sha256 of the bytes to commit there}, one entry per file, no other
  message_sha256   the sha256 of the message file's bytes
  payload_sha256   content_sha256(files_sha256, message_sha256): one hash of the whole content, which the action records

A document that does not fit is a usage error, and nothing runs. Before any provider call, policy_judgement copies each
file and the message to the operation's private folder, hashing the bytes it copies, and refuses when one is not what the
document recorded; the operation gives the provider the copies, so what is committed is what was checked, whatever happens
to the original files afterwards (limit L15).

No skill's confirmation gate names this word, so the gate path never opens an effect of this kind and this module has
no function of that path (parse, verify, execute and the others); only describe is shared, since the state file's row
is made from it.

Usage (a library): python3 runtime/effect_commit.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effects  # noqa: E402  (the same folder)

PROVIDER_CLASS = "integration:vcs"
GATE = False  # no skill's confirmation gate names this word: the gate path never opens an effect of this kind
POLICY = True
VERB = "commit-files"  # the code provider's verb that commits files to a branch
DOCUMENT_KEYS = ("files_sha256", "message_sha256")  # what a document of this kind holds beside effects.EFFECT_KEYS
FILE, MESSAGE, REPO, BRANCH = "--file", "--message-file", "--repo", "--branch"
FLAGS = (REPO, BRANCH, MESSAGE, FILE)
FILES_MAX = 50  # the code provider's own limits (MAX_FILES, MAX_FILE_BYTES), checked before anything is copied
FILE_BYTES_MAX = 5 * 1024 * 1024
SHA256 = re.compile(r"[0-9a-f]{64}")
NOTHING = "nothing was committed"


def _usage(reason: str):
    return effects.EffectError("usage", reason)


def content_sha256(files_sha256: dict, message_sha256: str) -> str:
    """The one hash of a commit's whole content: the sha256 of the JSON text of {"files", "message"}, keys sorted, no
    spaces, ASCII escapes. A handler that builds such a document computes the same hash itself, since it imports nothing here."""
    text = json.dumps({"files": files_sha256, "message": message_sha256}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _parts(doc: dict) -> dict:
    """The document read for what it must hold: {"files": [(repository path, local path)], "message": local path}, in the
    order of the args. Anything else is a usage error (the head of this file has the form)."""
    args, single, files = doc["args"], {}, []
    for flag, value in zip(args[0::2], args[1::2]):
        if flag not in FLAGS or flag in single or not value.strip() or value.startswith("-"):
            raise _usage(f"the arguments of a commit are {REPO}, {BRANCH} and {MESSAGE} once and {FILE} once per file, "
                         "each followed by its value")
        if flag == FILE:
            path, _, local = value.partition("=")
            if not path or not os.path.isabs(local):
                raise _usage(f"{FILE} is <repository path>=<absolute local path>")
            files.append((path, local))
        else:
            single[flag] = value
    if len(args) % 2 or len(single) != 3 or not files:
        raise _usage(f"the arguments of a commit are {REPO}, {BRANCH} and {MESSAGE} once and {FILE} once per file, "
                     "each followed by its value")
    if not os.path.isabs(single[MESSAGE]):
        raise _usage(f"{MESSAGE} is an absolute local path")
    if len(files) > FILES_MAX:
        raise _usage(f"a commit has at most {FILES_MAX} files")
    if doc["target"] != f"{single[REPO]}@{single[BRANCH]}":
        raise _usage(f"the target of a commit is <repo>@<branch>, those of {REPO} and {BRANCH}")
    paths = [path for path, _ in files]
    repeated = sorted({path for path in paths if paths.count(path) > 1})
    if repeated:
        raise _usage(f"{repeated[0]} is given twice")
    if sorted(paths) != sorted(doc["files"]):
        raise _usage(f"files is not the list of the {FILE} paths, each once")
    recorded, message = doc["files_sha256"], doc["message_sha256"]
    if not isinstance(recorded, dict):
        raise _usage("files_sha256 is an object: a repository path and the sha256 of its file")
    differ = sorted(set(paths) ^ set(recorded))
    if differ:
        raise _usage(f"files_sha256 has no hash of {differ[0]}" if differ[0] in paths
                     else f"files_sha256 has a hash of {differ[0]}, which is not a file of the commit")
    for name, digest in [*sorted(recorded.items()), ("the message", message)]:
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise _usage(f"the hash of {name} is not 64 lowercase hexadecimal characters")
    if doc["payload_sha256"] != content_sha256(recorded, message):
        raise _usage("payload_sha256 is not the hash of files_sha256 and message_sha256")
    return {"files": files, "message": single[MESSAGE]}


def policy_platform(doc: dict):
    """The platform the provider is resolved with: none, the code provider is the configuration's."""
    return None


def policy_effect(doc: dict) -> dict:
    """What the standing approval is checked against (autonomy.covers): the four fields of the document."""
    return {"kind": doc["kind"], "target": doc["target"], "files": doc["files"], "items": doc["items"]}


def policy_argv(doc: dict) -> list:
    """The provider's verb and the document's own arguments, without the flags the operation adds."""
    _parts(doc)
    return [VERB, *doc["args"]]


def describe(doc: dict) -> str:
    """What is done, in one line."""
    return f"commit {doc['items']} files to {doc['target']}"


def _copy_checked(source: str, copy: str, recorded: str) -> str:
    """Copy source to copy (a new file, 0600) and return "" when the bytes copied have the recorded sha256, else why not.
    The source is opened once, its last part never through a link, and read in chunks from that descriptor; O_NONBLOCK
    keeps a named pipe from holding the operation. The hash is of the bytes written, so the copy is what was checked."""
    try:
        reading = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return "is missing"
    except (OSError, ValueError) as e:
        return "is not a regular file" if getattr(e, "errno", None) in (errno.ELOOP, errno.ENXIO) else f"cannot be read ({type(e).__name__})"
    try:
        if not stat.S_ISREG(os.fstat(reading).st_mode):
            return "is not a regular file"
        digest, size = hashlib.sha256(), 0
        with os.fdopen(os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            while True:
                chunk = os.read(reading, effects.HASH_CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > FILE_BYTES_MAX:
                    return f"is over {FILE_BYTES_MAX // (1024 * 1024)} MB"
                digest.update(chunk)
                f.write(chunk)
    except OSError as e:
        return f"cannot be copied to be checked ({type(e).__name__})"
    finally:
        os.close(reading)
    return "" if digest.hexdigest() == recorded else "is not the file the document recorded (its sha256 differs)"


def policy_judgement(root: str, project: str, doc: dict, run_script, policy_file: str, private: str, log=None,
                     data_dir=None, now=None) -> tuple:
    """(True, "", copies) or (False, why, {}): every file of the commit, in the order of the args, and then the message have
    the bytes the document recorded. Each is copied to `private` (a folder the caller made, 0700, and removes) under a name
    of this module's, and copies gives the caller the values that name the copies: the provider commits those. why names the
    repository path, never a local one. A commit has no judgement of its text: root, project, run_script, policy_file, log,
    data_dir and now are not used."""
    parts, values = _parts(doc), []
    for number, (path, local) in enumerate(parts["files"]):
        copy = os.path.join(private, f"file-{number}")
        why = _copy_checked(local, copy, doc["files_sha256"][path])
        if why:
            return False, f"the file for {path} {why}: {NOTHING}", {}
        values.append(f"{path}={copy}")
    message = os.path.join(private, "message")
    why = _copy_checked(parts["message"], message, doc["message_sha256"])
    if why:
        return False, f"the file of the commit message {why}: {NOTHING}", {}
    return True, "", {FILE: values, MESSAGE: message}


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
