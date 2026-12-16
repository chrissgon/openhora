"""What the prosody tests share: a synthetic "voice" and the hand-written fictional transcript that goes with it.

The voice is a harmonic tone (a fundamental and three overtones, the shape pyin tracks like a vowel) that ffmpeg's aevalsrc builds sample by
sample from a table of words: each word has its own start and end, base pitch, a glide in semitones across the word and a level. The pitch
is the integral of the frequency (a running phase), so a glide has no jumps. A word may instead be noise (an unvoiced fricative). Silence
is between the words. Nothing here is a recording of a person.
"""
import json
import subprocess

SAMPLE_RATE = 16000
BASE_HZ = 120.0
BASE_AMP = 0.10

# index, text, syllables, start, end, hz, glide in semitones across the word, amplitude, kind
#   the expectations are what a listener hears: the three words after the baseline are a rise, a fall and a level step;
#   "home" is a word held twice as long, "quickly" a two-syllable word said in the time of one, "shh" is noise (no pitch), "Right" is higher and louder.
WORDS = [
    (0, "Please", 1, 0.20, 0.50, BASE_HZ, 0.0, BASE_AMP, "tone"),
    (1, "bring", 1, 0.70, 1.00, BASE_HZ, 0.0, BASE_AMP, "tone"),
    (2, "the", 1, 1.10, 1.40, BASE_HZ, 0.0, BASE_AMP, "tone"),
    (3, "red", 1, 1.60, 1.90, BASE_HZ, 4.0, BASE_AMP, "tone"),          # rise
    (4, "box", 1, 2.60, 2.90, BASE_HZ, -4.0, BASE_AMP, "tone"),         # fall, after a pause of 700 ms
    (5, "now", 1, 3.10, 3.40, BASE_HZ, 0.0, BASE_AMP * 2.0, "tone"),    # 6 dB louder
    (6, "home", 1, 3.60, 4.20, BASE_HZ, 0.0, BASE_AMP, "tone"),         # held twice as long: slow
    (7, "quickly", 2, 4.40, 4.70, BASE_HZ, 0.0, BASE_AMP, "tone"),      # two syllables in the time of one: fast
    (8, "shh", 0, 4.90, 5.20, 0.0, 0.0, BASE_AMP, "noise"),             # unvoiced
    (9, "Right", 1, 5.40, 5.70, BASE_HZ * 2 ** (4 / 12.0), 0.0, BASE_AMP * 2.0, "tone"),   # 4 semitones up and 6 dB louder: emphasis
    (10, "okay", 2, 5.90, 6.50, BASE_HZ, 0.0, BASE_AMP, "tone"),
    (11, "then", 1, 6.60, 6.90, BASE_HZ, 0.0, BASE_AMP, "tone"),
]
DURATION = 7.2


def expression():
    """The aevalsrc expression of the voice: the phase runs on a state variable, the frequency and the level come from the table."""
    freq, amp, noise = [], [], []
    for _, _, _, start, end, hz, glide, level, kind in WORDS:
        gate = "between(t,%.3f,%.3f)" % (start, end)
        if kind == "noise":
            noise.append("%s*%.4f*(random(1)*2-1)" % (gate, level))
            continue
        freq.append("%s*%.4f*pow(2,%.3f*(t-%.3f)/%.3f/12)" % (gate, hz, glide, start, end - start))
        amp.append("%s*%.4f" % (gate, level))
    phase = "0*st(0,ld(0)+2*PI*(%s)/%d)" % ("+".join(freq), SAMPLE_RATE)
    tone = "(%s)*(sin(ld(0))+0.5*sin(2*ld(0))+0.33*sin(3*ld(0))+0.25*sin(4*ld(0)))/1.5" % "+".join(amp)
    return "%s+%s+%s" % (phase, tone, "+".join(noise))


def ffmpeg_args(out_path):
    """The ffmpeg arguments (after the program's name) that write the voice as a 16 kHz mono 16-bit wav."""
    return ["-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            "aevalsrc='%s':s=%d:d=%.2f" % (expression(), SAMPLE_RATE, DURATION), "-ac", "1", "-ar", str(SAMPLE_RATE),
            "-c:a", "pcm_s16le", str(out_path)]


def build_voice(ffmpeg, out_path):
    """Write the voice with `ffmpeg` (a program name or path). Raises when ffmpeg fails."""
    subprocess.run([ffmpeg] + ffmpeg_args(out_path), check=True, capture_output=True, timeout=120)


def transcript(language="en"):
    """The fictional transcript of the voice, in the shape of transcript.schema.json (what check_transcript accepts)."""
    words = [{"index": i, "text": text, "start": start, "end": end, "segment": 0} for i, text, _, start, end, *_ in WORDS]
    segments = [{"index": 0, "start": words[0]["start"], "end": words[-1]["end"], "text": " ".join(w["text"] for w in words),
                 "first_word": 0, "last_word": len(words) - 1}]
    facts = {k: None for k in ("provider", "whisper_cpp_tag", "whisper_cpp_commit", "image_id", "cpu_arch", "cpu_flags", "model", "timestamps",
                               "flags", "language_requested", "language_detected", "segment_unit", "input_duration", "wall_seconds",
                               "words_without_timing", "clamped_words", "dropped_annotations")}
    return {"schema_version": 1, "language": language, "duration": DURATION, "words": words, "segments": segments, "facts": facts}


def write_transcript(path, language="en"):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(transcript(language), f)
