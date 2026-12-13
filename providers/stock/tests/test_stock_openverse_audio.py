"""stock:media on Openverse, audio kinds (VQ-P5-3a): `/v1/audio/`, the length in milliseconds, the licence table, and the committed file that refuses audio until the
maintainer fills it. A planted source file stands for the filled one; the network is the kit's fake."""
from __future__ import annotations

import json
import os
import urllib.parse
from pathlib import Path

import pytest
import stock_audio_kit as audio
import stock_kit as kit
from stock_audio_kit import AUDIO, audio_response, mp3_id3, ov_audio_source, ov_sound, uid
from stock_kit import API, Run, json_response

import _stock
import openverse

COMMITTED = Path(openverse.__file__).resolve().parent / "sources" / "openverse.json"
SEARCH = "/v1/audio/"


def make(tmp_path, monkeypatch, **over):
    return Run(tmp_path, monkeypatch, ov_audio_source(**over), impl=openverse, resolver=kit.FakeResolver({}))


def fresh(tmp_path, name):
    path = tmp_path / name
    path.mkdir()
    return path


def serve(r, sounds):
    r.net.add(API, SEARCH, json_response({"results": sounds}))
    return r


def query_of(request):
    return urllib.parse.parse_qs(urllib.parse.urlsplit("https://x" + request["target"]).query)


def test_the_committed_file_serves_pictures_effects_and_music(tmp_path, monkeypatch):
    data = json.loads(COMMITTED.read_text(encoding="utf-8"))
    assert data["kinds"] == ["image", "sfx", "music"] and set(data) == set(_stock.SOURCE_KEYS) | {"query_patterns"}
    assert data["api"]["search_sfx"] == "/v1/audio/" and data["api"]["item_sfx"] == "/v1/audio/{item}/" and data["rendition"]["sfx"] == "url"
    assert data["path_patterns"]["sfx"] == r"^/previews/[0-9]{1,7}/[0-9]{1,9}_[0-9]{1,9}-hq\.mp3$" and data["query_patterns"]["sfx"] is None
    assert data["api"]["search_music"] == "/v1/audio/" and data["api"]["item_music"] == "/v1/audio/{item}/" and data["rendition"]["music"] == "url"
    assert "prod-1.storage.jamendo.com" in data["media_hosts"] and "cdn.freesound.org" in data["media_hosts"] and data["path_patterns"]["music"] == "^/$"
    src = _stock.read_source(str(COMMITTED), "2026-11-11", "openverse", None)
    assert set(src["_patterns"]) == {"preview", "image", "sfx", "music"} and set(src["_queries"]) == {"music"}


FREESOUND = "cdn.freesound.org"
PREVIEWS = ["https://%s/previews/351/351256_2247456-hq.mp3" % FREESOUND, "https://%s/previews/60/60007_71257-hq.mp3" % FREESOUND]


def test_the_committed_file_allows_a_freesound_preview_and_refuses_the_look_alikes():
    src = _stock.read_source(str(COMMITTED), "2026-11-11", "openverse", None)
    for url in PREVIEWS:
        assert _stock.url_allowed(src, url, "sfx")
    for url in ("https://other.example/previews/60/60007_71257-hq.mp3",                 # the same path on another host
                "https://%s/previews/60/60007_71257-lq.mp3" % FREESOUND,                 # the low-quality file
                "https://%s/previews/60/60007_71257-hq.ogg" % FREESOUND,                 # another format
                PREVIEWS[1] + "?x=1",                                                    # a query
                PREVIEWS[1] + "#t=1",                                                    # a fragment
                "https://freesound.org/apiv2/sounds/60007/download/"):                   # alt_files: needs an account, not a media host
        assert not _stock.url_allowed(src, url, "sfx"), url


def test_with_the_committed_file_a_picture_search_still_works(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    monkeypatch.setitem(_stock.SEAMS, "sources", None)
    code, got = r.run("--check", source_file=str(COMMITTED), today="2026-11-11")
    assert code == 0 and got["kinds"] == ["image", "sfx", "music"]
    code, got = r.run("search", "--kind", "clip", "--query", "waves", "--out", r.out, source_file=str(COMMITTED), today="2026-11-11")
    assert code == 2 and got["code"] == "query_refused"           # a clip is not an audio slot: the old refusal stays


def test_a_sound_effect_is_searched_by_its_source_and_music_by_its_category_with_no_download(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1, 3500), ov_sound(2, 1250, licence="by", version="4.0")])
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and got["kind"] == "sfx" and got["requests"] == 1 and got["previews"] == 0 and os.listdir(r.out) == [] and r.net.count() == 1
    query = query_of(r.net.api_requests()[0])
    assert r.net.api_requests()[0]["target"].startswith(SEARCH + "?") and query["source"] == ["freesound"] and "category" not in query
    assert query["license"] == ["cc0,pdm,by"] and query["q"] == ["soft click"] and query["mature"] == ["false"]
    assert [(c["item"], c["seconds"], c["licence"]) for c in got["candidates"]] == [(uid(1), 3.5, "cc0-1.0"), (uid(2), 1.25, "cc-by-4.0")]
    assert set(got["candidates"][0]) == {"item", "kind", "seconds", "author", "title", "licence", "page"} and "warning" not in got
    r2 = serve(make(fresh(tmp_path, "m"), monkeypatch), [ov_sound(3, 90_000, licence="by", version="3.0")])
    code, got = r2.search("music", "calm piano", 3)
    query = query_of(r2.net.api_requests()[0])
    assert code == 0 and query["category"] == ["music"] and "source" not in query and got["candidates"][0]["seconds"] == 90.0


def test_the_duration_in_milliseconds_is_read_as_seconds_and_the_floor_filters(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1, 45_000), ov_sound(2, 30_000), ov_sound(3, 50), ov_sound(4, 100), ov_sound(5, "x"), ov_sound(6, None)])
    code, got = r.search("sfx", "soft click", 6)
    assert code == 0 and sorted(c["item"] for c in got["candidates"]) == [uid(2), uid(4)] and got["dropped"]["too_long"] == 1 and got["dropped"]["too_small"] == 3
    r = serve(make(fresh(tmp_path, "m"), monkeypatch), [ov_sound(1, 19_000), ov_sound(2, 20_000), ov_sound(3, 600_000), ov_sound(4, 601_000)])
    code, got = r.search("music", "calm piano", 6)
    assert code == 0 and sorted(c["item"] for c in got["candidates"]) == [uid(2), uid(3)] and got["dropped"]["too_small"] == 1 and got["dropped"]["too_long"] == 1


@pytest.mark.parametrize("licence,version,expected", [("cc0", "1.0", "cc0-1.0"), ("pdm", "1.0", "pdm-1.0"), ("by", "4.0", "cc-by-4.0"), ("by", "3.0", "cc-by-3.0"),
                                                      ("by", None, None), ("by", "", None), ("by-nc", "4.0", None), ("by-sa", "4.0", None), ("by-nd", "4.0", None),
                                                      ("by-nc-sa", "4.0", None), ("sampling+", "1.0", None), (None, "4.0", None)])
def test_each_audio_licence_is_mapped_or_dropped(tmp_path, monkeypatch, licence, version, expected):
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1, licence=licence, version=version)])
    code, got = r.search("sfx", "soft click", 3)
    if expected:
        assert [c["licence"] for c in got["candidates"]] == [expected]
    else:
        assert code == 0 and got["candidates"] == [] and got["dropped"]["licence"] == 1


def test_a_credit_licence_with_no_author_is_dropped_and_a_free_one_is_kept(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1, licence="by", version="4.0", author=None), ov_sound(2, author=None)])
    code, got = r.search("sfx", "soft click", 3)
    assert [c["item"] for c in got["candidates"]] == [uid(2)] and got["dropped"]["licence"] == 1


def test_a_file_on_a_host_or_path_outside_the_source_file_is_dropped(tmp_path, monkeypatch):
    odd = dict(ov_sound(3), url="https://%s/other/3.mp3" % AUDIO)
    query = dict(ov_sound(4), url="https://%s/previews/4/4_4-hq.mp3?x=1" % AUDIO)
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1), ov_sound(2, host="elsewhere.example"), odd, query, dict(ov_sound(5), url=None)])
    code, got = r.search("sfx", "soft click", 6)
    assert [c["item"] for c in got["candidates"]] == [uid(1)] and got["dropped"]["host"] == 4 and r.net.count("elsewhere.example") == 0


def test_fetch_downloads_the_one_file_the_answer_names_with_no_key_and_checks_its_signature(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    body = mp3_id3(3000)
    r.net.add(API, "/v1/audio/%s/" % uid(7), json_response(ov_sound(7, 4000, licence="by", version="4.0")))
    r.net.add(AUDIO, "/previews/7/7_7-hq.mp3", audio_response(body, "audio/mpeg"))
    code, got = r.fetch("sfx", uid(7), 5_000_000)
    assert code == 0 and got["file"] == "full-openverse-%s-sfx.mp3" % uid(7) and got["bytes"] == len(body) and got["licence"] == "cc-by-4.0" and got["seconds"] == 4.0
    assert [q["host"] for q in r.net.requests] == [API, AUDIO] and set(k.lower() for q in r.net.requests for k in q["headers"]) <= {"user-agent", "accept", "accept-encoding"}
    bad = make(fresh(tmp_path, "bad"), monkeypatch)
    bad.net.add(API, "/v1/audio/%s/" % uid(8), json_response(ov_sound(8)))
    bad.net.add(AUDIO, "/previews/8/8_8-hq.mp3", audio_response(b"not audio at all" * 10, "audio/mpeg"))
    code, got = bad.fetch("sfx", uid(8), 5_000_000)
    assert code == 1 and got["code"] == "type_refused" and os.listdir(bad.out) == []


def test_fetch_refuses_a_sound_that_fails_a_check_before_any_download(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    for n, answer, expected in ((9, ov_sound(9, 45_000), "status"), (10, ov_sound(10, licence="by-nc", version="4.0"), "licence_refused"), (11, ov_sound(11, host="elsewhere.example"), "host_refused")):
        r.net.add(API, "/v1/audio/%s/" % uid(n), json_response(answer))
        code, got = r.fetch("sfx", uid(n), 5_000_000)
        assert code == 1 and got["code"] == expected
    assert r.net.count(AUDIO) == 0


def test_a_url_is_never_taken(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        r.run("fetch", "--kind", "sfx", "--url", "https://%s/a.mp3" % AUDIO, "--max-bytes", "9999", "--out", r.out)
    code, got = r.fetch("sfx", "https://%s/a.mp3" % AUDIO, 9999)
    assert code == 2 and got["code"] == "query_refused" and r.net.count() == 0


def test_a_source_file_that_names_a_secret_is_still_refused(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch, secret="STOCK_OPENVERSE_API_KEY", secret_in="header")
    code, got = r.search("sfx", "soft click", 3)
    assert code == 3 and got["fields"] == ["secret"] and r.net.count() == 0


def test_a_picture_search_with_the_audio_source_file_is_refused_by_kind(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    code, got = r.search("image", "quiet harbour", 3)
    assert code == 2 and got["code"] == "query_refused" and r.net.count() == 0


def test_a_duration_too_large_for_a_float_drops_that_item_only(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [ov_sound(1, 10**400), ov_sound(2, 3500), ov_sound(3, -10**400)])
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and [c["item"] for c in got["candidates"]] == [uid(2)] and got["dropped"]["too_small"] == 2
