"""stock:media on Freesound (providers/stock/freesound.py) and the audio kinds of the class (VQ-P5-3a), against a fake network, generated mp3 and ogg bytes and a
planted key. Every host is `.example`; every id and name is made up."""
from __future__ import annotations

import json
import os
import urllib.parse
from pathlib import Path

import pytest
import stock_audio_kit as audio
import stock_kit as kit
from stock_audio_kit import AUDIO, CountingResponse, audio_response, freesound_source, ogg, sound
from stock_kit import API, CDN, Run, json_response

import _stock
import freesound

COMMITTED = Path(freesound.__file__).resolve().parent / "sources" / "freesound.json"
SEARCH, ITEM = "/apiv2/search/", "/apiv2/sounds/%d/"
KEYS = {"STOCK_FREESOUND_API_KEY": kit.KEY}


def make(tmp_path, monkeypatch, data=None, **over):
    return Run(tmp_path, monkeypatch, freesound_source(**over) if data is None else data, impl=freesound, resolver=kit.FakeResolver(KEYS))


def fresh(tmp_path, name):
    path = tmp_path / name
    path.mkdir()
    return path


def serve(r, sounds, body=None, kind="audio/ogg"):
    r.net.add(API, SEARCH, json_response({"results": sounds}))
    for s in sounds:
        r.net.add(AUDIO, "/previews/%d/%d_%d-hq.ogg" % (s["id"], s["id"], s["id"]), audio_response(ogg() if body is None else body, kind))
    return r


def query_of(request):
    return urllib.parse.parse_qs(urllib.parse.urlsplit("https://x" + request["target"]).query)


# --- the implementation and its committed source file ---------------------------------------------------------------------------------------

def test_the_implementation_declares_the_class_the_secret_and_the_warning():
    assert (freesound.SERVES, freesound.SOURCE, freesound.VERBS) == ("stock:media", "freesound", ("search", "fetch"))
    assert freesound.SECRET == "STOCK_FREESOUND_API_KEY"
    assert freesound.TERMS_WARNING == "Freesound's API is free for non-commercial use only; using its sounds commercially is your responsibility."
    assert len(freesound.TERMS_WARNING) <= _stock.WARNING_MAX and freesound.TERMS_WARNING.isprintable()


def test_the_committed_source_file_holds_the_fixed_values_and_nothing_a_maintainer_fills():
    data = json.loads(COMMITTED.read_text(encoding="utf-8"))
    assert list(data) == list(_stock.SOURCE_KEYS) + ["warning"]
    assert (data["source"], data["licence_tier"], data["secret"], data["secret_in"], data["kinds"]) == ("freesound", "per-item", "STOCK_FREESOUND_API_KEY", "header", ["sfx", "music"])
    assert data["licences"] == {"creative commons 0": "cc0-1.0", "http://creativecommons.org/publicdomain/zero/1.0/": "cc0-1.0",
                                "https://creativecommons.org/publicdomain/zero/1.0/": "cc0-1.0"}
    assert data["rendition"]["sfx"] == data["rendition"]["music"] == "previews.preview-hq-ogg"
    for key in ("licence_url", "terms_read_on", "credit_line", "warning"):
        assert data[key] is None, key
    assert data["media_hosts"] == [] and data["redirect_hosts"] == [] and all(v is None for v in data["api"].values()) and data["path_patterns"]["sfx"] is None


def test_every_verb_refuses_while_the_committed_file_is_not_filled(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    monkeypatch.setitem(_stock.SEAMS, "sources", None)               # the real rule: providers/stock/sources/freesound.json
    for argv in (("--check",), ("search", "--kind", "sfx", "--query", "soft click", "--out", r.out), ("fetch", "--kind", "music", "--item", "1", "--max-bytes", "9999", "--out", r.out)):
        code, got = r.run(*argv, source_file=str(COMMITTED))
        assert code == 3 and got["code"] == "source_not_ready"
        assert {"api.host", "media_hosts", "licence_url", "terms_read_on", "credit_line", "api.search_sfx", "path_patterns.sfx"} <= set(got["fields"])
    assert r.net.count() == 0 and r.resolver.asked == []


# --- the search ------------------------------------------------------------------------------------------------------------------------

def test_a_search_is_one_call_with_the_token_header_and_the_filters_and_downloads_nothing(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1), sound(2)])
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and got["ok"] and got["source"] == "freesound" and got["kind"] == "sfx" and got["requests"] == 1 and got["cached"] is False
    assert r.net.count() == 1 and len(r.net.api_requests()) == 1          # no preview, no file
    request = r.net.api_requests()[0]
    assert request["headers"]["Authorization"] == "Token " + kit.KEY and kit.KEY not in request["target"]
    query = query_of(request)
    assert request["target"].startswith(SEARCH + "?") and query["query"] == ["soft click"] and query["fields"] == ["id,name,username,license,duration,previews"]
    assert query["filter"] == ['license:"Creative Commons 0" duration:[0.1 TO 30]']
    assert os.listdir(r.out) == [] and got["previews"] == 0
    first = got["candidates"][0]
    assert set(first) == {"item", "kind", "seconds", "author", "title", "licence", "page"}              # metadata only: no size, no preview
    assert (first["item"], first["kind"], first["seconds"], first["author"], first["title"], first["licence"]) == ("1", "sfx", 3.5, "Aster Lane", "Soft click", "cc0-1.0")
    assert "_preview_url" not in json.dumps(got) and got["warning"] == freesound.TERMS_WARNING


def test_music_asks_for_its_own_duration_range(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1, 90)])
    code, got = r.search("music", "calm piano", 2)
    assert code == 0 and [c["kind"] for c in got["candidates"]] == ["music"]
    assert query_of(r.net.api_requests()[0])["filter"] == ['license:"Creative Commons 0" duration:[20 TO 600]']


def test_the_warning_is_in_every_search_answer_and_a_source_without_one_adds_none(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [])
    assert r.search("sfx", "soft click", 2)[1]["warning"] == freesound.TERMS_WARNING
    assert r.search("music", "calm piano", 2)[1]["warning"] == freesound.TERMS_WARNING
    import pexels
    p = Run(fresh(tmp_path, "p"), monkeypatch)
    p.serve_search_image([kit.photo(1001)])
    assert "warning" not in p.search("image", "mountain lake", 1)[1]


def test_candidates_outside_the_length_floor_are_dropped_and_counted(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1, 45), sound(2, 30.5), sound(3, 0.05), sound(4, 30), sound(5, 0.1)])
    code, got = r.search("sfx", "soft click", 6)
    assert code == 0 and sorted(c["item"] for c in got["candidates"]) == ["4", "5"] and got["dropped"]["too_long"] == 2 and got["dropped"]["too_small"] == 1
    r = serve(make(fresh(tmp_path, "m"), monkeypatch), [sound(1, 10), sound(2, 19.9), sound(3, 20), sound(4, 600), sound(5, 601), sound(6, "x"), sound(7, None)])
    code, got = r.search("music", "calm piano", 6)
    assert code == 0 and sorted(c["item"] for c in got["candidates"]) == ["3", "4"] and got["dropped"]["too_small"] == 4 and got["dropped"]["too_long"] == 1


@pytest.mark.parametrize("licence,expected", [
    ("Creative Commons 0", "cc0-1.0"), ("http://creativecommons.org/publicdomain/zero/1.0/", "cc0-1.0"), ("https://creativecommons.org/publicdomain/zero/1.0/", "cc0-1.0"), ("creative commons 0", "cc0-1.0"),
    ("Attribution", None), ("Attribution NonCommercial", None), ("http://creativecommons.org/licenses/by-nc/3.0/", None), ("http://creativecommons.org/licenses/by/4.0/", None),
    ("http://creativecommons.org/licenses/by-sa/4.0/", None), ("Attribution ShareAlike", None), ("Attribution NoDerivatives", None), ("Sampling+", None), ("", None), (None, None), (5, None)])
def test_each_licence_is_mapped_or_dropped(tmp_path, monkeypatch, licence, expected):
    r = serve(make(tmp_path, monkeypatch), [sound(1, licence=licence)])
    code, got = r.search("sfx", "soft click", 3)
    if expected is None:
        assert code == 0 and got["candidates"] == [] and got["dropped"]["licence"] == 1
    else:
        assert [c["licence"] for c in got["candidates"]] == [expected] and got["dropped"]["licence"] == 0


def test_a_sound_with_a_preview_host_or_path_outside_the_source_file_is_dropped(tmp_path, monkeypatch):
    other_path = sound(3)
    other_path["previews"]["preview-hq-ogg"] = "https://%s/elsewhere/3.ogg" % AUDIO
    no_preview = dict(sound(4), previews={})
    r = serve(make(tmp_path, monkeypatch), [sound(1), sound(2, host="elsewhere.example"), other_path, no_preview, sound(5)])
    r.net.add(API, SEARCH, json_response({"results": [sound(1), sound(2, host="elsewhere.example"), other_path, no_preview, dict(sound(5), id="x")]}))
    code, got = r.search("sfx", "soft click", 6)
    assert code == 0 and [c["item"] for c in got["candidates"]] == ["1"] and got["dropped"]["host"] == 4 and r.net.count("elsewhere.example") == 0


def test_a_search_answer_that_is_not_the_expected_shape_gives_no_candidates(tmp_path, monkeypatch):
    for number, answer in enumerate(({"results": "x"}, {"results": [5, None, "a"]}, ["a"], {"nothing": 1})):
        r = make(fresh(tmp_path, "a%d" % number), monkeypatch)
        r.net.add(API, SEARCH, json_response(answer))
        code, got = r.search("sfx", "soft click", 3)
        assert code == 0 and got["candidates"] == []


def test_a_kind_the_source_does_not_serve_is_refused_before_any_request(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1)])
    for kind in ("image", "clip"):
        code, got = r.search(kind, "soft click", 3)
        assert code == 2 and got["code"] == "query_refused"
    assert r.net.count() == 0


def test_a_429_is_rate_limited_and_not_retried(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, SEARCH, kit.Response(429, b"", {}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 1 and got["code"] == "rate_limited" and r.net.count() == 1 and kit.KEY not in r.everything()
    r.net.add(API, ITEM % 7, kit.Response(429, b"", {}))
    code, got = r.fetch("sfx", "7", 5_000_000)
    assert code == 1 and got["code"] == "rate_limited"


# --- the key ---------------------------------------------------------------------------------------------------------------------------

def test_the_planted_key_is_in_no_output_error_file_or_file_name(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch, cache_seconds=3600), [sound(1)])
    seen = []                      # `Run.run` keeps only the last run's text: every run's stdout and stderr is collected here

    def keep(result):
        seen.extend([r.stdout, r.stderr])
        return result
    assert keep(r.search("sfx", "soft click", 3))[0] == 0
    r.net.add(API, ITEM % 1, json_response(sound(1)))
    assert keep(r.fetch("sfx", "1", 5_000_000))[0] == 0
    r.net.add(API, SEARCH, kit.Response(500, b"", {}))
    code, got = keep(r.search("sfx", "another sound", 3))
    assert code == 1 and got["code"] == "status" and len(seen) == 6 and seen[5] != ""      # the error text of the last run is among what is scanned
    assert kit.KEY not in "\n".join(seen) and kit.KEY not in r.everything()
    assert [q["headers"].get("Authorization") for q in r.net.requests if q["host"] != API] == [None]       # the download carries no key
    for request in r.net.requests:
        assert kit.KEY not in request["target"]
    cached = [p for base, _, files in os.walk(r.state) for p in files]
    assert cached and kit.KEY not in "".join(cached)


@pytest.mark.parametrize("field", ["name", "username", "license", "previews"])
def test_an_answer_that_echoes_the_key_is_refused_whole_and_nothing_is_cached(tmp_path, monkeypatch, field):
    """What happens: the class refuses the whole answer (`status`), so no candidate text can carry the key and `cache_put` is never reached with it."""
    r = make(tmp_path, monkeypatch, cache_seconds=3600)
    echoing = sound(1)
    echoing[field] = kit.KEY if field != "previews" else {"preview-hq-ogg": "https://%s/previews/1/1_1-hq.ogg" % AUDIO, "note": kit.KEY}
    r.net.add(API, SEARCH, json_response({"results": [echoing, sound(2)]}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 1 and got == {"ok": False, "code": "status", "fields": []}
    r.net.add(API, ITEM % 1, json_response(echoing))
    code, got = r.fetch("sfx", "1", 5_000_000)
    assert code == 1 and got["code"] == "status" and r.net.count(AUDIO) == 0
    assert kit.KEY not in r.everything() and not [f for _, _, files in os.walk(r.state) for f in files]       # no output, error, file or cache entry


def test_no_key_is_no_key_and_no_request(tmp_path, monkeypatch):
    r = Run(tmp_path, monkeypatch, freesound_source(), impl=freesound, resolver=kit.FakeResolver({}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 3 and got["code"] == "no_key" and r.net.count() == 0
    code, got = r.run("--check")
    assert code == 3 and got["code"] == "no_key"


def test_check_names_where_the_key_was_found_never_its_value(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    code, got = r.run("--check")
    assert code == 0 and got == {"ok": True, "source": "freesound", "kinds": ["sfx", "music"], "licence_tier": "per-item", "secret": "environment (STOCK_FREESOUND_API_KEY)"}
    assert kit.KEY not in r.stdout + r.stderr


def test_a_source_file_that_names_another_secret_or_another_place_is_refused(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch, secret="STOCK_PEXELS_API_KEY")
    code, got = r.run("--check")
    assert code == 3 and got["code"] == "source_not_ready" and got["fields"] == ["secret"] and r.net.count() == 0
    r = make(fresh(tmp_path, "q"), monkeypatch, secret_in="query")
    r.net.add(API, SEARCH, json_response({"results": []}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 3 and got["code"] == "source_not_ready" and got["fields"] == ["secret_in"] and r.net.count() == 0


# --- the warning of the source file ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("warning", [None, "Another sentence.", freesound.TERMS_WARNING + " ", freesound.TERMS_WARNING + "\n", "x" * 201, ""])
def test_the_source_file_must_carry_the_implementations_own_warning(tmp_path, monkeypatch, warning):
    r = make(tmp_path, monkeypatch, warning=warning)
    code, got = r.run("--check")
    assert code == 3 and got["code"] == "source_not_ready" and "warning" in got["fields"] and r.net.count() == 0


def test_a_file_without_the_warning_key_is_refused_when_the_implementation_has_one(tmp_path, monkeypatch):
    data = freesound_source()
    del data["warning"]
    r = make(tmp_path, monkeypatch, data)
    code, got = r.run("--check")
    assert code == 3 and got["fields"] == ["warning"]


@pytest.mark.parametrize("warning,ok", [(None, True), ("A one line warning.", True), ("x" * 200, True), ("x" * 201, False), ("two\nlines", False), ("tab\there", False), ("", False), (5, False)])
def test_the_class_checks_the_shape_of_a_warning(tmp_path, warning, ok):
    path = tmp_path / "pexels.json"
    path.write_text(json.dumps(kit.source(warning=warning)), encoding="utf-8")
    if ok:
        assert _stock.read_source(str(path), kit.TODAY, "pexels")["warning"] == warning
    else:
        with pytest.raises(_stock.Refusal) as stop:
            _stock.read_source(str(path), kit.TODAY, "pexels")
        assert stop.value.fields == ["warning"]


# --- fetch -----------------------------------------------------------------------------------------------------------------------------

def test_fetch_downloads_the_one_preview_the_answer_names_and_carries_no_key(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    body = ogg(4096)
    r.net.add(API, ITEM % 7, json_response(sound(7, 4.25, author="Bram Hollow")))
    r.net.add(AUDIO, "/previews/7/7_7-hq.ogg", audio_response(body))
    code, got = r.fetch("sfx", "7", 5_000_000)
    assert code == 0 and got["file"] == "full-freesound-7-sfx.ogg" and got["bytes"] == len(body) and got["licence"] == "cc0-1.0" and got["seconds"] == 4.25
    assert got["author"] == "Bram Hollow" and (Path(r.out) / got["file"]).read_bytes() == body and (Path(r.out) / got["file"]).stat().st_mode & 0o777 == 0o600
    assert [q["host"] for q in r.net.requests] == [API, AUDIO] and "Authorization" not in r.net.requests[1]["headers"]
    assert query_of(r.net.requests[0])["fields"] == ["id,name,username,license,duration,previews"]


@pytest.mark.parametrize("name,body,declared", [("ogg", audio.ogg(), "audio/ogg"), ("mp3 with a tag", audio.mp3_id3(), "audio/mpeg"), ("mp3 with a frame sync", audio.mp3_sync(), "audio/mpeg")])
def test_each_audio_signature_the_class_accepts_passes(tmp_path, monkeypatch, name, body, declared):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, ITEM % 3, json_response(sound(3)))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", audio_response(body, declared))
    code, got = r.fetch("sfx", "3", 5_000_000)
    assert code == 0 and got["file"] == "full-freesound-3-sfx." + ("ogg" if declared == "audio/ogg" else "mp3"), name


@pytest.mark.parametrize("body,declared", [(b"<html>not a sound</html>" * 20, "audio/ogg"), (b"OggS" + b"\x00" * 50, "audio/mpeg"), (audio.mp3_id3(), "audio/ogg"),
                                           (b"\xff\x1b" + b"\x00" * 50, "audio/mpeg"), (b"RIFF\x00\x00\x00\x00WAVE" + b"\x00" * 50, "audio/mpeg"), (b"", "audio/ogg")])
def test_a_body_whose_signature_does_not_match_its_type_is_refused_and_its_partial_file_removed(tmp_path, monkeypatch, body, declared):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, ITEM % 3, json_response(sound(3)))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", audio_response(body, declared))
    code, got = r.fetch("sfx", "3", 5_000_000)
    assert code == 1 and got["code"] == "type_refused" and os.listdir(r.out) == []


@pytest.mark.parametrize("declared", ["audio/wav", "audio/x-wav", "application/octet-stream", "text/html", "video/mp4", "image/png"])
def test_a_type_outside_the_audio_types_is_refused_before_a_byte_is_read(tmp_path, monkeypatch, declared):
    r = make(tmp_path, monkeypatch)
    served = CountingResponse(200, ogg(), {"Content-Type": declared})
    r.net.add(API, ITEM % 3, json_response(sound(3)))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", served)
    code, got = r.fetch("sfx", "3", 5_000_000)
    assert code == 1 and got["code"] == "type_refused" and os.listdir(r.out) == [] and served.reads == 0


def test_a_file_over_the_cap_is_refused_before_a_byte_is_read(tmp_path, monkeypatch):
    cap = _stock.CAPS["sfx_bytes"]
    assert (cap, _stock.CAPS["music_bytes"]) == (8 * 1024 * 1024, 32 * 1024 * 1024)
    r = make(tmp_path, monkeypatch)
    big = CountingResponse(200, b"", {"Content-Type": "audio/ogg", "Content-Length": str(cap + 1)})
    r.net.add(API, ITEM % 3, json_response(sound(3)))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", big)
    code, got = r.fetch("sfx", "3", 100_000_000)
    assert code == 1 and got["code"] == "too_large" and big.reads == 0 and os.listdir(r.out) == []
    # the caller's own cap lowers the class's
    small = CountingResponse(200, ogg(4096), {"Content-Type": "audio/ogg"})
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", small)
    code, got = r.fetch("sfx", "3", 1000)
    assert code == 1 and got["code"] == "too_large" and small.reads == 0 and os.listdir(r.out) == []


def test_a_body_longer_than_it_said_is_refused_and_removed(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, ITEM % 3, json_response(sound(3)))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", kit.Response(200, ogg(5000), {"Content-Type": "audio/ogg", "Content-Length": "100"}))
    code, got = r.fetch("sfx", "3", 5_000_000)
    assert code == 1 and got["code"] == "too_large" and os.listdir(r.out) == []


def test_fetch_refuses_an_item_by_length_licence_host_or_identity_before_any_download(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    cases = {11: (sound(11, 45), "status"), 12: (sound(12, licence="Attribution NonCommercial"), "licence_refused"), 13: (sound(13, host="elsewhere.example"), "host_refused"),
             14: (sound(15), "status")}
    for n, (answer, code_expected) in cases.items():
        r.net.add(API, ITEM % n, json_response(answer))
        code, got = r.fetch("sfx", str(n), 5_000_000)
        assert code == 1 and got["code"] == code_expected, n
    assert r.net.count(AUDIO) == 0 and r.net.count("elsewhere.example") == 0
    r.net.add(API, ITEM % 16, json_response(sound(16, 12)))
    code, got = r.fetch("music", "16", 5_000_000)
    assert code == 1 and got["code"] == "status" and r.net.count(AUDIO) == 0        # 12 s is under the music floor


def test_no_verb_takes_a_url(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1)])
    url = "https://%s/previews/1/1_1-hq.ogg" % AUDIO
    for argv in (("fetch", "--kind", "sfx", "--url", url, "--max-bytes", "9999", "--out", r.out), ("fetch", "--kind", "sfx", "--item", "1", "--url", url, "--max-bytes", "9999", "--out", r.out),
                 ("search", "--kind", "sfx", "--query", "soft click", "--url", url, "--out", r.out)):
        with pytest.raises(SystemExit) as stop:
            r.run(*argv)
        assert stop.value.code == 2
    assert r.net.count() == 0
    for item in (url, "../1", "1/2", "1 2", ""):
        code, got = r.fetch("sfx", item, 9999)
        assert code == 2 and got["code"] == "query_refused"
    assert r.net.count() == 0


def test_the_query_rule_holds_for_audio(tmp_path, monkeypatch):
    r = serve(make(tmp_path, monkeypatch), [sound(1)])
    for query in ("https://x.example/a.ogg", "soft click 2", "a b c d e f g", "", "x"):
        code, got = r.search("sfx", query, 3)
        assert code == 2 and got["code"] == "query_refused"
    assert r.net.count() == 0


def test_the_floor_and_the_caps_of_the_audio_kinds_are_the_decided_ones():
    assert _stock.KINDS == ("image", "clip", "sfx", "music") and _stock.AUDIO_KINDS == ("sfx", "music")
    assert _stock.FLOOR["sfx"] == (0.1, 30) and _stock.FLOOR["music"] == (20, 600)
    assert (_stock.CAPS["sfx_seconds"], _stock.CAPS["music_seconds"]) == (60, 180)
    assert _stock.TYPES["sfx"] == _stock.TYPES["music"] == ("audio/mpeg", "audio/ogg")
    assert _stock.FLOOR["image"] == (1080, 1350) and _stock.CAPS["image_bytes"] == 16 * 1024 * 1024       # the picture and clip rules are unchanged


# --- the preview URL is a plain https URL ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("suffix", ["?anything=x", "?", "#frag", "#"])
def test_a_preview_url_with_a_query_or_a_fragment_drops_the_item_and_is_never_fetched(tmp_path, monkeypatch, suffix):
    r = make(tmp_path, monkeypatch)
    bad = sound(3)
    bad["previews"]["preview-hq-ogg"] += suffix
    r.net.add(API, SEARCH, json_response({"results": [bad, sound(4)]}))
    r.net.add(AUDIO, "/previews/3/3_3-hq.ogg", audio_response(ogg()))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and [c["item"] for c in got["candidates"]] == ["4"] and got["dropped"]["host"] == 1
    r.net.add(API, ITEM % 3, json_response(bad))
    code, got = r.fetch("sfx", "3", 5_000_000)
    assert code == 1 and got["code"] == "host_refused" and r.net.count(AUDIO) == 0 and os.listdir(r.out) == []


@pytest.mark.parametrize("url", ["http://%s/previews/3/3_3-hq.ogg" % AUDIO, "https://user@%s/previews/3/3_3-hq.ogg" % AUDIO, "https://%s:8443/previews/3/3_3-hq.ogg" % AUDIO, 5, None])
def test_a_preview_url_that_is_not_plain_https_is_dropped(tmp_path, monkeypatch, url):
    bad = sound(3)
    bad["previews"]["preview-hq-ogg"] = url
    r = make(tmp_path, monkeypatch)
    r.net.add(API, SEARCH, json_response({"results": [bad]}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and got["candidates"] == [] and r.net.count(AUDIO) == 0


# --- a huge duration drops its item and nothing else -----------------------------------------------------------------------------------------

def test_a_duration_too_large_for_a_float_drops_that_item_only(tmp_path, monkeypatch):
    r = make(tmp_path, monkeypatch)
    r.net.add(API, SEARCH, json_response({"results": [sound(1, 10**400), sound(2, 3.5), sound(3, -10**400)]}))
    code, got = r.search("sfx", "soft click", 3)
    assert code == 0 and [c["item"] for c in got["candidates"]] == ["2"] and got["dropped"]["too_small"] == 2
    r.net.add(API, ITEM % 1, json_response(sound(1, 10**400)))
    code, got = r.fetch("sfx", "1", 5_000_000)
    assert code == 1 and got["code"] == "status"


# --- the mp3 signature refuses the reserved header values -------------------------------------------------------------------------------------

@pytest.mark.parametrize("head,ok", [(b"\xff\xfb\x90\x00", True), (b"\xff\xf3\x90\x00", True), (b"\xff\xe3\x10\x00", True), (b"ID3\x04", True),
                                      (b"\xff\xe0", False), (b"\xff\xe0\x00\x00", False), (b"\xff\xff\xff\xff", False), (b"\xff\xeb\x90\x00", False),
                                      (b"\xff\xf9\x90\x00", False), (b"\xff\xfb\xf0\x00", False), (b"\xff\xfb\x9c\x00", False), (b"\xfe\xfb\x90\x00", False)])
def test_the_mpeg_frame_signature_refuses_reserved_values(head, ok):
    import _net
    assert _net.SIGNATURES["audio/mpeg"](head + b"\x00" * 12) is ok
