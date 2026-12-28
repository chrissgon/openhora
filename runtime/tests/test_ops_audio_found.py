"""Sounds found online (package VQ-P5-3b; runtime/ops_audio.py `audio-find`, `audio-fetch`, `audio-keep`, `audio-listen-file`): the search of the sources that serve a sound kind, the listen copy,
the keep with its author and credit, the licences that are dropped, the length floor, the same file twice, the refusals, the warning of a source, and the sound the library keeps. The sources are a
fake of the class `stock:media` that answers what a source's verbs would and writes a synthetic tone; the renderer is the fake of media_kit; every name is invented and every host ends in `.example`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_audio_found.py
"""
from __future__ import annotations

from confirm_kit import sure
import json
import os
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import audio_library, ops_audio, refused, tone, use_engine
from media_kit import media, ops, ops_core, world  # noqa: F401  (world is a fixture)
from media_stock_kit import accepted, configure, per_item_template, sha

operations = st.load("operations")
media_stock = st.load("media_stock")
policy_widening = st.load("policy_widening")
project_config = st.load("project_config")

WARNING = "Sounds on this library are uploaded by anyone; the licence is the uploader's word."
KEY_MARK = "ZQX-AUDIO-KEY-5519"


def source_data(**more) -> dict:
    return {**per_item_template(), "source": "tune", "kinds": ["sfx", "music"], "warning": WARNING, **more}


def flag_of(args, name):
    return args[args.index(name) + 1] if name in args else None


class FakeTune:
    """The class as ops_audio calls it: `call(source, verb, flags, timeout)`. A search answers `rows[kind]` as given; a fetch writes a synthetic tone named `full-<source>-<item>-<kind>.wav`
    (the same bytes for the items of `same_bytes`, one tone of its own for the others) and answers the closed shape. `fail` maps a verb to the closed code it raises."""

    def __init__(self, tmp):
        self.tmp, self.calls, self.fail, self.rows, self.same_bytes, self.licence_of = Path(tmp), [], {}, {}, set(), {}

    def of(self, verb):
        return [c for c in self.calls if c["verb"] == verb]

    def call(self, source, verb, flags, timeout):
        self.calls.append({"source": source, "verb": verb, "flags": list(flags), "timeout": timeout})
        if verb in self.fail:
            raise st.load("ops_media_stock").Refused(self.fail[verb])
        kind = flag_of(flags, "--kind")
        if verb == "search":
            rows = self.rows.get((source, kind))
            if rows is None:
                rows = self.rows[(source, kind)] = [self.row("%s-a" % kind, kind), self.row("%s-b" % kind, kind, author="Ione Marsh", licence="cc-by-4.0")]
            return {"ok": True, "source": source, "kind": kind, "candidates": rows, "dropped": {}, "requests": 1, "cached": False, "previews": 0, "warning": WARNING}
        assert verb == "fetch"
        item, out, cap = flag_of(flags, "--item"), flag_of(flags, "--out"), int(flag_of(flags, "--max-bytes"))
        hertz = 330.0 if item in self.same_bytes else 200.0 + 7 * (sum(map(ord, item)) % 90)
        path = tone(Path(out) / ("full-%s-%s-%s.wav" % (source, item, kind)), hertz=hertz, seconds=0.5)
        data = Path(path).read_bytes()
        assert len(data) <= cap
        row = self.find(item)
        return {"ok": True, "source": source, "item": item, "kind": kind, "file": Path(path).name, "bytes": len(data), "sha256": sha(data), "licence": self.licence_of.get(item, row["licence"] if row else "cc0-1.0"),
                "author": row["author"] if row else "", "title": row["title"] if row else "A sound", "page": "https://tune.example/s/%s" % item, "seconds": 0.5, "requests": 1}

    def find(self, item):
        for rows in self.rows.values():
            for r in rows:
                if r["item"] == item:
                    return r
        return None

    @staticmethod
    def row(item, kind, *, seconds=25.0, author="", licence="cc0-1.0", title=None, page=None) -> dict:
        return {"item": item, "kind": kind, "seconds": seconds, "author": author, "title": title or ("Sound %s" % item), "licence": licence, "page": page or ("https://tune.example/s/%s" % item)}


@pytest.fixture
def found(world, monkeypatch):
    use_engine(world, monkeypatch)
    configure(world, monkeypatch, ["tune"], True, {"tune": source_data()})
    fake = FakeTune(world["tmp"])
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: fake)
    monkeypatch.setenv("TUNE_KEY", KEY_MARK)      # a key that is at hand in the environment: no answer, file or call may hold it
    return dict(world, fake=fake)


def fid(found) -> str:
    """The id of the newest find of the project (what `audio-find` answered as `find`)."""
    return audio_library.found_id(audio_library.read_founds(found["data"])[0][0])


def tree_text(root) -> str:
    out = []
    for base, _, names in os.walk(root):
        for name in names:
            out.append(name)
            try:
                out.append(Path(base, name).read_bytes().decode("latin-1"))
            except OSError:
                pass
    return "\n".join(out)


def test_the_preview_sends_nothing_and_shows_the_sources_and_their_warning(found):
    seen = ops_audio.audio_find(found["path"], "music", "calm piano")
    assert seen["confirmed"] is False and seen["sources"] == ["tune"] and seen["warnings"] == [{"source": "tune", "warning": WARNING}]
    assert "calm piano" in seen["message"] and "tune" in seen["message"] and found["fake"].calls == []


def test_a_find_gives_candidates_with_handles_the_warning_and_keeps_the_find_for_a_day(found):
    done = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert done["confirmed"] is True and done["found"] == 2 and done["warnings"] == [{"source": "tune", "warning": WARNING}]
    assert [c["candidate"] for c in done["candidates"]] == ["c1", "c2"]
    assert done["candidates"][1] == {"candidate": "c2", "source": "tune", "item": "music-b", "kind": "music", "title": "Sound music-b", "author": "Ione Marsh", "licence": "cc-by-4.0", "seconds": 25.0,
                                     "page": "https://tune.example/s/music-b"}
    [call] = found["fake"].of("search")
    assert call["flags"][:6] == ["--kind", "music", "--query", "calm piano", "--count", str(media_stock.PER_SOURCE)] and "--url" not in call["flags"]
    assert any(n.startswith(".found-") for n in os.listdir(audio_library.root_path(found["data"])))


def test_a_licence_that_does_not_allow_reuse_a_missing_credit_and_a_length_outside_the_floor_are_dropped(found):
    row = FakeTune.row
    rows = found["fake"].rows
    rows[("tune", "sfx")] = [row("nc", "sfx", licence="cc-by-nc-4.0", author="A"), row("sa", "sfx", licence="cc-by-sa-4.0", author="A")]
    first = sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)
    assert first["candidates"] == [] and first["dropped"]["licence"] == 2
    rows[("tune", "sfx")] = [row("noauthor", "sfx", licence="cc-by-4.0"), row("long", "sfx", seconds=45.0)]
    second = sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)
    assert second["candidates"] == [] and second["dropped"]["licence"] == 1 and second["dropped"]["floor"] == 1
    rows[("tune", "sfx")] = [row("tiny", "sfx", seconds=0.05), row("fine", "sfx", seconds=2.5)]
    assert [c["item"] for c in sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)["candidates"]] == ["fine"]
    rows[("tune", "sfx")] = [{"item": "x"}, "junk"]
    assert sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)["dropped"]["shape"] == 2
    rows[("tune", "sfx")] = [row("wrongkind", "music"), row("ok", "sfx")]
    assert [c["item"] for c in sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)["candidates"]] == ["ok"]
    rows[("tune", "music")] = [row("short", "music", seconds=5.0), row("ok", "music", seconds=45.0)]
    assert [c["item"] for c in sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)["candidates"]] == ["ok"]


def test_a_search_a_fetch_and_a_keep_take_no_url_no_path_and_no_file(found):
    for name in ("audio-find", "audio-fetch", "audio-keep"):
        row = operations.by_name(name)
        assert {a["name"] for a in row["args"]} <= {"kind", "query", "find", "candidate", "item_id", "confirm", "hash", "role"}, name
        assert row["channels"] == ("terminal", "page") and name in operations.LAN_REFUSED_OPS
    assert "audio-listen-file" in operations.LAN_REFUSED_OPS and operations.by_name("audio-listen-file")["channels"] == ("page",)
    for bad in ("calm piano!", "", "x" * 61, "http://tune.example/a", "c:\\sounds"):
        assert "ASCII letters" in refused(sure, ops_audio.audio_find, found["path"], "music", bad, confirm=True), bad
    assert "usage" in refused(sure, ops_audio.audio_find, found["path"], "voice", "calm piano", confirm=True)
    assert refused(sure, ops_audio.audio_find, found["path"], "music", "calm piano", confirm="yes")
    with pytest.raises(TypeError):
        sure(ops_audio.audio_find, found["path"], "music", "calm piano", url="https://tune.example/a", confirm=True)
    assert found["fake"].calls == []


def test_a_source_that_is_off_or_not_accepted_is_refused_before_anything_is_sent(world, monkeypatch):
    use_engine(world, monkeypatch)
    fake = FakeTune(world["tmp"])
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: fake)
    assert "stock_off" in refused(sure, ops_audio.audio_find, world["path"], "music", "calm piano", confirm=True)
    configure(world, monkeypatch, ["tune"], False, {"tune": source_data()})
    assert "--widen" in refused(sure, ops_audio.audio_find, world["path"], "music", "calm piano", confirm=True)
    assert "--widen" in refused(ops_audio.audio_find, world["path"], "music", "calm piano")
    assert fake.calls == []


def test_a_source_that_does_not_serve_the_kind_is_not_asked(world, monkeypatch):
    use_engine(world, monkeypatch)
    configure(world, monkeypatch, ["tune"], True, {"tune": source_data(kinds=["sfx"])})
    fake = FakeTune(world["tmp"])
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: fake)
    assert "stock_off" in refused(sure, ops_audio.audio_find, world["path"], "music", "calm piano", confirm=True)
    assert sure(ops_audio.audio_find, world["path"], "sfx", "door slam", confirm=True)["found"] == 2


def test_the_fetch_asks_first_then_makes_a_listen_copy_that_is_not_an_item(found):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    seen = ops_audio.audio_fetch(found["path"], fid(found), "c1")
    assert seen["fetched"] is False and seen["bytes_at_most"] == media_stock.AUDIO_BYTES["music"] and found["fake"].of("fetch") == [] and seen["warnings"][0]["warning"] == WARNING
    done = sure(ops_audio.audio_fetch, found["path"], fid(found), "c1", confirm=True)
    assert done["fetched"] is True and done["already"] is None and done["listen"].endswith(".wav") and done["seconds"] == 12.5
    [call] = found["fake"].of("fetch")
    assert call["flags"][:4] == ["--kind", "music", "--item", "music-a"] and "--max-bytes" in call["flags"] and "--url" not in call["flags"]
    assert ops_audio.audio_list(found["path"])["items"] == []
    played = ops_audio.audio_listen_file(found["path"], done["listen"], channel="page")
    assert played["media_type"] == "audio/wav" and played["data"].startswith(b"RIFF")
    assert refused(ops_audio.audio_listen_file, found["path"], "../library.json") and refused(ops_audio.audio_listen_file, found["path"], "0" * 12 + ".wav")
    assert refused(ops_audio.audio_fetch, found["path"], fid(found), "c1", channel="lan") and refused(ops_audio.audio_keep, found["path"], fid(found), "c1", channel="messaging")


def test_a_keep_stores_the_listen_copy_with_the_author_and_the_credit_a_licence_asks_for(found):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert "not_fetched" in refused(ops_audio.audio_keep, found["path"], fid(found), "c2", confirm=True, channel="terminal")
    sure(ops_audio.audio_fetch, found["path"], fid(found), "c2", confirm=True)
    seen = ops_audio.audio_keep(found["path"], fid(found), "c2")
    assert seen["stored"] is False and seen["preview"]["licence"] == "cc-by-4.0, tune item music-b" and seen["preview"]["author"] == "Ione Marsh" and "Ione Marsh" in seen["preview"]["credit"]
    assert seen["warnings"][0]["warning"] == WARNING and ops_audio.audio_list(found["path"])["items"] == []
    done = ops_audio.audio_keep(found["path"], fid(found), "c2", confirm=True, channel="terminal")
    item = done["item"]
    assert done["stored"] is True and done["replayed"] is False and item["source"] == "tune" and item["licence"] == "cc-by-4.0, tune item music-b" and item["kind"] == "music"
    assert "Ione Marsh" in done["credit"] and "cc-by-4.0".upper().replace("-", " ") in done["credit"].upper().replace("-", " ")
    stored = audio_library.get(found["data"], item["id"])
    assert stored["author"] == "Ione Marsh" and stored["credit"] == done["credit"]
    assert not [n for n in os.listdir(audio_library.root_path(found["data"])) if n.startswith(".listen-")], "the listen copy is dropped once it is kept"
    cc0 = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    sure(ops_audio.audio_fetch, found["path"], fid(found), "c1", confirm=True)
    plain = ops_audio.audio_keep(found["path"], fid(found), "c1", item_id="calm-one", confirm=True, channel="terminal")
    assert plain["item"]["id"] == "calm-one" and plain["credit"] is None and audio_library.get(found["data"], "calm-one")["author"] is None and cc0["found"] == 2


def test_the_same_downloaded_file_twice_is_the_same_item(found):
    found["fake"].same_bytes = {"music-a", "music-b"}
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    sure(ops_audio.audio_fetch, found["path"], fid(found), "c1", confirm=True)
    first = ops_audio.audio_keep(found["path"], fid(found), "c1", confirm=True, channel="terminal")
    again = sure(ops_audio.audio_fetch, found["path"], fid(found), "c2", confirm=True)
    assert again["already"] == first["item"]["id"]
    second = ops_audio.audio_keep(found["path"], fid(found), "c2", confirm=True, channel="terminal")
    assert second["replayed"] is True and second["item"] == first["item"] and len(ops_audio.audio_list(found["path"])["items"]) == 1
    twice = ops_audio.audio_keep(found["path"], fid(found), "c1", confirm=True, channel="terminal")
    assert twice["replayed"] is True and len(found["engine"].of("audio-normalise")) == 2


def test_a_file_under_another_licence_than_the_candidate_or_bigger_than_the_cap_is_refused_and_keeps_nothing(found):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    found["fake"].licence_of["music-a"] = "cc-by-nc-4.0"
    assert "licence_refused" in refused(sure, ops_audio.audio_fetch, found["path"], fid(found), "c1", confirm=True)
    found["fake"].fail["fetch"] = "too_big"
    assert "fetch_too_big" in refused(sure, ops_audio.audio_fetch, found["path"], fid(found), "c2", confirm=True)
    assert "no_candidate" in refused(sure, ops_audio.audio_fetch, found["path"], fid(found), "c6", confirm=True)
    assert ops_audio.audio_list(found["path"])["items"] == [] and not [n for n in os.listdir(audio_library.root_path(found["data"])) if n.startswith(".listen-")]


def test_a_candidate_of_another_find_or_kind_is_not_found_and_the_acceptance_is_asked_again_at_fetch(found):
    assert "no_find" in refused(sure, ops_audio.audio_fetch, found["path"], "0" * 12, "c1", confirm=True)
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    for bad in ("c0", "c7", "music-a", "https://tune.example/s/1", ""):
        assert refused(sure, ops_audio.audio_fetch, found["path"], fid(found), bad, confirm=True), bad
    path = Path(found["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["media"]["stock"] = ["tune", "shelf"]
    path.write_text(json.dumps(raw), encoding="utf-8")      # the sources changed after the find: the acceptance no longer holds
    assert "--widen" in refused(sure, ops_audio.audio_fetch, found["path"], fid(found), "c1", confirm=True)
    assert found["fake"].of("fetch") == []


def test_no_key_reaches_an_answer_a_file_of_the_library_or_a_call(found):
    answers = [ops_audio.audio_find(found["path"], "music", "calm piano"), sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True), ops_audio.audio_fetch(found["path"], fid(found), "c2"),
               sure(ops_audio.audio_fetch, found["path"], fid(found), "c2", confirm=True), ops_audio.audio_keep(found["path"], fid(found), "c2"), ops_audio.audio_keep(found["path"], fid(found), "c2", confirm=True, channel="terminal"), ops_audio.audio_list(found["path"])]
    assert KEY_MARK not in json.dumps(answers) and KEY_MARK not in json.dumps(found["fake"].calls)
    assert KEY_MARK not in tree_text(audio_library.root_path(found["data"]))


def test_the_widening_item_of_a_source_that_serves_sounds_changes_its_group_and_says_what_goes_where(found):
    cfg = project_config.load(found["path"])
    items = policy_widening.stock_items(cfg)["items"] if hasattr(policy_widening, "stock_items") and isinstance(policy_widening.stock_items(cfg), dict) else policy_widening.stock_items(cfg)
    [item] = [i for i in items if "tune" in json.dumps(i)]
    assert item["group"].startswith("stock=tune@") and item["group"].endswith(policy_widening.AUDIO_SUFFIX)
    assert "when you confirm a sound search" in item["means"] and "audio library" in item["means"] and WARNING in item["means"] and item["means"].count(WARNING) == 1


def test_a_handle_is_bound_to_the_find_the_person_saw_and_a_stale_or_unknown_find_is_refused(found):
    first = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert audio_library.FOUND.fullmatch(".found-%s.json" % first["find"])
    again = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert again["find"] != first["find"], "one run of the search is its own find"
    other = sure(ops_audio.audio_find, found["path"], "sfx", "door slam", confirm=True)
    assert "stale_find" in refused(sure, ops_audio.audio_fetch, found["path"], first["find"], "c1", confirm=True)
    assert "stale_find" in refused(ops_audio.audio_keep, found["path"], first["find"], "c1", confirm=True, channel="terminal")
    assert ops_audio.audio_fetch(found["path"], again["find"], "c1")["kind"] == "music" and ops_audio.audio_fetch(found["path"], other["find"], "c1")["kind"] == "sfx"
    assert "no_find" in refused(sure, ops_audio.audio_fetch, found["path"], "f" * 12, "c1", confirm=True)
    for bad in ("", "c1", "../x", "F" * 12, 7, None):
        assert "12 hexadecimal" in refused(sure, ops_audio.audio_fetch, found["path"], bad, "c1", confirm=True), bad
    assert "no_candidate" in refused(sure, ops_audio.audio_fetch, found["path"], again["find"], "c5", confirm=True)
    assert found["fake"].of("fetch") == []


def test_an_author_longer_than_the_librarys_cap_is_cut_before_the_keep_and_nothing_is_left_behind(found):
    long_author = "Ione " + "M" * 105
    found["fake"].rows[("tune", "music")] = [FakeTune.row("long-author", "music", author=long_author, licence="cc-by-4.0")]
    done = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert len(done["candidates"][0]["author"]) <= audio_library.AUTHOR_MAX
    sure(ops_audio.audio_fetch, found["path"], done["find"], "c1", confirm=True)
    kept_one = ops_audio.audio_keep(found["path"], done["find"], "c1", confirm=True, channel="terminal")
    assert kept_one["stored"] is True and len(audio_library.get(found["data"], kept_one["item"]["id"])["author"]) <= audio_library.AUTHOR_MAX
    assert [n for n in os.listdir(audio_library.root_path(found["data"])) if n.startswith("audio-") and n.endswith(".wav")] == [audio_library.get(found["data"], kept_one["item"]["id"])["file"]]


def test_two_fetches_at_the_same_time_keep_both_listen_records(found):
    import threading
    done = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    errors = []

    def run(handle):
        try:
            sure(ops_audio.audio_fetch, found["path"], done["find"], handle, confirm=True)
        except Exception as e:      # noqa: BLE001  (the test reports it)
            errors.append(e)
    threads = [threading.Thread(target=run, args=(h,)) for h in ("c1", "c2")]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == []
    [(name, doc, _)] = audio_library.read_founds(found["data"])
    assert all(isinstance(r.get("listen"), dict) for r in doc["candidates"]), "both candidates keep their listen record"


def test_a_source_that_refuses_is_named_with_its_closed_code_and_the_other_results_stay(found):
    found["fake"].fail["search"] = "not_ready"
    done = sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    assert done["candidates"] == [] and done["refused"] == [{"source": "tune", "code": "not_ready"}] and done["dropped"]["source"] == 1
    found["fake"].fail.clear()
    assert sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)["refused"] == []
