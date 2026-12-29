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

An image that fails a limit is not attached and the post is not written. The limit is one closed word: `missing`, `bytes`, `type`,
`extension`, `unreadable`, `width` or `height`, with the number found and the number allowed where there is one. In the form with `posts`,
the step is done when every post was judged, and the result names each refusal: a refusal is a result, not a failure. In the week form a
refusal fails the step (below). A post file that is not there, or a link, fails the step.

The result: {"attached": [{"post", "image", "sha256"}], "refused": [{"post", "image", "limit", "found", "allowed"}], "text_only": [post]}.
`sha256` is the hash of the bytes judged; a week published by hand sends the image only when its bytes still have it (PB29).

Where the line goes: in the header of the content file (the lines above its first fenced block). An `- Image:` line already there is
replaced by the new one, any other `- Image:` line of the header is dropped, and when there is none the line is added after the header's
last non-blank line. Nothing else in the file changes.

The week form (PB23): `{"platform", "week"}` with `week` an ISO week `YYYY-Www`.
- At run time it reads the week's posts from the calendar: PB22's `week_document.week_rows`, the rows of that week whose status is `topic-approved` or `drafted` and that have a content file.
- It reads their images from `docs/design/results/social-<week>.md`.
- A post whose calendar row's `Material and source` cell says `text only` is text only.
- Any other post is an image post. Its image is the file named in the results document under `docs/design/results/social-<week>/`, at any depth, whose name without its extension is the post's content key, with an extension of `png`, `jpg`, `jpeg` or `gif`. When each of the post's files has a `round-<n>` folder, those of the highest round are kept (the design skill saves one folder for each round). None is the limit `missing`; more than one left is the limit `ambiguous`.
- When any image post has no image that can go out, the step fails `images_not_ready` before it writes anything. Its sentence names the calendar's rows by reason (no image, more than one, wrong size or type); the exact limit of each row is in the failure's `detail`, which is not stored. The person repairs the image, or writes `text only` in the row, and retries the task (EDGE-18: no card ever offers an image post without its image).
- A post that the step once marked `- Status: blocked (image <limit>)` goes back to `draft` when its image is attached, or when its row says `text only`; any other block stays. An `- Image:` line a `text only` post already has is left as it is: nothing tells a line this step wrote from one the person wrote.

The kind is `unattended`: a routine or a round may start it without the person, because it has no external effect. It reads files and writes only
its footprint (the posts it attaches an image to) through the engine's `write_file`, and reads only through the engine's `read_file`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import publish_document  # noqa: E402  (the post path rule and the content file's size, pure)
import steps  # noqa: E402
import topics_document  # noqa: E402  (the calendar's rows, pure)
import week_document  # noqa: E402  (the week's rows, pure)
import week_network  # noqa: E402  (the calendar's network line, the platform's image limits and the refusal's sentence)

KEYS = ("platform", "posts")
POST_KEYS = ("post", "image")
POSTS_MAX = 20
WEEK_KEYS = ("platform", "week")
WEEK_LABEL = re.compile(r"\d{4}-W(0[1-9]|[1-4]\d|5[0-3])")
RESULTS = "docs/design/results/social-{week}.md"
RESULTS_DIR = "docs/design/results/social-{week}/"
RESULTS_MAX = 256 * 1024
TEXT_ONLY = "text only"
WEEK_IMAGE = r"docs/design/results/social-{week}/(?:[A-Za-z0-9._-]+/)*([A-Za-z0-9._-]+)\.(png|jpe?g|gif)(?![A-Za-z0-9._/-])"
ROUND = re.compile(r"/round-([0-9]{1,9})(?=/)")
IMAGE_PATH = re.compile(r"docs/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
FENCE = re.compile(r"^```[\w-]*\s*$")
IMAGE_LINE = re.compile(r"^\s*-\s*Image:")
STEP = "attach"
LIMITS = ("missing", "ambiguous", "bytes", "type", "extension", "unreadable", "width", "height")      # the closed list; week_network.LIMIT_GROUPS says each in the sentence
OLD_BLOCK = re.compile(r"^(\s*-\s*Status:)\s*blocked \(image (?:%s)\)\s*$" % "|".join(LIMITS))      # what this step wrote before it refused the week
IMAGE_TYPES = ("png", "jpg", "gif")      # the types whose header this module can read


def check(args) -> dict:
    """The arguments of an attach-image, checked and normalised (the platform in lowercase)."""
    if not isinstance(args, dict) or set(args) not in (set(KEYS), set(WEEK_KEYS)):
        raise steps.StepFailure("bad_args", "args", "", "give the platform and the posts, or the platform and the week")
    platform = args.get("platform")
    if not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform.strip().lower()):
        raise steps.StepFailure("bad_args", "platform", "", "give the platform's name: lowercase letters, digits and hyphens")
    if set(args) == set(WEEK_KEYS):
        week = args["week"]
        if not isinstance(week, str) or not WEEK_LABEL.fullmatch(week):
            raise steps.StepFailure("bad_args", "week", "", "give the week as YYYY-Www")
        try:
            week_document.monday(week)
        except ValueError:
            raise steps.StepFailure("bad_args", "week", "", "give the week as YYYY-Www") from None
        return {"platform": platform.strip().lower(), "week": week}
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


def without_old_block(text: str) -> str:
    """The content text with the header's first `- Status:` line back to `draft`, when it is the block this step once wrote for an image;
    any other status, a person's `blocked` among them, stays."""
    lines = text.split("\n")
    end = next((i for i, line in enumerate(lines) if FENCE.match(line)), len(lines))
    for i in range(end):
        if re.match(r"^\s*-\s*Status:", lines[i]):
            lines[i] = OLD_BLOCK.sub(r"\1 draft", lines[i])
            break
    return "\n".join(lines)


def week_images(results_text: str, week: str) -> dict:
    """{stem: [paths]}: every image path the results document names under `docs/design/results/social-<week>/`, de-duplicated, in the order found,
    grouped by the file's name without its extension."""
    out = {}
    for found in re.finditer(WEEK_IMAGE.format(week=re.escape(week)), results_text):
        path = found.group(0)
        if not IMAGE_PATH.fullmatch(path) or any(p in (".", "..") for p in path.split("/")):
            continue
        paths = out.setdefault(found.group(1), [])
        if path not in paths:
            paths.append(path)
    return out


def newest(paths: list) -> list:
    """The paths of the highest round, when each of them has a `round-<n>` folder; else all of them, since nothing says which is newer."""
    rounds = [ROUND.search(path) for path in paths]
    if not paths or not all(rounds):
        return paths
    top = max(int(found.group(1)) for found in rounds)
    return [path for path, found in zip(paths, rounds) if int(found.group(1)) == top]


def _text_of(ctx: steps.Context, rel: str, limit: int, what: str):
    """The decoded text of a file of the project, or None when it is not there; StepFailure `<what>_not_text` for bytes that are not UTF-8."""
    try:
        raw = steps.read_file(ctx, rel, limit)
    except steps.StepFailure as e:
        if e.code == "missing":
            return None
        raise
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise steps.StepFailure(f"{what}_not_text", what, "", "") from None


def _week_posts(ctx: steps.Context) -> list:
    """[{"n", "post", "image" or None, "refusal" or None}] for the week's posts, in calendar order (the week form); `n` is the calendar's row."""
    args = ctx.args
    calendar = _text_of(ctx, topics_document.CALENDAR, publish_document.CONTENT_MAX, "calendar")
    if calendar is None:
        raise steps.StepFailure("calendar_missing", "calendar", "", "the plan's calendar is written by mkt-content-plan: run it first")
    week_network.check_network(ctx, calendar, args["platform"])
    try:
        posts, _missing = week_document.week_rows(calendar, week_document.monday(args["week"]))
        material = {s["n"]: s["material"] for s in topics_document.parse_calendar(calendar)["slots"]}
    except ValueError as e:
        if str(e) == "too_many_posts":
            raise steps.StepFailure("too_many_posts", "calendar", "", week_document.FIX_ROWS) from None
        raise steps.StepFailure("calendar_unreadable", "calendar", "", week_document.FIX_ROWS) from None
    results = _text_of(ctx, RESULTS.format(week=args["week"]), RESULTS_MAX, "results")
    images = week_images(results, args["week"]) if results is not None else {}
    out = []
    for post in posts:
        if TEXT_ONLY in (material.get(post["n"]) or "").lower():
            out.append({"n": post["n"], "post": post["content"], "image": None, "refusal": None})
            continue
        found = newest(images.get(post["key"], []))
        if not found:
            out.append({"n": post["n"], "post": post["content"], "image": None, "refusal": {"limit": "missing", "found": 0, "allowed": 1}})
        elif len(found) > 1:
            out.append({"n": post["n"], "post": post["content"], "image": None, "refusal": {"limit": "ambiguous", "found": len(found), "allowed": 1}})
        else:
            out.append({"n": post["n"], "post": post["content"], "image": found[0], "refusal": None})
    return out


def _read(ctx: steps.Context, rel: str, limit: int, what: str) -> bytes:
    try:
        return steps.read_file(ctx, rel, limit)
    except steps.StepFailure as e:
        code = {"missing": f"{what}_missing", "too_large": f"{what}_too_large"}.get(e.code, e.code)
        raise steps.StepFailure(code, what, "", "") from None


def _attach(ctx: steps.Context, state: dict) -> dict:
    attached, refused, text_only, pending, rows = [], [], [], [], []
    week_form = "week" in ctx.args
    items = _week_posts(ctx) if week_form else ctx.args["posts"]
    limits = None      # read only when a post has an image or a refusal: a week of text-only posts asks the platform for no image size
    if any(i["image"] is not None or i.get("refusal") for i in items):
        limits = week_network.limits(ctx, ctx.args["platform"])
    for item in items:
        post, image = item["post"], item["image"]
        if week_form and item["refusal"] is not None:     # no image, or two: the post is refused with no image to judge
            refused.append({"post": post, "image": None, **item["refusal"]})
            rows.append((item["n"], refused[-1]))
            continue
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
            pending.append((post, image, publish_document.sha(data)))
        else:
            entry = {"post": post, "image": image, "limit": why[0], "found": why[1], "allowed": why[2]}
            if why[3]:
                entry["applied"] = why[3]      # the key the size limit came from
            refused.append(entry)
            if week_form:
                rows.append((item["n"], entry))
    if week_form and rows:      # before the first write; numbers and closed words only, so nothing of a post enters a note
        raise week_network.images_not_ready(rows, sum(1 for i in items if i["image"] is not None or i["refusal"]))
    writes = []
    for post, image, digest in pending:        # every post file is read before one is written, so a missing one writes nothing
        raw = _read(ctx, post, publish_document.CONTENT_MAX, "post")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise steps.StepFailure("post_not_text", "post") from None
        changed = with_image_line(text, image)
        if week_form:
            changed = without_old_block(changed)
        if changed != text:
            writes.append((post, changed))
        attached.append({"post": post, "image": image, "sha256": digest})
    for post in text_only if week_form else []:      # a post that now goes without an image loses the block this step once wrote; nothing else of it changes
        text = _text_of(ctx, post, publish_document.CONTENT_MAX, "post")
        if text is not None and without_old_block(text) != text:
            writes.append((post, without_old_block(text)))
    for post, changed in writes:
        steps.write_file(ctx, post, changed.encode("utf-8"))
    return {"attached": attached, "refused": refused, "text_only": text_only}


def _check_posts_exist(ctx: steps.Context) -> None:
    for item in ctx.args["posts"]:
        if item["image"] is not None:
            _read(ctx, item["post"], publish_document.CONTENT_MAX, "post")


def _run(ctx: steps.Context, state: dict) -> dict:
    if "week" not in ctx.args:         # the week form reads what exists (_week_posts)
        _check_posts_exist(ctx)
    return _attach(ctx, state)


KIND = steps.register(steps.Kind(
    name="attach-image",
    order=(STEP,),
    executors={STEP: _run},
    footprint=lambda args: ("docs/marketing/content/<post>.md",) if "week" in args else
    tuple(sorted({p["post"] for p in args["posts"] if p["image"] is not None})),
    check=check,
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
