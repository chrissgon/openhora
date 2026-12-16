"""`query_patterns` of a source file (VQ-P5-3 STOP 1): a file URL may carry a query only when its kind has a pattern and the query fullmatches it. The network is the
kit's fake; the host is the audio host of the maintainer's approved shape with fictional track ids."""
from __future__ import annotations

import json

import pytest
import stock_kit as kit
from stock_audio_kit import audio_response, mp3_id3, ov_audio_source, ov_sound, uid
from stock_kit import API, Run, json_response

import _stock
import openverse

JAM = "prod-1.storage.jamendo.com"
QUERY = "^trackid=[0-9]{1,10}&format=mp32$"
GOOD = "https://%s/?trackid=1234567&format=mp32" % JAM
BAD = ["https://%s/?trackid=1234567&format=mp32&x=1" % JAM, "https://%s/?format=mp32&trackid=1234567" % JAM, "https://%s/?trackid=1234567&format=flac" % JAM,
       "https://%s/?trackid=12ab&format=mp32" % JAM, "https://%s/?trackid=1234567%%26format=mp32" % JAM, "https://%s/?trackid=1234567&format=mp32&" % JAM,
       "https://%s/?trackid=1234567&format=mp32#frag" % JAM, "https://%s/?" % JAM, "https://%s:444/?trackid=1&format=mp32" % JAM,
       "https://user@%s/?trackid=1&format=mp32" % JAM, "https://%s/other?trackid=1&format=mp32" % JAM]


def source(**over):
    base = dict(kinds=["music"], media_hosts=[JAM], path_patterns={"preview": None, "image": None, "clip": None, "sfx": None, "music": "^/$"},
                query_patterns={"preview": None, "image": None, "clip": None, "sfx": None, "music": QUERY})
    base.update(over)
    return ov_audio_source(**base)


def make(tmp_path, monkeypatch, **over):
    return Run(tmp_path, monkeypatch, source(**over), impl=openverse, resolver=kit.FakeResolver({}))


def track(n, url):
    return dict(ov_sound(n, 90_000, licence="by", version="3.0"), url=url)


def test_a_music_url_of_exactly_the_approved_shape_passes_search_and_fetch(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, "/v1/audio/", json_response({"results": [track(1, GOOD)]}))
    code, got = r.search("music", "calm piano", 3)
    assert code == 0 and [c["item"] for c in got["candidates"]] == [uid(1)] and got["dropped"].get("host", 0) == 0
    r.net.add(API, "/v1/audio/%s/" % uid(1), json_response(track(1, GOOD)))
    r.net.add(JAM, "/", audio_response(mp3_id3(3000), "audio/mpeg"))
    code, got = r.fetch("music", uid(1), 5_000_000)
    sent = [q for q in r.net.requests if q["host"] == JAM]
    assert code == 0 and got["licence"] == "cc-by-3.0" and [q["target"] for q in sent] == ["/?trackid=1234567&format=mp32"]      # the checked URL, nothing added


@pytest.mark.parametrize("url", BAD)
def test_a_url_that_differs_is_dropped_at_search_and_refused_at_fetch_with_no_file_request(tmp_path, monkeypatch, url):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, "/v1/audio/", json_response({"results": [track(2, url)]}))
    code, got = r.search("music", "calm piano", 3)
    assert code == 0 and got["candidates"] == [] and got["dropped"]["host"] == 1
    r.net.add(API, "/v1/audio/%s/" % uid(2), json_response(track(2, url)))
    code, got = r.fetch("music", uid(2), 5_000_000)
    assert code == 1 and got["code"] == "host_refused" and r.net.count(JAM) == 0


def test_with_no_entry_set_a_music_query_is_refused_as_before(tmp_path, monkeypatch):
    path = tmp_path / "x"
    path.mkdir()
    r = Run(path, monkeypatch, {k: v for k, v in source().items() if k != "query_patterns"}, impl=openverse, resolver=kit.FakeResolver({}))
    r.net.add(API, "/v1/audio/", json_response({"results": [track(3, GOOD)]}))
    code, got = r.search("music", "calm piano", 3)
    assert code == 0 and got["candidates"] == [] and got["dropped"]["host"] == 1


def test_a_picture_url_with_a_query_is_still_refused(tmp_path, monkeypatch):
    assert _stock.clean_url("https://img.example/a.jpg?x=1") is None and _stock.clean_url("https://img.example/a.jpg") == "https://img.example/a.jpg"
    assert _stock.clean_url("https://img.example/a.jpg?x=1", allow_query=True) == "https://img.example/a.jpg?x=1"
    assert _stock.clean_url("https://img.example/a.jpg?", allow_query=True) is None and _stock.clean_url("https://img.example/a.jpg?x=1#f", allow_query=True) is None
    src = _stock.read_source(kit.write_source(tmp_path, dict(kit.source(), query_patterns={"clip": r"x=[0-9]+"})), kit.TODAY, "pexels", None)
    assert _stock.url_allowed(src, "https://%s/p/1/original.jpg?x=1" % kit.IMG, "image") is False       # an entry for another kind opens nothing here
    assert _stock.url_allowed(src, "https://%s/p/1/original.jpg" % kit.IMG, "image") is True


@pytest.mark.parametrize("bad", [[], {"music": 5}, {"music": "("}, {"music": "x" * 201}, {"video": None}, "x"])
def test_a_bad_query_patterns_block_makes_the_file_not_ready(tmp_path, bad):
    path = kit.write_source(tmp_path, dict(kit.source(), query_patterns=bad))
    with pytest.raises(_stock.Refusal) as caught:
        _stock.read_source(path, kit.TODAY, "pexels", None)
    assert caught.value.code == "source_not_ready"


def test_the_committed_openverse_file_is_checked_by_the_class():
    from pathlib import Path
    path = Path(openverse.__file__).resolve().parent / "sources" / "openverse.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["query_patterns"]["music"] == QUERY
