#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["keyring==25.7.0"]
# ///
"""stock:media on Freesound: sound effects and music searched by words through the library's API (package VQ-P5-3a).

This file only says how to call Freesound and how to read its answer; the verbs, the caps, the licence rule, the cache and the refusals are the class's
(providers/stock/_stock.py). Every host, path, pattern, licence URL and rendition name comes from providers/stock/sources/freesound.json, which is committed with
nulls and filled by the maintainer's approval; every verb refuses (exit 3, `source_not_ready`) until it is filled.

Freesound's API terms make it free for non-commercial use only (read 2026-12-12). The source is kept, with a warning: the filled source file's `warning` must equal
TERMS_WARNING below (the class refuses a mismatch), and every search answer carries it. Using the sounds commercially is the person's own responsibility.

  --check --source-file F --today D            the source file ready and the key found (printed as where it was found, never the value)
  search --source-file F --today D --kind sfx|music --query Q [--count N] --out DIR
                                               one API call (or the cache); a candidate is its metadata only (an audio search downloads no preview)
  fetch --source-file F --today D --kind sfx|music --item ID --max-bytes B --out DIR
                                               one API call for the item (or the cache), then one download of the preview its answer names

The key is the secret named in the source file (read through providers/secrets/resolver.py) and goes in the `Authorization: Token <key>` header of the API call and
nowhere else: not in a download, an output, an error, the cache or a file. With a token the API serves previews only (`previews.preview-hq-ogg`); the original needs
OAuth2, which is out of scope. The search asks for `license:"Creative Commons 0"` as a first pass; the source file's licence table is the rule. No verb takes a URL.
Exit codes: 0 ok, 1 failed, 2 usage, 3 not configured. A 429 is `rate_limited` (60 requests a minute, 2000 a day). Standard library only.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _stock  # noqa: E402

SERVES = "stock:media"
SOURCE = "freesound"
SECRET = "STOCK_FREESOUND_API_KEY"      # the one secret this implementation reads; a source file that names another is refused (STOP 1 registers it)
VERBS = ("search", "fetch")
TERMS_WARNING = "Freesound's API is free for non-commercial use only; using its sounds commercially is your responsibility."
FIELDS = "id,name,username,license,duration,previews"
LICENCE_FILTER = 'license:"Creative Commons 0"'      # a first pass only: the source file's licence table decides
MAX_PAGE_SIZE = 18


def _id(value):
    """The item id as text, or None (the item is then dropped) when the answer holds no integer id."""
    return str(value) if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _length(kind):
    """The duration filter of a kind, from the class's floor: `duration:[0.1 TO 30]` for a sound effect, `duration:[20 TO 600]` for music."""
    low, high = _stock.FLOOR[kind]
    return "duration:[%s TO %s]" % (("%g" % low), ("%g" % high))


def auth(src, key):
    """(headers, extra query) that carry the key: `Authorization: Token <key>`, never the query."""
    return {"Authorization": "Token " + key}, {}


def search_request(src, kind, query, per_page):
    """(path, parameters) of one search: the licence filter and the kind's duration filter, the fields asked for and `per_page` results."""
    return src["api"]["search_" + kind], {"query": query, "filter": LICENCE_FILTER + " " + _length(kind), "fields": FIELDS,
                                          "page_size": str(min(per_page, MAX_PAGE_SIZE))}


def item_request(src, kind, item):
    """(path, parameters) of one item; the path template holds `{item}` once."""
    return src["api"]["item_" + kind].replace("{item}", item), {"fields": FIELDS}


def licence_key(sound):
    """The key of a sound's own licence in the source file's `licences` table: the licence text of the answer (a name or a URL), lower case; None when it states none."""
    own = sound.get("license")
    return own.strip().lower() if isinstance(own, str) and own.strip() else None


def _rendition(src, kind, sound):
    """The preview URL the source file names (`previews.preview-hq-ogg`: a dotted path into the sound), or None."""
    node = sound
    for part in src["rendition"][kind].split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return _stock.clean_url(node)      # a plain https URL: a query or a fragment drops the item (search) or is `host_refused` (fetch)


def _sound(src, kind, sound):
    seconds = sound.get("duration")
    try:
        seconds = float(seconds) if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) else None
    except OverflowError:      # an integer too large for a float: that item is dropped, the search goes on
        seconds = None
    return {"item": _id(sound.get("id")), "seconds": seconds, "author": sound.get("username"), "title": sound.get("name"),
            "page": None, "file_url": _rendition(src, kind, sound),
            "licence": _stock.map_licence(src["licences"], licence_key(sound))}


def read_search(src, kind, answer):
    """The raw candidates of a search answer (`results`); a shape the answer does not have gives none."""
    items = answer.get("results") if isinstance(answer, dict) else None
    return [_sound(src, kind, i) for i in items if isinstance(i, dict)] if isinstance(items, list) and kind in _stock.AUDIO_KINDS else []


def read_item(src, kind, answer):
    """The raw item of an item answer (the sound object itself), or None."""
    return _sound(src, kind, answer) if isinstance(answer, dict) and kind in _stock.AUDIO_KINDS else None


if __name__ == "__main__":
    sys.exit(_stock.run(sys.modules[__name__]))
