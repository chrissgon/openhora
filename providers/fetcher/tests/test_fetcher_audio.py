"""The audio facts: the arithmetic from given loudness series (no container, no ffmpeg), the log reader, the temporary folder that holds every audio file,
and the block's behaviour when the separation is missing, fails or runs long (a stand-in separator script). Fictional names only; nothing here reaches a
network."""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys

import pytest

import fetcher_audio_kit as audio_kit
import fetcher_kit as K
import _measure as M
import ytdlp


# --- series builders -----------------------------------------------------------------------------------------------------------------------

def speech_series(frames=600, burst=30, gap=8):
    """The voice's momentary loudness: bursts of `burst` frames at -25 LUFS with `gap` frames of silence between them, from frame 40 on (4 s of no voice first)."""
    voice, i = [-120.0] * frames, 40
    while i < frames:
        for j in range(i, min(frames, i + burst)):
            voice[j] = -25.0 - (j % 3)
        i += burst + gap
    return voice


def bed_series(voice, level=-30.0, duck=0.0):
    """A bed at `level` LUFS that sits `duck` dB lower while the voice speaks, with the 4-frame ramp a 400 ms window gives, and a little wobble."""
    out = []
    for i, v in enumerate(voice):
        speaking = v >= M.VOICE_GATE_LUFS
        out.append(level - (duck if speaking else 0.0) + (0.2 if i % 2 else -0.2))
    return out


@pytest.mark.parametrize("duck", [0.0, 3.0, 6.0, 12.0])
def test_a_bed_that_drops_by_n_db_under_the_voice_gives_a_ducking_within_one_db_of_n(duck):
    voice = speech_series()
    figures = M.audio_figures(voice, bed_series(voice, duck=duck))
    assert abs(figures["ducking_db"] - duck) <= 1.0, figures
    assert figures["bed_db_in_pauses"] == pytest.approx(-30.0, abs=0.5) and figures["bed_db_under_voice"] == pytest.approx(-30.0 - duck, abs=0.5)
    assert figures["music_share"] == 1.0 and figures["sfx_per_minute"] == 0.0


def test_a_bed_that_gets_louder_when_the_voice_speaks_gives_a_negative_ducking():
    voice = speech_series()
    figures = M.audio_figures(voice, bed_series(voice, duck=-4.0))
    assert figures["ducking_db"] == pytest.approx(-4.0, abs=0.5)


def test_no_background_gives_a_share_of_zero_and_no_bed_figures():
    voice = speech_series()
    figures = M.audio_figures(voice, [-120.0] * len(voice))
    assert figures == {"music_share": 0.0, "bed_db_under_voice": None, "bed_db_in_pauses": None, "ducking_db": None, "sfx_per_minute": 0.0}


def test_a_bed_just_under_the_gate_does_not_count_and_one_at_the_gate_does():
    voice = speech_series()
    assert M.audio_figures(voice, [M.BED_GATE_LUFS - 0.1] * len(voice))["music_share"] == 0.0
    assert M.audio_figures(voice, [M.BED_GATE_LUFS] * len(voice))["music_share"] == 1.0


def test_the_share_is_the_share_of_all_frames_with_a_background():
    voice = speech_series(frames=400)
    bed = [-30.0] * 100 + [-120.0] * 300
    assert M.audio_figures(voice, bed)["music_share"] == 0.25


def test_fewer_frames_than_the_minimum_in_either_set_give_null_bed_figures():
    assert M.MIN_FRAMES == 30
    voice = [-25.0] * 40 + [-120.0] * 29      # 40 frames of speech, 29 of pause
    figures = M.audio_figures(voice, [-30.0] * 69)
    assert figures["bed_db_under_voice"] is None and figures["bed_db_in_pauses"] is None and figures["ducking_db"] is None and figures["music_share"] == 1.0
    voice = [-25.0] * 40 + [-120.0] * 30
    figures = M.audio_figures(voice, [-30.0] * 70)
    assert figures["bed_db_in_pauses"] == -30.0 and figures["ducking_db"] == 0.0
    assert M.audio_figures([], []) == {k: None for k in M.AUDIO_KEYS}
    assert M.audio_figures([-25.0] * 3, []) == {k: None for k in M.AUDIO_KEYS}, "the shorter series decides"


def test_the_series_are_cut_to_the_shorter_one():
    voice = speech_series(frames=600)
    assert M.audio_figures(voice, bed_series(voice)[:300]) == M.audio_figures(voice[:300], bed_series(voice)[:300])


def planted(peaks, height=12.0, length=4, frames=600, voice=None):
    bed = [-30.0 + (0.1 if i % 2 else -0.1) for i in range(frames)]
    for at in peaks:
        for j in range(at, min(frames, at + length)):
            bed[j] += height
    return bed, voice or [-120.0] * frames


def test_six_short_peaks_in_sixty_seconds_are_six_events_a_minute():
    bed, voice = planted([100, 180, 260, 340, 420, 500])
    assert M.audio_figures(voice, bed)["sfx_per_minute"] == 6.0


def test_a_peak_under_the_voice_counts_when_it_is_above_the_open_level_of_the_bed():
    voice = speech_series()
    bed = bed_series(voice, duck=10.0)
    for at in (200, 300, 400):
        for j in range(at, at + 3):
            bed[j] += 18.0 if voice[j] >= M.VOICE_GATE_LUFS else 0.0
    found = sum(1 for at in (200, 300, 400) if voice[at] >= M.VOICE_GATE_LUFS)
    assert found >= 2 and M.audio_figures(voice, bed)["sfx_per_minute"] == pytest.approx(found * 60 / 60.0, abs=0.01)


def test_a_bed_that_comes_back_up_in_the_short_pauses_between_sentences_is_not_an_event():
    voice = speech_series(gap=5)
    bed = bed_series(voice, duck=10.0)
    for i in range(1, len(bed)):              # the release: the first frames of a pause are already back at the open level
        if voice[i] < M.VOICE_GATE_LUFS and voice[i - 1] >= M.VOICE_GATE_LUFS:
            for j in range(i, min(len(bed), i + 5)):
                bed[j] = -30.0
    assert M.audio_figures(voice, bed)["sfx_per_minute"] == 0.0


def test_a_run_longer_than_the_maximum_is_a_change_of_the_music_and_a_small_rise_is_not_an_event():
    long_run, voice = planted([100], length=M.SFX_MAX_FRAMES + 1)
    assert M.audio_figures(voice, long_run)["sfx_per_minute"] == 0.0
    at_max, voice = planted([100], length=M.SFX_MAX_FRAMES)
    assert M.audio_figures(voice, at_max)["sfx_per_minute"] == 1.0
    small, voice = planted([100], height=M.SFX_MARGIN_DB - 1.0)
    assert M.audio_figures(voice, small)["sfx_per_minute"] == 0.0


def test_the_first_second_has_no_history_and_so_no_event():
    bed, voice = planted([3], length=3)
    assert M.audio_figures(voice, bed)["sfx_per_minute"] == 0.0
    bed, voice = planted([M.SFX_MIN_HISTORY + 1], length=3)
    assert M.audio_figures(voice, bed)["sfx_per_minute"] > 0.0


def test_the_per_minute_figure_uses_the_length_of_the_series():
    bed, voice = planted([100, 200], frames=300)
    assert M.audio_figures(voice, bed)["sfx_per_minute"] == 4.0        # 2 events in 30 s


@pytest.mark.skipif(not audio_kit.have_ffmpeg(), reason="no ffmpeg on this machine")
def test_a_voice_with_music_leaking_into_it_still_has_pauses_and_gives_the_ducking(tmp_path):
    """The real failure: a separated voice that carries the music at about -42 LUFS between phrases never falls under the absolute gate (-50), so every frame read as speech
    and the three bed figures were null. The stems are built by ffmpeg from the public-domain voice; the series are read from them with the measure's own reader."""
    voice_wav, bed_wav = tmp_path / "voice.wav", tmp_path / "bed.wav"
    audio_kit.make_stems(voice_wav, bed_wav, duck_db=6.0, leak_db=-20.0)
    voice = M.momentary(["-i", str(voice_wav), "-af", "ebur128"], str(tmp_path), 120)
    bed = M.momentary(["-i", str(bed_wav), "-af", "ebur128"], str(tmp_path), 120)
    pauses = voice[5:35]      # the bed alone with the leak: the 4 s lead (the first frames are the meter's start-up)
    assert min(pauses) > M.VOICE_GATE_LUFS, "the leak keeps the voice above the absolute gate, as on the real videos"
    figures = M.audio_figures(voice, bed)
    assert figures["ducking_db"] is not None and abs(figures["ducking_db"] - 6.0) <= 1.5, figures
    assert figures["bed_db_in_pauses"] > figures["bed_db_under_voice"]


def test_the_gate_follows_the_speakers_own_level():
    voice = [-20.0] * 100 + [-35.0] * 60                   # speech at -20; a leaked pause at -35, far above the absolute gate
    bed = [-44.0] * 100 + [-38.0] * 60
    figures = M.audio_figures(voice, bed)
    assert (figures["bed_db_under_voice"], figures["bed_db_in_pauses"], figures["ducking_db"]) == (-44.0, -38.0, 6.0)
    quiet = M.audio_figures([-20.0] * 100 + [-28.0] * 60, [-44.0] * 100 + [-38.0] * 60)      # 8 dB under: still speech, so no pause
    assert quiet["bed_db_in_pauses"] is None and quiet["ducking_db"] is None
    assert M.audio_figures([-60.0] * 100, [-30.0] * 100)["bed_db_under_voice"] is None, "no frame at the absolute gate: no speech"


# --- the log reader --------------------------------------------------------------------------------------------------------------------------

LOG = """[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] t: 0.0999792  TARGET:-23 LUFS    M:-120.7 S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] t: 0.2        TARGET:-23 LUFS    M: -23.4 S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] t: 0.3        TARGET:-23 LUFS    M: -inf S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] t: 0.4        TARGET:-23 LUFS    M:   nan S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] t: 0.5        TARGET:-23 LUFS    M:-163.5 S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0xaaaac4b2a2b0] Summary:
  Integrated loudness:
    I:         -70.0 LUFS
"""


def test_the_momentary_value_of_each_frame_is_read_and_silence_is_the_floor():
    assert M.loudness_series(LOG) == [-120.0, -23.4, -120.0, -120.0, -120.0]
    assert M.loudness_series("") == [] and M.loudness_series("size=N/A time=00:00:01.00") == []


# --- a stand-in separator: the plumbing, with the host's ffmpeg ---------------------------------------------------------------------------------

needs_ffmpeg = pytest.mark.skipif(not audio_kit.have_ffmpeg(), reason="no ffmpeg on this machine")

COPY_SEPARATOR = '''#!{python}
import json, os, shutil, sys
args = sys.argv[1:]
out, wav = args[args.index("-o") + 1], args[-1]
with open(os.environ["FAKE_SEPARATOR_LOG"], "a") as log:
    log.write(json.dumps({{"args": args, "cwd": os.getcwd()}}) + "\\n")
if os.environ.get("FAKE_SEPARATOR_MODE") == "sleep":
    import time
    time.sleep(30)
shutil.copy(wav, os.path.join(out, os.path.basename(wav)))
if os.environ.get("FAKE_SEPARATOR_MODE") == "fail":
    sys.exit(1)
'''


def fake_separator(tmp_path, monkeypatch, mode=""):
    path = tmp_path / "bin" / "deep-filter"
    path.parent.mkdir(exist_ok=True)
    path.write_text(COPY_SEPARATOR.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("FAKE_SEPARATOR_LOG", str(tmp_path / "separator.log"))
    monkeypatch.setenv("FAKE_SEPARATOR_MODE", mode)
    return str(path)


def tree(path):
    return sorted(os.path.join(root, name) for root, dirs, files in os.walk(path) for name in dirs + files)


def a_video(tmp_path):
    ref = tmp_path / "ref"
    ref.mkdir()
    audio_kit.make_mix(ref / "video.mp4", 6.0)
    return ref


@needs_ffmpeg
def test_a_separator_that_returns_the_whole_sound_as_the_voice_leaves_no_background(tmp_path, monkeypatch):
    ref, work = a_video(tmp_path), tmp_path / "work"
    work.mkdir()
    block = M.audio_facts(str(ref / "video.mp4"), str(work), fake_separator(tmp_path, monkeypatch))
    assert block["method"] == "deep-filter:residual+ebur128" and block["music_share"] == 0.0 and block["ducking_db"] is None and block["sfx_per_minute"] == 0.0
    call = json.loads((tmp_path / "separator.log").read_text().splitlines()[0])
    assert call["args"][:2] == ["-D", "-o"], "the delay is compensated"


@needs_ffmpeg
def test_every_audio_file_lives_in_the_temporary_folder_and_goes_with_it(tmp_path, monkeypatch):
    ref, work = a_video(tmp_path), tmp_path / "work"
    work.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("TMPDIR", str(elsewhere))
    separator = fake_separator(tmp_path, monkeypatch)
    before = (tree(ref), tree(elsewhere), tree(tmp_path / "bin"))
    block = M.audio_facts(str(ref / "video.mp4"), str(work), separator)
    assert block["method"] == "deep-filter:residual+ebur128"
    assert (tree(ref), tree(elsewhere), tree(tmp_path / "bin")) == before, "nothing was written beside the video, in the working folder or in TMPDIR"
    assert tree(work) == [], "the folder the audio was made in is gone"
    for line in (tmp_path / "separator.log").read_text().splitlines():
        call = json.loads(line)
        assert all(a.startswith(str(work)) for a in call["args"] if a.startswith("/")) and call["cwd"].startswith(str(work)), call


@needs_ffmpeg
@pytest.mark.parametrize("mode", ["fail", "sleep", "missing"])
def test_a_separation_that_fails_or_runs_long_or_is_missing_gives_an_unknown_block_and_leaves_no_file(tmp_path, monkeypatch, mode):
    ref, work = a_video(tmp_path), tmp_path / "work"
    work.mkdir()
    separator = fake_separator(tmp_path, monkeypatch, "" if mode == "missing" else mode)
    if mode == "missing":
        separator = str(tmp_path / "no-such-file")
    monkeypatch.setattr(M, "SEPARATE_SECONDS", 1)
    before = tree(ref)
    block = M.audio_facts(str(ref / "video.mp4"), str(work), separator)
    assert block == {"method": "unknown", "music_share": None, "bed_db_under_voice": None, "bed_db_in_pauses": None, "ducking_db": None, "sfx_per_minute": None}
    assert tree(work) == [] and tree(ref) == before


@needs_ffmpeg
def test_a_video_with_no_sound_gives_an_unknown_block(tmp_path):
    ref, work = tmp_path / "ref", tmp_path / "work"
    ref.mkdir()
    work.mkdir()
    audio_kit.run(["-f", "lavfi", "-i", "color=c=black:s=160x288:r=10:d=2", "-pix_fmt", "yuv420p", str(ref / "video.mp4")])
    assert M.audio_facts(str(ref / "video.mp4"), str(work))["method"] == "unknown" and tree(work) == []


@needs_ffmpeg
def test_a_failed_separation_does_not_stop_the_other_facts(tmp_path, monkeypatch):
    ref = a_video(tmp_path)
    (ref / "info.json").write_text(json.dumps(K.INFO))
    monkeypatch.setattr(M, "SEPARATOR", str(tmp_path / "no-such-file"))
    facts = M.build_facts(str(ref), K.REFERENCE, "asterlane", audio_dir=str(tmp_path))
    ytdlp.schema_check(facts, json.loads((K.FETCHER / "facts.schema.json").read_text()))
    assert facts["audio"]["method"] == "unknown" and facts["cuts"]["method"] == "ffmpeg:scdet" and facts["source"]["frames_measured"] is True
    assert [n for n in os.listdir(tmp_path) if n.startswith("audio-")] == []


# --- the block with no video, and an earlier block kept ---------------------------------------------------------------------------------------

def test_with_no_video_the_audio_block_is_not_fetched_and_an_earlier_measured_block_is_kept(tmp_path):
    ref = tmp_path / "ref"
    ref.mkdir()
    (ref / "info.json").write_text(json.dumps(K.INFO))
    first = M.build_facts(str(ref), K.REFERENCE, "asterlane")
    assert first["audio"] == M.audio_block_of("not_fetched") and first["audio"]["method"] == "not_fetched"
    assert set(M.no_frame_blocks()) >= {"audio", "cuts"}
    earlier = dict(first, audio={"method": "deep-filter:residual+ebur128", "music_share": 0.5, "bed_db_under_voice": -30.0, "bed_db_in_pauses": -24.0,
                                 "ducking_db": 6.0, "sfx_per_minute": 3.0})
    earlier["source"] = dict(first["source"], frames_measured=True)
    (ref / "facts.json").write_text(json.dumps(earlier))
    again = M.build_facts(str(ref), K.REFERENCE, "asterlane")
    assert again["audio"] == earlier["audio"]


def test_earlier_facts_with_no_audio_block_get_a_not_fetched_one_and_the_rest_is_kept(tmp_path):
    ref = tmp_path / "ref"
    ref.mkdir()
    (ref / "info.json").write_text(json.dumps(K.INFO))
    first = M.build_facts(str(ref), K.REFERENCE, "asterlane")
    older = {k: v for k, v in first.items() if k != "audio"}
    older["source"] = dict(first["source"], frames_measured=True)
    older["cuts"] = dict(first["cuts"], method="ffmpeg:scdet", count=3)
    (ref / "facts.json").write_text(json.dumps(older))
    again = M.build_facts(str(ref), K.REFERENCE, "asterlane")
    assert again["cuts"]["count"] == 3 and again["audio"]["method"] == "not_fetched"


def test_the_schema_requires_every_audio_figure_and_the_closed_method_words():
    schema = json.loads((K.FETCHER / "facts.schema.json").read_text())
    good = M.audio_block_of("unknown")
    ytdlp.schema_check(good, schema["properties"]["audio"])
    for edit in (lambda b: b.pop("ducking_db"), lambda b: b.update(extra=1), lambda b: b.update(method="demucs"), lambda b: b.update(music_share="0.5")):
        broken = dict(good)
        edit(broken)
        with pytest.raises(ValueError):
            ytdlp.schema_check(broken, schema["properties"]["audio"])
    assert "audio" not in schema["required"], "a file measured before the block existed is still read (the version stays 1)"


# --- the host side after a measure that fails -------------------------------------------------------------------------------------------------

AUDIO_SUFFIXES = (".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".pcm")


def audio_files(root):
    return [os.path.join(r, n) for r, _, names in os.walk(root) for n in names if n.lower().endswith(AUDIO_SUFFIXES)]


@pytest.mark.parametrize("how", ["leaves_audio", "reports_failure"])
def test_a_failing_measure_leaves_no_audio_file_and_no_run_folder_on_the_host(tmp_path, monkeypatch, how):
    files = {"voice.wav": K.text("RIFF"), "background.wav": K.text("RIFF"), "result.json": K.text({"ok": True, "code": None, "exit": 0, "seconds": None})}
    if how == "reports_failure":
        world = K.World(tmp_path, monkeypatch, measure_files={"voice.wav": K.text("RIFF")}, measure_result={"ok": False, "code": "measure_failed", "exit": 1, "seconds": None})
    else:
        world = K.World(tmp_path, monkeypatch, measure_files=files)
    (world.ref / "video.mp4").write_bytes(b"\0" * 64)
    (world.ref / "info.json").write_text(json.dumps(K.INFO))
    before = sorted(os.listdir(world.ref))
    code, out, _ = K.run_main(["measure", "--in", str(world.ref), "--out", str(world.ref / "facts.json"), "--reference", K.REFERENCE, "--platform", "asterlane"])
    assert code == 1 and out["ok"] is False and out["code"] == "measure_failed"
    assert sorted(os.listdir(world.ref)) == before and not (world.ref / "facts.json").exists()
    assert audio_files(tmp_path) == [], "the voice and the background are gone with the run's folder"
    assert [r for r in world.runs() if "-v" in r and any(x.endswith(":/in:ro") or x.endswith(":/in") for x in r)], "the measure ran with the reference read-only"
