"""The inputs the engine serves to a page: the allow-listed fonts (checked by hash) and the person's image assets (checked by their
header bytes), and the safe read every input goes through. A clip (V9b-5a) is told from a picture here by its first bytes; it is read and probed by the
ffmpeg engine's render (`_render`), which is the only place that draws one. No browser, no frames: the drawing engine (_frames) imports this file. Standard library only.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import struct

from _text import Refusal
from _vocab import HERE, SLOT_ID, read_json

FONT_MAGIC = {b"wOF2": ("woff2", "font/woff2"), b"wOFF": ("woff", "font/woff"), b"\x00\x01\x00\x00": ("ttf", "font/ttf"),
              b"OTTO": ("otf", "font/otf"), b"true": ("ttf", "font/ttf")}
FONT_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,47}")
# What `default` means for each role (PF-b1, B2 (a)): the three allow-listed files the retired HyperFrames engine drew for a theme that names no font, so a
# project that never chose a font keeps its look on the one engine. A folder whose allow-list lacks the id (a test folder) keeps the system default.
DEFAULT_FONT = {"display": "inter-800", "text": "inter-500", "mono": "jetbrains-mono-500"}


def read_regular(path: str, max_bytes: int, code: str, field: str) -> bytes:
    """A regular file's bytes, opened with O_NOFOLLOW (a symlink is refused) and read through that descriptor."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        raise Refusal(code, field) from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > max_bytes:
            raise Refusal(code, field)
        with os.fdopen(fd, "rb", closefd=False) as fh:
            data = fh.read(max_bytes + 1)
    finally:
        os.close(fd)
    if len(data) > max_bytes:
        raise Refusal(code, field)
    return data


# ---------------------------------------------------------------- fonts

def fonts_dir() -> str:
    """The allow-listed font folder. Another folder is honoured only in test mode (RENDERER_TEST=1)."""
    if os.environ.get("RENDERER_TEST") == "1" and os.environ.get("RENDERER_ASSETS_DIR"):
        return os.path.join(os.environ["RENDERER_ASSETS_DIR"], "fonts")
    return os.path.join(HERE, "assets", "fonts")


FONT_LICENCES = ("OFL-1.1", "Apache-2.0")
FONT_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
FONT_INTEGRITY = re.compile(r"sha512-[A-Za-z0-9+/]{86}==")


def font_allowlist(directory=None) -> dict:
    """{id: row} of the allow-list file. The conditions of a font (P2b, replacing VD6's one fixed set): each row has an id, a file (a plain name), the sha256 of
    that file, a weight and a `family`; a licence of OFL-1.1 or Apache-2.0 and its licence file, present in the folder; and a pinned source: the package, its
    exact version and its integrity (sha512). A row that fails one of them refuses the whole list, so no font outside the conditions is ever served."""
    directory = directory or fonts_dir()
    doc = read_json(os.path.join(directory, "allowlist.json"))
    rows = {}
    try:
        for row in doc["fonts"]:
            if not FONT_ID.fullmatch(row["id"]) or os.path.basename(row["file"]) != row["file"] or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) \
                    or not row.get("source") or row["id"] == "default" or row["id"] in rows:
                raise Refusal("bad_font_allowlist", "allowlist.json")
            lic = row.get("licence_file")
            if row.get("licence") not in FONT_LICENCES or not isinstance(lic, str) or not lic or os.path.basename(lic) != lic \
                    or not os.path.isfile(os.path.join(directory, lic)):
                raise Refusal("bad_font_allowlist", "allowlist.json")
            if not (isinstance(row.get("family"), str) and row["family"].strip()) or not (isinstance(row.get("package"), str) and row["package"]) \
                    or not FONT_VERSION.fullmatch(str(row.get("package_version"))) or not FONT_INTEGRITY.fullmatch(str(row.get("integrity"))):
                raise Refusal("bad_font_allowlist", "allowlist.json")
            rows[row["id"]] = row
    except (KeyError, TypeError):
        raise Refusal("bad_font_allowlist", "allowlist.json") from None
    return rows


def font_id_of(role: str, font_id) -> str:
    """The allow-list id a theme's font id stands for on this role: `default` is the role's DEFAULT_FONT (PF-b1, B2 (a)), any other id is itself."""
    return DEFAULT_FONT.get(role, font_id) if font_id == "default" else font_id


def load_fonts(theme_fonts: dict, allowlist: dict, max_bytes: int, directory=None) -> tuple:
    """Serve the fonts the theme names, each re-checked against its allow-listed sha256. Returns (serve, used) where
    used maps a role to the allow-list id or to `system default`. `default` is the role's DEFAULT_FONT when the allow-list holds it."""
    directory = directory or fonts_dir()
    serve, used = {}, {}
    for role, f in theme_fonts.items():
        font_id = font_id_of(role, f["id"])
        if f["id"] == "default" and font_id not in allowlist:
            used[role] = "system default"
            continue
        row = allowlist.get(font_id)
        if row is None:
            raise Refusal("font_not_allowed", role)
        data = read_regular(os.path.join(directory, row["file"]), max_bytes, "font_unreadable", role)
        if hashlib.sha256(data).hexdigest() != row["sha256"] or data[:4] not in FONT_MAGIC:
            raise Refusal("font_hash", role)
        ext, mime = FONT_MAGIC[data[:4]]
        serve["/fonts/%s.%s" % (role, ext)] = (data, mime)
        used[role] = row["id"]
    return serve, used


# ---------------------------------------------------------------- assets

def image_facts(data: bytes):
    """('png'|'jpg', width, height) from the header bytes, or None when the bytes are neither. An animated PNG is None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        pos = 8
        while pos + 8 <= len(data):
            length, kind = struct.unpack(">I4s", data[pos:pos + 8])
            if kind == b"acTL":
                return None
            if kind == b"IDAT":
                break
            pos += 12 + length
        return "png", w, h
    if data[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker = data[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return "jpg", w, h
            i += 2 + length
    return None


def _png_chunks(data: bytes):
    """(kind, body-start, length) of each chunk of a PNG up to its first IDAT (included), by its header bytes only; a truncated chunk ends the walk."""
    pos = 8
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        yield kind, pos + 8, length
        if kind == b"IDAT" or pos + 12 + length > len(data):
            return
        pos += 12 + length


def png_has_alpha(data: bytes) -> bool:
    """Whether a PNG has an alpha channel (colour type 4 or 6) or a `tRNS` chunk before its first IDAT (VQ-P10a). False for anything else, a JPEG included."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 26:
        return False
    if data[25] in (4, 6):
        return True
    return any(kind == b"tRNS" for kind, _, _ in _png_chunks(data))


def _orientation_field(data: bytes) -> tuple:
    """(value, offset): the EXIF orientation of a JPEG (1 to 8, else 1) and the offset of its two value bytes in `data` (None when there is no such field)."""
    if data[:3] != b"\xff\xd8\xff":
        return 1, None
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return 1, None
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker in (0xD9, 0xDA):
            return 1, None
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        body = data[i + 4:i + 2 + length]
        if marker == 0xE1 and body[:6] == b"Exif\x00\x00":
            value, at = _exif_orientation(body[6:])
            return value, None if at is None else i + 4 + 6 + at
        i += 2 + length
    return 1, None


def jpeg_orientation(data: bytes) -> int:
    """The EXIF orientation of a JPEG, 1 to 8 (VQ-P10a): the tag 0x0112 of the first IFD of the APP1 `Exif` segment, read by hand (standard library only). 1 when the JPEG
    has none or it is unreadable or out of range: a truncated segment never raises."""
    return _orientation_field(data)[0]


def jpeg_upright_copy(data: bytes) -> bytes:
    """`data` with its EXIF orientation set to 1 (two bytes of the value changed, in place), or `data` itself when it has none or says 1. The looks' pass turns a picture
    upright with its own filters, so the copy it reads must not ask a newer ffmpeg to turn it a second time (ffmpeg 6 and later do, whatever `-noautorotate` says)."""
    value, at = _orientation_field(data)
    if at is None or value == 1:
        return data
    return data[:at] + _orientation_one(data, at) + data[at + 2:]


def _orientation_one(data: bytes, at: int) -> bytes:
    """The two bytes of the value 1 in the byte order of the TIFF header that holds the field at `at`: the order is found by walking back to the header's `II` or `MM`."""
    i = data.rfind(b"Exif\x00\x00", 0, at)
    order = data[i + 6:i + 8]
    return b"\x01\x00" if order == b"II" else b"\x00\x01"


def _exif_orientation(tiff: bytes) -> tuple:
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return 1, None
    fmt = "<" if tiff[:2] == b"II" else ">"
    if struct.unpack(fmt + "H", tiff[2:4])[0] != 42:
        return 1, None
    ifd = struct.unpack(fmt + "I", tiff[4:8])[0]
    if ifd + 2 > len(tiff):
        return 1, None
    count = struct.unpack(fmt + "H", tiff[ifd:ifd + 2])[0]
    for k in range(count):
        at = ifd + 2 + 12 * k
        if at + 12 > len(tiff):
            return 1, None
        tag, kind, n = struct.unpack(fmt + "HHI", tiff[at:at + 8])
        if tag == 0x0112:
            value = struct.unpack(fmt + "H", tiff[at + 8:at + 10])[0] if kind == 3 and n == 1 else 1
            return (value, at + 8) if 1 <= value <= 8 and kind == 3 and n == 1 else (1, None)
    return 1, None


def picture_profile(data: bytes) -> bool:
    """Whether a picture carries a colour profile the browser would convert and the looks' ffmpeg pass does not (VQ-P10a): a JPEG with an APP2 `ICC_PROFILE` segment, or a PNG
    with an `iCCP`, `gAMA` or `cHRM` chunk before its first IDAT. A PNG `sRGB` chunk is not one."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return any(kind in (b"iCCP", b"gAMA", b"cHRM") for kind, _, _ in _png_chunks(data))
    if data[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 4 <= len(data):
            if data[i] != 0xFF:
                return False
            marker = data[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if marker in (0xD9, 0xDA):
                return False
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker == 0xE2 and data[i + 4:i + 16] == b"ICC_PROFILE\x00":
                return True
            i += 2 + length
    return False


def head_bytes(path: str, count: int = 64) -> bytes:
    """The first `count` bytes of a regular file (opened with O_NOFOLLOW), or b"" when it cannot be read: the type of a file is told from these, never from its name."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        return b""
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return b""
        return os.read(fd, count)
    finally:
        os.close(fd)


def split_clips(items: dict) -> tuple:
    """({slot: path} of the pictures, {slot: (path, demuxer)} of the clips): a file whose first bytes are an MP4 or MOV `ftyp` box or a WebM's EBML header is a clip."""
    import _media
    pictures, clips = {}, {}
    for slot, path in items.items():
        demuxer = _media.clip_container(head_bytes(path))
        if demuxer:
            clips[slot] = (path, demuxer)
        else:
            pictures[slot] = path
    return pictures, clips


def read_clip(slot: str, path: str, sha256s: dict, limits: dict) -> dict:
    """{kind: "clip", data, sha256, container} of one clip's bytes: a regular file within the byte cap, the hash checked against the one recorded at
    intake when given (`asset_hash`). The container must be an MP4 (`asset_type`): a render draws the one form `asset-sheet` writes."""
    import _media
    data = read_regular(path, limits["asset_max_bytes"], "asset_unreadable", slot)
    demuxer = _media.clip_container(data[:_media.SNIFF_BYTES])
    if demuxer != "mov":
        raise Refusal("asset_type", slot)
    digest = hashlib.sha256(data).hexdigest()
    if sha256s.get(slot) and sha256s[slot] != digest:
        raise Refusal("asset_hash", slot)
    return {"kind": "clip", "data": data, "sha256": digest, "container": demuxer}


def load_assets(items: dict, sha256s: dict, limits: dict) -> dict:
    """Image assets by slot id: {slot: {kind, width, height, data, sha256}}. Type by the header bytes (PNG or JPEG, never
    animated), dimensions bounded, size bounded, the hash checked against the one recorded at intake when given."""
    out = {}
    for slot, path in items.items():
        if not SLOT_ID.fullmatch(slot):
            raise Refusal("bad_slot", slot[:32])
        data = read_regular(path, limits["asset_max_bytes"], "asset_unreadable", slot)
        facts = image_facts(data)
        if facts is None:
            raise Refusal("asset_type", slot)
        kind, w, h = facts
        if not (1 <= w <= limits["asset_max_side"] and 1 <= h <= limits["asset_max_side"]) or w * h > limits["asset_max_pixels"]:
            raise Refusal("asset_dimensions", slot)
        digest = hashlib.sha256(data).hexdigest()
        if sha256s.get(slot) and sha256s[slot] != digest:
            raise Refusal("asset_hash", slot)
        out[slot] = {"kind": kind, "width": w, "height": h, "data": data, "sha256": digest}
    return out
