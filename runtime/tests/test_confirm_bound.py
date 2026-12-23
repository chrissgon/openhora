"""A confirm is bound to what was shown (package API-B7; AGENTS.md principle 11: money, and what leaves the machine). Nine operations send words, spend or download after a preview:
`video-media-find`, `video-media-websearch`, `video-media-scan-explain` (both modes), `video-media-fetch-picks`, `video-direct`, `audio-find`, `audio-fetch`, `audio-starter` and
`reference-video`. Each goes through one helper (`ops_media_stock.previewed`): the preview answers the sha256 of the values that would be sent, and the confirm does it only with that
sha256. Any other confirm answers `stale` with the new preview, and nothing is sent, spent, downloaded, deleted or voided. The sources, the runs, the renderer and the fetcher are fakes:
no network, no model, no container; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_confirm_bound.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import threading
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import audio_library, ops_audio, refused, use_engine
from media_kit import POST, media, ops, ops_core, post_text, work_file, world  # noqa: F401  (the fixture)
from media_stock_kit import (LIBRARY, REPO, configure, media_stock, ops_media_edit, ops_media_stock, pick, review_of, to_found,
                             web_candidate, web_document, web_world)
from reference_kit import FakeFetcher, accept as accept_media, add_one, ops_references, plant_fetch_files, references
from test_media_direct import CARD, PUNCH, direct_world, proposal
from test_media_consent import set_consent
from test_media_scan import two
from test_media_scan_explain import PLANTED, explain_world
from test_ops_audio_found import FakeTune, source_data
from test_ops_media_scan_explain_render import SCAN as RENDER_SCAN, ready as render_ready, write_scan
from test_sound_guide import put_guide, starter_guide

operations = st.load("operations")
ops_media_direct = st.load("ops_media_direct")
ops_media_scan_explain = st.load("ops_media_scan_explain")
ops_media_websearch = st.load("ops_media_websearch")
service = st.load("service")
phrases = st.load("phrases")
cli = st.load("cli")
project_config = st.load("project_config")


def digest(world, operation: str, sends: dict) -> str:
    return media_stock.set_hash({"project": ops_core.context(world["path"])["cfg"]["project"], "operation": operation, "sends": sends})


def files_under(root) -> dict:
    """Every file under the data folder but the store's database (its rows are counted apart): {path: sha256}."""
    out = {}
    for base, _, names in os.walk(root):
        for name in names:
            if ".sqlite" in name or name.endswith(".db") or "-wal" in name or "-shm" in name or name.endswith(".lock"):
                continue
            path = os.path.join(base, name)
            try:
                out[os.path.relpath(path, root)] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
            except OSError:
                pass
    return out


def run_rows(world) -> int:
    ctx = ops_core.context(world["path"])
    return len(ctx["store"].runs_since(ctx["conn"], "2000-01-01T00:00:00Z"))


def rewrite_runtime(world, change) -> None:
    """The project's runtime.json changed by `change` and accepted again."""
    path = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    change(raw)
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"], widen=ops.config(world["path"])["widening_sha256"])


def edit_review(world, task, *edits):
    ctx = ops_core.context(world["path"])
    revision = ops_media_edit.read_state(ops_media_edit.ops_step_seams.MediaStore(ctx), world["rid"])[1]["revision"]
    ops_media_edit.edit(ctx, task, revision, list(edits))


# --- the nine operations, each with its world --------------------------------------------------------------------------------------------------------


class Case:
    """One operation in a world. `call(**kw)` calls it; `outside()` counts what left the machine or cost money; `changes` maps a name to a function that changes one value the press sends;
    `matches(sends, answer)` asserts that what was done is what was hashed."""

    confirm = True      # the operation has a `confirm` argument; fetch-picks and video-direct have `hash` alone
    operation = None

    def __init__(self, world, monkeypatch):
        self.world, self.monkeypatch = world, monkeypatch
        self.changes = {}
        self.build()

    def press(self, hash=None):      # noqa: A002
        """The press that confirms: with the sha256 the person holds, or with none."""
        kw = {"confirm": True} if self.confirm else {}
        if hash is not None:
            kw["hash"] = hash
        return self.call(**kw)

    def state(self) -> tuple:
        return (self.outside(), run_rows(self.world), files_under(self.world["data"]))


class Find(Case):
    operation = "video-media-find"

    def build(self):
        w = self.world
        found = to_found(w, self.monkeypatch, {"beat7": ("market stall", "image"), "beat8": ("fruit crate", "image")}, stock=["shelf", "fakelib"], extra={"fakelib": LIBRARY})
        self.task, self.sources = found["task"], found["sources"]
        self.sources.licences = {"shelf": "cc0-1.0", "fakelib": media_stock.LICENCES_ACCEPTED[0]}
        edit_review(w, self.task, {"op": "slot", "slot": "beat8", "choice": "none"})
        self.changes = {
            "the words": lambda: edit_review(w, self.task, {"op": "slot_search", "slot": "beat7", "search": "empty chairs", "want": "image"}),
            "the kind": lambda: edit_review(w, self.task, {"op": "slot_search", "slot": "beat7", "search": "market stall", "want": "clip"}),
            "a slot added": lambda: edit_review(w, self.task, {"op": "slot", "slot": "beat8", "choice": "stock"}),
            "an accepted source": lambda: configure(w, self.monkeypatch, ["shelf"]),
            "the count": lambda: self.monkeypatch.setattr(media_stock, "PER_SOURCE", media_stock.PER_SOURCE - 1),
        }

    def call(self, **kw):
        return ops.video_media_find(self.world["path"], self.task, **kw)

    def outside(self):
        return len(self.sources.calls)

    def matches(self, sends, answer):
        asked = sorted((c["source"], c["flags"][c["flags"].index("--kind") + 1], c["flags"][c["flags"].index("--query") + 1], c["flags"][c["flags"].index("--count") + 1])
                       for c in self.sources.of("search"))
        assert asked == sorted((n, s["want"], s["search"], str(sends["count"])) for s in sends["slots"] for n in sends["serving"][s["slot"]])


class WebSearch(Case):
    operation = "video-media-websearch"

    def build(self):
        w = self.world
        found = web_world(w, self.monkeypatch)
        self.task, self.run, self.routing, self.sources = found["task"], found["run"], found["routing"], found["sources"]
        self.run.document = web_document([web_candidate("beat7", 1)])
        self.changes = {
            "the words": lambda: edit_review(w, self.task, {"op": "slot_search", "slot": "beat7", "search": "empty chairs", "want": "image"}),
            "the host list": lambda: rewrite_runtime(w, lambda raw: raw["media"].update({"web_refused_hosts": ["pages.example"]})),
            "the model": lambda: self.routing.update(model="m-other"),
            "the adapter": lambda: self.routing.update(adapter="claude-code"),
            "the cap": lambda: rewrite_runtime(w, lambda raw: raw["media"].update({"websearch": {"max_cost_usd": 0.25}})),
            "the previews": lambda: self.monkeypatch.setattr(ops_media_websearch, "PREVIEW_MAX", 3),
        }

    def call(self, **kw):
        return ops.video_media_websearch(self.world["path"], self.task, **kw)

    def outside(self):
        return len(self.run.calls) + len(self.sources.calls)

    def matches(self, sends, answer):
        [call] = self.run.calls
        assert call["prompt"] == sends["prompt"] and call["max_cost"] == sends["usd"] and call["timeout"] == sends["seconds"]


class ScanExplain(Case):
    operation = "video-media-scan-explain"

    def build(self):
        w = self.world
        found = explain_world(w, self.monkeypatch)
        self.task, self.run, self.routing = found["task"], found["run"], found["routing"]
        self.changes = {
            "the text": self.retext,
            "the model": lambda: self.routing.update(model="m-other"),
            "the adapter": lambda: self.routing.update(adapter="claude-code"),
            "the cap": lambda: self.monkeypatch.setattr(ops_media_scan_explain, "EXPLAIN_MAX_COST_USD", 0.3),
        }

    def retext(self):
        data_dir = ops_core.context(self.world["path"])["cfg"]["data_dir"]
        doc = media_stock.read_scan(data_dir, self.world["rid"])
        for entry in doc["assets"].values():
            if entry["text"]["lines"]:
                entry["text"]["lines"] = ["Another line"]
                entry["text"]["chars"] = len("Another line")
        media_stock.write_doc(data_dir, self.world["rid"], media_stock.SCAN, doc)

    def call(self, **kw):
        return ops.video_media_scan_explain(self.world["path"], self.task, **kw)

    def outside(self):
        return len(self.run.calls)

    def matches(self, sends, answer):
        [call] = self.run.calls
        assert call["prompt"] == sends["prompt"] and call["max_cost"] == sends["usd"] and call["timeout"] == sends["seconds"] and sends["mode"] == "media"


class ExplainRender(Case):
    operation = "video-media-scan-explain"

    def build(self):
        w = self.world
        found = render_ready(w, self.monkeypatch)
        self.task, self.run, self.routing = found["task"], found["run"], found["routing"]
        other = json.loads(json.dumps(RENDER_SCAN))
        other["lines"][0]["line"] = "Another line"
        self.changes = {"the text": lambda: write_scan(w, other), "the model": lambda: self.routing.update(model="m-other")}

    def call(self, **kw):
        return ops.video_media_scan_explain(self.world["path"], self.task, render=True, **kw)

    def outside(self):
        return len(self.run.calls)

    def matches(self, sends, answer):
        [call] = self.run.calls
        assert call["prompt"] == sends["prompt"] and sends["mode"] == "render"


class FetchPicks(Case):
    operation = "video-media-fetch-picks"
    confirm = False

    def build(self):
        w = self.world
        found, done = two(w, self.monkeypatch)
        self.task, self.sources, self.done = found["task"], found["sources"], done
        other = next(c["pick"] for c in done["slots"][0]["candidates"] if c["source"] == "shelf" and c["pick"] != review_of(w)["slot_assets"]["beat7"])
        self.changes = {
            "a pick": lambda: pick(w, self.task, "beat7", other, review_of(w)["revision"]),
            "a slot without picture": lambda: edit_review(w, self.task, {"op": "slot_asset", "slot": "beat8", "clear": True}, {"op": "slot", "slot": "beat8", "choice": "none"}),
            "a host list": lambda: rewrite_runtime(w, lambda raw: raw["media"].update({"web_allowed_hosts": ["pics.example"]})),
            "the cap": lambda: self.monkeypatch.setattr(media_stock, "MAX_FULL_BYTES", media_stock.MAX_FULL_BYTES - 1_000_000),
        }

    def call(self, **kw):
        return ops.video_media_fetch_picks(self.world["path"], self.task, **kw)

    def outside(self):
        return len(self.sources.of("fetch"))

    def matches(self, sends, answer):
        asked = [(c["source"], c["flags"][c["flags"].index("--item") + 1], c["flags"][c["flags"].index("--kind") + 1]) for c in self.sources.of("fetch")]
        assert asked == [(p["source"], p["item"], p["kind"]) for p in sends["picks"]]
        assert [a["pick"] for a in answer["assets"]] == [p["pick"] for p in sends["picks"]]


class Direct(Case):
    operation = "video-direct"
    confirm = False

    def build(self):
        w = self.world
        self.monkeypatch.setattr(ops_media_direct, "_fonts", lambda: {})
        found = direct_world(w, self.monkeypatch, proposal(PUNCH))
        self.task, self.run, self.routing = found["task"], found["run"], found["routing"]
        post = Path(w["path"]) / POST
        self.changes = {
            "the edited words": lambda: edit_review(w, self.task, {"op": "edit", "index": 0, "text": "Hello"}),
            "the script": lambda: post.write_text(post.read_text(encoding="utf-8").replace("```script\n", "```script\nOne more line.\n"), encoding="utf-8"),
            "a sound's description": lambda: self.monkeypatch.setattr(ops_media_direct, "_library",
                                                                     lambda cfg: [{"id": "s", "kind": "sfx", "description": "a bell", "role": None}]),
            "the identity": self.identity,
            "the model": lambda: self.routing.update(model="m-other"),
            "the cap": lambda: self.monkeypatch.setattr(ops_media_direct, "DIRECT_MAX_COST_USD", 0.5),
        }

    def identity(self):
        path = Path(self.world["path"]) / "docs" / "brand" / "video-identity.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"schema_version": 1, "tokens": {"cuts.per_minute": {"value": 9, "status": "measured"}}}), encoding="utf-8")

    def call(self, **kw):
        return ops.video_direct(self.world["path"], self.task, **kw)

    def outside(self):
        return len(self.run.calls)

    def matches(self, sends, answer):
        [call], [seen] = self.run.calls, self.run.seen_files
        given = {rel.rsplit("/", 1)[1]: hashlib.sha256(data).hexdigest() for rel, data in {**seen["sourced"], **seen["recording"]}.items()}
        assert given == {name: sha for name, sha in sends["files"].items() if sha is not None and name != "current-proposal.json"}
        assert call["max_cost"] == sends["usd"] and call["timeout"] == sends["seconds"] and answer["model"] == sends["model"]


class AudioFind(Case):
    operation = "audio-find"

    def build(self):
        w = self.world
        use_engine(w, self.monkeypatch)
        configure(w, self.monkeypatch, ["tune"], True, {"tune": source_data()})
        self.fake = FakeTune(w["tmp"])
        self.monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: self.fake)
        self.kind, self.query = "music", "calm piano"
        self.changes = {
            "the words": lambda: setattr(self, "query", "slow drums"),
            "the kind": lambda: setattr(self, "kind", "sfx"),
            "the count": lambda: self.monkeypatch.setattr(ops_audio, "FIND_PER_SOURCE", ops_audio.FIND_PER_SOURCE - 1),
        }

    def call(self, **kw):
        return ops.audio_find(self.world["path"], self.kind, self.query, **kw)

    def outside(self):
        return len(self.fake.calls)

    def matches(self, sends, answer):
        asked = [(c["source"], c["flags"][c["flags"].index("--kind") + 1], c["flags"][c["flags"].index("--query") + 1], c["flags"][c["flags"].index("--count") + 1]) for c in self.fake.of("search")]
        assert asked == [(n, sends["kind"], sends["query"], str(sends["count"])) for n in sends["sources"]]


class AudioFetch(AudioFind):
    operation = "audio-fetch"

    def build(self):
        super().build()
        shown = ops.audio_find(self.world["path"], "music", "calm piano")
        done = ops.audio_find(self.world["path"], "music", "calm piano", confirm=True, **({"hash": shown["sha256"]} if "sha256" in shown else {}))
        self.find, self.candidate = done["find"], "c1"
        self.fake.calls.clear()
        self.changes = {
            "the candidate": lambda: setattr(self, "candidate", "c2"),
            "the cap": lambda: self.monkeypatch.setitem(media_stock.AUDIO_BYTES, "music", media_stock.AUDIO_BYTES["music"] - 1),
        }

    def call(self, **kw):
        return ops.audio_fetch(self.world["path"], self.find, self.candidate, **kw)

    def matches(self, sends, answer):
        [c] = self.fake.of("fetch")
        flags = c["flags"]
        assert (c["source"], flags[flags.index("--item") + 1], flags[flags.index("--kind") + 1], flags[flags.index("--max-bytes") + 1]) == (sends["source"], sends["item"], sends["kind"], str(sends["bytes"]))


class AudioStarter(Case):
    operation = "audio-starter"

    def build(self):
        w = self.world
        use_engine(w, self.monkeypatch)
        configure(w, self.monkeypatch, ["tune"], True, {"tune": source_data()})
        self.fake = FakeTune(w["tmp"])
        self.monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: self.fake)
        start = dict(w, fake=self.fake)
        doc = starter_guide(start)
        guide = lambda rows: put_guide(start, dict(doc, starter=rows))
        self.changes = {
            "an entry gone": lambda: guide(doc["starter"][:2]),
            "an item": lambda: guide([dict(doc["starter"][0], item="swish-2")] + doc["starter"][1:]),
            "a file": lambda: guide([dict(doc["starter"][0], source_sha256="1" * 64)] + doc["starter"][1:]),
        }

    def call(self, **kw):
        return ops.audio_starter(self.world["path"], **kw)

    def outside(self):
        return len(self.fake.calls)

    def matches(self, sends, answer):
        asked = [(c["source"], c["flags"][c["flags"].index("--item") + 1], c["flags"][c["flags"].index("--kind") + 1]) for c in self.fake.of("fetch")]
        assert asked == [(source, item, kind) for _role, kind, source, item, _sha, _licence in sends["entries"]]


class ReferenceVideo(Case):
    operation = "reference-video"

    def build(self):
        w = self.world
        plant_fetch_files(Path(w["tree"]))
        self.fake = FakeFetcher()
        self.monkeypatch.setattr(ops_references, "_fetcher_for", lambda ctx: self.fake)
        accept_media(w["path"], {"references": "on"})
        refs = dict(w, fake=self.fake, data=ops_core.context(w["path"])["cfg"]["data_dir"])
        self.fake.duration = 42.0
        self.rid = add_one(refs)["reference"]
        self.data = refs["data"]
        self.fake.calls.clear()
        self.changes = {
            "the size bound": lambda: self.monkeypatch.setattr(references, "VIDEO_FILE_CAP", references.VIDEO_FILE_CAP - 1),
            "the link": lambda: references.update(self.data, self.rid, lambda r: r.update(link=r["link"] + "?other=1")),
        }

    def call(self, **kw):
        return ops.reference_video(self.world["path"], self.rid, **kw)

    def outside(self):
        return len(self.fake.calls)

    def matches(self, sends, answer):
        flags = next(c[1] for c in self.fake.calls if c[0] == "fetch")
        assert (flags[flags.index("--url") + 1], flags[flags.index("--platform") + 1], int(flags[flags.index("--max-bytes") + 1]), int(flags[flags.index("--max-seconds") + 1])) \
            == (sends["link"], sends["platform"], sends["bytes"], sends["seconds"])


CASES = (Find, WebSearch, ScanExplain, ExplainRender, FetchPicks, Direct, AudioFind, AudioFetch, AudioStarter, ReferenceVideo)
BY_NAME = {c.__name__: c for c in CASES}


@pytest.fixture
def seen(monkeypatch):
    """Every (operation, sends) the helper was given, recorded on its way through."""
    got = []
    real = ops_media_stock.previewed

    def spy(cfg, operation, sends, shown, confirm, hash, *a, **k):      # noqa: A002
        got.append((operation, json.loads(json.dumps(sends))))
        return real(cfg, operation, sends, shown, confirm, hash, *a, **k)
    monkeypatch.setattr(ops_media_stock, "previewed", spy)
    return got


def is_stale(answer, before, case):
    assert "stale" in answer and answer["confirmed"] is False and len(answer["sha256"]) == 64, answer
    assert answer["stale"] == phrases.text("VID_PREVIEW_STALE", ops_core.context(case.world["path"])["cfg"])
    assert case.state() == before, "something was sent, spent, downloaded, deleted or written"


# --- 1. a confirm with no hash, or another one, does nothing ------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", [c.__name__ for c in CASES if c.confirm])
def test_a_confirm_with_no_hash_is_stale_and_does_nothing(world, monkeypatch, name):
    case = BY_NAME[name](world, monkeypatch)
    before = case.state()
    is_stale(case.press(), before, case)


@pytest.mark.parametrize("name", list(BY_NAME))
def test_a_confirm_with_another_hash_is_stale_and_does_nothing(world, monkeypatch, seen, name):
    case = BY_NAME[name](world, monkeypatch)
    case.call()
    operation, sends = seen[-1]
    assert operation == case.operation
    before = case.state()
    is_stale(case.press("0" * 64), before, case)
    is_stale(case.press(digest(world, "another-operation", sends)), before, case)


# --- 2. the preview's hash confirms, and what is done is what was hashed ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(BY_NAME))
def test_the_previews_hash_confirms_and_what_is_done_is_what_was_hashed(world, monkeypatch, seen, name):
    case = BY_NAME[name](world, monkeypatch)
    before = case.state()
    shown = case.call()
    assert shown["confirmed"] is False and "stale" not in shown and case.state() == before, "a preview sends and writes nothing"
    operation, sends = seen[-1]
    assert shown["sha256"] == digest(world, operation, sends) and shown["confirm_with"].endswith("--hash " + shown["sha256"])
    assert shown["confirm_with"].startswith("--confirm " if case.confirm else "--hash ")
    done = case.press(shown["sha256"])
    assert done["confirmed"] is True and "stale" not in done
    case.matches(sends, done)


# --- 3. each value that is sent is in the hash -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name,change", [(c, k) for c, keys in [
    ("Find", ("the words", "the kind", "a slot added", "an accepted source", "the count")),
    ("WebSearch", ("the words", "the host list", "the model", "the adapter", "the cap", "the previews")),
    ("ScanExplain", ("the text", "the model", "the adapter", "the cap")),
    ("ExplainRender", ("the text", "the model")),
    ("FetchPicks", ("a pick", "a slot without picture", "a host list", "the cap")),
    ("Direct", ("the edited words", "the script", "a sound's description", "the identity", "the model", "the cap")),
    ("AudioFind", ("the words", "the kind", "the count")),
    ("AudioFetch", ("the candidate", "the cap")),
    ("AudioStarter", ("an entry gone", "an item", "a file")),
    ("ReferenceVideo", ("the size bound", "the link")),
] for k in keys])
def test_a_value_that_changed_since_the_preview_makes_the_confirm_stale(world, monkeypatch, name, change):
    case = BY_NAME[name](world, monkeypatch)
    old = case.call()["sha256"]
    case.changes[change]()
    before = case.state()
    answer = case.press(old)
    is_stale(answer, before, case)
    assert answer["sha256"] != old


def test_the_link_of_a_pick_of_the_open_web_is_in_the_hash_and_in_no_answer(world, monkeypatch, seen):
    found = web_world(world, monkeypatch)
    found["run"].document = web_document([web_candidate("beat7", 1)])
    shown = ops.video_media_websearch(world["path"], found["task"])
    done = ops.video_media_websearch(world["path"], found["task"], confirm=True, hash=shown["sha256"])
    pick(world, found["task"], "beat7", done["slots"][0]["candidates"][0]["pick"], review_of(world)["revision"])
    preview = ops.video_media_fetch_picks(world["path"], found["task"])
    [row] = seen[-1][1]["picks"]
    assert row["url"].startswith("https://pics.example/m/") and "https://pics.example" not in json.dumps(preview)
    data_dir = ops_core.context(world["path"])["cfg"]["data_dir"]
    doc = media_stock.read_doc(data_dir, world["rid"], media_stock.SET)
    doc["slots"][0]["candidates"][0]["url"] += "&swapped=1"      # the same pick id, another file
    media_stock.write_doc(data_dir, world["rid"], media_stock.SET, doc)
    fetched = len(found["sources"].of("fetch"))
    answer = ops.video_media_fetch_picks(world["path"], found["task"], hash=preview["sha256"])
    assert "stale" in answer and answer["sha256"] != preview["sha256"] and len(found["sources"].of("fetch")) == fetched


def test_the_review_of_an_earlier_proposal_is_in_the_directors_hash(world, monkeypatch):
    case = Direct(world, monkeypatch)
    case.press(case.call()["sha256"])      # a first proposal: there is a record now
    old = case.call()["sha256"]
    edit_review(world, case.task, {"op": "effect", "id": "e1", "remove": True})
    before = case.state()
    is_stale(case.press(old), before, case)


PAID_RUNS = ("WebSearch", "ScanExplain", "ExplainRender", "Direct")


@pytest.mark.parametrize("name", PAID_RUNS)
def test_a_confirm_is_good_for_one_run_of_a_paid_step(world, monkeypatch, name):
    case = BY_NAME[name](world, monkeypatch)
    shown = case.call()["sha256"]
    assert case.press(shown)["confirmed"] is True
    ran = case.outside()
    again = case.press(shown)
    assert again["confirmed"] is False and "stale" in again and again["sha256"] != shown, again
    assert case.outside() == ran, "the same confirm sent again ran a second time"


def test_a_paid_run_that_failed_also_uses_up_its_confirm(world, monkeypatch):
    case = WebSearch(world, monkeypatch)
    case.run.document = None      # the run is made, and paid, and writes no answer
    shown = case.call()["sha256"]
    with pytest.raises(ops_core.OpsError):
        case.press(shown)
    ran = case.outside()
    again = case.press(shown)
    assert again["confirmed"] is False and "stale" in again and case.outside() == ran


def test_the_project_is_in_the_hash():
    sends = {"task": 1}
    one, other = (ops_media_stock.sends_digest({"project": path}, "video-media-find", sends) for path in ("/a/one", "/a/two"))
    assert one != other


@pytest.mark.parametrize("name", list(BY_NAME))
def test_the_same_preview_twice_gives_the_same_hash(world, monkeypatch, name):
    case = BY_NAME[name](world, monkeypatch)
    assert case.call()["sha256"] == case.call()["sha256"]


# --- 4. what is sent is read once ------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["Find", "AudioFind"])
def test_an_edit_after_the_check_changes_nothing_of_what_is_sent(world, monkeypatch, seen, name):
    case = BY_NAME[name](world, monkeypatch)
    shown = case.call()
    fake = case.sources if name == "Find" else case.fake
    real, once, edited = fake.call, threading.Lock(), []

    def later(*a):
        with once:      # the sources are asked at the same time
            if not edited:
                edited.append(True)
                case.changes["the words"]()
        return real(*a)
    monkeypatch.setattr(fake, "call", later)
    done = case.press(shown["sha256"])
    assert done["confirmed"] is True and edited
    case.matches(seen[0][1], done)


def test_every_run_of_the_director_reads_the_bytes_that_were_hashed(world, monkeypatch, seen):
    monkeypatch.setattr(ops_media_direct, "_fonts", lambda: {})
    w = direct_world(world, monkeypatch, {"version": 1}, proposal(PUNCH))      # the first answer is refused, so there is a second run

    def hook(run):
        if not run.calls:
            edit_review(world, w["task"], {"op": "edit", "index": 0, "text": "Changed"})
            post = Path(world["path"]) / POST
            post.write_text(post.read_text(encoding="utf-8").replace("```script\n", "```script\nAdded late.\n"), encoding="utf-8")
    shown = ops.video_direct(world["path"], w["task"])
    w["run"].hook = hook
    ops.video_direct(world["path"], w["task"], hash=shown["sha256"])
    first, second = w["run"].seen_files[:2]
    assert first["recording"] == second["recording"] and first["sourced"][".workbench-local/sources/video-direct/script.md"] == second["sourced"][".workbench-local/sources/video-direct/script.md"]
    files = seen[-1][1]["files"]
    assert {r.rsplit("/", 1)[1]: hashlib.sha256(d).hexdigest() for r, d in second["recording"].items()} == {n: files[n] for n in ("transcript.json", "prosody.json")}
    assert b"Added late" not in second["sourced"][".workbench-local/sources/video-direct/script.md"]


# --- 5. the hash opens no gate -------------------------------------------------------------------------------------------------------------------------


def is_usage(case, bad):
    with pytest.raises(ops_core.OpsError) as caught:
        case.press(bad)
    assert caught.value.code == 2 and "64 lowercase hexadecimal" in str(caught.value) and case.outside() == 0


@pytest.mark.parametrize("name", list(BY_NAME))
def test_a_malformed_hash_is_a_usage_error_in_each_operation(world, monkeypatch, name):
    is_usage(BY_NAME[name](world, monkeypatch), "ab")


@pytest.mark.parametrize("bad", ["", "A" * 64, "g" * 64, "0" * 63, "0" * 65, "0" * 64 + "\n"])
def test_the_form_of_a_hash(world, monkeypatch, bad):
    is_usage(Find(world, monkeypatch), bad)


def test_a_closed_gate_refuses_with_the_right_hash(world, monkeypatch):
    case = Direct(world, monkeypatch)
    old = case.call()["sha256"]
    set_consent(world, ["transcript"])
    assert "media_consent_missing" in refused(case.press, old) and case.outside() == 0


def test_a_source_no_longer_accepted_refuses_with_the_right_hash(world, monkeypatch):
    case = Find(world, monkeypatch)
    old = case.call()["sha256"]
    rewrite_runtime(world, lambda raw: raw["media"].update({"stock": []}))
    assert "stock_off" in refused(case.press, old) and case.outside() == 0


def test_the_days_limit_refuses_with_the_right_hash(world, monkeypatch):
    case = WebSearch(world, monkeypatch)
    old = case.call()["sha256"]
    monkeypatch.setattr(ops_media_websearch, "_today", lambda ctx: 99)
    assert "web_limit" in refused(case.press, old) and case.outside() == 0


# --- 6. a preview of the picks leaves what is there ------------------------------------------------------------------------------------------------


def test_the_preview_of_the_picks_keeps_the_approval_and_the_files_fetched_before(world, monkeypatch):
    case = FetchPicks(world, monkeypatch)
    case.press(case.call()["sha256"])
    shown = ops.video_media_approve(world["path"], case.task)
    ops.video_media_approve(world["path"], case.task, hash=shown["sha256"])
    before = case.state()
    answer = case.call()
    assert answer["confirmed"] is False and answer["count"] == 2 and case.state() == before
    is_stale(case.press("0" * 64), before, case)
    assert ops.video_media_approve(world["path"], case.task)["approved"] is True


# --- 7. no tenth operation without the binding ------------------------------------------------------------------------------------------------------


# A preview the person confirms that needs no sha256, with its reason.
UNBOUND = {"reference-add": "no preview: the person types the link itself, and nothing else is chosen for them"}
AREAS = ("video-", "audio-", "reference-")


def test_every_operation_that_sends_spends_or_downloads_is_bound_to_what_was_shown():
    wanted = {r["name"] for r in operations.OPERATIONS
              if r["name"].startswith(AREAS) and r["natural"]["class"] == "G" and (r["natural"]["privacy"] == "off-host" or r["natural"]["cost"] in ("model", "provider"))}
    assert wanted - set(UNBOUND) == {c.operation for c in CASES}
    routes = {r["op"]: r for r in service.ROUTES if r.get("op")}
    for name in sorted(wanted - set(UNBOUND)):
        row = operations.by_name(name)
        assert any(a["name"] == "hash" and a["kind"] == "str" for a in row["args"]), name
        assert row["exit_unless"] == ("stale", None), name
        if "page" in row["channels"]:
            assert "hash" in routes[name]["take"], name


# --- 8. the page's one press and the terminal's two commands -----------------------------------------------------------------------------------------


def test_the_sha256_the_review_shows_runs_the_director_in_one_press(world, monkeypatch):
    case = Direct(world, monkeypatch)
    shown = ops.captions_read(world["path"], case.task)["director"]
    assert shown["sha256"] == case.call()["sha256"] and shown["sent"] == case.call()["message"]
    assert case.press(shown["sha256"])["confirmed"] is True and case.outside() == 1


def test_a_review_whose_director_cannot_read_what_it_would_send_keeps_the_button_with_no_sha256(world, monkeypatch):
    case = Direct(world, monkeypatch)
    (Path(media.folder_of(world["data"], world["rid"])) / "prosody.json").unlink()
    shown = ops.captions_read(world["path"], case.task)["director"]
    assert shown["available"] is True and shown["sent"] and shown["sha256"] is None
    assert "recording_prosody_missing" in refused(case.call)


def terminal(argv) -> tuple:
    """(exit code, the object printed) of one terminal command."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    return code, json.loads(out.getvalue()) if out.getvalue().strip() else None


@pytest.mark.parametrize("name", ["Find", "Direct"])
def test_the_terminal_shows_the_preview_and_needs_the_second_command(world, monkeypatch, name):
    case = BY_NAME[name](world, monkeypatch)
    argv = [case.operation, "--project", world["path"], "--task", str(case.task)]
    code, shown = terminal(argv)
    assert code == 0 and shown["confirmed"] is False and shown["message"] and case.outside() == 0
    if case.confirm:
        code, again = terminal(argv + ["--confirm"])
        assert code == 1 and again["stale"] and case.outside() == 0
    code, other = terminal(argv + shown["confirm_with"].split()[:-1] + ["0" * 64])
    assert code == 1 and other["stale"] and case.outside() == 0
    assert terminal(argv + ["--hash", "ab"])[0] == 2 and case.outside() == 0
    code, done = terminal(argv + shown["confirm_with"].split())
    assert code == 0 and done["confirmed"] is True and case.outside() > 0


# --- 9. the price is said -------------------------------------------------------------------------------------------------------------------------------


def not_stopped(language: str, usd: str, minutes: int) -> str:
    """The price sentence of a model that is not stopped at the amount: it never says "at most ... dollars"."""
    return {"en": f"The limit for this is {usd} dollars, but the model chosen here is not stopped when it reaches it, so it can cost more. It stops after {minutes} minutes at the latest.",
            "pt-BR": f"O limite para isto é {usd} dólares, mas o modelo escolhido aqui não para quando chega nele, então pode custar mais. Ele para em no máximo {minutes} minutos."}[language]  # validate: allow english-only -- the pt-BR sentence the preview must say


AT_MOST = {"en": r"at most [0-9.]+ dollars", "pt-BR": r"no máximo [0-9.]+ dólares"}  # validate: allow english-only -- what must never stand beside a model that is not stopped
SAYS = {"WebSearch": {"en": ("at most 18, up to 17 MB each", "This can cost at most 0.60 dollars.", "counting this one: 5."),
                      "pt-BR": ("no máximo 18, até 17 MB cada", "Isto pode custar no máximo 0.60 dólares.", "contando esta: 5.")},  # validate: allow english-only -- the pt-BR sentence the preview must say
        "ScanExplain": {"en": ("This can cost at most 0.60 dollars.",), "pt-BR": ("Isto pode custar no máximo 0.60 dólares.",)},  # validate: allow english-only -- the pt-BR sentence the preview must say
        "ExplainRender": {"en": ("This can cost at most 0.60 dollars.",), "pt-BR": ("Isto pode custar no máximo 0.60 dólares.",)},  # validate: allow english-only -- the pt-BR sentence the preview must say
        "Direct": {"en": ("In all this takes at most 60 minutes and costs at most 4.00 dollars.",), "pt-BR": ("No total leva no máximo 60 minutos e custa no máximo 4.00 dólares.",)}}  # validate: allow english-only -- the pt-BR sentence the preview must say
LIMITS = {"WebSearch": ("0.60", 5), "ScanExplain": ("0.60", 5), "ExplainRender": ("0.60", 5), "Direct": ("4.00", 60)}


def speak(case, language):
    """The project's language, as the sentences are chosen by it."""
    real = phrases.tag
    case.monkeypatch.setattr(phrases, "tag", lambda cfg=None: language if language != "en" else real(None))


@pytest.mark.parametrize("language", ["en", "pt-BR"])
@pytest.mark.parametrize("name", list(SAYS))
def test_the_preview_says_the_most_it_can_cost_and_never_so_of_a_model_that_is_not_stopped_there(world, monkeypatch, name, language):
    case = BY_NAME[name](world, monkeypatch)
    speak(case, language)
    manifests(world)
    case.routing["adapter"] = "claude-code"
    said = case.call()["message"]
    for part in SAYS[name][language]:
        assert part in said, part + " | " + said
    assert "computer" not in said and "computador" not in said and "MiB" not in said
    usd, minutes = LIMITS[name]
    for adapter in ("api", "agents-dir", "another-runner"):
        case.routing["adapter"] = adapter
        other = case.call()["message"]
        assert not_stopped(language, usd, minutes) in other and not re.search(AT_MOST[language], other), other


def manifests(world):
    """The adapters' manifests in the stand-in's tree, where the runtime reads which of them stop a run at its amount."""
    for path in REPO.glob("adapters/*/adapter.json"):
        target = Path(world["tree"]) / "adapters" / path.parent.name / "adapter.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())


def test_the_web_search_says_how_many_searches_are_left_today(world, monkeypatch):
    case = WebSearch(world, monkeypatch)
    first = case.call()
    assert "counting this one: 5." in first["message"]
    case.press(first["sha256"])
    assert "counting this one: 4." in case.call()["message"]


def test_the_adapters_that_stop_at_the_amount_are_the_ones_whose_runner_takes_it():
    said = {path.parent.name for path in REPO.glob("adapters/*/adapter.json") if json.loads(path.read_text(encoding="utf-8")).get("stops_at_cost") is True}
    assert said == {"claude-code"}, "the api runner looks only at an estimate of what goes in, before the call: it does not stop at the amount"
    price = lambda name: ops_media_stock.price_sentence({}, {"adapter": name}, "VID_PRICE_AT_MOST", 0.6, 300)
    assert all("at most 0.60 dollars" in price(name) for name in said) and "can cost more" in price("api") and "can cost more" in price("nobody")
    for name in said:      # shown from the runner's own code: the flag reaches the tool's own spend limit
        assert re.search(r'--max-budget-usd "\$MAX_COST"', (REPO / "adapters" / name / "run-prompt.sh").read_text(encoding="utf-8")), name


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_sentences_of_this_package_name_no_computer(language):
    keys = ("VID_WEB_PREVIEW", "VID_SCAN_EXPLAIN_PREVIEW", "VID_PREVIEW_STALE", "VID_STOCK_FETCH_PREVIEW", "VID_STOCK_FETCH_WEB", "VID_PRICE_AT_MOST", "VID_PRICE_DIRECT_AT_MOST", "VID_PRICE_NOT_STOPPED")
    for key in keys:
        with_tag = phrases.text(key, {"language": language}, **{f: "x" for f in ("words", "count", "mb", "usd", "left", "model", "sources", "host", "price", "minutes")})
        assert "computer" not in with_tag and "computador" not in with_tag and "MiB" not in with_tag, (key, with_tag)


def test_the_download_preview_names_each_pick_by_its_title(world, monkeypatch):
    case = FetchPicks(world, monkeypatch)
    shown = case.call()
    titles = {c["pick"]: c["title"] for slot in ops.video_media_set(world["path"], case.task)["found"]["slots"] for c in slot["candidates"]}
    assert shown["picks"] and all(row["title"] and row["title"] == titles[row["pick"]] for row in shown["picks"])


# --- what the hard-limit review found (API-B7) --------------------------------------------------------------------------------------------------------


def test_the_directors_words_and_their_sha256_come_from_one_read(world, monkeypatch):
    case = Direct(world, monkeypatch)
    answers, hashed = [], []
    real_routed, real_digest = ops_media_direct.ops_contained.routed, ops_media_stock.sends_digest

    def routed(ctx, skill):      # the choice of the model changes between any two reads
        meta, keys, routing = real_routed(ctx, skill)
        answers.append("m-%d" % len(answers))
        return meta, keys, dict(routing, model=answers[-1])

    def digest_of(cfg, operation, sends):
        hashed.append(sends["model"])
        return real_digest(cfg, operation, sends)
    monkeypatch.setattr(ops_media_direct.ops_contained, "routed", routed)
    monkeypatch.setattr(ops_media_stock, "sends_digest", digest_of)
    shown = ops.captions_read(world["path"], case.task)["director"]
    assert shown["sha256"] and len(hashed) == 1 and hashed[0] in shown["sent"], (hashed, shown["sent"])


def test_words_saved_while_the_review_is_read_leave_it_with_no_sha256(world, monkeypatch):
    case = Direct(world, monkeypatch)
    real = ops_media_direct._pack

    def pack(*args):
        edit_review(world, case.task, {"op": "edit", "index": 0, "text": "Hello"})
        return real(*args)
    monkeypatch.setattr(ops_media_direct, "_pack", pack)
    shown = ops.captions_read(world["path"], case.task)["director"]
    assert shown["available"] is True and shown["sent"] and shown["sha256"] is None, "the words drawn are not the words hashed"


def test_a_second_download_that_fails_leaves_the_stored_set_saying_that_nothing_is_fetched(world, monkeypatch):
    case = FetchPicks(world, monkeypatch)
    case.press(case.call()["sha256"])
    shown = case.call()["sha256"]

    def fail(*args):
        raise ops_core.OpsError("source_failed: the source did not answer", 1)
    monkeypatch.setattr(ops_media_stock, "_fetch_one", fail)
    with pytest.raises(ops_core.OpsError):
        case.press(shown)
    data_dir = ops_core.context(world["path"])["cfg"]["data_dir"]
    stored = media_stock.read_doc(data_dir, world["rid"], media_stock.SET)
    assert (stored["phase"], stored["assets"], stored["credits"], stored["credit_of"]) == ("found", [], [], {})
    assert ops.video_media_set(world["path"], case.task)      # the page can still read it


def test_a_director_press_that_failed_uses_up_its_confirm(world, monkeypatch):
    """Its proposal is unchanged after it, so only the count of runs in the hash stops the same confirm."""
    case = Direct(world, monkeypatch)
    calls = []

    def execute(*args, **kw):
        calls.append(1)
        raise ops_core.OpsError("the run could not be made", 3)
    monkeypatch.setattr(ops_media_direct.ops_contained, "execute", execute)
    shown = case.call()["sha256"]
    with pytest.raises(ops_core.OpsError):
        case.press(shown)
    made = len(calls)
    again = case.press(shown)
    assert made and again["confirmed"] is False and "stale" in again and len(calls) == made, again


@pytest.mark.parametrize("name", PAID_RUNS)
def test_a_run_that_started_between_the_check_and_the_lock_makes_the_confirm_stale(world, monkeypatch, name):
    """The same confirm from another process whose run ends before this one takes the lock."""
    case = BY_NAME[name](world, monkeypatch)
    shown = case.call()["sha256"]
    skill = {"WebSearch": ops_media_websearch, "ScanExplain": ops_media_scan_explain, "ExplainRender": ops_media_scan_explain, "Direct": ops_media_direct}[name].SKILL
    real, others = ops_core._route_lock, []

    @contextlib.contextmanager
    def lock(cfg):
        if not others:
            others.append(1)
            ctx = ops_core.context(world["path"])
            made = ctx["store"].answer_run_start(ctx["conn"], skill=skill, model="m", adapter="h", title="Question", text="Another run.")
            ctx["store"].answer_run_finish(ctx["conn"], made["run_id"], status="ok")
        with real(cfg):
            yield
    monkeypatch.setattr(ops_core, "_route_lock", lock)
    answer = case.press(shown)
    assert answer["confirmed"] is False and "stale" in answer and answer["sha256"] != shown, answer
    assert case.outside() == 0
