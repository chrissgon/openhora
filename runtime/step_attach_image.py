#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `attach-image`: name a checked image on a post's content file (package PB21). No model, no provider, no network.

The image of a week's post is made elsewhere (a design step writes it under `docs/design/results/social-<week>/`, or a photo is put in the
project) and the publishing skill reads it from the content file's header line `- Image: <path>` (skills/mkt-publish/SKILL.md). This kind
joins the two: for each post it is given with an image, it reads the image's bytes, checks them against the platform's data file
(`shared/references/platforms/<platform>.json`) and writes the image's project path on the post's `- Image:` line. One step, `attach`.

Arguments (checked when the task is planned, so the plan's hash covers exactly what will run):

  {"platform": "<platform>", "posts": [{"post": "docs/marketing/content/<name>.md", "image": "docs/<path to the image>" | null}, ...]}

`image` null is a text-only slot: its file is not read and not written, and it gets no `- Image:` line from this step. At most 20 posts,
each once.

Every limit is read from the platform's data file, never from this module: `media.max_bytes` (and, for a type that has one, that type's own positive `max_bytes`: the smaller of the two applies and a refusal names it in `applied`), `media.types` (each type's `magic_hex`, with
an optional `magic_offset`, and its `extensions`) and `media.post_image.width` and `.height`. A data file that lacks one of those keys
stops the step (`platform_key_missing`, the key named in the failure's field), so a platform that has not been given an image size
cannot attach an image. The type is judged by the file's bytes, and the pixel size is read from its header (PNG, JPEG and GIF headers are
parsed here, standard library only); the file's extension is never what decides the type. The one use of the extension is that it must be
one the detected type lists, because the publishing skill's payload builder refuses an image whose extension is not its type's.

An image that fails a limit is not attached and the post is not written; the result names the post, the image and the limit, for the
week's summary. The limit is one closed word: `missing`, `bytes`, `type`, `extension`, `unreadable`, `width` or `height`, with the number
found and the number allowed where there is one. The step itself is done when every post was judged: a refusal is a result, not a failure.
A post file that is not there, or a link, fails the step.

The result: {"attached": [{"post", "image"}], "refused": [{"post", "image", "limit", "found", "allowed"}], "text_only": [post]}.

Where the line goes: in the header of the content file (the lines above its first fenced block). An `- Image:` line already there is
replaced by the new one, any other `- Image:` line of the header is dropped, and when there is none the line is added after the header's
last non-blank line. Nothing else in the file changes.

The kind is `unattended`: a routine or a round may start it without the person, because it has no external effect. It reads files and writes only
its footprint (the posts it attaches an image to) through the engine's `write_file`, and reads only through the engine's `read_file`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import publish_document  # noqa: E402  (the post path rule and the content file's size, pure)
import steps  # noqa: E402

KEYS = ("platform", "posts")
POST_KEYS = ("post", "image")
POSTS_MAX = 20
IMAGE_PATH = re.compile(r"docs/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
FENCE = re.compile(r"^```[\w-]*\s*$")
IMAGE_LINE = re.compile(r"^\s*-\s*Image:")
DEFAULT_PLATFORMS = os.path.normpath(os.path.join(HERE, "..", "shared", "references", "platforms"))
DATA_MAX = 256 * 1024
TYPE_KEYS = ("name", "extensions", "magic_hex")
CONFIG_KEYS = ("media.max_bytes", "media.types", "media.post_image.width", "media.post_image.height")
STEP = "attach"
FIELD_OK = re.compile(r"[A-Za-z0-9_.\[\]-]{1,40}")
IMAGE_TYPES = ("png", "jpg", "gif")      # the types whose header this module can read


def check(args) -> dict:
    """The arguments of an attach-image, checked and normalised (the platform in lowercase)."""
    if not isinstance(args, dict) or set(args) != set(KEYS):
        raise steps.StepFailure("bad_args", "args", "", "give the platform and the posts")
    platform = args.get("platform")
    if not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform.strip().lower()):
        raise steps.StepFailure("bad_args", "platform", "", "give the platform's name: lowercase letters, digits and hyphens")
    posts = args.get("posts")
    if not isinstance(posts, list) or not 1 <= len(posts) <= POSTS_MAX:
        raise steps.StepFailure("bad_args", "posts", "", f"give from 1 to {POSTS_MAX} posts")
    out, seen = [], set()
    for item in posts:
        if not isinstance(item, dict) or set(item) != set(POST_KEYS):
            raise steps.StepFailure("bad_args", "posts", "", "each post is {\"post\": <path>, \"image\": <path> or null}")
        post, image = item["post"], item["image"]
        try:
            publish_document.content_key(post)
        except Exception:      # an EffectError of the document: the path is not a post's file
            raise steps.StepFailure("bad_args", "post", "", f"give a file {publish_document.CONTENT_DIR}<name>.md") from None
        if post in seen:
            raise steps.StepFailure("bad_args", "post", "", "each post is named once")
        seen.add(post)
        if image is not None and (not isinstance(image, str) or not IMAGE_PATH.fullmatch(image) or any(p in (".", "..") for p in image.split("/"))):
            raise steps.StepFailure("bad_args", "image", "", "give the image as a plain path under docs/, or null for a text-only post")
        out.append({"post": post, "image": image})
    return {"platform": platform.strip().lower(), "posts": out}


# --- the platform's data file ---------------------------------------------------------------------------------------------------


def _dig(data, dotted: str):
    """The value at a dotted key of the data file, or the marker MISSING."""
    node = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return MISSING
        node = node[part]
    return node


MISSING = object()


def _limits(ctx: steps.Context, platform: str) -> dict:
    """The image limits of the platform, read from its data file; StepFailure platform_unknown (no file) or platform_key_missing (the key in
    the failure's field)."""
    folder = ctx.services.get("platforms_dir") or DEFAULT_PLATFORMS
    path = os.path.join(folder, f"{platform}.json")
    try:
        with open(path, "rb") as f:
            raw = f.read(DATA_MAX + 1)
        if len(raw) > DATA_MAX:
            raise ValueError("too large")
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        raise steps.StepFailure("platform_unknown", "platform", "", "the platform has no readable data file in shared/references/platforms/") from None
    found = {}
    for key in CONFIG_KEYS:
        value = _dig(data, key)
        ok = value is not MISSING
        if key.endswith(("max_bytes", "width", "height")):
            ok = ok and isinstance(value, int) and not isinstance(value, bool) and value > 0
        else:
            ok = ok and isinstance(value, list) and bool(value) and all(
                isinstance(t, dict) and all(k in t for k in TYPE_KEYS) and isinstance(t["extensions"], list) and isinstance(t["magic_hex"], list)
                for t in value)
        if not ok:
            raise steps.StepFailure("platform_key_missing", key, "", f"the platform's data file needs a usable {key} to attach an image")
        found[key] = value
    for t in found["media.types"]:
        if "max_bytes" in t:
            value = t["max_bytes"]
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                name = str(t.get("name"))
                key = f"media.types[{name}].max_bytes"
                raise steps.StepFailure("platform_key_missing", key if FIELD_OK.fullmatch(key) else "media.types.max_bytes", "",
                                        "a type's own max_bytes is a positive integer")
    return {"max_bytes": found["media.max_bytes"], "types": found["media.types"],
            "width": found["media.post_image.width"], "height": found["media.post_image.height"]}


# --- the image's bytes ----------------------------------------------------------------------------------------------------------


def detect(data: bytes, types: list):
    """The type of the data file that the bytes start with (magic_hex at magic_offset), or None."""
    for t in types:
        offset = t.get("magic_offset", 0)
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            continue
        for magic in t["magic_hex"]:
            try:
                want = bytes.fromhex(magic)
            except (TypeError, ValueError):
                continue
            if want and data[offset:offset + len(want)] == want:
                return t
    return None


def pixel_size(name: str, data: bytes):
    """(width, height) read from the header of a PNG, a JPEG or a GIF; None when the header is cut short or the type is not one of these."""
    try:
        if name == "png":
            if data[12:16] != b"IHDR":
                return None
            return struct.unpack(">II", data[16:24])
        if name == "gif":
            return struct.unpack("<HH", data[6:10])
        if name == "jpg":
            return _jpeg_size(data)
    except struct.error:
        return None
    return None


def _jpeg_size(data: bytes):
    i, n = 2, len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker == 0xD9:
            return None
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        i += 2 + length
    return None


def applied(kind, limits: dict):
    """(the size limit that applies to an image of this type, the key it comes from): the smaller of `media.max_bytes` and the type's own
    `max_bytes` when it has one."""
    own = kind.get("max_bytes") if isinstance(kind, dict) else None
    if own is not None and own < limits["max_bytes"]:
        return own, f"media.types[{kind['name']}].max_bytes"
    return limits["max_bytes"], "media.max_bytes"


def read_cap(limits: dict) -> int:
    """The most bytes an image may have under any type this module reads: what is read before the type is known."""
    caps = [applied(t, limits)[0] for t in limits["types"] if str(t["name"]).lower() in IMAGE_TYPES]
    return max(caps) if caps else limits["max_bytes"]


def judge(rel: str, data: bytes, limits: dict):
    """None when the image passes, else (limit word, number found or None, number allowed or None, the key a bytes limit came from)."""
    kind = detect(data, limits["types"])
    if kind is None:
        return "type", None, None, None
    cap, key = applied(kind, limits)
    if len(data) > cap:
        return "bytes", len(data), cap, key
    suffix = os.path.splitext(rel)[1].lower()
    if suffix not in [e.lower() for e in kind["extensions"] if isinstance(e, str)]:
        return "extension", None, None, None
    size = pixel_size(str(kind["name"]).lower(), data)
    if size is None:
        return "unreadable", None, None, None
    if size[0] != limits["width"]:
        return "width", size[0], limits["width"], None
    if size[1] != limits["height"]:
        return "height", size[1], limits["height"], None
    return None


# --- the content file -----------------------------------------------------------------------------------------------------------


def with_image_line(text: str, image: str) -> str:
    """The content text with one `- Image: <image>` line in its header (the lines above the first fenced block)."""
    lines = text.split("\n")
    end = next((i for i, line in enumerate(lines) if FENCE.match(line)), len(lines))
    header = [line for line in lines[:end]]
    new = f"- Image: {image}"
    kept, placed = [], False
    for line in header:
        if IMAGE_LINE.match(line):
            if not placed:
                kept.append(new)
                placed = True
            continue
        kept.append(line)
    if not placed:
        last = max((i for i, line in enumerate(kept) if line.strip()), default=-1)
        kept.insert(last + 1, new)
    return "\n".join(kept + lines[end:])


def _read(ctx: steps.Context, rel: str, limit: int, what: str) -> bytes:
    try:
        return steps.read_file(ctx, rel, limit)
    except steps.StepFailure as e:
        code = {"missing": f"{what}_missing", "too_large": f"{what}_too_large"}.get(e.code, e.code)
        raise steps.StepFailure(code, what, "", "") from None


def _attach(ctx: steps.Context, state: dict) -> dict:
    limits = _limits(ctx, ctx.args["platform"])
    attached, refused, text_only, pending = [], [], [], []
    for item in ctx.args["posts"]:
        post, image = item["post"], item["image"]
        if image is None:
            text_only.append(post)
            continue
        try:
            data = steps.read_file(ctx, image, read_cap(limits))
            why = judge(image, data, limits)
        except steps.StepFailure as e:
            if e.code == "too_large":
                why = ("bytes", None, read_cap(limits), "media.max_bytes" if read_cap(limits) == limits["max_bytes"] else None)
            elif e.code == "missing":
                why = ("missing", None, None, None)
            else:
                raise
        if why is None:
            pending.append((post, image))
        else:
            entry = {"post": post, "image": image, "limit": why[0], "found": why[1], "allowed": why[2]}
            if why[3]:
                entry["applied"] = why[3]      # the key the size limit came from
            refused.append(entry)
    for post, image in pending:        # every post file is read before one is written, so a missing one writes nothing
        raw = _read(ctx, post, publish_document.CONTENT_MAX, "post")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise steps.StepFailure("post_not_text", "post") from None
        changed = with_image_line(text, image)
        if changed != text:
            steps.write_file(ctx, post, changed.encode("utf-8"))
        attached.append({"post": post, "image": image})
    return {"attached": attached, "refused": refused, "text_only": text_only}


def _check_posts_exist(ctx: steps.Context) -> None:
    for item in ctx.args["posts"]:
        if item["image"] is not None:
            _read(ctx, item["post"], publish_document.CONTENT_MAX, "post")


def _run(ctx: steps.Context, state: dict) -> dict:
    _check_posts_exist(ctx)
    return _attach(ctx, state)


KIND = steps.register(steps.Kind(
    name="attach-image",
    order=(STEP,),
    executors={STEP: _run},
    footprint=lambda args: tuple(sorted({p["post"] for p in args["posts"] if p["image"] is not None})),
    check=check,
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
