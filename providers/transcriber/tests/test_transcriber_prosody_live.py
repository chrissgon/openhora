"""The `prosody` verb with the real image, on a synthetic voice. Gated: the test runs only with

    OPENHORA_STATE_DIR=<folder> OPENHORA_TRANSCRIBER_LIVE=1 uv run --with pytest==9.1.1 pytest providers/transcriber/tests/test_transcriber_prosody_live.py

after `OPENHORA_STATE_DIR=<folder> python3 providers/transcriber/whispercpp.py build --confirmed`, with the same folder for both (the root conftest replaces
XDG_STATE_HOME, so only OPENHORA_STATE_DIR can name the build's folder). It never builds, needs no speech model and needs ffmpeg on the host to make the voice.

The voice (prosody_kit.py) is a harmonic tone that ffmpeg builds with known glides, level steps, a held word, a quick word, a noise word and one higher and
louder word, cut into bursts that match a hand-written fictional transcript. The words the provider writes are compared with what the voice was built to be.
"""
import json
import os
import shutil
import stat
import subprocess
import sys

import pytest

import prosody_kit as pk
import transcriber_kit as kit

pytestmark = [pytest.mark.skipif(os.environ.get("OPENHORA_TRANSCRIBER_LIVE") != "1",
                                 reason="live test: needs OPENHORA_TRANSCRIBER_LIVE=1, OPENHORA_STATE_DIR with the image built, and ffmpeg on the host"),
              pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="the synthetic voice is made with the host's ffmpeg")]

PROVIDER_FILE = kit.PROVIDER_DIR / "whispercpp.py"


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    state = os.environ.get("OPENHORA_STATE_DIR")
    if not state:
        pytest.fail("set OPENHORA_STATE_DIR to the folder `whispercpp.py build --confirmed` used")
    folder = tmp_path_factory.mktemp("prosody_live")
    wav, transcript, out = folder / "voice.wav", folder / "transcript.json", folder / "prosody.json"
    pk.build_voice("ffmpeg", wav)
    pk.write_transcript(transcript)
    done = subprocess.run([sys.executable, str(PROVIDER_FILE), "prosody", "--in", str(wav), "--transcript", str(transcript), "--out", str(out)],
                          capture_output=True, text=True, timeout=900)
    assert done.returncode == 0, done.stderr
    return {"summary": json.loads(done.stdout), "doc": json.loads(out.read_text(encoding="utf-8")), "path": out, "stderr": done.stderr}


def row(result, text):
    index = [w[1] for w in pk.WORDS].index(text)
    return result["doc"]["words"][index]


def test_the_run_gives_one_row_for_each_word_in_the_transcripts_order(result):
    assert [r["i"] for r in result["doc"]["words"]] == list(range(len(pk.WORDS))) and result["summary"]["words"] == len(pk.WORDS)
    assert stat.S_IMODE(result["path"].stat().st_mode) == 0o600 and result["stderr"] == ""


def test_the_steady_words_are_flat_at_and_normal(result):
    for text in ("Please", "bring", "the", "okay", "then"):
        r = row(result, text)
        assert (r["pitch"], r["loud"], r["rate"]) == ("flat", "at", "normal") and abs(r["pitch_st"]) < 0.5 and abs(r["loud_db"]) < 1.0, (text, r)


def test_the_rising_glide_is_a_rise_and_the_falling_one_a_fall(result):
    assert row(result, "red")["pitch"] == "rise" and row(result, "red")["pitch_st"] > 0
    assert row(result, "box")["pitch"] == "fall" and row(result, "box")["pitch_st"] < 0


def test_the_louder_word_is_above_by_about_six_decibels(result):
    r = row(result, "now")
    assert r["loud"] == "above" and 5.0 < r["loud_db"] < 7.0 and r["pitch"] == "flat" and r["emphasis"] is False


def test_the_held_word_is_slow_and_the_quick_one_fast(result):
    assert row(result, "home")["rate"] == "slow" and row(result, "quickly")["rate"] == "fast"


def test_the_noise_word_has_no_pitch(result):
    r = row(result, "shh")
    assert r["pitch"] == "none" and r["pitch_st"] is None and r["emphasis"] is False


def test_the_higher_louder_word_is_the_one_emphasis(result):
    r = row(result, "Right")
    assert r["emphasis"] is True and 3.0 < r["pitch_st"] < 5.0 and r["loud"] == "above"
    assert [w["i"] for w in result["doc"]["words"] if w["emphasis"]] == [9] and result["doc"]["facts"]["emphasis_words"] == 1


def test_the_pauses_are_the_gaps_of_the_transcript(result):
    gaps = [round((pk.WORDS[k + 1][3] - pk.WORDS[k][4]) * 1000) for k in range(len(pk.WORDS) - 1)] + [0]
    assert [r["pause_after_ms"] for r in result["doc"]["words"]] == gaps and gaps[3] == 700


def test_the_facts_name_the_image_the_library_and_the_thresholds(result):
    facts = result["doc"]["facts"]
    provider = kit.load_provider()
    assert facts["provider"] == "librosa-pyin" and facts["librosa_version"] == "1.0.1" and facts["thresholds_sha256"] == provider.thresholds_sha256()
    assert facts["image_id"].startswith("sha256:") and facts["image_definition"] == provider.definition_hash()
    assert facts["voiced_words"] == len(pk.WORDS) - 1 and facts["unvoiced_words"] == 1 and 110 < facts["speaker_median_f0_hz"] < 130
    assert facts["wall_seconds"] < provider.PROSODY_DEFAULT_TIMEOUT / 4          # the default timeout is not close


def test_no_word_text_and_no_audio_is_in_the_file(result):
    blob = result["path"].read_text(encoding="utf-8")
    for w in pk.WORDS:
        assert '"%s"' % w[1] not in blob
    assert set(result["doc"]) == {"schema_version", "words", "facts"} and len(blob) < 20000
