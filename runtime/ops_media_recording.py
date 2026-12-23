#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The shared recording binding (package VQ-P8b, decision VD17 as amended by VQ-P8): the one function a step uses to hand a recording's derived files to a contained run.

`bind(ctx, rid, prepared_dir)` answers [(source, rel)], the pairs `ops_contained.execute(..., recording=...)` takes, and writes into `prepared_dir`, mode 0600, at the two closed run paths
(`path_rule.RECORDING_PATHS`) and nowhere else:

  - `.workbench-local/video/recording/transcript.json`, the edited transcript (`transcript.edited.json`) when the recording has one, else `transcript.json`: the words with their times;
  - `.workbench-local/video/recording/prosody.json`, the intonation: closed words and numbers computed by code (VQ-P8a's verb, written by VQ-P8e's `prosody` step); when the transcript handed over is the edited one, its rows are rebuilt for the edited words (`captions.prosody_current`), so that an index means the same word in both files.

Its first statement is `ops_media_consent.require(ctx, ["transcript", "intonation"])`: a missing word raises `media_consent_missing` before anything is read or written. Both files are read
through `media.read_work` (the store's closed names, opened without following a link, one link, at most `media.JSON_LIMIT` bytes) before the first byte is written, so a missing or unreadable
file leaves nothing in `prepared_dir`. The names are a closed tuple: never the recording, a still, a render or any other file of the recording's folder, so no sound and no picture is
reachable from here (D2, VD3).

The caller owns `prepared_dir` and the run's folder `dest`: it reads the run's answer, then removes `prepared_dir` and calls `unbind(dest)` in a `finally` (the pattern of `ops_media_scan_explain.py`);
`unbind` removes the whole `cwd` of the run (its git objects hold the files too). `ops_contained.execute(..., recording=pairs)` marks the run folder, so that the upkeep removes what a crash left after a
day (`upkeep.RECORDING_COPY_DAYS`), and checks after the copy-in that the run got the bytes that were scanned. Only `outputs/stream.jsonl` stays, for `run_retention_days`.

`prepared_dir` must be `<data_dir>/prepared/contained-<n>` (its real path), the one place the upkeep's crash net covers: any other is refused with `recording_not_written` before anything is read or written.

Errors are `core.OpsError` (code 1) whose message starts with a closed code: `recording_transcript_missing`, `recording_prosody_missing`, `recording_unreadable` (also for an intonation that cannot be matched to the edited words), `recording_not_written`.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import captions  # noqa: E402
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


def _read_named(data_dir: str, rid: str, names, missing: str) -> tuple:
    """(name, bytes) of the first of `names` the recording has; `missing` is the closed code when none is there."""
    for name in names:
        try:
            return name, media.read_work(data_dir, rid, name)
        except media.MediaError as e:
            if e.code == "not_found":
                continue
            raise _fail("recording_unreadable", f"the recording's {name} cannot be read ({e.code})") from None
    raise _fail(missing, "the recording has no such file yet")


def _read(data_dir: str, rid: str, names, missing: str) -> bytes:
    """The bytes of the first of `names` the recording has; `missing` is the closed code when none is there."""
    return _read_named(data_dir, rid, names, missing)[1]


def texts(ctx: dict, rid: str) -> list:
    """[(run path, bytes)] of the transcript and the intonation a run is handed, after the consent: what `bind` writes. A caller that binds what a person was shown reads them once
    and hands them to `bind` (runtime/ops_media_direct.py)."""
    ops_media_consent.require(ctx, ["transcript", "intonation"])
    data_dir = ctx["cfg"]["data_dir"]
    which, transcript = _read_named(data_dir, rid, TRANSCRIPT_NAMES, "recording_transcript_missing")
    prosody = _read(data_dir, rid, (PROSODY_NAME,), "recording_prosody_missing")
    if which == TRANSCRIPT_NAMES[0]:      # the edited words are numbered again: so are the rows of their intonation
        prosody = _prosody_for(transcript, prosody)
    return [(RUN_TRANSCRIPT, transcript), (RUN_PROSODY, prosody)]


def bind(ctx: dict, rid: str, prepared_dir: str, given: list = None) -> list:
    """Hand the recording's transcript and intonation to a run: [(source, rel)] for the two files written under `prepared_dir`; see the module's docstring. `given`, what `texts` answered,
    is written as it is; with none the files are read here."""
    ops_media_consent.require(ctx, ["transcript", "intonation"])
    data_dir = ctx["cfg"]["data_dir"]
    real = os.path.realpath(prepared_dir)
    if os.path.dirname(real) != os.path.realpath(os.path.join(data_dir, "prepared")) or not os.path.basename(real).startswith(upkeep.PREPARED_PREFIX):
        # the upkeep's net covers `<data_dir>/prepared/contained-*` and nothing else, so the words are written nowhere else
        raise _fail("recording_not_written", "the prepared folder is not <data_dir>/prepared/contained-<n>")
    read = texts(ctx, rid) if given is None else given
    pairs = []
    try:
        for rel, data in read:
            pairs.append((_write(prepared_dir, rel, data), rel))
    except OSError:
        unbind(prepared_dir)
        raise _fail("recording_not_written", "the copy for the run cannot be written") from None
    return pairs


def _prosody_for(transcript: bytes, prosody: bytes) -> bytes:
    """The intonation file for the EDITED transcript. `prosody.json` has one row for each word of the RAW transcript, keyed by its raw index; the edited words are numbered again (a merge, a split and a
    delete move them), so the rows are rebuilt for them (`captions.prosody_current`: a merged word takes its loudest origin word's row, the parts of a split word share one, the pauses are computed
    again from the edited times) and the run reads the same index in both files. With no edited transcript `bind` hands the file over as it is and never calls this."""
    try:
        rebuilt = captions.prosody_current(json.loads(prosody.decode("utf-8")), captions.check_edited(json.loads(transcript.decode("utf-8"))))
    except (captions.CaptionError, ValueError, UnicodeDecodeError, RecursionError):
        raise _fail("recording_unreadable", "the recording's intonation cannot be matched to its edited words") from None
    return (json.dumps(rebuilt, ensure_ascii=False, indent=1, sort_keys=False) + "\n").encode("utf-8")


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
