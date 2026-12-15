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
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--out", out_dir)
    assert rc == 0, err
    path = Path(out["path"])
    assert path.parent == out_dir and path.name == "still-%s.png" % out["sha256"][:12] == out["name"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o400 and hashlib.sha256(path.read_bytes()).hexdigest() == out["sha256"]
    assert (out["look"], out["width"], out["height"], out["bytes"], out["replayed"]) == ("cool-teal", 96, 160, path.stat().st_size, False)
    assert set(out) == {"ok", "look", "width", "height", "bytes", "sha256", "path", "name", "replayed", "image"}
    run = world.runs()[before]["argv"]
    assert run[run.index("--network") + 1] == "none" and "/in/recording" not in " ".join(run)       # the container gets no recording
    assert [p.name for p in out_dir.iterdir()] == [path.name]
    again = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--out", out_dir)
    assert again[0] == 0 and again[1]["sha256"] == out["sha256"] and again[1]["replayed"] is True
    other = tmp_path / "other"
    other.mkdir()
    (other / path.name).write_bytes(b"not the same")
    rc, out2, err = world.host("grade-picture", "--in", src, "--look", "cool-teal", "--out", other)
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
    return world.host("grade-picture", "--in", src, "--look", "cool-teal", "--out", folder / "out")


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
        rc, out, err = world.host("grade-picture", "--in", src, "--look", bad, "--out", tmp_path / "o")
        assert rc == 2 and "--look" in err, (bad, rc, err)
        assert len(world.runs()) == before
    rc, out, err = world.host("grade-picture", "--in", src, "--look", "no-such-look", "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: bad_lut_grade look") and world.runs() == []


def test_an_input_that_is_a_link_a_reference_file_or_neither_a_png_nor_an_mp4_is_refused_before_a_container_starts(world, tmp_path):
    real = tmp_path / "real.png"
    real.write_bytes(png_header())
    link = tmp_path / "link.png"
    os.symlink(real, link)
    for bad in (link, tmp_path, tmp_path / "missing.png"):
        rc, out, err = world.host("grade-picture", "--in", bad, "--look", "cool-teal", "--out", tmp_path / "o")
        assert rc == 1 and err.startswith("refused: bad_asset input"), (bad, err)
    text = tmp_path / "text.png"
    text.write_bytes(b"hello" * 20)
    rc, out, err = world.host("grade-picture", "--in", text, "--look", "cool-teal", "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: bad_asset input")
    reference = tmp_path / "ref"
    reference.mkdir()
    (reference / ".openhora-reference").write_text("")
    (reference / "asset.png").write_bytes(png_header())
    rc, out, err = world.host("grade-picture", "--in", reference / "asset.png", "--look", "cool-teal", "--out", tmp_path / "o")
    assert rc == 1 and err.startswith("refused: reference_refused input")
    assert world.runs() == [] and not (tmp_path / "o").exists()


def test_the_verb_is_listed_by_the_contract_the_schema_is_closed_and_the_image_carries_its_code():
    contract = (K.REPO / "providers" / "CONTRACT.md").read_text()
    assert "`grade-picture --in <asset file> --look <id> --out <dir>`" in contract and "still-<sha12>.png" in contract
    assert D.RESULT_SCHEMAS["grade_picture"][1].keys() == {"ok": 0, "look": 0, "width": 0, "height": 0, "bytes": 0, "sha256": 0}.keys()
    assert "make_graded_picture" in (K.REPO / "providers" / "renderer" / "_output.py").read_text()
    assert _output.make_graded_picture is not None
