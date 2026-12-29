"""Tests of the posts to publish by hand in the terminal and on the page (runtime/ops_posts_by_hand.py): `posts-by-hand` and `posted`. The world is the one of
test_prepare_week_manual.py. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_posts_by_hand.py
"""
from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_messaging_handover import GOOD, ID, IN_WINDOW, record, rig  # noqa: F401
from test_prepare_week import WEEK, data_dir, path_of, run_parent, week_task, write_content
from test_prepare_week_manual import IMAGE_PATH, JPEG, instagram_week, manual, ops_handover, plant_attach, prepare, result_of, set_clock, store, waiting, world  # noqa: F401
from test_publish_post import ops, ops_core, ops_steps, scheduled_jobs
from test_service import PORT, TOKEN, call

ops_posts_by_hand = st.load("ops_posts_by_hand")
cli = st.load("cli")
operations = st.load("operations")
SECOND = "instagram/2027-10-13-tips"


def listed(world, **kw):
    return ops.posts_by_hand(world["path"], channel="terminal", **kw)


def mark(world, address=GOOD, id=ID, channel="terminal"):
    return ops.posted(world["path"], id, address, channel=channel)


def first(world):
    return [r for r in waiting(world) if r["id"] == ID][0]


def calendar(world):
    return (Path(world["path"]) / "docs" / "marketing" / "calendar.md").read_text(encoding="utf-8")


def test_a_week_by_hand_is_listed_in_the_order_of_its_slots_and_one_whole_is_the_content_files_text_to_the_byte(manual):
    task, _, out = prepare(manual)
    assert result_of(manual, task)["next"] == "posts-by-hand"
    assert "next" not in out, "a run the platform started says nothing in words"
    found = listed(manual)
    assert [(p["id"], p["state"], p["time"], p["zone"]) for p in found["posts"]] == [(ID, "to post", "09:00", "UTC-03:00"), (SECOND, "to post", "09:00", "UTC-03:00")]
    assert found["not_ready"] == [] and found["posts"][0]["first_line"]
    one = listed(manual, handover_id=ID)
    parsed = ops_handover.week_document.blocks(Path(manual["path"], path_of("2027-10-11-launch")).read_text(encoding="utf-8"))
    assert one["post"]["caption"] == parsed["post"] and one["post"]["comment"] is None
    assert f"\n{ops_posts_by_hand.RULE}\n{parsed['post']}\n{ops_posts_by_hand.RULE}\n" in one["text"]
    assert one["post"]["image"] == {"source": IMAGE_PATH, "path": str(Path(manual["path"], IMAGE_PATH))} and str(Path(manual["path"], IMAGE_PATH)) in one["text"]
    assert "posted --project" in one["text"] and "path" not in ops.posts_by_hand(manual["path"], ID, channel="page")["post"]["image"]


def test_a_week_the_person_runs_ends_with_what_is_ready_and_the_command(manual):
    instagram_week(manual)
    task, _ = week_task(manual, {"week": WEEK, "platform": "instagram"})
    out = ops_steps.run_step(manual["path"], task)
    assert out["next"].startswith("2 posts are ready for you to publish by hand. ") and "posts-by-hand --project" in out["next"]


def test_the_first_comment_is_whole_where_the_platform_takes_one(manual):
    prepare(manual, image=False, platform="linkedin")
    one = ops.posts_by_hand(manual["path"], "linkedin/2027-10-13-tips", channel="terminal")["post"]
    assert one["comment"] == "Tip notes are at https://example.org/tips"


def test_the_terminal_prints_the_text_alone_between_two_lines(manual, capsys):
    prepare(manual)
    assert cli.main(["posts-by-hand", "--project", manual["path"], "--handover", ID]) == 0
    out = capsys.readouterr().out
    assert f"\n{ops_posts_by_hand.RULE}\n{listed(manual, handover_id=ID)['post']['caption']}\n{ops_posts_by_hand.RULE}\n" in out and not out.startswith("{")


def test_an_image_changed_after_it_was_attached_has_no_path_and_says_why(manual):
    prepare(manual)
    Path(manual["path"], IMAGE_PATH).write_bytes(JPEG + b" changed")
    one = listed(manual, handover_id=ID)
    assert one["post"]["image"] is None and one["post"]["image_why"] == "it changed after it was attached" and one["post"]["image_why"] in one["text"]


def test_a_post_whose_image_was_refused_is_listed_as_not_ready_with_the_measure_found_and_allowed(manual):
    instagram_week(manual)
    task, request = week_task(manual, {"week": WEEK, "platform": "instagram"})
    plant_attach(manual, request, [], refused=[{"post": path_of("2027-10-11-launch"), "image": None, "limit": "height", "found": 900, "allowed": 1080},
                                               {"post": path_of("2027-10-13-tips"), "image": None, "limit": "missing", "found": "none", "allowed": "one"}])
    run_parent(manual, task)
    why = {e["post"]: e["why"] for e in listed(manual)["not_ready"]}
    assert why["2027-10-11-launch"] == "Not ready: the image is 900 pixels high, and it must be 1080."
    assert why["2027-10-13-tips"] == "Not ready: its image was not made."


def test_nothing_to_post_says_so(manual):
    assert listed(manual)["text"] == "There is no post for you to publish by hand."


def test_late_is_computed_from_the_slot(manual, monkeypatch):
    prepare(manual)
    set_clock(monkeypatch, "2027-10-12T00:00:00-03:00")
    assert [p["state"] for p in listed(manual)["posts"]] == ["late", "to post"]
    assert first(manual)["state"] == "waiting"


def test_posted_from_the_terminal_on_a_waiting_record_writes_the_ledger_the_record_and_one_cell_and_the_bridge_sends_nothing(rig, monkeypatch):  # noqa: F811
    world = rig.world
    prepare(world)
    set_clock(monkeypatch, IN_WINDOW)
    before = calendar(world)
    out = mark(world, " " + GOOD + "?utm=1\n")
    assert (out["address"], out["calendar"], out["replaced"]) == (GOOD, "set", None) and out["text"].startswith("Recorded: " + GOOD)
    held = record(rig)
    assert (held["state"], held["address"], held["sent_to"]) == ("marked", GOOD, [])
    assert calendar(world).count("| manual |") == 1 and before.count("| manual |") == 0
    assert (Path(data_dir(world)) / "published-by-hand" / "instagram" / "2027-10-11-launch.json").is_file()
    rig.bridge.handovers.deliver()
    assert rig.texts() == [] and rig.files() == [] and scheduled_jobs(world) == []
    assert [p["state"] for p in listed(world)["posts"]] == ["posted", "to post"] and GOOD in listed(world)["text"]
    again = mark(world, "https://www.instagram.com/reel/Zzz999/", channel="page")
    assert again["replaced"] == GOOD and "It replaces " + GOOD in again["text"]


@pytest.mark.parametrize("text", ["not an address", "http://www.instagram.com/p/Cabc123xyz/", "https://evil.example/p/Cabc123xyz/", "https://www.instagram.com/stories/x/1/"])
def test_a_refused_address_writes_nothing(manual, text):
    prepare(manual)
    before = calendar(manual), first(manual)
    with pytest.raises(ops_core.OpsError):
        mark(manual, text)
    assert (calendar(manual), first(manual)) == before and not (Path(data_dir(manual)) / "published-by-hand").exists()


def test_a_platform_with_no_form_of_an_address_records_nothing(manual, monkeypatch, tmp_path):
    prepare(manual)
    (tmp_path / "instagram.json").write_text("{}")
    monkeypatch.setattr(ops_handover, "PLATFORMS_DIR", str(tmp_path))
    with pytest.raises(ops_core.OpsError):
        mark(manual)
    assert first(manual)["state"] == "waiting"


@pytest.mark.parametrize("channel", ["messaging", "mcp", "chat", None])
def test_both_are_refused_from_a_messaging_app_and_the_mcp_mode(manual, channel):
    prepare(manual)
    with pytest.raises(ops_core.OpsError):
        ops.posts_by_hand(manual["path"], channel=channel)
    with pytest.raises(ops_core.OpsError):
        ops.posted(manual["path"], ID, GOOD, channel=channel)
    assert first(manual)["state"] == "waiting"
    assert all(set(operations.by_name(n)["channels"]) == {"terminal", "page"} for n in ("posts-by-hand", "posted"))


def test_limit_88_b_the_address_is_recorded_from_the_person_in_the_terminal_or_on_the_page_only_for_a_hand_over_of_the_project(manual):
    prepare(manual)
    for bad in ("instagram/no-such-post", "../../etc/passwd", "linkedin/2027-10-11-launch"):
        with pytest.raises(ops_core.OpsError):
            mark(manual, id=bad)
    assert not (Path(data_dir(manual)) / "published-by-hand").exists() and calendar(manual).count("| manual |") == 0
    assert mark(manual, channel="page")["address"] == GOOD and scheduled_jobs(manual) == []


def test_no_text_of_a_post_is_in_a_record_or_a_steps_result(manual):
    task, _, _ = prepare(manual)
    write_content(manual, "2027-10-11-launch", comment=None, image=IMAGE_PATH)
    caption = listed(manual, handover_id=ID)["post"]["caption"]
    mark(manual)
    s, conn = store(manual)
    held = "".join(p.read_text(encoding="utf-8") for p in Path(data_dir(manual)).rglob("*.json") if "week-summaries" not in str(p))
    assert caption not in held + json.dumps(s.task_get(conn, task)["step_state"])


def test_progress_names_the_posts_and_stops_when_all_are_posted(manual, monkeypatch):
    prepare(manual)
    assert ops.progress(manual["path"])["text"].splitlines()[-1] == "To publish by hand: 2. The next one: Mon 11/10/2027 09:00 UTC-03:00."
    mark(manual)
    assert "To publish by hand: 1. The next one: Wed 13/10/2027 09:00 UTC-03:00." in ops.progress(manual["path"])["text"]
    mark(manual, "https://www.instagram.com/p/Other123/", id=SECOND)
    assert "To publish by hand" not in ops.progress(manual["path"])["text"]


def test_the_page_routes_call_the_operations():
    service = st.load("service")
    found = {(r["method"], r["op"]): r["pattern"] for r in service.ROUTES if r["op"] in ("posts-by-hand", "posted")}
    assert found == {("GET", "posts-by-hand"): "/projects/{p}/posts-by-hand", ("POST", "posted"): "/projects/{p}/posts-by-hand/posted"}


def test_the_pages_query_takes_a_post_id_with_its_slash():
    service = st.load("service")
    route = [r for r in service.ROUTES if r["op"] == "posts-by-hand"][0]
    assert service._query(route, "handover_id=instagram%2F2027-10-11-launch") == {"handover_id": ID}


def test_the_bridge_and_these_operations_say_a_hand_over_with_the_same_keys():
    bridge, rules = st.load("messaging_handover"), st.load("manual_document")
    assert (bridge.WHY, bridge.RECORDED, bridge.REFUSAL_KEYS) == (rules.WHY_KEYS, rules.RECORDED_KEYS, rules.REFUSAL_KEYS)


def test_a_page_with_answer_withheld_refuses_posted_and_still_shows_the_list(manual):
    prepare(manual)
    accept(manual["path"], {"page": ["read"]})
    service = st.load("service")
    project = {"id": service.project_id(manual["path"]), "name": "bench", "path": manual["path"]}
    world = types.SimpleNamespace(svc=service.Service(ops, [project], TOKEN, PORT, None, log=lambda line: None))
    base = f"/api/v1/projects/{project['id']}/posts-by-hand"
    status, _, body = call(world, "POST", base + "/posted", {"handover_id": ID, "address": GOOD})
    assert (status, body["error"]) == (409, "refused") and first(manual)["state"] == "waiting"
    status, _, body = call(world, "GET", base)
    assert status == 200 and [p["id"] for p in body["posts"]] == [ID, SECOND]
    accept(manual["path"], {"page": ["read", "answer"]})
    assert call(world, "POST", base + "/posted", {"handover_id": ID, "address": GOOD})[0] == 200 and first(manual)["state"] == "marked"


@pytest.mark.parametrize("channels", [None, {"page": ["read"]}, {"page": ["read", "answer"], "messaging": ["read", "answer"]}])
def test_no_policy_file_accepted_before_posted_reads_as_widened(manual, monkeypatch, channels):
    before = {name: {**group, "operations": tuple(op for op in group["operations"] if op not in ("posted", "posts-by-hand"))} for name, group in operations.GROUPS.items()}
    with monkeypatch.context() as patch:      # accepted by the table as it was, with neither operation in a group
        patch.setattr(ops.operations, "GROUPS", before)
        accept(manual["path"], channels)
    shown = ops.config(manual["path"])
    assert shown["accepted"] is True and shown["widening"] == []


def test_posted_on_a_missed_record_records_the_address(manual):
    prepare(manual)
    handovers = st.load("handover_record")
    handovers.write(data_dir(manual), {**first(manual), "state": "missed"})
    assert mark(manual)["address"] == GOOD and first(manual)["state"] == "marked"


def test_when_every_post_is_late_progress_says_only_how_many_and_the_list_says_each_date(manual, monkeypatch):
    prepare(manual)
    set_clock(monkeypatch, "2027-10-20T00:00:00-03:00")
    assert ops.progress(manual["path"])["text"].splitlines()[-1] == "To publish by hand: 2."
    assert "Mon 11/10/2027 09:00 UTC-03:00, instagram" in listed(manual)["text"] and "Wed 13/10/2027" in listed(manual)["text"]


def test_a_week_of_one_post_never_says_1_posts(manual):
    instagram_week(manual, keys=("2027-10-11-launch",))
    task, _ = week_task(manual, {"week": WEEK, "platform": "instagram"})
    out = ops_steps.run_step(manual["path"], task)
    assert out["next"].startswith("To publish by hand: 1. The next one: Mon 11/10/2027 09:00 UTC-03:00. ") and "1 posts" not in out["next"]


@pytest.mark.parametrize("bad", ["\x1b]52;c;aGk=\x07", "\u202e", "\x1b[2J"])
def test_a_character_nobody_can_see_never_reaches_the_terminal_raw(manual, capsys, bad):
    prepare(manual, image=False)
    write_content(manual, "2027-10-11-launch", text=f"Launch{bad} day \U0001f469\u200d\U0001f4bb", comment=None)
    for argv in (["posts-by-hand", "--project", manual["path"], "--handover", ID], ["posts-by-hand", "--project", manual["path"]]):
        assert cli.main(argv) == 0
        out = capsys.readouterr().out
        assert bad[0] not in out and "<U+" in out and "written as codes: 1" in out
