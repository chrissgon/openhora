"""VQ-P5, the sound library's files: `_audio.audio_normalise` (what a person's audio file is made into), `_audio.load_files` and `read_library_wav` (what a render
accepts), and the host verb's argument checks. Every refusal code the package adds. Offline, synthetic, fictional."""
from __future__ import annotations

import hashlib
import os
import re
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


# ---------------------------------------------------------------- the one exact form (VQ-P5 review, finding 3)

def canonical(frames=4800, payload=None):
    import _audio
    data = payload if payload is not None else b"\x01\x00" * (2 * frames)
    return _audio.canonical_header(len(data)) + data


def test_a_file_with_two_fmt_chunks_or_any_other_chunk_is_not_the_librarys_form(tmp_path):
    """The WAV demuxer of ffmpeg reads the FIRST `fmt ` chunk, a parser reading the last would be told another form: no second chunk is allowed at all."""
    import _audio
    data = os.urandom(48000 * 4)

    def fmt(f, ch, rate, bits):
        align = ch * bits // 8
        return b"fmt " + struct.pack("<IHHIIHH", 16, f, ch, rate, rate * align, align, bits)
    body = b"WAVE" + fmt(7, 1, 8000, 8) + fmt(1, 2, 48000, 16) + b"data" + struct.pack("<I", len(data)) + data      # mu-law, 8 kHz, mono, then PCM
    two = b"RIFF" + struct.pack("<I", len(body)) + body
    path, digest = write(tmp_path / "two.wav", two)
    assert _audio.library_facts(two[:4096], len(two)) is None and refused(_audio.read_library_wav, "bed", path, digest, CAP).code == "audio_type"
    good = canonical()
    for blob in (good[:36] + b"LIST" + struct.pack("<I", 4) + b"INFO" + good[36:],               # a chunk before data
                 good + b"LIST" + struct.pack("<I", 4) + b"INFO",                               # a chunk after it
                 good[:4] + struct.pack("<I", 99) + good[8:],                                    # a wrong RIFF size
                 good[:40] + struct.pack("<I", 17) + good[44:],                                  # a wrong data size
                 b"RF64" + good[4:],
                 good[:20] + struct.pack("<H", 3) + good[22:]):                                  # not PCM
        p, d = write(tmp_path / "x.wav", blob)
        assert _audio.library_facts(blob[:4096], len(blob)) is None and refused(_audio.read_library_wav, "bed", p, d, CAP).code == "audio_type"
    p, d = write(tmp_path / "ok.wav", good)
    assert _audio.read_library_wav("bed", p, d, CAP)["samples"] == 4800


@needs_media
def test_a_burst_of_another_format_in_the_samples_is_read_as_pcm_never_probed_as_ac3(tmp_path):
    """IEC 61937: ffmpeg's WAV demuxer probes 16-bit stereo PCM for a data burst and would hand it to the AC-3 decoder. A library file is read raw: it is PCM, whatever it holds."""
    import _audio
    burst = tmp_path / "burst.spdif"
    done = subprocess.run([K.FFMPEG, "-y", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=f=440:d=1:r=48000", "-c:a", "ac3", "-f", "spdif", str(burst)], capture_output=True)
    if done.returncode != 0:
        pytest.skip("this ffmpeg cannot make an AC-3 burst")
    carrier = tmp_path / "carrier.flac"
    subprocess.run([K.FFMPEG, "-y", "-v", "error", "-nostdin", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", str(burst), "-c:a", "flac", str(carrier)], check=True, capture_output=True)
    made = normalise(str(carrier), tmp_path / "lib")
    path = str(tmp_path / "lib" / made["file"])
    def stream(*args):
        err = subprocess.run([K.FFMPEG, "-hide_banner", "-nostdin", "-protocol_whitelist", "file", *args, "-t", "0.1", "-f", "null", "-"], capture_output=True, text=True).stderr
        return re.search(r"Audio: (\w+)", err).group(1)
    assert stream(*_audio.raw_input(path)) == "pcm_s16le"                                                    # how the render reads it
    assert stream("-f", "wav", "-i", path) == "ac3"                                                          # what the WAV demuxer would have done with it
    argv = _audio.raw_input(path)
    assert argv[:2] == ["-f", "s16le"] and "wav" not in argv and "-skip_initial_bytes" in argv and argv[argv.index("-skip_initial_bytes") + 1] == "44"


# ---------------------------------------------------------------- the host's check of the container's answer (every container_result_invalid branch)

def answer(tmp_path, **over):
    data = canonical(9600)
    digest = hashlib.sha256(data).hexdigest()
    (tmp_path / "cand.wav").write_bytes(data)
    return dict({"ok": True, "file": "audio-%s.wav" % digest[:12], "sha256": digest, "source_sha256": "a" * 64, "seconds": 0.2, "bytes": len(data)}, **over), str(tmp_path / "cand.wav")


def test_the_hosts_check_of_the_answers_name_and_hashes_refuses_each_wrong_one(tmp_path):
    import _host
    result, _ = answer(tmp_path)
    _host.check_normalise_answer(result, "a" * 64)
    wrong = (dict(result, file="audio-%s.wav" % ("0" * 12)),               # a name that is not the file's own hash
             dict(result, file="audio-%s.mp3" % result["sha256"][:12]), dict(result, file="x.wav"), dict(result, file=None),
             dict(result, sha256="g" * 64), dict(result, sha256=result["sha256"][:60]), dict(result, source_sha256="b" * 64),         # the container's word about its input is the host's hash
             dict(result, source_sha256="not a hash"))
    for bad in wrong:
        assert refused(_host.check_normalise_answer, bad, "a" * 64).code == "container_result_invalid", bad
    assert refused(_host.check_normalise_answer, result, "b" * 64).code == "container_result_invalid"


def test_the_hosts_check_of_the_written_file_refuses_each_wrong_one(tmp_path):
    import _host
    import _audio
    result, cand = answer(tmp_path)
    _host.check_normalise_file(result, cand)
    for bad in (dict(result, seconds=0.3), dict(result, bytes=result["bytes"] + 4), dict(result, bytes=None)):
        assert refused(_host.check_normalise_file, bad, cand).code == "container_result_invalid", bad
    data = open(cand, "rb").read()
    for blob in (b"x" * 100, data[:44], data + b"\0\0\0\0", data[:20] + struct.pack("<H", 6) + data[22:],      # not the form, no samples, a trailing chunk, not PCM
                 data[:24] + struct.pack("<I", 44100) + data[28:]):                                              # another rate
        (tmp_path / "cand2.wav").write_bytes(blob)
        assert refused(_host.check_normalise_file, dict(result, bytes=len(blob)), str(tmp_path / "cand2.wav")).code == "container_result_invalid"
    longer = _audio.canonical_header((_audio.MAX_SAMPLES + 1) * 4) + b"\0" * ((_audio.MAX_SAMPLES + 1) * 4)      # one sample past the one bound
    (tmp_path / "long.wav").write_bytes(longer)
    assert refused(_host.check_normalise_file, dict(result, bytes=len(longer), seconds=_audio.MAX_SECONDS + 1 / 48000.0), str(tmp_path / "long.wav")).code == "container_result_invalid"
    exact = _audio.canonical_header(_audio.MAX_SAMPLES * 4) + b"\0" * (_audio.MAX_SAMPLES * 4)                     # exactly 600 s is the longest
    (tmp_path / "exact.wav").write_bytes(exact)
    _host.check_normalise_file(dict(result, bytes=len(exact), seconds=float(_audio.MAX_SECONDS)), str(tmp_path / "exact.wav"))


def test_the_length_bound_is_one_constant_for_the_render_and_the_host(tmp_path):
    import _audio
    for extra in (0, 1):
        n = _audio.MAX_SAMPLES + extra
        blob = _audio.canonical_header(n * 4) + b"\0" * (n * 4)
        path, digest = write(tmp_path / ("l%d.wav" % extra), blob)
        if extra:
            assert refused(_audio.read_library_wav, "bed", path, digest, 1 << 30).code == "audio_too_long"
        else:
            assert _audio.read_library_wav("bed", path, digest, 1 << 30)["samples"] == _audio.MAX_SAMPLES
