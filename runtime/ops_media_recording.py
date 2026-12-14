#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The shared recording binding (package VQ-P8b, decision VD17 as amended by VQ-P8): the one function a step uses to hand a recording's derived files to a contained run.

`bind(ctx, rid, prepared_dir)` answers [(source, rel)], the pairs `ops_contained.execute(..., recording=...)` takes, and writes into `prepared_dir`, mode 0600, at the two closed run paths
(`path_rule.RECORDING_PATHS`) and nowhere else:

  - `.workbench-local/video/recording/transcript.json`, the edited transcript (`transcript.edited.json`) when the recording has one, else `transcript.json`: the words with their times;
  - `.workbench-local/video/recording/prosody.json`, the intonation: closed words and numbers computed by code (VQ-P8a's verb, written by VQ-P8e's step).

Its first statement is `ops_media_consent.require(ctx, ["transcript", "intonation"])`: a missing word raises `media_consent_missing` before anything is read or written. Both files are read
through `media.read_work` (the store's closed names, opened without following a link, one link, at most `media.JSON_LIMIT` bytes) before the first byte is written, so a missing or unreadable
file leaves nothing in `prepared_dir`. The names are a closed tuple: never the recording, a still, a render or any other file of the recording's folder, so no sound and no picture is
reachable from here (D2, VD3).

The caller owns `prepared_dir` and the run's folder `dest`: it reads the run's answer, then removes `prepared_dir` and calls `unbind(dest)` in a `finally` (the pattern of `ops_media_scan_explain.py`);
`unbind` removes the whole `cwd` of the run (its git objects hold the files too). `ops_contained.execute(..., recording=pairs)` marks the run folder, so that the upkeep removes what a crash left after a
day (`upkeep.RECORDING_COPY_DAYS`), and checks after the copy-in that the run got the bytes that were scanned. Only `outputs/stream.jsonl` stays, for `run_retention_days`.

`prepared_dir` must be `<data_dir>/prepared/contained-<n>` (its real path), the one place the upkeep's crash net covers: any other is refused with `recording_not_written` before anything is read or written.

Errors are `core.OpsError` (code 1) whose message starts with a closed code: `recording_transcript_missing`, `recording_prosody_missing`, `recording_unreadable`, `recording_not_written`.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import media  # noqa: E402
import ops_core as core  # noqa: E402
import ops_media_consent  # noqa: E402
import path_rule  # noqa: E402
import upkeep  # noqa: E402

TRANSCRIPT_NAMES = ("transcript.edited.json", "transcript.json")      # the edited words first; the closed names of the store
PROSODY_NAME = "prosody.json"
RUN_TRANSCRIPT, RUN_PROSODY = path_rule.RECORDING_PATHS


def _fail(code: str, text: str) -> "core.OpsError":
    return core.OpsError(f"{code}: {text}", 1)


def _read(data_dir: str, rid: str, names, missing: str) -> bytes:
    """The bytes of the first of `names` the recording has; `missing` is the closed code when none is there."""
    for name in names:
        try:
            return media.read_work(data_dir, rid, name)
        except media.MediaError as e:
            if e.code == "not_found":
                continue
            raise _fail("recording_unreadable", f"the recording's {name} cannot be read ({e.code})") from None
    raise _fail(missing, "the recording has no such file yet")


def bind(ctx: dict, rid: str, prepared_dir: str) -> list:
    """Hand the recording's transcript and intonation to a run: [(source, rel)] for the two files written under `prepared_dir`; see the module's docstring."""
    ops_media_consent.require(ctx, ["transcript", "intonation"])
    data_dir = ctx["cfg"]["data_dir"]
    real = os.path.realpath(prepared_dir)
    if os.path.dirname(real) != os.path.realpath(os.path.join(data_dir, "prepared")) or not os.path.basename(real).startswith(upkeep.PREPARED_PREFIX):
        # the upkeep's net covers `<data_dir>/prepared/contained-*` and nothing else, so the words are written nowhere else
        raise _fail("recording_not_written", "the prepared folder is not <data_dir>/prepared/contained-<n>")
    transcript = _read(data_dir, rid, TRANSCRIPT_NAMES, "recording_transcript_missing")
    prosody = _read(data_dir, rid, (PROSODY_NAME,), "recording_prosody_missing")
    pairs = []
    try:
        for rel, data in ((RUN_TRANSCRIPT, transcript), (RUN_PROSODY, prosody)):
            pairs.append((_write(prepared_dir, rel, data), rel))
    except OSError:
        unbind(prepared_dir)
        raise _fail("recording_not_written", "the copy for the run cannot be written") from None
    return pairs


def _write(prepared_dir: str, rel: str, data: bytes) -> str:
    """Write one closed run path under `prepared_dir`, mode 0600, through a temporary file made new (never over a link); a link on the way is an OSError."""
    if rel not in path_rule.RECORDING_PATHS:
        raise OSError("not a path of the recording's copy")
    target = os.path.join(prepared_dir, *rel.split("/"))
    folder = os.path.dirname(target)
    walked = prepared_dir
    os.makedirs(prepared_dir, mode=0o700, exist_ok=True)
    for part in os.path.dirname(rel).split("/"):      # one level at a time: a link on the way is refused before anything is made below it
        walked = os.path.join(walked, part)
        if os.path.islink(walked) or (os.path.lexists(walked) and not os.path.isdir(walked)):
            raise OSError("a link is on the way")
        if not os.path.lexists(walked):
            os.mkdir(walked, 0o700)
    temporary = target + ".new"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return target


def unbind(dest: str) -> bool:
    """Remove the recording's words from a finished run: the WHOLE `cwd` of the run folder `dest` and of each earlier attempt's folder (`failed-<n>`, `early-end-<n>`, `paused-<n>`, `before-resume-<n>`), `.git`
    included, because the lab gives every attempt its own git repository and the files are in its objects (`git show HEAD:.workbench-local/video/recording/transcript.json` would print them), and a
    model in the run may have copied them elsewhere in `cwd`. `outputs/`, the prompt and the marker stay. The CALLER READS THE RUN'S ANSWER BEFORE calling it: nothing of `cwd` is there afterwards.
    Never follows a link; safe to call twice and on a folder that has none or does not exist. True when nothing of it is left; False when something could not be removed (a folder that cannot be opened,
    for one), and then the upkeep's net tries again after a day (`upkeep.RECORDING_COPY_DAYS`). What stays is `outputs/stream.jsonl`, the log of what the model read, for `run_retention_days`."""
    return upkeep.remove_recording_copies(dest)[1]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
