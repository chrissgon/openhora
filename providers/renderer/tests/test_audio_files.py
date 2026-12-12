"""VQ-P5, the sound library's files: `_audio.audio_normalise` (what a person's audio file is made into), `_audio.load_files` and `read_library_wav` (what a render
accepts), and the host verb's argument checks. Every refusal code the package adds. Offline, synthetic, fictional."""
from __future__ import annotations

import hashlib
import os
import struct
import subprocess

import pytest

import renderer_kit as K
import _audio
from _text import Refusal

needs_media = pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
CAP = 1 << 28


def wav_bytes(frames=4800, rate=48000, channels=2, bits=16, fmt=1, trailing=b""):
    data = b"\x01\x00" * (frames * channels) if bits == 16 else b"\x01" * (frames * channels * bits // 8)
    head = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(data) + len(trailing), b"WAVE", b"fmt ", 16, fmt, channels, rate, rate * channels * bits // 8, channels * bits // 8, bits, b"data", len(data))
    return head + data + trailing


def write(path, data):
    path.write_bytes(data)
    return str(path), hashlib.sha256(data).hexdigest()


def refused(fn, *args, **kw):
    with pytest.raises(Refusal) as caught:
        fn(*args, **kw)
    return caught.value


# ---------------------------------------------------------------- what a render accepts

def test_a_file_in_the_librarys_form_is_read_and_its_digest_must_match(tmp_path):
    path, digest = write(tmp_path / "a.wav", wav_bytes(9600))
    got = _audio.read_library_wav("bed", path, digest, CAP)
    assert got["samples"] == 9600 and got["seconds"] == pytest.approx(0.2) and got["sha256"] == digest
    assert refused(_audio.read_library_wav, "bed", path, "0" * 64, CAP).code == "audio_hash"
    assert refused(_audio.read_library_wav, "bed", path, None, CAP).code == "audio_hash"
    assert refused(_audio.read_library_wav, "bed", path, digest.upper(), CAP).code == "audio_hash"


@pytest.mark.parametrize("data", [wav_bytes(rate=44100), wav_bytes(channels=1), wav_bytes(bits=24), wav_bytes(fmt=3, bits=32), wav_bytes(trailing=b"junk"), b"RIFF" + b"\0" * 40,
                                  b"not audio at all", b""])
def test_a_file_outside_the_librarys_form_is_audio_type(tmp_path, data):
    path, digest = write(tmp_path / "a.wav", data)
    assert refused(_audio.read_library_wav, "bed", path, digest, CAP).code == "audio_type"


def test_a_link_a_missing_file_a_folder_are_audio_type_and_a_big_file_is_audio_too_long(tmp_path):
    path, digest = write(tmp_path / "a.wav", wav_bytes())
    os.symlink(path, tmp_path / "l.wav")
    assert refused(_audio.read_library_wav, "bed", str(tmp_path / "l.wav"), digest, CAP).code == "audio_type"
    assert refused(_audio.read_library_wav, "bed", str(tmp_path / "none.wav"), digest, CAP).code == "audio_type"
    assert refused(_audio.read_library_wav, "bed", str(tmp_path), digest, CAP).code == "audio_type"
    assert refused(_audio.read_library_wav, "bed", path, digest, 100).code == "audio_too_long"


def test_a_file_longer_than_ten_minutes_is_audio_too_long(tmp_path):
    seconds = _audio.MAX_SECONDS + 1
    path, digest = write(tmp_path / "long.wav", wav_bytes(frames=48000 * seconds))
    assert refused(_audio.read_library_wav, "bed", path, digest, CAP).code == "audio_too_long"


AUDIO = {"bed": {"item": "calm"}, "sfx_by_event": {"cut": "whoosh", "card": None}, "sfx": [{"id": "s1", "item": "ding", "word": 1}]}


def test_every_item_the_section_names_has_a_file_and_every_file_is_named(tmp_path):
    assert _audio.items_named(AUDIO) == ["calm", "ding", "whoosh"] and _audio.items_named(None) == []
    files, digests = {}, {}
    for item in ("calm", "ding", "whoosh"):
        files[item], digests[item] = write(tmp_path / (item + ".wav"), wav_bytes(4800 + len(item)))
    assert sorted(_audio.load_files(AUDIO, files, digests, CAP)) == ["calm", "ding", "whoosh"]
    short = {k: v for k, v in files.items() if k != "ding"}
    err = refused(_audio.load_files, AUDIO, short, digests, CAP)
    assert (err.code, err.field) == ("audio_missing", "ding")
    extra = dict(files, other=files["ding"])
    err = refused(_audio.load_files, AUDIO, extra, digests, CAP)
    assert (err.code, err.field) == ("audio_unused", "other")
    assert refused(_audio.load_files, None, {"x": files["ding"]}, {}, CAP).code == "audio_unused"      # no section: no file is welcome
    assert _audio.load_files(None, {}, {}, CAP) == {}
    assert refused(_audio.load_files, AUDIO, files, dict(digests, calm="1" * 64), CAP).code == "audio_hash"


# ---------------------------------------------------------------- what the verb makes

def make(tmp_path, name, *args):
    out = tmp_path / name
    subprocess.run([K.FFMPEG, "-y", "-v", "error", "-nostdin", *args, str(out)], check=True, capture_output=True)
    return str(out)


def normalise(src, out):
    return _audio.audio_normalise(source=src, out_dir=str(out), ffmpeg=K.FFMPEG, ffprobe=K.FFPROBE, max_bytes=CAP)


@needs_media
@pytest.mark.parametrize("name, args", [("m.wav", ["-f", "lavfi", "-i", "sine=f=440:d=1:r=44100", "-ac", "1"]), ("m.flac", ["-f", "lavfi", "-i", "sine=f=440:d=1:r=22050"]),
                                        ("m.mp3", ["-f", "lavfi", "-i", "sine=f=440:d=1"]), ("m.ogg", ["-f", "lavfi", "-i", "sine=f=440:d=1", "-c:a", "libvorbis"]),
                                        ("m.m4a", ["-f", "lavfi", "-i", "sine=f=440:d=1", "-c:a", "aac"])])
def test_each_listed_container_becomes_the_librarys_form_and_the_name_is_its_own_hash(tmp_path, name, args):
    try:
        src = make(tmp_path, name, *args)
    except subprocess.CalledProcessError:
        pytest.skip("this ffmpeg cannot make " + name)
    made = normalise(src, tmp_path / "lib")
    path = tmp_path / "lib" / made["file"]
    data = path.read_bytes()
    assert made["file"] == "audio-%s.wav" % hashlib.sha256(data).hexdigest()[:12] and made["sha256"] == hashlib.sha256(data).hexdigest()
    assert made["source_sha256"] == hashlib.sha256(open(src, "rb").read()).hexdigest() and made["bytes"] == len(data)
    assert _audio.library_facts(data[:_audio.HEADER_BYTES], len(data)) is not None and 0.9 < made["seconds"] < 1.2
    assert oct(path.stat().st_mode & 0o777) == "0o400"
    again = normalise(src, tmp_path / "lib")
    assert again == made                                             # the same file makes the same bytes, and the file already there is left alone
    assert sorted(os.listdir(tmp_path / "lib")) == [made["file"]]    # no scratch left behind


@needs_media
def test_a_file_the_first_bytes_do_not_name_is_audio_type_whatever_it_is_called(tmp_path):
    for name, data in (("a.wav", b"hello, this is text"), ("b.mp3", b""), ("c.wav", b"\x00" * 64), ("d.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 32)):
        (tmp_path / name).write_bytes(data)
        assert refused(normalise, str(tmp_path / name), tmp_path / "lib").code == "audio_type", name
    assert not (tmp_path / "lib").exists() or os.listdir(tmp_path / "lib") == []


@needs_media
def test_a_video_without_sound_is_refused_and_a_broken_file_is_audio_corrupt(tmp_path):
    silent = make(tmp_path, "v.mp4", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1", "-pix_fmt", "yuv420p")
    assert refused(normalise, silent, tmp_path / "lib").code in ("audio_type", "audio_unreadable", "audio_corrupt")
    good = make(tmp_path, "g.flac", "-f", "lavfi", "-i", "sine=f=440:d=1")
    data = bytearray(open(good, "rb").read())
    data[100:len(data) - 100] = b"\x55" * (len(data) - 200)          # the header says FLAC; the frames are noise
    (tmp_path / "bad.flac").write_bytes(bytes(data))
    assert refused(normalise, str(tmp_path / "bad.flac"), tmp_path / "lib").code in ("audio_corrupt", "audio_type")
    assert refused(normalise, str(tmp_path / "gone.wav"), tmp_path / "lib").code in ("audio_type", "audio_unreadable")
