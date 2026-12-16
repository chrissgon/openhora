"""The audio library of a project (package VQ-P5-2; runtime/audio_library.py): a per-project store in `<data_dir>/media-library/`, beside the media store and never inside it, with a 0400
marker, items named by their own bytes, one index written whole, no retention, a quota, and the same file imported twice is the same item. Every sound is a synthetic tone made here; the
normalised files are what a fake renderer writes; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_audio_library.py
"""
from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import sha, tone

lib = st.load("audio_library")
media = st.load("media")


@pytest.fixture
def data(tmp_path):
    return str(tmp_path / "data")


def normalised(folder, body: bytes = b"sound") -> dict:
    """What the renderer's `audio-normalise` makes in `folder`: a file named by its own bytes, 0400, and the closed answer."""
    data = b"RIFFnormalised" + body
    digest = sha(data)
    name = f"audio-{digest[:12]}.wav"
    path = Path(folder) / name
    path.write_bytes(data)
    os.chmod(path, 0o400)
    return {"file": name, "sha256": digest, "seconds": 12.5}


def put(data, body=b"sound", kind="music", licence="my own track", **more):
    with lib.scratch(data) as folder:
        return lib.add(data, scratch_path=folder, normalised=normalised(folder, body), kind=kind, licence=licence, source_sha256=sha(body), **more)


def test_the_library_is_a_folder_beside_the_media_store_with_a_read_only_marker(data):
    root = lib.root_of(data)
    assert root == os.path.join(data, "media-library") and os.path.dirname(root) == data
    assert lib.ROOT_NAME != media.ROOT_NAME and not root.startswith(media.root_of(data) + os.sep)
    assert stat.S_IMODE(os.stat(root).st_mode) == 0o700
    marker = Path(root) / lib.MARKER
    assert stat.S_IMODE(marker.stat().st_mode) == 0o400
    assert lib.root_of(data) == root, "made twice: the marker is written once"
    assert lib.items(data) == [] and lib.listing(data) == []
    assert lib.in_library(Path(root) / "audio-000000000000.wav") and not lib.in_library(data)


def test_an_import_stores_the_file_read_only_under_its_own_name_and_the_index_whole(data):
    got = put(data, b"first", licence="my own track, all rights mine")
    item = got["item"]
    assert got["replayed"] is False and item["kind"] == "music" and item["seconds"] == 12.5 and item["source"] == "own"
    assert item["file"] == f"audio-{item['sha256'][:12]}.wav" and item["id"] == "music"
    path = Path(lib.root_path(data)) / item["file"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o400 and path.read_bytes().startswith(b"RIFFnormalised")
    index = Path(lib.root_path(data)) / "library.json"
    assert stat.S_IMODE(index.stat().st_mode) == 0o600
    assert json.loads(index.read_text()) == {"version": 3, "items": [item]}
    assert set(item) == lib.ITEM_KEYS and lib.get(data, "music") == item
    assert not [n for n in os.listdir(lib.root_path(data)) if n.startswith(".scratch-")], "the scratch folder is removed"
    assert lib.path_of(data, item) == str(path) and lib.sha256_of(data, item) == item["sha256"]


def test_the_same_file_twice_is_the_same_item_and_a_new_licence_or_id_changes_nothing(data):
    first = put(data, b"same", licence="first words")["item"]
    again = put(data, b"same", licence="other words", item_id="another")
    assert again["replayed"] is True and again["item"] == first and len(lib.items(data)) == 1
    other_kind = pytest.raises(lib.LibError, put, data, b"same", "sfx")
    assert other_kind.value.code == "exists_other_kind" and first["id"] in str(other_kind.value)
    assert [n for n in os.listdir(lib.root_path(data)) if n.endswith(".wav")] == [first["file"]]


def test_an_id_is_derived_from_the_name_folded_cut_and_numbered_on_a_clash_or_given(data):
    assert lib.derive_id("Whoosh Rápido!.WAV", set()) == "whoosh-rapido"
    assert lib.derive_id("Whoosh Rápido!.WAV", {"whoosh-rapido"}) == "whoosh-rapido-2"
    assert lib.derive_id("a" * 80 + ".wav", set()) == "a" * 32
    assert lib.derive_id("a" * 80 + ".wav", {"a" * 32}) == "a" * 30 + "-2"
    assert lib.derive_id("???.wav", set(), "music") == "music" and lib.derive_id("日本.wav", set()) == "sfx"
    one = put(data, b"1", "sfx", name="/home/a/Click Sound.wav")["item"]
    two = put(data, b"2", "sfx", name="/home/a/Click Sound.wav")["item"]
    three = put(data, b"3", "sfx", name="x.wav", item_id="my-pop")["item"]
    assert (one["id"], two["id"], three["id"]) == ("click-sound", "click-sound-2", "my-pop")
    with pytest.raises(lib.LibError) as e:
        put(data, b"4", "sfx", item_id="my-pop")
    assert e.value.code == "usage"
    for bad in ("", "UPPER", "has space", "a" * 33, "dots.here", None, 3):
        with pytest.raises(lib.LibError):
            lib.check_id(bad)


def test_the_kind_and_the_licence_are_checked(data):
    for bad in ("", " padded", "padded ", "x" * 121, "two\nlines", "tab\there", None, 5):
        with pytest.raises(lib.LibError) as e:
            lib.check_licence(bad)
        assert e.value.code == "usage"
    assert lib.check_licence("Mine, made in 2026 (all rights)") and lib.check_licence("x" * 120)
    with pytest.raises(lib.LibError):
        lib.check_kind("speech")
    with pytest.raises(lib.LibError):
        put(data, b"z", "voice")
    assert lib.items(data) == []


def test_the_quota_refuses_an_import_that_would_pass_it_and_leaves_nothing_behind(data, monkeypatch):
    put(data, b"fits", licence="mine")
    monkeypatch.setattr(lib, "LIBRARY_QUOTA_BYTES", lib.usage(data) + 5)
    with pytest.raises(lib.LibError) as e:
        put(data, b"does not fit at all", licence="mine")
    assert e.value.code == "library_full"
    assert len(lib.items(data)) == 1 and [n for n in os.listdir(lib.root_path(data)) if n.endswith(".wav")] == [lib.items(data)[0]["file"]]


def test_a_wrong_answer_of_the_renderer_is_refused_before_anything_is_stored(data):
    with lib.scratch(data) as folder:
        good = normalised(folder, b"x")
        for bad in (dict(good, sha256="0" * 64), dict(good, file="audio-aaaaaaaaaaaa.wav"), dict(good, seconds=0), dict(good, seconds=9999), dict(good, file="../x.wav"), {}, None):
            with pytest.raises(lib.LibError):
                lib.add(data, scratch_path=folder, normalised=bad, kind="sfx", licence="mine", source_sha256=sha(b"x"))
        Path(folder, good["file"]).chmod(0o600)
        Path(folder, good["file"]).write_bytes(b"swapped after the answer")
        with pytest.raises(lib.LibError) as e:
            lib.add(data, scratch_path=folder, normalised=good, kind="sfx", licence="mine", source_sha256=sha(b"x"))
        assert e.value.code == "refused"
    assert lib.items(data) == [] and not [n for n in os.listdir(lib.root_path(data)) if n.endswith(".wav")]


def test_remove_drops_the_item_and_its_file_and_never_a_stored_render(data):
    one, two = put(data, b"one", "sfx")["item"], put(data, b"two", "sfx")["item"]
    assert lib.remove(data, one["id"]) == one
    assert [i["id"] for i in lib.items(data)] == [two["id"]] and not (Path(lib.root_path(data)) / one["file"]).exists()
    assert (Path(lib.root_path(data)) / two["file"]).exists()
    with pytest.raises(lib.LibError) as e:
        lib.remove(data, one["id"])
    assert e.value.code == "not_found"
    again = put(data, b"one", "sfx")
    assert again["replayed"] is False, "a removed file imported again is a new item"


def test_a_file_the_person_names_is_read_once_and_a_link_a_store_file_or_a_big_one_is_refused(data, tmp_path, monkeypatch):
    src = tone(tmp_path / "ok.wav")
    digest, size = lib.hash_source(src)
    assert digest == sha(Path(src).read_bytes()) and size == Path(src).stat().st_size
    link = tmp_path / "link.wav"
    link.symlink_to(src)
    for bad, code in ((str(link), "unreadable"), (str(tmp_path), "unreadable"), (str(tmp_path / "nope.wav"), "not_found"), ("", "usage"), (None, "usage")):
        with pytest.raises(lib.LibError) as e:
            lib.hash_source(bad)
        assert e.value.code == code
    lib.root_of(data)
    inside = Path(lib.root_path(data)) / "x.wav"
    inside.write_bytes(b"x")
    with pytest.raises(lib.LibError) as e:
        lib.hash_source(str(inside))
    assert e.value.code == "refused"
    monkeypatch.setattr(lib, "SOURCE_MAX_BYTES", 10)
    with pytest.raises(lib.LibError) as e:
        lib.hash_source(src)
    assert e.value.code == "refused"


def test_a_damaged_index_or_a_swapped_file_is_found_and_never_read_as_good(data):
    item = put(data, b"keep")["item"]
    root = Path(lib.root_path(data))
    index = root / "library.json"
    for damaged in ("not json", json.dumps({"version": 1, "items": []}), json.dumps({"version": 2, "items": []}), json.dumps({"version": 3, "items": [dict(item, id="Bad Id")]}),
                    json.dumps({"version": 3, "items": [item, item]}), json.dumps({"version": 3, "items": [dict(item, file="audio-aaaaaaaaaaaa.wav")]}),
                    json.dumps({"version": 3, "items": [dict(item, extra=1)]}), json.dumps({"version": 3, "items": [dict(item, licence="")]}),
                    json.dumps({"version": 3, "items": [{k: v for k, v in item.items() if k != "credit"}]}),      # VQ-P5-3b: an item of the old shape is damaged, never read as an old one
                    json.dumps({"version": 3, "items": [{k: v for k, v in item.items() if k != "role"}]}), json.dumps({"version": 3, "items": [dict(item, description="x" * 61)]}),      # VQ-P5-4a
                    json.dumps({"version": 3, "items": [dict(item, description="two\nlines")]}), json.dumps({"version": 3, "items": [dict(item, role="Bad Role")]}),
                    json.dumps({"version": 3, "items": [dict(item, role="bed"), dict(item, id="other", role="bed", file=item["file"])]}),
                    json.dumps({"version": 3, "items": [dict(item, author="x" * 101)]}), json.dumps({"version": 3, "items": [dict(item, credit="x" * 601, author="a")]}),
                    json.dumps({"version": 3, "items": [dict(item, credit="a credit with no author", author=None)]}), json.dumps({"version": 3, "items": [dict(item, author=7)]})):
        index.write_text(damaged)
        with pytest.raises(lib.LibError) as e:
            lib.items(data)
        assert e.value.code == "unreadable"
    index.write_text(json.dumps({"version": 3, "items": [item]}))
    file = root / item["file"]
    file.chmod(0o600)
    file.write_bytes(b"swapped")
    assert lib.sha256_of(data, item) != item["sha256"]
    file.unlink()
    file.symlink_to(root / "library.json")
    with pytest.raises(lib.LibError):
        lib.sha256_of(data, item)
    with pytest.raises(lib.LibError):
        lib.path_of(data, item)


def test_the_media_store_never_sees_the_library(data):
    from media_fixtures import Body, mp4_head
    media.receive(data, Body(64, mp4_head()), 64)
    before = media.usage(data)
    put(data, b"a sound")
    put(data, b"another sound", "sfx")
    assert lib.usage(data) > 0 and media.usage(data) == before, "the media store's usage is not the library's"
    media.purge(data, now=10 ** 10, busy=lambda task_id: False)      # far in the future: every retention of the store is due
    assert len(lib.items(data)) == 2 and all((Path(lib.root_path(data)) / i["file"]).exists() for i in lib.items(data)), "no sweep, no retention"
    assert os.path.basename(lib.root_path(data)) not in os.listdir(media.root_of(data))


def test_a_symlinked_library_folder_is_refused_before_anything_is_made_or_changed_in_its_target(data, tmp_path):
    target = tmp_path / "elsewhere"
    target.mkdir()
    os.chmod(target, 0o755)
    Path(data).mkdir()
    os.symlink(target, lib.root_path(data))
    before = (sorted(p.name for p in target.iterdir()), stat.S_IMODE(os.stat(target).st_mode))
    for call in (lambda: lib.root_of(data), lambda: lib.scratch(data).__enter__(), lambda: lib.items(data), lambda: lib.listing(data),
                 lambda: put(data), lambda: lib.remove(data, "calm")):
        with pytest.raises(lib.LibError) as e:
            call()
        assert e.value.code == "refused", e.value
    assert lib.usage(data) == 0
    assert (sorted(p.name for p in target.iterdir()), stat.S_IMODE(os.stat(target).st_mode)) == before == ([], 0o755)      # nothing written, nothing chmodded in the target
    assert os.path.islink(lib.root_path(data))


def test_a_file_in_place_of_the_library_folder_is_refused_too(data):
    Path(data).mkdir()
    Path(lib.root_path(data)).write_text("not a folder")
    with pytest.raises(lib.LibError) as e:
        lib.root_of(data)
    assert e.value.code == "refused" and Path(lib.root_path(data)).read_text() == "not a folder"


def test_a_stale_scratch_folder_is_swept_and_never_counted_in_the_quota(data):
    root = Path(lib.root_of(data))
    empty = lib.usage(data)      # the marker
    old, fresh = root / ".scratch-aaaaaaaaaaaa", root / ".scratch-bbbbbbbbbbbb"
    for folder in (old, fresh):
        folder.mkdir()
        (folder / "audio-000000000000.wav").write_bytes(b"x" * 500)
    stale = os.stat(old).st_mtime - 2 * lib.SCRATCH_STALE_SECONDS
    os.utime(old, (stale, stale))
    assert lib.usage(data) == empty, "a scratch folder holds the file being imported, which `add` counts once"
    with lib.scratch(data) as folder:
        assert not old.exists() and fresh.exists() and Path(folder).is_dir()
    assert not Path(folder).exists() and fresh.exists()


def test_the_new_file_is_counted_once_against_the_quota(data, monkeypatch, tmp_path):
    body = b"x" * 100
    put(data, body)
    exactly = lib.usage(data)      # the marker, the index and the one file
    lib.remove(data, lib.items(data)[0]["id"])
    other = str(tmp_path / "other")
    monkeypatch.setattr(lib, "LIBRARY_QUOTA_BYTES", exactly)
    put(other, body)      # fits exactly when the file in the scratch folder is not counted as well as `size`
    assert lib.usage(other) <= exactly
    with pytest.raises(lib.LibError) as e:
        put(other, b"y" * 100)
    assert e.value.code == "library_full"


def test_remove_asks_its_guard_under_the_librarys_lock_before_anything_changes(data):
    put(data, b"one")
    item = lib.items(data)[0]
    seen = []

    def guard(found):
        seen.append(found["id"])
        with pytest.raises(lib.LibError) as busy:      # the lock is held here: another taker that does not wait is `busy`
            with lib._lock(lib._open_root(data), wait=False):
                pass
        assert busy.value.code == "busy"
        raise lib.LibError("an approval names it", "refused")
    with pytest.raises(lib.LibError) as e:
        lib.remove(data, item["id"], guard=guard)
    assert e.value.code == "refused" and seen == [item["id"]] and lib.get(data, item["id"])["id"] == item["id"]
    assert lib.remove(data, item["id"], guard=lambda found: None)["id"] == item["id"]


def test_a_scratch_folder_swapped_for_a_link_or_another_folder_before_add_is_refused_and_cleaned_up(data, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    body = b"swap"
    with lib.scratch(data) as folder:
        made = normalised(folder, body)
        name = os.path.basename(folder)
        root = lib.root_path(data)
        shutil.rmtree(folder)
        os.symlink(outside, os.path.join(root, name))      # the folder the renderer wrote in is now a link to somewhere else
        (outside / made["file"]).write_bytes(b"RIFFnormalised" + body)
        with pytest.raises(lib.LibError) as e:
            lib.add(data, scratch_path=folder, normalised=made, kind="music", licence="mine", source_sha256=sha(body))
        assert e.value.code == "refused" and lib.items(data) == []
    assert not os.path.lexists(folder) and (outside / made["file"]).exists(), "the link is removed, never followed; what it pointed to is untouched"
    with lib.scratch(data) as folder:      # another real folder of the same name is not the one that was made either
        made = normalised(folder, b"two")
        shutil.rmtree(folder)
        os.mkdir(folder, 0o700)
        Path(folder, made["file"]).write_bytes(b"RIFFnormalised" + b"two")
        with pytest.raises(lib.LibError) as e:
            lib.add(data, scratch_path=folder, normalised=made, kind="music", licence="mine", source_sha256=sha(b"two"))
        assert e.value.code == "refused"
    with pytest.raises(lib.LibError):
        lib.add(data, scratch_path=os.path.join(lib.root_path(data), ".scratch-aaaaaaaaaaaa"), normalised=made, kind="music", licence="mine", source_sha256=sha(b"x"))


def test_an_item_the_index_would_refuse_is_checked_before_the_file_is_renamed_into_the_library(data):
    """An author over the cap is refused by `add` with nothing left in the library (VQ-P5-3b)."""
    import os as _os
    before = sorted(_os.listdir(lib.root_path(data))) if Path(lib.root_path(data)).exists() else []
    with pytest.raises(lib.LibError):
        put(data, b"too long", author="A" * (lib.AUTHOR_MAX + 1))
    after = sorted(_os.listdir(lib.root_path(data))) if Path(lib.root_path(data)).exists() else []
    assert [n for n in after if n.startswith("audio-")] == [] and [n for n in after if n not in before and n.startswith("audio-")] == []
    assert lib.items(data) == []


def test_a_listen_copy_older_than_a_day_is_refused_and_removed(data):
    import hashlib as _h
    import os as _os
    import time as _t
    name = ".listen-" + _h.sha256(b"x").hexdigest()[:12] + ".wav"
    root = Path(lib.root_path(data))
    root.mkdir(parents=True, exist_ok=True)
    wav = b"RIFF" + b"x" * 40
    digest = _h.sha256(wav).hexdigest()
    path = root / (".listen-" + digest[:12] + ".wav")
    path.write_bytes(wav)
    assert lib.read_listen(data, digest) == wav
    old = _t.time() - lib.TEMP_SECONDS - 60
    _os.utime(path, (old, old))
    with pytest.raises(lib.LibError) as e:
        lib.read_listen(data, digest)
    assert e.value.code == "not_found" and not path.exists()
