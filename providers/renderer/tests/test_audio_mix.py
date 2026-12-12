"""VQ-P5, the sound mix measured offline on synthetic sound (no Docker, no browser): a tone voice that is on one second in two, a pink-noise bed and two clicks, made
with lavfi, run through the same argv builders the render uses (`_media.mix_argv`, `measure_loudness`, `loudness_filters`). It measures what the package promises:
the effects begin on their frame, the bed dips by the asked depth (+-1 dB) under a voice of any level, the bed is silent in a drop-out's flat part, the master is -14 LUFS (+-1) at -1 dBTP or
lower, and a voice alone is mastered the same. Skipped when the machine has no ffmpeg with the filters. Offline, synthetic, fictional."""
from __future__ import annotations

import array
import copy
import json
import math
import os
import re
import subprocess
import time

import pytest

import renderer_kit as K
import _audio
import _media

needs_media = pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
FILTERS = ("sidechaincompress", "loudnorm", "adelay", "aloop", "ebur128", "aresample", "afade", "amix", "anullsrc", "concat")
RATE = 48000
FPS = 30
VOICE_DB = -17.0           # the tone's RMS in dBFS while it sounds (an amplitude of 0.2): the duck is set from the voice's own level, so this is a parameter of the tests
CLICK_FRAMES = (100, 171)


def have_filters() -> bool:
    if not K.HAVE_FFMPEG:
        return False
    done = subprocess.run([K.FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True)
    return all((" " + name + " ") in done.stdout for name in FILTERS)


def sh(*argv):
    done = subprocess.run(list(argv), capture_output=True, timeout=300)
    assert done.returncode == 0, done.stderr.decode()[-500:]
    return done


def samples(path):
    done = sh(K.FFMPEG, "-v", "error", "-nostdin", "-i", str(path), "-f", "f32le", "-ac", "2", "-")
    out = array.array("f")
    out.frombytes(done.stdout)
    return out[0::2]


def level(x):
    return 20 * math.log10(math.sqrt(sum(v * v for v in x) / max(1, len(x))) + 1e-12)


def make_fixture(tmp_path, voice_db=VOICE_DB, voice=True):
    """The recording's sound (a 220 Hz tone, on one second in two, at `voice_db` RMS dBFS while it sounds; digital silence when `voice` is false), the library's two files (made by
    the verb the host runs, `audio_normalise`) and a plan for `mix_argv`."""
    rec, lib = str(tmp_path / "rec.mov"), tmp_path / "lib"
    amp = (10 ** (voice_db / 20.0) * math.sqrt(2)) if voice else 0
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='%.6f*sin(2*PI*220*t)*lt(mod(t,2),1)':s=48000:d=8:c=stereo" % amp, "-c:a", "pcm_s16le", rec)
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:a=0.5:d=3:seed=7", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_path / "bed.wav"))
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*2000*t)*lt(t,0.01)':s=48000:d=0.2:c=stereo", "-c:a", "pcm_s16le", str(tmp_path / "click.wav"))
    files = {}
    for item in ("bed", "click"):
        made = _audio.audio_normalise(source=str(tmp_path / (item + ".wav")), out_dir=str(lib), ffmpeg=K.FFMPEG, ffprobe=K.FFPROBE, max_bytes=1 << 28)
        path = str(lib / made["file"])
        files[item] = {"path": path, "samples": int(round(made["seconds"] * RATE))}
    duck = {"depth_db": 6, "threshold_db": -24, "ratio": 4, "attack_ms": 20, "release_ms": 250}
    return {"src": rec, "fps": FPS, "kept": [[0, 240]], "fade": 0.015, "out_frames": 240, "has_audio": True,
            "audio": {"mix_file": "mix.wav", "loudness": {"integrated_lufs": -14, "true_peak_db": -1, "aac_margin_db": 0.5, "lra": 11}, "measured": None, "master": None, "voice_lufs": None,
                      "bed": {"item": "bed", "gain_db": -18, "duck": duck},
                      "sfx": [{"id": "cut-1", "item": "click", "frame": CLICK_FRAMES[0], "gain_db": 0}, {"id": "s1", "item": "click", "frame": CLICK_FRAMES[1], "gain_db": 0}],
                      "files": files, "dropouts": [{"start": 5.0, "end": 5.48}], "ramp_seconds": 0.02}}


def mix(plan, tmp_path, name, bed=True, sfx=True, drops=True, depth=None, measure=True, threads=None):
    """Pass A with the voice's level measured first (as the render does when a bed is ducked); `threads` changes the thread settings of the command (the bytes must not follow)."""
    plan = copy.deepcopy(plan)
    sound = plan["audio"]
    if not bed:
        sound["bed"] = None
    elif depth is not None:
        sound["bed"]["duck"]["depth_db"] = depth
    if not sfx:
        sound["sfx"] = []
    if not drops:
        sound["dropouts"] = []
    if bed and measure and sound["bed"]["duck"]["depth_db"] > 0:
        sound["voice_lufs"] = _media.measure_voice(K.FFMPEG, plan, 120)
    path = tmp_path / name
    argv = _media.mix_argv(K.FFMPEG, plan, str(path))
    if threads:
        for flag in ("-threads", "-filter_threads", "-filter_complex_threads"):
            argv[argv.index(flag) + 1] = str(threads)
    sh(*argv)
    return path


def master(plan, tmp_path, name, **changes):
    """What the render does to the sound, end to end: `_media.sound_passes` over the plan, then the compose's loudnorm over the measurement, run once more with the JSON printed:
    (the passes' answer, loudnorm's own `normalization_type`, the master's loudness, its true peak)."""
    plan = copy.deepcopy(plan)
    plan["audio"].update(changes)
    work = tmp_path / (name + ".work")
    work.mkdir()
    passes = _media.sound_passes(K.FFMPEG, plan, str(work), lambda: 120.0)
    loud, measured, wav = plan["audio"]["loudness"], plan["audio"]["measured"], work / plan["audio"]["mix_file"]
    graph = _media.loudness_filters(loud, measured, "[0:a]", "[o]")[0].replace(",aresample", ":print_format=json,aresample", 1) if not measured["silent"] else \
        _media.loudness_filters(loud, measured, "[0:a]", "[o]")[0]
    out = tmp_path / (name + ".wav")
    done = sh(K.FFMPEG, "-y", "-hide_banner", "-nostats", "-nostdin", "-f", "wav", "-i", str(wav), "-filter_complex", graph, "-map", "[o]", "-c:a", "pcm_f32le", str(out))
    kind = None
    if not measured["silent"]:
        kind = json.loads(re.findall(r"\{[^{}]*\}", done.stderr.decode())[-1])["normalization_type"]
    err = subprocess.run([K.FFMPEG, "-hide_banner", "-nostats", "-nostdin", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    summary = err[err.rindex("Summary:"):]
    return (passes, kind, float(re.search(r"I:\s+(-?[0-9.]+) LUFS", summary).group(1)) if not measured["silent"] else None,
            float(re.search(r"Peak:\s+(-?[0-9.]+) dBFS", summary).group(1)) if not measured["silent"] else None)


@pytest.fixture(scope="module")
def fixture(tmp_path_factory):
    if not have_filters():
        pytest.skip(K.SKIP_MEDIA if not K.HAVE_FFMPEG else "this ffmpeg lacks a filter the mix needs")
    root = tmp_path_factory.mktemp("mix")
    return make_fixture(root), root


@needs_media
def test_each_effect_begins_on_its_frame_to_the_sample(fixture):
    plan, root = fixture
    with_sfx, without = samples(mix(plan, root, "s1.wav", bed=False, drops=False)), samples(mix(plan, root, "s0.wav", bed=False, sfx=False, drops=False))
    alone = [a - b for a, b in zip(with_sfx, without)]
    for frame in CLICK_FRAMES:
        want = frame * RATE // FPS
        first = next(i for i in range(want - 4800, want + 4800) if abs(alone[i]) > 0.005)
        assert abs(first - want) <= 2, (frame, first - want)           # the click's own sine starts at zero: one or two samples of ramp
        assert max(abs(v) for v in alone[want - 4800:want - 8]) < 1e-4  # nothing before it


def dip(tmp_path_factory, voice_db):
    """The bed's dip (dB) under a voice of `voice_db` RMS dBFS: the bed's own level while the voice speaks, with and without the duck."""
    root = tmp_path_factory.mktemp("dip")
    plan = make_fixture(root, voice_db)
    voice = samples(mix(plan, root, "v.wav", bed=False, sfx=False, drops=False))
    ducked = samples(mix(plan, root, "d.wav", sfx=False, drops=False))
    free = samples(mix(plan, root, "f.wav", sfx=False, drops=False, depth=0))
    speaking, quiet = slice(int(0.3 * RATE), int(0.9 * RATE)), slice(int(1.3 * RATE), int(1.9 * RATE))
    bed_ducked = [a - v for a, v in zip(ducked[speaking], voice[speaking])]
    bed_free = [a - v for a, v in zip(free[speaking], voice[speaking])]
    rest_ducked = [a - v for a, v in zip(ducked[quiet], voice[quiet])]
    rest_free = [a - v for a, v in zip(free[quiet], voice[quiet])]
    return level(bed_free) - level(bed_ducked), abs(level(rest_free) - level(rest_ducked))


@needs_media
@pytest.mark.parametrize("voice_db", [-33.0, -23.0, -15.0])
def test_the_bed_dips_the_asked_depth_plus_or_minus_one_decibel_whatever_the_voices_level(tmp_path_factory, fixture, voice_db):
    got, rest = dip(tmp_path_factory, voice_db)
    assert 5.0 <= got <= 7.0, got                                      # depth_db is 6: the key gain follows the measured level of the voice
    assert rest < 1.0                                                  # the bed is back at its own level between the words


@needs_media
def test_the_bed_is_silent_in_the_flat_part_of_a_drop_out_and_back_after_it(fixture):
    plan, root = fixture
    voice = samples(mix(plan, root, "v.wav", bed=False, sfx=False, drops=False))
    bed = samples(mix(plan, root, "b.wav", sfx=False))
    gap = [a - v for a, v in zip(bed[int(5.01 * RATE):int(5.47 * RATE)], voice[int(5.01 * RATE):int(5.47 * RATE)])]
    assert level(gap) < -60
    after = [a - v for a, v in zip(bed[int(5.9 * RATE):int(6.3 * RATE)], voice[int(5.9 * RATE):int(6.3 * RATE)])]
    assert level(after) > -50
    assert len(bed) == 8 * RATE and len(bed) == len(voice)             # the mix is as long as the video


@needs_media
def test_a_drop_out_over_the_whole_video_leaves_a_silent_bed_and_the_mix_renders(fixture):
    plan, root = fixture
    plan = copy.deepcopy(plan)
    plan["audio"]["dropouts"] = [{"start": 0.0, "end": 8.0}]
    plan["audio"]["sfx"] = []
    assert "asplit=0" not in _media.mix_argv(K.FFMPEG, plan, "x.wav")[_media.mix_argv(K.FFMPEG, plan, "x.wav").index("-filter_complex") + 1]
    path = root / "all-silent.wav"
    sh(*_media.mix_argv(K.FFMPEG, plan, str(path)))
    voice = samples(mix(plan, root, "v2.wav", bed=False, sfx=False, drops=False))
    got = samples(path)
    assert len(got) == 8 * RATE and level([a - v for a, v in zip(got, voice)]) < -60      # nothing of the bed is heard
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    assert done.stdout.strip() in ("48000,2", "2,48000")


@needs_media
def test_the_bed_loops_sample_exact_from_the_raw_file_without_a_copy_in_memory(fixture):
    plan, root = fixture
    plan = copy.deepcopy(plan)
    plan["audio"]["sfx"], plan["audio"]["dropouts"] = [], []
    plan["audio"]["bed"]["duck"]["depth_db"] = 0                       # no duck: the bed is heard as it is
    argv = _media.mix_argv(K.FFMPEG, plan, "x.wav")
    assert argv.count("-stream_loop") == 1 and "aloop" not in argv[argv.index("-filter_complex") + 1]
    assert "-skip_initial_bytes" in argv and "wav" not in argv[argv.index("-skip_initial_bytes") - 8:argv.index("-skip_initial_bytes")]      # raw PCM, never the WAV demuxer
    with_bed = samples(mix(plan, root, "lb.wav", sfx=False, drops=False, depth=0))
    voice = samples(mix(plan, root, "lv.wav", bed=False, sfx=False, drops=False))
    got = [a - v for a, v in zip(with_bed, voice)]
    item = plan["audio"]["files"]["bed"]
    raw = open(item["path"], "rb").read()[44:]
    pcm = array.array("h")
    pcm.frombytes(raw)
    one = [v / 32768.0 * _lin(plan["audio"]["bed"]["gain_db"]) for v in pcm[0::2]]
    assert item["samples"] == len(one) == 3 * RATE
    for k in (0, 1, 3 * RATE - 1, 3 * RATE, 3 * RATE + 1, 6 * RATE + 7):      # the first sample, the join (twice) and the second join
        assert abs(got[k] - one[k % len(one)]) < 1e-4, k


def _lin(db):
    return 10 ** (db / 20.0)


@needs_media
def test_the_master_is_linear_at_minus_fourteen_lufs_for_a_voice_alone_and_for_a_bed_with_clicks(fixture):
    plan, root = fixture
    started = time.time()
    voice_only = master(plan, root, "vo", bed=None, sfx=[], dropouts=[])
    full = master(plan, root, "all")
    for name, (passes, kind, lufs, peak) in (("voice alone", voice_only), ("bed and clicks", full)):
        assert kind == "linear", (name, kind, passes["mode"])          # loudnorm's own report: a constant gain, never the dynamic fallback
        assert abs(lufs - (-14)) <= 1.0 and peak <= -1.0, (name, lufs, peak)
        assert passes["mode"] in ("linear", "limited") and passes["first"]["input_i"] < -14
    assert voice_only[0]["mode"] == "linear"
    assert full[0]["mode"] == "limited" and full[0]["limiter"]["limit_db"] < -1.5        # the bed and the clicks peak too high for a constant gain: a limiter went in first
    assert time.time() - started < 120


@needs_media
def test_a_mix_that_would_fall_back_to_dynamic_is_limited_until_the_master_is_linear(fixture):
    plan, root = fixture
    hot = copy.deepcopy(plan)
    hot["audio"]["sfx"] = [dict(r, gain_db=9) for r in hot["audio"]["sfx"]]            # loud clicks: peaks far over what the gain leaves room for
    passes, kind, lufs, peak = master(hot, root, "hot")
    assert passes["mode"] == "limited" and kind == "linear" and abs(lufs + 14) <= 1.0 and peak <= -1.0
    assert _media.master_state(passes["first"], plan["audio"]["loudness"]) == "dynamic"      # the unlimited mix would have been dynamic
    assert _media.master_state(passes["measured"], plan["audio"]["loudness"]) == "linear"


@needs_media
def test_a_recording_with_digital_silence_is_mastered_as_it_is_and_reported_silent(tmp_path_factory):
    root = tmp_path_factory.mktemp("silent")
    if not have_filters():
        pytest.skip("this ffmpeg lacks a filter the mix needs")
    plan = make_fixture(root, voice=False)
    passes, kind, lufs, peak = master(plan, root, "s", bed=None, sfx=[], dropouts=[])
    assert passes["mode"] == "silent" and kind is None and passes["measured"]["silent"] is True and passes["limiter"] is None
    graph = _media.loudness_filters(plan["audio"]["loudness"], passes["measured"], "[0:a]", "[o]")[0]
    assert "loudnorm" not in graph and "aresample=48000" in graph and "channel_layouts=stereo" in graph
    path = root / "s.wav"
    assert path.exists()
    assert _media.master_state(passes["measured"], plan["audio"]["loudness"]) == "silent"
    bed_only = master(plan, root, "s2", sfx=[], dropouts=[])                       # a silent voice with a bed still has sound to scale
    assert bed_only[0]["mode"] == "linear" and bed_only[1] == "linear" and abs(bed_only[2] + 14) <= 1.0


@needs_media
def test_the_same_inputs_give_the_same_mix_bytes_at_any_thread_setting(fixture):
    plan, root = fixture
    one, two = mix(plan, root, "r1.wav"), mix(plan, root, "r2.wav")
    many = mix(plan, root, "r3.wav", threads=8)
    assert one.read_bytes() == two.read_bytes() == many.read_bytes()
