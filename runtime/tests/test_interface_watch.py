"""Tests of the page's change watcher (interface/js/watch.js), kept with the module: the watcher asks the service for the change signal
every second while the tab is visible and reloads when it moves, asks nothing while the tab is hidden and reloads once on return, makes
one full reload after thirty quiet seconds, backs off to ten seconds after a failed read, stops for good on a refused token, and
coalesces the reloads asked for while one runs. No browser, no model and no service: the module runs under Node with a fake clock.

The cases are copied unchanged from `test_interface_live.py` (package K-2 of the new interface), which is deleted with the old page
(package X-1); that file's other cases test the old page's screens and `main.js`, which are deleted with it.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_watch.py
"""
from __future__ import annotations

from interface_kit import needs_node, run_plates_node as run_node


# --- the watcher: a fake clock ----------------------------------------------------------------------------------------------

CLOCK = r"""
// A clock that runs the timers due by hand, and lets the promises they start settle before it goes on.
export function makeClock() {
  let at = 0;
  let next = 1;
  const timers = new Map();
  const flush = async () => { for (let i = 0; i < 25; i++) await Promise.resolve(); };
  return {
    now: () => at,
    setTimer: (fn, ms) => { const id = next++; timers.set(id, { fn, due: at + ms }); return id; },
    clearTimer: (id) => { timers.delete(id); },
    pending: () => timers.size,
    async advance(ms) {
      const end = at + ms;
      await flush();
      for (;;) {
        const due = [...timers.entries()].filter(([, t]) => t.due <= end).sort((a, b) => a[1].due - b[1].due || a[0] - b[0])[0];
        if (!due) break;
        at = Math.max(at, due[1].due);
        timers.delete(due[0]);
        due[1].fn();
        await flush();
      }
      at = end;
      await flush();
    },
  };
}
"""

WATCH = CLOCK + r"""
import { createWatcher, coalesce } from "@JS@/watch.js";

function rig(options = {}) {
  const clock = makeClock();
  const log = { reads: [], reloads: [] };
  const state = { key: "1", hidden: false, fail: null, latency: 0, reloadOk: true };
  const watcher = createWatcher({
    read: async () => {
      log.reads.push(clock.now());
      if (state.latency) await new Promise((resolve) => clock.setTimer(resolve, state.latency));
      if (state.fail) throw state.fail;
      return state.key;
    },
    reload: async (reason) => { log.reloads.push([clock.now(), reason]); watcher.reloaded(); return state.reloadOk; },
    hidden: () => state.hidden,
    setTimer: clock.setTimer, clearTimer: clock.clearTimer, now: clock.now, ...options,
  });
  return { clock, log, state, watcher };
}

const out = {};

// 1. one read at once (the baseline), then one every second, and no reload while the number does not move
{
  const { clock, log, watcher } = rig();
  watcher.start();
  await clock.advance(0);
  await clock.advance(5000);
  out.cadence = { reads: log.reads, reloads: log.reloads };
  watcher.stop();
}
// 2. the number moves: one reload, at the read that saw it, and none after it
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(2500);
  state.key = "2";
  await clock.advance(1000);
  const afterChange = log.reloads.map((r) => r[1]);
  await clock.advance(4000);
  out.change = { afterChange, total: log.reloads.length, reason: log.reloads[0] && log.reloads[0][1] };
  watcher.stop();
}
// 3. hidden: no read, no timer; visible again: one reload at once, then the cadence goes on, and a change made while hidden is not reloaded twice
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  const before = log.reads.length;
  state.hidden = true;
  watcher.visibilityChanged();
  const timersWhileHidden = clock.pending();
  await clock.advance(120000);
  const readsWhileHidden = log.reads.length - before;
  state.key = "9";
  state.hidden = false;
  watcher.visibilityChanged();
  await clock.advance(0);
  const reloadsOnReturn = log.reloads.map((r) => r[1]);
  const readsAfterReturn = log.reads.length;
  await clock.advance(3000);
  out.hidden = { timersWhileHidden, readsWhileHidden, reloadsOnReturn, reloadsAfter: log.reloads.length, moreReads: log.reads.length - readsAfterReturn };
  watcher.stop();
}
// 4. the safety net: 30 s with no reload at all is one full reload; a reload of any other cause starts the 30 s again
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(29000);
  const early = log.reloads.length;
  await clock.advance(2000);
  const first = log.reloads.map((r) => [r[0], r[1]]);
  await clock.advance(20000);
  state.key = "2";                         // a change at about 51 s resets the clock of the net
  await clock.advance(1000);
  await clock.advance(25000);
  const quiet = log.reloads.length;
  await clock.advance(6000);
  out.safety = { early, first, quiet, last: log.reloads.slice(-1)[0][1], total: log.reloads.length };
  watcher.stop();
}
// 5. a read that fails: one reload so that the page says so, the next read after 10 s, and a reload when it answers again
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  state.fail = Object.assign(new Error("down"), { name: "ApiError", status: 0 });
  await clock.advance(1000);
  const failedAt = log.reads.slice(-1)[0];
  await clock.advance(9000);
  const between = log.reads.filter((t) => t > failedAt && t < failedAt + 10000).length;
  state.fail = null;
  await clock.advance(1000);
  out.failing = { reloads: log.reloads.map((r) => r[1]), between, nextAt: log.reads.filter((t) => t > failedAt)[0] - failedAt };
  watcher.stop();
}
// 5b. a reload that failed without a lost connection (the service answered a refusal): read again after 10 s, and reloaded once it works
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  state.reloadOk = false;
  state.key = "2";
  await clock.advance(1000);
  const failedAt = clock.now();
  await clock.advance(9000);
  const between = log.reads.filter((t) => t > failedAt && t < failedAt + 10000).length;
  state.reloadOk = true;
  await clock.advance(1000);
  out.refused = { reloads: log.reloads.map((r) => r[1]), between, nextAt: log.reads.filter((t) => t > failedAt)[0] - failedAt };
  watcher.stop();
}
// 6. the token was refused: the client already sent the page back to the prompt, so the watcher stops for good
{
  const { clock, log, state, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  state.fail = Object.assign(new Error("no"), { name: "ApiError", status: 401, unauthorized: true });
  await clock.advance(1000);
  const reads = log.reads.length;
  await clock.advance(60000);
  out.unauthorized = { reloads: log.reloads.length, moreReads: log.reads.length - reads, timers: clock.pending() };
}
// 7. a slow read does not overlap the next: the next waits a second after it ended
{
  const { clock, log, state, watcher } = rig();
  state.latency = 3000;
  watcher.start();
  await clock.advance(10000);
  out.slow = log.reads;
  watcher.stop();
}
// 8. stop: nothing is read afterwards
{
  const { clock, log, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  watcher.stop();
  const reads = log.reads.length;
  await clock.advance(60000);
  out.stopped = { moreReads: log.reads.length - reads, timers: clock.pending() };
}
// 8c. a read made beside the reloads that fails after stop(): nothing is armed, and a later start begins clean
{
  const { clock, log, watcher } = rig();
  watcher.start();
  await clock.advance(1000);
  watcher.stop();
  watcher.missed();
  const armed = clock.pending();
  const reloads = log.reloads.length;
  watcher.start();
  await clock.advance(2000);
  out.missedAfterStop = { armed, more: log.reloads.length - reloads };
  watcher.stop();
}
// 8b. a reload that read the signal before its data rebases the watcher: the page's own write, answered and reloaded at once, is not
// reloaded a second time by the next read; a write after that read still is
{
  const { clock, log, state, watcher } = rig();
  const real = log;
  watcher.start();
  await clock.advance(2000);
  state.key = "2";                       // the page wrote; its reload read the signal ("2") before its data
  watcher.reloaded("2");
  await clock.advance(1000);
  const afterOwnWrite = real.reloads.length;
  state.key = "3";                       // a writer outside the page, after that
  await clock.advance(1000);
  out.rebase = { afterOwnWrite, afterOther: real.reloads.map((r) => r[1]) };
  watcher.stop();
}
// 9. coalesce: calls made while a run is in progress make one run more, and every caller waits for the last
{
  let running = 0;
  let max = 0;
  const runs = [];
  const gate = [];
  const run = coalesce(async (reason) => {
    running += 1;
    max = Math.max(max, running);
    runs.push(reason);
    await new Promise((resolve) => gate.push(resolve));
    running -= 1;
  });
  const done = [];
  const first = run("a").then(() => done.push("first"));
  const second = run("b").then(() => done.push("second"));
  const third = run("c").then(() => done.push("third"));
  await Promise.resolve();
  gate.shift()();
  await new Promise((r) => setTimeout(r, 0));
  const midway = { runs: runs.slice(), done: done.slice() };
  gate.shift()();
  await Promise.all([first, second, third]);
  out.coalesce = { midway, runs, max, done };
}
// 9b. join: a screen that asks to reload after a write the client already asked a reload for waits for that one
{
  let runs = 0;
  const gate = [];
  const run = coalesce(async () => { runs += 1; await new Promise((resolve) => gate.push(resolve)); return true; });
  const fromClient = run("write");
  const fromScreen = run.join("screen");
  const again = run.join("screen");
  await Promise.resolve();
  gate.shift()();
  const results = await Promise.all([fromClient, fromScreen, again]);
  // a screen with nothing running starts one; a call during it queues one more, which a later join waits for
  const solo = run.join("screen");
  const queued = run("watcher");
  const joined = run.join("screen");
  gate.shift()();
  await new Promise((r) => setTimeout(r, 0));
  gate.shift()();
  await Promise.all([solo, queued, joined]);
  out.join = { results, total: runs, sameQueued: queued === joined };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_watcher_reads_every_second_while_visible_and_reloads_only_when_the_number_moves(tmp_path):
    got = run_node(tmp_path, WATCH)
    assert got["cadence"]["reads"] == [0, 1000, 2000, 3000, 4000, 5000], "a baseline at once, then one read a second"
    assert got["cadence"]["reloads"] == [], "the number did not move: nothing is reloaded"
    assert got["change"]["afterChange"] == ["change"] and got["change"]["total"] == 1, "one reload, at the read that saw the new number"


@needs_node
def test_the_watcher_asks_nothing_while_hidden_and_reloads_once_on_return(tmp_path):
    hidden = run_node(tmp_path, WATCH)["hidden"]
    assert hidden["timersWhileHidden"] == 0 and hidden["readsWhileHidden"] == 0
    assert hidden["reloadsOnReturn"] == ["return"], "one reload on return, though the number moved while hidden"
    assert hidden["reloadsAfter"] == 1 and hidden["moreReads"] == 3, "the cadence goes on and the number read on return is the new baseline"


@needs_node
def test_the_watcher_makes_one_full_reload_after_thirty_quiet_seconds_and_a_reload_starts_the_count_again(tmp_path):
    safety = run_node(tmp_path, WATCH)["safety"]
    assert safety["early"] == 0, "nothing is reloaded before 30 s"
    assert safety["first"] == [[30000, "safety"]], "the net is one reload at 30 s"
    assert safety["last"] == "safety" and safety["quiet"] == 2, "a change reloads once; the net waits 30 s after it, not after the last net"
    assert safety["total"] == 3


@needs_node
def test_the_watcher_says_a_failed_read_backs_off_to_ten_seconds_and_reloads_when_the_service_is_back(tmp_path):
    failing = run_node(tmp_path, WATCH)["failing"]
    assert failing["reloads"] == ["unreachable", "recovered"], "the page is told once, and told again when it can read"
    assert failing["between"] == 0 and failing["nextAt"] == 10000, "the next read is ten seconds after the failed one"


@needs_node
def test_the_watcher_stops_for_good_when_the_token_is_refused_and_when_it_is_stopped_and_never_overlaps_a_slow_read(tmp_path):
    got = run_node(tmp_path, WATCH)
    assert got["unauthorized"] == {"reloads": 0, "moreReads": 0, "timers": 0}
    assert got["stopped"] == {"moreReads": 0, "timers": 0}
    assert got["slow"] == [0, 4000, 8000], "the next read waits a second after the last one ended"


@needs_node
def test_a_reload_that_read_the_signal_first_rebases_the_watcher_so_the_pages_own_write_is_not_reloaded_twice(tmp_path):
    got = run_node(tmp_path, WATCH)["rebase"]
    assert got["afterOwnWrite"] == 0, "the signal moved, but the reload that answered the write had read it"
    assert got["afterOther"] == ["change"], "a write by someone else after that read is still reloaded"


@needs_node
def test_a_reload_that_the_service_refused_is_read_again_after_ten_seconds_and_not_left_to_the_safety_net(tmp_path):
    got = run_node(tmp_path, WATCH)["refused"]
    assert got["between"] == 0 and got["nextAt"] == 10000
    assert got["reloads"] == ["change", "recovered"]


@needs_node
def test_a_screen_that_joins_waits_for_the_reload_the_client_asked_for_instead_of_asking_for_another(tmp_path):
    got = run_node(tmp_path, WATCH)["join"]
    assert got["results"] == [True, True, True]
    assert got["total"] == 3, "the write's reload ran once for the client and both screens; the solo, and the one a later call queued, are the other two"
    assert got["sameQueued"] is True, "a join while one is queued is the queued one"


@needs_node
def test_calls_to_reload_made_during_a_reload_make_one_more_and_every_caller_waits_for_the_last(tmp_path):
    got = run_node(tmp_path, WATCH)["coalesce"]
    assert got["midway"]["runs"] == ["a", "c"] and got["midway"]["done"] == ["first"], "the second run is started when the first ends"
    assert got["runs"] == ["a", "c"] and got["max"] == 1, "never two at once; the second call is merged into the third"
    assert sorted(got["done"]) == ["first", "second", "third"]


@needs_node
def test_a_read_that_is_missed_after_stop_arms_nothing(tmp_path):
    assert run_node(tmp_path, WATCH)["missedAfterStop"] == {"armed": 0, "more": 0}
