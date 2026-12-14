#!/usr/bin/env python3
"""The program the transcriber image runs for the verb `prosody` (providers/transcriber/whispercpp.py starts it through prosody.sh).

It reads a 16 kHz mono recording and the transcript of the same recording, and writes for every word of the transcript how it was
spoken: its pitch, its loudness, its rate and the pause after it, all measured by code, none by a model. Nothing here sends anything
anywhere (the container has no network), and nothing of the speech leaves it but numbers and closed words keyed by the word's index:
no audio sample and no word text is in the output.

How each field is measured (the thresholds are in prosody-thresholds.json, each with its reason):
  pitch      librosa.pyin (a probabilistic YIN: a fundamental-frequency track with a voiced/unvoiced decision per frame). A word's voiced
             frames are those of the track that fall inside its start and end. `pitch_st` is the semitones of the word's median f0 against the
             median f0 of every voiced frame inside any word (the speaker's median over the recording). The contour `pitch` compares the
             median of the first third of the word's voiced frames with the median of the last third: `rise` or `fall` when the movement is
             at least `pitch_contour_st` semitones, else `flat`. A word with fewer than `min_voiced_frames` voiced frames is `none`
             (`pitch_st` null).
  loudness   the mean power of the frames inside the word, in dB (full scale), against the median of that value over all words: `loud_db`
             is that difference, `loud` is `above` at +`loud_delta_db` or more, `below` at -`loud_delta_db` or less, else `at`.
  rate       syllables per second of the word, the syllables counted by code from the word's text (count_syllables), against the median over
             the words that are at least `min_rate_word_s` long: `fast` at `rate_fast_ratio` times the median or more, `slow` at
             `rate_slow_ratio` times or less, else `normal`.
  pause      `pause_after_ms`: the gap from this word's end to the next word's start, never negative; 0 for the last word.
  emphasis   true when at least `emphasis_min_signals` of these three hold: `pitch_st` is `emphasis_pitch_st` or more, `loud` is `above`,
             `rate` is `slow`.

The arithmetic (analyse and what it calls) takes plain lists and uses no library, so that it is tested on any machine; only measure_audio
imports numpy and librosa. Standard library only apart from that. Exit 0 done, 1 refused (a closed reason on stderr, never a word of the
transcript).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
import wave

SCHEMA_VERSION = 1
PITCHES = ("rise", "fall", "flat", "none")
LOUDS = ("above", "at", "below")
RATES = ("fast", "normal", "slow")
SAMPLE_RATE = 16000
MAX_WORDS = 200000
FLOOR_POWER = 1e-12          # the power floor that keeps a silent frame's log finite (-120 dB full scale)


class Refusal(Exception):
    pass


# --- the thresholds ------------------------------------------------------------------------------------------------------------


def load_thresholds(path):
    """(values, sha256 of the file's bytes). The file's `values` is {name: {"value": number, "reason": text}}."""
    with open(path, "rb") as f:
        raw = f.read()
    doc = json.loads(raw.decode("utf-8"))
    if not isinstance(doc, dict) or doc.get("schema_version") != 1 or not isinstance(doc.get("values"), dict):
        raise Refusal("thresholds_not_valid")
    values = {}
    for name, row in doc["values"].items():
        if not isinstance(row, dict) or isinstance(row.get("value"), bool) or not isinstance(row.get("value"), (int, float)) \
                or not isinstance(row.get("reason"), str) or not row["reason"]:
            raise Refusal("thresholds_not_valid")
        values[name] = row["value"]
    return values, hashlib.sha256(raw).hexdigest()


# --- syllables, by code, from the text -----------------------------------------------------------------------------------------

STRONG = set("aeoáàâãéêóôõ")                  # a, e, o and their accented forms: two of them side by side are two syllables  # validate: allow english-only -- the Portuguese syllable rule needs these letters
WEAK = set("iuíúü")
VOWELS = STRONG | WEAK
NASAL_GLIDES = {"ãe", "ão", "õe", "ãi"}        # nasal diphthongs: one syllable  # validate: allow english-only -- the Portuguese syllable rule needs these letters
ENGLISH_VOWELS = set("aeiouy")


def runs(text):
    """The alphabetic runs and the digit runs of a word's text, in order: ("a", "word") or ("d", "2026"). An apostrophe, a hyphen
    or any other mark ends a run."""
    out, current, kind = [], "", None
    for ch in text.lower():
        k = "a" if ch.isalpha() else "d" if ch.isdigit() else None
        if k != kind and current:
            out.append((kind, current))
            current = ""
        if k:
            current += ch
        kind = k
    if current:
        out.append((kind, current))
    return out


def romance_syllables(word):
    """Syllables of one alphabetic run by the Portuguese rule, which the other Latin-script languages are counted by as well: a run of
    vowel letters is one syllable, plus one for each hiatus inside it (two of a, e, o side by side, or an accented i or u after another
    vowel), plus one for an unaccented i or u before a, e, o at the end of the word (dia, rua, Maria), unless the u follows q or g
    (água, quase). The word may end in s, m or n after that vowel group (dias, ruas, rios, Marias), and an i or u that ends a two-vowel group
    before a final z or l is a syllable of its own (juiz, raiz, Raul)."""
    count, i = 0, 0
    while i < len(word):
        if word[i] not in VOWELS:
            i += 1
            continue
        j = i
        while j < len(word) and word[j] in VOWELS:
            j += 1
        group = word[i:j]
        count += 1
        for k in range(1, len(group)):
            pair = group[k - 1:k + 1]
            if pair in NASAL_GLIDES:
                continue
            if (group[k - 1] in STRONG and group[k] in STRONG) or (group[k] in "íú" and group[k - 1] in VOWELS):
                count += 1
        tail = word[j:]
        if tail in ("", "s", "m", "n") and len(group) >= 2:
            first, second = group[-2], group[-1]
            if first in "iu" and second in "aeo" and not (first == "u" and i + len(group) - 2 > 0 and word[i + len(group) - 3] in "qg"):
                count += 1
        elif tail in ("z", "l") and len(group) == 2 and group[0] in "aeou" and group[1] in "iu" and group[0] != group[1] \
                and not (group[0] == "u" and i > 0 and word[i - 1] in "qg"):
            count += 1
        i = j
    return count


def english_syllables(word):
    """Syllables of one alphabetic run by the English rule: groups of vowel letters (y is a vowel unless it starts the word), less a
    silent final e (not after a consonant + l) and a silent -ed or -es ending, never fewer than one for a run that has a vowel."""
    letters = word
    count, previous = 0, False
    for k, ch in enumerate(letters):
        vowel = ch in "aeiou" or (ch == "y" and k > 0)
        if vowel and not previous:
            count += 1
        previous = vowel
    if count > 1:
        if letters.endswith("e") and not (letters.endswith("le") and len(letters) > 2 and letters[-3] not in ENGLISH_VOWELS) \
                and not letters.endswith(("ee", "ie", "ue", "ye")):
            count -= 1
        elif letters.endswith("ed") and len(letters) > 3 and letters[-3] not in "td" and letters[-3] not in ENGLISH_VOWELS:
            count -= 1
        elif letters.endswith("es") and len(letters) > 3 and letters[-3] not in "sxzcgj" and letters[-3] not in ENGLISH_VOWELS:
            count -= 1
    return count if count > 0 or not any(c in ENGLISH_VOWELS for c in letters) else 1


def count_syllables(text, language):
    """Syllables of a word's text, by code. English (language "en") by english_syllables, any other language by romance_syllables
    (written for Portuguese). A run of digits counts one syllable per digit (an approximation: numbers are read in many ways). A text
    with no letter and no digit counts 0."""
    total = 0
    for kind, run in runs(unicodedata.normalize("NFC", text)):
        if kind == "d":
            total += len(run)
        elif language == "en":
            total += english_syllables(run)
        else:
            total += romance_syllables(run)
    return total


# --- the arithmetic ---------------------------------------------------------------------------------------------------------


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return None
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0


def frame_range(start, end, hop, count):
    """The frames whose centre time (k x hop) lies in [start, end): (first, last + 1), clamped to 0..count."""
    lo = min(count, max(0, int(math.ceil(start / hop - 1e-9))))
    hi = min(count, int(math.ceil(end / hop - 1e-9)))
    return lo, max(lo, hi)


def semitones(hz, reference):
    return 12.0 * math.log2(hz / reference)


def voiced_of(f0, lo, hi):
    """[(frame, f0 in Hz)] for the voiced frames of lo..hi (an unvoiced frame is None)."""
    return [(k, f0[k]) for k in range(lo, hi) if f0[k] is not None and f0[k] > 0]


def contour(voiced, hop, speaker_hz, th):
    """The word's movement in semitones (median of the last third minus median of the first third of its voiced frames) and its label."""
    n = len(voiced)
    third = max(1, n // 3)
    first = median([semitones(v, speaker_hz) for _, v in voiced[:third]])
    last = median([semitones(v, speaker_hz) for _, v in voiced[-third:]])
    move = last - first
    if move >= th["pitch_contour_st"]:
        return "rise", move
    if move <= -th["pitch_contour_st"]:
        return "fall", move
    return "flat", move


def loud_label(loud_db, th):
    """`above`, `at` or `below`: the word's loudness against the speaker's median, at the threshold or more away. The provider (whispercpp.py) calls
    this too, to check a row of the output against its own numbers."""
    return "above" if loud_db >= th["loud_delta_db"] else "below" if loud_db <= -th["loud_delta_db"] else "at"


def word_rate(text, start, end, language, th):
    """Syllables per second of one word, or None for a word too short to say anything or with no syllable."""
    duration = end - start
    syllables = count_syllables(text, language)
    return syllables / duration if duration >= th["min_rate_word_s"] and syllables > 0 else None


def rate_label(rate, speaker_rate, th):
    """`fast`, `normal` or `slow`: the word's rate against the speaker's median (normal when either is missing)."""
    if rate is None or not speaker_rate:
        return "normal"
    ratio = rate / speaker_rate
    return "fast" if ratio >= th["rate_fast_ratio"] else "slow" if ratio <= th["rate_slow_ratio"] else "normal"


def is_emphasis(pitch_st, loud, rate, th):
    """True when at least `emphasis_min_signals` of: the pitch is `emphasis_pitch_st` or more above the median, the loudness is above, the rate is slow."""
    signals = (pitch_st is not None and pitch_st >= th["emphasis_pitch_st"]) + (loud == "above") + (rate == "slow")
    return signals >= th["emphasis_min_signals"]


def analyse(words, language, f0, power, hop, th):
    """The per-word measurements. `words` is [{"index", "text", "start", "end"}] in order (seconds); `f0` is the fundamental frequency of
    each frame in Hz, None where the frame is unvoiced; `power` is the mean power of each frame; both are indexed by frame, the frame k
    centred at k x hop seconds. Returns (rows, facts): one row per word, in the order of `words`, and the counts and the speaker's medians."""
    if len(f0) != len(power):
        raise Refusal("series_length_differs")
    count = len(power)
    spans = [frame_range(w["start"], w["end"], hop, count) for w in words]
    voiced = [voiced_of(f0, lo, hi) for lo, hi in spans]
    speaker_hz = median([v for found in voiced for _, v in found])

    loud_abs = []
    for w, (lo, hi) in zip(words, spans):
        if hi > lo:
            mean_power = sum(power[lo:hi]) / (hi - lo)
        elif count:
            nearest = min(count - 1, max(0, int(round((w["start"] + w["end"]) / 2.0 / hop))))
            mean_power = power[nearest]
        else:
            mean_power = 0.0
        loud_abs.append(10.0 * math.log10(max(mean_power, FLOOR_POWER)))
    speaker_loud = median(loud_abs)

    rates = []
    for w in words:
        rates.append(word_rate(w["text"], w["start"], w["end"], language, th))
    speaker_rate = median([r for r in rates if r is not None])

    rows, counts = [], {"voiced_words": 0, "unvoiced_words": 0, "emphasis_words": 0}
    for k, w in enumerate(words):
        found = voiced[k]
        if speaker_hz is not None and len(found) >= th["min_voiced_frames"]:
            pitch, _ = contour(found, hop, speaker_hz, th)
            pitch_st = round(semitones(median([v for _, v in found]), speaker_hz), 2)
            counts["voiced_words"] += 1
        else:
            pitch, pitch_st = "none", None
            counts["unvoiced_words"] += 1
        loud_db = round(loud_abs[k] - speaker_loud, 1)
        loud = loud_label(loud_db, th)
        rate = rate_label(rates[k], speaker_rate, th)
        gap = round((words[k + 1]["start"] - w["end"]) * 1000) if k + 1 < len(words) else 0
        emphasis = is_emphasis(pitch_st, loud, rate, th)
        counts["emphasis_words"] += emphasis
        rows.append({"i": w["index"], "pitch": pitch, "pitch_st": pitch_st, "loud": loud, "loud_db": loud_db, "rate": rate,
                     "pause_after_ms": max(0, gap), "emphasis": emphasis})
    facts = dict(counts, words=len(words),
                 speaker_median_f0_hz=None if speaker_hz is None else round(speaker_hz, 2),
                 speaker_median_loudness_dbfs=None if speaker_loud is None else round(speaker_loud, 1),
                 speaker_median_syllables_per_second=None if speaker_rate is None else round(speaker_rate, 2))
    return rows, facts


# --- the recording ----------------------------------------------------------------------------------------------------------


def read_wav(path):
    """The samples of a 16 kHz mono 16-bit PCM wav (what prosody.sh makes) as floats in -1..1, and their count."""
    with wave.open(path, "rb") as w:
        if w.getframerate() != SAMPLE_RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise Refusal("audio_not_16k_mono")
        raw = w.readframes(w.getnframes())
    return raw


def measure_audio(path, th):
    """(f0, power, hop, versions): pyin's track (Hz, None where unvoiced) and the frames' mean power, one entry per frame, from a wav."""
    import numpy as np
    import librosa

    raw = read_wav(path)
    y = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    hop, frame = int(th["hop_length"]), int(th["frame_length"])
    if len(y) < frame:
        y = np.pad(y, (0, frame - len(y)))
    f0, _, _ = librosa.pyin(y, fmin=float(th["fmin_hz"]), fmax=float(th["fmax_hz"]), sr=SAMPLE_RATE, frame_length=frame,
                            hop_length=hop, fill_na=np.nan)
    rms = librosa.feature.rms(y=y, frame_length=frame, hop_length=hop, center=True)[0]
    n = min(len(f0), len(rms))
    track = [None if not np.isfinite(v) else float(v) for v in f0[:n]]
    power = [float(v) * float(v) for v in rms[:n]]
    return track, power, hop / float(SAMPLE_RATE), {"librosa": librosa.__version__, "numpy": np.__version__,
                                                      "python": "%d.%d.%d" % sys.version_info[:3]}


def read_words(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict) or not isinstance(doc.get("words"), list) or len(doc["words"]) > MAX_WORDS:
        raise Refusal("transcript_not_valid")
    words = []
    for k, w in enumerate(doc["words"]):
        ok = isinstance(w, dict) and w.get("index") == k and isinstance(w.get("text"), str) \
            and all(isinstance(w.get(key), (int, float)) and not isinstance(w.get(key), bool) for key in ("start", "end")) \
            and 0 <= w["start"] <= w["end"]
        if not ok:
            raise Refusal("transcript_not_valid")
        words.append({"index": k, "text": w["text"], "start": float(w["start"]), "end": float(w["end"])})
    language = doc.get("language") if isinstance(doc.get("language"), str) else ""
    return words, language


def run(audio, transcript, out, thresholds):
    th, digest = load_thresholds(thresholds)
    words, language = read_words(transcript)
    f0, power, hop, versions = measure_audio(audio, th)
    rows, facts = analyse(words, language, f0, power, hop, th)
    facts.update(provider="librosa-pyin", librosa_version=versions["librosa"], numpy_version=versions["numpy"],
                 python_version=versions["python"], thresholds_sha256=digest, audio_seconds=round(len(power) * hop, 3))
    doc = {"schema_version": SCHEMA_VERSION, "words": rows, "facts": facts}
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, out)


def selfcheck(thresholds=None):
    """The build's check, with the values of the thresholds file (the same call `measure_audio` makes): librosa imports, pyin tracks one second of
    a generated 220 Hz tone to within a semitone, and feature.rms gives one finite, positive value for each frame."""
    import numpy as np
    import librosa

    th, _ = load_thresholds(thresholds or os.path.join(os.path.dirname(os.path.abspath(__file__)), "prosody-thresholds.json"))
    hop, frame = int(th["hop_length"]), int(th["frame_length"])
    t = np.arange(SAMPLE_RATE) / SAMPLE_RATE
    y = (0.5 * np.sin(2 * np.pi * 220.0 * t) + 0.25 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    f0, _, _ = librosa.pyin(y, fmin=float(th["fmin_hz"]), fmax=float(th["fmax_hz"]), sr=SAMPLE_RATE, frame_length=frame, hop_length=hop,
                            fill_na=np.nan)
    found = f0[np.isfinite(f0)]
    if len(found) < 20 or abs(12 * math.log2(float(np.median(found)) / 220.0)) > 1.0:
        raise Refusal("selfcheck_pyin_failed")
    rms = librosa.feature.rms(y=y, frame_length=frame, hop_length=hop, center=True)[0]
    if len(rms) < SAMPLE_RATE // hop or not bool(np.all(np.isfinite(rms))) or not bool(np.all(rms > 0)):
        raise Refusal("selfcheck_rms_failed")
    print(json.dumps({"librosa": librosa.__version__, "numpy": np.__version__, "python": "%d.%d.%d" % sys.version_info[:3],
                      "pyin_median_hz": round(float(np.median(found)), 2)}))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--audio")
    p.add_argument("--transcript")
    p.add_argument("--out")
    p.add_argument("--thresholds")
    p.add_argument("--selfcheck", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.selfcheck:
            selfcheck(args.thresholds)
        elif args.audio and args.transcript and args.out and args.thresholds:
            run(args.audio, args.transcript, args.out, args.thresholds)
        else:
            raise Refusal("usage")
    except Refusal as e:
        print("refused: %s" % e, file=sys.stderr)
        return 1
    except Exception as e:   # a closed code: an exception's text could quote the transcript
        print("refused: internal_%s" % e.__class__.__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
