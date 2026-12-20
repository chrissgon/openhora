"""Tests of the time-lapse (package C-4 of the new interface): `interface/js/app/models/replay.js` and the mount of SCREEN-11,
`interface/js/app/mount/replay.js`.

The replay's lanes are the state timeline read (G-23) and its span the runtime's clock (G-6): the model is checked under Node for the lanes a timeline
gives, for its start and for the controls a day's record drives (play, the clock's step, seek, the previous and next change, the day, the speed, the
Agents filter); the mount runs in the shell over the kit's fake document (the prelude of `test_interface_app_feed.py`, whose fake service answers the
timeline and the clock in their designs' shapes): it reads the day's timeline once, its panel stands in the place of the frame's bottom panel, it sends
nothing, Escape and "Back to live" close the route to the building once, and the Feed tab ends it with the panel open on Feed. A service without the
timeline read draws the "empty" status: the span not recorded, play disabled, no invented lane (D-4).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_replay.py
"""
from __future__ import annotations

import json

from test_interface_app_feed import A1, A2, CLOCK, PID, TIMELINE, prelude
from test_interface_blocks import needs_node, run_node


# --- the model, pure ------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_replay_opens_empty_with_no_record_and_play_does_nothing(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as r from "@JS@/app/models/replay.js";
import { DEFAULT_SPEED } from "@JS@/blocks/replay-model.js";
const now = new Date(2026, 11, 19, 9, 30);
const start = r.startReplay(now);
console.log(JSON.stringify({ start, DEFAULT_SPEED, played: r.play(start), ticked: r.tick(start, 60000),
  spans: [r.spanOf("today", now), r.spanOf("yesterday", now), r.spanOf("today", new Date(2026, 11, 19, 0, 0))],
  yesterday: r.pickDay(start, "yesterday", now).replay, wrongDay: r.pickDay(start, "tomorrow", now) === start }));
""")
    assert out["start"] == {"view": "open", "replay": {"status": "empty", "playback": "paused", "day": "today", "speed": out["DEFAULT_SPEED"], "span": 570,
                                                       "minute": 0, "lanes": [], "gaps": []}}, "no timeline read (G-23): the day drawn as not recorded"
    assert out["played"] == out["start"] and out["ticked"] == out["start"], "a day with no record does not play"
    assert out["spans"] == [570, 1440, 1], "today so far on the browser's clock, yesterday a whole day, at least one minute"
    assert out["yesterday"]["day"] == "yesterday" and out["yesterday"]["span"] == 1440 and out["yesterday"]["status"] == "empty"
    assert out["wrongDay"] is True


@needs_node
def test_with_a_record_the_controls_play_step_and_seek_inside_the_span(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as r from "@JS@/app/models/replay.js";
const now = new Date(2026, 11, 19, 12, 0);
const lanes = [
  { agent: "a", stretches: [{ state: "working", from: 60, to: 120 }], tasks: [{ id: "4", n: 2, title: "T", from: 90, to: 150 }] },
  { agent: "b", stretches: [{ state: "waiting", from: 200, to: 240 }], tasks: [] },
];
let m = r.withRecord(r.startReplay(now), { lanes, gaps: [{ from: 0, to: 30 }] });
const ready = m.replay.status;
m = r.play(m);
const playing = m.replay.playback;
const ticked = r.tick(m, 2000).replay.minute;
const ended = r.tick(r.seek(m, 715), 60000).replay;
const changes = r.changes(lanes);
const nextFrom0 = r.next(r.seek(m, 0)).replay.minute, nextFrom120 = r.next(r.seek(m, 120)).replay.minute, nextLast = r.next(r.seek(m, 240)).replay;
const prevFrom100 = r.previous(r.seek(m, 100)).replay.minute, prevFirst = r.previous(r.seek(m, 30)).replay.minute;
const clamp = [r.seek(m, -5).replay.minute, r.seek(m, 9999).replay];
const replayed = r.play({ ...m, replay: { ...m.replay, playback: "ended", minute: 720 } }).replay;
const paused = r.pause(m).replay.playback;
const speeds = [r.setSpeed(m, 600).replay.speed, r.setSpeed(m, 7).replay.speed];
const shown = r.showAgents(m, ["b", "zz", "a"]).replay.shown;
const empty = r.withRecord(r.startReplay(now), { lanes: [{ agent: "a", stretches: [], tasks: [] }] }).replay.status;
const view = [r.setView(m, "closed").view, r.setView(m, "sideways").view];
console.log(JSON.stringify({ ready, playing, ticked, ended, changes, nextFrom0, nextFrom120, nextLast, prevFrom100, prevFirst, clamp, replayed, paused, speeds, shown,
  empty, view, span: m.replay.span }));
""")
    assert out["ready"] == "ready" and out["playing"] == "playing"
    assert out["ticked"] == 6, "two seconds at 180x is six minutes of the day"
    assert out["ended"]["minute"] == out["span"] and out["ended"]["playback"] == "ended"
    assert out["changes"] == [60, 90, 120, 150, 200, 240]
    assert [out["nextFrom0"], out["nextFrom120"], out["prevFrom100"], out["prevFirst"]] == [60, 150, 90, 0]
    assert out["nextLast"]["minute"] == out["span"] and out["nextLast"]["playback"] == "ended", "after the last change, the span's end"
    assert out["clamp"][0] == 0 and out["clamp"][1]["minute"] == out["span"] and out["clamp"][1]["playback"] == "ended"
    assert out["replayed"]["minute"] == 0 and out["replayed"]["playback"] == "playing", "an ended replay plays again from the start"
    assert out["paused"] == "paused" and out["speeds"] == [600, 180]
    assert out["shown"] == ["b", "a"], "the filter keeps the day's agents only"
    assert out["empty"] == "empty" and out["view"] == ["closed", "open"]


@needs_node
def test_the_lanes_are_the_timelines_stretches_of_working_and_waiting_and_the_span_the_runtimes_clock(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as r from "@JS@/app/models/replay.js";
const timeline = """ + json.dumps(TIMELINE) + r""";
const clock = """ + json.dumps(CLOCK) + r""";
console.log(JSON.stringify({ lanes: r.lanesOf(timeline, 0, r.spanAt("today", clock)), shifted: r.lanesOf(timeline, 60, 1440),
  spans: [r.spanAt("today", clock), r.spanAt("yesterday", clock), r.spanAt("today", { ...clock, offset_minutes: -120 })], none: r.lanesOf(null, 0, 10),
  loading: r.loading(r.startReplay(new Date(2026, 10, 2, 12, 0))).replay.status }));
""")
    assert out["spans"] == [720, 1440, 600], "today so far in the runtime's zone, yesterday a whole day"
    assert out["lanes"] == [{"agent": A1, "stretches": [{"state": "working", "from": 540, "to": 600}], "tasks": []},
                            {"agent": A2, "stretches": [{"state": "waiting", "from": 630, "to": 720}], "tasks": []}], \
        "one lane per agent, the opening's first; idle draws no stretch; the timeline names no task, so no notch"
    assert out["shifted"][0]["stretches"] == [{"state": "working", "from": 600, "to": 660}], "the minutes count from the runtime day's start"
    assert out["none"] == [] and out["loading"] == "loading"


# --- the mount, in the shell ----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_replay_stands_in_the_panels_place_sends_nothing_and_escape_closes_it_once(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { WORDS } from "@JS@/blocks/replay-model.js";
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
const tab = (key) => all(root, ".wb-blk-feed-tab").find((t) => t.attrs["data-tab"] === key);
tab("replay").click();
await settle();
app.drawNow();
await settle();
const hostPanel = all(root, ".wb-scr-panel").find((p) => !p.cls().includes("wb-scr-11-panel"));
const opened = { hash: win.location.hash, overlay: app.state().overlay, replayPanel: Boolean(one(".wb-scr-11-panel")), hostHidden: hostPanel.hidden === true,
  open: screen.cls().includes("is-panel-open"), badge: text(".wb-scr-11-badge"), play: one(".wb-blk-rp-body button").disabled,
  reads: { timeline: named("timeline").map((c) => c.slice(1)), clock: named("clock").length } };
// Escape inside the replay's own parts: the screen's own key and the shell's Escape close the route once
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const closed = { hash: win.location.hash, overlay: app.state().overlay, replayPanel: Boolean(one(".wb-scr-11-panel")), hostHidden: hostPanel.hidden === true, index,
  length: entries.length };
console.log(JSON.stringify({ opened, step, closed, replay: routes.timelapseHash(P), building: routes.buildingHash(P), writes: writes() }));
""")
    assert out["opened"]["hash"] == out["replay"] and out["opened"]["overlay"] == "replay"
    assert out["opened"]["replayPanel"] and out["opened"]["hostHidden"], "the replay's panel stands in the place of the frame's bottom panel"
    assert out["opened"]["open"] is True, "the frame stands as the replay's open panel, after the base drew its own"
    assert out["opened"]["badge"] == "Replay 00:00" and out["opened"]["play"] is False, "the day's record read (G-23): play is offered"
    assert out["opened"]["reads"] == {"timeline": [[PID, {"day": "today"}]], "clock": 1}, "today's timeline and the clock, each read once"
    assert out["step"]["step"] == "replay"
    assert out["closed"] == {"hash": out["building"], "overlay": None, "replayPanel": False, "hostHidden": False, "index": 0, "length": 2}, \
        "Escape goes back to live: the route closes by one Back, and the frame's panel is back"
    assert out["writes"] == []


@needs_node
def test_a_service_without_the_timeline_draws_the_day_not_recorded_and_play_disabled(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/timelapse", failing={"timeline": [404, "not_found", ""]}) + r"""
import { WORDS } from "@JS@/blocks/replay-model.js";
app.start();
await settle();
console.log(JSON.stringify({ notRecorded: text(".wb-scr-11-panel").includes(WORDS.notRecorded), play: one(".wb-blk-rp-body button").disabled, writes: writes() }));
""")
    assert out["notRecorded"] and out["play"] is True and out["writes"] == []


@needs_node
def test_another_day_reads_its_own_timeline_once(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/timelapse") + r"""
app.start();
await settle();
const select = one(".wb-blk-rp-day");
select.value = "yesterday";
(select.listeners.change || []).forEach((fn) => fn({}));
await settle();
app.drawNow();
await settle();
console.log(JSON.stringify({ timeline: named("timeline").map((c) => c.slice(1)), clock: named("clock").length }));
""")
    assert out == {"timeline": [[PID, {"day": "today"}], [PID, {"day": "yesterday"}]], "clock": 1}


@needs_node
def test_back_to_live_then_escape_in_the_same_turn_closes_the_route_once(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { WORDS } from "@JS@/blocks/replay-model.js";
app.start();
await settle();
app.go(routes.timelapseHash(P));
await settle();
const backs = [];
const back = win.history.back;
win.history.back = () => { backs.push(index); back(); };
all(root, ".wb-blk-rp-btn").find((b) => b.textContent.includes(WORDS.back)).click();
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
console.log(JSON.stringify({ backs, step, hash: win.location.hash, index, building: routes.buildingHash(P) }));
""")
    assert out["backs"] == [1], "one Back for the two asks"
    assert out["hash"] == out["building"] and out["index"] == 0


@needs_node
def test_the_feed_tab_ends_the_replay_with_the_panel_open_on_feed(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/timelapse") + r"""
app.start();
await settle();
const opened = { overlay: app.state().overlay, replayPanel: Boolean(one(".wb-scr-11-panel")) };
const feedTab = all(root, ".wb-scr-11-panel .wb-blk-feed-tab").find((t) => t.attrs["data-tab"] === "feed");
feedTab.click();
await settle();
const screen = one(".wb-scr-03-screen");
console.log(JSON.stringify({ opened, hash: win.location.hash, overlay: app.state().overlay, open: screen.cls().includes("is-panel-open"),
  card: one(".wb-scr-panel .wb-blk-feed").cls(), building: routes.buildingHash(P), writes: writes() }));
""")
    assert out["opened"] == {"overlay": "replay", "replayPanel": True}
    assert out["hash"] == out["building"] and out["overlay"] is None and out["open"] is True and "is-open" in out["card"], \
        "Feed ends the replay (a replace: the deep link had no entry before) and opens the panel on Feed"
    assert out["writes"] == []


@needs_node
def test_on_a_phone_the_replay_holds_the_sheets_line_and_closes_to_the_building(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/timelapse", matches=True) + r"""
app.start();
await settle();
const sheet = one(".wb-blk-psheet");
const opened = { base: app.state().base, overlay: app.state().overlay, sheet: Boolean(sheet.querySelector(".wb-scr-11-sheet")), badge: text(".wb-scr-11-badge") };
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
console.log(JSON.stringify({ opened, step, hash: win.location.hash, overlay: app.state().overlay, building: routes.buildingHash(P), writes: writes() }));
""")
    assert out["opened"] == {"base": "phone", "overlay": "replay", "sheet": True, "badge": "Replay 00:00"}
    assert out["step"]["step"] == "replay" and out["hash"] == out["building"] and out["overlay"] is None
    assert out["writes"] == []
