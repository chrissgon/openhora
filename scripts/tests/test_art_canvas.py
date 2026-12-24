"""Tests of scripts/art_canvas.py (package ART-EXPORT): the PNG decoder, the palette letters, the generated modules and the --check drift guard.
Offline.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_art_canvas.py
"""
from __future__ import annotations

import importlib.util
import shutil
import struct
import zlib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("art_canvas_under_test", REPO / "scripts" / "art_canvas.py")
art = importlib.util.module_from_spec(spec)
spec.loader.exec_module(art)

SIG = b"\x89PNG\r\n\x1a\n"


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def png(w, h, rows, filter=0, depth=8, ctype=6, inter=0, sig=SIG):
    """rows: h lists of w RGBA tuples."""
    stride = w * 4
    raw, prev = b"", bytearray(stride)
    for row in rows:
        line = bytearray(v for px in row for v in px)
        out = bytearray(stride)
        for x in range(stride):
            a = line[x - 4] if x >= 4 else 0
            b = prev[x]
            c = prev[x - 4] if x >= 4 else 0
            pred = (0, a, b, (a + b) // 2, paeth(a, b, c))[filter]
            out[x] = (line[x] - pred) & 255
        raw += bytes([filter]) + bytes(out)
        prev = line
    ihdr = struct.pack(">IIBBBBB", w, h, depth, ctype, 0, 0, inter)
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


PIXELS = [[(255, 0, 0, 255), (0, 0, 0, 0), (1, 2, 3, 128)], [(10, 20, 30, 255), (200, 100, 50, 255), (9, 9, 9, 255)]]


@pytest.mark.parametrize("ftype", [0, 1, 2, 3, 4])
def test_decode_reads_every_filter_type(ftype):
    w, h, rows = art.decode(png(3, 2, PIXELS, filter=ftype))
    assert (w, h) == (3, 2)
    assert rows == PIXELS


def test_decode_refuses_what_it_does_not_read():
    for bad in (png(3, 2, PIXELS, ctype=3), png(3, 2, PIXELS, depth=16), png(3, 2, PIXELS, inter=1), png(3, 2, PIXELS, sig=b"NOTAPNG!")):
        with pytest.raises(ValueError):
            art.decode(bad)


def test_letters_follow_first_appearance_across_frames_and_clear_is_a_dot():
    red, blue, clear = (255, 0, 0, 255), (0, 0, 255, 255), (0, 0, 0, 0)
    palette, rows = art.piece_rows([(2, 1, [[red, clear]]), (2, 1, [[blue, red]])])
    assert palette == {"a": "#ff0000", "b": "#0000ff"}
    assert rows == [["a."], ["ba"]]


def test_partial_alpha_is_written_with_its_alpha_byte():
    assert art.colour((1, 2, 3, 128)) == "#01020380"
    assert art.colour((1, 2, 3, 255)) == "#010203"


def test_a_piece_of_two_sizes_and_one_of_63_colours_are_refused():
    with pytest.raises(ValueError):
        art.piece_rows([(1, 1, [[(1, 1, 1, 255)]]), (2, 1, [[(1, 1, 1, 255), (2, 2, 2, 255)]])])
    many = [[(i, 0, 0, 255) for i in range(1, 64)]]
    with pytest.raises(ValueError):
        art.piece_rows([(63, 1, many)])
    ok = [[(i, 0, 0, 255) for i in range(1, 63)]]
    assert len(art.piece_rows([(62, 1, ok)])[0]) == 62


def test_check_finds_a_hand_edit_and_a_changed_png(tmp_path, capsys):
    src = REPO / "scripts" / "art_canvas"
    work = tmp_path / "art"
    shutil.copytree(src, work)
    out = tmp_path / "canvas"
    base = ["--manifest", str(work / "manifest.json"), "--out", str(out)]
    assert art.main(["--write", *base]) == 0
    assert art.main(["--check", *base]) == 0
    module = out / "lock.js"
    module.write_text(module.read_text(encoding="utf-8").replace("export const W = 11", "export const W = 12"), encoding="utf-8", newline="\n")
    assert art.main(["--check", *base]) == 1
    assert art.main(["--write", *base]) == 0
    assert art.main(["--check", *base]) == 0
    (out / "star.js").unlink()
    assert art.main(["--check", *base]) == 1
    assert art.main(["--write", *base]) == 0
    capsys.readouterr()
    target = work / "lock-f0a42d83.png"
    data = bytearray(target.read_bytes())
    data[-20] ^= 1
    target.write_bytes(bytes(data))
    assert art.main(["--check", *base]) == 1
    assert "sha256" in capsys.readouterr().err


def test_the_repository_modules_are_current():
    assert art.main(["--check"]) == 0
