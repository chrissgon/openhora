"""Tests of `video-media-set` (API-B7): what was found and fetched for a video, read back from the stored set, so that a page opened again shows it without a second search.
Offline: the worlds of test_confirm_bound.py."""
from __future__ import annotations

import inspect
import json

import pytest

from audio_kit import refused
from media_kit import ops, world  # noqa: F401  (the fixture)
from media_stock_kit import media_stock, review_of
from test_confirm_bound import FetchPicks, Find, WebSearch, files_under, ops_core, operations, run_rows, service


def read(case, **kw):
    return ops.video_media_set(case.world["path"], case.task, **kw)


def press(case):
    return case.press(case.call()["sha256"])


def unchanged(case) -> tuple:
    return files_under(case.world["data"]), run_rows(case.world), case.outside()


def no_link(answer):
    said = json.dumps(answer)
    assert '"url"' not in said and '"media_url"' not in said


@pytest.mark.parametrize("name", ["Find", "WebSearch"])
def test_what_a_search_found_is_read_back_as_the_search_answered_it(world, monkeypatch, name):
    case = {"Find": Find, "WebSearch": WebSearch}[name](world, monkeypatch)
    assert read(case) == {"task": case.task, "phase": "none", "found": None, "fetched": None}
    done = press(case)
    before = unchanged(case)
    got = read(case)
    assert got == {"task": case.task, "phase": "found", "found": {k: v for k, v in done.items() if k != "skipped"}, "fetched": None}
    assert unchanged(case) == before
    no_link(got)


def test_what_was_fetched_is_read_back_as_the_fetch_answered_it(world, monkeypatch):
    case = FetchPicks(world, monkeypatch)
    found = read(case)["found"]
    done = press(case)
    before = unchanged(case)
    got = read(case)
    assert got["phase"] == "fetched" and got["fetched"] == done
    assert got["found"]["sheet"] is None and got["found"]["slots"] == found["slots"], "the preview sheet is deleted by the fetch"
    assert unchanged(case) == before
    no_link(got)


def test_a_set_of_another_task_is_none_and_no_caption_review_is_asked(world, monkeypatch):
    case = Find(world, monkeypatch)
    press(case)
    ctx = ops_core.context(world["path"])
    ctx["store"].step_task_move(ctx["conn"], case.task, state="running", note=None, by="code")
    assert read(case)["phase"] == "found"
    data = ops_core.context(world["path"])["cfg"]["data_dir"]
    doc = media_stock.read_doc(data, world["rid"], media_stock.SET)
    media_stock.write_doc(data, world["rid"], media_stock.SET, dict(doc, task=case.task + 1))
    assert read(case) == {"task": case.task, "phase": "none", "found": None, "fetched": None}
    assert review_of(world)


def test_only_the_terminal_and_the_page_read_the_set_and_never_over_the_network(world, monkeypatch):
    row = operations.by_name("video-media-set")
    assert row["channels"] == ("terminal", "page") and row["model"] is False and not row.get("job") and not row.get("alone")
    assert (row["natural"]["class"], row["natural"]["privacy"], row["natural"]["cost"]) == ("G", "own", "none")
    assert "video-media-set" in operations.LAN_REFUSED_OPS and "video-media-set" in operations.GROUPS["media"]["operations"]
    [route] = [r for r in service.ROUTES if r["op"] == "video-media-set"]
    assert (route["method"], route["take"]) == ("GET", ())
    assert list(inspect.signature(ops.video_media_set).parameters) == ["project", "task_id", "channel"]
    case = Find(world, monkeypatch)
    assert read(case, channel="page")["phase"] == "none"
    for channel in ("messaging", "mcp", "chat", "queue"):
        assert refused(read, case, channel=channel)
