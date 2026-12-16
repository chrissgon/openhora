"""The sound library's files (package VQ-P5): the one form the mix reads, and the `audio-normalise` verb that makes it.

A library file reaches a render as `--audio ITEM=FILE --audio-sha256 ITEM=HEX` and must be what `audio-normalise` writes: `audio-<sha12>.wav`, a RIFF/WAVE file of
PCM 16-bit, 48 kHz, stereo, at most 600 seconds, named by the first 12 hex characters of its own sha256. The form is one exact 44-byte header (RIFF, a 16-byte `fmt ` chunk,
`data`, nothing else: `canonical_header`) followed by the samples, and the render reads the samples as RAW PCM (`raw_input`: the demuxer is forced and the header skipped),
never through ffmpeg's WAV demuxer, which would probe the bytes for other formats. The render reads such a file as untrusted bytes (`read_library_wav`): the digest the caller gave
must be the file's (`audio_hash`), the header must be exactly that form (`audio_type`), and the size and length are bounded (`audio_too_long`).

`audio_normalise` (the verb, inside the common image; the host checks its answer again, `_host.verb_audio_normalise`) takes any one audio file a person brings (WAV, FLAC,
Ogg, MP3, M4A): told from its first bytes and never from its name, read with that container's demuxer forced and the `file` protocol only, its first audio stream alone (no
video, subtitle or data stream, no metadata, no chapter), at most 600 seconds, decoded and written as the form above with one thread and the bit-exact flags, so the same
bytes come out at any core count. Standard library only; imports only common modules.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import struct
import tempfile

import _assets
import _media
from _text import Refusal

AUDIO_FILE = re.compile(r"audio-([0-9a-f]{12})\.wav")      # the name of a normalised file: the first 12 hex characters of its own sha256
AUDIO_NAME = "audio-%s.wav"
MAX_SECONDS = 600                       # a library file is at most this long (the same figure as `_media.CLIP_MAX_SECONDS` is for a clip)
SAMPLE_RATE = _media.SAMPLE_RATE
MAX_SAMPLES = MAX_SECONDS * SAMPLE_RATE  # the one bound, in samples: every place that bounds a length compares samples with it (a file of exactly 600 s is the longest)
PROBE_SLACK = 1.0                       # seconds: a container's own duration is an estimate, so the pre-check before decoding allows this much (the decoded length is the exact check)
HEADER_SIZE = 44
CHANNELS = 2
BYTES_PER_SAMPLE = 2
FRAME_BYTES = CHANNELS * BYTES_PER_SAMPLE
SNIFF_BYTES = 16                        # the first bytes a container is told from
HEADER_BYTES = 4096                     # the part of a WAV the header is read from (ours is 44 bytes; a foreign one may carry other chunks first)
M4A_BRANDS = (b"M4A ", b"M4B ", b"M4P ")                    # the `ftyp` major brands of an MP4 that is audio
IN_CODECS = ("pcm_u8", "pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le", "flac", "vorbis", "opus", "mp3", "aac", "alac")      # what a file may hold; anything else is `audio_type`
FFMPEG_TIMEOUT = 600
MAX_ENTRIES = 4                         # what the verb leaves in its folder: the file and the answer


def fail(code: str, field: str):
    raise Refusal(code, str(field)[:80])


def container(head: bytes):
    """The demuxer (`wav`, `flac`, `ogg`, `mp3`, `mov`) a file's first bytes name, else None: RIFF....WAVE, `fLaC`, `OggS`, `ID3` or an MPEG audio frame sync (layer 1 to 3,
    never ADTS), and `ftyp` with an audio major brand. A name is never read."""
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"fLaC":
        return "flac"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:3] == b"ID3":
        return "mp3"
    if len(head) >= 4 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and (head[1] >> 3) & 3 != 1 and (head[1] >> 1) & 3 != 0:
        return "mp3"
    if head[4:8] == b"ftyp" and head[8:12] in M4A_BRANDS:
        return "mov"
    return None


def canonical_header(data_bytes: int) -> bytes:
    """The one header a library file has: RIFF, `fmt ` (16 bytes: PCM, stereo, 48 kHz, 16-bit) and `data`, 44 bytes in all, for `data_bytes` of samples."""
    return (b"RIFF" + struct.pack("<I", 36 + data_bytes) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, CHANNELS, SAMPLE_RATE, SAMPLE_RATE * FRAME_BYTES, FRAME_BYTES, 8 * BYTES_PER_SAMPLE)
            + b"data" + struct.pack("<I", data_bytes))


def library_facts(head: bytes, size: int):
    """The facts of a file in the library's form, or None when it is not: its first 44 bytes are exactly `canonical_header` for the file's own size (so one `fmt ` chunk, PCM
    16-bit 48 kHz stereo, `data` at byte 36, no other chunk, nothing after the samples) and the samples are a whole number of sample frames and not empty. {samples, seconds, data_offset}."""
    if size <= HEADER_SIZE or len(head) < HEADER_SIZE:
        return None
    data_bytes = size - HEADER_SIZE
    if data_bytes % FRAME_BYTES or head[:HEADER_SIZE] != canonical_header(data_bytes):
        return None
    samples = data_bytes // FRAME_BYTES
    return {"samples": samples, "seconds": samples / float(SAMPLE_RATE), "data_offset": HEADER_SIZE}


def raw_input(path: str) -> list:
    """The ffmpeg input options that read a library file's samples as raw PCM (never the WAV demuxer: it probes 16-bit stereo for IEC 61937 data and trusts any `fmt ` chunk):
    the demuxer forced, the 44 header bytes skipped. Valid on ffmpeg 5.1."""
    return ["-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS), "-skip_initial_bytes", str(HEADER_SIZE), "-protocol_whitelist", "file", "-i", path]


def read_library_wav(item: str, path: str, digest, max_bytes: int) -> dict:
    """{path, samples, seconds, sha256} of the library file `path` of `item` (a render's `--audio`), read as untrusted: a regular file, not a link (`audio_type`), within
    `max_bytes` and MAX_SECONDS (`audio_too_long`), hashed here and equal to `digest` (`audio_hash`; a missing or malformed digest is `audio_hash` too), and in the library's
    form (`audio_type`). Its name is not read: the digest is what names it."""
    try:
        found = os.lstat(path)
    except OSError:
        fail("audio_type", item)
    if not os.path.isfile(path) or os.path.islink(path):
        fail("audio_type", item)
    if found.st_size > max_bytes:
        fail("audio_too_long", item)
    data = _assets.read_regular(path, max_bytes, "audio_type", item)
    actual = hashlib.sha256(data).hexdigest()
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or digest != actual:
        fail("audio_hash", item)
    facts = library_facts(data[:HEADER_BYTES], len(data))
    if facts is None:
        fail("audio_type", item)
    if facts["samples"] > MAX_SAMPLES:
        fail("audio_too_long", item)
    return {"path": os.path.abspath(path), "samples": facts["samples"], "seconds": facts["seconds"], "sha256": actual}


def items_named(audio) -> list:
    """The library items an edit list's `audio` section names, sorted: the bed, each default effect and each effect row (named, drawn or not)."""
    if not audio:
        return []
    names = set()
    if audio.get("bed"):
        names.add(audio["bed"]["item"])
    names |= {v for v in (audio.get("sfx_by_event") or {}).values() if v}
    names |= {r["item"] for r in audio.get("sfx") or []}
    return sorted(names)


def load_files(audio, files: dict, digests: dict, max_bytes: int) -> dict:
    """{item: {path, samples, seconds, sha256}} of the files of a render, each read by `read_library_wav`. Every item the section names has a file (`audio_missing`) and no
    file is left over (`audio_unused`): a file the edit list does not name is refused whether or not anything is drawn from it."""
    named = items_named(audio)
    for item in named:
        if item not in files:
            fail("audio_missing", item)
    for item in sorted(files):
        if item not in named:
            fail("audio_unused", item)
    return {item: read_library_wav(item, files[item], digests.get(item), max_bytes) for item in named}


# ---------------------------------------------------------------- the verb

def normalise_argv(ffmpeg: str, demuxer: str, src: str, out: str) -> list:
    """The command that decodes the first audio stream of `src` (read as `demuxer`, from a file only, at most MAX_SECONDS and a second of slack) and writes it as the library's
    form: PCM 16-bit, 48 kHz, stereo, no metadata, one thread, bit-exact. The same argv gives the same bytes at any core count."""
    one = str(_media.AUDIO_THREADS)
    return ([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", one, "-filter_threads", one, "-filter_complex_threads", one, "-protocol_whitelist", "file"]
            + ["-f", demuxer] + (["-enable_drefs", "0"] if demuxer == "mov" else []) + ["-t", "%d" % (MAX_SECONDS + 1), "-i", src]
            + ["-map", "0:a:0", "-vn", "-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1",
               "-af", "aresample=%d,aformat=sample_fmts=s16:sample_rates=%d:channel_layouts=stereo" % (SAMPLE_RATE, SAMPLE_RATE),
               "-c:a", "pcm_s16le", "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS), "-fflags", "+bitexact", "-flags:a", "+bitexact", "-rf64", "never", "-f", "wav", out])


def audio_normalise(*, source: str, out_dir: str, ffmpeg: str, ffprobe: str, max_bytes: int) -> dict:
    """Check the file `source` and write it into `out_dir` as `audio-<sha12>.wav` (mode 0400, named by its own bytes). Everything is checked before anything is written; a
    refusal leaves no file. The answer is {ok, file, sha256, source_sha256, seconds, bytes}. Refusals: `audio_type` (the first bytes name no container, the container is
    not the one named, no audio stream, a codec outside IN_CODECS), `audio_too_long`, `audio_corrupt` (the decoder cannot read it, or it decodes to nothing)."""
    head = _assets.head_bytes(source, SNIFF_BYTES)
    demuxer = container(head)
    if demuxer is None:
        fail("audio_type", "audio")
    raw = _assets.read_regular(source, max_bytes, "audio_unreadable", "audio")
    facts = _media.probe_audio(ffprobe, source, demuxer, "audio")
    if facts["codec"] not in IN_CODECS:
        fail("audio_type", "audio")
    if facts["seconds"] is not None and facts["seconds"] > MAX_SECONDS + PROBE_SLACK:
        fail("audio_too_long", "audio")
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".audio-", dir=out_dir)
    try:
        made = os.path.join(work, "made.wav")
        try:
            _media.run(normalise_argv(ffmpeg, demuxer, source, made), FFMPEG_TIMEOUT)
        except _media.ToolError as exc:
            if exc.code == "tool_failed":
                fail("audio_corrupt", "audio")
            raise
        with open(made, "rb") as fh:
            data = fh.read()
        found = library_facts(data[:HEADER_BYTES], len(data))
        if found is None:
            fail("audio_corrupt", "audio")
        if found["samples"] > MAX_SAMPLES:
            fail("audio_too_long", "audio")
        digest = hashlib.sha256(data).hexdigest()
        name = AUDIO_NAME % digest[:12]
        final = os.path.join(out_dir, name)
        if not os.path.exists(final):
            shutil.copyfile(made, final)
            os.chmod(final, 0o400)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"ok": True, "file": name, "sha256": digest, "source_sha256": hashlib.sha256(raw).hexdigest(), "seconds": round(found["seconds"], 3), "bytes": len(data)}
