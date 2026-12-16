"""The looks (VQ-P10a): a 3D cube and a vignette mask for each look of the presets' `lut_grades`, written as files in the job's work folder.

Source: the HyperFrames registry, `heygen-com/hyperframes` at commit `ca7744fd14c3d2ac246f9ddfa6e3e2c6af0df9ef`:
  - `packages/core/src/colorGradingBake.ts` (`applyPrimaryGrade`, the bake of a cube);
  - `packages/core/src/runtime/colorGrading.ts` (the vignette stage);
  - `packages/core/src/colorGrading.ts` and `registry/components/grade-split-reveal/grade-split-reveal.html` (the looks);
  - `packages/parsers/src/colorGradingContract.ts` (the ranges).
Licence: Apache License 2.0, "Copyright 2026 HeyGen, Inc."; the text is `hf-runtime/LICENSE-registry-Apache-2.0.txt`.
Changes: ported to Python by openhora on 2026-12-14; the vignette is a mask PNG multiplied after the cube, on the speaker's shot only, because the bake
cannot hold a spatial stage; grain is left out; tonal wheels, curves, secondaries and output LUTs are not ported, since no look uses them; out-of-range
values are refused (`_edl.check_lut_grade_config`), not clamped.

Standard library only. Every function is a port in doubles: the order of each sum and product is the source's, and is never rearranged.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import struct
import zlib
from decimal import ROUND_HALF_UP, Decimal

KEYS = ("exposure", "contrast", "highlights", "shadows", "whites", "blacks", "temperature", "tint", "vibrance", "saturation")
LUMA = (0.2126, 0.7152, 0.0722)
ROUNDNESS = 0.0
NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")
CUBE_FILE = re.compile(r"lut_[a-z][a-z0-9-]{0,31}\.cube")      # the one name of a cube a filter graph may carry
STORED_MAX = 65535


def clamp(v, lo, hi):
    return min(hi, max(lo, v))      # `lo` first, so that -0.0 becomes 0.0


def mix(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, v):
    t = clamp((v - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def luma(c):
    return LUMA[0] * c[0] + LUMA[1] * c[1] + LUMA[2] * c[2]


def toward(c, base, amt):
    return [mix(base, v, amt) for v in c]


def primary(rgb, a):
    """The primary grade of one colour (`applyPrimaryGrade`): exposure, shadows and highlights, black and white points, temperature and tint, contrast,
    vibrance (skin-protected) and saturation."""
    gain = 2.0 ** a["exposure"]
    c = [v * gain for v in rgb]
    y = luma(c)
    lift = a["shadows"] * 0.35 * (1 - smoothstep(0, 0.65, y)) + a["highlights"] * 0.35 * smoothstep(0.35, 1, y)
    bp = clamp(a["blacks"] * 0.18, -0.18, 0.18)
    wp = clamp(1 - a["whites"] * 0.18, 0.82, 1.18)
    rng = max(wp - bp, 0.2)
    c = [(v + lift - bp) / rng for v in c]
    t, ti = a["temperature"], a["tint"]
    c[0] += t * 0.08 + ti * 0.04
    c[2] -= t * 0.08 - ti * 0.04
    c[1] -= ti * 0.08
    k = max(0.0, 1 + a["contrast"])
    c = [(v - 0.5) * k + 0.5 for v in c]
    sl = luma(c)
    cs = clamp(max(c) - min(c), 0, 1)
    skin = smoothstep(0.02, 0.18, c[0] - c[1]) * smoothstep(0, 0.16, c[1] - c[2]) * smoothstep(0.18, 0.82, sl)
    w = (1 - cs * 0.72) * mix(1, 0.55, skin)
    c = toward(c, sl, max(0.0, 1 + a["vibrance"] * w))
    c = toward(c, sl, max(0.0, 1 + a["saturation"]))
    return c


def grade(rgb, adjust, intensity):
    c = [clamp(v, 0, 1) for v in primary(rgb, adjust)]
    c = [mix(i, v, intensity) for i, v in zip(rgb, c)]
    return [clamp(v, 0, 1) for v in c]


def fmt6(x) -> str:
    """JavaScript's `toFixed(6)` on a value that is never negative (`str(Decimal)` would give `0E-6`)."""
    return format(Decimal(x).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP), "f")


def cube_bytes(look: dict, size) -> bytes:
    """The `.cube` text of a look at `size` points a side: the header, then blue outermost, red fastest."""
    if not isinstance(size, int) or isinstance(size, bool) or not 2 <= size <= 256:
        raise ValueError("size")
    lines = ["LUT_3D_SIZE %d" % size, "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    top = size - 1
    adjust, intensity = look["adjust"], look["intensity"]
    for b in range(size):
        for g in range(size):
            for r in range(size):
                out = grade([r / top, g / top, b / top], adjust, intensity)
                lines.append("%s %s %s" % (fmt6(out[0]), fmt6(out[1]), fmt6(out[2])))
    return ("\n".join(lines) + "\n").encode("ascii")


def mask_rows(vignette: dict, width: int, height: int):
    """The shader's vignette at the pixel centres: one `bytearray` of `width` factor bytes (0 to 255) for each of `height` rows."""
    amount = clamp(vignette["amount"], 0, 1)
    p = mix(8, 1.8, clamp(ROUNDNESS * 0.5 + 0.5, 0, 1))
    mid = mix(0.22, 1.08, vignette["midpoint"])
    fea = mix(0.08, 0.72, vignette["feather"])
    sx, sy = (width / height, 1) if width > height else (1, height / width)
    xp = [(abs(((x + 0.5) / width - 0.5) * 2) * sx) ** p for x in range(width)]
    yp = [(abs(((y + 0.5) / height - 0.5) * 2) * sy) ** p for y in range(height)]
    inv = 1 / p
    for y in range(height):
        row = bytearray(width)
        uy = yp[y]
        for x in range(width):
            d = (xp[x] + uy) ** inv
            m = smoothstep(mid, mid + fea, d)
            factor = 1 - m * amount * 0.75
            row[x] = max(0, min(255, int(math.floor(factor * 255 + 0.5))))
        yield row


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def mask_png(vignette: dict, width: int, height: int) -> bytes:
    """The mask as an RGB PNG (colour type 2, 8 bits; each byte written three times, so that the conversion to planar RGB is a plain reordering). The
    encoding is by hand (a stored zlib stream), so the bytes do not depend on the zlib version."""
    raw = bytearray()
    for row in mask_rows(vignette, width, height):
        line = bytearray(1 + 3 * width)
        line[1::3] = row
        line[2::3] = row
        line[3::3] = row
        raw += line
    raw = bytes(raw)
    blocks = [raw[i:i + STORED_MAX] for i in range(0, len(raw), STORED_MAX)] or [b""]
    z = bytearray(b"\x78\x01")
    for k, blk in enumerate(blocks):
        z += struct.pack("<BHH", 1 if k == len(blocks) - 1 else 0, len(blk), len(blk) ^ 0xFFFF) + blk
    z += struct.pack(">I", zlib.adler32(raw) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + _chunk(b"IDAT", bytes(z)) + _chunk(b"IEND", b"")


def cube_name(look_id: str) -> str:
    if not isinstance(look_id, str) or not NAME.fullmatch(look_id):
        raise ValueError("look")
    return "lut_%s.cube" % look_id


def mask_name(look_id: str, w: int, h: int) -> str:
    if not isinstance(look_id, str) or not NAME.fullmatch(look_id):
        raise ValueError("look")
    return "lut_%s_%dx%d.png" % (look_id, w, h)


def _write(folder: str, name: str, data: bytes) -> str:
    fd = os.open(os.path.join(folder, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return hashlib.sha256(data).hexdigest()


def write_files(folder: str, cfg: dict, looks, size: tuple, masked) -> dict:
    """Write the cube of each look of `looks` and the mask (at `size`, a (w, h) pair) of each look of `masked` into `folder`; {name: sha256}."""
    out = {}
    for look in sorted(looks):
        out[cube_name(look)] = _write(folder, cube_name(look), cube_bytes(cfg["looks"][look], cfg["lut_size"]))
    for look in sorted(masked):
        vg = cfg["looks"][look].get("vignette")
        if vg:
            name = mask_name(look, size[0], size[1])
            out[name] = _write(folder, name, mask_png(vg, size[0], size[1]))
    return out
