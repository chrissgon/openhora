"""ffprobe and ffmpeg: facts, silence detection, the argv of the render, and the platform's video spec.

Every command is an argv list (there is no shell). Every ffprobe and ffmpeg input of the recording gets
`-f mov -protocol_whitelist file`; an asset is read with the forced demuxer and decoder of its type. A command runs in its
own session and its process group is killed past the time limit. The one ffmpeg command of the render (compose_argv)
has no path inside its filter graph. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import signal
import struct
import subprocess
import threading
import time

import _lut_grade
from _text import Refusal

RECORDING_IN = ["-f", "mov", "-enable_drefs", "0", "-protocol_whitelist", "file"]   # no external data reference, no protocol but file
TAGS = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
VIDEO_CODECS = ("h264", "hevc")
AUDIO_CODECS = ("aac", "alac", "mp3", "pcm_s16le", "pcm_s24le")
HDR_TRANSFERS = ("smpte2084", "arib-std-b67")
# Data streams (an iPhone .mov carries three: metadata and timecode tracks) are ignored: counted for nothing and never
# mapped, so never read. Only the first video and the first audio stream are mapped.


class ToolError(Refusal):
    """A tool failed. `tail` (the last lines of its stderr) is for the operator's terminal only, never for a record."""

    def __init__(self, code: str, field: str = "", tail: str = ""):
        super().__init__(code, field)
        self.tail = tail


class Cancel:
    """Lets one thread stop another's commands: `stop()` kills the process group of every command run with it and makes the next one refuse (`cancelled`)."""

    def __init__(self):
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.procs = set()

    def stop(self):
        self.stopped.set()
        with self.lock:
            for proc in list(self.procs):
                kill_group(proc)


def kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run(argv, timeout: float, cwd=None, cancel=None):
    """Run argv with no shell and no stdin, in its own session; kill the group past `timeout`. Returns (stdout, stderr). With `cancel` (a `Cancel`), another thread can
    stop the command: it is killed and the call raises `cancelled`; a command that starts after the stop is not started."""
    if cancel is not None and cancel.stopped.is_set():
        raise ToolError("cancelled", os.path.basename(str(argv[0])))
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, cwd=cwd,
                                start_new_session=True)
    except OSError:
        raise ToolError("tool_not_runnable", os.path.basename(str(argv[0]))) from None
    if cancel is not None:
        with cancel.lock:
            cancel.procs.add(proc)
        if cancel.stopped.is_set():
            kill_group(proc)
    try:
        out, err = proc.communicate(timeout=max(1.0, timeout))
    except subprocess.TimeoutExpired:
        kill_group(proc)
        proc.communicate()
        raise ToolError("time_limit", os.path.basename(str(argv[0]))) from None
    finally:
        if cancel is not None:
            with cancel.lock:
                cancel.procs.discard(proc)
    if cancel is not None and cancel.stopped.is_set():
        raise ToolError("cancelled", os.path.basename(str(argv[0])))
    if proc.returncode != 0:
        tail = " | ".join(err.decode("utf-8", "replace").strip().splitlines()[-6:])
        raise ToolError("tool_failed", os.path.basename(str(argv[0])), tail)
    return out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


PACKET_HASH = re.compile(r"[0-9a-fA-F]{64}")


def packet_hashes(ffprobe: str, path: str, stream: str, timeout: float = 60) -> str:
    """The evidence of one stream of a finished file (VQ-P11-fix): the sha256 over the lines "<sha256 of packet>\\n" of stream `stream` (`v:0` or `a:0`),
    in presentation order (sorted by pts), so that two files whose packets are equal give one hash whatever their muxing. ffprobe computes each packet's
    sha256 (`-show_data_hash`) and is read as JSON (a CSV row of a packet with side data breaks across lines in ffprobe 5.1); every key but `pts` and
    `data_hash` is ignored. A packet with no integer pts or no 64-hex hash, JSON that does not parse, or no packet is `tool_failed`."""
    out, _ = run([ffprobe, "-v", "error", "-select_streams", stream, "-show_data_hash", "sha256", "-show_entries", "packet=pts,data_hash",
                  "-of", "json", path], timeout)
    return packet_hashes_of(out)


def packet_hashes_of(text: str) -> str:
    """`packet_hashes` over ffprobe's JSON answer."""
    bad = ToolError("tool_failed", "ffprobe", "packet hash")
    try:
        packets = json.loads(text).get("packets")
    except (ValueError, AttributeError):
        raise bad from None
    if not isinstance(packets, list) or not packets:
        raise bad
    rows = []
    for p in packets:
        pts, digest = p.get("pts") if isinstance(p, dict) else None, p.get("data_hash") if isinstance(p, dict) else None
        if isinstance(pts, bool) or not isinstance(pts, int) or not isinstance(digest, str):
            raise bad
        value = digest.rpartition(":")[2]
        if not PACKET_HASH.fullmatch(value):
            raise bad
        rows.append((pts, value.lower()))
    rows.sort()
    return hashlib.sha256("".join(d + "\n" for _, d in rows).encode("ascii")).hexdigest()


def tool_version(path: str) -> str:
    try:
        out, _ = run([path, "-version"], 20)
    except Refusal:
        return "unknown"
    return out.splitlines()[0] if out else "unknown"


def has_filter(ffmpeg: str, name: str) -> bool:
    try:
        out, _ = run([ffmpeg, "-hide_banner", "-filters"], 30)
    except Refusal:
        return False
    return re.search(r"^\s*\S+\s+%s\s" % re.escape(name), out, re.M) is not None


def _fps(text) -> float:
    try:
        num, den = str(text).split("/")
        return float(num) / float(den) if float(den) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(ffprobe: str, path: str, timeout: float = 60, *, video_codecs=VIDEO_CODECS, audio_codecs=AUDIO_CODECS) -> dict:
    """Facts of a recording. Refuses more than one video stream, more than one audio stream, a stream of any other
    kind than data (data streams are ignored), HDR, and codecs outside the whitelist (`video_codecs` and `audio_codecs`, today's lists by default). Sizes are the displayed ones (rotation applied)."""
    out, _ = run([ffprobe, "-v", "error", *RECORDING_IN, "-show_streams", "-show_format", "-of", "json", path], timeout)
    try:
        info = json.loads(out)
        streams = info["streams"]
        video = [s for s in streams if s.get("codec_type") == "video"]
        audio = [s for s in streams if s.get("codec_type") == "audio"]
        other = [s for s in streams if s.get("codec_type") not in ("video", "audio")]
    except (ValueError, KeyError, TypeError):
        raise ToolError("probe_unreadable") from None
    if len(video) != 1:
        raise Refusal("video_streams", "input")
    if len(audio) > 1:
        raise Refusal("audio_streams", "input")
    if any(s.get("codec_type") != "data" for s in other):
        raise Refusal("other_streams", "input")
    v = video[0]
    if v.get("disposition", {}).get("attached_pic"):
        raise Refusal("video_streams", "input")
    if v.get("codec_name") not in video_codecs:
        raise Refusal("video_codec", "input")
    if audio and audio[0].get("codec_name") not in audio_codecs:
        raise Refusal("audio_codec", "input")
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(round(float(sd["rotation"]))) % 360
    if not rotation and (v.get("tags") or {}).get("rotate"):
        try:
            rotation = int(float(v["tags"]["rotate"])) % 360
        except ValueError:
            rotation = 0
    w, h = int(v["width"]), int(v["height"])
    if rotation in (90, 270):
        w, h = h, w
    transfer, space = v.get("color_transfer"), v.get("color_space")
    if transfer in HDR_TRANSFERS or (space or "").startswith("bt2020"):
        raise Refusal("hdr_input", "input")
    try:
        duration = float(info["format"]["duration"])
        size = int(info["format"]["size"])
    except (KeyError, ValueError):
        raise ToolError("probe_unreadable") from None
    def start(stream):
        try:
            value = float(stream.get("start_time", 0) or 0)
        except (TypeError, ValueError):
            value = 0.0
        return round(value, 4) if math.isfinite(value) else 0.0

    return {"video_start": start(v), "audio_start": start(audio[0]) if audio else 0.0, "width": w, "height": h, "rotation": rotation, "fps": round(_fps(v.get("avg_frame_rate")) or _fps(v.get("r_frame_rate")), 3),
            "duration": round(duration, 3), "has_audio": bool(audio), "codec": v["codec_name"], "pix_fmt": v.get("pix_fmt"),
            "color_space": space, "color_transfer": transfer, "color_primaries": v.get("color_primaries"),
            "color_range": v.get("color_range"), "bytes": size, "audio_codec": audio[0]["codec_name"] if audio else None}


def probe_audio(ffprobe: str, path: str, demuxer: str, field: str, timeout: float = 60) -> dict:
    """{codec, rate, channels, seconds} of the first audio stream of a file read as `demuxer` (an audio-only probe: `probe` needs a video stream). Any picture stream (a cover)
    is ignored and never mapped. A file with no audio stream, or that cannot be read, is `audio_type`; `seconds` is the container's own figure, or None when it gives none."""
    argv = [ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", demuxer] + (["-enable_drefs", "0"] if demuxer == "mov" else []) + ["-show_streams", "-show_format", "-of", "json", path]
    try:
        out, _ = run(argv, timeout)
        info = json.loads(out)
        audio = [x for x in info["streams"] if x.get("codec_type") == "audio"]
        a = audio[0]
        rate, channels = int(a["sample_rate"]), int(a["channels"])
    except (ToolError, ValueError, KeyError, TypeError, IndexError):
        raise Refusal("audio_type", field) from None
    seconds = None
    for raw in ((info.get("format") or {}).get("duration"), a.get("duration")):
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if math.isfinite(value) and value >= 0:
            seconds = round(value, 3)
            break
    return {"codec": a.get("codec_name"), "rate": rate, "channels": channels, "seconds": seconds}


def silencedetect(ffmpeg: str, path: str, duration: float, noise_db: float = -35, min_seconds: float = 0.3,
                  timeout: float = 600) -> list:
    """Silence intervals [{start, end}] of the recording's audio; an interval still open at the end closes there."""
    _, err = run([ffmpeg, "-hide_banner", "-nostats", *RECORDING_IN, "-i", path, "-vn", "-af",
                  "silencedetect=noise=%gdB:d=%g" % (noise_db, min_seconds), "-f", "null", "-"], timeout)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[0-9.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    return [{"start": round(max(0.0, s), 3), "end": round(ends[k] if k < len(ends) else duration, 3)}
            for k, s in enumerate(starts)]


# ---------------------------------------------------------------- the output file

def top_level_boxes(path: str, limit: int = 64) -> list:
    """The type of each top-level box of an MP4 file, in order (the first `limit`)."""
    kinds = []
    with open(path, "rb") as fh:
        size_total = os.fstat(fh.fileno()).st_size
        pos = 0
        while pos + 8 <= size_total and len(kinds) < limit:
            fh.seek(pos)
            head = fh.read(16)
            size, kind = struct.unpack(">I4s", head[:8])
            header = 8
            if size == 1 and len(head) >= 16:
                size, header = struct.unpack(">Q", head[8:16])[0], 16
            elif size == 0:
                size = size_total - pos
            kinds.append(kind.decode("latin-1"))
            if size < header:
                break
            pos += size
    return kinds


def faststart(path: str) -> bool:
    kinds = top_level_boxes(path)
    return "moov" in kinds and ("mdat" not in kinds or kinds.index("moov") < kinds.index("mdat"))


def _ratio(text):
    a, _, b = str(text).partition(":")
    return float(a) / float(b)


def check_output(ffprobe: str, path: str, platform: dict, timeout: float = 60) -> dict:
    """ffprobe the render against the platform file's `video` block. Returns {facts, failures}; each failure is a
    closed code. Nothing is raised for a failed spec: the caller refuses the render."""
    spec = platform.get("video") or {}
    out, _ = run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", path], timeout)
    info = json.loads(out)
    video = [s for s in info["streams"] if s["codec_type"] == "video"]
    audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
    failures = []
    if len(video) != 1 or len(audio) > 1 or len(video) + len(audio) != len(info["streams"]):
        failures.append("streams")
        return {"facts": {}, "failures": failures}
    v = video[0]
    codec = {"hevc": "h265"}.get(v["codec_name"], v["codec_name"])
    width, height = int(v["width"]), int(v["height"])
    fps = _fps(v.get("avg_frame_rate"))
    duration = float(info["format"]["duration"])
    size = int(info["format"]["size"])
    facts = {"container": info["format"]["format_name"], "codec": codec, "profile": v.get("profile"), "pix_fmt": v.get("pix_fmt"),
             "width": width, "height": height, "fps": round(fps, 3), "duration": round(duration, 3), "bytes": size,
             "audio_codec": audio[0]["codec_name"] if audio else None, "faststart": faststart(path),
             "color": [v.get("color_space"), v.get("color_primaries"), v.get("color_transfer"), v.get("color_range")],
             "frames": v.get("nb_frames")}
    if "mp4" not in facts["container"] and "mov" not in facts["container"]:
        failures.append("container")
    if spec.get("codecs") and codec not in spec["codecs"]:
        failures.append("codec")
    if audio and spec.get("audio_codecs") and audio[0]["codec_name"] not in spec["audio_codecs"]:
        failures.append("audio_codec")
    if spec.get("fps_min") is not None and fps < spec["fps_min"] - 0.01:
        failures.append("fps_min")
    if spec.get("fps_max") is not None and fps > spec["fps_max"] + 0.01:
        failures.append("fps_max")
    if spec.get("max_width") and width > spec["max_width"]:
        failures.append("max_width")
    for key, value in (("min_side", min(width, height)), ("max_side", max(width, height))):
        if spec.get(key) is not None and ((key == "min_side" and value < spec[key]) or (key == "max_side" and value > spec[key])):
            failures.append(key)
    if spec.get("min_seconds") is not None and duration < spec["min_seconds"]:
        failures.append("min_seconds")
    if spec.get("max_seconds") is not None and duration > spec["max_seconds"]:
        failures.append("max_seconds")
    limit = min([x for x in (spec.get("max_bytes"), (platform.get("media") or {}).get("max_bytes")) if x] or [0])
    if limit and size > limit:
        failures.append("max_bytes")
    aspect = spec.get("aspect") or {}
    try:
        if aspect.get("min") and width / height < _ratio(aspect["min"]) - 1e-9:
            failures.append("aspect_min")
        if aspect.get("max") and width / height > _ratio(aspect["max"]) + 1e-9:
            failures.append("aspect_max")
    except (ValueError, ZeroDivisionError):
        failures.append("aspect_spec")
    if spec.get("faststart") and not facts["faststart"]:
        failures.append("faststart")
    return {"facts": facts, "failures": failures}


def byte_limit(platform: dict) -> int:
    """The `-fs` limit: the smaller of the platform file's two byte limits."""
    values = [x for x in ((platform.get("video") or {}).get("max_bytes"), (platform.get("media") or {}).get("max_bytes")) if x]
    return min(values) if values else 300_000_000


# ---------------------------------------------------------------- the draft profile (VQ-P11)

DRAFT_KEYS = ("width", "height", "device_scale", "overlay_every", "x264_preset", "crf", "audio_kbps", "time_limit_seconds")
X264_PRESETS = ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium")      # the presets a draft may name: none slower than the render's own


def draft_settings(data: dict) -> dict:
    """The `draft` block of renderer-presets.json, checked: exactly its keys (and a `note`), a `device_scale` of exactly 0.5 (the one scale `draft_px` supports) and a size that is
    half the frame's (so that a page captured at that scale is the size the draft is made at), small positive integers, and an x264 preset no slower than the render's. A block that fails is `not_ready`,
    named `draft:settings`; nothing is guessed."""
    block = (data or {}).get("draft")
    try:
        assert isinstance(block, dict) and set(block) <= set(DRAFT_KEYS) | {"note"} and all(k in block for k in DRAFT_KEYS)
        cfg = {k: block[k] for k in DRAFT_KEYS}
        ints = [cfg[k] for k in ("width", "height", "overlay_every", "crf", "audio_kbps", "time_limit_seconds")]
        assert all(isinstance(v, int) and not isinstance(v, bool) for v in ints)
        assert isinstance(cfg["device_scale"], (int, float)) and not isinstance(cfg["device_scale"], bool) and float(cfg["device_scale"]) == 0.5      # the one scale `draft_px` halves by
        frame = data["frame"]
        assert cfg["width"] * 2 == frame["width"] and cfg["height"] * 2 == frame["height"]
        assert cfg["width"] % 2 == 0 and cfg["height"] % 2 == 0       # yuv420p
        assert 1 <= cfg["overlay_every"] <= 4 and 0 <= cfg["crf"] <= 51 and 32 <= cfg["audio_kbps"] <= 320 and 30 <= cfg["time_limit_seconds"] <= 1800
        assert cfg["x264_preset"] in X264_PRESETS
    except (KeyError, AssertionError, TypeError, ValueError):
        raise Refusal("not_ready", "draft:settings") from None
    return cfg


def draft_px(v, even: bool = False):
    """The one function that turns a pixel value of the render (laid out at 1080x1920) into the draft's (laid out at 540x960): half the value. A whole number is rounded
    to the nearest integer (halves go up), to an even integer when `even` (a filter that needs an even size); a fractional value (a blur's sigma, a fixed point) stays the
    exact half. A duration, a frame, a ratio or a count is not a pixel value and never goes through here. No other place halves a pixel value."""
    half = v / 2.0
    if even:
        return _even(half)
    if isinstance(v, float):
        return half
    return js_round(half)


def _px_box(row: dict, keys=("x", "y", "w", "h")) -> dict:
    return dict(row, **{k: draft_px(row[k]) for k in keys if k in row})


def draft_geometry(plan: dict) -> dict:
    """The compose plan of a draft: `plan` (the render's, in the render's pixels) with every pixel value of the geometry the graph uses taken through `draft_px`, and the
    size set to the draft's. Boxes and offsets of the pips, the splits' crops and positions, the clips' glass box, radius and blur, the transitions' and the blurred shot's
    sigma and shift, the fixed point of the zoom and the face box. Everything else (frames, seconds, ratios, counts, the audio) is the render's as it is. The result is not
    scaled again: it is a plan for a graph laid out at the draft's size."""
    cfg = plan["draft"]
    size = [draft_px(plan["size"][0], True), draft_px(plan["size"][1], True)]
    if size != list(cfg["size"]):
        raise Refusal("not_ready", "draft:settings")      # the profile's size is the render's, halved
    out = dict(plan, size=size)
    out["pips"] = [_px_box(p, ("x", "y", "w", "h", "radius")) for p in plan["pips"]]
    out["splits"] = [dict(s, crop=_px_box(s["crop"]), at=_px_box(s["at"], ("x", "y"))) for s in plan.get("splits") or []]
    if plan.get("clips"):
        clips = []
        for c in plan["clips"]:
            c = dict(c)
            if c.get("box"):
                c["box"] = _px_box(c["box"])
            if "radius" in c:
                c["radius"] = draft_px(c["radius"])
            if "blur" in c:
                c["blur"] = draft_px(float(c["blur"]))      # a sigma stays the exact half
            clips.append(c)
        out["clips"] = clips
    move = lambda params: {k: (draft_px(float(v)) if k == "sigma" else draft_px(v) if k == "shift_px" else v) for k, v in params.items()}
    if plan.get("transitions"):
        out["transitions"] = [dict(t, params=move(t["params"])) for t in plan["transitions"]]
    if plan.get("blurs"):
        out["blurs"] = [dict(b, params=move(b["params"])) for b in plan["blurs"]]
    out["anchor"] = tuple(draft_px(float(v)) for v in plan["anchor"])
    if plan.get("face"):
        out["face"] = {k: draft_px(v) for k, v in plan["face"].items()}
    return out


def draft_plan(cfg: dict) -> dict:
    """The compose plan's `draft` key (`compose_argv`, `output_options`): the size the whole graph is laid out and written at and the encode's numbers. The plan of a render has no such key."""
    return {"size": [cfg["width"], cfg["height"]], "preset": cfg["x264_preset"], "crf": cfg["crf"], "audio_kbps": cfg["audio_kbps"]}


def check_draft(ffprobe: str, path: str, cfg: dict, *, frames: int, fps, has_audio: bool, timeout: float = 60) -> dict:
    """ffprobe a draft against the draft profile, never a platform's spec: the profile's size, the render's frame rate and frame count, H.264 high, yuv420p, bt709 limited
    range tags, faststart, and AAC at 48 kHz stereo exactly when the recording has sound (no audio stream otherwise). Returns {facts, failures}, each failure a closed word;
    nothing is raised for a failed check, the caller refuses the file."""
    out, _ = run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", path], timeout)
    info = json.loads(out)
    video = [s for s in info["streams"] if s["codec_type"] == "video"]
    audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
    if len(video) != 1 or len(audio) > 1 or len(video) + len(audio) != len(info["streams"]):
        return {"facts": {}, "failures": ["streams"]}
    v = video[0]
    a = audio[0] if audio else None
    width, height = int(v["width"]), int(v["height"])
    fps_seen = _fps(v.get("avg_frame_rate"))
    facts = {"container": info["format"]["format_name"], "codec": {"hevc": "h265"}.get(v["codec_name"], v["codec_name"]), "profile": v.get("profile"), "pix_fmt": v.get("pix_fmt"),
             "width": width, "height": height, "fps": round(fps_seen, 3), "duration": round(float(info["format"]["duration"]), 3), "bytes": int(info["format"]["size"]),
             "audio_codec": a["codec_name"] if a else None, "faststart": faststart(path), "frames": v.get("nb_frames"),
             "color": [v.get("color_space"), v.get("color_primaries"), v.get("color_transfer"), v.get("color_range")],
             "audio_rate": int(a["sample_rate"]) if a and str(a.get("sample_rate", "")).isdigit() else None, "audio_channels": int(a["channels"]) if a and "channels" in a else None}
    return {"facts": facts, "failures": draft_failures(facts, cfg, frames=frames, fps=fps, has_audio=has_audio)}


def draft_failures(facts: dict, cfg: dict, *, frames: int, fps, has_audio: bool) -> list:
    """The closed words of what a draft's ffprobe facts (`check_draft`'s, or the ones a container reported) get wrong against the draft profile and the edit list: container, size, fps,
    frames, video codec, colour tags, audio and faststart. Missing or ill-typed facts are failures, never exceptions. The one place the profile is read from facts: the container's
    check and the host's re-check of its answer both use it."""
    failures = []
    try:
        if "mp4" not in facts["container"] and "mov" not in facts["container"]:
            failures.append("container")
        if (facts["width"], facts["height"]) != (cfg["width"], cfg["height"]):
            failures.append("size")
        if abs(float(facts["fps"]) - float(fps)) > 0.01:
            failures.append("fps")
        if facts["frames"] != str(frames):
            failures.append("frames")
        if facts["codec"] != "h264" or facts["profile"] != "High" or facts["pix_fmt"] != "yuv420p":
            failures.append("video_codec")
        if facts["color"] != ["bt709", "bt709", "bt709", "tv"]:
            failures.append("color_tags")
        has = facts.get("audio_codec") is not None
        if has_audio != has or (has and (facts["audio_codec"] != "aac" or facts.get("audio_rate") != SAMPLE_RATE or facts.get("audio_channels") != 2)):
            failures.append("audio")
        if facts["faststart"] is not True:
            failures.append("faststart")
    except (KeyError, TypeError, ValueError):
        failures.append("facts")
    return failures


# ---------------------------------------------------------------- the render's one ffmpeg command

def asset_input(kind: str, path: str) -> list:
    """An image asset, read with the forced demuxer and decoder of its type."""
    demuxer, decoder = {"png": ("png_pipe", "png"), "jpg": ("jpeg_pipe", "mjpeg")}[kind]
    return ["-f", demuxer, "-c:v", decoder, "-protocol_whitelist", "file", "-i", path]


# ---------------------------------------------------------------- clips (V9b-5a)

CLIP_CODECS = ("h264", "hevc", "vp8", "vp9")           # the video codecs a clip may arrive in; av1 only with a software decoder in the image (`clip_decoder`)
AV1_DECODERS = ("libdav1d", "libaom-av1")              # the software decoders of av1: the native `av1` decoder needs a hardware accelerator, so it is not one
CLIP_DECODER = {"h264": "h264", "hevc": "hevc", "vp8": "vp8", "vp9": "vp9"}
CLIP_MAX_SECONDS = 10.0                                # the first ten seconds of a clip are kept; a longer one is cut, not refused
CLIP_MAX_LONG, CLIP_MAX_SHORT = 7680, 4320             # the largest clip read: 8K, either way up
CLIP_FPS_MIN, CLIP_FPS_MAX, CLIP_FPS_DEFAULT = 24, 60, 30
CLIP_SECONDS_SLACK = 0.1                               # a normalised clip is at most CLIP_MAX_SECONDS plus this (the container rounds the last frame up)
CLIP_EXT = "mp4"                                       # the one container a normalised clip is written in
EBML_MAGIC = b"\x1a\x45\xdf\xa3"
SNIFF_BYTES = 64                                       # the first bytes a clip's container is told from (an EBML header's doctype is about 30 bytes in)
MP4_BRANDS = (b"isom", b"iso2", b"iso3", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"qt  ")      # the `ftyp` major brands of an MP4 or MOV; AVIF, HEIC and the rest are not clips
EBML_DOCTYPES = (b"\x42\x82\x84webm", b"\x42\x82\x88matroska")                                                   # the DocType element of a WebM or Matroska header
CLIP_MAX_PIXELS = 7680 * 4320                          # the decoder's own cap (`-max_pixels`), beyond what the header says
CLIP_MAX_FPS = 120                                     # a clip declaring more frames a second than this is refused at probe
CLIP_MAX_FRAMES = 1200                                 # and one with more frames than this in its first CLIP_MAX_SECONDS
CLIP_RENDER_MAX_SIDE = 3840                            # a normalised clip's side: a render refuses a larger one
# The audio and subtitle decoders a clip's probe may open (ffprobe opens a decoder for every stream, and a codec whitelist refuses any it does not name); an input
# with another audio codec is `asset_type`. The normaliser and the render map the first video stream only, so their whitelist is the one video decoder.
PROBE_OTHER_DECODERS = ("aac", "mp3", "opus", "vorbis", "flac", "ac3", "eac3", "alac", "pcm_s16le", "pcm_s16be", "pcm_s24le", "pcm_u8", "pcm_f32le", "amr_nb", "amr_wb",
                        "mov_text", "subrip", "webvtt")


def clip_container(head: bytes):
    """'mov' for an MP4 or MOV (an `ftyp` box first), 'matroska' for a WebM (an EBML header), else None. By the first bytes, never by a name."""
    if len(head) >= 12 and head[4:8] == b"ftyp" and head[8:12] in MP4_BRANDS:
        return "mov"
    if head[:4] == EBML_MAGIC and any(t in head[:SNIFF_BYTES] for t in EBML_DOCTYPES):
        return "matroska"
    return None


def codec_whitelist(decoders) -> str:
    """The `-codec_whitelist` of a clip's probe: the video decoders a clip may use (CLIP_DECODER's, and the av1 software decoders `decoders` has) and the audio and
    subtitle decoders ffprobe opens for the other streams. Never a hardware wrapper."""
    names = list(CLIP_DECODER.values()) + [d for d in AV1_DECODERS if d in (decoders or ())] + list(PROBE_OTHER_DECODERS)
    return ",".join(names)


def clip_input(demuxer: str, decoder=None, whitelist=None) -> list:
    """The input options of a clip: its container's demuxer forced (an MP4 or MOV with no external data reference), only the `file` protocol, the decoder's own
    pixel cap, a codec whitelist (the forced decoder alone, else `whitelist`: a software decoder, never a hardware wrapper) and, when given, the decoder forced
    too. The caller adds `-i PATH`."""
    out = ["-f", demuxer] + (["-enable_drefs", "0"] if demuxer == "mov" else []) + ["-protocol_whitelist", "file", "-max_pixels", str(CLIP_MAX_PIXELS)]
    allowed = decoder or whitelist
    if allowed:
        out += ["-codec_whitelist", allowed]
    return out + (["-c:v", decoder] if decoder else [])


def software_decoders(ffmpeg: str) -> tuple:
    """The names of the video decoders this ffmpeg was built with, read from `ffmpeg -decoders` (never assumed): the image's build decides which codecs a clip may use."""
    out, _ = run([ffmpeg, "-hide_banner", "-decoders"], 30)
    return tuple(sorted(n for n in set(re.findall(r"^\s*V[.A-Z]{5}\s+(\S+)\s", out, re.M)) if n != "="))


def clip_decoder(codec: str, decoders):
    """The decoder to force for a clip's codec, or None when the clip may not be read: the four codecs of CLIP_CODECS, and av1 only when one of AV1_DECODERS is built in."""
    if codec in CLIP_DECODER:
        name = CLIP_DECODER[codec]
        return name if decoders is None or name in decoders else None      # a decoder the image's ffmpeg lacks: the clip may not be read
    if codec == "av1":
        return next((d for d in AV1_DECODERS if d in (decoders or ())), None)
    return None


def _rotation(v: dict) -> int:
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(round(float(sd["rotation"]))) % 360
    if not rotation and (v.get("tags") or {}).get("rotate"):
        try:
            rotation = int(float(v["tags"]["rotate"])) % 360
        except ValueError:
            rotation = 0
    return rotation


def probe_clip(ffprobe: str, path: str, demuxer: str, field: str, decoders=None, output: bool = False, timeout: float = 60) -> dict:
    """Facts of a clip, with every refusal a closed code naming `field`. The first video stream is the clip; any audio, subtitle or data stream is ignored
    when `output` is false (the normaliser drops them) and refused when it is true (a normalised clip has one stream and nothing else).
    `asset_type`: no video stream, a picture stream, a codec outside CLIP_CODECS (av1 only with a software decoder in `decoders`), HDR, and, for an
    `output`, any other stream, another container than MP4, another pixel format than yuv420p, a rotation, a rate that is not constant or is outside 24 to 60;
    `asset_dimensions`: a side or a size over the caps; `asset_corrupt`: a file ffprobe cannot read, or no length."""
    argv = [ffprobe, "-v", "error", *clip_input(demuxer, whitelist=codec_whitelist(decoders)), "-show_streams", "-show_format", "-of", "json", path]
    try:
        out, _ = run(argv, timeout)
    except ToolError as exc:
        if exc.code == "tool_failed":
            raise Refusal("asset_type" if "whitelist" in exc.tail else "asset_corrupt", field) from None      # a codec outside the whitelist is a kind of clip not read
        raise
    try:
        info = json.loads(out)
        streams = info["streams"]
        video = [s for s in streams if s.get("codec_type") == "video"]
        fmt = info["format"]
    except (ValueError, KeyError, TypeError):
        raise Refusal("asset_corrupt", field) from None
    if not video or video[0].get("disposition", {}).get("attached_pic"):
        raise Refusal("asset_type", field)
    v = video[0]
    if output and len(streams) != 1:
        raise Refusal("asset_type", field)
    codec = v.get("codec_name")
    if (codec != "h264" if output else clip_decoder(codec, decoders) is None):
        raise Refusal("asset_type", field)
    if output and ("mp4" not in str(fmt.get("format_name", "")) or v.get("pix_fmt") != "yuv420p" or _rotation(v)):
        raise Refusal("asset_type", field)
    if v.get("color_transfer") in HDR_TRANSFERS or str(v.get("color_space") or "").startswith("bt2020"):
        raise Refusal("asset_type", field)
    try:
        w, h = int(v["width"]), int(v["height"])
        own = v.get("duration")                       # the video stream's own length, the container's only when the stream has none (an audio track may run past it)
        duration = float(own if own not in (None, "N/A") else fmt.get("duration"))
    except (KeyError, ValueError, TypeError):
        raise Refusal("asset_corrupt", field) from None
    if _rotation(v) in (90, 270):
        w, h = h, w
    if not math.isfinite(duration) or duration <= 0 or w < 1 or h < 1:
        raise Refusal("asset_corrupt", field)
    if max(w, h) > CLIP_MAX_LONG or min(w, h) > CLIP_MAX_SHORT:
        raise Refusal("asset_dimensions", field)
    fps, average = _fps(v.get("r_frame_rate")), _fps(v.get("avg_frame_rate"))
    if max(fps, average) > CLIP_MAX_FPS:
        raise Refusal("asset_type", field)
    try:
        frames = int(v["nb_frames"]) if v.get("nb_frames") not in (None, "N/A") else None
    except ValueError:
        frames = None
    if frames is not None and frames * min(1.0, CLIP_MAX_SECONDS / duration) > CLIP_MAX_FRAMES:
        raise Refusal("asset_type", field)
    if output and max(w, h) > CLIP_RENDER_MAX_SIDE:
        raise Refusal("asset_type", field)
    if output and (not CLIP_FPS_MIN - 0.01 <= fps <= CLIP_FPS_MAX + 0.01 or abs(fps - average) > 0.001 or duration > CLIP_MAX_SECONDS + CLIP_SECONDS_SLACK):
        raise Refusal("asset_type", field)
    return {"codec": codec, "width": w, "height": h, "duration": duration, "seconds": round(min(duration, CLIP_MAX_SECONDS), 3), "fps": round(average or fps, 3),
            "color_space": v.get("color_space"), "audio": any(s.get("codec_type") == "audio" for s in streams)}


def first_frame_rgb(ffmpeg: str, path: str, demuxer: str, size: int = 32, timeout: float = 120) -> bytes:
    """The first frame of a normalised clip as raw rgb24 of `size` x `size` samples (a box average, bit-exact), for the predominant colour."""
    argv = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", "-filter_threads", "1", *clip_input(demuxer, "h264"), "-i", path,
            "-map", "0:v:0", "-an", "-sn", "-dn", "-frames:v", "1",
            "-vf", "scale=%d:%d:in_range=tv:in_color_matrix=bt709:out_range=pc:flags=area+accurate_rnd+bitexact,format=rgb24" % (size, size),
            "-f", "rawvideo", "-"]
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=timeout, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        raise ToolError("tool_failed", os.path.basename(ffmpeg)) from None
    if proc.returncode != 0 or len(proc.stdout) != size * size * 3:
        raise ToolError("tool_failed", os.path.basename(ffmpeg))
    return proc.stdout


def predominant(rgb: bytes):
    """The cutaway page's `predominant` rule on raw rgb24 samples (32 x 32 of them): each channel cut to 16 steps, a sample whose channels are all 235 or more
    or all 24 or less skipped, the step with the most samples wins (the first to reach a count wins a tie), and the answer is the middle of that step as
    `RRGGBB`, or None when nothing is left. The page reads a 32 x 32 canvas the browser scaled; the host's samples are a box average of the clip's first frame."""
    counts, best, best_n = {}, None, 0
    for i in range(0, len(rgb) - 2, 3):
        r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
        if min(r, g, b) >= 235 or max(r, g, b) <= 24:
            continue
        key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)
        counts[key] = counts.get(key, 0) + 1
        if counts[key] > best_n:
            best, best_n = key, counts[key]
    if best is None:
        return None
    return "%02X%02X%02X" % (((best >> 8) << 4) + 8, (((best >> 4) & 15) << 4) + 8, ((best & 15) << 4) + 8)


def _even(x: float) -> int:
    n = int(math.ceil(x))
    return n + (n % 2)


_PUSH_MIN = []


def push_min_seconds() -> float:
    """Only a kept range this long gets the slow push-in: `zoom.push_min_seconds` of renderer-presets.json (5.0; a default that shapes a span and refuses nothing,
    video P0b M5). Finite and at least 0, else a Refusal; read once."""
    if not _PUSH_MIN:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "renderer-presets.json"), "r", encoding="utf-8") as fh:
            value = json.load(fh)["zoom"]["push_min_seconds"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise Refusal("bad_zoom", "zoom.push_min_seconds")
        _PUSH_MIN.append(float(value))
    return _PUSH_MIN[0]


SWS = "lanczos+accurate_rnd+bitexact"     # every scale: the same arithmetic whatever SIMD the CPU has (bitexact), no threads-dependent rounding
THREADS = 4                                # the decoders and filter graphs of the compose and the contact sheet (with swscale's slices); no encoder reads it
ENCODE_INPUT_THREADS = 1                   # the encode's decoder and filter graph: one thread, so no worker can race another at the end of the stream (CI: 7 of 8 encodes matched, the tail frame of one differed)
ENCODE_THREADS = 1                         # the preview's x264 threads: one (its argv is pinned on one thread, decoder and filter graph too)
X264_THREADS = 4                           # x264's threads in the compose: four SLICE threads (sliced-threads=1), not frame threads: frame threads differed on amd64 CI (2026-11-08 final encode, 1 of 8, mid-stream; 2026-11-09 compose, frame 0), because a frame thread reads state another frame thread is still writing; the slices of one frame are encoded in parallel with no such state (one thread was the first fix and cost about 2x on the proxy)
X264_PARAMS = "threads=%d:lookahead_threads=1:sliced-threads=1" % X264_THREADS
PREVIEW_X264_PARAMS = "threads=%d:lookahead_threads=1:sliced-threads=0" % ENCODE_THREADS
BASE = 2                   # the picture is cut at twice the output size, so a zoom never upscales (and a slow zoom does not jitter)


def anchor_point(face: dict, anchor_y: float) -> tuple:
    """The fixed point of a zoom, in output pixels: the face's horizontal centre, `anchor_y` of the box's height from its top."""
    return face["x"] + face["w"] / 2.0, face["y"] + anchor_y * face["h"]


def zoom_levels(zoom: dict, k: int, frames: int, fps: int) -> tuple:
    """(zoom at the first frame, zoom at the last frame) of kept range number k: `alternate` draws every second range at `factor`;
    a range of `push_min_seconds()` or more (`zoom["push_min_seconds"]` when the block has it) also pushes in by `push_in` over its length."""
    z0 = zoom["factor"] if zoom["mode"] == "alternate" and k % 2 == 1 else 1.0
    z1 = z0 * (1.0 + zoom["push_in"]) if zoom["push_in"] > 0 and frames / float(fps) >= zoom.get("push_min_seconds", push_min_seconds()) else z0
    return z0, z1


def zoomed_box(face: dict, z0: float, z1: float, anchor: tuple, w: int, h: int) -> dict:
    """Where the face box {x, y, w, h} lands in the output frame while a range is zoomed from z0 to z1 about the fixed point
    `anchor`: the picture grows about that point, so every point p lands at anchor + (p - anchor) * z. The bounding box of the box at
    the start and at the end of the range, outward to whole pixels, inside the frame."""
    ax, ay = anchor
    boxes = [(ax + (face["x"] - ax) * z, ay + (face["y"] - ay) * z, ax + (face["x"] + face["w"] - ax) * z, ay + (face["y"] + face["h"] - ay) * z)
             for z in {z0, z1}]
    left, top = max(0, int(math.floor(min(b[0] for b in boxes)))), max(0, int(math.floor(min(b[1] for b in boxes))))
    right, bottom = min(w, int(math.ceil(max(b[2] for b in boxes)))), min(h, int(math.ceil(max(b[3] for b in boxes))))
    return {"x": left, "y": top, "w": right - left, "h": bottom - top}


def punch_expression(punches, base_z: str, frame: str = "on") -> str:
    """The zoom as a function of the range's frame index `on`: `base_z` outside the punches, a punch's level inside it. `punches` is [(a, b, level)]
    in the range's own frame index, b excluded (so the last frame is b - 1), earliest first and never overlapping. No punch gives `base_z` itself.
    `frame` is the expression that is the 0-based frame index in the filter that reads it (`on` in zoompan; `on-1` in perspective: see `zoom_filter_linear`)."""
    out = base_z
    for a, b, level in reversed(list(punches or [])):
        out = "if(between(%s,%d,%d),%.5f,%s)" % (frame, a, b - 1, level, out)
    return out


def zoom_filter(z0: float, z1: float, frames: int, anchor: tuple, w: int, h: int, fps, base: int = BASE, punches=()) -> str:
    """The filter from the picture cut at `base` (BASE by default) times the output size to the output for one kept range: a plain scale
    at 100%, else a zoompan about the fixed point `anchor` (output pixels): the point stays where it is while the picture grows about it.
    `punches` ([(a, b, level)], see `punch_expression`) steps the zoom to a constant level on those frames and back; with none, the text is what it
    always was."""
    if not punches and abs(z0 - 1.0) < 1e-6 and abs(z1 - 1.0) < 1e-6:
        return "scale=%d:%d:flags=%s" % (w, h, SWS)
    ax, ay = anchor[0] * base, anchor[1] * base
    z = "%.5f" % z0 if abs(z1 - z0) < 1e-6 else "%.5f+%.6f*on" % (z0, (z1 - z0) / max(1, frames - 1))
    z = punch_expression(punches, z)
    return "zoompan=z='%s':x='%.2f*(1-1/zoom)':y='%.2f*(1-1/zoom)':d=1:s=%dx%d:fps=%s" % (z, ax, ay, w, h, fps)


def zoom_filter_linear(z0: float, z1: float, frames: int, anchor: tuple, w: int, h: int, punches=()) -> str:
    """The same zoom as `zoom_filter` about the same fixed point, sampled bilinearly at exact fractional positions: `perspective` with linear
    interpolation maps the window of the picture (its size divided by the zoom, its corner at the anchor's fixed point) onto the whole frame, per frame
    (`on` counts the range's frames). It is what a browser does to a scaled video layer, which is why the pixel check's reference uses it; the ffmpeg
    engine's own render keeps `zoom_filter`. Both zooms are the same arithmetic about the same point. `punches` as in `zoom_filter`."""
    if not punches and abs(z0 - 1.0) < 1e-6 and abs(z1 - 1.0) < 1e-6:
        return "scale=%d:%d:flags=%s" % (w, h, SWS)
    ax, ay = anchor
    z = "%.5f" % z0 if abs(z1 - z0) < 1e-6 else "(%.5f+%.6f*on)" % (z0, (z1 - z0) / max(1, frames - 1))
    if punches:
        # perspective counts `on` from 1 (frame i reads on = i + 1; vf_perspective adds one), zoompan from 0: a punch row is in 0-based frames, so it
        # reads `on-1` here, or the reference would switch one frame before the page and the encoder (found live 2026-11-10: psnr 20.9 at frames 51 and 66)
        z = "(%s)" % punch_expression(punches, z, "on-1")
    x0, y0 = "%.2f*(1-1/%s)" % (ax, z), "%.2f*(1-1/%s)" % (ay, z)
    wz, hz = "%d/%s" % (w, z), "%d/%s" % (h, z)
    return ("perspective=x0='%s':y0='%s':x1='%s+%s':y1='%s':x2='%s':y2='%s+%s':x3='%s+%s':y3='%s+%s':interpolation=linear:eval=frame:sense=source"
            % (x0, y0, x0, wz, y0, x0, y0, hz, x0, wz, y0, hz))


def bubble_crop(face: dict, w: int, h: int) -> tuple:
    """(side, x, y) of the square of the frame that the speaker's round bubble shows: the face box with some air."""
    side = min(w, h, _even(max(face["w"], face["h"]) * 1.2))
    x = int(min(max(face["cx"] - side / 2, 0), w - side))
    y = int(min(max(face["cy"] - side / 2, 0), h - side))
    return side, x, y


def framing_filter(w: int, h: int, src_matrix: str) -> str:
    """How the render frames a source into the output: scaled up to cover twice the output size (BASE), the centre cropped to it,
    read through the source's colour matrix and written as bt709 limited range. The render's graph and the still frame use this one
    text, so a pixel of the still is the pixel of the render's unzoomed picture."""
    return ("scale=%d:%d:force_original_aspect_ratio=increase:in_color_matrix=%s:out_color_matrix=bt709:out_range=tv:flags=%s,"
            "crop=%d:%d,setsar=1" % (w * BASE, h * BASE, src_matrix, SWS, w * BASE, h * BASE))


MONO_MATRIX = "rr=.2126:rg=.7152:rb=.0722:gr=.2126:gg=.7152:gb=.0722:br=.2126:bg=.7152:bb=.0722"     # the CSS `grayscale(1)` matrix
TO_RGB = "scale=in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=gbrp" % SWS            # colorchannelmixer reads RGB: the picture goes through
FROM_RGB = "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=%s,format=yuv420p" % SWS    # explicit bt709 conversions, as the compose's own RGB stage


def yuv_limited_bt709(color: str) -> tuple:
    """(Y, U, V) of an `#rrggbb` colour as bt709 limited-range 8-bit values: the colour the pictures of the render are written in."""
    r, g, b = (int(color.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return 16 + 219 * y, 128 + 224 * (b - y) / 1.8556, 128 + 224 * (r - y) / 1.5748


def blend_filter(color: str, alpha: float, enable: str) -> str:
    """One colour laid over the whole picture at `alpha` on the frames `enable` names, as the exact blend in each plane of yuv420p: every plane goes to
    plane * (1 - alpha) + colour's plane * alpha. A colour is an affine function of RGB, so this is the browser's RGB alpha blend. `drawbox` is not used: on
    yuv420p it takes the chroma of a saturated picture towards grey about twice as far as the blend asks (measured on SMPTE bars, 2026-11-11: at alpha .35 a
    bar's U moved from 147 to 130 where the blend gives 141), which the face check read as a changed face."""
    yy, uu, vv = yuv_limited_bt709(color)
    return ("lutyuv=y='val*(1-%.3f)+%.2f*%.3f':u='val*(1-%.3f)+%.2f*%.3f':v='val*(1-%.3f)+%.2f*%.3f':enable='%s'"
            % (alpha, yy, alpha, alpha, uu, alpha, alpha, vv, alpha, enable))


def grade_filters(grades: list) -> list:
    """The filters of the grades of one kept range, in the range's own frame index `n` (a to b, b excluded), as a list of strings (empty for none):
    a flash or a dip is one blend (`blend_filter`) of white or black per frame of its ramp, a tint one blend of the accent colour over its span, mono
    the CSS grayscale matrix over its span (`colorchannelmixer`, between two bt709 conversions, FIRST, and only in a range that has a mono row: the page's
    mono is a filter on the video below the `#fx` colour layer, so a tint or a flash over a grey frame stays coloured). Only the frames of a grade are
    touched (the conversions around mono run on every frame of that range)."""
    out, mono = [], []
    for g in grades:
        if g["kind"] in ("flash", "dip"):
            color = "#FFFFFF" if g["kind"] == "flash" else "#000000"
            for i, alpha in enumerate(g["alphas"]):
                out.append(blend_filter(color, alpha, "eq(n,%d)" % (g["a"] + i)))
        elif g["kind"] == "tint":
            out.append(blend_filter(g["color"], g["alpha"], "between(n,%d,%d)" % (g["a"], g["b"] - 1)))
        elif g["kind"] == "mono":
            mono.append("colorchannelmixer=%s:enable='between(n,%d,%d)'" % (MONO_MATRIX, g["a"], g["b"] - 1))
    return ([TO_RGB] + mono + [FROM_RGB] if mono else []) + out


def echo_filters(echoes, fps, src: str, out: str) -> list:
    """The filter strings that put the echo of each row of `echoes` (`_edl.resolve_asides`: frames of the OUTPUT timeline and the aecho values) on the
    audio labelled `src`, ending at `out`. Each row splits the sound in two: the wet copy (through aecho) is silenced outside the span and the dry one
    inside it, and the two are summed (amix without normalising, so the level of the dry sound outside the span is unchanged). Both edges are hard cuts:
    the echo starts on the span's first frame and its tail stops dead on the span's end. `t` is the time of the joined (output) sound, from 0."""
    g, cur = [], src
    for i, e in enumerate(echoes):
        a, b = "%.6f" % (e["start_frame"] / float(fps)), "%.6f" % (e["end_frame"] / float(fps))
        inside, outside = "gte(t,%s)*lt(t,%s)" % (a, b), "lt(t,%s)+gte(t,%s)" % (a, b)
        nxt = out if i == len(echoes) - 1 else "[ec%d]" % i
        g.append("%sasplit=2[ed%d][ew%d]" % (cur, i, i))
        g.append("[ew%d]aecho=in_gain=%.3f:out_gain=%.3f:delays=%s:decays=%s,volume=volume=0:enable='%s'[ex%d]"
                 % (i, e["in_gain"], e["out_gain"], "|".join("%g" % d for d in e["delays"]), "|".join("%.3f" % d for d in e["decays"]), outside, i))
        g.append("[ed%d]volume=volume=0:enable='%s'[ey%d]" % (i, inside, i))
        g.append("[ey%d][ex%d]amix=inputs=2:duration=first:dropout_transition=0:normalize=0%s" % (i, i, nxt))
        cur = nxt
    return g


def look_segments(plan: dict) -> list:
    """One list for each kept range of the segments (x, y, look) of the looks (VQ-P10a), in the RANGE's own frame index and covering [0, b - a): `look` is None on a plain
    run, adjacent segments of one look are merged, and a range that no row of `plan["lut_grades"]` touches has the one segment (0, length, None). The rows are the
    timeline's (`_edl.resolve_lut_grades`): frames of the OUTPUT timeline, so the position of range k is the sum of the lengths of the ranges before it."""
    rows, out, pos = plan.get("lut_grades") or [], [], 0
    for a, b in plan["kept"]:
        length = b - a
        segs, at = [], 0
        for r in rows:
            lo, hi = max(r["start_frame"], pos) - pos, min(r["end_frame"], pos + length) - pos
            if hi <= lo:
                continue
            if lo > at:
                segs.append([at, lo, None])
            if segs and segs[-1][2] == r["look"] and segs[-1][1] == lo:
                segs[-1][1] = hi
            else:
                segs.append([lo, hi, r["look"]])
            at = hi
        if at < length:
            segs.append([at, length, None])
        out.append([tuple(x) for x in segs] if segs else [(0, length, None)])
        pos += length
    return out


def lut_file_filter(name: str) -> str:
    """The filter that draws a cube (VQ-P10a): `name` is the file's name in the work folder the compose runs in, built by code (`_lut_grade.cube_name`) and checked here
    against the one pattern a graph may carry, so that nothing else reaches the graph."""
    if not isinstance(name, str) or not _lut_grade.CUBE_FILE.fullmatch(name):
        raise ValueError("cube name")
    return "lut3d=file=%s:interp=tetrahedral" % name


def lut_filter(look: str) -> str:
    """The filter that draws a look's cube, by the look's id."""
    return lut_file_filter(_lut_grade.cube_name(look))


def graded_range(k: int, head: str, zf: str, segs: list, grades: str, fps, mask_tap) -> list:
    """The lines of kept range k when a look touches it (VQ-P10a). `head` is the range's trim of the source, `zf` its zoom, `grades` the colour effects' filters of the
    range with a comma after each (they come AFTER the look, so a flash stays white and a mono stays grey under any look). The look is applied on segments, never with
    `enable`: `TO_RGB` and `FROM_RGB` are scales, which take no `enable`, and a round trip through RGB is not the identity on 8 bits, so a frame outside the rows must never
    pass through them. `mask_tap(look)` is the label of the look's vignette mask, or None for a look with none."""
    g, base = [], "%s,%s,setsar=1" % (head, zf)
    length = segs[-1][1]

    def mask(look, x, y, j):
        tap = mask_tap(look) if mask_tap else None
        if tap is None:
            return None
        g.append("[%s]loop=loop=-1:size=1:start=0,fps=%s,trim=end_frame=%d,setpts=N/(%s*TB)[lm%d_%d]" % (tap, fps, y - x, fps, k, j))
        return "[lm%d_%d]" % (k, j)

    if len(segs) == 1:
        look = segs[0][2]
        m = mask(look, 0, length, 0)
        if m is None:
            return ["%s,%s,%s,%s,%sformat=yuv420p[v%d]" % (base, TO_RGB, lut_filter(look), FROM_RGB, grades, k)]
        g.insert(0, "%s,%s,%s[lg%d_0]" % (base, TO_RGB, lut_filter(look), k))
        g.append("[lg%d_0]%sblend=all_mode=multiply,%s,%sformat=yuv420p[v%d]" % (k, m, FROM_RGB, grades, k))
        return g
    g.append("%s,split=%d%s" % (base, len(segs), "".join("[lr%d_%d]" % (k, j) for j in range(len(segs)))))
    for j, (x, y, look) in enumerate(segs):
        cut = "[lr%d_%d]trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (k, j, x, y)
        if look is None:
            g.append("%s,format=yuv420p[lo%d_%d]" % (cut, k, j))
            continue
        before = len(g)
        m = mask(look, x, y, j)
        line = ["%s,%s,%s" % (cut, TO_RGB, lut_filter(look))]
        if m is None:
            g.append("%s,%s[lo%d_%d]" % (line[0], FROM_RGB, k, j))
        else:
            g.insert(before, "%s[lg%d_%d]" % (line[0], k, j))
            g.append("[lg%d_%d]%sblend=all_mode=multiply,%s[lo%d_%d]" % (k, j, m, FROM_RGB, k, j))
    g.append("%sconcat=n=%d:v=1:a=0,settb=1/%s,setpts=N,%sformat=yuv420p[v%d]" % ("".join("[lo%d_%d]" % (k, j) for j in range(len(segs))), len(segs), fps, grades, k))
    return g


def base_graph(plan: dict, *, source: str = "[0:v:0]", prepare=None, base: int = BASE, audio: bool = True, zoom_linear: bool = False, first_index: int = 0, mask_tap=None) -> list:
    """The filter strings of the cut and zoomed picture, with no layer and no pip: the source cut into the kept ranges, each zoomed about
    the face as the plan says, joined by `concat` into `[cv]` (and, when the plan has audio and `audio` is true, `[aout]`). The render
    (`compose_argv`) builds the picture from this one function. `plan` holds fps, size [w, h], kept, zoom, anchor, fade and
    has_audio, and src_matrix unless `prepare` is given. `source` is the label of the video input; `prepare` the filters from it to `[sv]`
    (by default the recording's framing at `base` times the output size); `base` the factor the picture is cut at, which `zoom_filter`
    needs to know. `zoom_linear` zooms with `zoom_filter_linear` (bilinear, exact positions, on a picture at the output size, so `base` is 1) instead of
    `zoom_filter`: the reference of the pixel check zooms the 1080x1920 proxy this way, as a browser zooms a video layer.

    The looks (VQ-P10a): a plan with `lut_grades` rows draws each look on its frames inside the range's line, after the zoom and before the colour effects (`graded_range`);
    a range that no row touches keeps the two lines below byte for byte. `mask_tap(look)` hands out the label of a look's vignette mask (None: the look has none)."""
    fps, (w, h) = plan["fps"], plan["size"]
    if plan.get("lut_grades") and first_index != 0:
        raise ValueError("a plan that holds a part of the kept list never carries looks")
    segments = look_segments(plan) if plan.get("lut_grades") else None
    kept, has_audio = plan["kept"], plan["has_audio"] and audio
    n = len(kept)
    if prepare is None:
        prepare = "fps=%s:start_time=0,%s,format=yuv420p" % (fps, framing_filter(w, h, plan["src_matrix"]))
    g = ["%s%s[sv]" % (source, prepare)]
    if n > 1:
        g.append("[sv]split=%d%s" % (n, "".join("[s%d]" % k for k in range(n))))
        src_v = ["[s%d]" % k for k in range(n)]
    else:
        src_v = ["[sv]"]
    cat_in = []
    zoom, fade = plan["zoom"], plan["fade"]
    effects = plan.get("effects") or {}
    for k, (a, b) in enumerate(kept):
        z0, z1 = zoom_levels(zoom, first_index + k, b - a, fps)       # first_index: the number of the first kept range when a plan holds a part of the list
        fx = effects.get(first_index + k) or {}                      # the punches and grades of this range (`_edl.range_effects`), in its own frame index
        punches = fx.get("punches") or ()
        zf = (zoom_filter_linear(z0, z1, b - a, plan["anchor"], w, h, punches) if zoom_linear
              else zoom_filter(z0, z1, b - a, plan["anchor"], w, h, fps, base, punches))
        grades = "".join("%s," % f for f in grade_filters(fx.get("grades") or []))
        if segments is not None and any(sg[2] is not None for sg in segments[k]):      # a look touches this range (VQ-P10a)
            g += graded_range(k, "%strim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (src_v[k], a, b), zf, segments[k], grades, fps, mask_tap)
        elif grades:      # a grade comes after the zoom, before the format the range is joined in
            g.append("%strim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,%s,setsar=1,%sformat=yuv420p[v%d]" % (src_v[k], a, b, zf, grades, k))
        else:
            g.append("%strim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,%s,setsar=1,format=yuv420p[v%d]" % (src_v[k], a, b, zf, k))
        cat_in.append("[v%d]" % k)
        if has_audio:
            g.append(voice_range(fps, fade, a, b, k))
            cat_in.append("[a%d]" % k)
    g.append("%sconcat=n=%d:v=1:a=%d[cv]%s" % ("".join(cat_in), n, 1 if has_audio else 0, "[ca]" if has_audio else ""))
    if has_audio:
        g += voice_tail(plan, "[ca]", "[aout]")
    return g


def voice_range(fps, fade: float, a: int, b: int, k: int) -> str:
    """The filter that cuts kept range k (source frames a to b) out of the recording's sound, labelled `[a<k>]`: a few milliseconds of fade at each end, so that a cut
    never clicks; the length stays, so sound and picture stay in step. One source of the voice's bytes: `base_graph` and `voice_graph` both use it."""
    d = min(fade, (b - a) / fps / 2)
    return ("[0:a:0]aresample=async=1:first_pts=0,atrim=start=%.6f:end=%.6f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=%.4f,afade=t=out:st=%.6f:d=%.4f[a%d]"
            % (a / fps, b / fps, d, (b - a) / fps - d, d, k))


def voice_tail(plan: dict, src: str, out: str) -> list:
    """What comes after the joined sound `src` in the voice's chain: an aside's echo (`echo_filters`; a plan with none is what it always was), then the sample format,
    ending at the label `out`."""
    if plan.get("echoes"):
        return echo_filters(plan["echoes"], plan["fps"], src, "[ce]") + ["[ce]aformat=sample_rates=48000:channel_layouts=stereo%s" % out]
    return ["%saformat=sample_rates=48000:channel_layouts=stereo%s" % (src, out)]


def voice_graph(plan: dict, out: str) -> list:
    """The voice alone as an audio-only graph (the first half of the sound mix, VQ-P5): the same per-range filters as the picture's graph makes (`voice_range`),
    joined by an audio `concat` and ending, through `voice_tail`, at the label `out`. The recording is input 0."""
    fps, fade, kept = plan["fps"], plan["fade"], plan["kept"]
    g = [voice_range(fps, fade, a, b, k) for k, (a, b) in enumerate(kept)]
    g.append("%sconcat=n=%d:v=0:a=1[ca]" % ("".join("[a%d]" % k for k in range(len(kept))), len(kept)))
    return g + voice_tail(plan, "[ca]", out)


# The glass layout of the cutaway page (`blocks/oh/cutaway/renderat.html`, `drawGlass`), drawn by the filter graph for a clip. The look values (blur, tint alpha,
# radius, ratio) come from the preset; these are the page's own constants, copied here: the safe side margin, the tallest picture, and the shadow
# (`shadowColor` 0.45, `shadowBlur` 48, `shadowOffsetY` 12; a canvas blurs a shadow with a deviation of half its `shadowBlur`).
GLASS_FRAME = (1080, 1920)
GLASS_SAFE = 65
GLASS_MAX_FG_H = 1700
SHADOW_ALPHA, SHADOW_BLUR, SHADOW_DY = 0.45, 48, 12
GBLUR_STEPS = 3                      # gblur approximates a Gaussian with this many passes: 3 is within a level or two of a true one


def js_round(x: float) -> int:
    """`Math.round`: halves go up."""
    return int(math.floor(x + 0.5))


def glass_box(w: int, h: int) -> dict:
    """The centred picture of the glass layout for a clip of `w` x `h`: whole, within the safe side margins and the tallest height, as the page computes it."""
    fw0, fh0 = GLASS_FRAME
    scale = min((fw0 - 2 * GLASS_SAFE) / float(w), GLASS_MAX_FG_H / float(h))
    bw, bh = js_round(w * scale), js_round(h * scale)
    return {"x": js_round((fw0 - bw) / 2.0), "y": js_round((fh0 - bh) / 2.0), "w": bw, "h": bh}


def rounded_alpha(radius: int, gain: float = 1.0, ox: str = "W/2", oy: str = "H/2", hw: str = "W/2", hh: str = "H/2") -> str:
    """The `geq` expression of a rounded rectangle's coverage (0 to 255, one pixel of soft edge, `gain` times it): the pip's mask pattern. `ox`, `oy` are the
    centre and `hw`, `hh` the half sizes, as expressions."""
    body = "clip((%d-hypot(max(abs(X+0.5-%s)-(%s-%d),0),max(abs(Y+0.5-%s)-(%s-%d),0)))*255,0,255)" % (radius, ox, hw, radius, oy, hh, radius)
    return body if gain == 1.0 else "%s*%.2f" % (body, gain)


ORIENTATION_FILTERS = {2: "hflip", 3: "hflip,vflip", 4: "vflip", 5: "transpose=0", 6: "transpose=1", 7: "transpose=3", 8: "transpose=2"}      # EXIF orientation 2 to 8, baked (VQ-P10a)


def picture_grade_argv(ffmpeg: str, src: str, kind: str, cube: str, out: str, alpha: bool = False, orientation: int = 1) -> list:
    """The pass that grades one picture of a followed cutaway (VQ-P10a): `src` (a path relative to the work folder, `lut_src/<slot>.<kind>`) read through its forced demuxer
    (`asset_input`), turned upright by its EXIF orientation, converted to planar RGB (a JPEG as full-range BT.601, which JFIF is), drawn through the cube `cube` (a name
    built by code, checked by `lut_file_filter`) and written as one PNG, `out`, with no metadata. A picture with an alpha channel keeps it exactly: lut3d leaves the
    alpha plane alone. `src` must carry no EXIF orientation of its own (the pass writes it with
    `_assets.jpeg_upright_copy`): ffmpeg 6 and later turn a picture by its orientation themselves, and the filters here already did. The browser's colour management is not done (ffmpeg 5.1 has none): the values are graded as sRGB."""
    if kind not in ("png", "jpg") or not isinstance(orientation, int) or isinstance(orientation, bool) or not 1 <= orientation <= 8:
        raise ValueError("picture")
    chain = []
    if orientation in ORIENTATION_FILTERS:
        chain.append(ORIENTATION_FILTERS[orientation])
    chain.append("scale=flags=%s%s" % (SWS, ":in_range=pc:in_color_matrix=bt601" if kind == "jpg" else ""))
    chain += ["format=gbrap" if alpha else "format=gbrp", lut_file_filter(cube), "format=rgba" if alpha else "format=rgb24"]
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", *asset_input(kind, src), "-map", "0:v:0", "-vf", ",".join(chain),
            "-frames:v", "1", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-f", "image2", "-c:v", "png", out]


def clip_filters(c: dict, src: int, i: int, fps, total: int, draft: bool = False) -> tuple:
    """The filters of one clip cutaway: ([filter strings], the label of its stream). The stream is `total` frames of 1080x1920 gbrap, the clip's picture on the
    entry's frames `start_frame` to `end_frame` - 1 and transparent on every other frame (the pip's pattern: no `enable` expression, nothing to be a
    frame off). The clip is conformed to `fps`, plays from the entry's first frame and holds its last frame to the entry's end. The heavy work (the blur,
    the scale) is done on the entry's own frames only, before the stream is padded to the length of the output. `c` holds asset, start_frame, end_frame, mode
    ("cover" or "glass") and, for glass, box {x, y, w, h}, radius, blur, tint ("RRGGBB" or None) and tint_alpha."""
    fw, fh = GLASS_FRAME
    shadow_dy, shadow_blur = SHADOW_DY, SHADOW_BLUR
    if draft:      # `c` is already the draft's (`draft_geometry`); the fixed numbers of the look are halved by the same function
        fw, fh, shadow_dy, shadow_blur = draft_px(fw, True), draft_px(fh, True), draft_px(shadow_dy), draft_px(shadow_blur)
    lo = max(0, c["start_frame"])
    hi = min(c["end_frame"], total) - 1
    n = hi - lo + 1
    if n < 1:
        raise Refusal("clip_no_frames", "clip")
    clock = "setpts=N/(%s*TB)" % fps
    rgb = "in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s" % SWS
    head = "[%d:v:0]fps=%s:start_time=0,tpad=stop=-1:stop_mode=clone,trim=end_frame=%d,%s" % (src, fps, n, clock)
    k = "%d" % i
    cube = "," + lut_file_filter(c["cube"]) if c.get("cube") else ""      # a clip that follows a look (VQ-P10a): the cube is the last filter of its picture, before it is padded and masked
    g = []
    if c["mode"] == "glass":
        box, r, blur = c["box"], c["radius"], c["blur"]
        bw, bh = fw + 4 * int(math.ceil(blur)), fh + 4 * int(math.ceil(blur))
        g.append("%s,split=2[gs%s][gf%s]" % (head, k, k))
        g.append("[gs%s]scale=%d:%d:force_original_aspect_ratio=increase:%s,format=gbrp,crop=%d:%d,setsar=1,gblur=sigma=%g:steps=%d,crop=%d:%d[gb%s]"
                 % (k, bw, bh, rgb, bw, bh, blur, GBLUR_STEPS, fw, fh, k))
        top = "gb%s" % k
        if c.get("tint"):
            alpha = max(0, min(255, js_round(c["tint_alpha"] * 255)))
            g.append("color=c=0x%s%02X:s=%dx%d:r=%s,format=gbrap,trim=end_frame=%d,%s[gt%s]" % (c["tint"], alpha, fw, fh, fps, n, clock, k))
            g.append("[%s][gt%s]overlay=0:0:format=gbrp[gl%s]" % (top, k, k))
            top = "gl%s" % k
        sx, sy = box["x"] + box["w"] / 2.0, box["y"] + shadow_dy + box["h"] / 2.0
        shadow = rounded_alpha(r, SHADOW_ALPHA, "%g" % sx, "%g" % sy, "%g" % (box["w"] / 2.0), "%g" % (box["h"] / 2.0))
        g.append("color=c=black:s=%dx%d:r=1:d=1,geq=lum='%s':cb=128:cr=128,format=gray,gblur=sigma=%g:steps=%d,loop=loop=-1:size=1:start=0,fps=%s,trim=end_frame=%d,%s[sm%s]"
                 % (fw, fh, shadow, shadow_blur / 2.0, GBLUR_STEPS, fps, n, clock, k))
        g.append("color=c=black:s=%dx%d:r=%s,format=gbrp,trim=end_frame=%d,%s[sb%s]" % (fw, fh, fps, n, clock, k))
        g.append("[sb%s][sm%s]alphamerge[sh%s]" % (k, k, k))
        g.append("[%s][sh%s]overlay=0:0:format=gbrp[gd%s]" % (top, k, k))
        g.append("[gf%s]scale=%d:%d:%s,format=gbrp,setsar=1[fs%s]" % (k, box["w"], box["h"], rgb, k))
        g.append("color=c=black:s=%dx%d:r=1:d=1,geq=lum='%s':cb=128:cr=128,format=gray,loop=loop=-1:size=1:start=0,fps=%s,trim=end_frame=%d,%s[fm%s]"
                 % (box["w"], box["h"], rounded_alpha(r), fps, n, clock, k))
        g.append("[fs%s][fm%s]alphamerge[fc%s]" % (k, k, k))
        g.append("[gd%s][fc%s]overlay=%d:%d:format=gbrp%s[lay%s]" % (k, k, box["x"], box["y"], cube, k))
    else:
        g.append("%s,scale=%d:%d:force_original_aspect_ratio=increase:%s,format=gbrp,crop=%d:%d,setsar=1%s[lay%s]" % (head, fw, fh, rgb, fw, fh, cube, k))
    g.append("[lay%s]tpad=start=%d:start_mode=clone:stop=-1:stop_mode=clone,trim=end_frame=%d,%s,format=gbrp[ca%s]" % (k, lo, total, clock, k))
    g.append("color=c=black:s=16x16:r=%s,geq=lum='if(between(N,%d,%d),255,0)':cb=128:cr=128,format=gray,trim=end_frame=%d,%s,scale=%d:%d:flags=%s[cm%s]"
             % (fps, lo, hi, total, clock, fw, fh, SWS, k))
    g.append("[ca%s][cm%s]alphamerge[cc%s]" % (k, k, k))
    return g, "cc%s" % k


GRAPH_MAX_BYTES = 131071      # validity: Linux refuses one argument of 131072 bytes or more (MAX_ARG_STRLEN, NUL included), and the graph is one argument
TR_SCALE = "bicubic+accurate_rnd+bitexact"      # a transition's scales: bit-exact, like every scale of the engine


def _g(x) -> str:
    """A number as filter text: the shortest text that reads back as the same double (a folded constant must be the number the expression would compute: a posterize
    step that lands exactly on a whole number floors differently for a number rounded at the tenth digit)."""
    text = repr(float(x))
    return "0" if text in ("0.0", "-0.0") else (text[:-2] if text.endswith(".0") else text)


def _even(x: float) -> int:
    return max(2, int(round(x / 2.0)) * 2)


def glitch_expressions(s: int, i: float, folded: bool = True, draft: bool = False) -> tuple:
    """The two `geq` filter texts of a glitch frame `s` (the output frame number) at intensity `i`: the channel shift and block displacement, then the
    scanline and posterize pass. `folded` writes the terms that hold only `s` or `i` as numbers; unfolded writes them as the arithmetic they are: the
    same expression, so the two draw the same frame (a test holds that). `draft`: the pixel constants (the block sizes, the shift and the displacement) go through
    `draft_px`, the draft's graph being laid out at half size."""
    P = draft_px if draft else (lambda v: v)
    shift = int(js_round(P(37.8) * i))
    hh = "mod(floor(X/%s)*73856093+floor(Y/%s)*19349663+%s,1000)" % (_g(P(90)), _g(P(240)), s * 83492791 if folded else "%d*83492791" % s)
    if folded:
        dx = "(mod(floor(Y/%s)*7919+%d,997)/997-0.5)*%s+if(gt(%s,830),(mod(%s*7,1000)/1000-0.5)*%s,0)" % (_g(P(32)), s * 104729, _g(P(194.4) * i), hh, hh, _g(P(378) * i))
        scan = "(1-%s*mod(Y,2))" % _g(0.05 * i)
        q = _g(256 / (256 - 124 * i))
    else:
        dx = "(mod(floor(Y/%s)*7919+%d*104729,997)/997-0.5)*(%s*%s)+if(gt(%s,830),(mod(%s*7,1000)/1000-0.5)*(%s*%s),0)" % (_g(P(32)), s, _g(P(194.4)), _g(i), hh, hh, _g(P(378)), _g(i))
        scan = "(1-(0.05*%s)*mod(Y,2))" % _g(i)
        q = "(256/(256-124*%s))" % _g(i)
    first = "geq=r='r(clip(X+(%s)+%d,0,W-1),Y)':g='g(clip(X+(%s),0,W-1),Y)':b='b(clip(X+(%s)-%d,0,W-1),Y)'" % (dx, shift, dx, dx, shift)
    second = "geq=" + ":".join("%s='floor(%s(X,Y)*%s/%s)*%s'" % (c, c, scan, q, q) for c in "rgb")
    return first, second


def transition_frame_filters(row: dict, frame: int, i: float, src: str, size: tuple, draft: bool = False) -> tuple:
    """([filter strings], the label of the result) for one frame of a transition: a stream of one frame (`src`, a label without brackets) is drawn with the
    kind's chain, every number a constant (no time expression), every label starting with `tr_`. `row` holds kind, params (the kind's numbers from the data
    file) and, for blur_to_card, color. The picture is planar RGB at full range (gbrp)."""
    w, h = size
    p, kind, f = row["params"], row["kind"], "%d" % frame
    out = "tr_f%s" % f
    if kind == "glitch":
        first, second = glitch_expressions(frame, i, True, draft)
        return ["[%s]%s,%s[%s]" % (src, first, second, out)], out
    if kind == "dip":
        lut = "val*%s" % _g(1 - i)
        return ["[%s]lutrgb=r='%s':g='%s':b='%s'[%s]" % (src, lut, lut, lut, out)], out
    if kind == "blur_to_card":
        d = p["darken"] * i
        bg = row["color"].lstrip("#")
        chans = [int(bg[k:k + 2], 16) for k in (0, 2, 4)]
        lut = ":".join("%s='val*%s+%s'" % (c, _g(1 - d), _g(v * d)) for c, v in zip("rgb", chans))
        return ["[%s]gblur=sigma=%s:steps=3,lutrgb=%s[%s]" % (src, _g(p["sigma"] * i), lut, out)], out
    if kind == "bloom":
        keep = "if(gte(val,%d),val,0)" % p["threshold"]
        g = ["[%s]split=2[tr_o%s][tr_h%s]" % (src, f, f),
             "[tr_h%s]lutrgb=r='%s':g='%s':b='%s',scale=%d:%d:flags=area+accurate_rnd+bitexact,gblur=sigma=%s:steps=3,scale=%d:%d:flags=%s[tr_b%s]"
             % (f, keep, keep, keep, w // 4, h // 4, _g(p["sigma"] * i), w, h, TR_SCALE, f),
             "[tr_o%s][tr_b%s]blend=all_mode=screen:all_opacity=%s[%s]" % (f, f, _g(p["opacity"] * i), out)]
        return g, out
    if kind == "zoom_blur":
        c = p["copies"]
        heads = "".join("[tr_z%s_%d]" % (f, k) for k in range(c))
        g = ["[%s]split=%d%s" % (src, c, heads)]
        for k in range(1, c):
            grow = 1 + p["spread"] * i * k / float(c - 1)
            g.append("[tr_z%s_%d]scale=%d:%d:flags=%s,crop=%d:%d:(iw-%d)/2:(ih-%d)/2[tr_y%s_%d]" % (f, k, _even(w * grow), _even(h * grow), TR_SCALE, w, h, w, h, f, k))
        ins = "[tr_z%s_0]" % f + "".join("[tr_y%s_%d]" % (f, k) for k in range(1, c))
        shift = int(js_round(p["shift_px"] * i))
        g.append("%smix=inputs=%d:weights='%s',rgbashift=rh=-%d:bh=%d[%s]" % (ins, c, " ".join(["1"] * c), shift, shift, out))
        return g, out
    raise Refusal("bad_transition", kind)


def transition_stage(cur: str, rows: list, fps, total: int, size: tuple, draft: bool = False) -> tuple:
    """([filter strings], the label) of the transitions, drawn on the composed picture `cur` (a label without brackets, planar RGB), under the captions.
    The picture is split in as many branches as there are segments, in output-frame order: a plain run is `trim`med as it is, each frame of a transition is
    its own one-frame segment drawn with the kind's chain (`transition_frame_filters`), and a `concat` joins them and retimes once on the frame grid
    (`settb`, then the frame number: the retime of R3-11). No frame is added or removed. `rows` are the plan's transitions (frames sorted, never overlapping);
    every label the stage writes starts with `tr_`. `draft`: the plan is a draft's (`draft_geometry`), `size` its size, the glitch's pixel constants halved."""
    frames = sorted((f, i, r) for r in rows for f, i in r["frames"])
    segs, pos = [], 0
    for f, i, r in frames:
        if f > pos:
            segs.append((pos, f, None, 0.0))
        segs.append((f, f + 1, r, i))
        pos = f + 1
    if pos < total:
        segs.append((pos, total, None, 0.0))
    m = len(segs)
    g = ["[%s]split=%d%s" % (cur, m, "".join("[tr_s%d]" % k for k in range(m)))]
    outs = []
    for k, (a, b, r, i) in enumerate(segs):
        cut = "[tr_s%d]trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (k, a, b)
        if r is None:
            g.append("%s[tr_p%d]" % (cut, k))
            outs.append("[tr_p%d]" % k)
            continue
        g.append("%s[tr_t%d]" % (cut, k))
        more, label = transition_frame_filters(r, a, i, "tr_t%d" % k, size, draft)
        g += more
        outs.append("[%s]" % label)
    g.append("%sconcat=n=%d:v=1:a=0,settb=1/%s,setpts=N[tr_out]" % ("".join(outs), m, fps))
    return g, "tr_out"


def blur_filter(src: str, p: dict, color: str, out: str) -> str:
    """The text of the blurred shot (P4b): `[src]gblur=sigma=<sigma>:steps=3,colorchannelmixer=<matrix>,lutrgb=<darken toward color>[out]`, every number a
    constant, on a planar RGB picture. The matrix is the linear mix of the identity and the mono matrix at `saturation` (1 keeps the colour, 0 is fully
    grey) and is left out at 1. The darken is the `blur_to_card` formula (`val*(1-d)+channel*d` for each channel of `color`, the theme's `bg`), so at
    saturation 1 the text is the blur_to_card frame text at intensity 1.0 for the same numbers."""
    parts = ["[%s]gblur=sigma=%s:steps=3" % (src, _g(p["sigma"]))]
    s = p["saturation"]
    if s != 1:
        mono = (.2126, .7152, .0722)
        parts.append("colorchannelmixer=" + ":".join("%s%s=%s" % (c, d, _g((1 - s) * mono[j] + (s if i == j else 0)))
                                                     for i, c in enumerate("rgb") for j, d in enumerate("rgb")))
    d = p["darken"]
    bg = color.lstrip("#")
    chans = [int(bg[k:k + 2], 16) for k in (0, 2, 4)]
    parts.append("lutrgb=" + ":".join("%s='val*%s+%s'" % (c, _g(1 - d), _g(v * d)) for c, v in zip("rgb", chans)))
    return ",".join(parts) + "[%s]" % out


def blur_stage(cur: str, rows: list, fps, total: int) -> tuple:
    """([filter strings], the label) of the blurred shot under the beats (P4b), drawn on the speaker's picture `cur` (a label without brackets, planar RGB) at
    [base], so every card, picture and caption is drawn over it, sharp. The picture is split in as many branches as there are segments, in output-frame
    order: a plain run is `trim`med as it is, each blurred span is one segment drawn by `blur_filter`, and a `concat` joins them and retimes once on the
    frame grid (`settb`, then the frame number: the retime of R3-11). No frame is added or removed. `rows` are the plan's blurs ({start_frame, end_frame,
    params, color}; frames sorted, never overlapping); constants and segments only (no `enable` and no time expression); every label starts with `bk_`."""
    segs, pos = [], 0
    for r in sorted(rows, key=lambda r: r["start_frame"]):
        if r["start_frame"] > pos:
            segs.append((pos, r["start_frame"], None))
        segs.append((r["start_frame"], r["end_frame"], r))
        pos = r["end_frame"]
    if pos < total:
        segs.append((pos, total, None))
    m = len(segs)
    g = ["[%s]split=%d%s" % (cur, m, "".join("[bk_s%d]" % k for k in range(m)))]
    outs = []
    for k, (a, b, r) in enumerate(segs):
        cut = "[bk_s%d]trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (k, a, b)
        if r is None:
            g.append("%s[bk_p%d]" % (cut, k))
        else:
            g.append("%s[bk_t%d]" % (cut, k))
            g.append(blur_filter("bk_t%d" % k, dict(r["params"]), r["color"], "bk_p%d" % k))
        outs.append("[bk_p%d]" % k)
    g.append("%sconcat=n=%d:v=1:a=0,settb=1/%s,setpts=N[bk_out]" % ("".join(outs), m, fps))
    return g, "bk_out"


# ---------------------------------------------------------------- the sound mix (VQ-P5)

SAMPLE_RATE = 48000                  # the rate of everything the mix touches: the library's files, the mix and the encode
AUDIO_THREADS = 1                    # the audio passes: one thread each (decoder, filter graph), so the same bytes come out at any core count (C9)
MIX_FORMAT = "pcm_f32le"             # the mix is written as 32-bit float WAV: a sum at unity can pass 0 dBFS, and an integer file would clip what the loudness pass has not yet scaled
LOUDNORM_KEYS = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
LOUDNORM_TP_MIN = -9.0               # loudnorm's own range for the true-peak target is -9 to 0 dB
PASS_SECONDS_MIN = 30                # the least time a pass of the mix is given, whatever is left of the render's
LOUDNORM_GATE = -70.0                # loudnorm's absolute gate: a mix whose gated measure is at it has no sound to scale
LINEAR_EPS = 0.05                    # dB: loudnorm's linear test is `input_tp + gain <= target`, and its numbers are rounded to two places
VOICE_LEVEL_ASSUMED = -23.0          # LUFS: the voice's level where it is not measured (a dry run's argv, a voice with no sound)
DETECTOR_OFFSET_DB = 1.24            # dB: the compressor's detector reads a tone this much above its loudness (measured on a tone at -33, -23 and -15 dBFS: the dip came out 0.93 dB deep with none)
KEY_GAIN_MIN, KEY_GAIN_MAX = -40.0, 60.0      # dB: the duck's key gain is clamped (a voice far from any speaking level)
LIMITER_ATTACK_MS, LIMITER_RELEASE_MS = 5.0, 50.0      # alimiter's fixed attack and release (ms)
LIMITER_MARGIN_DB = 1.5              # the limiter's sample-peak ceiling is this far under the true-peak target (a true peak is above a sample peak)
LIMITER_ROUNDS = 2                   # at most this many limited passes before the master is left to loudnorm as it is


def samples_of(seconds: float) -> int:
    """The sample a time falls on at SAMPLE_RATE."""
    return int(round(seconds * SAMPLE_RATE))


def sample_of_frame(frame: int, fps) -> int:
    """The sample a frame of the output starts on."""
    return int(round(frame * SAMPLE_RATE / float(fps)))


def _lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def bed_segments(dropouts: list, total: int) -> list:
    """The bed's stretches in order as ("p", first, last) for sound that passes and ("s", first, last) for a flat silence, in samples of a stream of `total`: the silences are
    the `dropouts` ({start, end} in seconds) clipped to the stream. No silence: an empty list (the whole stream passes)."""
    seq, pos = [], 0
    for row in dropouts:
        a, z = max(pos, min(total, samples_of(row["start"]))), min(total, samples_of(row["end"]))
        if z <= a:
            continue
        if a > pos:
            seq.append(("p", pos, a))
        seq.append(("s", a, z))
        pos = z
    if seq and total > pos:
        seq.append(("p", pos, total))
    return seq


def bed_is_silent(dropouts: list, total: int) -> bool:
    """True when the silences cover the whole video, so no sound of the bed passes at all."""
    seq = bed_segments(dropouts, total)
    return bool(seq) and not any(kind == "p" for kind, _, _ in seq)


def duck_key_gain(duck: dict, voice_lufs) -> float:
    """The gain (dB) the voice is raised by before the compressor's detector so that the bed dips by `depth_db` while the voice speaks, whatever the voice's level (VQ-P5 review,
    finding 4). The compressor takes `ratio` : 1 above `threshold_db`, so a reduction of `depth_db` needs the detector `depth / (1 - 1/ratio)` dB over the threshold: the gain is that,
    plus the threshold, minus the voice's measured level (`voice_lufs`, loudnorm's integrated loudness of the voice alone; None, or a voice with no sound, assumes -23). A ratio of 1
    cannot compress: 0."""
    if duck["ratio"] <= 1.0001:
        return 0.0
    level = voice_lufs if isinstance(voice_lufs, (int, float)) and math.isfinite(voice_lufs) else VOICE_LEVEL_ASSUMED
    return max(KEY_GAIN_MIN, min(KEY_GAIN_MAX, duck["depth_db"] / (1.0 - 1.0 / duck["ratio"]) + duck["threshold_db"] - level - DETECTOR_OFFSET_DB))


def ducked_bed(bed: dict, ramp_seconds: float, dropouts: list, total: int, src, key: str, out: str, voice_lufs=None) -> list:
    """The bed's filters from the label `src` (a stream of `total` samples: the looped file, cut to the output's length; None when the silences cover the whole video, and then the
    bed is exact silence of `total` samples) to `out`: its gain, then the silences of `dropouts` ({start, end} in seconds, each a flat stretch of exact zero, a ramp of
    `ramp_seconds` on the sound on either side of it; the stream is cut with `atrim` and joined again by `concat`, so no expression of time is in the graph), then the
    sidechain compressor keyed on `key` (the voice: the duck is set on the bed and never on the voice, the registry's relation). The compressor is full wet and the voice is
    raised by `duck_key_gain` before the detector, so the dip is `depth_db`."""
    duck = bed["duck"]
    g, cur = [], None
    seq = bed_segments(dropouts, total)
    passing = [x for x in seq if x[0] == "p"]
    if src is None:
        g.append("anullsrc=r=%d:cl=stereo,aformat=sample_fmts=fltp,atrim=end_sample=%d,asetpts=PTS-STARTPTS[bd]" % (SAMPLE_RATE, total))
        cur = "[bd]"
    else:
        g.append("%saformat=sample_fmts=fltp:sample_rates=%d:channel_layouts=stereo,volume=%gdB[bg]" % (src, SAMPLE_RATE, bed["gain_db"]))
        cur = "[bg]"
    if seq and src is not None:
        ramp = samples_of(ramp_seconds)
        g.append("[bg]asplit=%d%s" % (len(passing), "".join("[bp%d]" % i for i in range(len(passing)))))
        labels, pi = [], 0
        for n, (kind, a, z) in enumerate(seq):
            label = "[bq%d]" % n
            if kind == "p":
                r = min(ramp, (z - a) // 2)
                fades = ""
                if r and n > 0:             # after a silence: the sound ramps up
                    fades += ",afade=t=in:st=0:d=%.8f" % (r / float(SAMPLE_RATE))
                if r and n + 1 < len(seq):  # before a silence: the sound ramps down
                    fades += ",afade=t=out:st=%.8f:d=%.8f" % ((z - a - r) / float(SAMPLE_RATE), r / float(SAMPLE_RATE))
                g.append("[bp%d]atrim=start_sample=%d:end_sample=%d,asetpts=PTS-STARTPTS%s%s" % (pi, a, z, fades, label))
                pi += 1
            else:
                g.append("anullsrc=r=%d:cl=stereo,aformat=sample_fmts=fltp,atrim=end_sample=%d,asetpts=PTS-STARTPTS%s" % (SAMPLE_RATE, z - a, label))
            labels.append(label)
        g.append("%sconcat=n=%d:v=0:a=1[bd]" % ("".join(labels), len(labels)))
        cur = "[bd]"
    if duck["depth_db"] > 0:
        g.append("%svolume=%.4fdB[kk]" % (key, duck_key_gain(duck, voice_lufs)))
        g.append("%s[kk]sidechaincompress=level_in=1:threshold=%.9f:ratio=%g:attack=%g:release=%g:makeup=1:mix=1%s"
                 % (cur, _lin(duck["threshold_db"]), duck["ratio"], duck["attack_ms"], duck["release_ms"], out))
    else:                       # no dip asked: the bed goes on as it is (the caller made no copy of the voice for a key)
        g.append("%sanull%s" % (cur, out))
    return g


def mix_argv(ffmpeg: str, plan: dict, out_name: str = "mix.wav") -> list:
    """Pass A of the sound (VQ-P5): the whole audio mix of the render as one WAV (32-bit float, 48 kHz stereo), the length of the output. `plan["audio"]` holds
    `bed` (None, or {item, gain_db, duck}: the library's file looped and cut to the output's length, set under the voice by `ducked_bed`), `sfx` (rows {id, item,
    frame, gain_db}), `files` ({item: {path, samples}}), `dropouts` ({start, end} in seconds), `ramp_seconds`, `voice_lufs` (the voice's measured loudness, which sets the
    duck: None before it is measured) and `master` (None, or {gain_db, limit_db}: a constant gain and a peak limiter at the end of the mix, for a mix the linear master could not
    hold, `master_state`). The voice is the picture's graph's own (`voice_graph`) and first in the sum; every other input is delayed to its sample (`adelay` in samples) and summed
    at unity with `amix` (`normalize=0`: nothing is averaged). A library file is read as RAW PCM (`_audio.raw_input`), the bed with `-stream_loop -1` (no copy of it in memory).
    One thread everywhere and the bit-exact flags: the same argv gives the same bytes at any core count. No path is inside the filter graph."""
    import _audio
    a = plan["audio"]
    total = sample_of_frame(plan["out_frames"], plan["fps"])
    inputs = ["-threads", str(AUDIO_THREADS), *RECORDING_IN, "-i", plan["src"]]
    bed, rows = a.get("bed"), a.get("sfx") or []
    if bed and bed_is_silent(a.get("dropouts") or [], total):
        bed_src = None          # the silences cover the whole video: the bed is silence and its file is not opened
    else:
        bed_src = bed["item"] if bed else None
    idx, nxt = {}, 1
    for item in ([bed_src] if bed_src else []) + [r["item"] for r in rows]:
        if item not in idx:
            inputs += (["-stream_loop", "-1"] if item == bed_src else []) + _audio.raw_input(a["files"][item]["path"])
            idx[item] = nxt
            nxt += 1
    fmt = "aformat=sample_fmts=fltp:sample_rates=%d:channel_layouts=stereo" % SAMPLE_RATE
    g = voice_graph(plan, "[vv]")
    mixed = []
    duck_on = bool(bed and bed["duck"]["depth_db"] > 0)
    if bed:
        # The bed and the voice run a second past the video and the mix is cut at the video's end: the compressor and the mix meet the ends of their inputs past the cut, where
        # ffmpeg's handling of the last frames is not the same from run to run (it was, in the last 2048 samples).
        over = total + SAMPLE_RATE
        if duck_on:
            g.append("[vv]apad=pad_len=%d,asplit=2[vm][vk]" % SAMPLE_RATE)
            mixed.append("[vm]")
            key = "[vk]"
        else:
            g.append("[vv]apad=pad_len=%d[vm]" % SAMPLE_RATE)
            mixed.append("[vm]")
            key = "[nokey]"
        loop = ("[%d:a]%s,atrim=end_sample=%d,asetpts=PTS-STARTPTS[bl]" % (idx[bed_src], fmt, over)) if bed_src else None
        if loop:
            g.append(loop)
        g += ducked_bed(bed, a["ramp_seconds"], a.get("dropouts") or [], over, "[bl]" if bed_src else None, key, "[bdk]", a.get("voice_lufs"))
        mixed.append("[bdk]")
    elif rows:
        mixed.append("[vv]")
    uses = {}
    for r in rows:
        uses[r["item"]] = uses.get(r["item"], 0) + 1
    for item, count in uses.items():
        if count > 1:
            g.append("[%d:a]%s,asplit=%d%s" % (idx[item], fmt, count, "".join("[x%d_%d]" % (idx[item], i) for i in range(count))))
    seen = {}
    for i, r in enumerate(rows):
        n = seen[r["item"]] = seen.get(r["item"], -1) + 1
        head = "[x%d_%d]" % (idx[r["item"]], n) if uses[r["item"]] > 1 else "[%d:a]%s," % (idx[r["item"]], fmt)
        delay = sample_of_frame(r["frame"], plan["fps"])
        g.append("%s%svolume=%gdB[sx%d]" % (head, ("adelay=delays=%dS:all=1," % delay) if delay else "", r["gain_db"], i))
        mixed.append("[sx%d]" % i)
    master = a.get("master")
    tail = ""
    if master:      # a constant gain, then a peak limiter at a fixed ceiling (a fixed attack and release; `latency` keeps the mix on the frames)
        tail = ",volume=%.4fdB,alimiter=limit=%.6f:attack=%g:release=%g:level=0:latency=1,aformat=sample_fmts=flt:sample_rates=%d:channel_layouts=stereo" % (
            master["gain_db"], _lin(master["limit_db"]), LIMITER_ATTACK_MS, LIMITER_RELEASE_MS, SAMPLE_RATE)
    if len(mixed) > 1:
        g.append("%samix=inputs=%d:duration=longest:dropout_transition=0:normalize=0,atrim=end_sample=%d,aformat=sample_fmts=flt:sample_rates=%d:channel_layouts=stereo%s[mix]"
                 % ("".join(mixed), len(mixed), total, SAMPLE_RATE, tail))
    else:
        g.append("[vv]aformat=sample_fmts=flt:sample_rates=%d:channel_layouts=stereo%s[mix]" % (SAMPLE_RATE, tail))
    graph = ";".join(g)
    if len(graph.encode()) > GRAPH_MAX_BYTES:
        raise Refusal("graph_too_long", "mix")
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", str(AUDIO_THREADS), "-filter_complex_threads", str(AUDIO_THREADS),
            *inputs, "-filter_complex", graph, "-map", "[mix]", "-c:a", MIX_FORMAT, "-ar", str(SAMPLE_RATE), "-ac", "2", "-map_metadata", "-1", "-map_chapters", "-1",
            "-fflags", "+bitexact", "-flags:a", "+bitexact", "-f", "wav", out_name]


def voice_level_argv(ffmpeg: str, plan: dict) -> list:
    """The voice alone (the picture's own cut, `voice_graph`) through loudnorm's first pass, its measurement printed as JSON on stderr, nothing written: what sets the duck's key
    gain (`duck_key_gain`). One audio-only pass, one thread."""
    g = voice_graph(plan, "[vv]") + ["[vv]loudnorm=I=-24:TP=-2:LRA=20:print_format=json[vl]"]
    return [ffmpeg, "-hide_banner", "-nostats", "-nostdin", "-threads", str(AUDIO_THREADS), "-filter_threads", str(AUDIO_THREADS), "-filter_complex_threads", str(AUDIO_THREADS),
            *RECORDING_IN, "-i", plan["src"], "-filter_complex", ";".join(g), "-map", "[vl]", "-f", "null", "-"]


def loudnorm_target(loud: dict) -> tuple:
    """(integrated LUFS, true-peak dB) the master aims at: the asked values, the true peak `aac_margin_db` lower (AAC can overshoot what the filter leaves) and
    never under loudnorm's own floor."""
    return float(loud["integrated_lufs"]), max(LOUDNORM_TP_MIN, float(loud["true_peak_db"]) - float(loud["aac_margin_db"]))


def measure_argv(ffmpeg: str, path: str, loud: dict) -> list:
    """Pass B: loudnorm's first pass over the mix, the measurement printed as JSON on stderr (`parse_loudnorm`), nothing written. The mix is read as what it is (WAV, a file
    this renderer just wrote)."""
    i, tp = loudnorm_target(loud)
    return [ffmpeg, "-hide_banner", "-nostats", "-nostdin", "-threads", str(AUDIO_THREADS), "-filter_threads", str(AUDIO_THREADS), "-f", "wav", "-protocol_whitelist", "file",
            "-i", path, "-vn", "-af", "loudnorm=I=%g:TP=%g:LRA=%g:print_format=json" % (i, tp, loud["lra"]), "-f", "null", "-"]


def parse_loudnorm(stderr: str) -> dict:
    """{input_i, input_tp, input_lra, input_thresh, target_offset (floats), silent (bool)} from loudnorm's JSON block in ffmpeg's stderr. A block or a value that is missing, or
    a value that is not a number, is `tool_failed`. A mix with no sound at all measures `-inf` and a gate at -70: it is `silent` (its values may be infinite), and nothing
    is scaled."""
    blocks = re.findall(r"\{[^{}]*\}", stderr, re.S)
    try:
        doc = json.loads(blocks[-1])
        out = {k: float(doc[k]) for k in LOUDNORM_KEYS}
    except (IndexError, ValueError, KeyError, TypeError):
        raise ToolError("tool_failed", "ffmpeg") from None
    if any(math.isnan(v) for v in out.values()):
        raise ToolError("tool_failed", "ffmpeg")
    out["silent"] = not (math.isfinite(out["input_i"]) and math.isfinite(out["input_tp"])) or out["input_thresh"] <= LOUDNORM_GATE
    return out


def measure_loudness(ffmpeg: str, path: str, loud: dict, timeout: float, cancel=None) -> dict:
    _, err = run(measure_argv(ffmpeg, path, loud), max(PASS_SECONDS_MIN, timeout), cancel=cancel)
    return parse_loudnorm(err)


def measure_voice(ffmpeg: str, plan: dict, timeout: float, cancel=None):
    """The voice's integrated loudness (LUFS) for `duck_key_gain`, or None when the voice has no sound."""
    _, err = run(voice_level_argv(ffmpeg, plan), max(PASS_SECONDS_MIN, timeout), cancel=cancel)
    m = parse_loudnorm(err)
    return None if m["silent"] else m["input_i"]


def relaxed_lra(loud: dict, measured) -> float:
    """loudnorm's LRA target, raised to the mix's own measured range when that is wider (at most 50, loudnorm's limit): the target only decides whether the master may be linear,
    and a wide range is not a reason for a dynamic one."""
    if not measured or measured.get("silent"):
        return float(loud["lra"])
    return float(min(50.0, max(float(loud["lra"]), math.ceil(measured["input_lra"]))))


def master_state(measured, loud: dict) -> str:
    """How loudnorm will treat `measured` with the asked loudness (`loudness_filters`): `silent` (no sound: nothing is scaled), `linear` (a constant gain: the true peak after
    the gain, `input_tp + (I - input_i)`, stays at or under the target) or `dynamic` (it would not, and loudnorm falls back to its dynamic mode)."""
    if measured["silent"]:
        return "silent"
    i, tp = loudnorm_target(loud)
    return "linear" if measured["input_tp"] + (i - measured["input_i"]) <= tp + LINEAR_EPS else "dynamic"


def limiter_settings(measured, loud: dict, applied_db: float = 0.0) -> dict:
    """{gain_db, limit_db} of the next pass A for a mix the linear master could not hold: the gain that brings it to the target loudness (added to what was already applied) and a
    sample-peak ceiling `LIMITER_MARGIN_DB` under the true-peak target (a true peak is above a sample peak by up to a few dB; the second measurement says whether it held)."""
    i, tp = loudnorm_target(loud)
    return {"gain_db": round(applied_db + (i - measured["input_i"]), 4), "limit_db": round(tp - LIMITER_MARGIN_DB, 4)}


def loudness_filters(loud: dict, measured, src: str, out: str) -> list:
    """The master (VQ-P5): loudnorm in linear mode with the values pass B measured (without them, a dry run's argv, loudnorm measures for itself), then back to 48 kHz
    stereo (loudnorm works at 192 kHz). A silent mix (`measured["silent"]`) is not scaled: only the rate and the layout. The LRA target is the asked one or the mix's own range
    (`relaxed_lra`), so that only the true peak can make loudnorm leave linear mode."""
    tail = "aresample=%d,aformat=sample_rates=%d:channel_layouts=stereo" % (SAMPLE_RATE, SAMPLE_RATE)
    if measured and measured.get("silent"):
        return ["%s%s%s" % (src, tail, out)]
    i, tp = loudnorm_target(loud)
    text = "loudnorm=linear=true:I=%g:TP=%g:LRA=%g" % (i, tp, relaxed_lra(loud, measured))
    if measured:
        text += ":measured_I=%.2f:measured_TP=%.2f:measured_LRA=%.2f:measured_thresh=%.2f:offset=%.2f" % (
            measured["input_i"], measured["input_tp"], max(0.01, measured["input_lra"]), measured["input_thresh"], measured["target_offset"])      # loudnorm treats a range of exactly 0 as "not measured"
    return ["%s%s,%s%s" % (src, text, tail, out)]


def sound_passes(ffmpeg: str, plan: dict, work: str, timeout, cancel=None) -> dict:
    """The sound's passes in the working folder (VQ-P5), the plan's `audio` updated as it goes: the voice's level (when a bed is ducked), pass A, pass B; and, when the first
    measurement says the master would not be linear (`master_state`), up to `LIMITER_ROUNDS` more of pass A with a constant gain and a peak limiter (`limiter_settings`), each
    measured again. `timeout()` is the seconds left of the render. Returns {measured (the measurement the master uses), first (the first one), mode: `linear`, `limited`,
    `dynamic` (limited, and still not linear: loudnorm will fall back) or `silent`, limiter: {gain_db, limit_db} or None, seconds: {mix, loudness}}."""
    a = plan["audio"]
    loud = a["loudness"]
    path = os.path.join(work, a["mix_file"])
    took = {"mix": 0.0, "loudness": 0.0}

    def timed(key, fn):
        t0 = time.time()
        out = fn()
        took[key] += time.time() - t0
        return out

    a["master"] = None
    if a.get("bed") and a["bed"]["duck"]["depth_db"] > 0:
        a["voice_lufs"] = timed("loudness", lambda: measure_voice(ffmpeg, plan, timeout(), cancel))
    timed("mix", lambda: run(mix_argv(ffmpeg, plan, path), max(PASS_SECONDS_MIN, timeout()), cwd=work, cancel=cancel))
    measured = first = timed("loudness", lambda: measure_loudness(ffmpeg, path, loud, timeout(), cancel))
    mode, limiter = master_state(measured, loud), None
    rounds = 0
    while mode == "dynamic" and rounds < LIMITER_ROUNDS:
        rounds += 1
        limiter = limiter_settings(measured, loud, limiter["gain_db"] if limiter else 0.0)
        a["master"] = limiter
        timed("mix", lambda: run(mix_argv(ffmpeg, plan, path), max(PASS_SECONDS_MIN, timeout()), cwd=work, cancel=cancel))
        measured = timed("loudness", lambda: measure_loudness(ffmpeg, path, loud, timeout(), cancel))
        mode = master_state(measured, loud)
        if mode == "linear":
            mode = "limited"
    a["measured"] = measured
    return {"measured": measured, "first": first, "mode": mode if mode != "dynamic" or not limiter else "dynamic", "limiter": limiter,
            "seconds": {k: round(v, 2) for k, v in took.items()}}


def compose_argv(ffmpeg: str, plan: dict) -> list:
    """The whole render as one ffmpeg command, built as a list. `plan` holds:

      src, has_audio, fps, size [w, h], src_matrix ("bt709" or "auto"), kept [[from_frame, to_frame], ...] on the
      source frame grid at `fps`, layers (a subset of ["beat", "caption"]), frames_dir (relative to the working folder),
      pips [{asset, kind, start_frame, end_frame, x, y, w, h, radius}], splits [{start_frame, end_frame, crop {x, y, w, h}, at {x, y}}] (optional),
      out_frames, max_bytes, out_name (relative), and, only when a clip
      cutaway is drawn, clips [{asset, start_frame, end_frame, mode, ...}] (`clip_filters`). A plan with sound (`has_audio`) also holds
      `audio` {mix_file, loudness, measured}: the sound is not cut from the recording here but read from the WAV that pass A wrote (`mix_argv`), and
      mastered by loudnorm in linear mode with what pass B measured (`measure_loudness`; None in a dry run).

    The picture, from the bottom: the cut recording (the speaker, full frame, as without a pip); for each pip layout the asset (an image,
    or a clip when `kind` is "clip") scaled to its card box and masked to a rounded rectangle, over the speaker on the beat's frames; for each split
    layout a crop of that picture, laid into the speaker's half on the beat's frames (under the pips); the
    clip cutaways (a normalised clip filling the frame, or in the glass layout, on the entry's frames); the beat frames; the captions. Everything is composed in RGB (gbrp), the recording read as bt709 limited
    range and written back as bt709, tagged with setparams. No path is inside the filter graph, except the code-built name of a look's cube in the work folder
    (VQ-P10a: `lut_<id>.cube`; a plan with `lut_grades` rows also holds `lut_masked`, the looks whose vignette mask `lut_<id>_<w>x<h>.png` is read as an input).
    """
    draft = plan.get("draft")      # the draft profile (VQ-P11): the whole graph is laid out at the draft's size; None for a render
    if draft:
        # Every pixel value of the geometry below is the render's through `draft_px` (`draft_geometry`), the recording is framed by `framing_filter` at the draft's size (the same
        # centred crop, in one scale), and the overlay frames, drawn at half scale, go in as they are.
        plan = draft_geometry(plan)
    fps, (w, h) = plan["fps"], plan["size"]
    has_audio = plan["has_audio"]
    inputs = ["-threads", str(THREADS), *RECORDING_IN, "-i", plan["src"]]    # the decoder's threads: speed only, a decoder is exact whatever the count
    idx, nxt = {}, 1
    for layer, prefix in (("beat", "beat"), ("caption", "cap")):
        if layer in plan["layers"]:
            inputs += ["-f", "image2", "-c:v", "png", "-protocol_whitelist", "file", "-framerate", str(fps),
                       "-i", "%s/%s_%%06d.png" % (plan["frames_dir"], prefix)]
            idx[layer] = nxt
            nxt += 1
    pips = plan["pips"]
    pip_in = []
    mask_in = []
    for p in pips:
        if p["kind"] == "clip":      # a clip is read as its own container says, from a file only
            inputs += ["-protocol_whitelist", "file", "-i", p["asset"]]
        else:
            inputs += asset_input(p["kind"], p["asset"])
        pip_in.append(nxt)
        nxt += 1
        r, lo, hi = p["radius"], p["start_frame"], p["end_frame"] - 1
        # the card's corners: a rounded rectangle the size of the box, one pixel of soft edge, as a gray mask; it is nothing outside the beat's
        # frames (`N` is the frame's number from 0, on this source's own regular clock), so the mask runs the whole length of the output
        inputs += ["-f", "lavfi", "-i", ("color=c=black:s=%dx%d:r=%s,geq=lum='if(between(N,%d,%d),clip((%d-hypot(max(abs(X+0.5-W/2)-(W/2-%d),0),max(abs(Y+0.5-H/2)-(H/2-%d),0)))*255,0,255),0)'"
                                          ":cb=128:cr=128,format=gray") % (p["w"], p["h"], fps, lo, hi, r, r, r)]
        mask_in.append(nxt)
        nxt += 1
    splits = plan.get("splits") or []
    split_mask = []
    for s in splits:
        c, lo, hi = s["crop"], s["start_frame"], s["end_frame"] - 1
        # the speaker's half: a gray mask the size of the crop, full on the beat's frames and nothing outside them, the whole length of the
        # output (the pip's way: no `enable` expression to sit a frame off)
        inputs += ["-f", "lavfi", "-i", ("color=c=black:s=%dx%d:r=%s,geq=lum='if(between(N,%d,%d),255,0)':cb=128:cr=128,format=gray")
                   % (c["w"], c["h"], fps, lo, hi)]
        split_mask.append(nxt)
        nxt += 1
    clips = plan.get("clips") or []
    clip_in = []
    for c in clips:      # a clip cutaway (V9b-5a): a normalised MP4, read with its container's demuxer and decoder forced, from a file only
        inputs += clip_input("mov", "h264") + ["-i", c["asset"]]
        clip_in.append(nxt)
        nxt += 1
    uses = {}      # the looks (VQ-P10a): one input for each look whose vignette mask is drawn, and how many graded segments take it
    if plan.get("lut_grades"):
        masked = set(plan.get("lut_masked") or ())
        for per_range in look_segments(plan):
            for _x, _y, look in per_range:
                if look in masked:
                    uses[look] = uses.get(look, 0) + 1
    lut_mask_in = {}
    for look in sorted(uses):      # after the clips and before the sound: a plan without looks has none of these, so every input index of today stays
        inputs += asset_input("png", _lut_grade.mask_name(look, w, h))
        lut_mask_in[look] = nxt
        nxt += 1
    sound = plan["audio"] if has_audio else None
    if sound:      # the mix pass A wrote (a WAV, read as one, from a file only)
        inputs += ["-f", "wav", "-protocol_whitelist", "file", "-i", sound["mix_file"]]
        mix_in = nxt
        nxt += 1

    taps = {look: iter(range(uses[look])) for look in uses}
    index = {look: j for j, look in enumerate(sorted(uses))}
    mask_tap = (lambda look: "lt%d_%d" % (index[look], next(taps[look])) if look in taps else None) if uses else None
    g = base_graph(plan, audio=not has_audio, mask_tap=mask_tap)
    for look in sorted(uses):      # each mask is one picture read once and split into the uses of its look
        n_uses = uses[look]
        g.append("[%d:v]format=gbrp%s" % (lut_mask_in[look], ",split=%d%s" % (n_uses, "".join("[lt%d_%d]" % (index[look], u) for u in range(n_uses))) if n_uses > 1 else "[lt%d_0]" % index[look]))
    if sound:
        g += loudness_filters(sound["loudness"], sound.get("measured"), "[%d:a]" % mix_in, "[aout]")
    # The concat's output keeps the microsecond time base, and a retime that divides by it (`setpts=N/(fps*TB)`) truncates: a layer retimed
    # on its own then lands a frame off at an edge whose number is not divisible by three at 30 fps. The picture is retimed once, here,
    # on the frame grid (`settb`, then the frame number), before it splits into the plain path and the crop path, and every layer is
    # retimed the same way, so every edge is on its frame (R3-11).
    g.append("[cv]settb=1/%s,setpts=N[cvt]" % fps)

    transitions = plan.get("transitions") or []
    blurs = plan.get("blurs") or []
    if not idx and not pips and not clips and not splits and not transitions and not blurs:
        g.append("[cvt]%s[vout]" % TAGS)
    else:
        g.append("[cvt]scale=in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=gbrp[base]" % SWS)
        cur = "base"
        if blurs:      # the speaker's shot under a beat whose backdrop is `blur` (P4b): at [base], so everything drawn after it is sharp over it
            more, cur = blur_stage(cur, blurs, fps, plan["out_frames"])
            g += more
        for i, s in enumerate(splits):
            # A split: the picture is split in two branches, a crop of one (the speaker, centred on the face by `_layout.split_geometry`) is
            # masked to the beat's frames and laid over the other at the speaker half's origin; the page draws the picture's half on top.
            c, total = s["crop"], plan["out_frames"]
            g.append("[%s]split=2[sb%d][sk%d]" % (cur, i, i))
            g.append("[sk%d]crop=%d:%d:%d:%d,settb=1/%s,setpts=N[sc%d]" % (i, c["w"], c["h"], c["x"], c["y"], fps, i))
            g.append("[%d:v]format=gray,trim=end_frame=%d,settb=1/%s,setpts=N[sm%d]" % (split_mask[i], total, fps, i))
            g.append("[sc%d][sm%d]alphamerge[sp%d]" % (i, i, i))
            g.append("[sb%d][sp%d]overlay=%d:%d:format=gbrp[os%d]" % (i, i, s["at"]["x"], s["at"]["y"], i))
            cur = "os%d" % i
        for i, p in enumerate(pips):
            # The card is a stream the whole length of the output, like the beat and caption frames, and the overlay pairs it with the base by
            # timestamp exactly as it pairs them: transparent (the mask is 0) before and after the beat, the card on frames start_frame..end_frame-1.
            # An `enable` expression on `n` or a float `t` is evaluated by the overlay's own bookkeeping, which can sit a frame off; a sparse stream
            # that exists only during the beat is dropped a frame early when the base's timestamps jitter. This one has no edge to be off by.
            total, first = plan["out_frames"], p["start_frame"]
            if p["kind"] == "clip":      # a clip plays from the beat's first frame (its first frame is held before, its last after)
                g.append("[%d:v]fps=%s,tpad=start=%d:start_mode=clone:stop=-1:stop_mode=clone,trim=end_frame=%d,setpts=N/(%s*TB),scale=%d:%d:flags=%s,format=gbrp[ca%d]"
                         % (pip_in[i], fps, first, total, fps, p["w"], p["h"], SWS, i))
            else:
                g.append("[%d:v]scale=%d:%d:flags=%s,format=gbrp,loop=loop=-1:size=1:start=0,fps=%s,trim=end_frame=%d,setpts=N/(%s*TB)[ca%d]"
                         % (pip_in[i], p["w"], p["h"], SWS, fps, total, fps, i))
            g.append("[%d:v]format=gray,trim=end_frame=%d,setpts=N/(%s*TB)[cm%d]" % (mask_in[i], total, fps, i))
            g.append("[ca%d][cm%d]alphamerge[card%d]" % (i, i, i))
            g.append("[%s][card%d]overlay=%d:%d:format=gbrp[ob%d]" % (cur, i, p["x"], p["y"], i))
            cur = "ob%d" % i
        for i, c in enumerate(clips):      # the clip cutaway is under the beat layer (its label chip) and over the speaker and any card
            more, label = clip_filters(c, clip_in[i], i, fps, plan["out_frames"], bool(draft))
            g += more
            g.append("[%s][%s]overlay=0:0:format=gbrp[oc%d]" % (cur, label, i))
            cur = "oc%d" % i
        for layer in ("beat", "caption"):
            if layer == "caption" and transitions:      # the transitions are drawn on everything under the captions, which stay sharp over them
                more, cur = transition_stage(cur, transitions, fps, plan["out_frames"], plan["size"], bool(draft))
                g += more
            if layer in idx:
                g.append("[%d:v]format=gbrap[l_%s]" % (idx[layer], layer))      # a draft's page was captured at the draft's size: it goes in as it is
                g.append("[%s][l_%s]overlay=0:0:format=gbrp[c_%s]" % (cur, layer, layer))
                cur = "c_%s" % layer
        g.append("[%s]scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=%s,format=yuv420p,%s[vout]" % (cur, SWS, TAGS))

    graph = ";".join(g)
    if len(graph.encode()) > GRAPH_MAX_BYTES:      # validity: refused here, before any frame is drawn, and not by the operating system
        raise Refusal("graph_too_long", "compose")
    argv = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", str(THREADS), "-filter_complex_threads", str(THREADS),
            *inputs, "-filter_complex", graph, "-map", "[vout]"]
    if has_audio:
        argv += ["-map", "[aout]"]
    argv += output_options(plan)
    return argv + [plan["out_name"]]


def output_options(plan: dict, threads: int = X264_THREADS, *, shortest: bool = True, x264_params: str = X264_PARAMS) -> list:
    """The output side of the final H.264 encode (the engine's compose): AAC when the plan has audio, then x264 on four slice threads (X264_THREADS, X264_PARAMS: sliced threads, not frame threads), every
    scale bit-exact (`-sws_flags`), the bitexact flags, no metadata and chapters, the rate, the frame count and the byte cap.
    x264's output depends on its thread count and the automatic count follows the cores the machine shows, so the same render would
    otherwise differ in bytes from one CPU limit or machine to another. What this function does NOT pin is the input side: the
    decoder's threads, the filter graph's (`-filter_threads`, `-filter_complex_threads`, and with them swscale's slices) belong to
    the command that calls it (compose_argv pins them). `shortest` writes `-shortest` (compose's way of ending
    the streams). `plan` holds fps, out_frames, max_bytes and,
    optionally, has_audio (true by default). The output name is not included."""
    argv = []
    draft = plan.get("draft")
    if plan.get("has_audio", True):
        argv += ["-c:a", "aac", "-b:a", "%dk" % draft["audio_kbps"] if draft else "160k", "-ar", "48000"]
    argv += ["-sws_flags", SWS, "-c:v", "libx264", "-threads", str(threads)]
    if x264_params:
        argv += ["-x264-params", x264_params]
    argv += ["-preset", draft["preset"] if draft else "medium", "-crf", str(draft["crf"]) if draft else "18", "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
             "-r", str(plan["fps"]), "-fps_mode", "cfr", "-frames:v", str(plan["out_frames"])]
    if shortest:
        argv += ["-shortest"]
    argv += ["-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact",
             "-fs", str(plan["max_bytes"]), "-movflags", "+faststart"]
    return argv


def preview_rate(duration: float, spec: dict, has_audio: bool):
    """The video rate (kbit/s) of a preview of a render `duration` seconds long, so that the whole file fits spec["max_bytes"] with
    spec["margin"] of room: the audio's share (spec["audio_kbps"], none without audio) is taken first and one second is added for the
    container and the rounding. At most spec["max_video_kbps"]; None when it would be under spec["min_video_kbps"] (too long to fit)."""
    seconds = float(duration) + 1.0
    audio = spec["audio_kbps"] * 1000 if has_audio else 0
    rate = int((spec["max_bytes"] * 8 * spec["margin"] - audio * seconds) / seconds / 1000)
    if rate < spec["min_video_kbps"]:
        return None
    return min(rate, spec["max_video_kbps"])


def preview_argv(ffmpeg: str, src: str, out: str, spec: dict, *, video_kbps: int, has_audio: bool) -> list:
    """The preview of a finished render: scaled to spec["width"] x spec["height"] with the bit-exact scaler, x264 at CRF spec["crf"] capped
    by `video_kbps` (maxrate and a one-second buffer), AAC at spec["audio_kbps"] when the render has audio, the bt709 tags, no metadata, the
    index first (faststart). Pinned as the final encode is (compose_argv): the decoder, the filter graph and x264 on one thread each, so the
    bytes do not follow the machine. The render is read under the same input rules as a recording (RECORDING_IN)."""
    one = ENCODE_INPUT_THREADS
    rate = "%dk" % video_kbps
    vf = "scale=%d:%d:flags=%s,format=yuv420p,%s" % (spec["width"], spec["height"], SWS, TAGS)
    argv = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", str(one), "-filter_complex_threads", str(one),
            "-threads", str(one), *RECORDING_IN, "-i", src, "-map", "0:v:0"]
    if has_audio:
        argv += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "%dk" % spec["audio_kbps"], "-ar", "48000"]
    else:
        argv += ["-an"]
    argv += ["-sn", "-dn", "-vf", vf, "-sws_flags", SWS, "-c:v", "libx264", "-threads", str(ENCODE_THREADS),
             "-x264-params", PREVIEW_X264_PARAMS,
             "-preset", spec["preset"], "-crf", str(spec["crf"]), "-maxrate", rate, "-bufsize", rate, "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
             "-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact",
             "-movflags", "+faststart", out]
    return argv


def cover_argv(ffmpeg: str, src: str, offset_seconds: float, out_name: str) -> list:
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", "%.3f" % offset_seconds, *RECORDING_IN,
            "-i", src, "-frames:v", "1", "-f", "image2", "-c:v", "png", out_name]


def still_argv(ffmpeg: str, src: str, at_seconds: float, size: tuple, src_matrix: str, out_name: str, cube=None, mask=None) -> list:
    """One frame of a recording at `at_seconds`, framed as the render frames it (framing_filter, then the plain scale of an unzoomed
    range down to the output size) and converted to RGB the way the render converts for its overlays, written as a PNG with no
    metadata. The same input rules as every read of a recording (RECORDING_IN). With `cube` (the name of a look's cube in the working folder, VQ-P10a) the frame goes through the
    look as the render draws it: the chain ends `...,format=gbrp,<lut3d>,format=rgb24`; with `mask` too (the name of the look's vignette PNG at the frame's size) the mask is
    read through its forced demuxer and multiplied after the cube (`-filter_complex`). Without either, the argv is the one it always was."""
    w, h = size
    graph = "%s,format=yuv420p,scale=%d:%d:flags=%s,scale=in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=rgb24" % (
        framing_filter(w, h, src_matrix), w, h, SWS, SWS)
    tail = ["-frames:v", "1", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-f", "image2", "-c:v", "png", out_name]
    if cube is None:
        return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", "%.3f" % at_seconds, *RECORDING_IN, "-i", src,
                "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", graph, *tail]
    graph = "%s,format=gbrp,%s" % (graph[:-len(",format=rgb24")], lut_file_filter(cube))
    head = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", "%.3f" % at_seconds, *RECORDING_IN, "-i", src]
    if mask is None:
        return head + ["-map", "0:v:0", "-an", "-sn", "-dn", "-vf", graph + ",format=rgb24", *tail]
    return head + [*asset_input("png", mask), "-an", "-sn", "-dn", "-filter_complex", "[0:v:0]%s[g];[1:v]format=gbrp[m];[g][m]blend=all_mode=multiply,format=rgb24[o]" % graph,
                   "-map", "[o]", *tail]
