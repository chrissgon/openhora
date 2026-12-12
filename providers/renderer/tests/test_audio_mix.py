"""VQ-P5, the sound mix measured offline on synthetic sound (no Docker, no browser): a tone voice that is on one second in two, a pink-noise bed and two clicks, made
with lavfi, run through the same argv builders the render uses (`_media.mix_argv`, `measure_loudness`, `loudness_filters`). It measures what the package promises:
the effects begin on their frame, the bed dips 6 dB (+-2) under the voice, the bed is silent in a drop-out's flat part, the master is -14 LUFS (+-1) at -1 dBTP or
lower, and a voice alone is mastered the same. Skipped when the machine has no ffmpeg with the filters. Offline, synthetic, fictional."""
from __future__ import annotations

import array
import copy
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
VOICE_LEVEL = 0.2          # the tone's amplitude: an ordinary speaking level (-14 dBFS peak) that sits well above the duck's threshold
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


def make_fixture(tmp_path):
    """The recording's sound, the library's two files (made by the verb the host runs, `audio_normalise`) and a plan for `mix_argv`."""
    rec, lib = str(tmp_path / "rec.mov"), tmp_path / "lib"
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='%g*sin(2*PI*220*t)*lt(mod(t,2),1)':s=48000:d=8:c=stereo" % VOICE_LEVEL, "-c:a", "pcm_s16le", rec)
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:a=0.5:d=3:seed=7", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_path / "bed.wav"))
    sh(K.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*2000*t)*lt(t,0.01)':s=48000:d=0.2:c=stereo", "-c:a", "pcm_s16le", str(tmp_path / "click.wav"))
    files = {}
    for item in ("bed", "click"):
        made = _audio.audio_normalise(source=str(tmp_path / (item + ".wav")), out_dir=str(lib), ffmpeg=K.FFMPEG, ffprobe=K.FFPROBE, max_bytes=1 << 28)
        path = str(lib / made["file"])
        files[item] = {"path": path, "samples": int(round(made["seconds"] * RATE))}
    duck = {"depth_db": 6, "threshold_db": -24, "ratio": 4, "attack_ms": 20, "release_ms": 250, "key_gain_db": 18}
    return {"src": rec, "fps": FPS, "kept": [[0, 240]], "fade": 0.015, "out_frames": 240, "has_audio": True,
            "audio": {"mix_file": "mix.wav", "loudness": {"integrated_lufs": -14, "true_peak_db": -1, "aac_margin_db": 0.5, "lra": 11}, "measured": None,
                      "bed": {"item": "bed", "gain_db": -18, "duck": duck},
                      "sfx": [{"id": "cut-1", "item": "click", "frame": CLICK_FRAMES[0], "gain_db": 0}, {"id": "s1", "item": "click", "frame": CLICK_FRAMES[1], "gain_db": 0}],
                      "files": files, "dropouts": [{"start": 5.0, "end": 5.48}], "ramp_seconds": 0.02}}


def mix(plan, tmp_path, name, bed=True, sfx=True, drops=True, depth=None):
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
    path = tmp_path / name
    sh(*_media.mix_argv(K.FFMPEG, plan, str(path)))
    return path


def master(plan, wav, tmp_path, name):
    """What the compose does to the mix: pass B, then loudnorm over the measurement; returns (measurement, loudness of the result, true peak of the result)."""
    loud = plan["audio"]["loudness"]
    measured = _media.measure_loudness(K.FFMPEG, str(wav), loud, 120)
    graph = _media.loudness_filters(loud, measured, "[0:a]", "[o]")[0]
    out = tmp_path / name
    sh(K.FFMPEG, "-y", "-v", "error", "-nostdin", "-f", "wav", "-i", str(wav), "-filter_complex", graph, "-map", "[o]", "-c:a", "pcm_f32le", str(out))
    err = subprocess.run([K.FFMPEG, "-hide_banner", "-nostats", "-nostdin", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    summary = err[err.rindex("Summary:"):]
    return measured, float(re.search(r"I:\s+(-?[0-9.]+) LUFS", summary).group(1)), float(re.search(r"Peak:\s+(-?[0-9.]+) dBFS", summary).group(1))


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


@needs_media
def test_the_bed_dips_six_decibels_plus_or_minus_two_while_the_voice_speaks(fixture):
    plan, root = fixture
    voice = samples(mix(plan, root, "v.wav", bed=False, sfx=False, drops=False))
    ducked = samples(mix(plan, root, "d.wav", sfx=False, drops=False))
    free = samples(mix(plan, root, "f.wav", sfx=False, drops=False, depth=0))
    speaking, quiet = slice(int(0.3 * RATE), int(0.9 * RATE)), slice(int(1.3 * RATE), int(1.9 * RATE))
    bed_ducked = [a - v for a, v in zip(ducked[speaking], voice[speaking])]
    bed_free = [a - v for a, v in zip(free[speaking], voice[speaking])]
    assert 4.0 <= level(bed_free) - level(bed_ducked) <= 8.0
    rest_ducked = [a - v for a, v in zip(ducked[quiet], voice[quiet])]
    rest_free = [a - v for a, v in zip(free[quiet], voice[quiet])]
    assert abs(level(rest_free) - level(rest_ducked)) < 1.0            # the bed is back at its own level between the words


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
def test_the_master_is_minus_fourteen_lufs_at_minus_one_dbtp_and_a_voice_alone_is_the_same(fixture):
    plan, root = fixture
    started = time.time()
    full = mix(plan, root, "all.wav")
    pass_a = time.time() - started
    started = time.time()
    measured, lufs, peak = master(plan, full, root, "all-master.wav")
    pass_b = time.time() - started
    assert abs(lufs - (-14)) <= 1.0 and peak <= -1.0, (lufs, peak)
    assert measured["input_i"] < -14 and math.isfinite(measured["input_tp"])
    alone = mix(plan, root, "vo.wav", bed=False, sfx=False, drops=False)
    _, lufs_voice, peak_voice = master(plan, alone, root, "vo-master.wav")
    assert abs(lufs_voice - (-14)) <= 1.0 and peak_voice <= -1.0, (lufs_voice, peak_voice)
    assert pass_a < 60 and pass_b < 60


@needs_media
def test_the_same_inputs_give_the_same_mix_bytes(fixture):
    plan, root = fixture
    one, two = mix(plan, root, "r1.wav"), mix(plan, root, "r2.wav")
    assert one.read_bytes() == two.read_bytes()
