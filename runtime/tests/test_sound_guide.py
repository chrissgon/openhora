"""The sound guide (package VQ-P5-4a; shared/references/video-sound.json, runtime/sound_guide.py, runtime/audio_library.py index version 3, runtime/audio_set.py `prefill`, runtime/step_media.py,
runtime/ops_audio.py `audio-role` and `audio-starter`): the guide's own check, the description and the role of a library item, the pre-fill of a new video's review, the hint, and the starter set's
fetch. Offline: the sources are a fake of the class `stock:media` that writes a synthetic tone, the renderer is the fake of media_kit, every name is invented and every host ends in `.example`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_sound_guide.py
"""
from __future__ import annotations

from confirm_kit import sure
import copy
import json
import os
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import add_item, audio_library, audio_set, ops_audio, refused, tone, use_engine
from media_kit import media, ops, ops_core, open_items, run_task, step_media, task_row, to_review, work_file, world  # noqa: F401  (world is a fixture)
from media_stock_kit import accepted, configure
from test_ops_audio_found import FakeTune, source_data
from test_step_media_audio import approve, edit, go_on

operations = st.load("operations")
captions = st.load("captions")
sound_guide = st.load("sound_guide")
ops_media_edit = st.load("ops_media_edit")
ops_media_stock = st.load("ops_media_stock")
REPO = Path(__file__).resolve().parents[2]
GUIDE = json.loads((REPO / "shared" / "references" / "video-sound.json").read_text(encoding="utf-8"))
HEX = "ab" * 32


def entry(**more) -> dict:
    return {**{"source": "tune", "kind": "sfx", "item": "swish", "role": "whoosh", "licence": "cc0-1.0", "source_sha256": HEX, "description": "a short soft air sweep"}, **more}


def guide_with(**more) -> dict:
    return {**copy.deepcopy(GUIDE), **more}


def put_guide(world, doc) -> None:
    """The guide of the world's workbench (the stand-in tree): the doc as given, or no file at all for None."""
    path = Path(world["tree"]) / sound_guide.REL
    path.parent.mkdir(parents=True, exist_ok=True)
    if doc is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(doc), encoding="utf-8")


def role_of(world, item_id, role) -> dict:
    return ops_audio.audio_role(world["path"], item_id, role=role, confirm=True)


# --- the guide ----------------------------------------------------------------------------------------------------------------------------------------------------------------------


def test_the_shipped_guide_passes_its_own_check_and_matches_the_code_it_stands_beside():
    assert sound_guide.check(copy.deepcopy(GUIDE)) == GUIDE and [(e["role"], e["kind"], e["licence"]) for e in GUIDE["starter"]] == [("whoosh", "sfx", "cc0-1.0"), ("ding", "sfx", "cc0-1.0")]      # chosen by listening on 2026-12-13 (VQ-P5-4b): no bed (D2)
    assert all(GUIDE["roles"][e["role"]]["kind"] == "sfx" for e in GUIDE["starter"])
    assert set(GUIDE["defaults"]["events"]) == set(captions.AUDIO_EVENTS) and sound_guide.EVENTS == captions.AUDIO_EVENTS
    assert sound_guide.ROLE.pattern == audio_library.ROLE.pattern and sound_guide.ITEM.pattern == ops_media_stock.ITEM.pattern and sound_guide.SOURCE.pattern == audio_library.SOURCE.pattern
    assert GUIDE["defaults"] == {"bed": "bed", "events": {"cut": None, "card": "whoosh", "keyword": "ding", "transition": None}}
    assert sound_guide.load(REPO) == GUIDE


def bad(doc):
    with pytest.raises(sound_guide.GuideError) as e:
        sound_guide.check(doc)
    assert e.value.code == "guide_invalid"


def test_a_guide_that_does_not_match_is_refused_with_one_closed_code():
    base = guide_with(starter=[entry()])
    sound_guide.check(copy.deepcopy(base))
    bad(dict(copy.deepcopy(GUIDE), extra=1))                                                         # an unknown key
    bad({k: v for k, v in GUIDE.items() if k != "starter"})
    bad(guide_with(roles={**GUIDE["roles"], "odd": {"kind": "voice", "words": "x"}}))                   # a bad role kind
    bad(guide_with(roles={**GUIDE["roles"], "Bad Role": {"kind": "sfx", "words": "x"}}))
    bad(guide_with(roles={**GUIDE["roles"], "odd": {"kind": "sfx", "words": "x" * 61}}))
    bad(guide_with(roles={**GUIDE["roles"], "odd": {"kind": "sfx", "words": "x", "extra": 1}}))
    bad(guide_with(roles={f"r{n}": {"kind": "sfx", "words": "x"} for n in range(13)}))               # more than twelve roles
    bad(guide_with(defaults={"bed": "whoosh", "events": GUIDE["defaults"]["events"]}))               # the bed is a music role
    bad(guide_with(defaults={"bed": "bed", "events": dict(GUIDE["defaults"]["events"], card="bed")}))  # an event is a sfx role
    bad(guide_with(defaults={"bed": "bed", "events": {"card": "whoosh"}}))                           # exactly the keys of AUDIO_EVENTS
    bad(guide_with(starter=[entry(licence="cc-by-4.0")]))                                           # CC0 and public domain only (D2)
    bad(guide_with(starter=[entry(licence="pexels-license")]))
    bad(guide_with(starter=[entry(), entry(item="swoosh")]))                                          # two entries, one role
    bad(guide_with(starter=[entry(role="bed")]))                                                      # a role of the other kind
    bad(guide_with(starter=[entry(role="nope")]))
    bad(guide_with(starter=[entry(extra=1)]))
    bad(guide_with(starter=[entry(source_sha256="nothex")]))
    bad(guide_with(starter=[entry(description="x" * 61)]))
    bad(guide_with(starter=[entry(item="a b")]))
    sound_guide.check(guide_with(starter=[entry(licence="pdm-1.0")]))                                 # public domain also asks for no credit


def test_a_starter_file_listed_twice_is_refused():
    bad(guide_with(starter=[entry(), entry(role="ding", item="chime")]))      # the same sha256 twice
    bad(guide_with(starter=[entry(), entry(role="ding", source_sha256="cd" * 32)]))      # the same source and item twice
    sound_guide.check(guide_with(starter=[entry(), entry(role="ding", item="chime", source_sha256="cd" * 32)]))


def test_a_missing_or_unreadable_guide_is_a_closed_refusal(tmp_path):
    with pytest.raises(sound_guide.GuideError) as e:
        sound_guide.load(tmp_path)
    assert e.value.code == "guide_missing"
    (tmp_path / "shared" / "references").mkdir(parents=True)
    (tmp_path / sound_guide.REL).write_text("{not json", encoding="utf-8")
    with pytest.raises(sound_guide.GuideError) as e:
        sound_guide.load(tmp_path)
    assert e.value.code == "guide_invalid"


# --- the library: description and role ----------------------------------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def lib(world, monkeypatch):
    use_engine(world, monkeypatch)
    put_guide(world, GUIDE)
    return world


def test_the_index_is_version_3_and_a_description_is_one_printable_line_of_at_most_60_characters(lib):
    assert audio_library.VERSION == 3
    path = tone(Path(lib["tmp"]) / "calm-loop.wav")
    for words in ("x" * 61, "two\nlines", " padded", "", 7, "bell\x07"):
        assert "usage" in refused(ops_audio.audio_import, lib["path"], path, "music", "my track", confirm=True, description=words, channel="terminal"), repr(words)
    assert not Path(audio_library.root_path(lib["data"])).exists()
    done = ops_audio.audio_import(lib["path"], path, "music", "my track", confirm=True, description="x" * 60, channel="terminal")
    assert done["item"]["description"] == "x" * 60 and done["item"]["role"] is None
    listed = ops_audio.audio_list(lib["path"])["items"][0]
    assert listed["description"] == "x" * 60 and listed["role"] is None
    other = ops_audio.audio_import(lib["path"], tone(Path(lib["tmp"]) / "pop.wav", hertz=900.0), "sfx", "my pop", confirm=True, channel="terminal")
    assert other["item"]["description"] is None


def test_a_cleaned_title_is_a_description_and_never_more_than_one_line_of_60():
    assert audio_library.clean_description("  Soft \t whoosh\nsweep  ") == "Soft whoosh sweep"
    assert audio_library.clean_description("x" * 100) == "x" * 60 and audio_library.clean_description(" \n") is None and audio_library.clean_description(None) is None
    assert audio_library.clean_description("a" * 59 + " b") == "a" * 59      # cut, then stripped


def test_a_role_is_held_by_one_item_and_setting_it_moves_it_in_one_write(lib):
    add_item(lib, "sfx", "pop", hertz=880.0)
    add_item(lib, "sfx", "swish", hertz=220.0)
    first = role_of(lib, "pop", "whoosh")
    assert first["changed"] is True and first["item"]["role"] == "whoosh" and first["cleared"] is None
    moved = role_of(lib, "swish", "whoosh")
    assert moved["item"]["id"] == "swish" and moved["cleared"] == "pop"
    held = {i["id"]: i["role"] for i in ops_audio.audio_list(lib["path"])["items"]}
    assert held == {"pop": None, "swish": "whoosh"}
    cleared = ops_audio.audio_role(lib["path"], "swish", clear=True, confirm=True)
    assert cleared["item"]["role"] is None and cleared["cleared"] is None
    assert {i["role"] for i in audio_library.items(lib["data"])} == {None}


def test_the_role_check_refuses_an_unknown_role_a_role_of_the_other_kind_and_a_bad_call(lib):
    add_item(lib, "sfx", "pop", hertz=880.0)
    add_item(lib, "music", "calm-loop")
    assert "unknown_role" in refused(ops_audio.audio_role, lib["path"], "pop", role="boing", confirm=True)
    assert "role_kind" in refused(ops_audio.audio_role, lib["path"], "pop", role="bed", confirm=True)
    assert "role_kind" in refused(ops_audio.audio_role, lib["path"], "calm-loop", role="whoosh", confirm=True)
    assert "usage" in refused(ops_audio.audio_role, lib["path"], "pop", role="Bad Role", confirm=True)
    assert "give either" in refused(ops_audio.audio_role, lib["path"], "pop", confirm=True)
    assert "give either" in refused(ops_audio.audio_role, lib["path"], "pop", role="whoosh", clear=True, confirm=True)
    assert "not_found" in refused(ops_audio.audio_role, lib["path"], "ghost", role="whoosh", confirm=True)
    assert "guide_missing" not in refused(ops_audio.audio_role, lib["path"], "pop", role="boing")
    put_guide(lib, None)
    assert "guide_missing" in refused(ops_audio.audio_role, lib["path"], "pop", role="whoosh", confirm=True)
    put_guide(lib, {"version": 1})
    assert "guide_invalid" in refused(ops_audio.audio_role, lib["path"], "pop", role="whoosh", confirm=True)
    assert {i["role"] for i in audio_library.items(lib["data"])} == {None}


def test_audio_role_without_confirm_changes_nothing_and_says_who_loses_the_role(lib):
    add_item(lib, "sfx", "pop", hertz=880.0)
    add_item(lib, "sfx", "swish", hertz=220.0)
    role_of(lib, "pop", "whoosh")
    before = (Path(audio_library.root_path(lib["data"])) / "library.json").read_bytes()
    seen = ops_audio.audio_role(lib["path"], "swish", role="whoosh")
    assert seen["changed"] is False and seen["role"] == "whoosh" and seen["was"] is None and seen["takes_role_from"] == "pop" and seen["warning"]
    again = ops_audio.audio_role(lib["path"], "pop", clear=True)
    assert again["changed"] is False and again["role"] is None and again["was"] == "whoosh" and again["takes_role_from"] is None
    assert (Path(audio_library.root_path(lib["data"])) / "library.json").read_bytes() == before


def test_import_and_keep_take_a_role_with_the_same_checks_and_the_same_file_again_takes_it(lib):
    path = tone(Path(lib["tmp"]) / "pop.wav", hertz=880.0)
    assert "role_kind" in refused(ops_audio.audio_import, lib["path"], path, "sfx", "my pop", confirm=True, role="bed", channel="terminal")
    assert "unknown_role" in refused(ops_audio.audio_import, lib["path"], path, "sfx", "my pop", confirm=True, role="boing", channel="terminal")
    seen = ops_audio.audio_import(lib["path"], path, "sfx", "my pop", role="whoosh", description="my pop")
    assert seen["stored"] is False and seen["preview"]["role"] == "whoosh" and seen["preview"]["description"] == "my pop" and seen["preview"]["takes_role_from"] is None
    assert not Path(audio_library.root_path(lib["data"])).exists()
    done = ops_audio.audio_import(lib["path"], path, "sfx", "my pop", confirm=True, role="whoosh", channel="terminal")
    assert done["item"]["role"] == "whoosh"
    second = tone(Path(lib["tmp"]) / "swish.wav", hertz=330.0)
    ops_audio.audio_import(lib["path"], second, "sfx", "my swish", confirm=True, channel="terminal")
    again = ops_audio.audio_import(lib["path"], second, "sfx", "my swish", confirm=True, role="whoosh", channel="terminal")      # the same file again is the same item, and the role asked for moves to it
    assert again["replayed"] is True and again["item"]["id"] == "swish" and again["item"]["role"] == "whoosh"
    assert {i["id"]: i["role"] for i in audio_library.items(lib["data"])} == {"pop": None, "swish": "whoosh"}


# --- the pre-fill: audio_set.prefill ------------------------------------------------------------------------------------------------------------------------------------------------


def item(item_id, kind, role):
    return {"id": item_id, "kind": kind, "role": role}


def test_prefill_fills_the_bed_and_each_event_whose_role_is_held():
    got = audio_set.prefill(GUIDE, [item("calm-loop", "music", "bed"), item("pop", "sfx", "ding"), item("swish", "sfx", "whoosh"), item("plain", "sfx", None)])
    assert got == {"bed": {"item": "calm-loop"}, "sfx_by_event": {"card": "swish", "keyword": "pop"}}
    assert captions.check_review(dict(captions.new_review(), audio=got))["audio"] == got      # the filled `audio` is a review's audio, unchanged
    assert audio_set.prefill(GUIDE, [item("swish", "sfx", "whoosh")]) == {"sfx_by_event": {"card": "swish"}}
    assert audio_set.prefill(GUIDE, [item("calm-loop", "music", "bed")]) == {"bed": {"item": "calm-loop"}}


def test_prefill_is_empty_when_no_role_is_held_and_reads_the_kind_as_well_as_the_role():
    assert audio_set.prefill(GUIDE, []) == {} and audio_set.prefill(GUIDE, [item("a", "sfx", None), item("b", "music", None)]) == {}
    assert audio_set.prefill(GUIDE, [item("a", "sfx", "bed"), item("b", "music", "whoosh")]) == {}      # a role on an item of the other kind is never used
    none = guide_with(defaults={"bed": None, "events": {e: None for e in captions.AUDIO_EVENTS}})
    assert audio_set.prefill(none, [item("calm-loop", "music", "bed"), item("swish", "sfx", "whoosh")]) == {}


# --- the pre-fill in a new video ---------------------------------------------------------------------------------------------------------------------------------------------------


def with_roles(world):
    add_item(world, "music", "calm-loop")
    add_item(world, "sfx", "pop", hertz=880.0)
    add_item(world, "sfx", "swish", hertz=220.0)
    role_of(world, "calm-loop", "bed")
    role_of(world, "swish", "whoosh")
    role_of(world, "pop", "ding")


def test_a_new_videos_review_comes_pre_filled_and_the_set_is_approved_by_its_hash(lib, monkeypatch):
    with_roles(lib)
    task = to_review(lib)
    review = json.loads(work_file(lib, "review.json").read_text())
    assert review["audio"] == {"bed": {"item": "calm-loop"}, "sfx_by_event": {"card": "swish", "keyword": "pop"}}
    [question] = open_items(lib, task)
    assert "filled in from the sound guide" in question["body"]
    shown = ops_audio.video_audio_approve(lib["path"], task)
    assert shown["needed"] is True and shown["approved"] is False and [i["id"] for i in shown["set"]["items"]] == ["calm-loop", "pop", "swish"]
    assert "role" not in shown["set"]["items"][0] and "description" not in shown["set"]["items"][0]      # an item's text and role are not in the set, so the approval's hash is what it was
    _, done = approve(lib, task)
    assert done["approved"] is True
    view = ops_media_edit.view(ops_core.context(lib["path"]), task)
    assert view["view"]["audio"]["bed"]["item"] == "calm-loop" and view["view"]["audio"]["events"]["card"]["item"] == "swish" and view["view"]["audio"]["events"]["cut"] is None
    out = go_on(lib, task)      # the video continues once the sounds are approved, as for a set the person chose
    assert out["ok"] is True and out.get("stopped") != "review"


def test_a_video_continues_only_after_the_pre_filled_sounds_are_approved(lib):
    with_roles(lib)
    task = to_review(lib)
    [question] = open_items(lib, task)
    ops.answer(lib["path"], question["id"], "continue")
    stopped = run_task(lib, task)      # the answer is recorded; the run is the one that checks the approval
    assert "audio_not_approved" in json.dumps(stopped), stopped
    assert task_row(lib, task)["state"] == "failed"


def test_a_choice_the_person_removed_is_never_put_back_and_a_review_that_exists_is_never_filled(lib):
    with_roles(lib)
    task = to_review(lib)
    edit(lib, task, [{"op": "audio_bed", "item": None}])
    assert "bed" not in json.loads(work_file(lib, "review.json").read_text())["audio"]
    add_item(lib, "music", "second-loop", hertz=330.0)
    role_of(lib, "second-loop", "bed")      # the library moved on; the review that exists is not filled again
    got = step_media._prefill_sounds(ops_media_edit.ops_step_seams.MediaStore(ops_core.context(lib["path"])), lib["rid"], {"steps": {"analyse": {"result": {"has_audio": True}}}})
    assert got is None
    assert "bed" not in json.loads(work_file(lib, "review.json").read_text())["audio"]
    edit(lib, task, [{"op": "audio_event", "event": "card", "item": None}, {"op": "audio_event", "event": "keyword", "item": None}])
    assert json.loads(work_file(lib, "review.json").read_text())["audio"] in ({}, {"sfx_by_event": {}})


def test_nothing_is_filled_when_no_role_is_held_the_recording_has_no_sound_or_there_is_no_guide(lib):
    add_item(lib, "music", "calm-loop")      # a library with no role
    task = to_review(lib)
    assert not work_file(lib, "review.json").exists()
    assert ops_audio.video_audio_approve(lib["path"], task)["needed"] is False


def test_a_recording_with_no_sound_and_a_checkout_with_no_guide_fill_nothing(lib):
    with_roles(lib)
    lib["engine"].has_audio = False
    task = to_review(lib)
    assert not work_file(lib, "review.json").exists() and task


def test_a_checkout_with_no_guide_fills_nothing_and_a_guide_that_does_not_match_says_so(lib):
    with_roles(lib)
    put_guide(lib, None)
    to_review(lib)
    assert not work_file(lib, "review.json").exists()


def test_a_guide_that_does_not_match_fills_nothing_and_the_question_says_so(lib):
    with_roles(lib)
    put_guide(lib, {"version": 1})
    task = to_review(lib)
    assert not work_file(lib, "review.json").exists()
    [question] = open_items(lib, task)
    assert "sound guide could not be read" in question["body"]


class Missing(Exception):
    code = "not_found"


def test_a_review_that_appears_between_the_check_and_the_write_is_never_overwritten(lib):
    with_roles(lib)
    store = ops_media_edit.ops_step_seams.MediaStore(ops_core.context(lib["path"]))
    task = to_review(lib)      # filled once
    edit(lib, task, [{"op": "audio_bed", "item": None}])
    before = work_file(lib, "review.json").read_bytes()
    assert media.create_work(lib["data"], lib["rid"], "review.json", b"{}") is None      # the exclusive create finds the file and changes nothing
    real = step_media._exists
    step_media._exists = lambda *a: False      # the check said "absent" and a captions-edit had landed since
    try:
        assert step_media._prefill_sounds(store, lib["rid"], {"steps": {"analyse": {"result": {"has_audio": True}}}}) is None
    finally:
        step_media._exists = real
    assert work_file(lib, "review.json").read_bytes() == before
    assert not [n for n in os.listdir(work_file(lib, "review.json").parent) if n.endswith(".new")]


def test_prefill_writes_through_the_stores_one_write_and_only_once():
    class Store:
        def __init__(self, exists):
            self.written, self.exists = [], exists

        def sound_guide(self):
            return GUIDE

        def audio_listing(self):
            return [item("calm-loop", "music", "bed")]

        def write_new(self, rid, name, data):
            self.written.append((rid, name, json.loads(data)))
            return "sha"

        def read(self, rid, name, limit=None):
            raise AssertionError("not read")

        def path(self, rid, name, must_exist=True):
            if not self.exists:
                raise Missing()
            return "x"

    state = {"steps": {"analyse": {"result": {"has_audio": True}}}}
    fresh = Store(False)
    assert step_media._prefill_sounds(fresh, "r1", state) == step_media.PREFILLED_LINE
    [(rid, name, doc)] = fresh.written
    assert (rid, name) == ("r1", "review.json") and doc["audio"] == {"bed": {"item": "calm-loop"}} and doc["revision"] == 0
    kept = Store(True)
    assert step_media._prefill_sounds(kept, "r1", state) is None and kept.written == []


# --- the hint ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------


def test_the_hint_is_there_only_with_a_starter_set_and_no_held_role(lib):
    task = to_review(lib)
    ctx = ops_core.context(lib["path"])
    put_guide(lib, guide_with(starter=[]))
    assert "audio_starter" not in ops_media_edit.view(ctx, task)      # an empty starter list: nothing to say
    put_guide(lib, guide_with(starter=[entry()]))
    line = ops_media_edit.view(ctx, task)["audio_starter"]
    assert "no starter sounds yet" in line and "audio-starter" not in line and lib["path"] not in line, "what to do, never a command or a path"
    add_item(lib, "sfx", "pop", hertz=880.0)
    role_of(lib, "pop", "whoosh")      # the library holds a role of the starter set: no hint
    assert "audio_starter" not in ops_media_edit.view(ctx, task)
    ops_audio.audio_role(lib["path"], "pop", clear=True, confirm=True)
    assert "audio_starter" in ops_media_edit.view(ctx, task)
    put_guide(lib, {"version": 1})      # a guide that cannot be read says nothing
    assert "audio_starter" not in ops_media_edit.view(ctx, task)


# --- the starter set ---------------------------------------------------------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def start(world, monkeypatch):
    use_engine(world, monkeypatch)
    configure(world, monkeypatch, ["tune"], True, {"tune": source_data()})
    fake = FakeTune(world["tmp"])
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: fake)
    return dict(world, fake=fake)


def pinned(start, item, kind) -> str:
    """The sha256 of the file the fake source serves for `item` (a tone chosen by the item's name)."""
    scratch = Path(start["tmp"]) / "pinned"
    scratch.mkdir(exist_ok=True)
    got = start["fake"].call("tune", "fetch", ["--kind", kind, "--item", item, "--out", str(scratch), "--max-bytes", str(1 << 24)], 5)
    start["fake"].calls.clear()
    return got["sha256"]


def starter_guide(start, **change) -> dict:
    rows = [entry(item="swish", role="whoosh", kind="sfx", description="a short soft air sweep", source_sha256=pinned(start, "swish", "sfx")),
            entry(item="chime", role="ding", kind="sfx", description="a light bell", source_sha256=pinned(start, "chime", "sfx")),
            entry(item="drift", role="bed", kind="music", description="a calm steady pad", source_sha256=pinned(start, "drift", "music"))]
    doc = guide_with(starter=rows)
    doc.update(change)
    put_guide(start, doc)
    return doc


def test_an_empty_starter_list_says_there_is_no_starter_set_and_sends_nothing(start):
    put_guide(start, guide_with(starter=[]))
    for confirm in (False, True):
        got = sure(ops_audio.audio_starter, start["path"], confirm=confirm, channel="terminal")
        assert got["entries"] == [] and "no starter set" in got["message"].lower() and got["sources"] == []
    assert start["fake"].calls == []


def test_the_preview_sends_nothing_and_lists_each_entry_with_the_sources_and_their_warnings(start):
    starter_guide(start)
    seen = ops_audio.audio_starter(start["path"])
    assert seen["confirmed"] is False and seen["sources"] == ["tune"] and seen["warnings"][0]["source"] == "tune"
    assert [(e["role"], e["kind"], e["licence"], e["source"], e["held"]) for e in seen["entries"]] == [("whoosh", "sfx", "cc0-1.0", "tune", None), ("ding", "sfx", "cc0-1.0", "tune", None),
                                                                                                          ("bed", "music", "cc0-1.0", "tune", None)]
    assert start["fake"].calls == [] and ops_audio.audio_list(start["path"])["items"] == []


def test_the_fetch_keeps_each_entry_as_a_cc0_sound_with_its_description_and_role_and_no_credit(start):
    starter_guide(start)
    done = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in done["entries"]] == ["kept", "kept", "kept"] and done["kept"] == 3
    items = {i["role"]: i for i in audio_library.items(start["data"])}
    assert set(items) == {"whoosh", "ding", "bed"}
    swish = items["whoosh"]
    assert swish["author"] is None and swish["credit"] is None and swish["source"] == "tune" and swish["description"] == "a short soft air sweep" and swish["kind"] == "sfx"
    assert swish["licence"] == "cc0-1.0, tune item swish" and items["bed"]["kind"] == "music"
    fetches = start["fake"].of("fetch")
    assert [f["flags"][f["flags"].index("--item") + 1] for f in fetches] == ["swish", "chime", "drift"]      # in the guide's order
    assert fetches[0]["flags"][fetches[0]["flags"].index("--max-bytes") + 1] == str(st.load("media_stock").AUDIO_BYTES["sfx"])
    assert audio_set.prefill(sound_guide.load(start["tree"]), list(items.values())) == {"bed": {"item": items["bed"]["id"]}, "sfx_by_event": {"card": swish["id"], "keyword": items["ding"]["id"]}}


def test_the_shipped_shape_of_two_effects_and_no_bed_keeps_both_with_no_author_and_no_credit(start):
    rows = [entry(item="swish", role="whoosh", description="Short swipe whoosh, a quick air sweep", source_sha256=pinned(start, "swish", "sfx")),
            entry(item="chime", role="ding", description="Short bright chime, like a correct answer", source_sha256=pinned(start, "chime", "sfx"))]
    put_guide(start, guide_with(starter=rows))
    done = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in done["entries"]] == ["kept", "kept"] and done["kept"] == 2
    items = audio_library.items(start["data"])
    assert sorted(i["role"] for i in items) == ["ding", "whoosh"] and all(i["author"] is None and i["credit"] is None and i["kind"] == "sfx" for i in items)


def test_a_held_entry_is_skipped_and_nothing_is_sent_for_it(start):
    starter_guide(start)
    sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    start["fake"].calls.clear()
    seen = ops_audio.audio_starter(start["path"])
    assert [e["held"] is not None for e in seen["entries"]] == [True, True, True] and seen["sources"] == []
    again = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in again["entries"]] == ["held", "held", "held"] and again["kept"] == 0
    assert start["fake"].calls == [] and len(audio_library.items(start["data"])) == 3


def test_a_role_the_person_already_gave_stays_with_the_persons_sound(start):
    starter_guide(start)
    add_item(start, "sfx", "my-whoosh", hertz=444.0)
    role_of(start, "my-whoosh", "whoosh")
    done = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    first = done["entries"][0]
    assert first["status"] == "kept" and first["role"] is None and first["role_kept_by"] == "my-whoosh"
    held = {i["id"]: i["role"] for i in audio_library.items(start["data"])}
    assert held["my-whoosh"] == "whoosh" and sorted(r for r in held.values() if r) == ["bed", "ding", "whoosh"] and list(held.values()).count(None) == 1


def test_a_source_the_project_does_not_use_or_has_not_accepted_is_stock_off_and_nothing_is_sent(world, monkeypatch):
    use_engine(world, monkeypatch)
    fake = FakeTune(world["tmp"])
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: fake)
    state = dict(world, fake=fake)
    configure(world, monkeypatch, ["tune"], False, {"tune": source_data()})      # listed, but the configuration's widening is not accepted: the whole call is refused first
    starter_guide(state)
    assert "--widen" in refused(sure, ops_audio.audio_starter, world["path"], confirm=True, channel="terminal") and fake.calls == []
    accepted(world)
    real = ops_media_stock._unaccepted
    monkeypatch.setattr(ops_media_stock, "_unaccepted", lambda ctx, names: ["tune's widening item"])      # the source's own item is not accepted
    got = sure(ops_audio.audio_starter, world["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in got["entries"]] == ["stock_off"] * 3 and got["kept"] == 0 and fake.calls == []
    monkeypatch.setattr(ops_media_stock, "_unaccepted", real)
    configure(world, monkeypatch, [], True, {"tune": source_data()})      # accepted, but the project lists no source for sounds
    got = sure(ops_audio.audio_starter, world["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in got["entries"]] == ["stock_off"] * 3 and fake.calls == [] and audio_library.items(world["data"]) == []


def test_a_changed_file_or_a_changed_licence_is_refused_and_nothing_is_kept(start):
    doc = starter_guide(start)
    doc["starter"][0]["source_sha256"] = "cd" * 32      # the pinned file is not the one the source serves now
    put_guide(start, doc)
    start["fake"].licence_of["chime"] = "cc-by-4.0"      # the licence the source reports now is not the pinned one
    got = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in got["entries"]] == ["changed", "licence_changed", "kept"]      # one failure never stops the others
    assert [i["role"] for i in audio_library.items(start["data"])] == ["bed"]      # only the third entry is kept
    assert all(not n.startswith(".scratch-") for n in os.listdir(audio_library.root_path(start["data"])))


def test_a_library_error_after_a_keep_is_that_entrys_failure_and_never_ends_the_call(start, monkeypatch):
    starter_guide(start)
    add_item(start, "sfx", "my-whoosh", hertz=444.0)
    role_of(start, "my-whoosh", "whoosh")      # the first entry's role is the person's, so the holder is looked up after its keep

    def damaged(*args):
        raise audio_library.LibError("damaged", "unreadable")
    monkeypatch.setattr(ops_audio, "_holder", damaged)
    got = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in got["entries"]] == ["failed", "kept", "kept"] and got["kept"] == 2


def test_the_role_kind_is_checked_again_under_the_lock(lib, monkeypatch):
    add_item(lib, "sfx", "pop", hertz=880.0)
    seen = []
    real = audio_library.set_role
    monkeypatch.setattr(audio_library, "set_role", lambda d, i, r, guard=None: (seen.append(guard), real(d, i, r, guard=guard))[1])
    role_of(lib, "pop", "whoosh")
    assert seen[0] is not None
    music = {"id": "x", "kind": "music"}
    with pytest.raises(ops_core.OpsError):
        seen[0](music)


def test_when_every_starter_sound_is_held_the_preview_says_so_and_not_zero_from_nothing(start):
    starter_guide(start)
    sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    seen = ops_audio.audio_starter(start["path"])
    assert "already" in seen["message"] and "0 " not in seen["message"] and seen["sources"] == []


def test_the_refusals_of_a_source_are_closed_codes_and_do_not_stop_the_others(start):
    starter_guide(start)
    start["fake"].fail["fetch"] = "not_ready"
    got = sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert [e["status"] for e in got["entries"]] == ["not_ready"] * 3
    start["fake"].fail["fetch"] = "timeout"
    assert {e["status"] for e in sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")["entries"]} == {"timeout"}
    start["fake"].fail["fetch"] = "failed"
    assert {e["status"] for e in sure(ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")["entries"]} == {"failed"}
    assert audio_library.items(start["data"]) == []


def test_a_guide_that_does_not_match_sends_nothing(start):
    put_guide(start, guide_with(starter=[entry(licence="cc-by-4.0")]))
    for confirm in (False, True):
        assert "guide_invalid" in refused(sure, ops_audio.audio_starter, start["path"], confirm=confirm, channel="terminal")
    put_guide(start, None)
    assert "guide_missing" in refused(sure, ops_audio.audio_starter, start["path"], confirm=True, channel="terminal")
    assert start["fake"].calls == [] and refused(sure, ops_audio.audio_starter, start["path"], confirm="yes", channel="terminal")


def test_the_starter_set_and_the_role_are_loopback_only_and_wired_like_the_other_audio_operations():
    for name in ("audio-starter", "audio-role"):
        assert name in operations.LAN_REFUSED_OPS and operations.by_name(name)["channels"] == ("terminal", "page")
    assert operations.by_name("audio-starter").get("job") and not operations.by_name("audio-role").get("job")
    service = st.load("service")
    routes = {r["op"]: r for r in service.ROUTES if r["op"] in ("audio-starter", "audio-role", "audio-keep")}
    assert routes["audio-starter"]["pattern"] == "/projects/{p}/audio/starter" and routes["audio-role"]["bind"] == {"item_id": "sound"} and "role" in routes["audio-keep"]["take"]
