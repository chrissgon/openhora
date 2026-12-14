"""The reference measure run by the real image, as `build --confirmed` left it: a synthetic mix of a public-domain voice and a music-like bed that drops by a known
number of dB under the voice, through `ytdlp.py measure`. Gated: the tests run only with

    OPENHORA_STATE_DIR=<folder> WB_FETCHER_DOCKER_TESTS=1 uv run --with pytest==9.1.1 pytest providers/fetcher/tests/test_fetcher_docker_live.py -s

after `OPENHORA_STATE_DIR=<folder> python3 providers/fetcher/ytdlp.py build --confirmed`, with the same folder for both (the gate variable is this file's own: the
CI jobs that build the renderer's and the transcriber's images never set it, and this image is built by a person's own command). They never build, never fetch
anything and need the host's ffmpeg to make the test videos. Skipped when the image is not built from this definition.
"""
from __future__ import annotations

import json
import os
import time

import pytest

import fetcher_audio_kit as audio_kit
import fetcher_kit as K
import ytdlp

pytestmark = [pytest.mark.skipif(os.environ.get("WB_FETCHER_DOCKER_TESTS") != "1", reason="a real image: set WB_FETCHER_DOCKER_TESTS=1 (the fetcher image must be built first)"),
              pytest.mark.skipif(not audio_kit.have_ffmpeg(), reason="no ffmpeg on this machine")]

REAL_STATE_DIR = os.environ.get("OPENHORA_STATE_DIR")
DUCK_TOLERANCE = 1.0        # the spec's acceptance: ducking_db within 1 dB of the drop the mix was made with


@pytest.fixture
def image(monkeypatch):
    if not REAL_STATE_DIR:
        pytest.fail("the build and the tests must share one OPENHORA_STATE_DIR: set it to the same folder for `OPENHORA_STATE_DIR=<folder> python3 "
                    "providers/fetcher/ytdlp.py build --confirmed` and for pytest (the root conftest replaces XDG_STATE_HOME, so that variable cannot carry it)")
    monkeypatch.setenv("OPENHORA_STATE_DIR", REAL_STATE_DIR)
    try:
        return ytdlp.check_image()
    except ytdlp.Refusal as e:
        pytest.skip("the fetcher image is not built from this definition: %s" % e.reason)


def store(tmp_path):
    """A reference store (the marker file) with one reference folder, closed to the group and others."""
    refs = tmp_path / "refs"
    refs.mkdir(mode=0o700)
    marker = refs / ".openhora-reference"
    marker.write_text("reference store\n")
    marker.chmod(0o400)
    ref = refs / K.REFERENCE
    ref.mkdir(mode=0o700)
    return refs, ref


def measure(ref):
    started = time.monotonic()
    code, out, err = K.run_main(["measure", "--in", str(ref), "--out", str(ref / "facts.json"), "--reference", K.REFERENCE, "--platform", "asterlane"])
    assert code == 0, (out, err)
    return json.loads((ref / "facts.json").read_text()), time.monotonic() - started


def files_under(root):
    return sorted(os.path.relpath(os.path.join(r, n), root) for r, _, names in os.walk(root) for n in names)


@pytest.mark.parametrize("duck", [0.0, 6.0])
def test_a_bed_that_drops_by_a_known_number_of_db_under_the_voice_gives_that_ducking_within_one_db(tmp_path, image, duck):
    _, ref = store(tmp_path)
    audio_kit.make_mix(ref / "video.mp4", duck)
    facts, seconds = measure(ref)
    audio = facts["audio"]
    print("\nduck %s dB -> audio %s (%.1f s)" % (duck, audio, seconds))
    assert audio["method"] == "deep-filter:residual+ebur128" and abs(audio["ducking_db"] - duck) <= DUCK_TOLERANCE, audio
    assert audio["music_share"] > 0.9 and audio["bed_db_in_pauses"] > audio["bed_db_under_voice"] - 1.5
    assert audio["sfx_per_minute"] == 0.0, "a steady bed has no effect in it"
    assert files_under(ref) == ["facts.json", "video.mp4"], "the voice and the background were never written beside the video or the facts"


def test_six_short_beeps_in_the_pauses_are_six_effects_in_the_length_of_the_video(tmp_path, image):
    _, ref = store(tmp_path)
    length = audio_kit.make_mix(ref / "video.mp4", 6.0, beeps=True)
    facts, _ = measure(ref)
    audio = facts["audio"]
    print("\nbeeps -> audio %s" % audio)
    assert abs(audio["sfx_per_minute"] * length / 60 - 6) <= 1.0, audio
    assert abs(audio["ducking_db"] - 6.0) <= DUCK_TOLERANCE


def test_a_video_with_no_sound_still_gets_its_other_facts_and_an_unknown_audio_block(tmp_path, image):
    _, ref = store(tmp_path)
    audio_kit.run(["-f", "lavfi", "-i", "color=c=black:s=160x288:r=10:d=3", "-pix_fmt", "yuv420p", str(ref / "video.mp4")])
    facts, _ = measure(ref)
    assert facts["audio"] == {"method": "unknown", "music_share": None, "bed_db_under_voice": None, "bed_db_in_pauses": None, "ducking_db": None, "sfx_per_minute": None}
    assert facts["cuts"]["method"] == "ffmpeg:scdet" and facts["source"]["frames_measured"] is True


@pytest.mark.parametrize("seconds", [60, 300])
def test_the_whole_measure_of_a_video_of_the_longest_kept_length_fits_its_limit_with_a_margin(tmp_path, image, seconds):
    _, ref = store(tmp_path)
    audio_kit.make_timing_video(ref / "video.mp4", seconds)
    facts, elapsed = measure(ref)
    print("\nmeasure of a %d s video: %.1f s (limit %d s)" % (seconds, elapsed, ytdlp.MEASURE_LIMITS["timeout"]))
    assert facts["audio"]["method"] == "deep-filter:residual+ebur128"
    assert elapsed * 3 <= ytdlp.MEASURE_LIMITS["timeout"], "the measure must take at most a third of its limit on this machine"
