"""VQ-P10a: the looks' module (`_lut_grade`): the registry's bake test as data, the cubes and masks as frozen hashes, the names and the files. Offline,
standard library only; the values of the first test are the ones the registry's own test asserts (vitest `toBeCloseTo(x, 5)`)."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import zlib

import pytest

import renderer_kit as K  # noqa: F401
import _lut_grade as L
from _vocab import load_data

CFG = load_data()["lut_grades"]
ZERO = dict.fromkeys(L.KEYS, 0)


CUBE_SHA256 = {
    "warm-daylight": "9736e8e51a8ecebeeac491250f1e96767fe9ad509a418f3dfba1ad3b91dd1880",
    "clean-studio": "23217bec9557de293c175e86a590603544b854a72fa69a8426a1abba7143bcb5",
    "skin-soft": "ad4e2acb6066656a80ec63cda5408e4fa9a3df1566e471f6cee9be53693ab757",
    "soft-boost": "f9f0b6d8c4a0b5d2ff8f15444fb243d9ec52a7c337fb122aab15e6308724cb83",
    "bright-pop": "71234cb19673fc770cfce55983636894ee0779080f6a1d4433a2e4bc4783ed62",
    "deep-contrast": "51c228f6ff6016bb410e63cbed28d983be19dc02a6ae9e073ad59602ed20fbcc",
    "muted-editorial": "21243ad6eac0740d28ac0d1deaaa97805781cee84081cc970b72222135057121",
    "mono-clean": "0f8ef56c61e2e8a2778c86c3a2285f2654c2fbb84622ef9237f2d5b27749e78f",
    "warm-cinematic": "eafa8cee4bfbf6294c27df20451bd61b22a450e5a696dbd8ee64b4cb28dd524a",
    "cool-teal": "484567b56623b961b39361a9c71122f6165bac035d4e63b9fe2291ad8c274132",
    "bleach-bypass": "44acd982314f61aa0b62d8615fe17a71fab65ce916e10f18de6ee7c9992c7cac",
}

MASK_SHA256 = {
    "muted-editorial": {(1080, 1920): "fed9e86a9add25c986864cd7f7c4bea6ce20903a8e7d7b8cd166cb0d3fd29182", (540, 960): "7c7a90f22fd5a5ebce93ac3fe5e8bd6324fcd2a5c7443cb2464c18e9bb871d6c", "min": 236},
    "warm-cinematic": {(1080, 1920): "731e6dd25d5c50f17f6d007634e9bc8d2acbe28ac82c9046dadc1d43cb20e866", (540, 960): "09604ace1a6c20f1c79c08caa486bd33da4a7e92d47c47db7da9b6e3c62bacb5", "min": 198},
    "cool-teal": {(1080, 1920): "7c79a704a6b6e9a80acce055dc288508ebefd8260a34c9460a531aefd01a1c50", (540, 960): "98d1e36762dc41db371dd6c3409e1a619001d6c85e70ef2d19d9504bab12a354", "min": 190},
    "bleach-bypass": {(1080, 1920): "0bda9300a6d62171baec1dd16f5de5f592d616418a131f9adab664ce3cb41e9a", (540, 960): "71e525cb9a4669e27ffcd81bf8e0c0c7c7039096ec087782bc4246c925c97032", "min": 209},
}


def look(intensity=1, **adjust):
    return {"adjust": dict(ZERO, **adjust), "intensity": intensity}


def rows_of(data: bytes):
    lines = data.decode("ascii").split("\n")
    assert lines[-1] == ""
    return lines[:-1]


def at(lines, size, rgb):
    r, g, b = (round(v * (size - 1)) for v in rgb)
    return [float(v) for v in lines[3 + r + size * g + size * size * b].split()]


def test_a_cube_of_size_three_is_the_identity_in_the_order_red_fastest():
    lines = rows_of(L.cube_bytes(look(), 3))
    assert lines[:3] == ["LUT_3D_SIZE 3", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"] and len(lines) == 30
    assert lines[3] == "0.000000 0.000000 0.000000" and lines[4] == "0.500000 0.000000 0.000000"
    assert lines[6] == "0.000000 0.500000 0.000000" and lines[12] == "0.000000 0.000000 0.500000"


def test_a_cube_of_size_33_has_33_cubed_rows_and_the_size_of_the_doc():
    data = L.cube_bytes(CFG["looks"]["warm-cinematic"], 33)
    assert len(rows_of(data)) == 3 + 33 ** 3 and len(data) == 970348


@pytest.mark.parametrize("lk", [look(), look(intensity=0, exposure=1, saturation=-1)])
def test_an_identity_look_is_the_identity_within_1e_6_at_size_17(lk):
    lines = rows_of(L.cube_bytes(lk, 17))
    for k, row in enumerate(lines[3:]):
        r, g, b = k % 17, (k // 17) % 17, k // 289
        assert all(abs(float(v) - n / 16) < 1e-6 for v, n in zip(row.split(), (r, g, b)))


def close(got, want):
    assert len(got) == len(want) and all(abs(a - b) < 5e-6 for a, b in zip(got, want)), (got, want)


def smooth(t):
    return t * t * (3 - 2 * t)


def test_the_registrys_values_at_size_five():
    def run(inp, intensity=1, **adjust):
        return at(rows_of(L.cube_bytes(look(intensity, **adjust), 5)), 5, inp)
    close(run([.25, .25, .25], exposure=1), [.5, .5, .5])
    close(run([.75, .25, 0], exposure=1), [1, .5, 0])
    close(run([.25, .75, .5], contrast=.5), [.125, .875, .5])
    close(run([.5, .5, .5], temperature=.5), [.54, .5, .46])
    close(run([.5, .5, .5], tint=.5), [.52, .46, .52])
    close(run([1, 0, 0], saturation=-1), [.2126] * 3)
    close(run([.5, .5, .5], whites=.5), [.5 / .91] * 3)
    t = .25 / .65
    close(run([.25, .25, .25], shadows=.5), [.25 + .35 * .5 * (1 - smooth(t))] * 3)
    lum = .2126 * .5 + .7152 * .25 + .0722 * .25
    close(run([.5, .25, .25], vibrance=1), [lum + (v - lum) * (1 + (1 - .25 * .72)) for v in (.5, .25, .25)])
    close(run([.25, .5, .75], intensity=.5, exposure=1), [.375, .75, .875])


@pytest.mark.parametrize("size", [1, 257, 2.5, True])
def test_a_size_outside_two_to_256_or_not_an_int_is_refused(size):
    with pytest.raises(ValueError):
        L.cube_bytes(look(), size)


@pytest.mark.parametrize("name", sorted(CUBE_SHA256))
def test_each_cube_is_deterministic_and_equals_its_golden(name):
    a = L.cube_bytes(CFG["looks"][name], CFG["lut_size"])
    assert a == L.cube_bytes(CFG["looks"][name], CFG["lut_size"]) and hashlib.sha256(a).hexdigest() == CUBE_SHA256[name]
    for row in rows_of(a)[3:]:
        assert "-" not in row and all(len(v) == 8 and v[1] == "." and v.replace(".", "").isdigit() for v in row.split())


def png_rows(data: bytes):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, chunks = 8, []
    while pos < len(data):
        n = int.from_bytes(data[pos:pos + 4], "big")
        kind, body, crc = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n], data[pos + 8 + n:pos + 12 + n]
        assert int.from_bytes(crc, "big") == zlib.crc32(kind + body)
        chunks.append((kind, body))
        pos += 12 + n
    assert [k for k, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    w, h = int.from_bytes(chunks[0][1][:4], "big"), int.from_bytes(chunks[0][1][4:8], "big")
    assert chunks[0][1][8:] == bytes([8, 2, 0, 0, 0])
    raw = zlib.decompress(chunks[1][1])
    assert len(raw) == h * (1 + 3 * w)
    return w, h, [raw[y * (1 + 3 * w):(y + 1) * (1 + 3 * w)] for y in range(h)]


@pytest.mark.parametrize("name", sorted(MASK_SHA256))
@pytest.mark.parametrize("size", [(1080, 1920), (540, 960)])
def test_each_mask_is_deterministic_rgb_symmetric_and_equals_its_golden(name, size):
    vg = CFG["looks"][name]["vignette"]
    data = L.mask_png(vg, *size)
    assert data == L.mask_png(vg, *size) and hashlib.sha256(data).hexdigest() == MASK_SHA256[name][size]
    w, h, rows = png_rows(data)
    assert (w, h) == size
    assert all(r[0] == 0 and r[1::3] == r[2::3] == r[3::3] for r in rows)
    grey = [r[1::3] for r in rows]
    assert grey[h // 2][w // 2] == 255 and grey[0][0] == grey[0][-1] == grey[-1][0] == grey[-1][-1] == MASK_SHA256[name]["min"] == min(min(r) for r in grey)
    assert all(r == r[::-1] for r in grey) and grey == grey[::-1]


def test_the_small_mask_is_computed_at_its_own_pixel_centres_not_resampled():
    vg = CFG["looks"]["cool-teal"]["vignette"]
    w, h, x, y = 540, 960, 37, 101
    ux, uy = abs(((x + .5) / w - .5) * 2), abs(((y + .5) / h - .5) * 2) * (h / w)
    p = 4.9
    d = (ux ** p + uy ** p) ** (1 / p)
    mid, fea = .22 + (1.08 - .22) * vg["midpoint"], .08 + (.72 - .08) * vg["feather"]
    t = min(1, max(0, (d - mid) / fea))
    want = int(__import__("math").floor((1 - t * t * (3 - 2 * t) * vg["amount"] * .75) * 255 + .5))
    assert png_rows(L.mask_png(vg, w, h))[2][y][1 + 3 * x] == want


@pytest.mark.parametrize("bad", ["../x", "A", "a b", "x.cube", "a" * 33, "", "1a"])
def test_the_names_refuse_what_is_not_a_look_id(bad):
    for fn in (lambda: L.cube_name(bad), lambda: L.mask_name(bad, 1, 2)):
        with pytest.raises(ValueError):
            fn()
    assert L.cube_name("warm-cinematic") == "lut_warm-cinematic.cube" and L.mask_name("cool-teal", 540, 960) == "lut_cool-teal_540x960.png"


def test_write_files_writes_0600_files_refuses_an_existing_one_and_returns_the_hashes(tmp_path):
    small = dict(CFG, lut_size=3)
    out = L.write_files(str(tmp_path), small, ["cool-teal", "mono-clean"], (16, 32), ["cool-teal"])
    assert sorted(out) == ["lut_cool-teal.cube", "lut_cool-teal_16x32.png", "lut_mono-clean.cube"]
    for name, sha in out.items():
        p = tmp_path / name
        assert stat.S_IMODE(p.stat().st_mode) == 0o600 and hashlib.sha256(p.read_bytes()).hexdigest() == sha
    with pytest.raises(FileExistsError):
        L.write_files(str(tmp_path), small, ["cool-teal"], (16, 32), [])
    assert not os.listdir(tmp_path) == []
