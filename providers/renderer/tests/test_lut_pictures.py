"""VQ-P10a: the picture pass. A picture that a followed cutaway, pip, carousel item, focus card or split draws is graded in the container by ffmpeg before anything draws it:
the argv (`_media.picture_grade_argv`), the checks on its output (by our code), the orientation and colour-profile handling of STOP-4, and the render's wiring (the name `<slot>.png`,
the serve map, the answer). Offline; the host's ffmpeg is not the image's, so every check compares within one run. Every picture is generated here; every name is fictional."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import struct
import subprocess
import zlib

import pytest

import renderer_kit as K
import _assets
import _lut_grade as L
import _media
import _render
from _text import Refusal
from _vocab import load_data, load_vocabulary
from test_cutaway_look import png
from test_dropped_beat_picture import with_slots
from test_transitions_edl import entry
from test_transitions_compose import png_rgba

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
CFG = DATA["lut_grades"]
GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")
needs_media = pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)


def golden(name, argv):
    path = os.path.join(GOLDEN, name + ".json")
    if os.environ.get("UPDATE_GOLDEN") == "1":
        with open(path, "w") as fh:
            json.dump(argv, fh, indent=1)
            fh.write("\n")
    assert argv == json.load(open(path))


def refused(fn, *a, **k) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*a, **k)
    return caught.value


# ---------------------------------------------------------------- the argv

def test_the_argv_of_a_jpeg_and_of_a_png_with_alpha():
    golden("picture-grade-jpg", _media.picture_grade_argv("/usr/bin/ffmpeg", "lut_src/s1.jpg", "jpg", "lut_cool-teal.cube", "assets/s1.png"))
    golden("picture-grade-png-alpha", _media.picture_grade_argv("/usr/bin/ffmpeg", "lut_src/s2.png", "png", "lut_cool-teal.cube", "assets/s2.png", alpha=True))
    plain = _media.picture_grade_argv("ffmpeg", "lut_src/s3.png", "png", "lut_cool-teal.cube", "assets/s3.png")
    chain = plain[plain.index("-vf") + 1]
    assert chain == "scale=flags=%s,format=gbrp,lut3d=file=lut_cool-teal.cube:interp=tetrahedral,format=rgb24" % _media.SWS
    jpg = _media.picture_grade_argv("ffmpeg", "a.jpg", "jpg", "lut_a.cube", "o.png")
    assert jpg[jpg.index("-vf") + 1].startswith("scale=flags=%s:in_range=pc:in_color_matrix=bt601,format=gbrp," % _media.SWS)


@pytest.mark.parametrize("value, filters", [(2, "hflip"), (3, "hflip,vflip"), (4, "vflip"), (5, "transpose=0"), (6, "transpose=1"), (7, "transpose=3"), (8, "transpose=2")])
def test_each_orientation_is_baked_with_its_own_filters_in_front_of_the_chain(value, filters):
    argv = _media.picture_grade_argv("/usr/bin/ffmpeg", "lut_src/s1.jpg", "jpg", "lut_cool-teal.cube", "assets/s1.png", orientation=value)
    assert argv[argv.index("-vf") + 1].startswith(filters + ",scale=flags=")
    golden("picture-grade-orient-%d" % value, argv)
    plain = _media.picture_grade_argv("ffmpeg", "a.jpg", "jpg", "lut_a.cube", "o.png", orientation=1)
    assert plain[plain.index("-vf") + 1].startswith("scale=flags=")


def test_the_names_are_relative_and_every_input_goes_through_its_forced_demuxer_and_a_bad_name_is_refused():
    for kind, demuxer in (("jpg", "jpeg_pipe"), ("png", "png_pipe")):
        argv = _media.picture_grade_argv("ffmpeg", "lut_src/s1.%s" % kind, kind, "lut_cool-teal.cube", "assets/s1.png")
        i = argv.index("-i")
        assert argv[i - 6:i + 1] == ["-f", demuxer, "-c:v", "mjpeg" if kind == "jpg" else "png", "-protocol_whitelist", "file", "-i"]
        assert argv[argv.index(demuxer) - 1] == "-f" and argv[argv.index("-protocol_whitelist") + 1] == "file"
        assert argv[i + 1] == "lut_src/s1.%s" % kind and argv[-1] == "assets/s1.png" and not any(a.startswith("/") for a in argv[1:])
        assert "-shell" not in argv and argv[argv.index("-map_metadata") + 1] == "-1"
    for bad in ("../x.cube", "lut_x.cube;x", "a b"):
        with pytest.raises(ValueError):
            _media.picture_grade_argv("ffmpeg", "a.png", "png", bad, "o.png")
    for bad in (0, 9, True, "6", None):
        with pytest.raises(ValueError):
            _media.picture_grade_argv("ffmpeg", "a.png", "png", "lut_a.cube", "o.png", orientation=bad)
    with pytest.raises(ValueError):
        _media.picture_grade_argv("ffmpeg", "a.gif", "gif", "lut_a.cube", "o.png")


# ---------------------------------------------------------------- the readers of the header

def exif_jpeg(jpeg: bytes, orientation: int, big=False) -> bytes:
    """`jpeg` with an APP1 Exif segment (one entry, the orientation) put right after its start marker."""
    e = ">" if big else "<"
    tiff = (b"MM" if big else b"II") + struct.pack(e + "HI", 42, 8) + struct.pack(e + "H", 1) + struct.pack(e + "HHI", 0x0112, 3, 1) + struct.pack(e + "H", orientation) + b"\x00\x00" + struct.pack(e + "I", 0)
    body = b"Exif\x00\x00" + tiff
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body + jpeg[2:]


FAKE_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00"


def test_the_upright_copy_changes_only_the_two_bytes_of_the_orientation_in_either_byte_order():
    for v in range(2, 9):
        for big in (False, True):
            src = exif_jpeg(FAKE_JPEG, v, big)
            out = _assets.jpeg_upright_copy(src)
            assert len(out) == len(src) and _assets.jpeg_orientation(out) == 1 and sum(a != b for a, b in zip(src, out)) <= 2
    assert _assets.jpeg_upright_copy(FAKE_JPEG) is FAKE_JPEG and _assets.jpeg_upright_copy(exif_jpeg(FAKE_JPEG, 1)) == exif_jpeg(FAKE_JPEG, 1)
    assert _assets.jpeg_upright_copy(b"") == b""


def test_the_orientation_reader_reads_both_byte_orders_and_gives_one_for_anything_it_cannot_read():
    for v in range(1, 9):
        assert _assets.jpeg_orientation(exif_jpeg(FAKE_JPEG, v)) == v and _assets.jpeg_orientation(exif_jpeg(FAKE_JPEG, v, big=True)) == v
    assert _assets.jpeg_orientation(FAKE_JPEG) == 1 and _assets.jpeg_orientation(b"") == 1 and _assets.jpeg_orientation(b"\x89PNG") == 1
    whole = exif_jpeg(FAKE_JPEG, 6)
    for cut in range(2, 40):      # a truncated segment never raises and never gives a wrong answer
        assert _assets.jpeg_orientation(whole[:cut]) in (1, 6)
    assert _assets.jpeg_orientation(exif_jpeg(FAKE_JPEG, 9)) == 1 and _assets.jpeg_orientation(exif_jpeg(FAKE_JPEG, 0)) == 1


def test_the_byte_order_is_the_headers_even_when_the_bytes_exif_zero_zero_i_i_stand_inside_the_tiff_data_and_only_the_first_exif_segment_counts():
    entry = b"Exif\x00\x00II\x00\x00\x00\x00"           # a first entry whose twelve bytes hold the marker and a byte order that is not the header's
    tiff = b"MM" + struct.pack(">HI", 42, 8) + struct.pack(">H", 2) + entry + struct.pack(">HHI", 0x0112, 3, 1) + struct.pack(">H", 6) + b"\x00\x00" + struct.pack(">I", 0)
    body = b"Exif\x00\x00" + tiff
    jpeg = FAKE_JPEG[:2] + b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body + FAKE_JPEG[2:]
    assert _assets.jpeg_orientation(jpeg) == 6
    up = _assets.jpeg_upright_copy(jpeg)
    at = jpeg.index(b"Exif\x00\x00MM") + 6 + 8 + 2 + 12 + 8      # the two value bytes of the orientation entry
    assert up[at:at + 2] == b"\x00\x01" and jpeg[at:at + 2] == b"\x00\x06" and up[:at] == jpeg[:at] and up[at + 2:] == jpeg[at + 2:]
    assert _assets.jpeg_orientation(up) == 1 and len(up) == len(jpeg)
    little = _assets.jpeg_upright_copy(exif_jpeg(FAKE_JPEG, 6))
    low = exif_jpeg(FAKE_JPEG, 6).index(b"Exif\x00\x00II") + 6 + 8 + 2 + 8
    assert little[low:low + 2] == b"\x01\x00"
    second = exif_jpeg(exif_jpeg(FAKE_JPEG, 1), 6)      # the later segment is put in front: it is the first one now; swap to prove only the first counts
    assert _assets.jpeg_orientation(second) == 6 and _assets.jpeg_orientation(exif_jpeg(exif_jpeg(FAKE_JPEG, 6), 1)) == 1
    assert _assets.jpeg_orientation(png_with([(b"eXIf", b"MM\x00*\x00\x00\x00\x08")])) == 1      # a PNG's own orientation is not read


def png_with(chunks_before_idat=(), colour_type=2) -> bytes:
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    px = {2: b"\x00" + b"\x10\x20\x30" * 2, 6: b"\x00" + b"\x10\x20\x30\xff" * 2, 4: b"\x00" + b"\x10\xff" * 2}[colour_type]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, colour_type, 0, 0, 0)) + b"".join(chunk(k, b) for k, b in chunks_before_idat)
            + chunk(b"IDAT", zlib.compress(px)) + chunk(b"IEND", b""))


def test_alpha_is_a_colour_type_of_four_or_six_or_a_trns_chunk_before_the_data_and_nothing_else():
    assert not _assets.png_has_alpha(png_with()) and _assets.png_has_alpha(png_with(colour_type=6)) and _assets.png_has_alpha(png_with(colour_type=4))
    assert _assets.png_has_alpha(png_with([(b"tRNS", b"\x00\x00\x00\x00\x00\x00")]))
    assert not _assets.png_has_alpha(FAKE_JPEG) and not _assets.png_has_alpha(b"") and not _assets.png_has_alpha(png_with()[:20])


def icc_jpeg(jpeg: bytes) -> bytes:
    body = b"ICC_PROFILE\x00\x01\x01" + b"\x00" * 20
    return jpeg[:2] + b"\xff\xe2" + struct.pack(">H", len(body) + 2) + body + jpeg[2:]


def test_a_profile_is_an_icc_segment_or_an_iccp_gama_or_chrm_chunk_and_an_srgb_chunk_is_not_one():
    assert _assets.picture_profile(icc_jpeg(FAKE_JPEG)) and not _assets.picture_profile(FAKE_JPEG) and not _assets.picture_profile(icc_jpeg(FAKE_JPEG)[:10])
    for kind in (b"iCCP", b"gAMA", b"cHRM"):
        assert _assets.picture_profile(png_with([(kind, b"x" * 8)]))
    assert not _assets.picture_profile(png_with([(b"sRGB", b"\x00")])) and not _assets.picture_profile(png_with()) and not _assets.picture_profile(b"")


def test_a_followed_picture_with_a_profile_adds_an_advice_row_naming_its_slot_and_is_never_refused():
    from _advice import CODES
    assert "lut_picture_profile" in CODES
    def assets_of(data):
        return {"s1": {"kind": "png" if data[:4] == b"\x89PNG" else "jpg", "width": 2, "height": 1, "data": data, "sha256": hashlib.sha256(data).hexdigest()}}
    timeline = {"beats": [{"id": "a1", "preset": "cutaway", "params": {"asset": "s1"}, "start_frame": 0, "end_frame": 10}], "lut_grades": [{"id": "video", "look": "cool-teal", "start_frame": 0, "end_frame": 10}]}
    beats = {"slots": [{"slot": "s1", "lut_follow": True}]}
    for data, rows in ((icc_jpeg(FAKE_JPEG), 1), (png_with([(b"iCCP", b"x")]), 1), (png_with([(b"sRGB", b"\x00")]), 0)):
        advice, assets = [], assets_of(data)
        plan = _render.lut_pictures_plan(beats, timeline, VOCAB, assets, advice)
        assert [r["ids"] for r in advice if r["code"] == "lut_picture_profile"] == ([["s1"]] if rows else []) and plan["pictures"].keys() == {"s1"}


# ---------------------------------------------------------------- the pass on the host's ffmpeg

def rgb_png(w, h, pixel) -> bytes:
    return png(w, h, pixel)


CORNERS = [(r * 255, g * 255, b * 255) for b in (0, 1) for g in (0, 1) for r in (0, 1)]      # eight colours, in the cube's order


def run_pass(tmp_path, slot, data, kind, look="bleach-bypass", alpha=False, orientation=1, size=None, cfg=CFG):
    work = tmp_path / ("w-" + slot)
    (work / "assets").mkdir(parents=True)
    L.write_files(str(work), dict(cfg, lut_size=33), [look], (16, 16), [])
    assets = {slot: {"kind": "png", "width": size[0], "height": size[1], "data": data, "sha256": hashlib.sha256(data).hexdigest()}}
    pictures = {slot: {"look": look, "source_kind": kind, "source_sha256": assets[slot]["sha256"], "orientation": orientation, "alpha": alpha}}
    _render.grade_pictures(K.FFMPEG, str(work), cfg, assets, pictures, 2, 1e12)
    return work, assets[slot]


def rgb_of(path, w, h, pix="rgb24"):
    done = subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", pix, "-"], capture_output=True, timeout=60)
    assert done.returncode == 0
    return done.stdout


@needs_media
def test_an_opaque_png_comes_out_the_same_size_graded_at_the_corners_and_the_same_input_gives_one_sha256(tmp_path):
    src = rgb_png(64, 32, lambda x, y: CORNERS[(x // 8) % 8])
    work, a = run_pass(tmp_path, "p1", src, "png", size=(64, 32))
    assert _assets.image_facts(a["data"]) == ("png", 64, 32) and a["sha256"] == hashlib.sha256(a["data"]).hexdigest()
    lines = L.cube_bytes(CFG["looks"]["bleach-bypass"], 33).decode().split("\n")[3:]
    raw = rgb_of(work / "assets" / "p1.png", 64, 32)
    for n, (r, g, b) in enumerate(CORNERS):
        node = [float(v) for v in lines[(r // 255) * 32 + (g // 255) * 32 * 33 + (b // 255) * 32 * 33 * 33].split()]
        got = raw[3 * (8 * n + 4):3 * (8 * n + 4) + 3]
        assert all(abs(got[c] - round(255 * node[c])) <= 1 for c in range(3)), (n, list(got), node)
    again = run_pass(tmp_path, "p2", src, "png", size=(64, 32))[1]
    assert again["sha256"] == a["sha256"]


@needs_media
def test_an_rgba_png_keeps_its_alpha_bytes_exactly(tmp_path):
    ramp = lambda y: b"".join(bytes((x * 4, 200 - x, 90, (x * 7 + y * 31) % 256)) for x in range(64))
    src = png_rgba(64, 32, ramp)
    work, a = run_pass(tmp_path, "p1", src, "png", alpha=True, size=(64, 32))
    assert _assets.image_facts(a["data"]) == ("png", 64, 32) and _assets.png_has_alpha(a["data"])
    before, after = rgb_of_bytes(src, tmp_path, "rgba"), rgb_of(work / "assets" / "p1.png", 64, 32, "rgba")
    assert before[3::4] == after[3::4] and before != after


def rgb_of_bytes(data, tmp_path, pix):
    path = tmp_path / "tmp-in.png"
    path.write_bytes(data)
    return rgb_of(path, 0, 0, pix)


def make_jpeg(tmp_path, name, w, h, expr="lum='if(lt(X,8)*lt(Y,8),255,40)'"):
    out = tmp_path / name
    subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=%dx%d:r=1:d=1,format=yuv420p,geq=%s:cb=128:cr=128" % (w, h, expr), "-frames:v", "1",
                    "-q:v", "1", str(out)], check=True, timeout=60)
    return out.read_bytes()


@needs_media
def test_a_jpeg_comes_out_as_a_png_of_its_size_and_orientation_six_turns_it_upright_with_the_marker_at_the_top_right(tmp_path):
    jpeg = make_jpeg(tmp_path, "m.jpg", 64, 32)
    assert _assets.image_facts(jpeg) == ("jpg", 64, 32)
    work, a = run_pass(tmp_path, "j1", jpeg, "jpg", look="warm-daylight", size=(64, 32))
    assert _assets.image_facts(a["data"]) == ("png", 64, 32)
    tilted = exif_jpeg(jpeg, 6)
    assert _assets.jpeg_orientation(tilted) == 6
    work, a = run_pass(tmp_path, "j2", tilted, "jpg", look="warm-daylight", orientation=6, size=(32, 64))
    assert _assets.image_facts(a["data"]) == ("png", 32, 64)
    raw = rgb_of(work / "assets" / "j2.png", 32, 64)
    px = lambda x, y: raw[3 * (y * 32 + x)]
    assert px(28, 3) > 200 and px(3, 3) < 120 and px(28, 60) < 120      # the marker was at the top left of a sideways picture: upright, it is at the top right


# ---------------------------------------------------------------- the checks on the output

def bare_assets(tmp_path, w=4, h=2, **picture):
    work = tmp_path / "work"
    (work / "assets").mkdir(parents=True)
    data = rgb_png(w, h, lambda x, y: (1, 2, 3))
    assets = {"s1": {"kind": "png", "width": w, "height": h, "data": data, "sha256": hashlib.sha256(data).hexdigest()}}
    pictures = {"s1": {"look": "cool-teal", "source_kind": "png", "source_sha256": assets["s1"]["sha256"], "orientation": 1, "alpha": False}}
    return work, assets, pictures, dict(CFG, picture=dict(CFG["picture"], **picture))


def test_an_output_of_another_size_is_lut_picture_failed_a_missing_one_too_and_one_over_the_byte_cap_is_too_large(tmp_path, monkeypatch):
    work, assets, pictures, cfg = bare_assets(tmp_path)

    def writes(data):
        def fake(argv, timeout, cwd=None, cancel=None):
            if data is not None:
                (work / "assets" / "s1.png").write_bytes(data)
            return "", ""
        return fake
    monkeypatch.setattr(_media, "run", writes(rgb_png(10, 10, lambda x, y: (0, 0, 0))))
    err = refused(_render.grade_pictures, "ffmpeg", str(work), cfg, assets, pictures, 2, 1e12)
    assert (err.code, err.field) == ("lut_picture_failed", "s1")
    os.remove(work / "assets" / "s1.png")
    shutil_rmtree(work / "lut_src")
    monkeypatch.setattr(_media, "run", writes(None))
    assert (refused(_render.grade_pictures, "ffmpeg", str(work), cfg, assets, pictures, 2, 1e12).code) == "lut_picture_failed"
    shutil_rmtree(work / "lut_src")
    monkeypatch.setattr(_media, "run", writes(b""))
    assert refused(_render.grade_pictures, "ffmpeg", str(work), cfg, assets, pictures, 2, 1e12).code == "lut_picture_failed"
    shutil_rmtree(work / "lut_src")
    good = rgb_png(4, 2, lambda x, y: (9, 9, 9))
    monkeypatch.setattr(_media, "run", writes(good))
    big = dict(cfg, picture=dict(cfg["picture"], bytes_max=len(good) - 1))
    err = refused(_render.grade_pictures, "ffmpeg", str(work), big, assets, pictures, 2, 1e12)
    assert (err.code, err.field) == ("lut_picture_too_large", "s1")
    shutil_rmtree(work / "lut_src")
    _render.grade_pictures("ffmpeg", str(work), cfg, assets, pictures, 2, 1e12)
    assert assets["s1"]["data"] == good and assets["s1"]["sha256"] == hashlib.sha256(good).hexdigest()


def test_a_failed_tool_is_lut_picture_failed_naming_the_slot(tmp_path, monkeypatch):
    work, assets, pictures, cfg = bare_assets(tmp_path)

    def fails(argv, timeout, cwd=None, cancel=None):
        raise _media.ToolError("tool_failed", "ffmpeg", "boom")
    monkeypatch.setattr(_media, "run", fails)
    err = refused(_render.grade_pictures, "ffmpeg", str(work), cfg, assets, pictures, 2, 1e12)
    assert (err.code, err.field) == ("lut_picture_failed", "s1")


def shutil_rmtree(p):
    import shutil
    shutil.rmtree(p, ignore_errors=True)


# ---------------------------------------------------------------- the render's wiring (a dry run)

@pytest.fixture(scope="module")
def kit_docs(tmp_path_factory):
    return K.hf_documents(tmp_path_factory.mktemp("lutpics"))


def header_jpeg(w=16, h=32) -> bytes:
    """A JPEG that is only its headers (a start marker, JFIF, a baseline frame header of w x h, a scan header, an end marker): what the intake reads, nothing that decodes; no tool makes it."""
    sof = b"\xff\xc0" + struct.pack(">H", 17) + b"\x08" + struct.pack(">HH", h, w) + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + sof + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\xff\xd9"


def dry(kit_docs, tmp_path, monkeypatch, follow=(True, True), look=True, jpeg=None, **over):
    data, edl, beats, vocab = kit_docs
    edl, beats = copy.deepcopy(edl), copy.deepcopy(beats)
    if look:
        edl["lut_grade"] = {"look": "cool-teal"}
        beats["lut_grades"] = [{"id": "g1", "look": "mono-clean", "word_from": 20, "word_to": 30}]
    rows = [dict(entry("a1", "cutaway", {"asset": "s1"}, 22, 27), beat=7), dict(entry("a2", "pip", {"asset": "s2"}, 56, 62), beat=8)]
    with_slots(beats, rows)
    for slot, f in zip(beats["slots"], follow):
        if f:
            slot["lut_follow"] = True
    (tmp_path / "edl.json").write_text(json.dumps(edl))
    (tmp_path / "beats.json").write_text(json.dumps(beats))
    (tmp_path / "s1.png").write_bytes(rgb_png(8, 8, lambda x, y: (30, 120, 200)))
    (tmp_path / "s2.jpg").write_bytes(jpeg or header_jpeg())
    monkeypatch.setattr(_render, "check_recording", lambda *a, **k: {})
    args = dict(edl_path=str(tmp_path / "edl.json"), beats_path=str(tmp_path / "beats.json"), src="unused.mp4", out=str(tmp_path / "out"), platform_path=str(K.INSTAGRAM),
                vocabulary_path=str(K.VOCABULARY), asset_files={"s1": str(tmp_path / "s1.png"), "s2": str(tmp_path / "s2.jpg")}, asset_sha256s={}, ffmpeg="ffmpeg", ffprobe="ffprobe",
                browser={"path": "chrome"}, dry_run=True, blocks_dir=K.oh_blocks())
    args.update(over)
    return _render.render(**args)


def test_a_dry_run_names_the_graded_pictures_png_the_pips_path_and_the_rows_without_hashes(kit_docs, tmp_path, monkeypatch):
    out = dry(kit_docs, tmp_path, monkeypatch)
    rows = out["lut_grades_drawn"]
    assert [r["id"] for r in rows if "slot" not in r][:1] == ["video"] and {r["id"] for r in rows} >= {"g1", "video", "a1", "a2"}
    picture = {r["id"]: r for r in rows if "slot" in r}
    assert {k: picture[k]["slot"] for k in picture} == {"a1": "s1", "a2": "s2"} and all(r["kind"] == "picture" for r in picture.values())
    assert picture["a1"]["look"] == "mono-clean" and picture["a2"]["look"] == "cool-teal"
    assert all("sha256" not in r and "source_sha256" not in r for r in rows)
    argv = " ".join(out["ffmpeg_argv"])
    assert "assets/s2.png" in argv and "assets/s2.jpg" not in argv and "lut_src" not in argv
    assert "lut_files" not in out


def test_an_unfollowed_picture_is_unchanged_and_a_render_without_a_look_has_neither_key(kit_docs, tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    out = dry(kit_docs, tmp_path / "a", monkeypatch, follow=(False, False))
    assert all("slot" not in r for r in out["lut_grades_drawn"]) and "assets/s2.jpg" in " ".join(out["ffmpeg_argv"])
    none = dry(kit_docs, tmp_path / "b", monkeypatch, follow=(True, True), look=False)
    assert "lut_grades_drawn" not in none and "lut_files" not in none and "assets/s2.jpg" in " ".join(none["ffmpeg_argv"])


# ---------------------------------------------------------------- the still with a look

def test_the_still_argv_with_a_cube_and_with_a_mask_are_these_and_without_either_it_is_the_plain_one():
    plain = _media.still_argv("/usr/bin/ffmpeg", "/in/recording", 1.5, (1080, 1920), "bt709", "still.png")
    assert plain == _media.still_argv("/usr/bin/ffmpeg", "/in/recording", 1.5, (1080, 1920), "bt709", "still.png", cube=None, mask=None)
    cube = _media.still_argv("/usr/bin/ffmpeg", "/in/recording", 1.5, (1080, 1920), "bt709", "still.png", cube="lut_cool-teal.cube")
    both = _media.still_argv("/usr/bin/ffmpeg", "/in/recording", 1.5, (1080, 1920), "bt709", "still.png", cube="lut_cool-teal.cube", mask="lut_cool-teal_1080x1920.png")
    golden("still-lut-cube", cube)
    golden("still-lut-mask", both)
    assert "-filter_complex" not in cube and "-filter_complex" in both and "png_pipe" in both
    assert cube[-1] == both[-1] == "still.png"


@needs_media
def test_a_still_with_a_look_differs_from_the_plain_one_and_the_mask_darkens_the_corners_and_leaves_the_centre(tmp_path):
    video = tmp_path / "in.mp4"
    subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=64x96:r=10:d=1", "-pix_fmt", "yuv420p", str(video)], check=True, timeout=60)
    look = next(n for n, v in sorted(CFG["looks"].items()) if v.get("vignette"))
    L.write_files(str(tmp_path), dict(CFG), [look], (64, 96), [look])
    cube, mask = L.cube_name(look), L.mask_name(look, 64, 96)
    outs = {}
    for tag, kwargs in (("plain", {}), ("cube", {"cube": cube}), ("mask", {"cube": cube, "mask": mask})):
        argv = _media.still_argv(K.FFMPEG, str(video), 0.0, (64, 96), "bt709", tag + ".png", **kwargs)
        subprocess.run(argv, check=True, timeout=60, cwd=str(tmp_path), capture_output=True)
        outs[tag] = rgb_of(tmp_path / (tag + ".png"), 64, 96)
    assert len(outs["plain"]) == len(outs["cube"]) == len(outs["mask"]) == 64 * 96 * 3 and outs["plain"] != outs["cube"] != outs["mask"]
    at = lambda raw, x, y: raw[3 * (y * 64 + x):3 * (y * 64 + x) + 3]
    assert at(outs["mask"], 32, 48) == at(outs["cube"], 32, 48) and sum(at(outs["mask"], 0, 0)) < sum(at(outs["cube"], 0, 0))


@needs_media
def test_make_still_with_a_look_names_it_and_its_files_and_leaves_no_work_folder(tmp_path):
    import _output
    video = tmp_path / "in.mp4"
    subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=64x96:r=10:d=1", "-pix_fmt", "yuv420p", str(video)], check=True, timeout=60)
    facts = {"duration": 1.0, "color_space": "bt709"}
    look = next(n for n, v in sorted(CFG["looks"].items()) if v.get("vignette"))
    plain = _output.make_still(K.FFMPEG, str(video), str(tmp_path / "a" / "plain.png"), 0, facts, (64, 96))
    graded = _output.make_still(K.FFMPEG, str(video), str(tmp_path / "a" / "graded.png"), 0, facts, (64, 96), look=look, cfg=CFG)
    assert "look" not in plain and graded["look"] == look and set(graded["lut_files"]) == {L.cube_name(look), L.mask_name(look, 64, 96)}
    assert graded["sha256"] != plain["sha256"] and sorted(os.listdir(tmp_path / "a")) == ["graded.png", "plain.png"]


# ---------------------------------------------------------------- the render's wiring past the dry run: the serve map, the draft, a beat that was dropped

class Stop(Exception):
    pass


def stopped_at_the_frames(kit_docs, tmp_path, monkeypatch, profile="render", **over):
    """`render` with its frames stubbed to stop: returns (the `serve` map and the `assets` the page would have been given, the work folder's files at that moment)."""
    seen = {}

    def stop(**kwargs):
        seen.update(serve=dict(kwargs["serve"]), assets=kwargs["assets"], work=sorted(os.listdir(os.path.join(kwargs["workdir"], "assets"))))
        seen["graded"] = {s: open(os.path.join(kwargs["workdir"], "assets", s + ".png"), "rb").read() for s in kwargs["assets"] if os.path.exists(os.path.join(kwargs["workdir"], "assets", s + ".png"))}
        raise Stop()
    monkeypatch.setattr(_render._frames, "draw_frames", stop)
    with pytest.raises(Stop):
        dry(kit_docs, tmp_path, monkeypatch, dry_run=False, profile=profile, ffmpeg=K.FFMPEG, ffprobe=K.FFPROBE, browser={"path": "chrome"}, **over)
    return seen


@needs_media
def test_the_page_is_served_the_graded_bytes_for_a_followed_picture_and_the_source_bytes_for_one_that_is_not(kit_docs, tmp_path, monkeypatch):
    seen = stopped_at_the_frames(kit_docs, tmp_path, monkeypatch, follow=(False, True), jpeg=make_jpeg(tmp_path, "src.jpg", 16, 32))
    source = (tmp_path / "s2.jpg").read_bytes()
    graded = seen["graded"]["s2"]
    assert seen["serve"]["/assets/s2.png"] == (graded, "image/png") and graded != source and graded[:8] == b"\x89PNG\r\n\x1a\n"
    assert "/assets/s2.jpg" not in seen["serve"] and sorted(seen["work"]) == ["s1.png", "s2.png"]
    assert seen["serve"]["/assets/s1.png"][0] == (tmp_path / "s1.png").read_bytes()      # not followed: the source bytes, under the name it always had
    assert seen["assets"]["s2"]["sha256"] == hashlib.sha256(graded).hexdigest() and seen["assets"]["s2"]["kind"] == "png"


@needs_media
def test_a_draft_and_a_render_name_the_same_graded_picture_sha256(kit_docs, tmp_path, monkeypatch):
    jpeg = make_jpeg(tmp_path, "src.jpg", 16, 32)
    (tmp_path / "r").mkdir()
    (tmp_path / "d").mkdir()
    one = stopped_at_the_frames(kit_docs, tmp_path / "r", monkeypatch, follow=(False, True), jpeg=jpeg)
    two = stopped_at_the_frames(kit_docs, tmp_path / "d", monkeypatch, profile="draft", platform_path=None, follow=(False, True), jpeg=jpeg)
    assert one["assets"]["s2"]["sha256"] == two["assets"]["s2"]["sha256"] and one["graded"]["s2"] == two["graded"]["s2"]


def summary_rows(lut, assets, timeline=None):
    return {r["slot"]: r for r in _render._lut_summary(timeline or {"lut_grades": []}, lut, assets, True)["lut_grades_drawn"]}


def test_the_summary_names_the_graded_hash_and_the_source_hash_of_a_picture_row_and_none_for_a_clip():
    lut = {"looks": {"s1": {"look": "cool-teal", "entry": "a1", "start_frame": 0, "end_frame": 9}, "s2": {"look": "cool-teal", "entry": "a2", "start_frame": 9, "end_frame": 19}},
           "pictures": {"s1": {"source_sha256": "aa" * 32}}}
    rows = summary_rows(lut, {"s1": {"sha256": "bb" * 32}})
    assert (rows["s1"]["sha256"], rows["s1"]["source_sha256"], rows["s1"]["kind"]) == ("bb" * 32, "aa" * 32, "picture") and rows["s2"]["kind"] == "clip" and "sha256" not in rows["s2"]


def test_a_followed_picture_of_a_beat_that_was_dropped_is_not_graded_and_not_listed_and_gets_its_source_back():
    png_a = rgb_png(8, 8, lambda x, y: (1, 2, 3))
    assets = {"s1": {"kind": "png", "width": 8, "height": 8, "data": png_a, "sha256": hashlib.sha256(png_a).hexdigest()},
              "s2": {"kind": "png", "width": 8, "height": 8, "data": png_a, "sha256": hashlib.sha256(png_a).hexdigest()}}
    originals = {k: dict(v) for k, v in assets.items()}
    beats = {"slots": [{"slot": "s1", "lut_follow": True}, {"slot": "s2", "lut_follow": True}]}
    timeline = {"lut_grades": [{"id": "video", "look": "cool-teal", "start_frame": 0, "end_frame": 100}],
                "beats": [dict(entry("a1", "cutaway", {"asset": "s1"}, 1, 2), start_frame=10, end_frame=20), dict(entry("a2", "pip", {"asset": "s2"}, 3, 4), start_frame=30, end_frame=40)]}
    advice = []
    lut = _render.lut_pictures_plan(beats, timeline, VOCAB, assets, advice)
    assert set(lut["pictures"]) == {"s1", "s2"} and assets["s2"]["graded"]
    timeline["beats"] = [b for b in timeline["beats"] if b["id"] != "a2"]      # the pip had no room: the layouts took it out
    _render.lut_pictures_settle(beats, timeline, VOCAB, assets, lut)
    assert set(lut["looks"]) == set(lut["pictures"]) == {"s1"} and assets["s2"] == originals["s2"] and "graded" in assets["s1"]
    assert [r["slot"] for r in _render._lut_summary(timeline, lut, assets, False)["lut_grades_drawn"] if "slot" in r] == ["s1"]


def test_a_pass_that_starts_after_the_deadline_is_refused_and_is_given_no_second(tmp_path, monkeypatch):
    import time
    work, assets, pictures, cfg = bare_assets(tmp_path)
    monkeypatch.setattr(_media, "run", lambda *a, **k: pytest.fail("a pass was started with no time left"))
    err = refused(_render.grade_pictures, "ffmpeg", str(work), cfg, assets, pictures, 2, time.time() - 1)
    assert (err.code, err.field) == ("lut_picture_failed", "s1")


def test_a_slot_a_later_entry_still_draws_is_graded_with_that_entrys_look_and_its_row_names_it():
    png_a = rgb_png(8, 8, lambda x, y: (1, 2, 3))
    assets = {"s1": {"kind": "png", "width": 8, "height": 8, "data": png_a, "sha256": hashlib.sha256(png_a).hexdigest()}}
    beats = {"slots": [{"slot": "s1", "lut_follow": True}]}
    timeline = {"lut_grades": [{"id": "g1", "look": "mono-clean", "start_frame": 0, "end_frame": 50}, {"id": "video", "look": "cool-teal", "start_frame": 50, "end_frame": 100}],
                "beats": [dict(entry("a1", "cutaway", {"asset": "s1"}, 1, 2), start_frame=10, end_frame=20), dict(entry("a2", "cutaway", {"asset": "s1"}, 3, 4), start_frame=60, end_frame=70)]}
    lut = _render.lut_pictures_plan(beats, timeline, VOCAB, assets, [])
    assert lut["looks"]["s1"]["look"] == lut["pictures"]["s1"]["look"] == "mono-clean" and lut["looks"]["s1"]["entry"] == "a1"
    timeline["beats"] = [b for b in timeline["beats"] if b["id"] != "a1"]
    _render.lut_pictures_settle(beats, timeline, VOCAB, assets, lut)
    assert lut["pictures"]["s1"]["look"] == assets["s1"]["graded"]["look"] == "cool-teal" and lut["looks"]["s1"]["entry"] == "a2"
    (row,) = [r for r in _render._lut_summary(timeline, lut, assets, False)["lut_grades_drawn"] if r.get("slot") == "s1"]
    assert (row["id"], row["look"]) == ("a2", "cool-teal")


def test_a_dropped_beats_picture_loses_its_profile_advice_row_and_a_row_of_two_slots_keeps_the_other():
    assets = {k: {"kind": "png", "width": 8, "height": 8, "data": png_with([(b"iCCP", b"x")]), "sha256": "00" * 32} for k in ("s1", "s2")}
    beats = {"slots": [{"slot": "s1", "lut_follow": True}, {"slot": "s2", "lut_follow": True}]}
    timeline = {"lut_grades": [{"id": "video", "look": "cool-teal", "start_frame": 0, "end_frame": 100}],
                "beats": [dict(entry("a1", "cutaway", {"asset": "s1"}, 1, 2), start_frame=10, end_frame=20), dict(entry("a2", "pip", {"asset": "s2"}, 3, 4), start_frame=30, end_frame=40)]}
    advice = []
    lut = _render.lut_pictures_plan(beats, timeline, VOCAB, assets, advice)
    assert advice[0]["count"] == 2 and advice[0]["ids"] == ["s1", "s2"]
    timeline["beats"] = timeline["beats"][:1]
    _render.lut_pictures_settle(beats, timeline, VOCAB, assets, lut, advice)
    assert advice[0]["count"] == 1 and advice[0]["ids"] == ["s1"]
    timeline["beats"] = []
    _render.lut_pictures_settle(beats, timeline, VOCAB, assets, lut, advice)
    assert advice == []


def test_a_dry_run_whose_followed_pip_is_taken_out_by_the_layouts_grades_and_lists_nothing_of_it(kit_docs, tmp_path, monkeypatch):
    jpeg = header_jpeg()
    icc = jpeg[:2] + b"\xff\xe2" + struct.pack(">H", 2 + 14 + 20) + b"ICC_PROFILE\x00\x01\x01" + b"\x00" * 20 + jpeg[2:]
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    kept = dry(kit_docs, tmp_path / "a", monkeypatch, follow=(False, True), jpeg=icc)
    assert any(r.get("slot") == "s2" for r in kept["lut_grades_drawn"]) and any(r["code"] == "lut_picture_profile" for r in kept["advice"])
    real = _render._layout.pip_cards

    def drop_the_pips(data, timeline, assets, drop=True, advice=None):
        timeline["beats"][:] = [b for b in timeline["beats"] if b["preset"] != "pip"]
        return real(data, timeline, assets, drop, advice)
    monkeypatch.setattr(_render._layout, "pip_cards", drop_the_pips)
    out = dry(kit_docs, tmp_path / "b", monkeypatch, follow=(False, True), jpeg=icc)
    assert not any(r.get("slot") == "s2" for r in out["lut_grades_drawn"]) and not any(r["code"] == "lut_picture_profile" for r in out.get("advice") or [])
    assert "assets/s2" not in " ".join(out["ffmpeg_argv"]) and "assets/s2.png" in " ".join(kept["ffmpeg_argv"])
