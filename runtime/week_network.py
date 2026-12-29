#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What the week's steps ask of the platform before anything is paid for (package week-network-line): `attach-image` and `prepare-week` import it, `topics-card` asks it as the service `week_platform`.

  check_network(ctx, calendar, platform)  the calendar's `- Network:` line names the platform asked for and no other known one (runtime/week_document.py `network_problem`), else
                                StepFailure `platform_differs`
  data_of(ctx, platform)        the platform's data file, else StepFailure `platform_unknown`
  limits(ctx, platform)         the image limits of that file, else StepFailure `platform_unknown` or `platform_key_missing`
  images_not_ready(rows, total) the StepFailure `images_not_ready` of `attach-image`: `rows` are (calendar row, {"limit", "found", "allowed"}) for the images that cannot go out, of
                                `total` posts that need one

Each failure carries the sentence a person reads (`next`) and its phrase (`said`), which runtime/refusal_note.py says in the person's language.

Standard library only, plus the step engine, the phrase table and runtime/week_document.py. Runs on Python 3.9: python3 runtime/week_network.py --help
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import phrases  # noqa: E402
import steps  # noqa: E402
import week_document  # noqa: E402

DEFAULT_PLATFORMS = os.path.normpath(os.path.join(HERE, "..", "shared", "references", "platforms"))
DATA_MAX = 256 * 1024
TYPE_KEYS = ("name", "extensions", "magic_hex")
CONFIG_KEYS = ("media.max_bytes", "media.types", "media.post_image.width", "media.post_image.height")
MISSING = object()
COLUMN = "Material and source"      # the calendar's heading as it is written, in every language
NOT_READY = "WEEK_IMAGES_NOT_READY"      # counts and the calendar's rows: nothing of a post
LIMIT_GROUPS = {"missing": "missing", "ambiguous": "several", "bytes": "wrong", "type": "wrong", "extension": "wrong", "unreadable": "wrong",
                "width": "wrong", "height": "wrong"}      # an image's limit (step_attach_image.LIMITS), and the part of the sentence that lists its row
OTHER, TWO, NO_IMAGES = "WEEK_NETWORK_OTHER", "WEEK_NETWORK_TWO", "WEEK_NETWORK_NO_IMAGES"


def _refusal(code: str, field: str, key: str, platform: str):
    return steps.StepFailure(code, field, "", phrases.en(key).format(platform=platform), said=(key, {"platform": platform}))


def images_not_ready(rows: list, total: int):
    values = {"count": str(len(rows)), "total": str(total), "column": COLUMN}
    for group in ("missing", "several", "wrong"):
        values[group] = ", ".join(str(n) for n, why in rows if LIMIT_GROUPS[why["limit"]] == group) or "-"
    detail = "; ".join(f"line {n}: {why['limit']}" + "".join(f", {key} {why[key]}" for key in ("found", "allowed") if why[key] is not None) for n, why in rows)
    return steps.StepFailure("images_not_ready", "image", "", phrases.en(NOT_READY).format(**values), detail=detail, said=(NOT_READY, values))


def _folder(ctx: steps.Context) -> str:
    return ctx.services.get("platforms_dir") or DEFAULT_PLATFORMS


def check_network(ctx: steps.Context, calendar: str, platform: str) -> None:
    try:
        names = week_document.platform_names(_folder(ctx))
    except OSError:
        names = set()
    problem = week_document.network_problem(calendar, platform, names)
    if problem is not None:
        raise _refusal("platform_differs", "platform", TWO if problem == "two" else OTHER, platform)


def _dig(data, dotted: str):
    """The value at a dotted key of the data file, or the marker MISSING."""
    for key in dotted.split("."):
        if not isinstance(data, dict) or key not in data:
            return MISSING
        data = data[key]
    return data


def data_of(ctx: steps.Context, platform: str) -> dict:
    """The platform's data file `<name>.json`, which the week's steps read for their limits; StepFailure platform_unknown when there is none."""
    path = os.path.join(_folder(ctx), f"{platform}.json")
    try:
        with open(path, "rb") as f:
            raw = f.read(DATA_MAX + 1)
        if len(raw) > DATA_MAX:
            raise ValueError("too large")
        return json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        raise _refusal("platform_unknown", "platform", NO_IMAGES, platform) from None


def limits(ctx: steps.Context, platform: str) -> dict:
    """The image limits of the platform, read from its data file; StepFailure platform_unknown (no file) or platform_key_missing (the key in
    the failure's field)."""
    data = data_of(ctx, platform)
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
            raise _refusal("platform_key_missing", key, NO_IMAGES, platform)
        found[key] = value
    for t in found["media.types"]:
        if "max_bytes" in t:
            value = t["max_bytes"]
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                name = str(t.get("name"))
                key = f"media.types[{name}].max_bytes"
                raise _refusal("platform_key_missing", key if steps.FIELD.fullmatch(key) else "media.types.max_bytes", NO_IMAGES, platform)
    return {"max_bytes": found["media.max_bytes"], "types": found["media.types"],
            "width": found["media.post_image.width"], "height": found["media.post_image.height"]}


class Platforms:
    """The service `week_platform` of the step engine: what a step with a gate asks before its approval opens (it imports no module of its own for that)."""

    def check(self, ctx: steps.Context, calendar: str, platform: str, images: bool) -> None:
        check_network(ctx, calendar, platform)
        if images:
            limits(ctx, platform)
        else:      # no image, and prepare-week still reads the text limits of the data file
            data_of(ctx, platform)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
