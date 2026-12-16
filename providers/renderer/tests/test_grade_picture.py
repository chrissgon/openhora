"""The `grade-picture` verb (VQ-P10b): one approved picture of a media set, or the first frame of an approved clip, graded by a look as the render's picture pass grades a followed cutaway.
The container's verb runs on the host here (ffmpeg only); the host side runs against the fake docker. Every picture is a synthetic test pattern."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

import renderer_kit as K
import docker_kit as DK
import _docker as D
import _host
import _lut_grade
import _output

needs_media = pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def world(tmp_path):
    (tmp_path / "home").mkdir()
    return DK.World(tmp_path)


def picture(path: Path, size="96x160") -> None:
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=%s:rate=1:duration=1" % size, "-frames:v", "1", str(path)], check=True, timeout=60)


def clip(path: Path, size="96x160") -> None:
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=%s:rate=30:duration=1" % size, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", str(path)], check=True, timeout=60)


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).is_file() else "00" * 32


def raw(path: Path) -> bytes:
    return subprocess.run([K.FFMPEG, "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True, timeout=60).stdout


def mean_diff(a: bytes, b: bytes) -> float:
    assert len(a) == len(b)
    return sum(abs(x - y) for x, y in zip(a[::7], b[::7])) / len(a[::7])


def png_header(w=96, h=160) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return PNG_MAGIC + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr) & 0xFFFFFFFF)


# ---------------------------------------------------------------- the container's verb

@needs_media
def test_a_picture_is_graded_by_the_look_and_the_closed_answer_names_it(tmp_path):
    src, out = tmp_path / "asset.png", tmp_path / "graded.png"
    picture(src)
    rc, result, err = K.run_verb("grade-picture", "--in", src, "--look", "cool-teal", "--out", out)
    assert rc == 0, err
    data = out.read_bytes()
    assert data[:8] == PNG_MAGIC and stat.S_IMODE(out.stat().st_mode) == 0o600
    assert set(result) == {"ok", "look", "width", "height", "bytes", "sha256"} and result["look"] == "cool-teal"
    assert (result["width"], result["height"], result["bytes"]) == (96, 160, len(data)) and result["sha256"] == hashlib.sha256(data).hexdigest()
    assert mean_diff(raw(src), raw(out)) > 1.5                                                   # the look changed the colours
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".grade-")]                 # the work folder is gone
    again = tmp_path / "again.png"
    assert K.run_verb("grade-picture", "--in", src, "--look", "cool-teal", "--out", again)[1]["sha256"] == result["sha256"]      # the same bytes every time
    other = tmp_path / "other.png"
    assert K.run_verb("grade-picture", "--in", src, "--look", "warm-daylight", "--out", other)[1]["sha256"] != result["sha256"]


@needs_media
def test_a_clip_is_graded_on_its_first_frame(tmp_path):
    src, out = tmp_path / "asset.mp4", tmp_path / "graded.png"
    clip(src)
    rc, result, err = K.run_verb("grade-picture", "--in", src, "--look", "mono-clean", "--out", out)
    assert rc == 0, err
    assert (result["width"], result["height"]) == (96, 160) and out.read_bytes()[:8] == PNG_MAGIC
    flat = raw(out)
    reds, greens = flat[0::3], flat[1::3]
    assert mean_diff(reds, greens) < 6                                                         # black and white: the channels agree


@needs_media
def test_the_pass_is_the_renders_own(tmp_path):
    """The verb's picture equals the bytes `_media.picture_grade_argv` makes for the same picture and cube."""
    import _media
    src = tmp_path / "asset.png"
    picture(src)
    work = tmp_path / "w"
    (work / "lut_src").mkdir(parents=True)
    (work / "lut_src" / "pic.png").write_bytes(src.read_bytes())
    data = K.run_verb("grade-picture", "--in", src, "--look", "deep-contrast", "--out", tmp_path / "g.png")
    assert data[0] == 0
    cfg = json.loads((K.REPO / "providers" / "renderer" / "renderer-presets.json").read_text())["lut_grades"]
    _lut_grade.write_files(str(work), cfg, ["deep-contrast"], (96, 160), [])
    _media.run(_media.picture_grade_argv(K.FFMPEG, "lut_src/pic.png", "png", _lut_grade.cube_name("deep-contrast"), "graded.png"), 60, cwd=str(work))
    assert (work / "graded.png").read_bytes() == (tmp_path / "g.png").read_bytes()


@needs_media
def test_a_picture_longer_than_the_frame_is_scaled_to_it_by_the_renders_scaler_then_graded(tmp_path):
    import _media
    src, out = tmp_path / "asset.png", tmp_path / "graded.png"
    picture(src, "2400x1350")
    rc, result, err = K.run_verb("grade-picture", "--in", src, "--look", "cool-teal", "--out", out)
    assert rc == 0, err
    assert (result["width"], result["height"]) == (1920, 1080)
    work = tmp_path / "w"
    (work / "lut_src").mkdir(parents=True)
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", "scale=1920:1080:flags=%s" % _media.SWS, "-frames:v", "1", str(work / "lut_src" / "pic.png")], check=True, timeout=60)
    cfg = json.loads((K.REPO / "providers" / "renderer" / "renderer-presets.json").read_text())["lut_grades"]
    _lut_grade.write_files(str(work), cfg, ["cool-teal"], (1920, 1080), [])
    _media.run(_media.picture_grade_argv(K.FFMPEG, "lut_src/pic.png", "png", _lut_grade.cube_name("cool-teal"), "graded.png"), 60, cwd=str(work))
    assert raw(work / "graded.png") == raw(out)      # the same scale at the fitted size and the same cube, byte for byte (the work folder's own re-encode is lossless)


@needs_media
def test_the_first_frame_of_a_clip_is_graded_by_the_renders_clip_chain_byte_for_byte(tmp_path):
    """The clip cutaway's chain (`_media.clip_filters`): scale by the matrix and range with `SWS`, planar RGB, then the cube. At the clip's own size the still must equal it."""
    import _media
    src, out = tmp_path / "asset.mp4", tmp_path / "graded.png"
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=96x160:rate=30:duration=1", "-vf", "eq=saturation=2.2:contrast=1.4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", str(src)], check=True, timeout=60)
    rc, result, err = K.run_verb("grade-picture", "--in", src, "--look", "bleach-bypass", "--out", out)
    assert rc == 0, err
    work = tmp_path / "w"
    work.mkdir()
    cfg = json.loads((K.REPO / "providers" / "renderer" / "renderer-presets.json").read_text())["lut_grades"]
    _lut_grade.write_files(str(work), cfg, ["bleach-bypass"], (96, 160), [])
    chain = "scale=in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=gbrp,%s,format=rgb24" % (_media.SWS, _media.lut_file_filter(_lut_grade.cube_name("bleach-bypass")))
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", *_media.clip_input("mov", "h264"), "-i", str(src), "-map", "0:v:0", "-frames:v", "1",
                    "-vf", chain, "-fflags", "+bitexact", "-flags:v", "+bitexact", "-f", "image2", "-c:v", "png", "render.png"], check=True, timeout=60, cwd=str(work))
    assert raw(work / "render.png") == raw(out)
    # tied to the render's own chain: the clip cutaway's filters hold the conversion this test uses, built from the same constants
    conversion = "in_range=tv:in_color_matrix=bt709:out_range=pc:flags=%s,format=gbrp" % _media.SWS      # the scale's colour options and the planar conversion, as the still's `scale=...,format=gbrp` has them
    cover = {"asset": 1, "start_frame": 0, "end_frame": 30, "mode": "cover", "cube": _lut_grade.cube_name("bleach-bypass")}
    graph, _ = _media.clip_filters(cover, 0, 0, 30, 30)
    assert conversion in ",".join(graph), "the render's clip chain no longer converts as the still does: change both together"


@needs_media
def test_a_look_that_is_not_in_the_presets_a_file_that_is_neither_png_nor_mp4_and_an_animated_png_are_refused(tmp_path):
    src = tmp_path / "asset.png"
    picture(src)
    rc, out, err = K.run_verb("grade-picture", "--in", src, "--look", "no-such-look", "--out", tmp_path / "x.png")
    assert rc == 1 and err.startswith("refused: bad_lut_grade look") and not (tmp_path / "x.png").exists()
    odd = tmp_path / "odd.png"
    odd.write_bytes(b"not a picture" * 40)
    rc, out, err = K.run_verb("grade-picture", "--in", odd, "--look", "cool-teal", "--out", tmp_path / "x.png")
    assert rc == 1 and err.startswith("refused: bad_asset input") and not (tmp_path / "x.png").exists()
    rc, out, err = K.run_verb("grade-picture", "--in", tmp_path / "missing.png", "--look", "cool-teal", "--out", tmp_path / "x.png")
    assert rc == 1 and not (tmp_path / "x.png").exists()
    animated = tmp_path / "anim.png"
    animated.write_bytes(src.read_bytes().replace(b"IDAT", b"acTL\x00\x00\x00\x00\x00\x00\x00\x00IDAT", 1))
    rc, out, err = K.run_verb("grade-picture", "--in", animated, "--look", "cool-teal", "--out", tmp_path / "x.png")
    assert rc == 1 and not (tmp_path / "x.png").exists()
    assert K.run_verb("grade-picture", "--in", src, "--out", tmp_path / "x.png")[0] == 2        # --look is required


# ---------------------------------------------------------------- the host side, through the fake docker

@needs_media
def test_the_host_stores_the_graded_picture_as_a_still_read_only_and_never_rewrites_it(world, tmp_path):
    src = tmp_path / "asset-abc.png"
    picture(src)
    out_dir = tmp_path / "out"
    before = len(world.runs())
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", out_dir)
    assert rc == 0, err
    path = Path(out["path"])
    assert path.parent == out_dir and path.name == "still-%s.png" % out["sha256"][:12] == out["name"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o400 and hashlib.sha256(path.read_bytes()).hexdigest() == out["sha256"]
    assert (out["look"], out["width"], out["height"], out["bytes"], out["replayed"]) == ("cool-teal", 96, 160, path.stat().st_size, False)
    assert set(out) == {"ok", "look", "width", "height", "bytes", "sha256", "path", "name", "replayed", "image"}
    run = world.runs()[before]["argv"]
    assert run[run.index("--network") + 1] == "none" and "/in/recording" not in " ".join(run)       # the container gets no recording
    assert [p.name for p in out_dir.iterdir()] == [path.name]
    again = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", out_dir)
    assert again[0] == 0 and again[1]["sha256"] == out["sha256"] and again[1]["replayed"] is True
    other = tmp_path / "other"
    other.mkdir()
    (other / path.name).write_bytes(b"not the same")
    rc, out2, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", other)
    assert rc == 1 and err.startswith("refused: name_collision") and (other / path.name).read_bytes() == b"not the same"
    work = world.state / "renderer" / "work"
    assert not [p for p in work.iterdir() if p.name.startswith(D.JOB_PREFIX)]


def run_with(world, folder: Path, graded: bytes, claimed_sha=None, src_png=None, **result):
    """A container that writes `graded.png` (these bytes) and a result that says what it wants; the host's input is a PNG header of `src_png` bytes."""
    body = {"ok": True, "look": "cool-teal", "sha256": claimed_sha or hashlib.sha256(graded).hexdigest(), "width": 96, "height": 160, "bytes": len(graded)}
    body.update(result)
    world.cfg.update(run="files", files={"result.json": {"kind": "text", "text": json.dumps(body)}, "graded.png": {"kind": "bytes", "hex": graded.hex()}})
    world.save()
    folder.mkdir(exist_ok=True)
    src = folder / "asset.png"
    src.write_bytes(src_png or png_header())
    return world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", folder / "out")


def test_a_clips_still_is_held_to_the_fitted_long_side_too(world, tmp_path):
    """The host cannot read a clip's size; the container's answer is held to the frame's long side (`fit_size`), as a picture's is."""
    mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 40
    good = png_header(3840, 2160) + b"x" * 40
    rc, out, err = run_with(world, tmp_path / "big", good, src_png=mp4, width=3840, height=2160)
    assert rc == 1 and err.startswith("refused: container_result_invalid grade-picture") and not (tmp_path / "big" / "out").exists(), err
    fitted = png_header(1920, 1080) + b"x" * 40
    rc, out, err = run_with(world, tmp_path / "ok", fitted, src_png=mp4, width=1920, height=1080)
    assert rc == 0, err


def test_a_container_that_claims_another_hash_look_size_or_byte_count_is_refused_and_nothing_is_stored(world, tmp_path):
    good = png_header() + b"x" * 40
    rc, out, err = run_with(world, tmp_path / "a", good, claimed_sha="ab" * 32)
    assert rc == 1 and err.startswith("refused: container_file_differs") and not (tmp_path / "a" / "out").exists()
    for name, over in (("look", {"look": "mono-clean"}), ("bytes", {"bytes": len(good) + 1}), ("wide", {"width": 97}), ("short", {"height": 159})):
        rc, out, err = run_with(world, tmp_path / name, good, **over)
        assert rc == 1 and err.startswith("refused: container_result_invalid grade-picture"), (name, err)
        assert not (tmp_path / name / "out").exists()
    rc, out, err = run_with(world, tmp_path / "other_size", png_header(100, 100) + b"x" * 40)      # a PNG of a size that is neither the answer's nor the input's
    assert rc == 1 and err.startswith("refused: container_result_invalid grade-picture")


def test_a_graded_file_that_is_not_a_png_is_refused_even_when_the_hash_matches(world, tmp_path):
    for graded in (b"GIF89a" + b"x" * 60, b"<html>" + b"x" * 40):
        rc, out, err = run_with(world, tmp_path / "w", graded)
        assert rc == 1 and err.startswith("refused: container_result_invalid grade-picture"), err
        assert not (tmp_path / "w" / "out").exists() or list((tmp_path / "w" / "out").iterdir()) == []


def test_a_look_that_is_not_a_look_id_is_a_usage_error_and_a_look_outside_the_presets_a_refusal_and_no_container_starts(world, tmp_path):
    src = tmp_path / "asset.png"
    src.write_bytes(png_header())
    for bad in ("../x", "Cool", "a b", "x" * 33, ""):
        before = len(world.runs())
        rc, out, err = world.host("grade-picture", "--in", src, "--look", bad, "--sha256", sha(src), "--out", tmp_path / "o")
        assert rc == 2 and "--look" in err, (bad, rc, err)
        assert len(world.runs()) == before
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "no-such-look", "--sha256", sha(src), "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: bad_lut_grade look") and world.runs() == []


def test_an_input_that_is_a_link_a_reference_file_or_neither_a_png_nor_an_mp4_is_refused_before_a_container_starts(world, tmp_path):
    real = tmp_path / "real.png"
    real.write_bytes(png_header())
    link = tmp_path / "link.png"
    os.symlink(real, link)
    for bad in (link, tmp_path, tmp_path / "missing.png"):
        rc, out, err = world.host("grade-picture", "--in", bad, "--look", "cool-teal", "--sha256", sha(bad), "--out", tmp_path / "o")
        assert rc == 1 and err.startswith("refused: input_unreadable"), (bad, err)      # as every other verb: a link, a folder or a missing file is input_unreadable
    text = tmp_path / "text.png"
    text.write_bytes(b"hello" * 20)
    rc, out, err = world.host("grade-picture", "--in", text, "--look", "cool-teal", "--sha256", sha(text), "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: bad_asset input")
    reference = tmp_path / "ref"
    reference.mkdir()
    (reference / ".openhora-reference").write_text("")
    (reference / "asset.png").write_bytes(png_header())
    rc, out, err = world.host("grade-picture", "--in", reference / "asset.png", "--look", "cool-teal", "--sha256", sha(reference / "asset.png"), "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: reference_refused input")
    assert world.runs() == [] and not (tmp_path / "o").exists()


def test_an_input_whose_bytes_are_not_the_hash_it_is_given_is_refused_and_no_container_starts(world, tmp_path):
    src = tmp_path / "asset.png"
    src.write_bytes(png_header())
    for given in ("ab" * 32, sha(src)[:-1] + ("0" if sha(src)[-1] != "0" else "1")):
        rc, out, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", given, "--out", tmp_path / "o")
        assert rc == 1 and err.startswith("refused: asset_hash input"), err
    assert world.runs() == [] and not (tmp_path / "o").exists()
    for bad in ("", "AB" * 32, "ab" * 31, "xyz"):
        assert world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", bad, "--out", tmp_path / "o")[0] == 2      # a usage error
    assert world.host("grade-picture", "--in", src, "--look", "cool-teal", "--out", tmp_path / "o")[0] == 2      # --sha256 is required


SPY = """import os, sys
_real = os.open
_watch = os.environ.get("WB_SPY_PATH")
def _spy(path, *a, **k):
    if _watch and str(path) == _watch:
        with _real(os.environ["WB_SPY_LOG"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600) as fd:
            pass
    return _real(path, *a, **k)
os.open = _spy
"""


def test_the_input_is_read_once_and_the_hash_is_of_the_staged_copy(world, tmp_path):
    """The host subprocess opens the source path once (the stage) and never again: a spy on `os.open`, installed by a `sitecustomize` in the subprocess, counts the opens of that path."""
    src = tmp_path / "asset.png"
    src.write_bytes(png_header())
    spy_dir, log = tmp_path / "spy", tmp_path / "opens.log"
    spy_dir.mkdir()
    (spy_dir / "sitecustomize.py").write_text(SPY.replace('with _real(os.environ["WB_SPY_LOG"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600) as fd:\n            pass',
                                                         'fd = _real(os.environ["WB_SPY_LOG"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600); os.write(fd, b"x"); os.close(fd)'))
    good = png_header() + b"x" * 40
    world.cfg.update(run="files", files={"result.json": {"kind": "text", "text": json.dumps({"ok": True, "look": "cool-teal", "sha256": hashlib.sha256(good).hexdigest(), "width": 96, "height": 160, "bytes": len(good)})},
                                          "graded.png": {"kind": "bytes", "hex": good.hex()}})
    world.save()
    env = {"PYTHONPATH": str(spy_dir) + os.pathsep + world.env().get("PYTHONPATH", ""), "WB_SPY_PATH": str(src), "WB_SPY_LOG": str(log)}
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", tmp_path / "out", env=env)
    assert rc == 0, err
    assert log.exists() and log.read_bytes() == b"x", "the source path is opened exactly once, by the stage"


@pytest.mark.parametrize("key", ["look", "sha256", "width", "height", "bytes"])
def test_an_answer_with_a_key_missing_is_refused_in_closed_form_and_nothing_is_stored(world, tmp_path, key):
    good = png_header() + b"x" * 40
    body = {"ok": True, "look": "cool-teal", "sha256": hashlib.sha256(good).hexdigest(), "width": 96, "height": 160, "bytes": len(good)}
    del body[key]
    world.cfg.update(run="files", files={"result.json": {"kind": "text", "text": json.dumps(body)}, "graded.png": {"kind": "bytes", "hex": good.hex()}})
    world.save()
    src = tmp_path / "asset.png"
    src.write_bytes(png_header())
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--sha256", sha(src), "--out", tmp_path / "out")
    assert rc == 1 and "Traceback" not in err and err.startswith("refused: container_result_invalid grade-picture"), err
    assert not (tmp_path / "out").exists()


def test_a_picture_over_the_pixel_cap_is_refused_before_a_container_starts(world, tmp_path):
    big = tmp_path / "big.png"
    big.write_bytes(png_header(7000, 7000))      # 49 million pixels: over asset_max_pixels, under asset_max_side
    rc, out, err = world.host("grade-picture", "--in", big, "--look", "cool-teal", "--sha256", sha(big), "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: asset_dimensions input") and world.runs() == []


def test_the_still_cap_is_the_stills_own_and_a_larger_graded_file_is_refused(world, tmp_path):
    assert _output.GRADED_STILL_MAX_BYTES == _host.STILL_MAX_BYTES == 8 * 1024 * 1024
    huge = png_header() + b"x" * (_host.STILL_MAX_BYTES + 1)
    rc, out, err = run_with(world, tmp_path / "h", huge)
    assert rc == 1 and not (tmp_path / "h" / "out").exists() and "Traceback" not in err


def test_the_size_a_picture_is_graded_at():
    assert _output.fit_size(96, 160) == (96, 160) and _output.fit_size(1080, 1920) == (1080, 1920) and _output.fit_size(1920, 1080) == (1920, 1080)
    assert _output.fit_size(3840, 2160) == (1920, 1080) and _output.fit_size(2160, 3840) == (1080, 1920) and _output.fit_size(7680, 1) == (1920, 1)


def test_the_verb_is_listed_by_the_contract_the_schema_is_closed_and_the_image_carries_its_code():
    contract = (K.REPO / "providers" / "CONTRACT.md").read_text()
    assert "`grade-picture --in <asset file> --look <id> --sha256 <hex> --out <dir>`" in contract and "still-<sha12>.png" in contract
    assert D.RESULT_SCHEMAS["grade_picture"][1].keys() == {"ok": 0, "look": 0, "width": 0, "height": 0, "bytes": 0, "sha256": 0}.keys()
    assert "make_graded_picture" in (K.REPO / "providers" / "renderer" / "_output.py").read_text()
    assert _output.make_graded_picture is not None
