"""VQ-P5 review (findings 6 and 7): the mix command is built once at planning, before anything is drawn, and a failing render stops the sound's passes at once. Offline."""
from __future__ import annotations

import json
import os
import sys
import threading
import time

import pytest

import renderer_kit as K
from renderer_kit import oh_defaults  # noqa: F401
import _media
import _render
from _text import Refusal

pytestmark = pytest.mark.usefixtures("oh_defaults")


def dry_render(tmp_path, monkeypatch, **over):
    data, edl, beats, vocab = K.hf_documents(tmp_path)
    edl["source"]["has_audio"] = True
    (tmp_path / "edl.json").write_text(json.dumps(edl))
    (tmp_path / "beats.json").write_text(json.dumps(beats))
    monkeypatch.setattr(_render, "check_recording", lambda *a, **k: {})
    args = dict(edl_path=str(tmp_path / "edl.json"), beats_path=str(tmp_path / "beats.json"), src="unused.mp4", out=str(tmp_path / "out"), platform_path=str(K.INSTAGRAM),
                vocabulary_path=str(K.VOCABULARY), asset_files={}, asset_sha256s={}, ffmpeg="ffmpeg", ffprobe="ffprobe", browser={"path": "chrome"}, dry_run=True)
    args.update(over)
    return _render.render(**args)


def test_the_mix_command_is_built_at_planning_so_a_dry_run_sees_its_refusals(tmp_path, monkeypatch):
    calls = []
    real = _media.mix_argv
    monkeypatch.setattr(_media, "mix_argv", lambda *a, **k: calls.append(1) or real(*a, **k))
    out = dry_render(tmp_path, monkeypatch)
    assert out["dry_run"] is True and calls == [1]                     # once, before anything was drawn (a dry run draws nothing)

    def too_long(*a, **k):
        raise Refusal("graph_too_long", "mix")
    monkeypatch.setattr(_media, "mix_argv", too_long)
    with pytest.raises(Refusal) as caught:
        dry_render(tmp_path, monkeypatch)
    assert caught.value.code == "graph_too_long"


def test_a_command_run_with_a_cancel_is_killed_when_the_cancel_is_stopped_and_a_later_one_is_not_started():
    cancel = _media.Cancel()
    started, took = time.time(), {}

    def worker():
        try:
            _media.run([sys.executable, "-c", "import time; time.sleep(60)"], 120, cancel=cancel)
        except _media.ToolError as exc:
            took["code"] = exc.code
    thread = threading.Thread(target=worker)
    thread.start()
    time.sleep(0.5)
    cancel.stop()
    thread.join(10)
    assert not thread.is_alive() and took["code"] == "cancelled" and time.time() - started < 15
    assert cancel.procs == set()
    with pytest.raises(_media.ToolError) as caught:
        _media.run(["/nonexistent/never-started"], 5, cancel=cancel)       # not even started: no tool_not_runnable
    assert caught.value.code == "cancelled"


def test_the_sound_passes_do_not_start_after_the_render_failed(tmp_path):
    cancel = _media.Cancel()
    cancel.stop()
    plan = {"src": "x", "fps": 30, "out_frames": 30, "kept": [[0, 30]], "fade": 0.015, "has_audio": True,
            "audio": {"mix_file": "mix.wav", "loudness": {"integrated_lufs": -14, "true_peak_db": -1, "aac_margin_db": 0.5, "lra": 11}, "measured": None, "master": None, "voice_lufs": None}}
    with pytest.raises(_media.ToolError) as caught:
        _media.sound_passes("/nonexistent/ffmpeg", plan, str(tmp_path), lambda: 60.0, cancel)
    assert caught.value.code == "cancelled" and os.listdir(tmp_path) == []
