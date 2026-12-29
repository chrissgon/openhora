"""Tests of the room board (package C-5 of the new interface): its model (`interface/js/app/models/board.js`) and its mount
(`interface/js/app/mount/board.js`) over SCREEN-15, `screens/room_board.js` (FLOW-25).

The model is pure, so it runs under Node over the demo fixtures' `status` and `agents` (`interface/js/mocks/fixtures/`). Every room, title and count a case
checks is worked out here in Python from those files, never typed (the plan's section 6, rule 3b): a room is the Reception or an agent's area, a task
is in the room of its agent, a waiting row is an open decision of an agent of the room. "Done (today)" is never drawn: `status` gives no time of a
task's state change (G-22). The mount runs under Node in a frame built by `frame.js`, with the shared fake read cache and client of
test_interface_app_detail.py: a row opens its card or its task's route and the board sends nothing. Last, the shell opens a board's route.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_board.py
"""
from __future__ import annotations

import copy
import json

import pytest

from test_interface_app_detail import AGENTS, PID, PLANNING, STATUS, fixture, node, prelude, shown
from test_interface_blocks import needs_node

TURN_REASONS = ["agent at max_parallel", "project at max_running", "artifact in use", "a code task of the request runs", "could not start, tried again shortly"]


def area(agent: str | None) -> tuple[str, str]:
    """The room key and name of an agent, as `models/chrome.js` `areaOf` gives them."""
    name = agent or PLANNING
    if name == PLANNING:
        return "reception", "Reception"
    row = next((a for a in AGENTS["agents"] if a["name"] == name), {"name": name})
    key = row.get("pack") or row["name"]
    words = key.replace("-", " ").replace("_", " ").strip()
    return key, words[:1].upper() + words[1:]


def rooms() -> list[tuple[str, str]]:
    """Every room of the fixture: the Reception, then each agent's area once."""
    out = [("reception", "Reception")]
    for agent in AGENTS["agents"]:
        if area(agent["name"]) not in out:
            out.append(area(agent["name"]))
    return out


def named(decision: dict, status: dict) -> str:
    """"For request #n: title · " when the decision's task_id is a request's id or one of its tasks', else nothing."""
    for request in status["requests"]:
        if decision.get("task_id") == request["id"] or any(t["id"] == decision.get("task_id") for t in request["tasks"]):
            return f"For request #{request['id']}: {request['title']} · "
    return ""


def expected(key: str, status: dict) -> dict:
    """The board of room `key`, worked out from `status` by the model's rules."""
    decisions = [d for d in status["pending"] if area(d.get("agent"))[0] == key]
    waiting_tasks = {d.get("task_id") for d in decisions}
    held = {h["task_id"]: h for h in status.get("held", [])}
    todo, doing = [], []
    for request in status["requests"]:
        for task in request["tasks"]:
            if area(task.get("agent"))[0] != key:
                continue
            row = {"id": f"task:{task['id']}", "title": task["title"], "agent": shown(task.get("agent")), "state": task["state"]}
            if task["state"] == "running" or (task["state"] == "waiting" and task["id"] not in waiting_tasks):
                doing.append(dict(row, state="waiting for you") if task["state"] == "waiting" else row)
            elif task["state"] in ("ready", "planned", "requested", "blocked", "failed"):
                hold = held.get(task["id"])
                if hold and hold["reason"] not in TURN_REASONS and hold.get("next"):
                    row["held"] = {"reason": hold["reason"], "command": hold["next"]}
                todo.append(row)
    waiting = [{"id": f"decision:{d['id']}", "title": d["title"], "agent": shown(d.get("agent")), "state": "waiting for you", "extra": f"{named(d, status)}waits for you: {d['kind']}"}
               for d in decisions]
    # no clock is given: a room with a task that ended says that its Done column is being read
    ended = any(area(t.get("agent"))[0] == key and t["state"] == "done" and t.get("done_at") for r in status["requests"] for t in r["tasks"])
    return {"state": "ready", "room": dict(rooms())[key], "waiting": waiting, "todo": todo, "doing": doing, "done": [], **({"doneLoading": "Loading..."} if ended else {})}


@needs_node
def test_every_room_of_the_fixture_gets_its_waiting_rows_to_do_and_in_progress_and_no_done_today(tmp_path):
    out = node(tmp_path, r"""
import { boardOf } from "@JS@/app/models/board.js";
const STATUS = """ + json.dumps(STATUS) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const KEYS = """ + json.dumps([k for k, _ in rooms()]) + r""";
console.log(JSON.stringify(Object.fromEntries(KEYS.map((k) => [k, boardOf({ id: k, status: STATUS, agents: AGENTS })]))));
""")
    for key, _ in rooms():
        assert out[key] == expected(key, STATUS), key
    assert any(out[k]["waiting"] for k, _ in rooms()) and any(out[k]["doing"] for k, _ in rooms()), "the fixture fills both columns somewhere"


@needs_node
def test_a_held_row_carries_its_command_a_turn_only_waits_and_a_reason_with_no_command_stands_on_its_row(tmp_path):
    status = copy.deepcopy(STATUS)
    ready = []
    for request in status["requests"]:
        for task in request["tasks"]:
            if task["state"] in ("planned", "running") and len(ready) < 3:
                task["state"] = "ready"
                ready.append(task)
    assert len(ready) == 3, "the fixture has three tasks to make ready"
    status["held"] = [
        {"task_id": ready[0]["id"], "agent": ready[0]["agent"], "reason": "dispatch off", "next": "the run-next command", "commands": []},
        {"task_id": ready[1]["id"], "agent": ready[1]["agent"], "reason": TURN_REASONS[0], "next": None, "commands": []},
        {"task_id": ready[2]["id"], "agent": ready[2]["agent"], "reason": "stopped", "next": None, "commands": []},
    ]
    out = node(tmp_path, r"""
import { boardOf } from "@JS@/app/models/board.js";
const STATUS = """ + json.dumps(status) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const KEYS = """ + json.dumps([k for k, _ in rooms()]) + r""";
console.log(JSON.stringify(KEYS.flatMap((k) => boardOf({ id: k, status: STATUS, agents: AGENTS }).todo)));
""")
    rows = {r["id"]: r for r in out}
    assert rows[f"task:{ready[0]['id']}"]["held"] == {"reason": "openhora is not starting tasks by itself now.", "command": "the run-next command"}
    assert "held" not in rows[f"task:{ready[1]['id']}"] and "extra" not in rows[f"task:{ready[1]['id']}"], "a task that waits its turn is not held (REQ-42)"
    assert "held" not in rows[f"task:{ready[2]['id']}"] and rows[f"task:{ready[2]['id']}"]["extra"] == "held: The agent is stopped or turned off, so it starts nothing. To have it work again, turn it on or change its mode.", \
        "no command to copy: the reason alone, in the page's words"


@needs_node
def test_a_room_no_agent_stands_in_and_a_board_not_read_yet(tmp_path):
    taken = {k for k, _ in rooms()}
    unknown = next(f"room-{n}" for n in range(100) if f"room-{n}" not in taken)
    out = node(tmp_path, r"""
import { boardOf, rowTarget } from "@JS@/app/models/board.js";
const STATUS = """ + json.dumps(STATUS) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
console.log(JSON.stringify({ unknown: boardOf({ id: """ + json.dumps(unknown) + r""", status: STATUS, agents: AGENTS }),
  waiting: boardOf({ id: "reception", status: null, agents: AGENTS }),
  targets: ["decision:7", "task:12", "task:x", "12", "decision:1234567890"].map(rowTarget) }));
""")
    assert out["unknown"] == {"state": "error", "room": unknown.capitalize().replace("-", " "), "error": f'This project has no room "{unknown}".'}
    assert out["waiting"] is None, "nothing is drawn before both reads answered"
    assert out["targets"] == [{"kind": "card", "decision": 7}, {"kind": "task", "task": 12}, None, None, None]


@needs_node
def test_a_task_is_done_today_since_the_moment_the_runtimes_day_began_and_what_is_not_known_is_said(tmp_path):
    """PAGE-TODAY: the day begins at 04:00 UTC in New York; a task done one microsecond before is yesterday's. An end with no record is said, never drawn."""
    status = copy.deepcopy(STATUS)
    tasks = [t for r in status["requests"] for t in r["tasks"] if t.get("agent")]
    agent = tasks[0]["agent"]
    mine = [t for t in tasks if t["agent"] == agent][:1] * 3
    row = lambda n, at: {**mine[0], "id": 900 + n, "title": f"Task {n}", "state": "done", "done_at": at}
    status["requests"] = [{**status["requests"][0], "tasks": [row(1, "2026-07-01T04:00:00.000000Z"), row(2, "2026-07-01T03:59:59.999999Z"), row(3, None),
                                                       row(4, "2026-07-02T03:59:59.999999Z"), row(5, "2026-07-02T04:00:00.000000Z"),
                                                       row(6, "2026-07-02T04:00:00Z")]}]
    status["pending"] = []
    room = next(k for k, name in rooms() if expected(k, STATUS)["state"] == "ready" and any(f"task:{t['id']}" in str(expected(k, STATUS)) for t in tasks if t["agent"] == agent))
    out = node(tmp_path, r"""
import { boardOf, DONE_WORDS } from "@JS@/app/models/board.js";
const input = { id: """ + json.dumps(room) + r""", status: """ + json.dumps(status) + r""", agents: """ + json.dumps(AGENTS) + r""" };
const clock = { day: "2026-07-01", day_start: "2026-07-01T04:00:00.000000Z", day_end: "2026-07-02T04:00:00.000000Z" };
console.log(JSON.stringify({ known: boardOf({ ...input, clock }), asked: boardOf(input), held: boardOf({ ...input, clock, clockError: true }), lost: boardOf({ ...input, clockError: true }), words: DONE_WORDS }));
""")
    assert [t["id"] for t in out["known"]["done"]] == ["task:901", "task:904"] and out["known"]["doneNote"] == out["words"]["noTime"]
    assert out["held"] == out["known"], "a clock already read is used when a later read of it fails: no note says it could not be read"
    assert out["asked"]["done"] == [] and out["lost"]["done"] == [] and out["lost"]["doneNote"] == out["words"]["noClock"]



@needs_node
def test_a_task_opened_from_the_board_shows_back_to_the_room_and_returns_to_the_board(tmp_path):
    """B7: a row of the board opens its task naming the board (the plan's section 2.3): the task's head shows "Back to <room>", and Back returns to the
    board's route."""
    key = next(k for k, _ in rooms() if expected(k, STATUS)["doing"] + expected(k, STATUS)["todo"])
    board = expected(key, STATUS)
    task = (board["doing"] + board["todo"])[0]["id"].split(":")[1]
    out = node(tmp_path, prelude(status=STATUS) + r"""
import { mount } from "@JS@/app/mount/board.js";
import { mount as detail } from "@JS@/app/mount/detail.js";
const at = `#/p/${PID}/object/board/""" + key + r"""`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
frame.overlay.children[0].querySelectorAll(".wb-blk-pl-task").filter((r) => r.attrs["data-id"] === "task:""" + task + r"""")[0].click();
const hash = nav[0][1];
m.dispose();
nav.length = 0;
const d = detail(context(hash, { frame }));
d.update(context(hash, { frame }));
await settle();
d.update(context(hash, { frame }));
const back = frame.overlay.children[0].querySelector(".wb-blk-tk-back");
const words = back ? back.textContent : null;
if (back) back.click();
console.log(JSON.stringify({ hash, words, nav: nav.slice(), at }));
""")
    assert out["hash"] == f"#/p/{PID}/task/{task}"
    assert out["words"] == f"Back to {board['room']}", "the task names the room's board it was opened from"
    assert out["nav"] == [["replace", out["at"]]], "Back returns to the board"

@needs_node
def test_the_mount_opens_the_board_in_the_drawer_and_a_row_opens_its_card_or_its_task(tmp_path):
    key = next(k for k, _ in rooms() if expected(k, STATUS)["waiting"])
    board = expected(key, STATUS)
    other = board["doing"] + board["todo"]
    out = node(tmp_path, prelude(status=STATUS) + r"""
import { mount } from "@JS@/app/mount/board.js";
const at = `#/p/${PID}/object/board/""" + key + r"""`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const rows = el.querySelectorAll(".wb-blk-pl-task");
const seen = { place: frame.overlay.attrs.class, region: el.attrs["aria-label"], rows: rows.map((r) => r.attrs["data-id"]) };
rows.forEach((r) => r.click());
const opened = nav.slice();
nav.length = 0;
const escaped = esc(el);
const afterEscape = nav.slice();
m.dispose();
console.log(JSON.stringify({ seen, opened, escaped, afterEscape, registered, writes: writes(), released, gone: frame.overlay.children.length }));
""")
    ids = [r["id"] for r in board["waiting"] + board["todo"] + board["doing"]]
    assert out["seen"]["place"] == "wb-scr-overlay is-drawer" and out["seen"]["region"] == f"{board['room']} board"
    assert sorted(out["seen"]["rows"]) == sorted(ids)
    want = {f"#/p/{PID}/card/{r['id'].split(':')[1]}" for r in board["waiting"]} | {f"#/p/{PID}/task/{r['id'].split(':')[1]}" for r in other}
    assert {h for _, h in out["opened"]} == want and all(k == "go" for k, _ in out["opened"]), "a waiting row opens its card, any other row its task (FLOW-25)"
    assert out["escaped"] is True and out["afterEscape"] == [["close"]], "Escape closes the panel once and tells the shell it was taken"
    held = sorted(tuple(r) for r in out["registered"] if r[0] is not None)
    assert held[:2] == [(PID, "agents", PID), (PID, "status", PID)] and len(held) == 2 and out["writes"] == [], "the board reads and sends nothing"
    assert [r for r in out["registered"] if r[0] is None] == [[None, "clock"]], "the runtime's clock, for the Done column (G-6)"
    assert sorted(tuple(r) for r in out["released"] if r[0] is not None) == [(PID, "agents"), (PID, "status")] and out["gone"] == 0


@needs_node
def test_the_mount_opens_the_board_in_the_phones_sheet_and_a_failed_read_offers_try_again(tmp_path):
    out = node(tmp_path, prelude(failing={"status": [0, "network", "The service could not be reached. Is it still running?"]}) + r"""
import { mount } from "@JS@/app/mount/board.js";
const at = `#/p/${PID}/object/board/reception`;
const phone = createPhoneFrame({ backdrop });
const m = mount(context(at, { frame: phone, layout: "phone" }));
m.update(context(at, { frame: phone, layout: "phone" }));
await settle();
m.update(context(at, { frame: phone, layout: "phone" }));
const sheet = phone.shell.sheet.content();
const before = calls.filter((c) => c[0] === "status").length;
sheet.el.querySelector(".wb-blk-tfail button").click();
await settle();
console.log(JSON.stringify({ name: sheet.name, text: sheet.el.textContent, again: calls.filter((c) => c[0] === "status").length - before, writes: writes() }));
""")
    assert out["name"] == "Reception board" and "This could not be read." in out["text"] and "could not be reached" not in out["text"]
    assert out["again"] == 1 and out["writes"] == [], "Try again reads the board again"


@needs_node
def test_the_shell_opens_a_boards_route_in_the_buildings_drawer(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/object/board/reception") + r"""
app.start();
await settle();
const s = app.state();
const drawer = one(".wb-scr-overlay");
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, place: drawer.attrs.class, region: drawer.children[0].attrs["aria-label"] }))
""")
    assert out["base"] == "world" and out["overlay"] == "board" and out["place"] == "wb-scr-overlay is-drawer"
    status = fixture("status")
    reception = [d for d in status["pending"] if area(d.get("agent"))[0] == "reception"]
    tasks = [t for r in status["requests"] for t in r["tasks"] if area(t.get("agent"))[0] == "reception" and t["state"] not in ("done", "cancelled")]
    assert out["region"] == ("Reception board" if reception or tasks else "Reception board, empty")


@needs_node
def test_a_waiting_row_names_its_request(tmp_path):
    status = copy.deepcopy(STATUS)
    request = status["requests"][0]
    status["pending"] = [{"id": 90, "kind": "plan", "title": "Plan: caption (2 tasks)", "task_id": request["id"], "agent": None},
                         {"id": 91, "kind": "plan", "title": "Plan: caption (2 tasks)", "task_id": 999, "agent": None}]
    out = node(tmp_path, r"""
import { boardOf } from "@JS@/app/models/board.js";
const STATUS = """ + json.dumps(status) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
console.log(JSON.stringify(boardOf({ id: "reception", status: STATUS, agents: AGENTS }).waiting.map((r) => r.extra)));
""")
    assert out == [f"For request #{request['id']}: {request['title']} · waits for you: plan", "waits for you: plan"]


@needs_node
def test_a_failed_clock_read_is_said_on_the_board_drawn_from_the_mount_also_when_the_room_is_empty(tmp_path):
    empty = {**copy.deepcopy(STATUS), "requests": [], "pending": [], "held": []}
    texts = []
    for status in (STATUS, empty):
        out = node(tmp_path, prelude(status=status, failing={"clock": [404, "not_found", "No such route."]}) + r"""
import { mount } from "@JS@/app/mount/board.js";
import { DONE_WORDS } from "@JS@/app/models/board.js";
const at = `#/p/${PID}/object/board/reception`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
console.log(JSON.stringify({ text: frame.overlay.children[0].textContent, words: DONE_WORDS.noClock }));
""")
        texts.append(out)
    assert all(out["words"] in out["text"] for out in texts), "the note is drawn under the columns and under the empty board"


@needs_node
@pytest.mark.parametrize("end, error, said", [("2026-10-01T00:00:00Z", True, True), ("2999-01-01T00:00:00Z", True, False), ("2026-10-01T00:00:00Z", False, False)],
                         ids=["over-and-failed", "on-and-failed", "over-and-read"])
def test_a_clock_whose_day_is_over_and_whose_read_failed_counts_as_not_read(tmp_path, end, error, said):
    status = {"requests": [{"id": 1, "title": "Bread", "tasks": [{"id": 2, "title": "Bake", "state": "planned"},
                                                                  {"id": 3, "title": "Sell", "state": "done", "done_at": "2026-09-30T09:00:00Z"}]}],
              "pending": [], "held": []}
    out = node(tmp_path, prelude(status=status) + r"""
import { mount } from "@JS@/app/mount/board.js";
import { DONE_WORDS } from "@JS@/app/models/board.js";
const at = `#/p/${PID}/object/board/reception`;
const frame = createDesktopFrame({ backdrop });
const clock = { day_start: "2026-09-30T00:00:00Z", day_end: """ + json.dumps(end) + r""", offset_minutes: 0 };
const failed = """ + json.dumps(error) + r""" ? { status: 500, word: "internal", message: "" } : null;
const values = { status: """ + json.dumps(status) + r""", agents: { agents: [] }, clock };
const stub = context(at, { frame });
stub.reads = { use: (key) => ({ state: () => ({ value: values[key.read], error: key.read === "clock" ? failed : null, loaded: true }), reload() {}, release() {} }) };
mount(stub).update(stub);
await settle();
const text = frame.overlay.children[0].textContent;
console.log(JSON.stringify({ said: text.includes(DONE_WORDS.noClock), done: text.includes("Sell") }));
""")
    assert out == {"said": said, "done": not said}
