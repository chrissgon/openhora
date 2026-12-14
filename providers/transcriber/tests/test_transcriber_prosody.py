"""The arithmetic of the `prosody` verb (providers/transcriber/_prosody.py), on plain lists: no librosa, no numpy, no container. A pitch track and a power
series are built by hand for a hand-written fictional transcript, and the words, the contours and the flags are what `analyse` turns them into. The same program is
run on a synthetic voice, inside the image, by test_transcriber_prosody_live.py."""
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys

import pytest

import prosody_kit as pk
import transcriber_kit as kit

_spec = importlib.util.spec_from_file_location("transcriber_prosody", kit.PROVIDER_DIR / "_prosody.py")
P = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = P
_spec.loader.exec_module(P)

HOP = 0.01
THRESHOLDS, THRESHOLDS_HASH = P.load_thresholds(str(kit.PROVIDER_DIR / "prosody-thresholds.json"))


def st(semitones, base=120.0):
    return base * 2 ** (semitones / 12.0)


def db_to_power(db):
    return 10 ** (db / 10.0)


class Series:
    """A hand-built recording: frames of 10 ms, silent and unvoiced unless a word is laid over them."""

    def __init__(self, seconds):
        self.n = int(round(seconds / HOP)) + 1
        self.f0 = [None] * self.n
        self.power = [db_to_power(-70.0)] * self.n

    def voice(self, start, end, semitones=0.0, glide=0.0, db=-26.0, voiced=True):
        lo, hi = P.frame_range(start, end, HOP, self.n)
        for k in range(lo, hi):
            x = (k - lo) / max(1, hi - lo - 1)
            self.f0[k] = st(semitones + glide * x) if voiced else None
            self.power[k] = db_to_power(db)


def words(*spec):
    """(text, start, end) -> the transcript's words."""
    return [{"index": k, "text": t, "start": s, "end": e} for k, (t, s, e) in enumerate(spec)]


def run(spec, series, language="en"):
    return P.analyse(words(*spec), language, series.f0, series.power, HOP, THRESHOLDS)


# --- the syllables, counted by code ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text,language,expected", [
    ("Hello", "en", 2), ("there,", "en", 1), ("Ana.", "en", 2), ("We'll", "en", 1), ("meet", "en", 1), ("six.", "en", 1), ("table", "en", 2),
    ("make", "en", 1), ("makes", "en", 1), ("wanted", "en", 2), ("asked", "en", 1), ("the", "en", 1), ("yes", "en", 1), ("okay", "en", 2),
    ("quickly", "en", 2), ("movie", "en", 2), ("shh", "en", 0), ("2026", "en", 4), ("don't", "en", 1),
    ("casa", "pt", 2), ("boa", "pt", 2), ("água", "pt", 2), ("saída", "pt", 3), ("Maria", "pt", 3), ("dia", "pt", 2), ("quase", "pt", 2),
    ("ação", "pt", 2), ("pão", "pt", 1), ("mãe", "pt", 1), ("você", "pt", 2), ("história", "pt", 4), ("teatro", "pt", 3), ("e", "pt", 1), ("tchau", "pt", 1),  # validate: allow english-only -- the Portuguese syllable rule needs these letters
    ("—", "pt", 0), ("...", "en", 0),
])
def test_syllables_are_counted_from_the_text(text, language, expected):
    assert P.count_syllables(text, language) == expected


@pytest.mark.parametrize("text,expected", [("dias", 2), ("ruas", 2), ("rios", 2), ("Marias", 3), ("juiz", 2), ("raiz", 2), ("Raul", 2), ("dia", 2), ("rua", 2), ("Maria", 3),
                                           ("águas", 2), ("quase", 2), ("mais", 1), ("pais", 1), ("azul", 2), ("homem", 2), ("bem", 1), ("jovens", 2), ("quais", 1), ("quiz", 1), ("luz", 1)])  # validate: allow english-only -- the Portuguese syllable rule needs these letters
def test_a_final_i_or_u_before_a_vowel_is_a_syllable_also_before_a_trailing_s_m_or_n(text, expected):
    assert P.count_syllables(text, "pt") == expected


@pytest.mark.parametrize("decomposed,composed,expected", [("na\u0303o", "n\u00e3o", 1), ("ac\u0327a\u0303o", "a\u00e7\u00e3o", 2), ("a\u0301gua", "\u00e1gua", 2),
                                                          ("voce\u0302", "voc\u00ea", 2), ("ma\u0303e", "m\u00e3e", 1)])
def test_the_text_is_normalised_before_it_is_counted(decomposed, composed, expected):
    assert decomposed != composed
    assert P.count_syllables(decomposed, "pt") == P.count_syllables(composed, "pt") == expected


def test_the_build_self_check_runs_pyin_and_rms_with_the_values_of_the_thresholds_file():
    import inspect
    source = inspect.getsource(P.selfcheck)
    assert "load_thresholds" in source and "librosa.feature.rms(" in source and "librosa.pyin(" in source
    for key in ("fmin_hz", "fmax_hz", "frame_length", "hop_length"):
        assert 'th["%s"]' % key in source, key
    assert not any(literal in source for literal in ("65.0", "500.0", "1024", "160"))        # no value of the file is written again here
    assert P.selfcheck.__defaults__ == (None,)


def test_a_language_other_than_english_is_counted_by_the_romance_rule():
    assert P.count_syllables("casa", "es") == P.count_syllables("casa", "pt") == 2
    assert P.count_syllables("table", "pt") != P.count_syllables("table", "en") or P.count_syllables("table", "pt") == 2


# --- the contour, the loudness, the rate, the pause ---------------------------------------------------------------------------


def baseline(series, upto=8):
    """Eight even words of one syllable: 0.30 s each, 0.1 s apart, level, steady, at the base pitch."""
    spec = []
    for k in range(upto):
        start = 0.2 + k * 0.4
        series.voice(start, start + 0.3)
        spec.append(("word", start, start + 0.3))
    return spec


def test_a_steady_voice_is_flat_at_and_normal_everywhere():
    s = Series(4.0)
    rows, facts = run(baseline(s), s)
    assert [r["pitch"] for r in rows] == ["flat"] * 8 and {r["loud"] for r in rows} == {"at"} and {r["rate"] for r in rows} == {"normal"}
    assert not any(r["emphasis"] for r in rows) and facts["voiced_words"] == 8 and facts["emphasis_words"] == 0
    assert all(abs(r["pitch_st"]) < 0.05 and r["loud_db"] == 0.0 for r in rows)


def test_a_rising_glide_is_a_rise_and_a_falling_one_a_fall():
    s = Series(5.0)
    spec = baseline(s)
    spec += [("up", 3.5, 3.8), ("down", 4.0, 4.3)]
    s.voice(3.5, 3.8, glide=4.0)
    s.voice(4.0, 4.3, glide=-4.0)
    rows, _ = run(spec, s)
    assert rows[8]["pitch"] == "rise" and rows[9]["pitch"] == "fall" and {r["pitch"] for r in rows[:8]} == {"flat"}


def test_a_glide_under_the_threshold_is_flat():
    s = Series(5.0)
    spec = baseline(s) + [("small", 3.5, 3.8)]
    s.voice(3.5, 3.8, glide=0.9 * THRESHOLDS["pitch_contour_st"] * 1.5)   # the thirds see about two thirds of the glide
    rows, _ = run(spec, s)
    assert rows[8]["pitch"] == "flat"


def test_pitch_st_is_the_words_median_against_the_speakers():
    s = Series(5.0)
    spec = baseline(s) + [("high", 3.5, 3.8), ("low", 4.0, 4.3)]
    s.voice(3.5, 3.8, semitones=5.0)
    s.voice(4.0, 4.3, semitones=-3.0)
    rows, facts = run(spec, s)
    assert rows[8]["pitch_st"] == pytest.approx(5.0, abs=0.1) and rows[9]["pitch_st"] == pytest.approx(-3.0, abs=0.1)
    assert facts["speaker_median_f0_hz"] == pytest.approx(120.0, abs=0.1)


def test_a_word_with_too_few_voiced_frames_or_none_has_no_pitch():
    s = Series(5.0)
    spec = baseline(s) + [("shh", 3.5, 3.8), ("pop", 4.0, 4.3)]
    s.voice(3.5, 3.8, voiced=False, db=-30.0)
    s.voice(4.0, 4.3)
    for k in range(P.frame_range(4.0, 4.3, HOP, s.n)[0] + THRESHOLDS["min_voiced_frames"] - 1, P.frame_range(4.0, 4.3, HOP, s.n)[1]):
        s.f0[k] = None                                          # one frame fewer than the minimum stays voiced
    rows, facts = run(spec, s)
    for r in rows[8:]:
        assert r["pitch"] == "none" and r["pitch_st"] is None
    assert facts["unvoiced_words"] == 2 and facts["voiced_words"] == 8


def test_a_loudness_step_is_above_or_below_against_the_median_and_a_small_one_is_at():
    s = Series(6.0)
    spec = baseline(s) + [("loud", 3.5, 3.8), ("soft", 4.0, 4.3), ("near", 4.5, 4.8)]
    s.voice(3.5, 3.8, db=-26.0 + 6.0)
    s.voice(4.0, 4.3, db=-26.0 - 6.0)
    s.voice(4.5, 4.8, db=-26.0 + 0.5 * THRESHOLDS["loud_delta_db"])
    rows, _ = run(spec, s)
    assert (rows[8]["loud"], rows[9]["loud"], rows[10]["loud"]) == ("above", "below", "at")
    assert rows[8]["loud_db"] == pytest.approx(6.0, abs=0.2) and rows[9]["loud_db"] == pytest.approx(-6.0, abs=0.2)


def test_a_word_stretched_twice_is_slow_and_a_word_squeezed_is_fast():
    s = Series(6.0)
    spec = baseline(s) + [("held", 3.5, 4.1), ("quickly", 4.3, 4.6), ("fine", 4.8, 5.1)]
    s.voice(3.5, 4.1)
    s.voice(4.3, 4.6)
    s.voice(4.8, 5.1)
    rows, facts = run(spec, s)
    assert rows[8]["rate"] == "slow" and rows[9]["rate"] == "fast" and rows[10]["rate"] == "normal"      # "quickly" is two syllables in 0.3 s: 6.7 against 3.3
    assert facts["speaker_median_syllables_per_second"] == pytest.approx(3.33, abs=0.01)


def test_a_word_shorter_than_the_minimum_is_normal_and_not_in_the_median():
    s = Series(4.0)
    spec = baseline(s) + [("a", 3.5, 3.5 + THRESHOLDS["min_rate_word_s"] / 2)]
    s.voice(3.5, 3.55)
    rows, facts = run(spec, s)
    assert rows[8]["rate"] == "normal" and facts["speaker_median_syllables_per_second"] == pytest.approx(3.33, abs=0.01)


def test_two_signals_are_an_emphasis_and_one_is_not():
    s = Series(7.0)
    spec = baseline(s) + [("pitch", 3.5, 3.8), ("both", 4.0, 4.3), ("loud", 4.5, 4.8), ("held", 5.0, 5.6), ("stay", 5.8, 6.4)]
    s.voice(3.5, 3.8, semitones=4.0)                              # pitch alone
    s.voice(4.0, 4.3, semitones=4.0, db=-20.0)                    # pitch and loudness
    s.voice(4.5, 4.8, db=-20.0)                                   # loudness alone
    s.voice(5.0, 5.6)                                             # rate alone
    s.voice(5.8, 6.4, db=-20.0)                                   # rate and loudness
    rows, facts = run(spec, s)
    assert [r["emphasis"] for r in rows[8:]] == [False, True, False, False, True]
    assert facts["emphasis_words"] == 2


def test_the_pause_after_a_word_is_the_gap_to_the_next_and_zero_for_the_last():
    s = Series(3.0)
    spec = [("a", 0.2, 0.5), ("b", 0.7, 1.0), ("c", 1.0, 1.3), ("d", 1.25, 1.5), ("e", 2.4, 2.7)]
    for _, a, b in spec:
        s.voice(a, b)
    rows, _ = run(spec, s)
    assert [r["pause_after_ms"] for r in rows] == [200, 0, 0, 900, 0]          # touching and overlapping words are 0, never negative


def test_the_rows_are_keyed_by_the_index_and_hold_no_text():
    s = Series(4.0)
    spec = baseline(s)
    spec = [("secret%d" % k, a, b) for k, (_, a, b) in enumerate(spec)]
    rows, facts = run(spec, s)
    blob = json.dumps([rows, facts])
    assert [r["i"] for r in rows] == list(range(8)) and "secret" not in blob
    assert set(rows[0]) == {"i", "pitch", "pitch_st", "loud", "loud_db", "rate", "pause_after_ms", "emphasis"}


def test_an_empty_transcript_and_a_recording_with_no_voice_do_not_fail():
    s = Series(1.0)
    assert P.analyse([], "en", s.f0, s.power, HOP, THRESHOLDS)[0] == []
    rows, facts = run([("hi", 0.2, 0.5)], s)
    assert rows[0]["pitch"] == "none" and facts["speaker_median_f0_hz"] is None and rows[0]["pause_after_ms"] == 0


def test_a_word_past_the_end_of_the_recording_still_gets_a_row():
    s = Series(1.0)
    rows, _ = run([("late", 5.0, 5.3)], s)
    assert rows[0]["pitch"] == "none" and rows[0]["loud"] == "at"


def test_series_of_different_lengths_are_refused():
    with pytest.raises(P.Refusal):
        P.analyse(words(("a", 0.1, 0.2)), "en", [None] * 5, [1.0] * 4, HOP, THRESHOLDS)


def test_frames_inside_a_word_are_those_whose_centre_is_in_it():
    assert P.frame_range(0.0, 0.05, HOP, 100) == (0, 5) and P.frame_range(0.014, 0.031, HOP, 100) == (2, 4) and P.frame_range(2.0, 3.0, HOP, 100) == (100, 100)


# --- the thresholds -----------------------------------------------------------------------------------------------------------


def test_every_threshold_has_a_value_and_a_reason_and_the_hash_is_the_files():
    doc = json.loads((kit.PROVIDER_DIR / "prosody-thresholds.json").read_text(encoding="utf-8"))
    assert doc["schema_version"] == 1 and doc["values"]
    for name, row in doc["values"].items():
        assert set(row) == {"value", "reason"} and isinstance(row["value"], (int, float)) and len(row["reason"]) > 30, name
    assert THRESHOLDS_HASH == hashlib.sha256((kit.PROVIDER_DIR / "prosody-thresholds.json").read_bytes()).hexdigest()
    needed = {"fmin_hz", "fmax_hz", "frame_length", "hop_length", "min_voiced_frames", "pitch_contour_st", "loud_delta_db", "min_rate_word_s",
              "rate_fast_ratio", "rate_slow_ratio", "emphasis_pitch_st", "emphasis_min_signals"}
    assert set(doc["values"]) == needed


def test_the_thresholds_are_consistent_with_each_other():
    t = THRESHOLDS
    assert t["fmin_hz"] < t["fmax_hz"] and 2 * 16000 / t["fmin_hz"] <= t["frame_length"]         # two periods of the lowest pitch fit a frame
    assert t["rate_slow_ratio"] < 1 < t["rate_fast_ratio"] and t["emphasis_min_signals"] in (1, 2, 3)
    assert t["hop_length"] == 160 and t["min_voiced_frames"] >= 3


@pytest.mark.parametrize("body", ['{"schema_version": 2, "values": {}}', '{"schema_version": 1}', '{"schema_version": 1, "values": {"x": {"value": true, "reason": "r"}}}',
                                  '{"schema_version": 1, "values": {"x": {"value": 1}}}', '{"schema_version": 1, "values": {"x": {"value": 1, "reason": ""}}}'])
def test_a_thresholds_file_that_is_not_valid_is_refused(tmp_path, body):
    path = tmp_path / "t.json"
    path.write_text(body)
    with pytest.raises(P.Refusal):
        P.load_thresholds(str(path))


# --- the program's edges ------------------------------------------------------------------------------------------------------


def test_the_transcript_the_program_reads_is_the_providers_shape_and_a_bad_one_is_refused(tmp_path):
    good = tmp_path / "t.json"
    pk.write_transcript(good)
    ws, language = P.read_words(str(good))
    assert len(ws) == len(pk.WORDS) and language == "en" and ws[3]["text"] == "red"
    for edit in (lambda d: d["words"][0].update(index=5), lambda d: d["words"][1].update(start=9.0), lambda d: d.update(words="x"),
                 lambda d: d["words"][0].update(text=7)):
        doc = pk.transcript()
        edit(doc)
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps(doc))
        with pytest.raises(P.Refusal):
            P.read_words(str(bad))


def test_the_program_refuses_without_printing_a_word(tmp_path):
    doc = pk.transcript()
    doc["words"][0]["text"] = "topsecretword"
    doc["words"][0]["index"] = 3
    transcript = tmp_path / "t.json"
    transcript.write_text(json.dumps(doc))
    done = subprocess.run([sys.executable, str(kit.PROVIDER_DIR / "_prosody.py"), "--audio", str(tmp_path / "none.wav"), "--transcript", str(transcript),
                           "--out", str(tmp_path / "o.json"), "--thresholds", str(kit.PROVIDER_DIR / "prosody-thresholds.json")],
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 1 and "topsecretword" not in done.stdout + done.stderr and "refused:" in done.stderr
    assert not (tmp_path / "o.json").exists()


def test_the_program_without_arguments_is_a_usage_refusal():
    done = subprocess.run([sys.executable, str(kit.PROVIDER_DIR / "_prosody.py")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 1 and "refused: usage" in done.stderr


def test_a_wav_that_is_not_16k_mono_is_refused(tmp_path):
    import wave
    path = tmp_path / "a.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 200)
    with pytest.raises(P.Refusal):
        P.read_wav(str(path))


def test_the_arithmetic_module_imports_no_library_at_load_time():
    text = (kit.PROVIDER_DIR / "_prosody.py").read_text(encoding="utf-8")
    head = text.split("def measure_audio", 1)[0]
    assert "import numpy" not in head and "import librosa" not in head
    assert os.access(kit.PROVIDER_DIR / "_prosody.py", os.R_OK)
    assert math.isclose(P.semitones(240.0, 120.0), 12.0)
