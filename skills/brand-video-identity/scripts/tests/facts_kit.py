"""Builders of exported facts files for the tests of brand-video-identity. Every id, figure and name is invented."""
from __future__ import annotations

import json
from pathlib import Path


def facts(vid: str, kind: str, cuts_pm=4.0, wpm=179.0, hard=10, soft=0, fade=0, count=None, duration=60.0, band=3, question=False, **over) -> dict:
    count = hard + soft + fade if count is None else count
    body = {
        "schema_version": 1, "reference": vid, "kind": kind, "platform": "clipsite", "measured_at": "2026-12-01T10:00:00Z", "exported_at": "2026-12-13T10:00:00Z",
        "source": {"duration_s": duration, "width": 1080, "height": 1920, "fps": 30.0, "aspect": "9:16", "upload_date": "20261101", "views": 1000, "likes": 10,
                   "comments": 1, "subtitles": "auto", "frames_measured": True},
        "speech": {"method": "subtitles", "words": 200, "wpm": wpm, "cues": 40, "words_per_cue": {"mean": 5.0, "p50": 5.0, "max": 8.0},
                   "cue_seconds": {"mean": 1.5, "p50": 1.4}, "first_word_s": 0.0, "words_first_3s": 11, "speech_ends_s": 58.0},
        "format": {"method": "subtitles", "pauses": [], "beats": [], "beat_count": 3, "beat_seconds": {"mean": 20.0, "p50": 20.0},
                   "hook": {"end_s": 5.0, "words": 14, "question": question, "digit": False}},
        "cuts": {"method": "ffmpeg:scdet", "threshold": 10.0, "count": count, "per_minute": cuts_pm, "first_cut_s": 2.0, "first_3s": 0,
                 "shot_seconds": {"mean": 5.0, "p50": 4.0, "min": 1.0, "max": 20.0}, "times_s": []},
        "transitions": {"method": "heuristic:scdet-profile", "hard": hard, "soft": soft, "fade_black": fade},
        "motion": {"method": "ffmpeg:tblend", "energy_mean": 3.0, "energy_p90": 6.0, "series_1s": []},
        "zoom": {"method": "unknown", "events": None, "scale_max": None},
        "colour": {"method": "ffmpeg:signalstats", "luma_mean": 120.0, "saturation_mean": 15.0, "palette": ["#112233"]},
        "captions_on_screen": {"method": "heuristic:edge-band", "bands": [], "likely_band": band, "words": None},
        "audio": {"method": "deep-filter:residual+ebur128", "music_share": 0.9, "bed_db_under_voice": -31.5, "bed_db_in_pauses": -25.0, "ducking_db": 6.5,
                  "sfx_per_minute": 4.0},
    }
    for path, value in over.items():
        node = body
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return body


def write(folder: Path, vid: str, kind: str, **kw) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{vid}.json"
    path.write_text(json.dumps(facts(vid, kind, **kw)), encoding="utf-8")
    return path


def vid(n: int) -> str:
    return f"{n:016x}"


# The eight cut rates of the real run (as fictional fixtures): two editing styles that the median of all eight describes neither of.
CUT_RATES = [0.0, 0.0, 2.06, 2.06, 6.81, 9.21, 9.26, 14.33]
# Speech rate: one style of speaking; no split.
WPMS = [138.0, 152.0, 170.0, 179.0, 179.0, 190.0, 204.0, 259.0]
