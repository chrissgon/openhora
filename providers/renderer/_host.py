#!/usr/bin/env python3
"""The host side of the engine: one job in a container (stage the inputs, run, collect the result as untrusted), the flags of the
limits, and the verbs that need no browser: analyse, base, align, check, cover, still and verify.

Not a provider (a file whose name starts with an underscore is not an implementation); `ffmpeg.py` imports it and keeps only the verbs
that draw (render, storyboard, pin-blocks, block-params), `build`, `pin-browser`, `reap` and `--check`. A second engine imports `add_common_parsers`
and `COMMON_HANDLERS` and gets the same verbs, run the same way, in a container of its own image. This file is not in the image
(`_docker.HOST_ONLY`). The verbs are the ones the branch had, moved without a change; `verify` is new as a host verb. Standard library
only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time
import uuid

import _assets
import _blocks
import _docker as D
import _edl
import _lut_grade
import _media
import _output
import _scan
from _browser import NotConfigured
from _text import Refusal
from _vocab import SLOT_ID, load_data, load_vocabulary, read_json

MAX_RECORDING_BYTES = 1 << 30
MAX_SMALL_FILE = 5 * 1024 * 1024
COVER_MAX_BYTES = 16 * 1024 * 1024
PREVIEW_FILE = "preview-%s.mp4"           # the stored preview, named by the first 12 hex characters of its own sha256
STILL_MAX_BYTES = 8 * 1024 * 1024        # the largest still the host keeps (the service refuses to serve more): a 1080x1920 photograph is a few MiB
CRASH_CODES = {125: "docker_run_failed", 126: "docker_run_failed", 127: "docker_run_failed", 137: "container_killed", 143: "container_killed"}
ASSET_SHEET_MAX_TILES = 36              # the most pictures one `asset-sheet` call takes (the same figure as `_asset_sheet.MAX_TILES`, which the image holds)
ASSET_SHEET_COLUMNS = 6                 # a tile's column is 1 to this
ASSET_SHEET_MAX_BYTES = 32 * 1024 * 1024         # the largest contact sheet the host keeps
ASSET_FILE = re.compile(r"asset-([0-9a-f]{12})\.(png|mp4)")
AUDIO_FILE = re.compile(r"audio-([0-9a-f]{12})\.wav")      # a normalised library file (`_audio.AUDIO_FILE`, which the image holds)
AUDIO_ITEM = re.compile(r"[a-z0-9-]{1,32}")                   # a library id, as the edit list's `audio` section names it
SCAN_MAX_ASSETS = 6                      # the most pictures and clips one `scan` call takes (= `_scan.MAX_ASSETS`, which the image holds, and runtime/media_stock.py MAX_FULL)
SCAN_TIMEOUT = 600                       # the scan container's deadline (validity: the inner budget is 480 s); a scan that times out fails alone, never a normalisation
SCAN_LANG = "eng+por+spa"                # the languages Tesseract reads: English, Portuguese and Spanish (the maintainer's answer P9-2, 2026-11-26); their data is in the image
SCAN_FRAMES_MAX = int(_media.CLIP_MAX_SECONDS * _media.CLIP_FPS_MAX) + 1       # a clip of 10 s at 60 fps, plus one
RENDER_FILE = re.compile(r"render-([0-9a-f]{12})\.mp4")      # a stored render, named by the first 12 hex characters of its sha256 (finish_render)



class Usage(Exception):
    pass


def refuse_reference(path, what: str) -> None:
    """A file or folder of a reference store (a path under the marker `.openhora-reference`) is looked at and measured, never used:
    no job reads it, stages it or mounts it (contracts/runtime.md, limit L73). Raises Refusal("reference_refused") before anything is read."""
    if D.box.in_reference(str(path)):
        raise Refusal("reference_refused", what)


def emit(obj) -> None:
    json.dump(obj, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")


# ---------------------------------------------------------------- one job: stage, run, collect

class Job:
    """A private folder `.job-<id>` under the work folder: `in/` is mounted read-only at /job, `out/` read-write at /out. The
    inputs are copied in through safe reads with size caps; nothing of the person's folders is mounted but the recording."""

    def __init__(self, args, timeout: float, verb: str):
        self.args, self.timeout, self.verb = args, timeout, verb
        self.recording = None
        self.staged = {}
        self.extra_mounts = []
        self.max_entries = D.MAX_OUT_ENTRIES

    def __enter__(self):
        D.require_docker()
        self.image = D.check_image()
        self.facts = D.daemon_facts()
        try:
            D.reap_containers()
            D.reap_folders()
        except Refusal:
            pass
        self.root = os.path.join(D.work_root(), "%s%s" % (D.JOB_PREFIX, uuid.uuid4().hex[:12]))
        os.mkdir(self.root, 0o700)
        self.in_dir, self.out_dir = os.path.join(self.root, "in"), os.path.join(self.root, "out")
        os.mkdir(self.in_dir, 0o700)
        os.mkdir(self.out_dir, 0o700)
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self.root, ignore_errors=True)

    def stage(self, name: str, path: str, limit: int = MAX_SMALL_FILE) -> str:
        """Copy a file into the job's read-only folder; returns its path inside the container."""
        refuse_reference(path, os.path.basename(name)[:40])
        if name in self.staged or not re.fullmatch(r"[A-Za-z0-9_.\-/]{1,80}", name) or ".." in name:
            raise Refusal("bad_staged_name", name[:40])
        data = _assets.read_regular(path, limit, "input_unreadable", os.path.basename(name)[:40])
        target = os.path.join(self.in_dir, name)
        os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        self.staged[name] = target
        return "%s/%s" % (D.MOUNT_JOB, name)

    def mount_recording(self, path: str) -> str:
        """The recording is mounted read-only where it is: a real file (not a link), under the size cap."""
        refuse_reference(path, "recording")
        try:
            found = os.lstat(path)
        except OSError:
            raise Refusal("input_unreadable", "recording") from None
        if not stat.S_ISREG(found.st_mode) or found.st_size > MAX_RECORDING_BYTES:
            raise Refusal("input_unreadable", "recording")
        self.recording = os.path.abspath(path)
        D.mount_path(self.recording, "recording")
        return D.MOUNT_RECORDING

    def add_mount(self, host: str, inside: str, mode: str) -> str:
        """An extra mount for the container: `host` is an existing folder that is not a link, `mode` is "ro" or "rw". Returns the
        path inside. A path under a fixed mount point is refused when the command is built."""
        refuse_reference(host, inside)
        if mode not in ("ro", "rw") or not os.path.isdir(host) or os.path.islink(host):
            raise Refusal("bad_mount", inside)
        self.extra_mounts.append((host, inside, mode))
        return inside

    def limits(self):
        a = self.args
        cpus = max(1, min(a.cpus, self.facts["cpus"]))
        memory = max(D.MIN_MEMORY_MB, min(D.MAX_MEMORY_MB, a.memory_mb))
        scratch = max(64, min(D.MAX_SCRATCH_MB, a.scratch_mb))
        if scratch > memory - D.MEMORY_MARGIN_MB:       # a memory-backed scratch counts against the memory limit: refuse, never an OOM kill
            raise Refusal("scratch_exceeds_memory", "scratch-mb")
        timeout = max(30, min(D.MAX_TIMEOUT, a.timeout if a.timeout else self.timeout))
        return cpus, memory, scratch, int(timeout)

    def argv(self, inner_args: list):
        cpus, memory, scratch, timeout = self.limits()
        name = "openhora-renderer-%s" % uuid.uuid4().hex[:12]
        deadline = int(time.time()) + timeout + D.STOP_GRACE
        return name, timeout, D.container_argv(name, self.image["id"], ["--result", D.MOUNT_OUT + "/result.json"] + inner_args,
                                              job_dir=self.in_dir, out_dir=self.out_dir, recording=self.recording, memory_mb=memory,
                                              cpus=cpus, scratch_mb=scratch, deadline=deadline,
                                              extra_mounts=self.extra_mounts, cpuset=getattr(self.args, "cpuset", None))

    def run(self, inner_args: list, schema: str) -> dict:
        """Run the container and return the verb's result object, rebuilt from the closed schema `schema` (what the container wrote to
        /out/result.json, validated: only understood fields survive). A refusal inside becomes the same Refusal here; a container
        that died without a result is a closed failure. Nothing the container wrote to its stderr is printed."""
        if shutil.disk_usage(self.root).free < D.MAX_OUT_BYTES + 64 * 1024 * 1024:
            raise Refusal("no_space", "output")
        name, timeout, argv = self.argv(inner_args)
        rc, _stderr = D.run_container(argv, name, timeout + D.STOP_GRACE)
        D.check_out_folder(self.out_dir, self.max_entries)
        try:
            raw = D.read_regular(os.path.join(self.out_dir, "result.json"), D.MAX_RESULT_BYTES, "result.json")
            result = json.loads(raw.decode("utf-8"))
            assert isinstance(result, dict)
        except (Refusal, ValueError, AssertionError, UnicodeDecodeError, RecursionError):
            raise Refusal(CRASH_CODES.get(rc, "container_failed"), "container") from None
        if rc == 0 and result.get("ok", True) is not False:
            return D.sanitise(result, D.RESULT_SCHEMAS[schema], schema)
        code, field = str(result.get("code", "")), str(result.get("field", ""))
        err_cls = NotConfigured if rc == 3 else Refusal
        err = err_cls(code if D.CODE.fullmatch(code) else "container_failed", field if D.FIELD.fullmatch(field) else "")
        try:
            err.problems = D.sanitise(result.get("problems") or [], D.PROBLEMS, "problems")
        except Refusal:
            err.problems = []
        try:
            err.reason = D.sanitise(result.get("reason") or "", D.S, "reason")
        except Refusal:
            err.reason = ""
        raise err

    def collect(self, name: str, dest: str, *, max_bytes: int, mode: int = 0o600, expect_sha256=None, exclusive=False) -> str:
        return D.copy_out(os.path.join(self.out_dir, name), dest, max_bytes=max_bytes, mode=mode, expect_sha256=expect_sha256, exclusive=exclusive)


HEX64, HEX12 = re.compile(r"[0-9a-f]{64}"), re.compile(r"[0-9a-f]{12}")


def check_stage_digests(result: dict, *, out_frames: int, has_audio: bool) -> None:
    """The evidence a render or a draft must carry (VQ-P11-fix), read as untrusted: `stage_sha256` with the frames of exactly the layers the
    container named, windows of the size `_frames.digest_window` gives for `out_frames` and as many as cover it, and the mix and the audio
    stream exactly when the file has sound. Anything else is `container_result_invalid` `stage_sha256`. It decides nothing about the file."""
    bad = Refusal("container_result_invalid", "stage_sha256")
    st = result.get("stage_sha256")
    if not isinstance(st, dict) or not isinstance(out_frames, int) or out_frames <= 0:
        raise bad
    frames = st.get("frames")
    window = max(1, -(-out_frames // 64))      # `_frames.digest_window`, written out: the host never imports the drawing engine (a test keeps the two equal)
    layers = set(result.get("layers") or [])
    if not isinstance(frames, dict) or frames.get("window") != window or not layers <= {"beat", "caption"}:
        raise bad
    if set(frames) != {"window"} | layers | {t + "_windows" for t in layers}:
        raise bad
    for t in layers:
        wins = frames[t + "_windows"]
        if not isinstance(frames[t], str) or not HEX64.fullmatch(frames[t]) or not isinstance(wins, list) or len(wins) not in (0, -(-out_frames // window)) \
                or not all(isinstance(w, str) and HEX12.fullmatch(w) for w in wins):
            raise bad
    if not isinstance(st.get("video"), str) or not HEX64.fullmatch(st["video"]):
        raise bad
    sound = {k for k in ("mix", "audio") if k in st}
    if sound != ({"mix", "audio"} if has_audio else set()) or not all(isinstance(st[k], str) and HEX64.fullmatch(st[k]) for k in sound):
        raise bad
    if set(st) - {"frames", "video", "mix", "audio"}:
        raise bad


def finish_render(args, job, result: dict, *, out_dir: str, byte_cap: int, out_seconds: float, out_frames: int) -> dict:
    """The tail every engine's render shares: take the candidate the drawing container named by its sha256, check it in a fresh
    container against the platform's spec and the expected length, copy it out under its final name (never over another file) and
    add `path`, `bytes`, `output`, `replayed`, `verified` and `image` to the result."""
    digest = result.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise Refusal("container_result_invalid", "render")
    name = _output.check_video_name(_output.video_name("render", digest), "render")      # a render's name is a `render-` one, never a draft's (VQ-P11)
    # The candidate leaves the container that made it only into a private file, hashed on the way, and is checked in a
    # fresh container before it is given its name: a render that fails its own platform's spec is never stored.
    candidate = os.path.join(job.root, "candidate.mp4")
    job.collect(name, candidate, max_bytes=byte_cap, mode=0o400, expect_sha256=digest)
    with Job(args, 300, "verify") as checker:
        verdict = checker.run(["verify", "--in", checker.mount_recording(candidate), "--platform-file", checker.stage("platform.json", args.platform_file),
                               "--sha256", digest, "--expect-seconds", "%.3f" % out_seconds], "verify")
    check_stage_digests(result, out_frames=out_frames, has_audio=bool(verdict["output"].get("audio_codec")))
    final = os.path.join(out_dir, name)
    _output.check_video_name(final, "render")
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    outcome = D.copy_out(candidate, final, max_bytes=byte_cap, mode=0o400, expect_sha256=digest, exclusive=True)
    result.update(path=final, bytes=verdict["output"]["bytes"], output=verdict["output"], replayed=(outcome == "replayed"), verified=True,
                  image={"id": job.image["id"], "tag": job.image["tag"]})
    return result


def finish_draft(args, job, result: dict, *, out_dir: str, byte_cap: int, out_frames: int, fps, has_audio: bool) -> dict:
    """The tail of the draft verb (VQ-P11), the render's own shape with the draft profile in place of a platform's spec: take the candidate the drawing container named by its
    sha256, check it in a fresh container (`draft-verify`, one ffprobe run: the profile's size, the render's frame rate and frame count, H.264 high yuv420p, bt709, AAC 48 kHz
    stereo exactly when the recording has sound), read both answers as untrusted (the draft's own account must be the profile and the edit list, the checker's the file's),
    copy it out as `draft-<sha12>.mp4`, 0400, never over another file, and add `path`, `file`, `bytes`, `output`, `replayed`, `verified` and `image`. A draft never has a render's name."""
    bad = Refusal("container_result_invalid", "draft")
    spec = _media.draft_settings(load_data())
    digest = result.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest) or result.get("profile") != "draft" or result.get("out_frames") != out_frames:
        raise bad
    name = _output.check_video_name(_output.video_name("draft", digest), "draft")
    candidate = os.path.join(job.root, "candidate.mp4")
    job.collect(name, candidate, max_bytes=byte_cap, mode=0o400, expect_sha256=digest)
    with Job(args, 300, "verify") as checker:
        verdict = checker.run(["draft-verify", "--in", checker.mount_recording(candidate), "--sha256", digest, "--expect-frames", str(out_frames), "--expect-fps", "%s" % fps,
                               "--audio", "yes" if has_audio else "no"], "draft-verify")
    facts = verdict.get("output") or {}
    for seen in (result.get("output") or {}, facts):      # the draft's own account and the checker's: every fact against the profile and the edit list, whoever says it
        if _media.draft_failures(seen, spec, frames=out_frames, fps=fps, has_audio=has_audio):
            raise bad
    check_stage_digests(result, out_frames=out_frames, has_audio=has_audio)
    if verdict.get("sha256") != digest or facts.get("bytes") != os.path.getsize(candidate) or result.get("bytes") != facts.get("bytes"):
        raise bad
    final = os.path.join(out_dir, name)
    _output.check_video_name(final, "draft")
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    outcome = D.copy_out(candidate, final, max_bytes=byte_cap, mode=0o400, expect_sha256=digest, exclusive=True)
    result.update(path=final, file=name, bytes=facts["bytes"], output=facts, replayed=(outcome == "replayed"), verified=True, image={"id": job.image["id"], "tag": job.image["tag"]})
    return result


def add_limits(sp):
    sp.add_argument("--memory-mb", type=int, default=D.DEFAULT_MEMORY_MB)
    sp.add_argument("--cpus", type=int, default=D.DEFAULT_CPUS)
    sp.add_argument("--scratch-mb", type=int, default=D.DEFAULT_SCRATCH_MB)
    sp.add_argument("--timeout", type=int, help="seconds before the container is removed")


def opt(flag, value):
    return [] if value is None else [flag, str(value)]


def pairs(items, field: str) -> dict:
    """{key: value} of `KEY=VALUE` items, each key once (the same reading as `ffmpeg.py`'s)."""
    out = {}
    for item in items or []:
        key, sep, value = item.partition("=")
        if not sep or not key or not value or key in out:
            raise Usage("%s takes KEY=VALUE, once per key" % field)
        out[key] = value
    return out


def slot_key(key: str) -> str:
    """A beat number is read as the slot id `beat<N>` the alignment gives it."""
    return "beat%s" % key if key.isdigit() else key


def dropped_asset_slots(args, data: dict, slots) -> list:
    """The slots of `slots` (the handed-over pictures) that only a beat the timeline dropped uses, sorted (V9b-5, V9b-3d): the host neither reads nor stages their
    files, and the render's answer lists them as `assets_dropped`. It resolves the timeline from the same documents the render reads; a document it cannot read
    or resolve gives none (the render then reads and checks them itself and refuses with its own reason, as before)."""
    if not slots:
        return []
    try:
        limit = data["limits"]["json_max_bytes"]
        edl, beats, vocab = read_json(args.edl, limit), read_json(args.beats, limit), load_vocabulary(args.vocabulary)
        timeline = _edl.resolve_timeline(edl, beats, vocab, data)
        return sorted(_edl.classify_slots(beats, timeline, vocab, slots)[1])
    except (Refusal, KeyError, ValueError, TypeError, IndexError, AttributeError):
        return []


# ---------------------------------------------------------------- the common verbs

def require_render_file(path, field: str) -> None:
    """A verb that reads a stored render (`verify`, `preview`, `cover`) takes a file named `render-<sha12>.mp4`, by the name it is given and by the name it resolves to: a draft
    never passes for a render (`bad_render`, field `kind`). The container checks the frame size as well, which holds when a draft is renamed."""
    for name in (os.path.basename(str(path)), os.path.basename(os.path.realpath(str(path)))):
        if RENDER_FILE.fullmatch(name) is None:
            raise Refusal("bad_render", "kind")


def verb_analyse(args) -> dict:
    _output.refuse_draft_input(args.input, "in")      # a recording is never a draft
    with Job(args, 900, "analyse") as job:
        rec = job.mount_recording(args.input)
        result = job.run(["analyse", "--in", rec, "--out", D.MOUNT_OUT + "/analysis.json", "--noise-db", str(args.noise_db),
                          "--min-silence", str(args.min_silence)], "analyse")
        if args.out:
            job.collect("analysis.json", args.out, max_bytes=D.MAX_RESULT_BYTES)
            return dict(result, out=os.path.abspath(args.out))
        try:
            doc = json.loads(D.read_regular(os.path.join(job.out_dir, "analysis.json"), D.MAX_RESULT_BYTES, "analysis.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise Refusal("container_result_invalid", "analysis.json") from None
        return dict(D.sanitise(doc, D.RESULT_SCHEMAS["analysis_doc"], "analysis"), ok=True)


def verb_base(args) -> dict:
    with Job(args, 120, "base") as job:
        inner = ["base", "--transcript", job.stage("transcript.json", args.transcript), "--analysis", job.stage("analysis.json", args.analysis),
                 "--out", D.MOUNT_OUT + "/edl.json", "--caption-position", args.caption_position]
        inner += opt("--push-in", args.push_in) + opt("--zoom-anchor-y", args.zoom_anchor_y)
        inner += opt("--fps", args.fps) + opt("--gap", args.gap) + opt("--pad-head", args.pad_head) + opt("--pad-tail", args.pad_tail) + opt("--face-box", args.face_box)
        inner += opt("--long-cut", args.long_cut) + opt("--wordless-max", args.wordless_max)
        inner += opt("--zoom", args.zoom) + opt("--zoom-factor", args.zoom_factor) + opt("--caption-block", args.caption_block)
        inner += ["--retakes", args.retakes]
        for flag, values in (("--confirm", args.confirm), ("--keep", args.keep), ("--color", args.color), ("--font", args.font)):
            for v in values or []:
                inner += [flag, v]
        result = job.run(inner, "base")
        job.collect("edl.json", args.out, max_bytes=D.MAX_RESULT_BYTES)
        return dict(result, out=os.path.abspath(args.out))


def verb_align(args) -> dict:
    with Job(args, 120, "align") as job:
        inner = ["align", "--post", job.stage("post.md", args.post, 2 * 1024 * 1024), "--transcript", job.stage("transcript.json", args.transcript),
                 "--checker", job.stage("check_script.py", args.checker, 1024 * 1024), "--vocabulary", job.stage("vocabulary.json", args.vocabulary),
                 "--out", D.MOUNT_OUT + "/beats.json", "--threshold", str(args.threshold)]
        if args.edl:
            inner += ["--edl", job.stage("edl.json", args.edl)]
        for flag, values in (("--empty-slot", args.empty_slot), ("--anchor", args.anchor)):
            for v in values or []:
                inner += [flag, v]
        result = job.run(inner, "align")
        job.collect("beats.json", args.out, max_bytes=D.MAX_RESULT_BYTES)
        return dict(result, out=os.path.abspath(args.out))


def verb_check_documents(args) -> dict:
    with Job(args, 120, "check") as job:
        inner = ["check", "--edl", job.stage("edl.json", args.edl), "--beats", job.stage("beats.json", args.beats),
                 "--vocabulary", job.stage("vocabulary.json", args.vocabulary)]
        if args.platform_file:
            inner += ["--platform-file", job.stage("platform.json", args.platform_file)]
        return job.run(inner, "check")


def verb_cover(args) -> dict:
    require_render_file(args.input, "in")
    with Job(args, 120, "cover") as job:
        result = job.run(["cover", "--in", job.mount_recording(args.input), "--offset-ms", str(args.offset_ms), "--out", D.MOUNT_OUT + "/cover.png"], "cover")
        job.collect("cover.png", args.out, max_bytes=COVER_MAX_BYTES)
        return dict(result, path=os.path.abspath(args.out))


def verb_still(args) -> dict:
    """A frame of the recording, framed as the render frames it. The container writes `still.png`; the host hashes it on the way out,
    checks the PNG header and the frame size itself, and stores it as `still-<sha12>.png`, 0400, never rewritten."""
    if args.at_ms < 0:
        raise Usage("--at-ms is a number of milliseconds, zero or more")
    out_dir = os.path.abspath(args.out)
    look = getattr(args, "look", None)
    if look is not None and not _lut_grade.NAME.fullmatch(look):
        raise Usage("--look is the id of a look: lowercase letters, digits and hyphens")
    with Job(args, 120, "still") as job:
        result = job.run(["still", "--in", job.mount_recording(args.input), "--at-ms", str(args.at_ms), "--out", D.MOUNT_OUT + "/still.png"] + (["--look", look] if look else []), "still")
        if result.get("look") != look:
            raise Refusal("container_result_invalid", "still")      # the look the container drew is the one asked for, or none
        digest = result.get("sha256", "")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise Refusal("container_result_invalid", "still")
        candidate = os.path.join(job.root, "candidate.png")
        job.collect("still.png", candidate, max_bytes=STILL_MAX_BYTES, mode=0o400, expect_sha256=digest)
        frame = load_data()["frame"]
        if result.get("at_ms") != args.at_ms or result.get("bytes") != os.path.getsize(candidate):
            raise Refusal("container_result_invalid", "still")          # the container's own account must be the request and the file
        if _output.png_size(candidate) != (frame["width"], frame["height"]) or (result.get("width"), result.get("height")) != (frame["width"], frame["height"]):
            raise Refusal("container_result_invalid", "still")
        final = os.path.join(out_dir, "still-%s.png" % digest[:12])
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        outcome = D.copy_out(candidate, final, max_bytes=STILL_MAX_BYTES, mode=0o400, expect_sha256=digest, exclusive=True)
        return dict(result, path=final, name=os.path.basename(final), replayed=(outcome == "replayed"),
                    image={"id": job.image["id"], "tag": job.image["tag"]})


def verb_grade_picture(args) -> dict:
    """One approved picture of a media set graded by a look (VQ-P10b): `--in` is a normalised `asset-<sha12>.png` or the `.mp4` clip (its first frame is graded), `--look` a look of the
    presets, `--sha256` the hash of the bytes the person approved. The input is read once, into the job's read-only folder (a link, a folder, a file that is missing or larger than
    `asset_max_bytes` is `input_unreadable`; a reference store's file is refused); the hash of that staged copy must be `--sha256` (`asset_hash`: the renderer checks that the bytes equal
    the hash it is given, never that anyone approved them: the runtime's). The container (no recording) runs the render's own picture pass (`_output.make_graded_picture`; a picture longer
    than the frame is first scaled to it). The host reads the answer as untrusted, as `still` and the render's picture pass do: the look is the one asked, the hash is 64 hex digits and the
    file's own, it is a PNG that is not animated, its size is the answer's, within `asset_max_side` and the size the input fits to (for a PNG), and it is at most the `still` cap; then it is
    stored as `still-<sha12>.png`, 0400, never rewritten (the same bytes are a replay).

    Time: each inner pass is bound by its own limit (30 s to take a clip's frame, 20 s to fit, 30 s to grade, `_output`), and the job's 120 s bounds the whole.

    The input checks run inside the job, after the stage: the stage is the one read of the source (it needs the job's folder), and the hash and the kind are decided on that copy, so doing them before the job would read the source twice."""
    look = args.look
    if not isinstance(look, str) or not _lut_grade.NAME.fullmatch(look):
        raise Usage("--look is the id of a look: lowercase letters, digits and hyphens")
    if not isinstance(args.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        raise Usage("--sha256 takes 64 lowercase hex digits: the hash of the approved bytes")
    refuse_reference(args.input, "input")
    data = load_data()
    cfg = data.get("lut_grades") or {}
    if look not in cfg.get("looks", {}):
        raise Refusal("bad_lut_grade", "look")
    cap, side, pixels = data["limits"]["asset_max_bytes"], data["limits"]["asset_max_side"], data["limits"]["asset_max_pixels"]
    picture_max = min(cfg["picture"]["bytes_max"], STILL_MAX_BYTES)
    bad = Refusal("container_result_invalid", "grade-picture")
    out_dir = os.path.abspath(args.out)
    with Job(args, 120, "grade_picture") as job:
        job.max_entries = 2
        staged = job.stage("picture/input", args.input, cap)
        mine = job.staged["picture/input"]      # the one copy of the input: everything below reads it, never the source again
        held = _assets.read_regular(mine, cap, "input_unreadable", "input")
        if hashlib.sha256(held).hexdigest() != args.sha256:
            raise Refusal("asset_hash", "input")
        head = held[:64]
        clip = _media.clip_container(head) == "mov"
        if not clip and head[:8] != b"\x89PNG\r\n\x1a\n":
            raise Refusal("bad_asset", "input")      # the host tells the input's kind itself: a PNG or an MP4
        expected = None
        if not clip:
            facts = _assets.image_facts(held)
            if facts is None:
                raise Refusal("bad_asset", "input")      # an animated PNG
            if not (1 <= facts[1] <= side and 1 <= facts[2] <= side) or facts[1] * facts[2] > pixels:
                raise Refusal("asset_dimensions", "input")
            expected = _output.fit_size(facts[1], facts[2])
        result = job.run(["grade-picture", "--in", staged, "--look", look, "--out", D.MOUNT_OUT + "/graded.png"], "grade_picture")
        digest, width, height = result.get("sha256"), result.get("width"), result.get("height")
        if result.get("look") != look or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise bad      # the look the container drew is the one asked for
        for number in (width, height, result.get("bytes")):
            if not isinstance(number, int) or isinstance(number, bool):
                raise bad      # an answer with a key missing or of another type is refused in closed form
        if not (1 <= width <= side and 1 <= height <= side) or (expected is not None and (width, height) != expected) or _output.fit_size(width, height) != (width, height):
            raise bad      # a PNG is graded at its fitted size; a clip's frame (whose size only the container knows) must be within the frame's long side too
        candidate = os.path.join(job.root, "candidate.png")
        job.collect("graded.png", candidate, max_bytes=picture_max, mode=0o400, expect_sha256=digest)
        if result["bytes"] != os.path.getsize(candidate) or _output.png_size(candidate) != (width, height):
            raise bad      # the container's own account must be the file
        if _assets.image_facts(_assets.read_regular(candidate, picture_max, "container_result_invalid", "grade-picture")) != ("png", width, height):
            raise bad      # a PNG that is not animated
        final = os.path.join(out_dir, "still-%s.png" % digest[:12])
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        outcome = D.copy_out(candidate, final, max_bytes=picture_max, mode=0o400, expect_sha256=digest, exclusive=True)
        return dict(result, path=final, name=os.path.basename(final), replayed=(outcome == "replayed"),
                    image={"id": job.image["id"], "tag": job.image["tag"]})


def verb_preview(args) -> dict:
    """A smaller copy of a finished render for a phone (renderer-presets.json `preview`). The render is mounted read-only; the container
    writes `preview.mp4`; the host hashes it on the way out, refuses more than the preset's max_bytes, a result that does not name this
    render or whose size or frame differs from the file and the preset, and a file that does not start with `ftyp` or has its index after
    its data; then stores it as `preview-<sha12>.mp4`, 0400, never rewritten (the same bytes are a replay)."""
    require_render_file(args.input, "in")
    spec = load_data()["preview"]
    digest = args.sha256 or _media.sha256_file(args.input)
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise Usage("--sha256 takes 64 lowercase hex digits")
    cap = int(spec["max_bytes"])
    out_dir = os.path.abspath(args.out)
    with Job(args, int(spec["time_limit_seconds"]), "preview") as job:
        result = job.run(["preview", "--in", job.mount_recording(args.input), "--sha256", digest, "--out", D.MOUNT_OUT + "/preview.mp4"], "preview")
        made = result.get("sha256", "")
        if not re.fullmatch(r"[0-9a-f]{64}", made) or result.get("from_sha256") != digest:
            raise Refusal("container_result_invalid", "preview")
        candidate = os.path.join(job.root, "candidate.mp4")
        job.collect("preview.mp4", candidate, max_bytes=cap, mode=0o400, expect_sha256=made)
        if result.get("bytes") != os.path.getsize(candidate) or (result.get("width"), result.get("height")) != (spec["width"], spec["height"]):
            raise Refusal("container_result_invalid", "preview")      # the container's own account must be the file and the preset
        boxes = _media.top_level_boxes(candidate)
        if not boxes or boxes[0] != "ftyp" or not _media.faststart(candidate):
            raise Refusal("container_result_invalid", "preview")
        final = os.path.join(out_dir, PREVIEW_FILE % made[:12])
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        outcome = D.copy_out(candidate, final, max_bytes=cap, mode=0o400, expect_sha256=made, exclusive=True)
        return dict(result, path=final, name=os.path.basename(final), replayed=(outcome == "replayed"),
                    image={"id": job.image["id"], "tag": job.image["tag"]})


def verb_verify(args) -> dict:
    """Check a finished render, a file that is already stored, in a fresh container: its sha256 (given, or the file's own when not given),
    ffprobe's facts against the platform file's video spec, the colour tags, and the length when an edit list says what it should be. The
    same inner verb the render runs on its own candidate, started the same way, so an output can be verified without rendering it again."""
    require_render_file(args.input, "in")
    expect = []
    if args.edl:
        data = load_data()
        try:
            doc = json.loads(_assets.read_regular(args.edl, data["limits"]["json_max_bytes"], "input_unreadable", "edl").decode("utf-8"))
            expect = ["--expect-seconds", "%.3f" % (doc["out_frames"] / float(doc["fps"]))]
        except (Refusal, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError):
            raise Refusal("edl_unreadable", "edl") from None
    digest = args.sha256 or _media.sha256_file(args.input)
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise Usage("--sha256 takes 64 lowercase hex digits")
    with Job(args, 300, "verify") as job:
        return job.run(["verify", "--in", job.mount_recording(args.input), "--platform-file", job.stage("platform.json", args.platform_file),
                        "--sha256", digest] + expect, "verify")


def verb_asset_sheet(args) -> dict:
    """The pictures and clips a person may pick from, checked and tiled (`_asset_sheet.py`, in the common image), or, once picked, normalised. `--asset ROW:COL=FILE`
    (at most 36, ROW a slot id, COL 1 to 6) is staged like `render`'s `--asset`; the container gets no recording. `--mode preview` checks and tiles small
    pictures and clips and writes `sheet.png`; `--mode full` also writes one `asset-<sha12>.png` per picture (a PNG of the frame's long side, no metadata) or one
    `asset-<sha12>.mp4` per clip (H.264, `--fps` 24 to 60, 30 by default, the first 10 seconds, no audio; V9b-5a). The
    host reads the answer as untrusted: the set of tiles must be the one it asked for, each name the picture's own hash, each file hashed on the way out
    and its header sized as the answer says, before any file gets its final name (never over another file, apart from the sheet)."""
    if args.mode not in ("preview", "full"):
        raise Usage("--mode is preview or full")
    fps = getattr(args, "fps", _media.CLIP_FPS_DEFAULT)
    if not _media.CLIP_FPS_MIN <= fps <= _media.CLIP_FPS_MAX:
        raise Refusal("bad_fps", "fps")
    items = pairs(args.asset, "--asset ROW:COL=FILE")
    if not items:
        raise Usage("asset-sheet takes at least one --asset ROW:COL=FILE")
    if len(items) > ASSET_SHEET_MAX_TILES:
        raise Refusal("too_many_assets", "asset")
    keyed = {}
    for key, path in items.items():
        row, sep, col = key.partition(":")
        if not sep or not SLOT_ID.fullmatch(row) or len(col) != 1 or col not in "123456":
            raise Refusal("bad_slot", key[:32])
        refuse_reference(path, "asset")                                  # a reference store's file is looked at, never used: refused before a container is asked for
        keyed[(row, int(col))] = path
    data = load_data()
    cap, side = data["limits"]["asset_max_bytes"], data["limits"]["asset_max_side"]
    out_dir = os.path.abspath(args.out)
    bad = Refusal("container_result_invalid", "asset-sheet")
    with Job(args, 300, "asset-sheet") as job:
        job.max_entries = len(keyed) + 4
        inner = ["asset-sheet", "--mode", args.mode, "--fps", str(fps), "--out", D.MOUNT_OUT]
        for (row, col), path in sorted(keyed.items()):
            inner += ["--asset", "%s:%d=%s" % (row, col, job.stage("assets/%s.%d" % (row, col), path, cap))]
        result = job.run(inner, "asset-sheet")
        rows = sorted({row for row, _ in keyed})
        got = {(a["row"], a["col"]): a for a in result.get("assets", [])}
        if set(got) != set(keyed) or len(got) != len(result.get("assets", [])) or result.get("rows") != rows or result.get("sheet") != "sheet.png" \
                or not re.fullmatch(r"[0-9a-f]{64}", result.get("sheet_sha256", "")):
            raise bad
        for a in got.values():
            if not re.fullmatch(r"[0-9a-f]{64}", a["sha256"]) or not re.fullmatch(r"[0-9a-f]{64}", a["source_sha256"]) \
                    or not (1 <= a["width"] <= side and 1 <= a["height"] <= side):
                raise bad
            clip_kind = _media.clip_container(_assets.head_bytes(keyed[(a["row"], a["col"])])) is not None       # the host tells the input's kind itself: the container's word is checked
            kind, seconds = a.get("kind"), a.get("seconds")
            if kind != ("clip" if clip_kind else "image") or not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
                raise bad
            if (kind == "image" and seconds != 0) or (kind == "clip" and not 0 < seconds <= _media.CLIP_MAX_SECONDS + _media.CLIP_SECONDS_SLACK):
                raise bad
            if args.mode == "preview":
                if a["file"] is not None:
                    raise bad
            else:
                named = ASSET_FILE.fullmatch(a["file"] or "")
                if named is None or named.group(1) != a["sha256"][:12] or named.group(2) != {"image": "png", "clip": "mp4"}[kind]:
                    raise bad
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        replayed = 0
        if args.mode == "full":
            for name in sorted({a["file"] for a in got.values()}):
                digest = next(a["sha256"] for a in got.values() if a["file"] == name)
                dims = next((a["width"], a["height"]) for a in got.values() if a["file"] == name)
                candidate = os.path.join(job.root, "candidate-" + name)
                job.collect(name, candidate, max_bytes=cap, mode=0o400, expect_sha256=digest)
                if name.endswith(".png"):
                    if _output.png_size(candidate) != dims:
                        raise bad
                elif _media.clip_container(_assets.head_bytes(candidate)) != "mov" or not _media.faststart(candidate):      # a clip: an MP4 with its index first (its size is the hash's)
                    raise bad
                outcome = D.copy_out(candidate, os.path.join(out_dir, name), max_bytes=cap, mode=0o400, expect_sha256=digest, exclusive=True)
                replayed += outcome == "replayed"
        sheet = os.path.join(out_dir, "sheet.png")
        job.collect("sheet.png", sheet, max_bytes=ASSET_SHEET_MAX_BYTES, mode=0o400, expect_sha256=result["sheet_sha256"])
        if _output.png_size(sheet) is None:
            raise bad
        rows_out = [dict(a, path=(os.path.join(out_dir, a["file"]) if a["file"] else None)) for _, a in sorted(got.items())]
        return {"ok": True, "mode": args.mode, "assets": rows_out, "sheet": "sheet.png", "sheet_path": sheet, "sheet_sha256": result["sheet_sha256"],
                "rows": rows, "replayed": replayed, "image": {"id": job.image["id"], "tag": job.image["tag"]}}


def check_normalise_answer(result: dict, source_sha256: str) -> None:
    """The `audio-normalise` answer (already through the closed schema), untrusted, before its file is fetched: the name is `audio-<12 hex>.wav` and the 12 hex are the start of
    the file's sha256, which is 64 hex, and `source_sha256` is the hash the HOST made of the input it staged (the container's word about its input is not taken). Raises
    `container_result_invalid`."""
    bad = Refusal("container_result_invalid", "audio-normalise")
    named = AUDIO_FILE.fullmatch(result.get("file") or "")
    digest = result.get("sha256", "")
    if named is None or not re.fullmatch(r"[0-9a-f]{64}", digest) or named.group(1) != digest[:12] or result.get("source_sha256") != source_sha256:
        raise bad


def check_normalise_file(result: dict, candidate: str) -> None:
    """The file the container wrote, fetched and hashed (`Job.collect`), against its answer: exactly the library's form (`_audio.library_facts`: the one 44-byte header), at most
    `_audio.MAX_SAMPLES` samples, as long and as big as the answer says. Raises `container_result_invalid`."""
    import _audio
    size = os.path.getsize(candidate)
    facts = _audio.library_facts(_assets.head_bytes(candidate, _audio.HEADER_BYTES), size)
    if facts is None or facts["samples"] > _audio.MAX_SAMPLES or abs(facts["seconds"] - result.get("seconds", -1)) > 0.001 or result.get("bytes") != size:
        raise Refusal("container_result_invalid", "audio-normalise")


def verb_audio_normalise(args) -> dict:
    """One audio file made into the library's form (`_audio.py`, in the common image): `--in` is staged (a reference store's file is refused before a container is asked for),
    the container writes `audio-<sha12>.wav`. The host reads the answer as untrusted: the name must be the file's own hash (`check_normalise_answer`), the container's hash of its
    input must be the host's own hash of the staged copy, the file is hashed on the way out, its header must be the library's form and as long as the answer says
    (`check_normalise_file`), and it gets its final name in `--out` only then (mode 0400, never over another file)."""
    import _audio
    refuse_reference(args.input, "audio")
    data = load_data()
    cap, out_dir = data["limits"]["audio_input_max_bytes"], os.path.abspath(args.out)
    with Job(args, 300, "audio-normalise") as job:
        job.max_entries = _audio.MAX_ENTRIES
        staged = job.stage("audio/source", args.input, cap)
        source_sha256 = _media.sha256_file(job.staged["audio/source"])      # the host's own hash of the bytes the container is given
        result = job.run(["audio-normalise", "--in", staged, "--out", D.MOUNT_OUT], "audio-normalise")
        check_normalise_answer(result, source_sha256)
        digest = result["sha256"]
        candidate = os.path.join(job.root, "candidate.wav")
        job.collect(result["file"], candidate, max_bytes=data["limits"]["audio_max_bytes"], mode=0o400, expect_sha256=digest)
        check_normalise_file(result, candidate)
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        final = os.path.join(out_dir, result["file"])
        outcome = D.copy_out(candidate, final, max_bytes=data["limits"]["audio_max_bytes"], mode=0o400, expect_sha256=digest, exclusive=True)
        return {"ok": True, "file": result["file"], "path": final, "sha256": digest, "seconds": result["seconds"], "source_sha256": result["source_sha256"],
                "replayed": outcome == "replayed", "image": {"id": job.image["id"], "tag": job.image["tag"]}}


def check_scan_answer(result: dict, files: dict, kinds: dict) -> list:
    """The assets of a `scan` answer (already through the closed schema) checked again, the answer being untrusted: the set of slots is the one asked, each file is the staged
    name, the kind is the file's own, the counts are consistent, every code, kind, scheme and host is in its closed form. Returns the rows sorted by slot, or raises
    Refusal("container_result_invalid", "scan"). `files` is {slot: staged name}, `kinds` {slot: "image"|"clip"} as the host read them."""
    bad = Refusal("container_result_invalid", "scan")
    try:
        rows = result["assets"]
        if result["lang"] != SCAN_LANG or sorted(a["slot"] for a in rows) != sorted(files):
            raise bad
        for a in rows:
            slot, frames = a["slot"], a["frames"]
            if a["file"] != files[slot] or a["kind"] != kinds[slot]:
                raise bad
            if not (frames == 1 if a["kind"] == "image" else 1 <= frames <= SCAN_FRAMES_MAX):
                raise bad
            if not (0 <= a["frames_qr"] <= frames and (a["partial"] or a["frames_qr"] == frames) and 0 <= a["frames_text"] <= frames and 0 <= a["frames_changed"] <= frames):
                raise bad
            if a["codes"] != sorted(set(a["codes"])) or not set(a["codes"]) <= set(_scan.SCAN_CODES):
                raise bad
            text = a["text"]
            if len(text["lines"]) > _scan.TEXT_LINES_MAX or any(len(x) > _scan.LINE_MAX for x in text["lines"]) or text["chars"] < 0 \
                    or sum(len(x) for x in text["lines"]) > _scan.TEXT_CHARS_MAX:
                raise bad
            for q in a["qr"]:
                kind, host, scheme, said = q["kind"], q["host"], q["scheme"], q["text"]
                shape = {"link": (host is None or _scan.HOST.fullmatch(host)) and scheme is None and said is None,
                         "action": host is None and scheme in _scan.ACTION_SCHEMES and said is None,
                         "text": host is None and scheme is None and said is not None and len(said) <= _scan.QR_TEXT_MAX}.get(kind)
                if not shape or not 0 <= q["first_frame"] < frames or not 1 <= q["frames"] <= frames:
                    raise bad
    except (KeyError, TypeError, AttributeError):
        raise bad from None
    return sorted(rows, key=lambda a: a["slot"])


def check_scan_render_answer(result: dict, declared, digest: str) -> dict:
    """A `scan --render` answer (already through the closed schema `scan_render`) checked again, the answer being untrusted: the render's sha256 and the languages
    are the ones asked, the counts are consistent and inside the render, every code, kind, scheme and host is in its closed form, and no line or code it reports is
    one the declared file says the edit draws on that frame (the host runs the same rule, `_scan.Declared`). Returns the answer, or raises
    Refusal("container_result_invalid", "scan")."""
    bad = Refusal("container_result_invalid", "scan")
    try:
        frames = result["frames"]
        if result["sha256"] != digest or result["lang"] != SCAN_LANG or not 0 <= frames <= declared.frames + 2:
            raise bad
        if not result["partial"] and (abs(frames - declared.frames) > 2 or result["frames_text"] < 1):      # a scan that says it is whole read the whole render
            raise bad
        if not (0 <= result["frames_qr"] <= frames and 0 <= result["frames_text"] <= min(frames, declared.cfg["text_reads_max"]) and 0 <= result["frames_changed"] <= frames
                and result["declared_lines"] >= 0):
            raise bad
        if result["text"]["lines"] and result["frames_text"] < 1:
            raise bad
        if result["codes"] != sorted(set(result["codes"])) or not set(result["codes"]) <= set(_scan.SCAN_CODES) or (result["partial"] != ("scan_partial" in result["codes"])):
            raise bad
        text = result["text"]
        if text["chars"] < 0 or sum(len(x["line"]) for x in text["lines"]) > _scan.TEXT_CHARS_MAX:
            raise bad
        for row in text["lines"]:
            if not row["line"] or len(row["line"]) > _scan.LINE_MAX or not 0 <= row["first_frame"] <= row["last_frame"] < frames or declared.line_declared(row["line"], row["first_frame"]):
                raise bad
        kinds = {q["kind"] for q in result["qr"]}
        for q in result["qr"]:
            kind, host, scheme, said = q["kind"], q["host"], q["scheme"], q["text"]
            shape = {"link": (host is None or _scan.HOST.fullmatch(host)) and scheme is None and said is None,
                     "action": host is None and scheme in _scan.ACTION_SCHEMES and said is None,
                     "text": host is None and scheme is None and said is not None and len(said) <= _scan.QR_TEXT_MAX}.get(kind)
            if not shape or not 0 <= q["first_frame"] <= q["last_frame"] < frames or not 1 <= q["frames"] <= result["frames_qr"] or declared.qr_declared(q, q["first_frame"]):
                raise bad
        if any(("qr_" + k) not in result["codes"] for k in kinds):
            raise bad
    except (KeyError, TypeError, AttributeError):
        raise bad from None
    return result


def verb_scan_render(args) -> dict:
    """`scan --render` (package VQ-P9b): the text and the QR codes in a finished render that the edit did not draw. The render (`render-<sha12>.mp4`, its own sha256
    or the one given, whose first 12 characters must be its name's) is mounted read-only; the host writes the declared file from the edit list, the beats and the
    media set's own `scan` answer (`--media-scan`, optional) with the render's timeline (`_render.declared_document`) and stages it. No network, no other file.
    A warning tool: nothing here refuses a render or a delivery, and a scan that fails is its own closed refusal. The answer is rebuilt from the closed schema
    `scan_render` and checked again (`check_scan_render_answer`)."""
    if args.asset or args.size:
        raise Usage("scan takes --asset or --render, not both")
    if not (args.edl and args.beats and args.vocabulary):
        raise Usage("scan --render takes --edl, --beats and --vocabulary: the declared texts come from them")
    named = RENDER_FILE.fullmatch(os.path.basename(args.render))
    if named is None:
        raise Refusal("bad_render", "render")
    refuse_reference(args.render, "render")
    try:
        found = os.lstat(args.render)
    except OSError:
        raise Refusal("input_unreadable", "render") from None
    if not stat.S_ISREG(found.st_mode) or found.st_size > MAX_RECORDING_BYTES:       # the checks `mount_recording` makes, before the file is read to be hashed
        raise Refusal("input_unreadable", "render")
    digest = args.sha256 or _media.sha256_file(args.render)
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise Usage("--sha256 takes 64 lowercase hex digits")
    if digest[:12] != named.group(1):
        raise Refusal("render_differs", "render")
    data = load_data()
    cap = data["limits"]["json_max_bytes"]
    edl, beats, vocab = read_json(args.edl, cap), read_json(args.beats, cap), load_vocabulary(args.vocabulary)
    media = read_json(args.media_scan, cap) if args.media_scan else None
    import _render       # the declared file comes from the render's own timeline
    try:
        doc = _render.declared_document(edl, beats, vocab, data, media)
        declared = _scan.Declared(doc, _scan.render_settings(data))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, ZeroDivisionError):
        raise Refusal("declared_unreadable", "edl") from None
    with Job(args, SCAN_TIMEOUT, "scan") as job:
        job.max_entries = 2
        path = os.path.join(job.root, "declared.json")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False)
        staged = job.stage("declared.json", path)
        result = job.run(["scan", "--lang", SCAN_LANG, "--render", job.mount_recording(args.render), "--sha256", digest, "--declared", staged], "scan_render")
        answer = check_scan_render_answer(result, declared, digest)
        return dict(answer, ok=True, image={"id": job.image["id"], "tag": job.image["tag"]})


def verb_scan(args) -> dict:
    """The text and the QR codes in the normalised pictures and clips of a media set (`_scan.py`, in the common image), read before the person approves them. `--asset SLOT=FILE`
    (at most 6, a slot id, a file named `asset-<sha12>.png` or `.mp4`, the form `asset-sheet --mode full` writes) and `--size SLOT=WxH` (from the set) are staged read-only; the
    container has no network, no recording, no environment. A warning tool: nothing here refuses a picture or an approval, and a scan that fails is its own closed refusal
    (a container of its own, so it never undoes a normalisation). The answer is read as untrusted: rebuilt from a closed schema, then checked again (`check_scan_answer`)."""
    if getattr(args, "render", None):
        return verb_scan_render(args)
    items = pairs(args.asset, "--asset SLOT=FILE")
    sizes = pairs(args.size, "--size SLOT=WxH")
    if not items:
        raise Usage("scan takes at least one --asset SLOT=FILE, or --render")
    if len(items) > SCAN_MAX_ASSETS:
        raise Refusal("too_many_assets", "asset")
    if set(sizes) != set(items):
        raise Usage("scan takes one --size SLOT=WxH for each --asset")
    cap = load_data()["limits"]["asset_max_bytes"]
    files, kinds, dims = {}, {}, {}
    for slot, path in items.items():
        named = ASSET_FILE.fullmatch(os.path.basename(path))
        size = re.fullmatch(r"([0-9]{1,5})x([0-9]{1,5})", sizes[slot])
        if not SLOT_ID.fullmatch(slot) or named is None or size is None or not all(1 <= int(n) <= _scan.MAX_SIDE for n in size.groups()):
            raise Refusal("bad_slot" if not SLOT_ID.fullmatch(slot) else "bad_asset", slot[:32])
        refuse_reference(path, "asset")                                  # a reference store's file is looked at, never used: refused before a container is asked for
        files[slot], dims[slot] = named.group(0), (int(size.group(1)), int(size.group(2)))
        kinds[slot] = "clip" if named.group(2) == "mp4" else "image"
        if (_media.clip_container(_assets.head_bytes(path)) is not None) != (kinds[slot] == "clip"):       # the host tells the input's kind itself
            raise Refusal("bad_asset", slot[:32])
    with Job(args, SCAN_TIMEOUT, "scan") as job:
        job.max_entries = 2
        inner, staged = ["scan", "--lang", SCAN_LANG], {}
        for slot, path in sorted(items.items()):
            if files[slot] not in staged:
                staged[files[slot]] = job.stage(files[slot], path, cap)
            inner += ["--asset", "%s=%s" % (slot, staged[files[slot]]), "--size", "%s=%dx%d" % ((slot,) + dims[slot])]
        result = job.run(inner, "scan")
        rows = check_scan_answer(result, files, kinds)
        return {"ok": True, "lang": result["lang"], "versions": result["versions"], "assets": rows, "image": {"id": job.image["id"], "tag": job.image["tag"]}}


COMMON_HANDLERS = {"analyse": verb_analyse, "base": verb_base, "align": verb_align, "check": verb_check_documents, "cover": verb_cover,
                   "still": verb_still, "preview": verb_preview, "verify": verb_verify, "asset-sheet": verb_asset_sheet, "audio-normalise": verb_audio_normalise, "scan": verb_scan,
                   "grade-picture": verb_grade_picture}
COMMON_VERBS = tuple(COMMON_HANDLERS)


# ---------------------------------------------------------------- the blocks of a job

def stage_blocks(job, blocks_dir=None) -> list:
    """G9: copy blocks/pins.json and every file it pins into the job's read-only folder, then load the catalogue from that copy (every
    hash checked there, never on the live folder) and return the container's flags with the sha256 of the copied pins.json."""
    src = blocks_dir or _blocks.BLOCKS_DIR
    job.stage("blocks/pins.json", os.path.join(src, "pins.json"), _blocks.MAX_FILE)
    staged = os.path.join(job.in_dir, "blocks")
    files = _blocks.read_pins(staged)[1]
    for rel in sorted(files):
        job.stage("blocks/" + rel, os.path.join(src, rel), _blocks.MAX_FILE)
    digest = _blocks.load_catalogue(staged)["sha256"]
    return ["--blocks", D.MOUNT_JOB + "/blocks", "--blocks-sha256", digest]


def verb_block_params(args, engine: str) -> dict:
    """The renderer-side checker (decision VD15) on the host: one block's parameters against its block.json or allowlist entry. It reads
    no recording, transcript or post, so it starts no container. It prints the block, the engine and the parameter names, never their text;
    a value that the checker would clean is refused (text_not_clean), as check_beats refuses it."""
    vocab = load_vocabulary(args.vocabulary)
    try:
        params = json.loads(_assets.read_regular(args.params, 64 * 1024, "input_unreadable", "params").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refusal("params_not_object", "params") from None
    catalogue = _blocks.load_catalogue()
    name = args.block
    if not _blocks.NAME.fullmatch(name or "") or name not in catalogue["blocks"]:
        raise Refusal("block_unknown", "block")
    block = catalogue["blocks"][name]
    if engine not in _blocks.engines_of(catalogue, block):
        raise Refusal("block_not_on_engine", catalogue["engines"][engine]["presets"].get(block["preset"] or "", ""))
    clean = _blocks.check_params(block, params, vocab, "params")
    if clean != params:
        raise Refusal("text_not_clean", "params")
    return {"ok": True, "block": name, "engine": engine, "params": sorted(clean)}


# ---------------------------------------------------------------- the flags of the common verbs

def add_common_parsers(sub) -> None:
    """Add the common verbs' subparsers to `sub` (the result of `add_subparsers`)."""
    cuts = load_data()["cuts"]
    sp = sub.add_parser("analyse")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True)
    sp.add_argument("--out")
    sp.add_argument("--noise-db", type=float, default=cuts["noise_db"])
    sp.add_argument("--min-silence", type=float, default=cuts["min_silence"])
    sp = sub.add_parser("base")
    add_limits(sp)
    sp.add_argument("--transcript", required=True)
    sp.add_argument("--analysis", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--fps", type=int)
    sp.add_argument("--gap", type=float, help="no audio: cut word gaps longer than this (seconds)")
    sp.add_argument("--pad-head", type=float, help="seconds of speech kept before the first word after a silence (default 0.10)")
    sp.add_argument("--pad-tail", type=float, help="seconds of speech kept after the last word before a silence (default 0.14)")
    sp.add_argument("--long-cut", type=float, help="a cut this long (seconds) also takes the wordless sound at its edges (default 2)")
    sp.add_argument("--wordless-max", type=float, help="seconds of sound with no word that a long cut does not leave at an edge (default 0.3)")
    sp.add_argument("--caption-position", default="bottom")
    sp.add_argument("--caption-block", help="the caption block to draw, <ns>:<name> (default: the engine's own)")
    sp.add_argument("--face-box", help="X,Y,W,H in frame pixels (1080x1920): where the speaker's face is; given once per recording")
    sp.add_argument("--zoom", choices=("alternate", "none"))
    sp.add_argument("--zoom-factor", type=float)
    sp.add_argument("--push-in", type=float, help="slow extra zoom over each range of 5 s or more, as a fraction, 0 for none (default 0.02)")
    sp.add_argument("--zoom-anchor-y", type=float, help="the zoom's fixed point: this fraction of the face box's height down from its top (default 0.25)")
    sp.add_argument("--confirm", action="append", metavar="RETAKE-ID", help="cut this proposed retake (repeatable)")
    sp.add_argument("--keep", action="append", metavar="RETAKE-ID", help="keep this proposed retake that the rule would cut (repeatable)")
    sp.add_argument("--retakes", choices=("auto", "propose"), default="auto", help="auto: cut the proposals the rule says to cut; propose: cut only --confirm")
    sp.add_argument("--color", action="append", metavar="TOKEN=#RRGGBB")
    sp.add_argument("--font", action="append", metavar="ROLE=ID[:WEIGHT]")
    sp = sub.add_parser("align")
    add_limits(sp)
    sp.add_argument("--post", required=True)
    sp.add_argument("--transcript", required=True)
    sp.add_argument("--checker", required=True, help="the post-writing skill's script checker (check_script.py)")
    sp.add_argument("--vocabulary", required=True, help="shared/references/video-presets.json")
    sp.add_argument("--out", required=True)
    sp.add_argument("--threshold", type=float, default=0.6)
    sp.add_argument("--empty-slot", action="append", metavar="SLOT=keyword|none")
    sp.add_argument("--anchor", action="append", metavar="BEAT=WORD_FROM-WORD_TO")
    sp.add_argument("--edl", help="the edit list whose confirmed retakes are left out of the alignment")
    sp = sub.add_parser("check")
    add_limits(sp)
    sp.add_argument("--edl", required=True)
    sp.add_argument("--beats", required=True)
    sp.add_argument("--vocabulary", required=True)
    sp.add_argument("--platform-file")
    sp = sub.add_parser("cover")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True)
    sp.add_argument("--offset-ms", type=int, required=True)
    sp.add_argument("--out", required=True)
    sp = sub.add_parser("still")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True)
    sp.add_argument("--at-ms", type=int, required=True)
    sp.add_argument("--out", required=True, help="the folder the still is written into")
    sp.add_argument("--look", help="the id of a look of renderer-presets.json's lut_grades: the frame goes through it as the render draws it (VQ-P10a)")
    sp = sub.add_parser("preview")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True, help="the stored render (an MP4)")
    sp.add_argument("--sha256", help="the render's sha256; the file's own when left out")
    sp.add_argument("--out", required=True, help="the folder the preview is written into")
    sp = sub.add_parser("verify")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True, help="the stored render (an MP4)")
    sp.add_argument("--platform-file", required=True)
    sp.add_argument("--sha256", help="the sha256 the render reported; the file's own when left out")
    sp.add_argument("--edl", help="the edit list the render came from: its length is checked against the file's")
    sp = sub.add_parser("asset-sheet")
    add_limits(sp)
    sp.add_argument("--asset", action="append", metavar="ROW:COL=FILE", help="a picture and its place on the sheet (at most 36; ROW a slot id, COL 1 to 6)")
    sp.add_argument("--mode", required=True, choices=("preview", "full"), help="preview: check and tile small pictures and clips; full: normalise the picked ones too")
    sp.add_argument("--fps", type=int, default=_media.CLIP_FPS_DEFAULT, help="the constant frame rate a clip is written at in full mode, 24 to 60 (default 30)")
    sp.add_argument("--out", required=True, help="the folder that gets sheet.png and, in full mode, asset-<sha12>.png")
    sp = sub.add_parser("audio-normalise")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True, help="one audio file (WAV, FLAC, Ogg, MP3 or M4A; told from its first bytes, never its name; at most 600 s)")
    sp.add_argument("--out", required=True, help="the folder that gets audio-<sha12>.wav")
    sp = sub.add_parser("scan")
    add_limits(sp)
    sp.add_argument("--asset", action="append", metavar="SLOT=FILE", help="a normalised picture or clip as asset-sheet --mode full wrote it, asset-<sha12>.png or .mp4 (at most 6)")
    sp.add_argument("--size", action="append", metavar="SLOT=WxH", help="the width and height of that file, from the media set (one for each --asset)")
    sp.add_argument("--render", help="VQ-P9b: a stored render, render-<sha12>.mp4, to read instead of --asset (what the edit draws is taken away)")
    sp.add_argument("--sha256", help="with --render: the render's sha256; the file's own when left out")
    sp.add_argument("--edl", help="with --render: the edit list the render came from")
    sp.add_argument("--beats", help="with --render: the beats file the render came from")
    sp.add_argument("--vocabulary", help="with --render: shared/references/video-presets.json")
    sp.add_argument("--media-scan", help="with --render: the media set's own scan answer, so that the lines and codes already shown for a picture are declared")
    sp = sub.add_parser("grade-picture")
    add_limits(sp)
    sp.add_argument("--in", dest="input", required=True, help="one approved picture of a media set: asset-<sha12>.png, or the clip asset-<sha12>.mp4 (its first frame is used)")
    sp.add_argument("--look", required=True, help="the id of a look of renderer-presets.json's lut_grades (VQ-P10b)")
    sp.add_argument("--sha256", required=True, help="the sha256 of the approved bytes of --in (64 hex digits): the renderer refuses (asset_hash) a file whose bytes differ; whether anyone approved them is the runtime's to say")
    sp.add_argument("--out", required=True, help="the folder the graded picture is written into, as still-<sha12>.png")
