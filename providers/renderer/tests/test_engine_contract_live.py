"""The engine contract (V3c) in real containers: the synthetic inputs through the renderer engine, the contract's assertions (the HyperFrames
engine's legs were retired in PF-b). Never builds, no network, no real recording: the recordings are test patterns that the common image's own ffmpeg makes, each carrying its own frame number as a
band of black and white cells at the top of the picture (contract_kit), so what every output frame is can be read from the pixels.

Gated by the variable of the image, as the other live files are (the parameter of the engine is skipped without it):

    OPENHORA_STATE_DIR=<folder> WB_RENDERER_DOCKER_TESTS=1 \\
    uv run --with pytest==9.1.1 pytest -q providers/renderer/tests/test_engine_contract_live.py

with no `-n`. The build comes first, into the same folder (the `build` verb of the host).

Two kinds of leg. The functional legs (F1-F18, short inputs) run in CI's docker jobs and on a person's machine. The long legs (M1, M2, M4, M5, M7,
`test_long_*`) take a long run or the real size, so they run only with `WB_ENGINE_LONG_LEGS=1`, one after another, on any machine whose Docker daemon has
4 CPUs or more, and write the committed report when `WB_ENGINE_REPORT=<a new file>` is set (a file that exists is refused):

    ... WB_ENGINE_LONG_LEGS=1 WB_ENGINE_REPORT=<folder>/engine-contract-<date>-<arch>.json pytest -q <this file> -k long_

The core counts they compare follow the daemon (`core_pairs`): 4 and 8 with 8 CPUs or more, 2 and 4 from 4 to 7. M2 never runs at 2, so from 4 to 7 it
runs once, at 4: it proves the limits and the frames there, not that two core counts give the same bytes. The report's runs name the counts that ran.

Memory in the report is what `docker stats` reports once a second (usage less the inactive file cache on cgroup v2) and the OOM kills `docker
events` counts. A new report is schema 2 (the one engine); the two committed reports are schema 1 and are never edited.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

import renderer_kit as K
import contract_kit as C
import hf_second_kit as S
import hf_port_kit as PK
import _docker as D
import _edl
import _media

FFMPEG_ON = os.environ.get("WB_RENDERER_DOCKER_TESTS") == "1"
LONG_ON = os.environ.get("WB_ENGINE_LONG_LEGS") == "1"
REPORT_PATH = os.environ.get("WB_ENGINE_REPORT")
REAL_STATE_DIR = os.environ.get("OPENHORA_STATE_DIR")
HOSTS = {"ffmpeg": str(K.HOST)}
ENV_VARIABLE = {"ffmpeg": "WB_RENDERER_DOCKER_TESTS"}
CAPS = {"ffmpeg": FFMPEG_ON}
LABELS = ("org.openhora.renderer=1",)
SAMPLED_CAP_MIB = 5530                          # 90 percent of the 6144 MiB memory limit: stop rule 4
LIMIT_CODES = ("render_timeout", "no_space", "intermediate_too_large")
LIVE_LEGS = {}                                  # leg name -> the engines it runs on (the offline test reads it)
BOTH = ("ffmpeg",)


def legs(name: str, engines=BOTH):
    """The parametrisation of one leg over its engines (the one, `ffmpeg`, so that the ids and `-k` stay); an engine is skipped without its image's variable."""
    LIVE_LEGS[name] = tuple(engines)
    params = [pytest.param(e, marks=pytest.mark.skipif(not CAPS[e], reason="real containers: set %s=1 (the images must be built and recorded first)" % ENV_VARIABLE[e]))
              for e in engines]
    return pytest.mark.parametrize("engine", params)


long_only = pytest.mark.skipif(not LONG_ON, reason="a long leg: set WB_ENGINE_LONG_LEGS=1")


# ---------------------------------------------------------------- docker and the host's verbs

def parse(text: str):
    try:
        return json.loads(text) if text.strip() else None
    except ValueError:
        return None


def host(engine, *args, timeout=2400, env=None):
    done = subprocess.run([sys.executable, HOSTS[engine], *map(str, args)], capture_output=True, text=True, timeout=timeout, env=env)
    return done.returncode, parse(done.stdout), done.stderr


def code_of(out, err: str):
    """The closed code of a refusal: from the JSON the host printed, else from the first line of its stderr (`refused: <code> <field>`)."""
    if isinstance(out, dict) and isinstance(out.get("code"), str):
        return out["code"]
    m = re.match(r"refused: (\S+)", err or "")
    return m.group(1) if m else None


def in_image(image, args, folder, mode="rw", entrypoint="ffmpeg", timeout=1800, stream="stdout"):
    """One command of the image's own tools, with no network, on a folder mounted at /out. Returns its stdout, or its stderr with stream="stderr"."""
    argv = ["docker", "run", "--rm", "--network", "none", "--entrypoint", entrypoint, "-v", "%s:/out:%s" % (folder, mode)]
    if sys.platform.startswith("linux"):
        argv += ["--user", "%d:%d" % (os.getuid(), os.getgid())]
    done = subprocess.run([*argv, image["id"], *args], capture_output=True, text=True, timeout=timeout)
    assert done.returncode == 0, done.stderr[-2000:]
    return done.stderr if stream == "stderr" else done.stdout


def docker_info(fmt: str) -> str:
    done = subprocess.run(["docker", "info", "--format", fmt], capture_output=True, text=True, timeout=60)
    return done.stdout.strip() if done.returncode == 0 else ""


def leftovers():
    found = []
    for label in LABELS:
        done = subprocess.run(["docker", "ps", "-a", "-q", "--filter", "label=" + label], capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        found += done.stdout.split()
    return found


def run_folders():
    root = Path(D.work_root())
    return [p.name for p in root.iterdir() if p.name.startswith(D.JOB_PREFIX)] if root.is_dir() else []


def assert_clean(out_dir=None, passed=False):
    """C11: a refusal leaves nothing (no file in its out folder, no container, no job folder); every run, passed or not, leaves no container and no run folder."""
    if not passed and out_dir is not None:
        assert not Path(out_dir).exists() or list(Path(out_dir).iterdir()) == [], "a refused render left files in %s" % out_dir
    assert leftovers() == [] and run_folders() == []


# ---------------------------------------------------------------- the lab: images, recordings, documents, renders

@pytest.fixture(autouse=True)
def real_state(monkeypatch):
    """A conftest fixture of function scope points OPENHORA_STATE_DIR at a temporary folder before every test, so the person's folder is put back here,
    for every test (the variable is read at import, above, and never inside a function: inside one it would be that temporary folder). A
    module-scoped fixture cannot do this: the lab and its host subprocesses read the state during the test, not when the lab is made."""
    if not REAL_STATE_DIR:
        pytest.fail("the builds and the tests must share one OPENHORA_STATE_DIR: set it to the same folder for the two image builds and for pytest")
    monkeypatch.setenv("OPENHORA_STATE_DIR", REAL_STATE_DIR)


def fresh(path: Path) -> Path:
    """An empty folder at `path`: what a failed earlier attempt left there is removed, so one failure reports itself once and does not cascade."""
    if path.exists():
        shutil.rmtree(str(path))
    path.mkdir(parents=True)
    return path


class Render:
    def __init__(self, rc, out, err, wall, out_dir, seconds_started, memory=None):
        self.rc, self.out, self.err, self.wall, self.out_dir = rc, out, err, wall, out_dir
        self.code = None if rc == 0 else code_of(out, err)
        self.memory = memory


class Lab:
    """The images found, a folder, and what the legs share: recordings (made once each), documents (made by the host's verbs), renders (cached by tag)."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.common = D.check_image()
        self.cache = {}
        self.counter = 0
        self.platform = json.loads(K.INSTAGRAM.read_text())

    def need(self, engine):
        """The engine's image is the common image, checked when the lab was made (an image that is not ready is a failure, not a skip)."""
        return self

    def cached(self, key, make):
        if key not in self.cache:
            self.cache[key] = make()
        return self.cache[key]

    def runner(self, mode="ro"):
        return lambda args, folder: in_image(self.common, args, folder, mode=mode)

    def recording(self, name: str, transcript: dict) -> Path:
        def make():
            folder = fresh(self.folder / ("media-" + name))
            in_image(self.common, C.source_args(transcript, "/out/in.mp4"), folder)
            assert (folder / "in.mp4").stat().st_size > 0
            return folder / "in.mp4"
        return self.cached(("recording", name), make)

    def long_recording(self) -> Path:
        def make():
            folder = fresh(self.folder / "media-long")
            in_image(self.common, C.long_recording_args("/out/long.mp4"), folder)
            return folder / "long.mp4"
        return self.cached(("recording", "long"), make)

    def band(self, path: Path) -> list:
        """The frame number of every frame of a video, read from its band, by one command in the common image."""
        self.counter += 1
        folder = fresh(self.folder / ("band-%d" % self.counter))
        shutil.copy(str(path), str(folder / "v.mp4"))
        in_image(self.common, C.band_read_args("/out/v.mp4", "/out/band.raw"), folder)
        return C.read_band((folder / "band.raw").read_bytes())

    def documents(self, name, recording: Path, transcript: dict, post: str, base_flags=()):
        """(edl file, beats file, edit list) made by the host's `analyse`, `base` and `align` on `recording`."""
        def make():
            d = fresh(self.folder / ("docs-" + name))
            (d / "post.md").write_text(post, encoding="utf-8")
            tfile = K.write_json(d / "transcript.json", transcript)
            assert host("ffmpeg", "analyse", "--in", recording, "--out", d / "analysis.json")[0] == 0
            rc, out, err = host("ffmpeg", "base", "--transcript", tfile, "--analysis", d / "analysis.json", "--out", d / "edl.json", *base_flags)
            assert rc == 0, err
            rc, out, err = host("ffmpeg", "align", "--post", d / "post.md", "--transcript", tfile, "--checker", K.CHECKER, "--vocabulary", K.VOCABULARY,
                                "--out", d / "beats.json")
            assert rc == 0, err
            return d / "edl.json", d / "beats.json", json.loads((d / "edl.json").read_text())
        return self.cached(("docs", name), make)

    def render(self, engine, tag, recording, edl, beats, cpus=4, cpuset="0-3", blocks=None, memory=False, timeout=3600, passed_ok=True, assets=None, extra_env=None, audio=None):
        """One render through the engine's host, the way a person runs it. `blocks` is a test blocks folder (RENDERER_TEST=1); the
        committed blocks otherwise. `memory` samples the containers and counts OOM kills. Leaves nothing: the run is checked clean before it returns."""
        self.need(engine)
        env = dict(os.environ)
        if blocks is not None:
            env.update(RENDERER_TEST="1", RENDERER_BLOCKS_DIR=str(blocks))
        env.update(extra_env or {})
        out_dir = self.folder / ("out-" + tag)
        args = ["render", "--edl", edl, "--beats", beats, "--in", recording, "--out", out_dir, "--platform-file", K.INSTAGRAM, "--vocabulary", K.VOCABULARY,
                "--cpus", cpus, "--cpuset", cpuset]
        args += ["--jobs", 2]
        for slot, picture in sorted((assets or {}).items()):
            args += ["--asset", "%s=%s" % (slot, picture)]
        for item, (path, digest) in sorted((audio or {}).items()):          # the sound library's files, as `audio-normalise` wrote them
            args += ["--audio", "%s=%s" % (item, path), "--audio-sha256", "%s=%s" % (item, digest)]
        figures, started = None, time.monotonic()
        if memory:
            with C.Sampler() as sampler:
                rc, out, err = host(engine, *args, timeout=timeout, env=env)
            wall = time.monotonic() - started
            try:
                ooms = C.count_oom(subprocess.run, sampler.started, int(time.time()) + 1)
            except (RuntimeError, OSError, subprocess.SubprocessError):
                ooms = None
            figures = dict(sampler.figures(), oom_events=ooms)
        else:
            rc, out, err = host(engine, *args, timeout=timeout, env=env)
            wall = time.monotonic() - started
        result = Render(rc, out, err, wall, out_dir, started, figures)
        assert_clean(out_dir, passed=rc == 0)
        return result

    def f1(self, engine, label):
        """The F1 inputs through `engine` at the cpus of `label` (a: 4 cores, b: the same again, c: 2 cores), cached: F1 and F3 share the renders."""
        settings = {"a": (4, "0-3"), "b": (4, "0-3"), "c": (2, "0-1")}[label]
        rec, edl, beats, doc = self.short()
        return self.cached(("f1", engine, label), lambda: self.render(engine, "f1-%s-%s" % (engine, label), rec, edl, beats, *settings))

    def short(self):
        """(recording, edl file, beats file, edit list) of the F1 inputs: the short case, the zoom of the base, the post of four overlays."""
        transcript = C.short_transcript()
        rec = self.recording("short", transcript)
        edl, beats, doc = self.documents("short", rec, transcript, K.HF_POST)
        return rec, edl, beats, doc

    def plain(self):
        """The F2 inputs: the same recording, no zoom and no push-in, beats with no overlay (captions only)."""
        transcript = C.short_transcript()
        rec = self.recording("short", transcript)
        edl, beats, doc = self.documents("plain", rec, transcript, C.PLAIN_POST, ("--zoom", "none", "--push-in", "0"))
        return rec, edl, beats, doc


CUTAWAY_POST = """# Post: Money habits with a cutaway (a fictional fixture)

- Owner: mkt-social-copy
- Status: draft
- Network: instagram
- Format: reel

```script
beat: 1
line: Hey, quick story about money.
on-screen: Money story
preset: keyword
icon: coin

beat: 2
line: Here is what my dashboard looked like.
on-screen: My dashboard
preset: cutaway
asset: a screenshot of the budgeting dashboard
fit: cover

beat: 3
line: Last year I tracked every expense for ninety days.
```

```post
Money habits. What would you track first?
```
"""
CUTAWAY_SENTENCES = [K.SENTENCES[0], K.SENTENCES[6], K.SENTENCES[1]]


def cutaway_picture(folder: Path) -> Path:
    """A landscape picture of two flat colours, made with zlib (never a real picture): the cutaway draws it in the glass layout."""
    import struct
    import zlib

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    w, h = 1200, 675
    row = b"\x00" + bytes((200, 40, 40)) * (w // 2) + bytes((40, 60, 200)) * (w - w // 2)
    path = folder / "cutaway.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(row * h, 9)) + chunk(b"IEND", b""))
    return path


def cutaway_leg(lab, engine, label, cpus, cpuset):
    """The cutaway case through `engine` at `cpus`, cached: a post with one cutaway beat (slot beat2) and its picture."""
    transcript = K.build_transcript(CUTAWAY_SENTENCES)

    def make():
        rec = lab.recording("cutaway", transcript)
        edl, beats, doc = lab.documents("cutaway", rec, transcript, CUTAWAY_POST)
        picture = cutaway_picture(lab.folder)
        return lab.render(engine, "cutaway-%s-%s" % (engine, label), rec, edl, beats, cpus, cpuset, assets={"beat2": picture})
    return lab.cached(("cutaway", engine, label), make)


LABS = []                                       # the one lab of the session: made inside the first test that needs it, with the person's state folder in place


@pytest.fixture
def lab(real_state, tmp_path_factory):
    if not LABS:
        LABS.append(Lab(tmp_path_factory.mktemp("engine-contract")))
    return LABS[0]


# ---------------------------------------------------------------- F1 shape

def check_shape(lab, engine, run, edl_doc):
    assert run.rc == 0, (run.out, run.err[-2000:])
    out = run.out
    assert out["verified"] is True
    path = Path(out["path"])
    assert path.is_file() and path.name == "render-%s.mp4" % out["sha256"][:12] and stat.S_IMODE(path.stat().st_mode) == 0o400
    o = out["output"]
    assert (o["width"], o["height"]) == (1080, 1920) and o["fps"] == edl_doc["fps"]
    assert int(o["frames"]) == edl_doc["out_frames"], (o["frames"], edl_doc["out_frames"])
    assert o["audio_codec"] == "aac"                                              # C3: the audio is kept
    assert o["color"] == ["bt709", "bt709", "bt709", "tv"] and o["faststart"] is True
    assert out["bytes"] <= _media.byte_limit(lab.platform)


@legs("F1")
def test_f1_the_output_is_named_by_its_hash_read_only_the_platforms_shape_and_has_audio(engine, lab):
    lab.need(engine)
    rec, edl, beats, doc = lab.short()
    run = lab.f1(engine, "a")
    check_shape(lab, engine, run, doc)


# ---------------------------------------------------------------- F2 frames

@legs("F2")
def test_f2_every_output_frame_is_the_source_frame_the_kept_ranges_name(engine, lab):
    lab.need(engine)
    rec, edl_file, beats, doc = lab.plain()
    source = lab.band(rec)
    assert len(source) >= int(doc["source"]["duration"] * doc["fps"]) - 1 and source == list(range(len(source))), "the band cannot be read from the source itself"
    run = lab.render(engine, "f2-" + engine, rec, edl_file, beats)
    check_shape(lab, engine, run, doc)
    got = lab.band(Path(run.out["path"]))
    verdict = C.compare_frames(doc, got)
    assert verdict["frames"] == doc["out_frames"] and verdict["bad"] == 0, "the edit list is not what is drawn on %s: %s" % (engine, verdict)


# ---------------------------------------------------------------- F3 repeat

@legs("F3")
def test_f3_the_same_input_gives_one_sha256_twice_and_at_two_cpus(engine, lab):
    lab.need(engine)
    runs = [lab.f1(engine, label) for label in ("a", "b", "c")]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    shas = [r.out["sha256"] for r in runs]
    if len(set(shas)) != 1:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4 a", "4 b", "2"), runs)]
        pytest.fail("the render is not independent of the cpu count: %s" % json.dumps(
            {"stages": C.stage_report([(l, r.out) for l, r in zip(("4 a", "4 b", "2"), runs)], runs[0].out.get("beats_drawn") or []), "decoded": C.mismatch_report(lab.runner(), listed)}, indent=1))


@legs("F9")
def test_f9_the_cutaway_case_is_one_sha256_at_four_and_at_two_cpus(engine, lab):
    lab.need(engine)
    runs = [cutaway_leg(lab, engine, "a", 4, "0-3"), cutaway_leg(lab, engine, "b", 2, "0-1")]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    assert runs[0].out["sha256"] == runs[1].out["sha256"], [r.out["sha256"] for r in runs]


# ---------------------------------------------------------------- F12 transitions at joins (P1a, C5)

TRANSITION_KINDS_F12 = ("glitch", "bloom", "zoom_blur", "blur_to_card", "dip")


def with_transitions(lab, beats_file: Path, name: str, rows: list) -> Path:
    """A copy of the beats file with `transitions` set to `rows`."""
    doc = json.loads(Path(beats_file).read_text())
    doc["transitions"] = rows
    return K.write_json(lab.folder / name, doc)


@legs("F12", ("ffmpeg",))
def test_f12_the_transitions_are_drawn_twice_identically_and_the_speaker_changes_only_where_the_edit_list_says(engine, lab):
    """P1a, C5. One transition of each ffmpeg kind at five spread words of the F2 inputs (no zoom, so the band is read exactly), and one `glitch` on the beat of the
    cutaway case. Each is rendered at 4 and at 2 cpus: one sha256 (C9). The answer's `transitions_drawn` is what `_edl.resolve_transitions` makes of the rows, and
    the band of every output frame outside the frames of the rows is the source frame the kept ranges name (the frames inside are drawn on). The offline test of
    `test_transitions_compose.py` proves the same on every frame's md5 on the host's ffmpeg; this leg is the image's ffmpeg 5.1."""
    lab.need(engine)
    rec, edl_file, beats_file, doc = lab.plain()
    words = doc["words"]
    rows = [{"id": "t%d" % (k + 1), "kind": kind, "word": words[len(words) * (k + 1) // 6]["index"]} for k, kind in enumerate(TRANSITION_KINDS_F12)]
    beats = with_transitions(lab, beats_file, "beats-f12.json", rows)
    runs = [lab.render(engine, "f12-a-" + engine, rec, edl_file, beats, 4, "0-3"), lab.render(engine, "f12-b-" + engine, rec, edl_file, beats, 2, "0-1")]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    if runs[0].out["sha256"] != runs[1].out["sha256"]:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4", "2"), runs)]
        pytest.fail("a transition is not independent of the cpu count: %s" % json.dumps(C.mismatch_report(lab.runner(), listed), indent=1))
    from _vocab import load_data
    kept, dropped = _edl.resolve_transitions(doc, {"transitions": rows}, [], load_data())
    assert dropped == [] and [(t["id"], t["kind"], t["start_frame"], t["end_frame"]) for t in kept] == \
        [(r["id"], r["kind"], r["start_frame"], r["end_frame"]) for r in runs[0].out["transitions_drawn"]] == \
        [(r["id"], r["kind"], r["start_frame"], r["end_frame"]) for r in runs[1].out["transitions_drawn"]]
    inside = {f for t in kept for f, _ in t["frames"]}
    got, want = lab.band(Path(runs[0].out["path"])), C.expected_sources(doc["kept"])
    assert len(got) == doc["out_frames"] and inside
    assert [f for f in range(len(got)) if f not in inside and got[f] != want[f]] == []

    transcript = K.build_transcript(CUTAWAY_SENTENCES)
    crec = lab.recording("cutaway", transcript)
    cedl, cbeats, cdoc = lab.documents("cutaway", crec, transcript, CUTAWAY_POST)
    layout = next(e for e in json.loads(Path(cbeats).read_text())["layouts"] if e["preset"] == "cutaway")
    cwith = with_transitions(lab, cbeats, "beats-f12-cutaway.json", [{"id": "t1", "kind": "glitch", "beat": layout["id"]}])
    picture = cutaway_picture(lab.folder)
    cruns = [lab.render(engine, "f12-c-" + engine, crec, cedl, cwith, 4, "0-3", assets={"beat2": picture}),
             lab.render(engine, "f12-d-" + engine, crec, cedl, cwith, 2, "0-1", assets={"beat2": picture})]
    for run in cruns:
        assert run.rc == 0, (run.out, run.err[-2000:])
        assert [t["kind"] for t in run.out["transitions_drawn"]] == ["glitch"]
    assert cruns[0].out["sha256"] == cruns[1].out["sha256"], [r.out["sha256"] for r in cruns]


# ---------------------------------------------------------------- F14 the carousel over the blurred shot and the picture card over the sharp one (P4b, P4c, P4d, C5)

CAROUSEL_SLOTS = {"asset": "beat2", "asset2": "beat2-asset2", "asset3": "beat2-asset3"}


def with_cards(lab, beats_file: Path, edl: dict, name: str) -> Path:
    """A copy of the cutaway case's beats file whose one layout is a `carousel` (three pictures, motion ring, backdrop blur) on the same words, and a `focus_card` (stamp x; no backdrop:
    since P4c the card draws over the sharp shot) on the words after it, with a slot for each picture."""
    doc = json.loads(Path(beats_file).read_text())
    (layout,) = [e for e in doc["layouts"] if e["preset"] == "cutaway"]
    later = [w["index"] for w in edl["words"] if w["index"] > layout["word_to"]]
    assert len(later) >= 6, "the case has too few words after the cutaway for a second card"
    slot = next(r for r in doc["slots"] if r["slot"] == layout["params"]["asset"])
    layout["preset"], layout["params"] = "carousel", dict(CAROUSEL_SLOTS, motion="ring", backdrop="blur")
    doc["slots"] = [r for r in doc["slots"] if r is not slot] + [dict(slot, slot=CAROUSEL_SLOTS[k], param=k, type="image") for k in CAROUSEL_SLOTS]
    second = {"id": "a9", "beat": 3, "preset": "focus_card", "params": {"asset": "beat3-card", "stamp": "x"}, "word_from": later[0], "word_to": later[-1], "score": 1.0}
    doc["layouts"].append(second)
    doc["slots"].append(dict(slot, slot="beat3-card", beat=3, param="asset", type="image"))
    return K.write_json(lab.folder / name, doc)


@legs("F14", ("ffmpeg",))
def test_f14_the_carousel_over_the_blurred_shot_and_the_card_over_the_sharp_one_are_one_sha256_at_four_and_at_two_cpus_and_the_speaker_changes_only_where_the_edit_list_says(engine, lab):
    """P4b, P4c, P4d, C5. The cutaway case with its layout turned into a `carousel` (three of the contract kit's pictures, `ring`, backdrop `blur`) and a `focus_card` (stamp x) on the
    words after it, rendered at 4 and at 2 cpus: one sha256 (C9). The answer's `blurs_drawn` is what `_edl.resolve_timeline` makes of the beats (the carousel's span alone: the card
    takes no backdrop), both are in `beats_drawn` with their blocks, and the band of every output frame outside the two beats' spans is the source frame the kept ranges name
    (the frames inside are drawn on); a frame inside the blurred span differs from its source frame. The offline test of `test_backdrop_compose.py` proves the blur on every frame's md5
    on the host's ffmpeg; this leg is the image's ffmpeg 5.1."""
    lab.need(engine)
    transcript = K.build_transcript(CUTAWAY_SENTENCES)
    rec = lab.recording("cutaway", transcript)
    edl_file, beats_file, doc = lab.documents("cutaway-nozoom", rec, transcript, CUTAWAY_POST, ("--zoom", "none", "--push-in", "0"))      # no zoom: a zoomed range scales the band, so frames outside the span could not be read exactly
    assert C.unzoomed_ranges(doc) == list(range(len(doc["kept"])))
    beats = with_cards(lab, beats_file, doc, "beats-f14.json")
    picture = cutaway_picture(lab.folder)
    assets = {slot: picture for slot in list(CAROUSEL_SLOTS.values()) + ["beat3-card"]}
    runs = [lab.render(engine, "f14-a-" + engine, rec, edl_file, beats, 4, "0-3", assets=assets),
            lab.render(engine, "f14-b-" + engine, rec, edl_file, beats, 2, "0-1", assets=assets)]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    if runs[0].out["sha256"] != runs[1].out["sha256"]:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4", "2"), runs)]
        pytest.fail("the carousel over the blurred shot is not independent of the cpu count: %s" % json.dumps(C.mismatch_report(lab.runner(), listed), indent=1))
    from _vocab import load_data, load_vocabulary
    timeline = _edl.resolve_timeline(doc, json.loads(Path(beats).read_text()), load_vocabulary(str(K.VOCABULARY)), load_data())
    want_rows = [(r["id"], r["start_frame"], r["end_frame"]) for r in timeline["blurs"]]
    carousel = [b for b in timeline["beats"] if b["preset"] == "carousel"]
    assert len(carousel) == 1 and want_rows == [(carousel[0]["id"], carousel[0]["start_frame"], carousel[0]["end_frame"])]          # the card has no backdrop: one blurred span, the carousel's
    assert want_rows and [(r["id"], r["start_frame"], r["end_frame"]) for r in runs[0].out["blurs_drawn"]] == want_rows == \
        [(r["id"], r["start_frame"], r["end_frame"]) for r in runs[1].out["blurs_drawn"]]
    drawn = [(b["preset"], b["block"]) for b in runs[0].out["beats_drawn"] if b["preset"] in ("carousel", "focus_card")]
    assert sorted(drawn) == [("carousel", "oh:carousel"), ("focus_card", "oh:focus-card")]
    spans = [b for b in timeline["beats"] if b["preset"] in ("carousel", "focus_card")]
    inside = {f for b in spans for f in range(b["start_frame"], b["end_frame"])}
    blurred = {f for _, a, b in want_rows for f in range(a, b)}
    got, want = lab.band(Path(runs[0].out["path"])), C.expected_sources(doc["kept"])
    assert len(got) == doc["out_frames"] and inside and blurred <= inside
    assert [f for f in range(len(got)) if f not in inside and got[f] != want[f]] == []
    assert any(got[f] != want[f] for f in blurred)          # the speaker's shot is blurred over the carousel's span


# ---------------------------------------------------------------- F17 the looks: a video look, a span with another look and a followed picture (VQ-P10a, C5)

def with_looks(lab, beats_file: Path, edl: dict, doc_name: str, video=True) -> tuple:
    """(edit list file, beats file) of the cutaway case with the video's look `warm-cinematic` (when `video`), a span `g1` of `mono-clean` on the cutaway's words, and the cutaway's picture followed.
    Without `video` the edit list has no look of its own: only `g1` grades the speaker's shot."""
    beats = json.loads(Path(beats_file).read_text())
    (layout,) = [e for e in beats["layouts"] if e["preset"] == "cutaway"]
    beats["lut_grades"] = [{"id": "g1", "look": "mono-clean", "word_from": layout["word_from"], "word_to": layout["word_to"]}]
    for row in beats["slots"]:
        if row["slot"] == layout["params"]["asset"]:
            row["lut_follow"] = True
    doc = dict(edl, lut_grade={"look": "warm-cinematic"}) if video else dict(edl)
    return K.write_json(lab.folder / ("edl-" + doc_name), doc), K.write_json(lab.folder / ("beats-" + doc_name), beats)


def graded_in_image(image, folder: Path, source: Path, look: str, slot: str, size) -> str:
    """The sha256 of the picture pass run by the image's own ffmpeg on the host's own cube (`_lut_grade.write_files`) and `_media.picture_grade_argv`: the bytes F17 compares the answer with."""
    import _lut_grade
    import _media
    from _vocab import load_data
    work = fresh(Path(folder) / ("pass-" + slot))
    (work / "assets").mkdir()
    (work / "lut_src").mkdir()
    shutil.copy(str(source), str(work / "lut_src" / (slot + ".png")))
    _lut_grade.write_files(str(work), load_data()["lut_grades"], [look], size, [])
    argv = _media.picture_grade_argv("ffmpeg", "lut_src/%s.png" % slot, "png", _lut_grade.cube_name(look), "assets/%s.png" % slot)
    user = ["--user", "%d:%d" % (os.getuid(), os.getgid())] if sys.platform.startswith("linux") else []      # as `in_image`: the image's own user could not write the folder
    done = subprocess.run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "ffmpeg", "-w", "/out", *user, "-v", "%s:/out:rw" % work, image["id"], *argv[1:]],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    return hashlib.sha256((work / "assets" / (slot + ".png")).read_bytes()).hexdigest()


@legs("F17", ("ffmpeg",))
def test_f17_the_looks_are_one_sha256_at_four_and_at_two_cpus_name_their_spans_and_hashes_and_change_the_picture_only_where_the_rows_say(engine, lab):
    """VQ-P10a, C5. The cutaway case with a video look, a span of another look on the cutaway's words and the cutaway's picture followed (so the picture pass runs in the image),
    rendered at 4 and at 2 cpus: one sha256 (C9). The answer's `lut_grades_drawn` is what `_edl.resolve_lut_grades` makes of the documents, and the picture's row holds `sha256` (the
    graded file) and `source_sha256`; the first equals what the image's own ffmpeg makes of the source with the host's cube (`_lut_grade`), the second is the source's. `lut_files` is the
    sha256 of the host's own cubes and masks. The same case without a look draws a different video, and a render with only `g1` is checked two ways (C5). The band
    (`lab.band` against `C.expected_sources`, as F12 reads it) proves that no frame outside g1's rows and the frames a beat or a transition is drawn on (the answer's `beats_drawn` and `transitions_drawn`: on those the band is hidden, as in F14) was moved or replaced; the md5 of the decoded frames shows that at least one frame inside g1
    differs from the plain render's, so the look drew. Pixels outside g1 are not compared: the output is lossy H.264, so frames after a changed one are predicted from it and differ too.
    The pixel-exact locality (every frame outside the span equals the render without it) is proven offline on the host's ffmpeg by `test_lut_grades_compose.py`
    (`test_c5_frames_outside_the_span_are_the_frames_of_the_render_without_it_and_the_ones_inside_differ`)."""
    lab.need(engine)
    transcript = K.build_transcript(CUTAWAY_SENTENCES)
    rec = lab.recording("cutaway", transcript)
    edl_file, beats_file, doc = lab.documents("cutaway-looks", rec, transcript, CUTAWAY_POST, ("--zoom", "none", "--push-in", "0"))
    looked_edl, looked_beats = with_looks(lab, beats_file, doc, "f17.json")
    picture = cutaway_picture(lab.folder)
    (layout,) = [e for e in json.loads(Path(beats_file).read_text())["layouts"] if e["preset"] == "cutaway"]
    slot = layout["params"]["asset"]
    assets = {slot: picture}
    runs = [lab.render(engine, "f17-a-" + engine, rec, looked_edl, looked_beats, 4, "0-3", assets=assets),
            lab.render(engine, "f17-b-" + engine, rec, looked_edl, looked_beats, 2, "0-1", assets=assets)]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    if runs[0].out["sha256"] != runs[1].out["sha256"]:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4", "2"), runs)]
        pytest.fail("the looks are not independent of the cpu count: %s" % json.dumps(C.mismatch_report(lab.runner(), listed), indent=1))
    from _vocab import load_data, load_vocabulary
    import _lut_grade
    data = load_data()
    timeline = _edl.resolve_timeline(json.loads(Path(looked_edl).read_text()), json.loads(Path(looked_beats).read_text()), load_vocabulary(str(K.VOCABULARY)), data)
    want = [(r["id"], r["look"], r["start_frame"], r["end_frame"]) for r in timeline["lut_grades"]]
    drawn = runs[0].out["lut_grades_drawn"]
    assert drawn == runs[1].out["lut_grades_drawn"]
    assert want and [(r["id"], r["look"], r["start_frame"], r["end_frame"]) for r in drawn if "slot" not in r] == want
    (row,) = [r for r in drawn if r.get("slot") == slot]
    assert row["kind"] == "picture" and set(row) >= {"sha256", "source_sha256"} and row["source_sha256"] == hashlib.sha256(Path(picture).read_bytes()).hexdigest()
    assert row["sha256"] == graded_in_image(runs[0].out["image"], lab.folder, picture, row["look"], slot, (1080, 1920))
    looks = sorted({r["look"] for r in timeline["lut_grades"]} | {row["look"]})
    masked = sorted({r["look"] for r in timeline["lut_grades"] if "vignette" in data["lut_grades"]["looks"][r["look"]]})
    folder = fresh(lab.folder / "f17-host-files")
    assert runs[0].out["lut_files"] == _lut_grade.write_files(str(folder), data["lut_grades"], looks, (1080, 1920), masked)
    plain = lab.render(engine, "f17-plain-" + engine, rec, edl_file, beats_file, 4, "0-3", assets=assets)
    assert plain.rc == 0 and "lut_grades_drawn" not in plain.out and plain.out["sha256"] != runs[0].out["sha256"]
    # C5: a render with only the span g1 changes the speaker's frames inside g1's rows alone
    only_edl, only_beats = with_looks(lab, beats_file, doc, "f17-span.json", video=False)
    span = lab.render(engine, "f17-span-" + engine, rec, only_edl, only_beats, 4, "0-3", assets=assets)
    assert span.rc == 0, (span.out, span.err[-2000:])
    inside = {f for r in span.out["lut_grades_drawn"] if r["id"] == "g1" for f in range(r["start_frame"], r["end_frame"])}
    assert inside and [r["id"] for r in span.out["lut_grades_drawn"] if "slot" not in r] == ["g1"]
    drawn_on = {f for r in span.out["beats_drawn"] + span.out.get("transitions_drawn", []) for f in range(r["start_frame"], r["end_frame"] + 1)}      # (a transition names its last frame, so one frame more is left out than is needed) the frames a beat or a transition is drawn on hide the band
    assert drawn_on, "the span render draws the cutaway: its frames are in the answer"
    hidden = inside | drawn_on
    assert C.unzoomed_ranges(doc) == list(range(len(doc["kept"])))      # a zoomed range scales the band: the frames could not be read exactly
    got, want = lab.band(Path(span.out["path"])), C.expected_sources(doc["kept"])
    assert len(got) == doc["out_frames"] and [f for f in range(len(got)) if f not in hidden and got[f] != want[f]] == []      # outside g1 and what is drawn on, every frame is the source frame the kept ranges name
    md5 = [C.decoded_frames(lab.runner(), Path(r.out["path"]).name, Path(r.out["path"]).parent) for r in (span, plain)]      # the md5 of every decoded frame, in the image
    got, base = md5
    assert any(got[f] != base[f] for f in inside)      # inside g1 the look changes the picture


@legs("F18", ("ffmpeg",))
def test_f18_a_picture_graded_by_the_verb_is_the_pass_the_image_makes_one_sha256_at_one_and_two_cpus_and_a_second_call_replays(engine, lab):
    """VQ-P10b. `grade-picture` on one approved picture and one look: the stored `still-<sha12>.png` is what the image's own ffmpeg makes of the source with the host's cube
    (`graded_in_image`, the render's own picture pass), the same sha256 at one and at two cpus, a second call with the same inputs is a replay, and the answer names the look and the size."""
    lab.need(engine)
    picture = cutaway_picture(lab.folder)
    digest = __import__("hashlib").sha256(Path(picture).read_bytes()).hexdigest()
    first = fresh(lab.folder / "f18-a")
    rc, out, err = host(engine, "grade-picture", "--in", picture, "--look", "cool-teal", "--sha256", digest, "--out", first, "--cpus", "1")
    assert rc == 0, err
    assert (out["look"], out["width"], out["height"], out["replayed"]) == ("cool-teal", 1200, 675, False) and Path(out["path"]).name == "still-%s.png" % out["sha256"][:12]
    assert out["sha256"] == graded_in_image(out["image"], lab.folder, picture, "cool-teal", "f18", (1200, 675))
    rc, again, err = host(engine, "grade-picture", "--in", picture, "--look", "cool-teal", "--sha256", digest, "--out", first, "--cpus", "2")
    assert rc == 0, err
    assert again["sha256"] == out["sha256"] and again["replayed"] is True
    rc, other, err = host(engine, "grade-picture", "--in", picture, "--look", "warm-daylight", "--sha256", digest, "--out", first)
    assert rc == 0 and other["sha256"] != out["sha256"]


@long_only
@legs("M7", ("ffmpeg",))
def test_long_m7_the_looks_are_one_sha256_at_two_core_counts(engine, lab, core_pair):
    """VQ-P10a. The F17 case at both core counts: one sha256 (the machine's own comparison, as M1)."""
    lab.need(engine)
    transcript = K.build_transcript(CUTAWAY_SENTENCES)
    rec = lab.recording("cutaway", transcript)
    edl_file, beats_file, doc = lab.documents("cutaway-looks8", rec, transcript, CUTAWAY_POST, ("--zoom", "none", "--push-in", "0"))
    looked_edl, looked_beats = with_looks(lab, beats_file, doc, "m7.json")
    (layout,) = [e for e in json.loads(Path(beats_file).read_text())["layouts"] if e["preset"] == "cutaway"]
    assets = {layout["params"]["asset"]: cutaway_picture(lab.folder)}
    runs = [lab.render(engine, "m7-%d-%s" % (cpus, engine), rec, looked_edl, looked_beats, cpus, cpuset, assets=assets, timeout=7200) for cpus, cpuset in core_pair]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    assert runs[0].out["sha256"] == runs[1].out["sha256"]


# ---------------------------------------------------------------- F15 the sound mix: a bed ducked under the voice, two effects, the loudness (VQ-P5, C3, C9)

def library_audio(lab, name, args):
    """A file of the sound library made by the host's own `audio-normalise` verb from a lavfi tone or noise: (path, sha256)."""
    src = lab.folder / ("%s-source.wav" % name)
    in_image(lab.common, ["-y", "-v", "error", "-nostdin", *args, "/out/%s-source.wav" % name], lab.folder)
    rc, out, err = host("ffmpeg", "audio-normalise", "--in", src, "--out", lab.folder / ("lib-" + name))
    assert rc == 0, err
    return out["path"], out["sha256"]


@legs("F15", ("ffmpeg",))
def test_f15_a_bed_under_the_voice_with_two_effects_is_one_sha256_at_four_and_at_two_cpus_and_the_master_is_at_the_asked_loudness(engine, lab):
    """VQ-P5, C3, C9. The short case with an `audio` section (a pink-noise bed that ducks under the voice, a default effect at each cut and an effect on a word), rendered at 4 and
    at 2 cpus: one sha256. The image's ebur128 reads the master at -14 LUFS (+-1) and a true peak of -1 dBTP or lower, and the answer names the effects and the loudness asked."""
    lab.need(engine)
    rec, edl_file, beats, doc = lab.short()
    bed = library_audio(lab, "bed", ["-f", "lavfi", "-i", "anoisesrc=c=pink:r=44100:a=0.3:d=4:seed=11"])
    ding = library_audio(lab, "ding", ["-f", "lavfi", "-i", "sine=f=880:d=0.4:r=44100"])
    edl = dict(doc, audio={"bed": {"item": "bed"}, "sfx_by_event": {"cut": "ding"}, "sfx": [{"id": "s1", "item": "ding", "word": 2}]})
    audio_edl = K.write_json(lab.folder / "edl-f15.json", edl)
    audio = {"bed": bed, "ding": ding}
    runs = [lab.render(engine, "f15-a-" + engine, rec, audio_edl, beats, 4, "0-3", audio=audio),
            lab.render(engine, "f15-b-" + engine, rec, audio_edl, beats, 2, "0-1", audio=audio)]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    if runs[0].out["sha256"] != runs[1].out["sha256"]:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4", "2"), runs)]
        pytest.fail("the mixed sound is not independent of the cpu count: %s" % json.dumps(C.mismatch_report(lab.runner(), listed), indent=1))
    drawn = runs[0].out["audio_drawn"]
    assert drawn == runs[1].out["audio_drawn"] and {r["id"] for r in drawn["sfx"]} >= {"s1", "cut-1"} and drawn["loudness"] == {"integrated_lufs": -14, "true_peak_db": -1}
    assert runs[0].out["loudness_measured"]["mode"] in ("linear", "limited") and {"input_i", "input_tp"} <= set(runs[0].out["loudness_measured"])
    folder = Path(runs[0].out["path"]).parent
    log = in_image(runs[0].out["image"], ["-hide_banner", "-nostats", "-i", "/out/" + Path(runs[0].out["path"]).name, "-af", "ebur128=peak=true", "-f", "null", "-"], folder, mode="ro", timeout=600, stream="stderr")
    summary = log[log.rindex("Summary:"):]
    lufs, peak = float(re.search(r"I:\s+(-?[0-9.]+) LUFS", summary).group(1)), float(re.search(r"Peak:\s+(-?[0-9.]+) dBFS", summary).group(1))
    assert abs(lufs + 14) <= 1.0 and peak <= -1.0, (lufs, peak)


F16_TWO_CPU_RUNS = 3      # the drafts F16 makes at 2 cpus (VQ-P11-fix): the draft differed at 2 cpus in 2 of the first 7, so a few more are the evidence


@legs("F16", ("ffmpeg",))
def test_f16_a_draft_is_540_by_960_at_the_renders_rate_and_frames_and_is_one_sha256_at_two_four_and_eight_cpus(engine, lab):
    """VQ-P11. The short case with sound drafted through the host at 4 cpus and three times at 2 cpus, and at 8 when the Docker daemon has 8 or more (otherwise only that comparison is skipped, with
    its reason printed, never the leg): one sha256, named `draft-<sha12>.mp4`, mode 0400; the image's ffprobe reads 540x960 at the
    render's frame rate and as many frames as the edit list says, h264 high yuv420p bt709 and AAC 48 kHz stereo; the same
    case rendered has the same frame count; the draft is smaller than the render. Not run offline: it needs the image (Docker)."""
    lab.need(engine)
    rec, edl_file, beats, doc = lab.short()
    runs = []
    # (tag, cpus, cpuset, --jobs): F16_TWO_CPU_RUNS runs at 2 cpus (the first at --jobs 2 as before), one more at --jobs 3 beside the --jobs 2 ones
    cores = [("a", 4, "0-3", 2)] + [("b%d" % i, 2, "0-1", 2 + i % 2) for i in range(F16_TWO_CPU_RUNS)] + [("j", 4, "0-3", 3)]
    count = docker_info("{{.NCPU}}")
    if count.isdigit() and int(count) >= 8:
        cores.append(("c", 8, "0-7", 2))
    else:
        print("F16: the 8-core run is skipped: the docker daemon has %s CPUs (it needs 8); the runs at 4 and 2 cores are compared" % (count or "an unknown number of"))
    for tag, cpus, cpuset, jobs in cores:
        out_dir = lab.folder / ("out-f16-%s-%s" % (tag, engine))
        rc, out, err = host(engine, "draft", "--edl", edl_file, "--beats", beats, "--in", rec, "--out", out_dir, "--vocabulary", K.VOCABULARY, "--cpus", cpus, "--cpuset", cpuset,
                            "--jobs", jobs, timeout=3600)
        assert rc == 0, (out, err[-2000:])
        assert_clean(out_dir, passed=True)                                                        # no container and no run folder left behind
        runs.append(out)
    for c, r in zip(cores, runs):
        assert r["cpus_seen"]["affinity"] == c[1], (c, r["cpus_seen"])      # the leg ran on the CPUs it names
    if len({r["sha256"] for r in runs}) != 1:
        labels = ["%s cpus %d jobs %d" % (c[0], c[1], c[3]) for c in cores]
        listed = [(label, lab.folder / ("out-f16-%s-%s" % (c[0], engine)), Path(r["path"]).name, r["sha256"]) for label, c, r in zip(labels, cores, runs)]
        pytest.fail("the draft is not independent of the cpu count or the jobs: %s" % json.dumps(
            {"stages": C.stage_report(list(zip(labels, runs)), runs[0].get("beats_drawn") or []), "decoded": C.mismatch_report(lab.runner(), listed)}, indent=1))
    out = runs[0]
    path = Path(out["path"])
    assert path.name == "draft-%s.mp4" % out["sha256"][:12] and stat.S_IMODE(path.stat().st_mode) == 0o400 and out["profile"] == "draft" and out["verified"] is True
    o = out["output"]
    assert (o["width"], o["height"]) == (540, 960) and o["fps"] == doc["fps"] and int(o["frames"]) == doc["out_frames"]
    assert (o["codec"], o["profile"], o["pix_fmt"], o["audio_codec"], o["audio_rate"], o["audio_channels"]) == ("h264", "High", "yuv420p", "aac", 48000, 2)
    assert o["color"] == ["bt709", "bt709", "bt709", "tv"] and "cover" not in out
    render = lab.f1(engine, "a")
    assert int(render.out["output"]["frames"]) == int(o["frames"]) and out["bytes"] < render.out["bytes"]
    for key in ("beats_drawn", "transitions_drawn", "blurs_drawn", "audio_drawn", "effects_dropped"):      # the timeline is the render's, row for row
        assert out.get(key) == render.out.get(key), key
    alpha = ("drawn_below_line", "block_not_drawn")      # the rows the alpha gate writes: approximate in a draft (it holds an admitted page's odd frames); the render's own gate runs before delivery
    assert [r for r in out.get("advice") or [] if r["code"] not in alpha] == [r for r in render.out.get("advice") or [] if r["code"] not in alpha]
    assert out["platform_checked"] is False
    # a draft never passes as a render (hard limit): the host refuses its name in every verb that reads a render, and the container refuses it by size when it is renamed
    more = {"verify": ["--platform-file", K.INSTAGRAM], "preview": ["--out", lab.folder / "f16-preview"], "cover": ["--offset-ms", 0, "--out", lab.folder / "f16-cover.png"]}
    for verb, flags in more.items():
        rc, got, err = host(engine, verb, "--in", path, *flags)
        assert rc == 1 and code_of(got, err) == "bad_render", (verb, err[-500:])
    renamed = lab.folder / ("render-%s.mp4" % out["sha256"][:12])
    shutil.copy(str(path), str(renamed))
    rc, got, err = host(engine, "verify", "--in", renamed, "--platform-file", K.INSTAGRAM, "--sha256", out["sha256"])
    assert rc == 1 and code_of(got, err) == "platform_spec" and "size" in err, err[-500:]
    assert_clean()


# ---------------------------------------------------------------- F13 the caption block a video chooses (P2a)

@legs("F13", ("ffmpeg",))
def test_f13_a_caption_block_named_in_the_edit_list_is_drawn_and_the_karaoke_pill_is_one_sha256_at_four_and_at_two_cpus(engine, lab):
    """P2a. The F1 inputs with `base --caption-block hf:caption-pill-karaoke` (the edit list's `captions.block`, drawn by the second contract's page per caption chunk),
    rendered at 4 and at 2 cpus: one sha256; the answer's `blocks` names the block and not the engine's default. The same inputs with `oh:caption` (a page of the first
    contract): drawn, and `blocks` names it. The sha256 of the default post against main's image is the supervisor's leg (L1), not this test's."""
    lab.need(engine)
    transcript = C.short_transcript()
    rec = lab.recording("short", transcript)
    kara_edl, kara_beats, kara_doc = lab.documents("f13-karaoke", rec, transcript, K.HF_POST, ("--caption-block", "hf:caption-pill-karaoke"))
    assert kara_doc["captions"]["block"] == "hf:caption-pill-karaoke"
    runs = [lab.render(engine, "f13-a-" + engine, rec, kara_edl, kara_beats, 4, "0-3"), lab.render(engine, "f13-b-" + engine, rec, kara_edl, kara_beats, 2, "0-1")]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
        assert "hf:caption-pill-karaoke" in run.out["blocks"] and "hf:caption-highlight" not in run.out["blocks"], run.out["blocks"]
    if runs[0].out["sha256"] != runs[1].out["sha256"]:
        listed = [("cpus %s" % s, r.out_dir, Path(r.out["path"]).name, r.out["sha256"]) for s, r in zip(("4", "2"), runs)]
        pytest.fail("a chosen caption block is not independent of the cpu count: %s" % json.dumps(C.mismatch_report(lab.runner(), listed), indent=1))
    own_edl, own_beats, own_doc = lab.documents("f13-own", rec, transcript, K.HF_POST, ("--caption-block", "oh:caption"))
    assert own_doc["captions"]["block"] == "oh:caption"
    own = lab.render(engine, "f13-c-" + engine, rec, own_edl, own_beats, 4, "0-3")
    assert own.rc == 0, (own.out, own.err[-2000:])
    assert "oh:caption" in own.out["blocks"] and "hf:caption-highlight" not in own.out["blocks"] and own.out["sha256"] != runs[0].out["sha256"], own.out["blocks"]


# ---------------------------------------------------------------- F5, F6 planted blocks

def planted_advice_leg(lab, engine, which, code):
    """Video P0b: the planted block renders (rc 0, one file) and the answer reports `code` as advice; nothing is refused."""
    lab.need(engine)
    rec, edl, beats, doc = lab.short()
    folder = C.planted_renderat(lab.folder, which)
    run = lab.render(engine, "planted-%s-%s" % (which, engine), rec, edl, beats, blocks=folder)
    assert run.rc == 0, (run.rc, run.out, run.err[-2000:])
    assert code in [row["code"] for row in run.out.get("advice") or []], (run.out.get("advice"), run.err[-1000:])
    return run


def image_runtime_sha256(lab, folder: Path) -> str:
    """The runtime hash the image computes for itself (`_hf_host.load_runtime` over its own vendor files, shims and browser, at 30 fps): what a recorded
    determinism test names, read in the image so that it is the image's, never a guess."""
    code = ("import os, sys; sys.path.insert(0, '/opt/renderer'); import _cdp, _hf_host; "
            "print(_hf_host.load_runtime('/opt/renderer/vendor', '/opt/renderer/hf-runtime/shims', 30, _cdp.browser_version(os.environ['RENDERER_BROWSER']))['runtime_sha256'])")
    out = in_image(lab.common, ["-I", "-c", code], folder, entrypoint="python3").strip()
    assert re.fullmatch(r"[0-9a-f]{64}", out), out
    return out


@legs("F10", ("ffmpeg",))
def test_f10_the_second_page_contract_draws_the_clean_control_twice_identically_and_refuses_every_planted_variant_with_its_code(engine, lab):
    """The real runtime and GSAP of the image, a fictional HF-shaped component (hf_second_kit) as the only entry of a test allowlist, mounted from a test
    registry folder over the image's. The clean control twice is one sha256; each planted variant is refused with its code and leaves nothing."""
    transcript = K.build_transcript(K.SHORT_SENTENCES[:2])
    rec = lab.recording("pfa2", transcript)
    edl, beats, doc = lab.documents("pfa2", rec, transcript, S.POST, ("--face-box", K.PIP_FACE_BOX))
    from _vocab import load_data, load_vocabulary
    data, vocab = load_data(), load_vocabulary(str(K.VOCABULARY))
    timeline = _edl.resolve_timeline(doc, json.loads(Path(beats).read_text()), vocab, data)
    start = [e for e in timeline["beats"] if e["preset"] == "keyword"][0]["start_frame"]
    probe = fresh(lab.folder / "pfa2-probe")
    runtime_sha = image_runtime_sha256(lab, probe)

    def make(variant, tag=None, **over):
        tmp = fresh(lab.folder / ("pfa2-" + (tag or variant)))
        registry = tmp / "registry"
        html = S.component(variant)
        files = S.write_component(registry, html)
        entry = S.entry(files, S.served_of({S.FILE: html}), runtime_sha, **over)
        blocks = S.blocks_folder(tmp, entry)
        return blocks, {"RENDERER_HF_REGISTRY_DIR": str(registry)}

    def run(variant, tag=None, **over):
        blocks, env = make(variant, tag, **over)
        return lab.render(engine, "pfa2-" + (tag or variant), rec, edl, beats, blocks=blocks, extra_env=env)

    one, two = run("clean", "clean1"), run("clean", "clean2")
    assert one.rc == 0 and two.rc == 0, (one.err, two.err)
    assert one.out["sha256"] == two.out["sha256"] and one.out["hf_proofs"][S.NAME]["runtime_sha256"] == runtime_sha
    # `opaque` (a full-frame layer, the 1-pixel corner cut so that it is RGBA) now proves the line gate: it is below the line from frame 3 (it was the face gate's
    # until 2026-11-24, when the face rule was removed); `face_dot` (alpha 1/255 in the face box) is no longer refused: it is drawn twice, one sha256
    # video P0b: the line and the drawn floor of the exact gates are advice, so these variants are drawn and reported (rc 0, one file, the advice row)
    expected = {"below_line": "drawn_below_line", "nothing": "block_not_drawn", "opaque": "drawn_below_line"}
    for variant, code in expected.items():
        r = run(variant)
        assert r.rc == 0, (variant, r.err[-400:])
        assert code in [row["code"] for row in r.out.get("advice") or []], (variant, r.out.get("advice"))
    for variant, code in (("opaque_no_clip", "frame_not_rgba"), ("computed_fetch", "blocked_request"), ("system_font", "font_not_allowed"),
                          ("fontface", "block_lint"), ("lint_storage", "block_lint")):
        r = run(variant)
        assert (r.rc, r.code) == (1, code), (variant, r.err[-400:])
    on_face_one, on_face_two = run("face_dot", "face1"), run("face_dot", "face2")
    assert on_face_one.rc == 0 and on_face_two.rc == 0, (on_face_one.err[-400:], on_face_two.err[-400:])
    assert on_face_one.out["sha256"] == on_face_two.out["sha256"]
    r = run("clean", "unproven", determinism=dict(S.entry({}, "a" * 64, "b" * 64)["determinism"]))
    assert (r.rc, r.code) == (1, "block_not_proven"), r.err[-300:]


@legs("F11", ("ffmpeg",))
def test_f11_one_of_our_own_ports_is_drawn_under_the_second_contract_by_the_real_runtime_twice_identically(engine, lab):
    """PF-a4a. A FICTIONAL tier-B card port and caption port (hf_port_kit) in a test blocks folder, each with a provisional determinism record at the image's own
    runtime hash. No file is requested at mount (a request would be `blocked_request`), the pages draw, every gate passes (the line and drawn as advice, the RGBA check) and the
    render twice is one sha256; the caption chunks are written as `cap_*` frames by the same path. The five real ports are PF-a4b's records."""
    transcript = K.build_transcript(K.SHORT_SENTENCES[:2])
    rec = lab.recording("pfa4", transcript)
    edl, beats, doc = lab.documents("pfa4", rec, transcript, S.POST, ("--face-box", K.PIP_FACE_BOX))
    runtime_sha = image_runtime_sha256(lab, fresh(lab.folder / "pfa4-probe"))

    def run(tag):
        tmp = fresh(lab.folder / ("pfa4-" + tag))
        blocks = PK.blocks_folder(tmp, ("card", "caption"), runtime_sha)
        return lab.render(engine, "pfa4-" + tag, rec, edl, beats, blocks=blocks)

    one, two = run("one"), run("two")
    assert one.rc == 0 and two.rc == 0, (one.err[-600:], two.err[-600:])
    assert one.out["sha256"] == two.out["sha256"] and set(one.out["hf_proofs"]) == {PK.CARD, PK.CAPTION}
    assert one.out["hf_proofs"][PK.CARD]["runtime_sha256"] == runtime_sha and "caption" in one.out["layers"]


@legs("F5")
def test_f5_a_card_over_the_face_box_is_drawn(engine, lab):
    """The face rule was removed on 2026-11-24 (nothing is refused for touching the face): the engine draws the card. The old engine's pixel advice
    `face_pixels_changed` went with the engine (PF-b, B3)."""
    lab.need(engine)
    rec, edl, beats, doc = lab.short()
    run = lab.render(engine, "planted-cover-%s" % engine, rec, edl, beats, blocks=C.planted_renderat(lab.folder, "cover"))
    assert run.rc == 0, (run.rc, run.out, run.err[-2000:])


@legs("F6")
def test_f6_a_caption_below_the_line_at_1560_renders_and_is_reported_as_advice(engine, lab):
    run = planted_advice_leg(lab, engine, "low", "caption_below_line")
    assert [row for row in run.out["advice"] if row["code"] == "caption_below_line"][0]["value"] > 1560


# ---------------------------------------------------------------- F7 refusals

def refused_with(lab, engine, tag, recording, edl, beats, code, **kwargs):
    run = lab.render(engine, tag, recording, edl, beats, **kwargs)
    assert run.rc == 1 and run.code == code, "%s: wanted %s, got rc %s code %s (%s)" % (tag, code, run.rc, run.code, run.err[-800:])
    assert_clean(run.out_dir)
    return run.code


@legs("F7")
def test_f7_what_the_engine_cannot_draw_and_a_recording_that_is_not_the_list_are_refused_with_the_same_codes(engine, lab):
    lab.need(engine)
    rec, edl_file, beats_file, doc = lab.short()
    work = fresh(lab.folder / ("f7-" + engine))
    beats = json.loads(Path(beats_file).read_text())
    # (a) a block that is not in the catalogue
    unknown = copy.deepcopy(beats)
    unknown["overlays"][0]["block"] = "oh:nope"
    a = refused_with(lab, engine, "f7a-" + engine, rec, edl_file, K.write_json(work / "beats-a.json", unknown), "block_unknown")
    # (b) the recording of another transcript with this edit list
    other = lab.recording("other", K.build_transcript(K.SENTENCES[4:8]))
    b = refused_with(lab, engine, "f7b-" + engine, other, edl_file, beats_file, "recording_changed")
    # (c) a 301 s recording, the edit list's source naming it
    long = lab.long_recording()
    edl = json.loads(Path(edl_file).read_text())
    edl["source"].update(duration=301.0, sha256=hashlib.sha256(long.read_bytes()).hexdigest(), has_audio=True)
    c = refused_with(lab, engine, "f7c-" + engine, long, K.write_json(work / "edl-long.json", edl), beats_file, "input_too_long")
    assert (a, b, c) == ("block_unknown", "recording_changed", "input_too_long")       # the contract's three codes (stop rule 6)
    # (d) a port with no determinism record is on no engine (the committed ports all have one since PF-a4e): planted by removing the record
    spring = copy.deepcopy(beats)
    spring["overlays"][0]["block"] = "hf:spring-pop"
    beats_d = K.write_json(work / "beats-d.json", spring)
    refused_with(lab, engine, "f7d-" + engine, rec, edl_file, beats_d, "block_not_on_engine", blocks=C.planted_unproven_port(work))
    # and the committed spring-pop, with its record, is drawn by the engine under the second contract
    drawn = lab.render(engine, "f7d-drawn-" + engine, rec, edl_file, beats_d)
    assert drawn.rc == 0 and "hf:spring-pop" in drawn.out["hf_proofs"], (drawn.rc, drawn.out, drawn.err[-800:])


# ---------------------------------------------------------------- the long legs

ROWS = {}                                       # case -> {"transcript", "edl", "runs": [row]}; the report is built from it at the end of the session


def core_pairs(count: str):
    """The two (cpus, cpuset) pairs the long legs compare on a Docker daemon that reports `count` CPUs; None under 4 or when the count is unknown."""
    if not count.isdigit() or int(count) < 4:
        return None
    if int(count) >= 8:
        return ((4, "0-3"), (8, "0-7"))
    return ((2, "0-1"), (4, "0-3"))


@pytest.fixture
def core_pair(real_state):
    count = docker_info("{{.NCPU}}")
    pairs = core_pairs(count)
    if pairs is None:
        pytest.skip("the docker daemon has fewer than 4 CPUs (%s): the long legs compare two core counts up to 4 or 8" % (count or "unknown"))
    return pairs


@pytest.fixture(scope="module", autouse=True)
def write_report():
    yield
    if not REPORT_PATH or not ROWS:
        return
    doc = build_report()
    C.check_report(doc)
    with open(REPORT_PATH, "x", encoding="utf-8") as fh:                     # an existing file is refused
        fh.write(json.dumps(doc, indent=1) + "\n")


def build_report() -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(K.REPO), capture_output=True, text=True, timeout=60).stdout.strip()
    arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "amd64", "amd64": "amd64"}.get(docker_info("{{.Architecture}}") or platform.machine(), "unknown")
    memory = docker_info("{{.MemTotal}}")
    cases = [C.case_row(name, row["transcript"], row["edl"], row["runs"], schema=2) for name, row in ROWS.items()]
    return {"schema": 2, "date": datetime.date.today().isoformat(), "commit": commit, "arch": arch,
            "machine": {"docker_cpus": int(docker_info("{{.NCPU}}") or 0), "docker_memory_mib": int(memory) // (1 << 20) if memory.isdigit() else 0},
            "images": {"common": D.image_tag().split(":")[1]}, "cases": cases}


def record(case, transcript, edl, engine, cpus, cpuset, run, frames_ok=None):
    row = ROWS.setdefault(case, {"transcript": transcript, "edl": edl, "runs": [], "results": []})
    row["runs"].append(C.run_row(engine, cpus, cpuset, run.out if run.rc == 0 else None, run.code, run.wall, run.memory, frames_ok, schema=2))
    if run.rc == 0:
        row["results"].append(run.out)
    return row["runs"][-1]


def stop_on_limits(row, run):
    """Stop rule 4: a limit broken at real size, or sampled memory at 90 percent of a cap, is a stop with the figures."""
    memory = row["memory"] or {}
    sampled = [v for v in (memory.get("common_sampled_max_mib"),) if v is not None]
    broke = []
    if run.code in LIMIT_CODES:
        broke.append("refused %s" % run.code)
    if memory.get("oom_events"):
        broke.append("%s OOM kills" % memory["oom_events"])
    if sampled and max(sampled) >= SAMPLED_CAP_MIB:
        broke.append("sampled memory %s MiB" % max(sampled))
    if broke:
        pytest.fail("STOP RULE 4, a limit broken at real size (%s): %s" % (", ".join(broke), json.dumps(row, sort_keys=True)))


def assert_one_sha(case, engine):
    shas = {r["sha256"] for r in ROWS[case]["runs"] if r["engine"] == engine and r["outcome"] == "ok"}
    assert len(shas) == 1, "STOP RULE 3, a nondeterminism on %s in the %s case: %s" % (engine, case, sorted(shas))


@long_only
@legs("M1")
def test_long_m1_the_short_case_composed_is_one_sha256_at_two_core_counts(engine, lab, core_pair):
    lab.need(engine)
    rec, edl_file, beats, doc = lab.short()
    for cpus, cpuset in core_pair:
        run = lab.render(engine, "m1-%s-%d" % (engine, cpus), rec, edl_file, beats, cpus, cpuset, memory=True, timeout=7200)
        record("short", C.short_transcript(), doc, engine, cpus, cpuset, run)
        assert run.rc == 0, (run.out, run.err[-2000:])
    assert_one_sha("short", engine)


@long_only
@legs("M4")
def test_long_m4_the_cutaway_case_is_one_sha256_at_two_core_counts(engine, lab, core_pair):
    lab.need(engine)
    runs = [cutaway_leg(lab, engine, "m4-%d" % cpus, cpus, cpuset) for cpus, cpuset in core_pair]
    for run in runs:
        assert run.rc == 0, (run.out, run.err[-2000:])
    shas = {r.out["sha256"] for r in runs}
    assert len(shas) == 1, "STOP RULE 3, a nondeterminism on %s in the cutaway case: %s" % (engine, sorted(shas))


def clip_cutaway_leg(lab, label, cpus, cpuset, shape, engine="ffmpeg"):
    """The cutaway case on `engine` with a clip on its beat (slot beat2): a synthetic moving clip (a gradient carrying its own frame number, made by the host's
    ffmpeg), normalised by the common image's own `asset-sheet` verb, `shape` "cover" (1080x1920) or "glass" (1920x1080). Cached."""
    import clip_kit as CK
    transcript = K.build_transcript(CUTAWAY_SENTENCES)

    def make():
        rec = lab.recording("cutaway", transcript)
        edl, beats, doc = lab.documents("cutaway", rec, transcript, CUTAWAY_POST)
        raw = CK.counter_clip(lab.folder / ("clip-%s-raw.mp4" % shape), *((1080, 1920) if shape == "cover" else (1920, 1080)), 90)
        sheet = lab.folder / ("clip-%s-sheet" % shape)
        if not sheet.exists():
            rc, out, err = host("ffmpeg", "asset-sheet", "--asset", "slot-1:1=%s" % raw, "--mode", "full", "--out", sheet)
            assert rc == 0 and out["assets"][0]["kind"] == "clip", (out, err[-2000:])
        clip = next(sheet.glob("asset-*.mp4"))
        return lab.render(engine, "clip-%s-%s" % (shape, label), rec, edl, beats, cpus, cpuset, assets={"beat2": clip})
    return lab.cached(("clip-cutaway", shape, label), make)


@long_only
@legs("M5", ("ffmpeg",))
def test_long_m5_the_clip_cutaway_is_one_sha256_at_two_core_counts_in_cover_and_in_glass(engine, lab, core_pair):
    """V9b-5a: a normalised moving clip under a cover cutaway and under a glass cutaway, composed by the common image's ffmpeg, the same sha256 at both core counts."""
    lab.need(engine)
    for shape in ("cover", "glass"):
        runs = [clip_cutaway_leg(lab, "m5-%d" % cpus, cpus, cpuset, shape) for cpus, cpuset in core_pair]
        for run in runs:
            assert run.rc == 0, (shape, run.out, run.err[-2000:])
        shas = {r.out["sha256"] for r in runs}
        assert len(shas) == 1, "STOP RULE 3, a nondeterminism on the ffmpeg engine in the %s clip cutaway: %s" % (shape, sorted(shas))


def counter_numbers(video: str, first: int, count: int) -> list:
    """The frame number the clip's counter blocks show in each of `count` frames of `video` from frame `first`, drawn at 1:1 at the top-left corner (the cover
    layout): one ffmpeg call reads the one-pixel row through the middle of the blocks, and a block is white when its green channel is over 128."""
    import clip_kit as CK
    import subprocess
    raw = subprocess.run([K.FFMPEG, "-loglevel", "error", "-i", video, "-vf", "select=between(n\\,%d\\,%d),format=rgb24,crop=%d:1:0:%d" % (first, first + count - 1, CK.BLOCK * CK.BITS, CK.BLOCK // 2),
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True, timeout=600).stdout
    width = CK.BLOCK * CK.BITS
    assert len(raw) == count * width * 3, (len(raw), count)
    numbers = []
    for i in range(count):
        row = raw[i * width * 3:(i + 1) * width * 3]
        numbers.append(sum(1 << k for k in range(CK.BITS) if row[(CK.BLOCK * k + CK.BLOCK // 2) * 3 + 1] > 128))
    return numbers


REAL = {}


def real_inputs(lab):
    """The real-size case of 5.3 with the F1 post: the recording, the documents (the base edit list keeps the real shape, zoom included)."""
    def make():
        transcript = C.real_size_transcript()
        rec = lab.recording("real", transcript)
        edl, beats, doc = lab.documents("real", rec, transcript, K.HF_POST)
        return transcript, rec, edl, beats, doc
    return lab.cached(("real",), make)


@long_only
@legs("M2")
def test_long_m2_the_real_size_case_composed_is_within_the_limits_and_one_sha256_at_the_core_counts_it_runs(engine, lab, core_pair):
    lab.need(engine)
    transcript, rec, edl_file, beats, doc = real_inputs(lab)
    assert 32 <= len(doc["kept"]) <= 40 and doc["proposals"] == []
    last = None
    pairs = core_pair if core_pair[0][0] >= 4 else core_pair[1:]      # never at 2 cpus: the real size could break a time limit there
    for cpus, cpuset in pairs:
        run = lab.render(engine, "m2-%s-%d" % (engine, cpus), rec, edl_file, beats, cpus, cpuset, memory=True, timeout=7200)
        frames_ok = None
        if run.rc == 0 and cpus == pairs[-1][0]:                                             # F2's check on the output of the most cores
            verdict = C.compare_frames(doc, lab.band(Path(run.out["path"])), only_unzoomed=True)
            frames_ok = verdict["bad"] == 0 and verdict["checked"] > 0 and verdict["frames"] == doc["out_frames"]
            print("M2 %s frames: %s" % (engine, verdict))
            last = verdict
        row = record("real", transcript, doc, engine, cpus, cpuset, run, frames_ok)
        stop_on_limits(row, run)
        assert run.rc == 0, (run.code, run.out, run.err[-2000:])
    assert_one_sha("real", engine)
    assert last is not None and last["bad"] == 0 and last["checked"] > 0 and last["frames"] == doc["out_frames"], \
        "STOP RULE 7, a frame the kept ranges do not name on %s: %s" % (engine, last)
