#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Transcriber provider: an implementation of the class transcriber:speech (providers/CONTRACT.md) that runs
whisper.cpp (whisper-cli) inside a container on this machine. Speech to text, word by word, with times; the audio never
leaves the computer and no model of any provider sees it. A runtime-only class: no skill requires it (the short-video
plan, decision VD2 of docs/decisions/2026-11-07-v0-short-video-hyperframes.md). Standard library only; the docker command-line client is the one outside tool.

Verbs (JSON on stdout, diagnostics on stderr, input by flags, no prompt):
  --check [--model <name>]            ready or not: docker present and answering, the image built from this folder's
                                      definition and unchanged since it was built, and, with --model, the model file
                                      present and equal to its pinned sha256. Reads nothing secret, changes nothing.
  models                              the pinned models (name, file, size, source URL, sha256) and whether each file is
                                      in the models folder. Hashes nothing, fetches nothing.
  build (--confirmed | --dry-run)     build the image from providers/transcriber/Dockerfile (the one step that uses the
                                      network, at the person's word: it pulls the pinned base image and clones the pinned
                                      whisper.cpp tag). Prints the image id; records it in <state>/transcriber/image.json.
  reap                                remove what a run that was killed (SIGKILL, a crash, a power cut) can leave behind:
                                      containers with the label org.openhora.transcriber=1 past their deadline, and
                                      .transcribe-* work folders older than the longest timeout. `transcribe` does the same
                                      at its start; --check changes nothing.
  transcribe --in <audio-or-video> --model <name> --language <code|auto> --out <transcript.json>
             [--timestamps word|ml1|dtw] [--timeout <s>] [--threads <n>] [--max-seconds <s>] [--memory-mb <n>]
             [--dry-run]              run the container and write the transcript (transcript.schema.json) to --out.
                                      --dry-run prints the exact docker command and runs nothing.
  prosody --in <audio-or-video> --transcript <transcript.json> --out <prosody.json> [--timeout <s>] [--max-seconds <s>]
          [--memory-mb <n>] [--dry-run]
                                      how each word of the transcript was spoken, measured by code in the same kind of container (no network,
                                      no model of any provider): its pitch (rise, fall, flat, none), its loudness against the speaker's median,
                                      its rate in syllables per second, the pause after it and whether it was stressed. The transcript is the one
                                      `transcribe` wrote for the same recording (the words' index is what ties the two). Writes prosody.schema.json's
                                      document to --out: numbers and closed words keyed by the word's index, no audio and no word text. How each
                                      field is measured, and the thresholds: _prosody.py and prosody-thresholds.json.

Timestamps (--timestamps), the three ways whisper.cpp can time a word; the comparison between them is the short-video
plan's check C3, and the provider takes no side:
  word  (default) -ojf: every token has its own start and end; tokens are joined into words by the leading space. The
        sentence segments whisper cut are kept, and the gaps between words are kept.
  ml1   -ojf -ml 1 -sow: whisper cuts a segment at every word. A word ends where the next begins, so a silence is absorbed
        by the word before it; the transcript's segments are then single words (facts.segment_unit says "word").
  dtw   -ojf -nfa -dtw <preset>: the start of each token from dynamic time warping over the attention heads (the preset
        of the model, models.json). A word ends where the next in its segment begins. whisper.cpp switches DTW off while
        flash attention is on, so -nfa is passed; a word without a DTW time fails the run instead of getting a made-up one.

The container (the limits are in code, tests/test_whispercpp.py names each): no network, a read-only root file system
with memory-backed /tmp and /scratch, every capability dropped and no new privileges, a non-root user, a limit on
processes, memory (swap included) and CPUs, no environment variable of the host, the input and the model mounted
read-only, one folder mounted read-write for the output, an image that is never pulled at run time, and a timeout after
which the container is removed by name (also when this process is stopped). The model's sha256 is computed and compared
with the pin before any container starts. The image is run by its id, which must be the one recorded at build time.

The text of the audio is never printed: the container's output is discarded, whisper's logs are off (-np), the verbs
print counts, never words, and an error shows the last 300 characters of the container's stderr, which holds the tools'
error lines only. The provider keeps at most 64 KiB of that stderr (the rest is read and dropped); when it went over that
or is a traceback, a closed code is printed instead of text, and so is an exception the provider did not expect (never its
text or a traceback). Credentials: none are read, passed or needed (the docker client's own sign-in is used by `build` alone,
to pull the base image, and is the person's).

The daemon must be local: the provider refuses a DOCKER_HOST (or a docker context) that is not a unix socket, because
with a remote daemon the audio would leave the computer. The models folder must be 0700 and this user's (checked at
every check and every run). The model's hash is compared and the file is then mounted by path: between the two a process
that can already write the person's own state folder could swap the file; the folder's mode is what narrows that window.
The container's one writable mount is a work folder under <state>/transcriber/work (0700). Before the run the provider
refuses a disk with less than input bytes x 2 + 256 MiB free; the mount has no size cap while the container runs (a disk
that fills during the run is the residual risk, bounded by --timeout), and after the run the provider refuses a folder that
holds more than a few regular files or more than MAX_OUT_BYTES. A SIGKILL of the provider can leave
a .transcribe-* folder there and a labelled container; `reap` (and the start of the next `transcribe`) removes them.

State, under the state folder (OPENHORA_STATE_DIR, else an absolute XDG_STATE_HOME + /openhora, else
~/.local/state/openhora; the rule of providers/messenger/whatsapp.py): transcriber/models/<file> (the model files, put
there by hand: README.md gives the commands) and transcriber/image.json (what `build` recorded). --models-dir <path>
names another models folder.

Exit codes (providers/CONTRACT.md): 0 ok; 1 failed (the container failed or timed out, a model file differs from its pin,
whisper's output is not what was expected); 2 usage (also: an input longer than --max-seconds, a ':' or a control character in a
mounted path); 3 not configured (docker absent, stopped or remote, the image not built, stale or replaced, a model missing,
not pinned or in a folder open to other users).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import math
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import _container as box  # noqa: E402  (providers/_container.py: the one home of the container's lifecycle and limits)

EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_NOT_CONFIGURED = 0, 1, 2, 3
KINDS = {"failed": EXIT_FAILED, "usage": EXIT_USAGE, "not-configured": EXIT_NOT_CONFIGURED}

DOCKERFILE = "Dockerfile"
DEFINITION_FILES = ("Dockerfile", "transcribe.sh", ".dockerignore", "prosody.sh", "_prosody.py", "prosody-thresholds.json", "wheel-pin.json",
                    "_fetch_wheels.py", "NOTICE.md")  # what the image's definition hash covers
MODELS_FILE = os.path.join(HERE, "models.json")
SCHEMA_VERSION = 1
PROVIDER_NAME = "whisper.cpp"

IMAGE_REPOSITORY = "openhora-transcriber"
LABEL_DEFINITION = "org.openhora.definition"
LABEL_TAG, LABEL_COMMIT = "org.openhora.whisper-cpp.tag", "org.openhora.whisper-cpp.commit"
LABEL_CPU = "org.openhora.whisper-cpp.cpu-flags."    # + the image's architecture (arm64, amd64): the CPU floor it was built for
STATE_ENV = "OPENHORA_STATE_DIR"
STATE_FOLDER, MODELS_FOLDER, BUILD_RECORD = "transcriber", "models", "image.json"

# The verbs, in the order the command line lists them (scripts/architecture_tables.py reads this line as text).
VERBS = ("models", "build", "reap", "transcribe", "prosody")
TIMESTAMPS = ("word", "ml1", "dtw")
LANGUAGE = re.compile(r"[a-z]{2,3}|auto")
MODEL_NAME = re.compile(r"[a-z0-9][a-z0-9.-]*")

# The limits of one container (a test names each).
PIDS_LIMIT = 256
TMP_SIZE_MB, SCRATCH_SIZE_MB = 64, 256
MOUNT_INPUT, MOUNT_MODEL, MOUNT_OUT = "/in/input", "/models/model.bin", "/out"
MOUNT_TRANSCRIPT = "/in/transcript.json"
MIN_TIMEOUT, DEFAULT_TIMEOUT, MAX_TIMEOUT = 10, 1800, 7200
DEFAULT_MAX_SECONDS, MAX_MAX_SECONDS = 300, 3600     # the audio the container accepts, in seconds
MAX_THREADS = 32
BUILD_TIMEOUT = 3600
PROBE_TIMEOUT = 60
MAX_WHISPER_JSON = 64 * 1024 * 1024
MAX_OUT_BYTES = 80 * 1024 * 1024                     # everything the container may leave in /out
MAX_OUT_ENTRIES = 8
MAX_NOTE_FILE = 64                                   # bytes of input_duration.txt / audio_duration.txt
LABEL_RUN, LABEL_DEADLINE = "org.openhora.transcriber", "org.openhora.transcriber.deadline"
WORK_FOLDER, WORK_PREFIX = "work", ".transcribe-"
WHISPER_MARGIN = 15                                  # seconds the container's own bound is shorter than --timeout
MAX_TRANSCRIPT_BYTES = 5 * 1024 * 1024               # the run copy's scan limit (the short-video plan, P4)
PROSODY_FILE, THRESHOLDS_FILE = "prosody.json", "prosody-thresholds.json"
PROSODY_SCHEMA_FILE = "prosody.schema.json"
PROSODY_SCHEMA_VERSION = 1
PROSODY_DEFAULT_TIMEOUT = 300                        # seconds; README, "prosody": the timing on this Mac and the margin
PROSODY_MEMORY_MB, PROSODY_CPUS = 2048, 2           # the memory floor: the run's peak was 767 MiB for 300 s of audio (README); more audio raises it, see prosody_memory_mb
PROSODY_BASE_MB, PROSODY_MB_PER_SECOND = 512, 3     # the default memory for a longer --max-seconds: 512 MiB + 3 MiB for each second of audio (300 s of audio peaked at 767 MiB; 512 MiB + 3 MiB for each second is over that line)
MAX_PROSODY_JSON = 32 * 1024 * 1024                  # prosody.json as the container wrote it
MAX_PROSODY_BYTES = 16 * 1024 * 1024                 # the file the provider writes
STDERR_TAIL = 300
STDERR_CAP = 64 * 1024                               # the most of the container's stderr the provider keeps; the rest is drained and dropped
FREE_FACTOR = 2                                      # free space the work folder's disk needs before a run: input bytes x this ...
FREE_MARGIN = 256 * 1024 * 1024                      # ... plus this (MAX_OUT_BYTES, the transcript's temp file and some room)
TRACEBACK_MARKERS = ("Traceback (most recent call last)", '\n  File "')
# The docker client's environment is providers/_container.py's (box.docker_environment). No variable of the host reaches the
# container either way: the run passes no -e and no --env-file.
# whisper-cli flags, as transcribe.sh passes them (a test holds the two equal).
BASE_FLAGS = ("-np", "-ng", "-ojf")
MODE_FLAGS = {"word": (), "ml1": ("-ml", "1", "-sow"), "dtw": ("-nfa",)}


class Refusal(Exception):
    """A verb that stops: `kind` is the exit code's reading ("failed", "usage" or "not-configured")."""

    def __init__(self, kind, reason):
        super().__init__(reason)
        self.kind = kind
        self.reason = reason


def say(text):
    print(text, file=sys.stderr)


def tail(text, limit=STDERR_TAIL):
    return " ".join((text or "").split())[-limit:]


# --- the definition, the pins, the models ------------------------------------------------------------------------------


def definition_hash(folder=HERE):
    """sha256 over the files of the image's definition: sorted names and their bytes."""
    h = hashlib.sha256()
    for name in sorted(DEFINITION_FILES):
        with open(os.path.join(folder, name), "rb") as f:
            h.update(name.encode() + b"\0" + f.read() + b"\0")
    return h.hexdigest()


def image_tag(folder=HERE):
    return f"{IMAGE_REPOSITORY}:{definition_hash(folder)[:12]}"


def dockerfile_pins(folder=HERE):
    """(whisper.cpp tag, whisper.cpp commit), read from the ARG lines of the Dockerfile: the one place they are written."""
    with open(os.path.join(folder, DOCKERFILE), encoding="utf-8") as f:
        text = f.read()
    tag = re.search(r"^ARG WHISPER_CPP_TAG=(\S+)$", text, re.M)
    commit = re.search(r"^ARG WHISPER_CPP_COMMIT=([0-9a-f]{40})$", text, re.M)
    if not tag or not commit:
        raise Refusal("failed", "the Dockerfile does not pin WHISPER_CPP_TAG and WHISPER_CPP_COMMIT")
    return tag.group(1), commit.group(1)


def load_models(path=None):
    with open(path or MODELS_FILE, encoding="utf-8") as f:
        doc = json.load(f)
    return {m["name"]: m for m in doc["models"]}


def model_entry(name, models=None):
    models = load_models() if models is None else models
    if not isinstance(name, str) or not MODEL_NAME.fullmatch(name) or name not in models:
        raise Refusal("usage", f"unknown model {name!r}; pinned models: {', '.join(sorted(models))}")
    return models[name]


def state_dir():
    chosen = os.environ.get(STATE_ENV)
    if chosen:
        return os.path.abspath(chosen)
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg and os.path.isabs(xdg):
        return os.path.join(xdg, "openhora")
    return os.path.join(os.path.expanduser("~"), ".local", "state", "openhora")


def own_dir():
    return os.path.join(state_dir(), STATE_FOLDER)


def private_dir(path, what, repair=False):
    """Make `path` (0700) when missing and check it: a real directory, this user's, closed to the group and others.
    With repair, a folder of this user that is open to others (a `mkdir -p` makes its parents 0755) is closed with chmod 0700
    and a note on stderr instead of refused: the provider owns its folders under the state folder."""
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
        found = os.lstat(path)
    except OSError as e:
        raise Refusal("not-configured", f"the {what} {path} cannot be made ({e.strerror or e.__class__.__name__})")
    if not stat.S_ISDIR(found.st_mode):
        raise Refusal("not-configured", f"the {what} {path} is not a real directory; remove it")
    if found.st_uid != os.getuid():
        raise Refusal("not-configured", f"the {what} {path} is not owned by this user")
    if found.st_mode & 0o077:
        if not repair:
            raise Refusal("not-configured", f"the {what} {path} is open to other users (mode {stat.S_IMODE(found.st_mode):04o}); "
                                            "run chmod 700 on it")
        try:
            os.chmod(path, 0o700)
        except OSError as e:
            raise Refusal("not-configured", f"the {what} {path} is open to other users and cannot be closed "
                                            f"({e.strerror or e.__class__.__name__})") from None
        say(f"note: the {what} {path} was mode {stat.S_IMODE(found.st_mode):04o}; it is now 0700")
    return path


def own_folders():
    """(state folder, transcriber folder, models folder, work folder), each made and closed to others (0700) when this
    provider can: the state folder is shared with the other providers, which refuse it open to others as well."""
    state = private_dir(state_dir(), "state folder", repair=True)
    own = private_dir(os.path.join(state, STATE_FOLDER), "transcriber folder", repair=True)
    return (state, own, private_dir(os.path.join(own, MODELS_FOLDER), "models folder", repair=True),
            private_dir(os.path.join(own, WORK_FOLDER), "work folder", repair=True))


def models_folder(chosen=None):
    return os.path.abspath(chosen) if chosen else os.path.join(own_dir(), MODELS_FOLDER)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def model_state(entry, folder, hashed=True):
    """(path, status) of a model file: "unpinned" (the pin is null: refused until pinned), "missing", "not-a-file",
    "mismatch" (the file's sha256 differs from the pin) or "ok". With hashed False the file is not read: "present"."""
    path = os.path.join(folder, entry["file"])
    if not entry.get("sha256"):
        return path, "unpinned"
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        return path, "missing"
    except OSError:
        return path, "not-a-file"
    if not stat.S_ISREG(found.st_mode):
        return path, "not-a-file"  # a link or a folder: the file hashed is the file mounted, so neither is accepted
    if not hashed:
        return path, "present"
    return path, "ok" if sha256_file(path) == entry["sha256"] else "mismatch"


def require_private_folder(path, what):
    """The folder exists, is a real directory (not a link), is this user's and is closed to the group and others.
    Unlike private_dir it makes nothing. Raises Refusal("not-configured")."""
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        raise Refusal("not-configured", f"the {what} {path} does not exist") from None
    except OSError as e:
        raise Refusal("not-configured", f"the {what} {path} cannot be read ({e.strerror or e.__class__.__name__})") from None
    if not stat.S_ISDIR(found.st_mode):
        raise Refusal("not-configured", f"the {what} {path} is not a real directory (a link or a file)")
    if found.st_uid != os.getuid():
        raise Refusal("not-configured", f"the {what} {path} is not owned by this user")
    if found.st_mode & 0o077:
        raise Refusal("not-configured", f"the {what} {path} is open to other users (mode {stat.S_IMODE(found.st_mode):04o}); "
                                        "run chmod 700 on it")


def verified_model(name, folder):
    """The model's entry and path after its sha256 was computed and compared with the pin. The folder must be 0700 and
    this user's. Raises Refusal."""
    entry = model_entry(name)
    if entry.get("sha256"):
        require_private_folder(folder, "models folder")
    path, status = model_state(entry, folder)
    if status == "unpinned":
        raise Refusal("not-configured", f"model {name} has no pinned sha256 in models.json yet; pin it before using it")
    if status in ("missing", "not-a-file"):
        raise Refusal("not-configured", f"model {name} is not at {path} (a regular file is expected); "
                                        f"see providers/transcriber/README.md for where to get {entry['file']}")
    if status == "mismatch":
        raise Refusal("failed", f"{path} does not match the pinned sha256 of model {name}: it is damaged or another file; "
                                "delete it and get it again")
    return entry, path


# --- docker -------------------------------------------------------------------------------------------------------------


def docker_environment(env=None):
    return box.docker_environment(env)


def refusal_of(error, args=None, timeout=None):
    """The provider's own refusal for a ContainerError of the box: the same kinds and texts this provider always gave."""
    code = error.code
    if code == "docker_missing":
        return Refusal("not-configured", "docker is not installed or not on PATH (the transcriber runs whisper.cpp in a container)")
    if code == "docker_timeout":
        return Refusal("failed", f"docker {args[0] if args else 'command'} did not answer within {timeout} s")
    if code == "docker_unusable":
        return Refusal("not-configured", "docker could not be started")
    if code == "docker_daemon_unknown":
        return Refusal("not-configured", "cannot tell which docker daemon the client uses (docker context inspect "
                                         "failed); the transcriber only uses a local one")
    if code == "docker_daemon_not_local":
        return Refusal("not-configured", f"the docker daemon is not local ({error.what}): the transcriber "
                                         "refuses it, because the audio would leave this computer. Use a local daemon "
                                         "(unset DOCKER_HOST, or a context with a unix socket).")
    if code in ("bad_mount_path", "bad_mount"):
        return Refusal("usage", "a path holds a ':' or a control character, or is not absolute, which a docker mount cannot "
                                "carry safely: rename or move it")
    if code == "docker_ps_failed":
        return Refusal("failed", "docker ps failed")
    return Refusal("failed", f"the container could not be run ({code})")


def docker_binary():
    try:
        return box.docker_binary()
    except box.ContainerError as e:
        raise refusal_of(e) from None


def docker(args, timeout=PROBE_TIMEOUT):
    """Run the docker client with a clean environment; the completed process. Raises Refusal when it cannot start or hangs."""
    try:
        return box.docker(args, timeout)
    except box.ContainerError as e:
        raise refusal_of(e, args, timeout) from None


def require_local_daemon():
    """The docker client must talk to a daemon on this machine, through a unix socket: with a remote one (DOCKER_HOST=tcp://,
    ssh://, or a remote docker context) the audio, the model and the transcript would cross a network. Raises Refusal."""
    try:
        box.require_local_daemon()
    except box.ContainerError as e:
        raise refusal_of(e) from None


def require_docker():
    done = docker(["version", "--format", "{{.Server.Version}}"])
    if done.returncode != 0:
        raise Refusal("not-configured", "the docker daemon is not answering: start it. " + tail(done.stderr, 160))
    require_local_daemon()
    return done.stdout.strip()


def daemon_cpus():
    """The CPUs the daemon has (`docker info`, read once per run): a container cannot be given more."""
    done = docker(["info", "--format", "{{.NCPU}}"])
    try:
        n = int(done.stdout.strip())
    except ValueError:
        n = 0
    if done.returncode != 0 or n < 1:
        raise Refusal("failed", "docker info did not say how many CPUs the daemon has")
    return n


def inspect_image(reference):
    """The `docker image inspect` record of an image (its id and labels), or None when there is no such image."""
    done = docker(["image", "inspect", reference])
    if done.returncode != 0:
        return None
    try:
        found = json.loads(done.stdout)[0]
        return {"id": found["Id"], "labels": (found.get("Config") or {}).get("Labels") or {},
                "arch": found.get("Architecture")}
    except (ValueError, KeyError, IndexError, TypeError):
        raise Refusal("failed", "docker image inspect did not answer with an image record") from None


def read_record(folder=None):
    path = os.path.join(folder or own_dir(), BUILD_RECORD)
    try:
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
        return record if isinstance(record, dict) else None
    except (OSError, ValueError):
        return None


def check_image():
    """The image this folder's definition describes, ready to run: it exists, carries this definition's hash, and is the
    one `build` recorded (a tag can be pointed at another image; the id cannot). Raises Refusal("not-configured")."""
    tag, wanted = image_tag(), definition_hash()
    image = inspect_image(tag)
    build = "python3 providers/transcriber/whispercpp.py build --confirmed"
    if image is None:
        raise Refusal("not-configured", f"the image {tag} is not built: run `{build}` (it downloads the base image and the "
                                        "whisper.cpp source; see providers/transcriber/README.md)")
    if image["labels"].get(LABEL_DEFINITION) != wanted:
        raise Refusal("not-configured", f"the image {tag} was not built from the definition in this folder: run `{build}`")
    record = read_record()
    if record is None or record.get("image_id") != image["id"]:
        raise Refusal("not-configured", f"the image {tag} is not the one `build` recorded (or nothing was recorded): "
                                        f"remove it with `docker image rm {tag}` and run `{build}`")
    arch = image.get("arch")
    cpu_flags = image["labels"].get(LABEL_CPU + str(arch))
    if not cpu_flags:
        raise Refusal("not-configured", f"the image {tag} (architecture {arch}) names no CPU flags: it was not built from "
                                        f"this definition; run `{build}`")
    return {"tag": tag, "id": image["id"], "definition": wanted, "cpu_arch": arch, "cpu_flags": cpu_flags,
            "whisper_cpp_tag": image["labels"].get(LABEL_TAG), "whisper_cpp_commit": image["labels"].get(LABEL_COMMIT)}


# --- leftovers of a run that was killed ---------------------------------------------------------------------------------


def work_root():
    return os.path.join(own_dir(), WORK_FOLDER)


def reap_containers(now=None):
    """Remove the containers this provider started and that are past their deadline (or carry none). A live run's
    container has a deadline in the future and is left alone. Returns the ids removed."""
    try:
        return box.reap(LABEL_RUN, now)
    except box.ContainerError as e:
        raise refusal_of(e) from None


def reap_folders(now=None):
    """Remove .transcribe-* work folders older than the longest timeout (a run that is still going is younger)."""
    now = time.time() if now is None else now
    root, removed = work_root(), 0
    try:
        entries = list(os.scandir(root))
    except OSError:
        return 0
    for entry in entries:
        try:
            if entry.name.startswith(WORK_PREFIX) and entry.is_dir(follow_symlinks=False) \
                    and entry.stat(follow_symlinks=False).st_mtime < now - (MAX_TIMEOUT + 600):
                shutil.rmtree(entry.path, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


def cmd_reap(args):
    require_docker()
    return {"ok": True, "containers_removed": reap_containers(), "folders_removed": reap_folders()}


# --- check, models, build ----------------------------------------------------------------------------------------------


def cmd_check(args):
    server = require_docker()
    image = check_image()
    out = {"ok": True, "docker_server": server, "image": image}
    if args.model:
        entry, _ = verified_model(args.model, models_folder(args.models_dir))
        out["model"] = {"name": entry["name"], "file": entry["file"], "sha256": entry["sha256"]}
    return out


def cmd_models(args):
    folder = models_folder(args.models_dir)
    rows = []
    for entry in load_models().values():
        path, status = model_state(entry, folder, hashed=False)
        rows.append({"name": entry["name"], "file": entry["file"], "size": entry["size"], "sha256": entry["sha256"],
                     "url": entry["url"], "path": path, "file_status": status})
    return {"models_folder": folder, "models": rows}


def build_argv(folder=HERE):
    return ["build", "--tag", image_tag(folder), "--build-arg", f"DEFINITION_HASH={definition_hash(folder)}",
            "--file", os.path.join(folder, DOCKERFILE), folder]


def write_private_json(path, value):
    """Write JSON to `path` (0600) through a temporary file and a rename."""
    tmp = f"{path}.{uuid.uuid4().hex[:8]}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=1)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def cmd_build(args):
    if not args.confirmed and not args.dry_run:
        raise Refusal("usage", "build downloads the base image and the whisper.cpp source and writes a local image: "
                               "it needs --confirmed (or --dry-run to see the command). The person starts it, never a run.")
    tag, commit = dockerfile_pins()
    argv = build_argv()
    plan = {"command": ["docker"] + argv, "image": image_tag(), "definition": definition_hash(),
            "whisper_cpp_tag": tag, "whisper_cpp_commit": commit}
    if args.dry_run:
        return dict(plan, dry_run=True)
    require_docker()
    own_folders()   # before the long build: a folder that cannot be made or closed must not cost a build
    say(f"building {plan['image']} (whisper.cpp {tag}); this downloads the base image and the source and takes a while")
    try:
        done = subprocess.run([docker_binary(), *argv], timeout=BUILD_TIMEOUT, env=docker_environment(), check=False,
                              stdout=2, stderr=2)  # docker's progress goes to this process's stderr
    except subprocess.TimeoutExpired:
        raise Refusal("failed", f"docker build did not finish within {BUILD_TIMEOUT} s") from None
    if done.returncode != 0:
        raise Refusal("failed", f"docker build failed (exit {done.returncode}); its output is above")
    image = inspect_image(plan["image"])
    if image is None or image["labels"].get(LABEL_DEFINITION) != plan["definition"]:
        raise Refusal("failed", "docker build ended well but the image is missing or does not carry this definition's hash")
    folder = own_folders()[1]
    write_private_json(os.path.join(folder, BUILD_RECORD),
                       {"image_tag": plan["image"], "image_id": image["id"], "definition": plan["definition"],
                        "whisper_cpp_tag": tag, "whisper_cpp_commit": commit, "built_at": utc_now()})
    return {"ok": True, "image": plan["image"], "image_id": image["id"], "whisper_cpp_tag": tag, "whisper_cpp_commit": commit,
            "record": os.path.join(folder, BUILD_RECORD)}


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --- transcribe ---------------------------------------------------------------------------------------------------------


def whisper_flags(mode, preset, language, threads):
    """The whisper-cli flags transcribe.sh passes for a request (recorded in the transcript's facts)."""
    flags = list(BASE_FLAGS) + ["-l", language, "-t", str(threads)] + list(MODE_FLAGS[mode])
    if mode == "dtw":
        flags += ["-dtw", preset]
    return flags


def run_argv(name, image_id, inner_args, mount_list, *, memory_mb, cpus, deadline, platform=None):
    """The exact `docker run` command (a list; the first word is `docker`), written by the box, for `inner_args` after the image's entry
    script and the (host path, container path, mode) mounts. Every limit of the container is there; the callers name the mounts."""
    placeholders = {}     # a dry run shows `<work folder>` where a path is not known yet: the box takes absolute paths only
    mounts = []
    for host, inside, mode_ in mount_list:
        if not os.path.isabs(host):
            placeholders["/" + host] = host
            host = "/" + host
        mounts.append((host, inside, mode_))
    try:
        command = box.argv(name, image_id, inner_args, label=LABEL_RUN, deadline=deadline, mounts=mounts, memory_mb=memory_mb, cpus=cpus,
                           scratch_mb=SCRATCH_SIZE_MB, pids_limit=PIDS_LIMIT, tmp_mb=TMP_SIZE_MB, platform=platform)
    except box.ContainerError as e:
        raise refusal_of(e) from None
    for fake, shown in placeholders.items():
        command = [word.replace(fake, shown) for word in command]
    return command


def container_argv(name, image_id, in_path, model_path, out_dir, *, threads, language, mode, preset, max_seconds,
                   memory_mb, cpus, run_seconds, deadline, platform=None):
    """The `docker run` command of a transcription: the input and the model read-only, /out read-write."""
    return run_argv(name, image_id, [str(threads), language, mode, preset or "-", str(max_seconds), str(run_seconds)],
                    ((in_path, MOUNT_INPUT, "ro"), (model_path, MOUNT_MODEL, "ro"), (out_dir, MOUNT_OUT, "rw")),
                    memory_mb=memory_mb, cpus=cpus, deadline=deadline, platform=platform)


def prosody_container_argv(name, image_id, in_path, transcript_path, out_dir, *, max_seconds, memory_mb, cpus, run_seconds, deadline,
                           platform=None):
    """The `docker run` command of the `prosody` verb: the recording and the transcript read-only, /out read-write; the entry script is
    told by its first argument. No model is mounted and nothing else is: the container has no network."""
    return run_argv(name, image_id, ["prosody", str(max_seconds), str(run_seconds)],
                    ((in_path, MOUNT_INPUT, "ro"), (transcript_path, MOUNT_TRANSCRIPT, "ro"), (out_dir, MOUNT_OUT, "rw")),
                    memory_mb=memory_mb, cpus=cpus, deadline=deadline, platform=platform)


def remove_container(name):
    """End a container by name: the docker client's process ending does not end it. Never raises."""
    box.remove(name)


StderrCap = box._StderrCap   # the box's reader of a pipe: keeps the last `cap` bytes, `total` counts everything
Stopped = box.Stopped   # this process was asked to stop (SIGTERM or SIGINT) while the container ran


def stderr_summary(stderr, truncated):
    """What a failed container's stderr contributes to the error line. A closed code, not text, when the text cannot be
    trusted to hold the tools' error lines only: it went over STDERR_CAP (a program spamming it), or it is a traceback (which
    quotes source lines and values, and so could quote the input's text)."""
    if truncated:
        return f"its error output went over {STDERR_CAP // 1024} KiB and is withheld (code stderr-overflow)"
    if any(marker in "\n" + stderr for marker in TRACEBACK_MARKERS):
        return "its error output is a traceback and is withheld (code stderr-traceback)"
    return tail(stderr)


def run_container(argv, name, timeout):
    """Run the container (the box's `run`): (returncode, stderr, truncated). `stderr` is at most STDERR_CAP bytes, the last
    ones, and `truncated` says more was written. The container is removed by name when the timeout passes, when this process is
    stopped and when anything else goes wrong; on a normal end `--rm` has already removed it."""
    try:
        done = box.run(argv, name, timeout)
    except box.ContainerError as e:
        if e.code == "time_limit":
            raise Refusal("failed", f"the transcription ran over {timeout} s: the container was removed") from None
        if e.code == "stopped":
            raise Refusal("failed", "stopped: the container was removed") from None
        raise refusal_of(e) from None
    return done.returncode, done.stderr, done.truncated


def read_regular(path, limit, what):
    """The bytes of a regular file the container wrote, at most `limit`. The container controls /out, so the file is
    opened without following a link and without blocking (a FIFO would hang a plain open), and refused unless fstat says
    it is a regular file no larger than `limit`. Raises Refusal("failed")."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        raise Refusal("failed", f"the container ended well but wrote no {what}") from None
    except OSError:
        raise Refusal("failed", f"{what} is a link or cannot be opened: it is not read") from None
    try:
        found = os.fstat(fd)
        if not stat.S_ISREG(found.st_mode):
            raise Refusal("failed", f"{what} is not a regular file: it is not read")
        if found.st_size > limit:
            raise Refusal("failed", f"{what} is larger than the limit of {limit} bytes")
        with os.fdopen(fd, "rb", closefd=False) as f:
            return f.read(limit + 1)[:limit]
    finally:
        os.close(fd)


def read_seconds(path, what):
    try:
        value = float(read_regular(path, MAX_NOTE_FILE, what).decode("ascii", errors="replace").strip())
    except ValueError:
        raise Refusal("failed", f"the container did not report {what}") from None
    if value != value or value < 0 or value > 10 ** 6:
        raise Refusal("failed", f"the container reported an impossible {what}")
    return value


def free_bytes(path):
    """Bytes a user process can still write on the disk that holds `path` (root's reserve is not counted)."""
    found = os.statvfs(path)
    return found.f_bavail * found.f_frsize


def check_free_space(path, input_bytes):
    """Refuse a run when the disk of the read-write work mount has less than input bytes x FREE_FACTOR + FREE_MARGIN free.
    Only the start is checked: while the container runs the mount has no size cap (README, "The container"), so a disk that
    fills during the run is a residual risk, bounded by --timeout and cleaned up afterwards. Raises Refusal("failed")."""
    need = input_bytes * FREE_FACTOR + FREE_MARGIN
    try:
        free = free_bytes(path)
    except OSError as e:
        raise Refusal("failed", f"the free space of the work folder cannot be read ({e.strerror or e.__class__.__name__})") from None
    if free < need:
        raise Refusal("failed", f"the disk of the work folder has {free // (1024 * 1024)} MiB free and a run of this input "
                                f"needs {-(-need // (1024 * 1024))} MiB: free some space, nothing was started")


def check_out_folder(folder):
    """What the container left in /out: a few regular files, none a link or a device, all together within MAX_OUT_BYTES.
    The mount is writable, so the provider looks after the run, before it reads anything. Raises Refusal("failed")."""
    total, count = 0, 0
    for entry in os.scandir(folder):
        found = entry.stat(follow_symlinks=False)
        count += 1
        if not stat.S_ISREG(found.st_mode):
            raise Refusal("failed", "the container left something in its output folder that is not a regular file")
        total += found.st_size
    if count > MAX_OUT_ENTRIES or total > MAX_OUT_BYTES:
        raise Refusal("failed", "the container left more in its output folder than a transcription can produce")


def is_special(text):
    """A whisper control token ([_BEG_], [_TT_150], <|en|>): it is not a word."""
    return bool(re.fullmatch(r"\[_[A-Za-z0-9_]*\]", text) or re.fullmatch(r"<\|[^|]*\|>", text))


# Notes whisper writes for what is not speech. In square brackets any single word is a note ([BLANK_AUDIO], [Music]); in
# round brackets or between asterisks only these are, so that a spoken aside such as "(ou seja)" stays words.
KNOWN_NOTES = {"blank_audio", "blank audio", "music", "applause", "laughter", "laughs", "silence", "noise", "inaudible",
               "cough", "coughs", "sigh", "sighs", "crosstalk", "música", "musica", "aplausos", "risos", "silêncio",
               "silencio", "ruído", "ruido", "tosse"}


def is_annotation(text):
    """A single-word non-speech note: [BLANK_AUDIO] or any [word], (applause) or *music* from KNOWN_NOTES, ♪. Kept in the
    segment's text, not a word."""
    t = text.strip()
    if re.fullmatch(r"♪+|\[[^\[\]]*\]", t):
        return True
    found = re.fullmatch(r"[(*]\s*([^()*]*?)\s*[)*]", t)
    return bool(found) and found.group(1).lower() in KNOWN_NOTES


def seconds_from_ms(ms):
    return round(ms / 1000.0, 3)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def finite(value):
    """A real number that is not NaN or an infinity (json.loads reads both of those words)."""
    return number(value) and math.isfinite(value)


def whole(value):
    """A real integer: not a bool, not a float that happens to be whole."""
    return isinstance(value, int) and not isinstance(value, bool)


JOINING_DASHES = set("-\u2013\u2014\u2026.")
NOTE_MAX_WORDS = 6


def tokens_to_words(tokens):
    """Join a segment's tokens into words. A token that starts with a space starts a word; a token without one continues the
    word before it (so does a dash or an ellipsis that has a space, which is punctuation, not a word). Control tokens are
    dropped and a whitespace-only token ends a word. Returns a list of {"text", "tokens"} in order."""
    words, boundary = [], True
    for tok in tokens:
        text = tok.get("text")
        if not isinstance(text, str) or is_special(text):
            continue
        if text.strip() == "":
            boundary = True
            continue
        spaced = text[0].isspace()
        joins = bool(words) and (not boundary and not spaced or set(text.strip()) <= JOINING_DASHES)
        if joins:
            words[-1]["text"] += text.strip()
            words[-1]["tokens"].append(tok)
        else:
            words.append({"text": text.strip(), "tokens": [tok]})
        boundary = False
    return words


def without_notes(words):
    """Drop the non-speech notes whisper writes: a word that is one ([BLANK_AUDIO], (applause), ♪), or a run of up to six
    words that starts with "[" and ends with the word that holds "]" ([ Silence ]). Only square brackets open a run: a
    spoken "(ou seja)" is words. Returns the words kept and the number of notes."""
    kept, dropped, i = [], 0, 0
    while i < len(words):
        text = words[i]["text"]
        if is_annotation(text):
            dropped, i = dropped + 1, i + 1
            continue
        end = None
        if text.startswith("[") and "]" not in text:
            end = next((j for j in range(i + 1, min(i + NOTE_MAX_WORDS, len(words))) if "]" in words[j]["text"]), None)
        if end is not None:
            dropped, i = dropped + 1, end + 1
            continue
        kept.append(words[i])
        i += 1
    return kept, dropped


def token_offsets(tok):
    """(start ms, end ms) of a token from -ojf's "offsets", or None when whisper gave it no times."""
    found = tok.get("offsets")
    if isinstance(found, dict) and number(found.get("from")) and number(found.get("to")):
        return found["from"], found["to"]
    return None


def mean_probability(tokens):
    values = [t["p"] for t in tokens if number(t.get("p")) and 0 <= t["p"] <= 1]
    return round(sum(values) / len(values), 3) if values else None


def word_times(joined, mode, seg_start, seg_end):
    """(start ms, end ms, estimated) for each word of one segment.
    word, ml1: the first timed token's start and the last timed token's end.
    dtw: the DTW start of the word's first token (centiseconds, so x10); the end is the start of the next word of the
    segment, else the end of its last timed token, else the segment's end. A word with no DTW time raises.
    A word whisper gave no times (word, ml1) lies between its neighbours and is marked estimated."""
    starts, ends = [], []
    for word in joined:
        spans = [s for s in (token_offsets(t) for t in word["tokens"]) if s]
        if mode == "dtw":
            dtw = [t["t_dtw"] * 10 for t in word["tokens"] if number(t.get("t_dtw")) and t["t_dtw"] >= 0]
            if not dtw:
                raise Refusal("failed", "whisper gave a word no DTW time: the model's DTW preset does not apply, or flash "
                                        "attention was on")
            starts.append(dtw[0])
            ends.append(spans[-1][1] if spans else seg_end)
        else:
            starts.append(spans[0][0] if spans else None)
            ends.append(spans[-1][1] if spans else None)
    if mode == "dtw":
        ends = [starts[k + 1] if k + 1 < len(starts) else ends[k] for k in range(len(starts))]
    out = []
    for k in range(len(joined)):
        if starts[k] is not None:
            out.append((starts[k], ends[k], False))
            continue
        before = next((ends[j] for j in range(k - 1, -1, -1) if ends[j] is not None), seg_start)
        after = next((starts[j] for j in range(k + 1, len(starts)) if starts[j] is not None), seg_end)
        out.append((before, after, True))
    return out


def parse_whisper(raw, mode):
    """Whisper's -ojf document -> (language, segments, words, counts): the transcript schema's words and segments.
    mode is word, ml1 or dtw. Raises Refusal("failed") for a document that is not -ojf's."""
    if not isinstance(raw, dict) or not isinstance(raw.get("transcription"), list):
        raise Refusal("failed", "whisper's output has no transcription list")
    language = raw["result"].get("language") if isinstance(raw.get("result"), dict) else None
    segments, words = [], []
    counts = {"words_without_timing": 0, "clamped_words": 0, "dropped_annotations": 0}
    for index, seg in enumerate(raw["transcription"]):
        offsets = seg.get("offsets") if isinstance(seg, dict) else None
        if not isinstance(offsets, dict) or not number(offsets.get("from")) or not number(offsets.get("to")):
            raise Refusal("failed", f"whisper's segment {index} has no times")
        seg_start, seg_end = offsets["from"], max(offsets["to"], offsets["from"])
        if not isinstance(seg.get("tokens"), list):
            raise Refusal("failed", "whisper's output has no tokens: it was not run with -ojf")
        joined, dropped = without_notes(tokens_to_words(seg["tokens"]))
        counts["dropped_annotations"] += dropped
        first = len(words)
        for word, (start, end, estimated) in zip(joined, word_times(joined, mode, seg_start, seg_end)):
            if end < start:
                end = start
                counts["clamped_words"] += 1
            entry = {"index": len(words), "text": word["text"], "start": seconds_from_ms(max(start, 0)),
                     "end": seconds_from_ms(max(end, 0)), "segment": index}
            probability = mean_probability(word["tokens"])
            if probability is not None:
                entry["probability"] = probability
            if estimated:
                entry["estimated"] = True
                counts["words_without_timing"] += 1
            words.append(entry)
        text = seg.get("text")
        segments.append({"index": index, "start": seconds_from_ms(max(seg_start, 0)), "end": seconds_from_ms(max(seg_end, 0)),
                         "text": text.strip() if isinstance(text, str) else "",
                         "first_word": first if len(words) > first else None,
                         "last_word": len(words) - 1 if len(words) > first else None})
    return language, segments, words, counts


WORD_KEYS = {"index", "text", "start", "end", "segment", "probability", "estimated"}
SEGMENT_KEYS = {"index", "start", "end", "text", "first_word", "last_word"}
DOCUMENT_KEYS = {"schema_version", "language", "duration", "words", "segments", "facts"}
FACT_KEYS = ("provider", "whisper_cpp_tag", "whisper_cpp_commit", "image_id", "cpu_arch", "cpu_flags", "model", "timestamps", "flags",
             "language_requested", "language_detected", "segment_unit", "input_duration", "wall_seconds",
             "words_without_timing", "clamped_words", "dropped_annotations")


def check_transcript(doc):
    """The constraints of transcript.schema.json, checked without a schema library. Raises Refusal("failed")."""
    def need(ok, what):
        if not ok:
            raise Refusal("failed", f"the transcript is not valid: {what}")

    need(isinstance(doc, dict) and doc.get("schema_version") == SCHEMA_VERSION, "schema_version")
    need(set(doc) == DOCUMENT_KEYS, "the top-level keys")
    need(isinstance(doc.get("language"), str) and re.fullmatch(r"[a-z]{2,3}", doc["language"]), "language")
    need(number(doc.get("duration")) and doc["duration"] >= 0, "duration")
    need(isinstance(doc.get("facts"), dict) and all(k in doc["facts"] for k in FACT_KEYS), "facts")
    words, segments = doc.get("words"), doc.get("segments")
    need(isinstance(words, list) and isinstance(segments, list), "words and segments are lists")
    for i, seg in enumerate(segments):
        need(isinstance(seg, dict) and seg.get("index") == i and set(seg) == SEGMENT_KEYS, f"segment {i} has index {i} and its keys")
        need(number(seg.get("start")) and number(seg.get("end")) and 0 <= seg["start"] <= seg["end"], f"segment {i} times")
        need(isinstance(seg.get("text"), str), f"segment {i} text")
        for key in ("first_word", "last_word"):
            need(seg.get(key) is None or (isinstance(seg[key], int) and 0 <= seg[key] < len(words)), f"segment {i} {key}")
    for i, word in enumerate(words):
        need(isinstance(word, dict) and word.get("index") == i and set(word) <= WORD_KEYS, f"word {i} has index {i} and its keys")
        need(isinstance(word.get("text"), str) and word["text"] != "", f"word {i} text")
        need(number(word.get("start")) and number(word.get("end")) and 0 <= word["start"] <= word["end"], f"word {i} times")
        need(isinstance(word.get("segment"), int) and 0 <= word["segment"] < len(segments), f"word {i} segment")
        need("probability" not in word or (number(word["probability"]) and 0 <= word["probability"] <= 1), f"word {i} probability")
        need("estimated" not in word or word["estimated"] is True, f"word {i} estimated")


def build_transcript(raw, mode, *, requested, duration, facts):
    language, segments, words, counts = parse_whisper(raw, mode)
    language = language or requested
    if not language or language == "auto":
        raise Refusal("failed", "whisper did not say which language it transcribed")
    facts = dict(facts, language_requested=requested, language_detected=language,
                 segment_unit="word" if mode == "ml1" else "sentence", **counts)
    doc = {"schema_version": SCHEMA_VERSION, "language": language, "duration": round(duration, 3),
           "words": words, "segments": segments, "facts": facts}
    check_transcript(doc)
    return doc


def clean_path(path, what):
    """A path that goes into a `docker -v` argument must hold no ':' (it separates the mount's parts) and no control
    character. Raises Refusal("usage")."""
    if ":" in path or any(ord(c) < 32 or ord(c) == 127 for c in path):
        raise Refusal("usage", f"{what} holds a ':' or a control character, which a docker mount cannot carry safely: "
                               "rename or move it")
    return path


def positive_int(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise Refusal("usage", f"{what} must be a whole number from {low} to {high}")
    return value


def default_threads():
    return max(1, min(4, os.cpu_count() or 1))   # the daemon's own CPU count then caps it (cmd_transcribe)


def cmd_transcribe(args):
    started = time.monotonic()
    mode = args.timestamps
    if mode not in TIMESTAMPS:
        raise Refusal("usage", f"--timestamps must be one of {', '.join(TIMESTAMPS)}")
    if not LANGUAGE.fullmatch(args.language or ""):
        raise Refusal("usage", "--language must be a two or three letter code in lower case (pt, en, es) or auto")
    threads = positive_int(args.threads if args.threads is not None else default_threads(), 1, MAX_THREADS, "--threads")
    timeout = positive_int(args.timeout if args.timeout is not None else DEFAULT_TIMEOUT, MIN_TIMEOUT, MAX_TIMEOUT, "--timeout")
    max_seconds = positive_int(args.max_seconds if args.max_seconds is not None else DEFAULT_MAX_SECONDS, 1,
                               MAX_MAX_SECONDS, "--max-seconds")
    entry = model_entry(args.model)
    memory_mb = positive_int(args.memory_mb if args.memory_mb is not None else entry["memory_mb"], 512, 65536, "--memory-mb")
    in_path = os.path.realpath(args.input) if args.input else ""
    if not in_path or not os.path.isfile(in_path) or os.path.getsize(in_path) == 0:
        raise Refusal("usage", "--in must be a file that exists and is not empty")
    clean_path(in_path, "--in")
    if not args.out or not args.out.endswith(".json"):
        raise Refusal("usage", "--out must be a path that ends in .json")
    out_path = os.path.abspath(args.out)
    out_parent = os.path.dirname(out_path)
    clean_path(out_parent, "the folder of --out")
    if not os.path.isdir(out_parent):
        raise Refusal("usage", f"the folder of --out does not exist: {out_parent}")
    if os.path.islink(out_path) or (os.path.exists(out_path) and not os.path.isfile(out_path)):
        raise Refusal("usage", "--out is a link or not a file: it is not overwritten")
    preset = entry.get("dtw_preset") if mode == "dtw" else None
    if mode == "dtw" and not preset:
        raise Refusal("usage", f"model {entry['name']} has no DTW preset in models.json")
    folder = clean_path(models_folder(args.models_dir), "the models folder")
    name = f"openhora-whisper-{uuid.uuid4().hex[:16]}"
    run_seconds = max(5, timeout - WHISPER_MARGIN)     # the container bounds its own tools a little under --timeout
    deadline = int(time.time()) + timeout + 60
    if args.dry_run:   # no docker call at all: the CPU clamp (docker info) is not shown here
        argv = container_argv(name, "<image id>", in_path, os.path.join(folder, entry["file"]), "<work folder>",
                              threads=threads, language=args.language, mode=mode, preset=preset, max_seconds=max_seconds,
                              memory_mb=memory_mb, cpus=threads, run_seconds=run_seconds, deadline=deadline)
        return {"dry_run": True, "command": argv, "model_sha256_pinned": entry["sha256"], "timeout_seconds": timeout}

    require_docker()
    ncpu = daemon_cpus()                                  # read once; a container cannot be given more CPUs than this
    if threads > ncpu:
        say(f"note: --threads {threads} is more than the daemon's {ncpu} CPUs; using {ncpu}")
        threads = ncpu
    _, model_path = verified_model(args.model, folder)     # the hash is compared before any container exists
    clean_path(model_path, "the model path")
    image = check_image()
    try:
        reap_containers()    # best effort: what an earlier run that was killed left behind
        reap_folders()
    except Refusal:
        pass
    work_parent = own_folders()[3]
    check_free_space(work_parent, os.path.getsize(in_path))   # after the reap above, which may have freed some
    work = tempfile.mkdtemp(prefix=WORK_PREFIX, dir=work_parent)  # 0700
    try:
        clean_path(work, "the work folder")
        argv = container_argv(name, image["id"], in_path, model_path, work, threads=threads, language=args.language,
                              mode=mode, preset=preset, max_seconds=max_seconds, memory_mb=memory_mb, cpus=threads,
                              run_seconds=run_seconds, deadline=deadline)
        began = time.monotonic()
        code, stderr, truncated = run_container(argv, name, timeout)
        wall = time.monotonic() - began
        if code == 20:
            raise Refusal("usage", f"the input is longer than --max-seconds ({max_seconds})")
        if code == 21:
            raise Refusal("usage", "the input's duration cannot be read: it is not a media file whisper's tools open")
        if code == 124:
            raise Refusal("failed", f"a tool in the container ran over its own limit of {run_seconds} s")
        if code != 0:
            raise Refusal("failed", f"the container ended with exit {code}: {stderr_summary(stderr, truncated)}")
        check_out_folder(work)
        try:
            raw_bytes = read_regular(os.path.join(work, "transcript.json"), MAX_WHISPER_JSON, "transcript.json")
        except Refusal as e:
            if "wrote no" in e.reason:
                raise Refusal("failed", f"{e.reason}; if the language hint ({args.language}) is one whisper does not know, "
                                        "try --language auto") from None
            raise
        try:
            raw = json.loads(raw_bytes.decode("utf-8", errors="replace"), strict=False)
        except ValueError:
            raise Refusal("failed", "whisper's output is not JSON") from None
        flags = whisper_flags(mode, preset, args.language, threads)
        facts = {"provider": PROVIDER_NAME, "whisper_cpp_tag": image["whisper_cpp_tag"],
                 "whisper_cpp_commit": image["whisper_cpp_commit"], "image_id": image["id"],
                 "image_definition": image["definition"], "cpu_arch": image["cpu_arch"], "cpu_flags": image["cpu_flags"],
                 "model": {"name": entry["name"], "file": entry["file"], "sha256": entry["sha256"]},
                 "timestamps": mode, "flags": flags, "threads": threads, "cpus": threads, "docker_ncpu": ncpu,
                 "memory_mb": memory_mb, "max_seconds": max_seconds, "input_bytes": os.path.getsize(in_path),
                 "input_duration": round(read_seconds(os.path.join(work, "input_duration.txt"), "input_duration.txt"), 3),
                 "wall_seconds": round(wall, 2), "created_at": utc_now()}
        duration = read_seconds(os.path.join(work, "audio_duration.txt"), "audio_duration.txt")
        doc = build_transcript(raw, mode, requested=args.language, duration=duration, facts=facts)
        doc["facts"]["total_seconds"] = round(time.monotonic() - started, 2)
        blob = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
        if len(blob.encode("utf-8")) > MAX_TRANSCRIPT_BYTES:
            raise Refusal("failed", "the transcript is larger than 5 MiB, the limit of a run copy")
        write_private_file(out_path, blob)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"ok": True, "out": out_path, "language": doc["language"], "duration": doc["duration"], "words": len(doc["words"]),
            "segments": len(doc["segments"]), "wall_seconds": doc["facts"]["wall_seconds"], "image_id": image["id"],
            "model": entry["name"], "timestamps": mode}


# --- prosody ------------------------------------------------------------------------------------------------------------------

PITCHES = ("rise", "fall", "flat", "none")
LOUDS = ("above", "at", "below")
RATES = ("fast", "normal", "slow")
PROSODY_PROVIDER = "librosa-pyin"
VERSION_PATTERN = re.compile(r"[0-9A-Za-z.+-]{1,32}")
PYTHON_VERSION_PATTERN = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,3}")
PIN_FILE = "wheel-pin.json"
_prosody_module = None
PROSODY_WORD_KEYS = ("i", "pitch", "pitch_st", "loud", "loud_db", "rate", "pause_after_ms", "emphasis")
PROSODY_DOCUMENT_KEYS = {"schema_version", "words", "facts"}
# What the container writes into facts (_prosody.py) and what the provider adds (prosody.schema.json names both).
PROSODY_CONTAINER_FACTS = ("provider", "librosa_version", "numpy_version", "python_version", "thresholds_sha256", "audio_seconds", "words",
                           "voiced_words", "unvoiced_words", "emphasis_words", "speaker_median_f0_hz", "speaker_median_loudness_dbfs",
                           "speaker_median_syllables_per_second")
PROSODY_HOST_FACTS = ("image_id", "image_definition", "cpu_arch", "input_duration", "wall_seconds", "total_seconds", "created_at")


def prosody_memory_mb(max_seconds):
    """The default memory limit of a run that accepts `max_seconds` of audio: the floor, or 512 MiB + 3 MiB for each second, whichever is more."""
    return max(PROSODY_MEMORY_MB, PROSODY_BASE_MB + PROSODY_MB_PER_SECOND * max_seconds)


def thresholds_sha256(folder=HERE):
    return sha256_file(os.path.join(folder, THRESHOLDS_FILE))


def pauses_of(transcript):
    """The pause after each word, in ms, from the transcript alone: the gap to the next word's start, never negative, 0 for the last."""
    words = transcript["words"]
    return [max(0, round((words[k + 1]["start"] - w["end"]) * 1000)) if k + 1 < len(words) else 0 for k, w in enumerate(words)]


def prosody_rules():
    """The module `_prosody.py` of this folder (the program the container runs), loaded from its file: its labelling rules are the ones the provider
    checks the output against. It imports numpy and librosa only inside the functions that measure audio, so loading it needs neither."""
    global _prosody_module
    if _prosody_module is None:
        spec = importlib.util.spec_from_file_location("openhora_transcriber_prosody_rules", os.path.join(HERE, "_prosody.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _prosody_module = module
    return _prosody_module


def pinned_version(name, folder=HERE):
    """The version of the wheel `name` that wheel-pin.json pins (the same for both architectures), read from the file, never written here."""
    with open(os.path.join(folder, PIN_FILE), encoding="utf-8") as f:
        versions = {w["version"] for w in json.load(f)["wheels"] if w["name"] == name}
    if len(versions) != 1:
        raise Refusal("failed", f"{PIN_FILE} does not pin exactly one version of {name}")
    return versions.pop()


def check_prosody(doc, transcript, thresholds_hash):
    """The constraints of prosody.schema.json, checked without a schema library, and the ones a schema cannot say: one row per word of the
    transcript in its order, the pauses equal to what the transcript gives, the counts equal to the rows. Raises Refusal("failed")."""
    def need(ok, what):
        if not ok:
            raise Refusal("failed", f"the prosody is not valid: {what}")

    def decimals(value, places):
        return finite(value) and round(value, places) == value

    need(isinstance(doc, dict) and whole(doc.get("schema_version")) and doc.get("schema_version") == PROSODY_SCHEMA_VERSION, "schema_version")
    need(set(doc) == PROSODY_DOCUMENT_KEYS, "the top-level keys")
    rows, facts = doc.get("words"), doc.get("facts")
    need(isinstance(rows, list) and len(rows) == len(transcript["words"]), "one row for each word of the transcript")
    pauses = pauses_of(transcript)
    voiced = emphasis = 0
    for k, row in enumerate(rows):
        need(isinstance(row, dict) and tuple(row) == PROSODY_WORD_KEYS, f"row {k} has its keys, in order")
        need(whole(row["i"]) and row["i"] == k, f"row {k} has the index {k}")
        need(row["pitch"] in PITCHES and row["loud"] in LOUDS and row["rate"] in RATES, f"row {k} words")
        need((row["pitch"] == "none") == (row["pitch_st"] is None), f"row {k} pitch and pitch_st agree")
        need(row["pitch_st"] is None or (decimals(row["pitch_st"], 2) and -60 <= row["pitch_st"] <= 60), f"row {k} pitch_st")
        need(decimals(row["loud_db"], 1) and -200 <= row["loud_db"] <= 200, f"row {k} loud_db")
        need(whole(row["pause_after_ms"]) and row["pause_after_ms"] == pauses[k],
             f"row {k} pause_after_ms equals the transcript's gap")
        need(isinstance(row["emphasis"], bool), f"row {k} emphasis")
        voiced += row["pitch"] != "none"
        emphasis += row["emphasis"]
    need(isinstance(facts, dict) and set(facts) == set(PROSODY_CONTAINER_FACTS) | set(PROSODY_HOST_FACTS), "the facts' keys")
    need(all(whole(facts[key]) for key in ("words", "voiced_words", "unvoiced_words", "emphasis_words")), "the facts' counts are integers")
    need(facts["words"] == len(rows) and facts["voiced_words"] == voiced and facts["unvoiced_words"] == len(rows) - voiced
         and facts["emphasis_words"] == emphasis, "the facts' counts equal the rows")
    need(facts["thresholds_sha256"] == thresholds_hash, "the thresholds the container used are this folder's")
    need(facts["provider"] == PROSODY_PROVIDER, "fact provider")
    for key, wheel in (("librosa_version", "librosa"), ("numpy_version", "numpy")):
        need(isinstance(facts[key], str) and facts[key] == pinned_version(wheel), f"fact {key} is the version the pin names")
    need(isinstance(facts["python_version"], str) and PYTHON_VERSION_PATTERN.fullmatch(facts["python_version"]) is not None, "fact python_version")
    for key in ("image_id", "image_definition", "cpu_arch", "created_at"):
        need(isinstance(facts[key], str) and 0 < len(facts[key]) <= 128, f"fact {key}")
    need(decimals(facts["audio_seconds"], 3) and 0 <= facts["audio_seconds"] < 10 ** 6, "fact audio_seconds")
    for key in ("input_duration", "wall_seconds", "total_seconds"):
        need(finite(facts[key]) and 0 <= facts[key] < 10 ** 6, f"fact {key}")
    for key, places, low, high in (("speaker_median_f0_hz", 2, 0, 20000), ("speaker_median_loudness_dbfs", 1, -200, 200),
                                   ("speaker_median_syllables_per_second", 2, 0, 1000)):
        need(facts[key] is None or (decimals(facts[key], places) and low <= facts[key] <= high), f"fact {key}")
    recompute_labels(rows, facts, transcript, need)


def recompute_labels(rows, facts, transcript, need):
    """The words of each row, recomputed from its own numbers and the thresholds file by the rules of _prosody.py (the same functions the container
    ran), so that a row cannot say `above` for a loudness of -150 dB or `emphasis` where nothing stands out. Three of the four are exact: `loud`
    (from loud_db), `rate` (from the transcript's text and times and the speaker's median in the facts; that median is rounded to 2 decimals in the
    output, so a rate is accepted when it is what the median gives anywhere in its rounding interval) and `emphasis` (from the row's pitch_st, loud
    and rate). `pitch` is not recomputed beyond its agreement with pitch_st: rise, fall and flat come from the medians of the first and the last
    third of the word's voiced frames, which are not in the output (pitch_st is the median of the whole word)."""
    rules = prosody_rules()
    th, _ = rules.load_thresholds(os.path.join(HERE, THRESHOLDS_FILE))
    language = transcript.get("language") if isinstance(transcript.get("language"), str) else ""
    median_rate = facts["speaker_median_syllables_per_second"]
    spread = [median_rate] if median_rate is None else [median_rate - 0.005, median_rate + 0.005]
    for k, (row, word) in enumerate(zip(rows, transcript["words"])):
        need(row["loud"] == rules.loud_label(row["loud_db"], th), f"row {k} loud is what loud_db gives")
        rate = rules.word_rate(word["text"], word["start"], word["end"], language, th)
        need(row["rate"] in {rules.rate_label(rate, m, th) for m in spread}, f"row {k} rate is what the transcript and the speaker's median give")
        need(row["emphasis"] == rules.is_emphasis(row["pitch_st"], row["loud"], row["rate"], th), f"row {k} emphasis is what its signals give")


def write_private_file(path, blob):
    """Write `blob` (text) to `path` (0600): a temporary file made with O_EXCL and O_NOFOLLOW, then a rename over `path`."""
    tmp = f"{path}.{uuid.uuid4().hex[:8]}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(blob)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_transcript(path):
    """The transcript at `path` after the checks of transcript.schema.json, and its bytes. Raises Refusal("usage") for a file that is
    not a transcript this provider wrote's kind: missing, a link, too large, not JSON or not valid."""
    try:
        found = os.lstat(path)
    except OSError:
        raise Refusal("usage", "--transcript must be a file that exists") from None
    if not stat.S_ISREG(found.st_mode) or found.st_size == 0 or found.st_size > MAX_TRANSCRIPT_BYTES:
        raise Refusal("usage", f"--transcript must be a regular file of at most {MAX_TRANSCRIPT_BYTES // (1024 * 1024)} MiB that is not empty")
    raw = read_regular(path, MAX_TRANSCRIPT_BYTES, "the transcript")
    try:
        doc = json.loads(raw.decode("utf-8"))
        check_transcript(doc)
    except (ValueError, UnicodeDecodeError):
        raise Refusal("usage", "--transcript is not JSON") from None
    except Refusal as e:
        raise Refusal("usage", f"--transcript is not a transcript of this provider: {e.reason}") from None
    return doc, raw


def cmd_prosody(args):
    started = time.monotonic()
    timeout = positive_int(args.timeout if args.timeout is not None else PROSODY_DEFAULT_TIMEOUT, MIN_TIMEOUT, MAX_TIMEOUT, "--timeout")
    max_seconds = positive_int(args.max_seconds if args.max_seconds is not None else DEFAULT_MAX_SECONDS, 1, MAX_MAX_SECONDS,
                               "--max-seconds")
    memory_mb = positive_int(args.memory_mb if args.memory_mb is not None else prosody_memory_mb(max_seconds), 512, 65536, "--memory-mb")
    in_path = os.path.realpath(args.input) if args.input else ""
    if not in_path or not os.path.isfile(in_path) or os.path.getsize(in_path) == 0:
        raise Refusal("usage", "--in must be a file that exists and is not empty")
    clean_path(in_path, "--in")
    if not args.transcript:
        raise Refusal("usage", "--transcript is required")
    transcript_path = clean_path(os.path.realpath(args.transcript), "--transcript")
    transcript, transcript_bytes = read_transcript(args.transcript)
    if not args.out or not args.out.endswith(".json"):
        raise Refusal("usage", "--out must be a path that ends in .json")
    out_path = os.path.abspath(args.out)
    out_parent = os.path.dirname(out_path)
    clean_path(out_parent, "the folder of --out")
    if not os.path.isdir(out_parent):
        raise Refusal("usage", f"the folder of --out does not exist: {out_parent}")
    if os.path.islink(out_path) or (os.path.exists(out_path) and not os.path.isfile(out_path)):
        raise Refusal("usage", "--out is a link or not a file: it is not overwritten")
    name = f"openhora-whisper-{uuid.uuid4().hex[:16]}"
    run_seconds = max(5, timeout - WHISPER_MARGIN)
    deadline = int(time.time()) + timeout + 60
    if args.dry_run:   # no docker call at all
        argv = prosody_container_argv(name, "<image id>", in_path, "<work folder>/transcript.json", "<work folder>", max_seconds=max_seconds,
                                      memory_mb=memory_mb, cpus=PROSODY_CPUS, run_seconds=run_seconds, deadline=deadline)
        return {"dry_run": True, "command": argv, "transcript": transcript_path, "timeout_seconds": timeout}

    require_docker()
    cpus = min(PROSODY_CPUS, daemon_cpus())
    image = check_image()
    try:
        reap_containers()
        reap_folders()
    except Refusal:
        pass
    work_parent = own_folders()[3]
    check_free_space(work_parent, os.path.getsize(in_path))
    work = tempfile.mkdtemp(prefix=WORK_PREFIX, dir=work_parent)      # /out
    given = tempfile.mkdtemp(prefix=WORK_PREFIX, dir=work_parent)     # the copy of the transcript the container reads: what was checked is what is mounted
    try:
        clean_path(work, "the work folder")
        clean_path(given, "the work folder")
        copy = os.path.join(given, "transcript.json")
        fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)   # read by a user that is not this one inside the container
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), 0o644)   # the open's mode is cut by the process umask: set it, so another user can read the copy whatever the umask
            f.write(transcript_bytes)
        os.chmod(given, 0o755)
        argv = prosody_container_argv(name, image["id"], in_path, copy, work, max_seconds=max_seconds, memory_mb=memory_mb, cpus=cpus,
                                      run_seconds=run_seconds, deadline=deadline)
        began = time.monotonic()
        code, stderr, truncated = run_container(argv, name, timeout)
        wall = time.monotonic() - began
        if code == 20:
            raise Refusal("usage", f"the input is longer than --max-seconds ({max_seconds})")
        if code == 21:
            raise Refusal("usage", "the input's duration cannot be read: it is not a media file the tools open")
        if code == 124:
            raise Refusal("failed", f"a tool in the container ran over its own limit of {run_seconds} s")
        if code != 0:
            raise Refusal("failed", f"the container ended with exit {code}: {stderr_summary(stderr, truncated)}")
        check_out_folder(work)
        raw_bytes = read_regular(os.path.join(work, PROSODY_FILE), MAX_PROSODY_JSON, PROSODY_FILE)
        try:
            doc = json.loads(raw_bytes.decode("utf-8", errors="replace"), strict=False)
        except ValueError:
            raise Refusal("failed", "the container's prosody output is not JSON") from None
        if not isinstance(doc, dict) or not isinstance(doc.get("facts"), dict):
            raise Refusal("failed", "the prosody is not valid: no facts")
        doc["facts"].update(image_id=image["id"], image_definition=image["definition"], cpu_arch=image["cpu_arch"],
                            input_duration=round(read_seconds(os.path.join(work, "input_duration.txt"), "input_duration.txt"), 3),
                            wall_seconds=round(wall, 2), total_seconds=0, created_at=utc_now())
        doc["facts"]["total_seconds"] = round(time.monotonic() - started, 2)
        check_prosody(doc, transcript, thresholds_sha256())
        blob = json.dumps(doc, ensure_ascii=False, indent=None, separators=(",", ":")) + "\n"
        if len(blob.encode("utf-8")) > MAX_PROSODY_BYTES:
            raise Refusal("failed", "the prosody is larger than 16 MiB")
        write_private_file(out_path, blob)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(given, ignore_errors=True)
    facts = doc["facts"]
    return {"ok": True, "out": out_path, "words": facts["words"], "voiced_words": facts["voiced_words"],
            "emphasis_words": facts["emphasis_words"], "wall_seconds": facts["wall_seconds"], "image_id": image["id"]}


# --- command line -------------------------------------------------------------------------------------------------------


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="ready or not (exit 0, or 3 with the reason on stderr)")
    p.add_argument("--model", help="with --check: also check this model's file against its pinned sha256")
    p.add_argument("--models-dir", help="the folder of the model files (default: <state>/transcriber/models)")
    sub = p.add_subparsers(dest="verb")
    m = sub.add_parser("models", help="the pinned models and whether their files are present")
    m.add_argument("--models-dir", default=argparse.SUPPRESS)
    sub.add_parser("reap", help="remove containers and work folders a killed run left behind")
    b = sub.add_parser("build", help="build the image (needs --confirmed)")
    b.add_argument("--confirmed", action="store_true")
    b.add_argument("--dry-run", action="store_true")
    t = sub.add_parser("transcribe", help="transcribe one file")
    t.add_argument("--in", dest="input", required=True)
    t.add_argument("--model", required=True, default=argparse.SUPPRESS)
    t.add_argument("--language", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--timestamps", default="word", choices=TIMESTAMPS)
    t.add_argument("--timeout", type=int)
    t.add_argument("--threads", type=int)
    t.add_argument("--max-seconds", dest="max_seconds", type=int)
    t.add_argument("--memory-mb", dest="memory_mb", type=int)
    t.add_argument("--models-dir", default=argparse.SUPPRESS)
    t.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("prosody", help="how each word of a transcript was spoken: pitch, loudness, rate, pause, emphasis")
    r.add_argument("--in", dest="input", required=True)
    r.add_argument("--transcript", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--timeout", type=int)
    r.add_argument("--max-seconds", dest="max_seconds", type=int)
    r.add_argument("--memory-mb", dest="memory_mb", type=int)
    r.add_argument("--dry-run", action="store_true")
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.check == bool(args.verb):
            raise Refusal("usage", "give --check or one verb (models, build, reap, transcribe, prosody). See --help.")
        if args.check:
            result = cmd_check(args)
        else:
            result = {"models": cmd_models, "build": cmd_build, "reap": cmd_reap, "transcribe": cmd_transcribe,
                      "prosody": cmd_prosody}[args.verb](args)
    except Refusal as e:
        say(f"error: {e.reason}")
        return KINDS[e.kind]
    except Exception as e:   # a closed code, never the exception's text or a traceback: either could quote the input's words
        say(f"error: unexpected failure (code internal-{e.__class__.__name__}); its detail is not printed")
        return EXIT_FAILED
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
