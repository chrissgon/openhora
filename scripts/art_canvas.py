#!/usr/bin/env python3
"""Turns the maintainer's canvas PNGs into JavaScript modules that paint a PixelBuf (package ART-EXPORT).

The page never loads a PNG, so each piece of art is written as `PixelBuf.stamp` rows, one module per piece plus an index. The conversion is
deterministic: the PNGs and their manifest are committed in scripts/art_canvas/, and `--check` fails when a module differs from what they give.

Usage:
  python3 scripts/art_canvas.py --write   write interface/js/office/canvas/*.js from scripts/art_canvas/manifest.json and its PNGs
  python3 scripts/art_canvas.py --check   exit 1 when a written module differs from what the PNGs give, or a PNG's sha256 is not the manifest's
  python3 scripts/art_canvas.py --help

Options: --manifest <path> (default scripts/art_canvas/manifest.json), --out <dir> (default interface/js/office/canvas).
Exit codes: 0 fine, 1 a difference or a hash mismatch, 2 a PNG that cannot be read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
SIGNATURE = b"\x89PNG\r\n\x1a\n"

Pixel = tuple  # (r, g, b, a)


def decode(data: bytes):
    """Width, height and rows of RGBA pixels of an 8-bit RGBA non-interlaced PNG; ValueError for anything else."""
    if data[:8] != SIGNATURE:
        raise ValueError("not a PNG (bad signature)")
    pos, idat, header = 8, b"", None
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
            _, _, depth, ctype, _, _, inter = header
            if depth != 8:
                raise ValueError(f"bit depth {depth} is not read, only 8")
            if ctype != 6:
                raise ValueError(f"colour type {ctype} is not read, only 6 (RGBA)")
            if inter != 0:
                raise ValueError("an interlaced PNG is not read")
        elif kind == b"IDAT":
            idat += body
    if header is None:
        raise ValueError("no IHDR chunk")
    w, h = header[0], header[1]
    try:
        raw = zlib.decompress(idat)
    except zlib.error as exc:
        raise ValueError(f"the pixel data does not decompress: {exc}") from exc
    bpp, stride = 4, w * 4
    if len(raw) != h * (1 + stride):
        raise ValueError("the pixel data has the wrong length")
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        ftype = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ftype > 4:
            raise ValueError(f"filter type {ftype} is not known")
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ftype == 1:
                line[x] = (line[x] + a) & 255
            elif ftype == 2:
                line[x] = (line[x] + b) & 255
            elif ftype == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[k:k + 4]) for k in range(0, stride, 4)])
        prev = line
    return w, h, rows


def colour(px) -> str:
    """'#rrggbb' in lower case for an opaque pixel, '#rrggbbaa' otherwise."""
    r, g, b, a = px
    return f"#{r:02x}{g:02x}{b:02x}" + ("" if a == 255 else f"{a:02x}")


def piece_rows(frames):
    """One palette for all the frames of a piece: ({letter: colour}, [[row string per row] per frame])."""
    sizes = {(w, h) for w, h, _ in frames}
    if len(sizes) > 1:
        raise ValueError("the frames of a piece are not all the same size")
    letters: dict = {}
    out = []
    for _, _, rows in frames:
        text = []
        for row in rows:
            chars = []
            for px in row:
                if px[3] == 0:
                    chars.append(".")
                    continue
                if px not in letters:
                    if len(letters) >= len(LETTERS):
                        raise ValueError(f"a piece needs more than {len(LETTERS)} colours")
                    letters[px] = LETTERS[len(letters)]
                chars.append(letters[px])
            text.append("".join(chars))
        out.append(text)
    return {letter: colour(px) for px, letter in letters.items()}, out


def camel(name: str) -> str:
    head, *rest = name.split("-")
    return head + "".join(part.capitalize() for part in rest)


def module_text(piece: dict, palette, rows, w, h) -> str:
    frames = piece["frames"]
    notes = ",\n// ".join(f"{f['name']} (asset {f['asset']}, sha256 {f['sha256']})" for f in frames)
    names = ", ".join(json.dumps(f["name"]) for f in frames)
    pal = ", ".join(f"{letter}: {json.dumps(value)}" for letter, value in palette.items())
    blocks = []
    for frame in rows:
        lines = "".join(f"    {json.dumps(r)},\n" for r in frame)
        blocks.append(f"  Object.freeze([\n{lines}  ]),\n")
    return (
        "// @ts-check\n"
        "// Generated by scripts/art_canvas.py from scripts/art_canvas/manifest.json: do not edit by hand. Change the PNG and run\n"
        "// `python3 scripts/art_canvas.py --write`. The maintainer's own art, drawn on the design canvas (maintainer decisions 2026-12-21, items 3 and 5).\n"
        f"// Frames: {notes}.\n"
        'import { PixelBuf } from "../art/core/pixbuf.js";\n'
        "\n"
        f"export const W = {w};\n"
        f"export const H = {h};\n"
        "/** The frames' names, in frame order. */\n"
        f"export const FRAMES = Object.freeze([{names}]);\n"
        '/** The colour of each letter the rows use; "." is clear. */\n'
        f"export const PALETTE = Object.freeze({{ {pal} }});\n"
        "/** @type {ReadonlyArray<ReadonlyArray<string>>} */\n"
        "export const ROWS = Object.freeze([\n"
        + "".join(blocks)
        + "]);\n"
        "\n"
        "/**\n"
        " * Frame `frame` (0 to FRAMES.length - 1) as a new buffer of W by H.\n"
        " * @param {number} frame\n"
        " * @returns {PixelBuf}\n"
        " */\n"
        "export function paint(frame) {\n"
        "  const buf = new PixelBuf(W, H);\n"
        "  buf.stamp(ROWS[frame], 0, 0, PALETTE);\n"
        "  return buf;\n"
        "}\n"
    )


def index_text(pieces) -> str:
    imports = "".join(f'import * as {camel(p["name"])} from "./{p["name"]}.js";\n' for p in pieces)
    entries = "".join(
        f'  "{p["name"]}": {{ w: {camel(p["name"])}.W, h: {camel(p["name"])}.H, frames: {camel(p["name"])}.FRAMES, paint: {camel(p["name"])}.paint }},\n'
        for p in pieces
    )
    return (
        "// @ts-check\n"
        "// Generated by scripts/art_canvas.py from scripts/art_canvas/manifest.json: do not edit by hand. The canvas pieces by name.\n"
        + imports
        + "\n"
        '/** @typedef {{ w: number, h: number, frames: readonly string[], paint: (frame: number) => import("../art/core/pixbuf.js").PixelBuf }} CanvasPiece */\n'
        "\n"
        "/** @type {Readonly<Record<string, CanvasPiece>>} */\n"
        "export const CANVAS_PIECES = Object.freeze({\n"
        + entries
        + "});\n"
    )


def shown(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO))
    except ValueError:
        return str(path.resolve())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="art_canvas.py", description="Turn the canvas PNGs into modules that paint a PixelBuf.")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the modules")
    mode.add_argument("--check", action="store_true", help="fail when a module is not what the PNGs give")
    ap.add_argument("--manifest", default=str(REPO / "scripts" / "art_canvas" / "manifest.json"))
    ap.add_argument("--out", default=str(REPO / "interface" / "js" / "office" / "canvas"))
    args = ap.parse_args(argv)
    manifest = Path(args.manifest)
    out = Path(args.out)
    pieces = json.loads(manifest.read_text(encoding="utf-8"))["pieces"]
    texts: dict = {}
    for piece in pieces:
        frames = []
        for frame in piece["frames"]:
            path = manifest.parent / frame["file"]
            data = path.read_bytes()
            got = hashlib.sha256(data).hexdigest()
            if got != frame["sha256"]:
                print(f"art_canvas: {frame['file']}: sha256 {got}, the manifest says {frame['sha256']}", file=sys.stderr)
                return 1
            try:
                frames.append(decode(data))
            except ValueError as exc:
                print(f"art_canvas: {frame['file']}: {exc}", file=sys.stderr)
                return 2
        try:
            palette, rows = piece_rows(frames)
        except ValueError as exc:
            print(f"art_canvas: {piece['name']}: {exc}", file=sys.stderr)
            return 2
        texts[out / f"{piece['name']}.js"] = module_text(piece, palette, rows, frames[0][0], frames[0][1])
    texts[out / "index.js"] = index_text(pieces)
    if args.write:
        out.mkdir(parents=True, exist_ok=True)
        for path, text in texts.items():
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print(f"wrote {shown(path)}")
        return 0
    bad = 0
    for path, text in texts.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != text:
            print(f"art_canvas: {shown(path)} is not what the PNGs give; run python3 scripts/art_canvas.py --write", file=sys.stderr)
            bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main())
