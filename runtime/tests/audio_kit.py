"""The kit of the tests of the audio library and the sounds of a video (runtime/audio_library.py, runtime/ops_audio.py, the review's `audio`, the step's mix): a tiny synthetic
WAV made with the standard library, (the fake `audio-normalise` and the audio of the fake `render` are in media_kit.FakeEngine). Not a test file. No Docker is started, no real audio is used, every name is invented.
"""
from __future__ import annotations

import hashlib
import math
import os
import struct
import wave
from pathlib import Path


def sha(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def tone(path, *, seconds: float = 0.5, hertz: float = 440.0, rate: int = 8000) -> str:
    """A synthetic mono WAV of a sine tone, made here; returns the path as a string."""
    frames = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hertz * i / rate))) for i in range(int(seconds * rate)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return str(path)


# --- the world of a video with a library (media_kit's world, the fake engine, the operations of runtime/ops_audio.py) ----------------------------------------------------------

import standin_tree as st  # noqa: E402

ops_audio = st.load("ops_audio")
audio_library = st.load("audio_library")
audio_set = st.load("audio_set")


def use_engine(world, monkeypatch) -> None:
    """The renderer of the operations is the world's fake engine."""
    monkeypatch.setattr(ops_audio, "_engine_of", lambda ctx: world["engine"])


def add_item(world, kind="music", name="calm-loop", licence="my own track", seconds=0.5, hertz=440.0) -> dict:
    """One sound imported into the world's project library through the operation; returns the item's row."""
    path = tone(Path(world["tmp"]) / f"{name}.wav", seconds=seconds, hertz=hertz)
    done = ops_audio.audio_import(world["path"], path, kind, licence, item_id=name, confirm=True, channel="terminal")
    assert done["stored"] is True, done
    return done["item"]


def refused(call, *args, **kw) -> str:
    """The text of the OpsError a call raises (the test fails when it does not raise)."""
    import ops_core
    try:
        call(*args, **kw)
    except ops_core.OpsError as e:
        return str(e)
    raise AssertionError("no refusal")


# `loudness_measured` as the renderer answers it: the exact outputs of providers/renderer/_render.py `loudness_summary` (branch vq/p5-mix, run offline on the four modes of
# `_media.sound_passes`; the renderer is not importable from this checkout). `mode` always; `input_i` and `input_tp` exactly when the mode is not `silent`; `limiter` only after a limiter round.
MEASURED = {
    "linear": {"mode": "linear", "input_i": -23.4, "input_tp": -6.1},
    "limited": {"mode": "limited", "input_i": -23.4, "input_tp": -6.1, "limiter": {"gain_db": 6.5, "limit_db": -1.5}},
    "dynamic": {"mode": "dynamic", "input_i": -23.4, "input_tp": -6.1, "limiter": {"gain_db": 9.4, "limit_db": -1.5}},
    "silent": {"mode": "silent"},
}
