"""The audio part of the test kit of providers/stock/ (package VQ-P5-3a): generated mp3 and ogg bytes, planted source files for Freesound and for Openverse audio, and
sound answers in each library's shape. Every id, name and host is made up; nothing here touches a network."""
from __future__ import annotations

import stock_kit as kit
from stock_kit import API, CDN, Response

import freesound

AUDIO = "snd.stock.example"
FS_TABLE = {"creative commons 0": "cc0-1.0", "http://creativecommons.org/publicdomain/zero/1.0/": "cc0-1.0",
            "https://creativecommons.org/publicdomain/zero/1.0/": "cc0-1.0"}
OV_TABLE = {"by 4.0": "cc-by-4.0", "by 3.0": "cc-by-3.0", "cc0 1.0": "cc0-1.0", "pdm 1.0": "pdm-1.0"}
OGG_PATTERN = r"/previews/[0-9]+/[0-9]+_[0-9]+-hq\.ogg"
MP3_PATTERN = r"/previews/[0-9]+/[0-9]+_[0-9]+-hq\.mp3"


def mp3_id3(size=2048):
    """Bytes that begin as an MP3 with an ID3 tag does; nothing decodes them."""
    return b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x11" * size


def mp3_sync(size=2048):
    """Bytes that begin with an MPEG frame sync (11 set bits)."""
    return b"\xff\xfb\x90\x00" + b"\x22" * size


def ogg(size=2048):
    return b"OggS\x00\x02" + b"\x33" * size


def audio_response(body, kind="audio/ogg", **kw):
    return Response(200, body, {"Content-Type": kind}, **kw)


class CountingResponse(Response):
    """A response that counts the reads made on it, to prove that a refused download read none. The fake network serves a shallow copy of a response, so the count is
    kept in a list that the copy shares."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.counter = [0]

    @property
    def reads(self):
        return self.counter[0]

    def read(self, amount=None):
        self.counter[0] += 1
        return super().read(amount)


def freesound_source(**over):
    """A filled synthetic Freesound source file: audio kinds, the CC0 table, the warning, `.example` hosts."""
    base = dict(source="freesound", licence_tier="per-item", licence=None, licences=dict(FS_TABLE), secret="STOCK_FREESOUND_API_KEY", secret_in="header",
                api={"host": API, "search_image": None, "search_clip": None, "item_image": None, "item_clip": None,
                     "search_sfx": "/apiv2/search/", "search_music": "/apiv2/search/", "item_sfx": "/apiv2/sounds/{item}/", "item_music": "/apiv2/sounds/{item}/"},
                media_hosts=[AUDIO], redirect_hosts=[CDN],
                path_patterns={"preview": None, "image": None, "clip": None, "sfx": OGG_PATTERN, "music": OGG_PATTERN},
                rendition={"preview": None, "image": None, "clip": None, "sfx": "previews.preview-hq-ogg", "music": "previews.preview-hq-ogg"},
                credit_line="{title} by {author}, {licence}, via Freesound", kinds=["sfx", "music"], warning=freesound.TERMS_WARNING)
    base.update(over)
    return kit.source(**base)


def sound(n=1, seconds=3.5, licence="Creative Commons 0", author="Aster Lane", name="Soft click", host=AUDIO, ext="ogg"):
    """One Freesound answer item."""
    return {"id": n, "name": name, "username": author, "license": licence, "duration": seconds,
            "previews": {"preview-hq-ogg": "https://%s/previews/%d/%d_%d-hq.ogg" % (host, n, n, n), "preview-hq-mp3": "https://%s/previews/%d/%d_%d-hq.mp3" % (host, n, n, n)}}


def ov_audio_source(**over):
    """A filled synthetic Openverse source file with the audio slots switched on."""
    base = dict(source="openverse", licence_tier="per-item", licence=None, licences=dict(OV_TABLE), secret=None, secret_in="none", credit_line="credit line",
                kinds=["sfx", "music"],
                api={"host": API, "search_image": None, "search_clip": None, "item_image": None, "item_clip": None,
                     "search_sfx": "/v1/audio/", "search_music": "/v1/audio/", "item_sfx": "/v1/audio/{item}/", "item_music": "/v1/audio/{item}/"},
                media_hosts=[AUDIO], redirect_hosts=[],
                path_patterns={"preview": None, "image": None, "clip": None, "sfx": MP3_PATTERN, "music": MP3_PATTERN},
                rendition={"preview": None, "image": None, "clip": None, "sfx": "url", "music": "url"})
    base.update(over)
    return kit.source(**base)


def uid(n):
    return "bb000000-0000-4000-8000-%012d" % n


def ov_sound(n=1, millis=3500, licence="cc0", version="1.0", author="Aster Lane", host=AUDIO):
    """One Openverse audio answer item (`duration` in milliseconds)."""
    return {"id": uid(n), "title": "Soft click", "creator": author, "license": licence, "license_version": version, "duration": millis,
            "foreign_landing_url": "https://page.stock.example/sound/%d" % n, "url": "https://%s/previews/%d/%d_%d-hq.mp3" % (host, n, n, n)}
