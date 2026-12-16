"""Synthetic videos for the audio facts: a public-domain voice (fixtures/speech-public-domain.mp3, see its SOURCE.md) mixed with a music-like bed made of three
tones that drops by a known number of dB while the voice speaks, optionally with short beeps as sound effects; and a long video of tones and noise for the
timing. Built with the host's ffmpeg; nothing here reaches a network."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
VOICE = FIXTURES / "speech-public-domain.mp3"
LEAD = 4.0          # seconds of bed alone before the voice and after it: the pauses the bed level in pauses is read from
BED_DB = -5.0       # the level of the three tones before any duck: about -22 LUFS, above the residual the separation leaves under the voice (see the decision entry)
BEEP_AT = (1.2, 2.2, 3.2)        # seconds from the start of the video, in the bed-alone lead; the same offsets are used again after the voice


def have_ffmpeg() -> bool:
    import shutil
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def run(args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + args, check=True, stdin=subprocess.DEVNULL)


def voice_seconds(voice=VOICE) -> float:
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(voice)], capture_output=True, text=True, check=True)
    return float(done.stdout.strip())


def speech_intervals(voice=VOICE):
    """[(start, end)] in seconds of the voice file where it is not silent (silencedetect at -38 dB, gaps of at least 0.25 s)."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(voice), "-af", "silencedetect=n=-38dB:d=0.25", "-f", "null", "-"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", done.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", done.stderr)]
    length, spans, at = voice_seconds(voice), [], 0.0
    for start, end in zip(starts, ends + [length] * (len(starts) - len(ends))):
        if start > at:
            spans.append((at, start))
        at = end
    if at < length:
        spans.append((at, length))
    return spans


def make_mix(path, duck_db, bed_db=BED_DB, beeps=False, voice=VOICE):
    """A small video (black, 160x288, aac sound) of LEAD seconds of the bed, the voice over the bed, LEAD seconds of the bed. The bed is three tones at `bed_db`
    that drop by `duck_db` dB while the voice speaks (the speech spans of the voice file). With `beeps`, six 120 ms beeps are added to the bed in the pauses.
    Returns the length in seconds."""
    length = voice_seconds(voice)
    total = length + 2 * LEAD
    spans = "+".join("between(t,%.3f,%.3f)" % (a + LEAD, b + LEAD) for a, b in speech_intervals(voice))
    graph = ("[0:a]aresample=48000,aformat=channel_layouts=mono,adelay=%d,apad=whole_dur=%.3f[v];" % (int(LEAD * 1000), total) +
             "".join("sine=f=%s:r=48000:d=%.3f[s%d];" % (f, total, i) for i, f in enumerate(("110", "440", "659.25"))) +
             "[s0][s1][s2]amix=inputs=3:normalize=0,volume=%gdB,volume=%gdB:enable='%s':eval=frame[b];" % (bed_db, -duck_db, spans))
    if beeps:
        times = list(BEEP_AT) + [LEAD + length + t for t in (0.8, 1.8, 2.8)]
        gone = "+".join("between(t,%.2f,%.2f)" % (t, t + 0.12) for t in times)
        graph += ("sine=f=1000:r=48000:d=%.3f,volume=4.5,volume=0:enable='1-(%s)'[p];[b][p]amix=inputs=2:normalize=0:duration=longest[bb];"
                  "[v][bb]amix=inputs=2:normalize=0:duration=longest[a]" % (total, gone))
    else:
        graph += "[v][b]amix=inputs=2:normalize=0:duration=longest[a]"
    run(["-i", str(voice), "-f", "lavfi", "-i", "color=c=black:s=160x288:r=10:d=%.3f" % total, "-filter_complex", graph, "-map", "1:v", "-map", "[a]", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-t", "%.3f" % total, str(path)])
    return total


def make_stems(voice_path, bed_path, duck_db, leak_db, bed_db=BED_DB, voice=VOICE):
    """Two wav files for a separation that leaks: the voice stem (the voice with the bed in it at `leak_db`, the music a real separator leaves in the voice) and the bed
    stem (the three tones at `bed_db`, `duck_db` lower while the voice speaks), both LEAD seconds longer at each end, as make_mix builds them. Returns the length in seconds."""
    length = voice_seconds(voice)
    total = length + 2 * LEAD
    spans = "+".join("between(t,%.3f,%.3f)" % (a + LEAD, b + LEAD) for a, b in speech_intervals(voice))
    tones = "".join("sine=f=%s:r=48000:d=%.3f[s%d];" % (f, total, i) for i, f in enumerate(("110", "440", "659.25")))
    graph = ("[0:a]aresample=48000,aformat=channel_layouts=mono,adelay=%d,apad=whole_dur=%.3f[v];" % (int(LEAD * 1000), total) + tones +
             "[s0][s1][s2]amix=inputs=3:normalize=0,volume=%gdB,volume=%gdB:enable='%s':eval=frame,asplit[b][l];" % (bed_db, -duck_db, spans) +
             "[l]volume=%gdB[leak];[v][leak]amix=inputs=2:normalize=0:duration=longest[voice]" % leak_db)
    run(["-i", str(voice), "-filter_complex", graph, "-map", "[voice]", "-t", "%.3f" % total, "-ar", "48000", "-ac", "1", str(voice_path),
         "-map", "[b]", "-t", "%.3f" % total, "-ar", "48000", "-ac", "1", str(bed_path)])
    return total


def make_timing_video(path, seconds, voice=VOICE):
    """A `seconds`-long 720x1280 video at 30 frames per second (a test pattern) with the voice looped over a tone and pink noise: the size of what the
    fetcher keeps, for the measure's timing."""
    run(["-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30:d=%d" % seconds, "-stream_loop", "-1", "-i", str(voice), "-f", "lavfi", "-i", "sine=f=220:r=48000",
         "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:a=0.05", "-filter_complex",
         "[1:a]aresample=48000[v];[2:a]volume=-12dB[t];[v][t][3:a]amix=inputs=3:normalize=0:duration=first[a]", "-map", "0:v", "-map", "[a]", "-t", str(seconds),
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "32", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(path)])
