"""What a finished render, a cover or a still is made into, and how it is stored: the platform file's read, one frame of a render
(cover), one frame of a recording framed as the render frames it (still), the PNG header's size, and the write that never rewrites.
No browser, no frames: the engine imports this file, and `_inner.py` runs `cover`, `still` and `verify` on it alone. Standard library only.
"""
from __future__ import annotations

import os
import re
import shutil
import struct
import tempfile

import _advice
import _edl
import _media
from _text import Refusal
from _vocab import read_json


# ---------------------------------------------------------------- the two kinds of finished video, kept apart by name (VQ-P11, principle 11)

KIND_FILES = {"render": re.compile(r"render-([0-9a-f]{12})\.mp4"), "draft": re.compile(r"draft-([0-9a-f]{12})\.mp4")}


def video_name(kind: str, digest: str) -> str:
    """The stored name of a finished video of `kind` ("render" or "draft"): `<kind>-<first 12 hex of its sha256>.mp4`. A draft never has a render's name and a render never has a draft's:
    the deliver step accepts a `render-` name only, so a draft cannot stand in for the render a person approved."""
    if kind not in KIND_FILES or not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
        raise Refusal("container_result_invalid", kind[:20] if isinstance(kind, str) else "kind")
    return "%s-%s.mp4" % (kind, digest[:12])


def check_video_name(path, kind: str) -> str:
    """`path`'s file name must be a stored video of exactly `kind`, or the copy-out of that kind refuses it (`container_result_invalid`, field `kind`): a `draft-` name never comes out
    of `render` and a `render-` name never comes out of `draft`. Returns the name."""
    name = os.path.basename(str(path))
    if kind not in KIND_FILES or not KIND_FILES[kind].fullmatch(name):
        raise Refusal("container_result_invalid", "kind")
    return name


def refuse_draft_input(path, field: str) -> None:
    """A render does not read a draft: an edit list or a recording that is itself a `draft-<sha12>.mp4` file is refused (`draft_not_input`), by the name it is given and by the name of
    the file it resolves to (`realpath`: a symlink named otherwise is still caught). A copy of a draft's bytes under another name is not caught by name, and is not looked for: that
    is a belt, not the guard. The guard is the file kinds' names in each verb's copy-out and the deliver step's hash check, which no draft can pass for a render's."""
    for name in (os.path.basename(str(path)), os.path.basename(os.path.realpath(str(path)))):
        if KIND_FILES["draft"].fullmatch(name):
            raise Refusal("draft_not_input", field)


def read_platform(path) -> dict:
    """The platform file: a JSON object, or a Refusal (`null`, a list or a number would silently skip the platform's checks)."""
    platform = read_json(path)
    if not isinstance(platform, dict):
        raise Refusal("bad_platform", "platform")
    return platform


def write_once(src: str, final: str, digest: str) -> bool:
    """Copy `src` to `final` with O_EXCL and mode 0400; never rewrite. An existing file with the same bytes is a replay
    (True); an existing file with other bytes is refused. The copy is re-hashed."""
    try:
        fd = os.open(final, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
    except FileExistsError:
        if _media.sha256_file(final) != digest:
            raise Refusal("name_collision", "output") from None
        return True
    try:
        with os.fdopen(fd, "wb") as out, open(src, "rb") as fh:
            shutil.copyfileobj(fh, out, 1 << 20)
    except BaseException:
        os.unlink(final)
        raise
    if _media.sha256_file(final) != digest:
        os.unlink(final)
        raise Refusal("copy_failed", "output")
    return False


def make_cover(ffmpeg: str, video: str, out: str, offset_ms: int, duration: float) -> dict:
    """One PNG frame of the render at `offset_ms` (0600, written through a temporary name)."""
    if not isinstance(offset_ms, int) or offset_ms < 0 or offset_ms / 1000.0 >= duration:
        raise Refusal("bad_cover_offset", "offset")
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, mode=0o700, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".cover-", dir=folder)
    try:
        _media.run(_media.cover_argv(ffmpeg, os.path.abspath(video), offset_ms / 1000.0, "cover.png"), 120, cwd=work)
        part = os.path.join(work, "cover.png")
        if not os.path.isfile(part) or os.path.getsize(part) == 0:
            raise Refusal("cover_failed", "cover")
        os.chmod(part, 0o600)
        os.replace(part, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"path": os.path.abspath(out), "offset_ms": offset_ms, "sha256": _media.sha256_file(out)}


def png_size(path: str):
    """(width, height) of a PNG file from its header bytes, or None when the file is not a PNG."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def make_still(ffmpeg: str, recording: str, out: str, at_ms: int, facts: dict, size: tuple, look=None, cfg=None) -> dict:
    """One PNG frame of the recording at `at_ms`, framed as the render frames it into `size` (0600, written through a temporary name).
    `facts` are the recording's probe facts: the offset must lie inside the recording and the colour matrix is read from them the way
    `base` reads it for the edit list. With `look` (the id of a look of `cfg`, the presets' `lut_grades`, VQ-P10a) the frame goes through the look as the render draws it, the
    vignette mask included at the frame's size; the answer then holds `look` and `lut_files` ({name: sha256} of what was written for it into the temporary folder)."""
    if not isinstance(at_ms, int) or isinstance(at_ms, bool) or at_ms < 0 or at_ms / 1000.0 >= facts["duration"]:
        raise Refusal("bad_still_offset", "at-ms")
    matrix = "auto" if facts.get("color_space") not in (None, "unknown", "bt709") else "bt709"
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, mode=0o700, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".still-", dir=folder)
    try:
        files, cube, mask = None, None, None
        if look is not None:
            import _lut_grade
            vignette = cfg["looks"][look].get("vignette")
            files = _lut_grade.write_files(work, cfg, [look], tuple(size), [look] if vignette else [])
            cube = _lut_grade.cube_name(look)
            mask = _lut_grade.mask_name(look, size[0], size[1]) if vignette else None
        _media.run(_media.still_argv(ffmpeg, os.path.abspath(recording), at_ms / 1000.0, size, matrix, "still.png", cube=cube, mask=mask), 120, cwd=work)
        part = os.path.join(work, "still.png")
        if not os.path.isfile(part) or os.path.getsize(part) == 0 or png_size(part) != tuple(size):
            raise Refusal("still_failed", "still")
        os.chmod(part, 0o600)
        os.replace(part, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    result = {"at_ms": at_ms, "sha256": _media.sha256_file(out), "width": size[0], "height": size[1], "bytes": os.path.getsize(out)}
    if look is not None:
        result.update(look=look, lut_files=files)
    return result


GRADED_STILL_MAX_BYTES = 8 * 1024 * 1024      # the largest graded still the host keeps: the `still` verb's own cap (`_host.STILL_MAX_BYTES`, a test keeps the two equal)
GRADE_EXTRACT_SECONDS = 30      # the inner passes of one `grade-picture` call add up to under the host job's 120 s (30 + 20 + 30, with the container's start): the job's limit is the binding one
GRADE_FIT_SECONDS = 20


def fit_size(w: int, h: int) -> tuple:
    """The size a picture is graded at: its own when its long side is within the render's frame (the long side of 1080x1920), else scaled down to that long side with its proportion
    (rounded, never under 1 pixel). The render grades after it fits a cutaway to the frame, so a larger picture is graded at the frame's size, which also bounds the still."""
    long_side = max(_media.GLASS_FRAME)
    if max(w, h) <= long_side:
        return w, h
    f = long_side / float(max(w, h))
    return max(1, int(round(w * f))), max(1, int(round(h * f)))


def make_graded_picture(ffmpeg: str, src: str, out: str, look: str, cfg: dict, limits: dict) -> dict:
    """One approved picture of the media set (`src`: a normalised `asset-<sha12>.png`, or the MP4 clip of `asset-<sha12>.mp4`, whose first frame is taken) graded by `look`
    (a look of `cfg`, the presets' `lut_grades`), written to `out` (0600, through a temporary name). The pass is the render's own for a followed cutaway
    (`_render.grade_pictures`): `_media.picture_grade_argv` through the look's cube, no vignette (the cube alone, as a cutaway gets), the orientation already upright (an asset carries
    none). The output is checked by this code as `grade_pictures` checks its own: not empty, within `picture.bytes_max`, a PNG that is not animated and the size of the input.
    Returns {"look", "width", "height", "bytes", "sha256"}; a failure is `lut_picture_failed` (or `lut_picture_too_large`), `bad_asset` or `asset_dimensions`."""
    import _assets
    import _lut_grade
    head = _assets.head_bytes(src)
    clip = _media.clip_container(head) == "mov"
    if not clip and head[:8] != b"\x89PNG\r\n\x1a\n":
        raise Refusal("bad_asset", "input")      # a picture of the set is a PNG, a clip an MP4
    data = _assets.read_regular(src, limits["asset_max_bytes"], "input_unreadable", "input")
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, mode=0o700, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".grade-", dir=folder)
    try:
        os.mkdir(os.path.join(work, "lut_src"), 0o700)
        pic = os.path.join(work, "lut_src", "pic.png")
        try:
            if clip:      # the first frame, through the matrix a normalised clip carries, as an RGB PNG: the same chain follows
                vf = "scale=in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=gbrp" % _media.SWS      # planar RGB, as the render's clip cutaway converts before the cube (`_media.clip_filters`); the PNG encoder converts it losslessly
                _media.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", *_media.clip_input("mov", "h264"), "-i", os.path.abspath(src),
                            "-map", "0:v:0", "-an", "-sn", "-dn", "-frames:v", "1", "-vf", vf, "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact",
                            "-f", "image2", "-c:v", "png", "lut_src/pic.png"], GRADE_EXTRACT_SECONDS, cwd=work)
                data = _assets.read_regular(pic, limits["asset_max_bytes"], "lut_picture_failed", "input")
            else:
                fd = os.open(pic, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
        except Refusal:
            raise Refusal("lut_picture_failed", "input") from None
        facts = _assets.image_facts(data)
        if facts is None or facts[0] != "png":
            raise Refusal("bad_asset", "input")      # an animated PNG, or bytes that are no PNG
        _, w, h = facts
        if not (1 <= w <= limits["asset_max_side"] and 1 <= h <= limits["asset_max_side"]) or w * h > limits["asset_max_pixels"]:
            raise Refusal("asset_dimensions", "input")
        fit = fit_size(w, h)
        if fit != (w, h):      # larger than the render's frame: scaled by the render's own scaler first, then graded
            small = os.path.join(work, "lut_src", "fit.png")
            try:
                _media.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", *_media.asset_input("png", "lut_src/pic.png"), "-map", "0:v:0",
                            "-vf", "scale=%d:%d:flags=%s" % (fit[0], fit[1], _media.SWS), "-frames:v", "1", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact",
                            "-f", "image2", "-c:v", "png", "lut_src/fit.png"], GRADE_FIT_SECONDS, cwd=work)
            except Refusal:
                raise Refusal("lut_picture_failed", "input") from None
            os.replace(small, pic)
            data = _assets.read_regular(pic, limits["asset_max_bytes"], "lut_picture_failed", "input")
            if _assets.image_facts(data) != ("png",) + fit:
                raise Refusal("lut_picture_failed", "input")
            w, h = fit
        _lut_grade.write_files(work, cfg, [look], (w, h), [])
        argv = _media.picture_grade_argv(ffmpeg, "lut_src/pic.png", "png", _lut_grade.cube_name(look), "graded.png", alpha=_assets.png_has_alpha(data), orientation=1)
        try:
            _media.run(argv, min(cfg["picture"]["seconds_max"], 30), cwd=work)
        except Refusal:
            raise Refusal("lut_picture_failed", "picture") from None
        graded = os.path.join(work, "graded.png")
        try:
            size = os.stat(graded).st_size
        except OSError:
            raise Refusal("lut_picture_failed", "picture") from None
        if size == 0:
            raise Refusal("lut_picture_failed", "picture")
        cap = min(cfg["picture"]["bytes_max"], GRADED_STILL_MAX_BYTES)
        if size > cap:
            raise Refusal("lut_picture_too_large", "picture")
        made = _assets.read_regular(graded, cap, "lut_picture_failed", "picture")
        if _assets.image_facts(made) != ("png", w, h):
            raise Refusal("lut_picture_failed", "picture")
        os.chmod(graded, 0o600)
        os.replace(graded, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"look": look, "width": w, "height": h, "bytes": len(made), "sha256": _media.sha256_file(out)}


def time_limit_for(data: dict, out_seconds: float, requested=None) -> int:
    lim = data["limits"]
    chosen = lim["render_seconds_base"] + lim["render_seconds_per_output_second"] * out_seconds if requested is None else requested
    return int(min(lim["render_seconds_max"], max(10, chosen)))


def check_documents(data, edl, beats, platform, vocab, allow) -> dict:
    """Check the edit list and the beats. Returns {mentions}, and `advice` when a choice goes past a default; raises the first Refusal. `platform` None is for the callers that have no
    platform on purpose (`check` without a file, the storyboard); `render` and `verify` read theirs with `read_platform`."""
    first = _edl.check_edl(edl, data, vocab, allow, platform)
    second = _edl.check_beats(beats, edl, vocab)
    frame = (platform or {}).get("video") or {}
    for key, ok in (("fps_min", lambda v: edl["fps"] >= v), ("fps_max", lambda v: edl["fps"] <= v)):
        if frame.get(key) is not None and not ok(frame[key]):
            raise Refusal("fps_outside_platform", "edl.fps")
    out = {"mentions": sorted(set(first["mentions"]) | set(second["mentions"]))}
    if first.get("advice") or second.get("advice"):
        out["advice"] = _advice.merge(first.get("advice"), second.get("advice"))
    return out


def check_recording(ffprobe, src: str, edl: dict, limits: dict) -> dict:
    """The recording is the one the edit list was made from: not longer than the input limit, the same duration (within 0.05 s), the
    same sha256 and the same audio. Returns the probe it made; raises the first Refusal."""
    facts = _media.probe(ffprobe, src)
    if facts["duration"] > limits["input_seconds_max"]:
        raise Refusal("input_too_long", "input")
    if abs(facts["duration"] - edl["source"]["duration"]) > 0.05:
        raise Refusal("recording_changed", "input")
    if _media.sha256_file(src) != edl["source"]["sha256"]:
        raise Refusal("recording_changed", "input")
    if bool(facts["has_audio"]) != edl["source"]["has_audio"]:
        raise Refusal("recording_changed", "input")
    return facts
