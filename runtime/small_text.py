#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Text too small on a post's image, told on the card of the run that made it (package S6). It only tells: it holds nothing and changes no review.

The image is made from an HTML file beside it (same folder, same name). The smallest `font-size` written in `px` in that file's `<style>` elements, its
`style=` attributes and the stylesheets it links is compared with the smallest size the project takes: the key "small_text_px"
of runtime.json (absent: 1/30 of the image's width; a whole number: that many px; false: nothing is told). No size found, no HTML, or an image whose
width cannot be read: nothing is told. A stylesheet is read when its path, `..` worked out, stays in the results folder of the
image's week (docs/design/results/social-<week>/); for an image kept elsewhere, in the image's own folder. An enlarged page is not judged, since its px are not the image's: nothing is told when a style has `zoom` or
`scale(`, or when the image is wider than the widest `width` in px of its styles and no number of px in them is the image's width (a frame written
as a custom property, `--w:1080px`, has that number). A size in another unit, a `font` shorthand and the attributes of an SVG are not read.

The images looked at are those the request's `attach-image` step will take, and only when the run returned a file of that week (or one of those images):
after one image is made again, the others are still told of. An image of a task no `attach-image` step waits for is not looked at.

  notice(project, setting, tasks, task_id, returned)   [{"path", "found", "wanted"}], [] when there is nothing to tell

It reads only regular files inside the project, with no link and no `..` on the way, and writes nothing. A file it cannot read says nothing and never
stops the result of the run. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import posixpath
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lab  # noqa: E402  (the same folder: readable)
import step_attach_image as attach  # noqa: E402  (the week's images and an image's pixel size, as the step reads them)

SHARE = 30      # with no setting, no text is under 1/SHARE of the image's width
# The files are a run's own words and are read under the project's write lock, so every bound here is on time: each pattern is linear in its text.
TEXT_MAX = 512 * 1024
SHEETS_MAX = 10
IMAGES_MAX = attach.POSTS_MAX
HEADER_MAX = 512 * 1024      # the width of an image is in its first bytes; a JPEG's may come after its metadata
TYPES = {".png": "png", ".jpg": "jpg", ".jpeg": "jpg", ".gif": "gif"}
COMMENT = re.compile(r"/\*.*?(?:\*/|\Z)", re.S)      # an unclosed one runs to the end, as a browser reads it
PX = r"\s*:\s*([0-9]{1,6}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})px"      # the digits are bounded, so that a long row of them is left at once
SIZE = re.compile(r"(?<![-\w])font-size" + PX, re.I)      # not a custom property such as --title-font-size
WIDTH = re.compile(r"(?<![-\w])width" + PX, re.I)
ANY_PX = re.compile(r"(?<![\w.])([0-9]{1,6})px", re.I)
ENLARGED = re.compile(r"(?<![-\w])(?:zoom\s*:|scale(?:x|y|3d)?\()", re.I)
HREF = re.compile(r"[A-Za-z0-9._/-]+\.css")      # a path alone: no scheme, no percent sign, no backslash
HREF_MAX = 500
WEEK_FOLDER = re.compile(r"docs/design/results/social-[0-9]{4}-W[0-9]{2}/")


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
            self.sheets.append(found.get("href") or "")

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.styles.append(data)


def _read(project: str, rel: str, limit: int):
    """The first `limit` + 1 bytes of a regular file inside the project, else None."""
    if not lab.readable(project, rel):
        return None
    try:
        with open(os.path.join(project, *rel.split("/")), "rb") as f:
            return f.read(limit + 1)
    except OSError:
        return None


def _text(project: str, rel: str) -> str:
    data = _read(project, rel, TEXT_MAX)
    return "" if data is None or len(data) > TEXT_MAX else data.decode("utf-8", errors="replace")


def _width(project: str, image: str):
    """The pixel width of the image, or None when it cannot be read."""
    data = _read(project, image, HEADER_MAX)
    kind = TYPES.get(os.path.splitext(image)[1].lower())
    size = attach.pixel_size(kind, data) if data is not None and kind else None
    return size[0] if size else None


def _sheets(image: str, hrefs: list) -> list:
    """The paths of the project the linked stylesheets name, for those that may be read: at most SHEETS_MAX."""
    folder = image.rsplit("/", 1)[0]
    week = WEEK_FOLDER.match(image)
    out = {}
    for href in hrefs:
        name = href[:HREF_MAX + 1].split("?")[0].split("#")[0]
        if len(href) > HREF_MAX or name.startswith("/") or not HREF.fullmatch(name):
            continue
        path = posixpath.normpath(f"{folder}/{name}")
        if path.startswith(week.group(0)) if week else posixpath.dirname(path) == folder:
            out[path] = None
    return list(out)[:SHEETS_MAX]


def smallest(project: str, image: str, width, kept: dict):
    """The smallest font size in px of the HTML beside `image` (a path of the project), or None when none is found or the page is enlarged. `width` is the image's in
    pixels, or None; `kept` holds the stylesheets already read."""
    folder, name = image.rsplit("/", 1)
    page = _Page()
    page.feed(_text(project, f"{folder}/{os.path.splitext(name)[0]}.html"))
    sheets = _sheets(image, page.sheets)
    for sheet in sheets:
        if sheet not in kept:
            kept[sheet] = _text(project, sheet)
    texts = [COMMENT.sub(" ", text) for text in page.styles + [kept[sheet] for sheet in sheets]]
    if any(ENLARGED.search(text) for text in texts):
        return None
    widest = max((float(found) for text in texts for found in WIDTH.findall(text)), default=None)
    if widest is not None and width is not None and width > widest and not any(int(found) == width for text in texts for found in ANY_PX.findall(text)):
        return None
    sizes = [float(found) for text in texts for found in SIZE.findall(text)]
    return min((size for size in sizes if size > 0), default=None)      # 0 hides a text: it is not a small one


def _wanted(setting, width):
    if width is None:      # an image that cannot be read: nothing is said, whatever the setting
        return None
    if setting is not None:
        return setting
    return round(width / SHARE, 2)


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
    return [path for paths in attach.week_images(_text(project, results), week).values() for path in attach.newest(paths)][:IMAGES_MAX]


def notice(project: str, setting, tasks: list, task_id: int, returned: list) -> list:
    """[{"path", "found", "wanted"}] for the images with text under the project's smallest size. `tasks` are those of the request, `returned`
    what the run returned ({"path", ...}); `setting` is the key "small_text_px" as runtime/project_config.py loads it."""
    if setting is False:
        return []
    paths = {item["path"] for item in returned}
    out, seen, kept = [], set(), {}
    for task in tasks:
        if task.get("step_kind") != "attach-image" or task_id not in (task.get("depends_on") or []):
            continue
        for image in _images(project, task.get("step_args") or {}, paths):
            if image in seen or "/" not in image:
                continue
            seen.add(image)
            try:
                width = _width(project, image)
                found = smallest(project, image, width, kept)
                wanted = None if found is None else _wanted(setting, width)
            except Exception as e:      # a notice never stops the result of a run
                print(f"small text: {image} not looked at ({type(e).__name__})", file=sys.stderr)
                continue
            if wanted is not None and found < wanted:
                out.append({"path": image, "found": int(found) if found == int(found) else found,
                            "wanted": int(wanted) if wanted == int(wanted) else wanted})
    return out
