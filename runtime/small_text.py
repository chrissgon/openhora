#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Text too small on a post's image, told on the card of the run that made it (package S6). It only tells: it holds nothing and changes no review.

The image is made from an HTML file beside it (same folder, same name). The smallest `font-size` written in `px` in that file's `<style>` elements, its
`style=` attributes and the stylesheets of the same folder that it links is compared with the smallest size the project takes: the key "small_text_px"
of runtime.json (absent: 1/30 of the image's width; a whole number: that many px; false: nothing is told). No size found, no HTML, or an image whose
width cannot be read: nothing is told. A size in another unit, a `font` shorthand and the attributes of an SVG are not read.

The images looked at are those the request's `attach-image` step will take, and only when the run returned a file of that week (or one of those images):
after one image is made again, the others are still told of. An image of a task no `attach-image` step waits for is not looked at.

  notice(project, setting, tasks, task_id, returned)   [{"path", "found", "wanted"}], [] when there is nothing to tell

It reads only regular files inside the project, with no link and no `..` on the way, and writes nothing. A file it cannot read says nothing and never
stops the result of the run. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lab  # noqa: E402  (the same folder: readable)
import step_attach_image as attach  # noqa: E402  (the week's images and an image's pixel size, as the step reads them)

SHARE = 30      # with no setting, no text is under 1/SHARE of the image's width
TEXT_MAX = 2 * 1024 * 1024
IMAGE_MAX = 20 * 1024 * 1024
TYPES = {".png": "png", ".jpg": "jpg", ".jpeg": "jpg", ".gif": "gif"}
COMMENT = re.compile(r"/\*.*?\*/", re.S)
SIZE = re.compile(r"(?<![-\w])font-size\s*:\s*([0-9]*\.?[0-9]+)px", re.I)      # not a custom property such as --title-font-size
NAME = re.compile(r"(?:\./)?([A-Za-z0-9_-][A-Za-z0-9._-]*\.css)(?:[?#].*)?")      # a stylesheet of the same folder and no other


class _Page(HTMLParser):
    """The style texts and the stylesheets an HTML file names."""

    def __init__(self):
        super().__init__()
        self.styles, self.sheets, self._in_style = [], [], False

    def handle_starttag(self, tag, attrs):
        found = dict(attrs)
        self.styles.append(found.get("style") or "")
        self._in_style = tag == "style"
        if tag == "link" and "stylesheet" in (found.get("rel") or "").lower().split():
            name = NAME.fullmatch(found.get("href") or "")
            if name:
                self.sheets.append(name.group(1))

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.styles.append(data)


def _read(project: str, rel: str, limit: int):
    """The bytes of a regular file inside the project of at most `limit` bytes, else None."""
    if not lab.readable(project, rel):
        return None
    try:
        with open(os.path.join(project, *rel.split("/")), "rb") as f:
            data = f.read(limit + 1)
    except OSError:
        return None
    return data if len(data) <= limit else None


def _text(project: str, rel: str) -> str:
    data = _read(project, rel, TEXT_MAX)
    return "" if data is None else data.decode("utf-8", errors="replace")


def smallest(project: str, image: str):
    """The smallest font size in px of the HTML beside `image` (a path of the project), or None when none is found."""
    folder, name = image.rsplit("/", 1)
    page = _Page()
    page.feed(_text(project, f"{folder}/{os.path.splitext(name)[0]}.html"))
    texts = page.styles + [_text(project, f"{folder}/{sheet}") for sheet in dict.fromkeys(page.sheets)]
    sizes = [float(found) for text in texts for found in SIZE.findall(COMMENT.sub(" ", text))]
    return min((size for size in sizes if size > 0), default=None)      # 0 hides a text: it is not a small one


def _wanted(project: str, setting, image: str):
    if setting is not None:
        return setting
    data = _read(project, image, IMAGE_MAX)
    kind = TYPES.get(os.path.splitext(image)[1].lower())
    size = attach.pixel_size(kind, data) if data is not None and kind else None
    return round(size[0] / SHARE, 2) if size else None


def _images(project: str, args: dict, returned: set) -> list:
    """The images an attach-image step with `args` takes, when the run returned one of them or a file of their week; else []."""
    if "posts" in args:
        images = [post["image"] for post in args["posts"] if post.get("image")]
        return images if returned & set(images) else []
    week = args.get("week")
    if not isinstance(week, str) or not attach.WEEK_LABEL.fullmatch(week):
        return []
    results = attach.RESULTS.format(week=week)
    if not any(path == results or path.startswith(attach.RESULTS_DIR.format(week=week)) for path in returned):
        return []
    return [path for paths in attach.week_images(_text(project, results), week).values() for path in paths]


def notice(project: str, setting, tasks: list, task_id: int, returned: list) -> list:
    """[{"path", "found", "wanted"}] for the images with text under the project's smallest size. `tasks` are those of the request, `returned`
    what the run returned ({"path", ...}); `setting` is the key "small_text_px" as runtime/project_config.py loads it."""
    if setting is False:
        return []
    paths = {item["path"] for item in returned}
    out, seen = [], set()
    for task in tasks:
        if task.get("step_kind") != "attach-image" or task_id not in (task.get("depends_on") or []):
            continue
        for image in _images(project, task.get("step_args") or {}, paths):
            if image in seen or "/" not in image:
                continue
            seen.add(image)
            try:
                found = smallest(project, image)
                wanted = None if found is None else _wanted(project, setting, image)
            except Exception as e:      # a notice never stops the result of a run
                print(f"small text: {image} not looked at ({type(e).__name__})", file=sys.stderr)
                continue
            if wanted is not None and found < wanted:
                out.append({"path": image, "found": int(found) if found == int(found) else found,
                            "wanted": int(wanted) if wanted == int(wanted) else wanted})
    return out
