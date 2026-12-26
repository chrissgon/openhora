"""The chrome, the world, the board, the card, the city and the detail draw the reads of the routes the service does not have yet (the mock rule of
`interface/js/api.js`), and keep what v1 drew when such a read is missing (an older service answers 404).

The answers are the mock world's (`interface/js/mocks/`), read through the real client with the mocks on (this file's runs drop the OPENHORA_MOCKS=off the
runtime's tests set), so a part is checked against the same data the page draws: the chrome's agent states (G-21), doing-now steps (G-24), channel rows
(G-9), credential meters (G-20), live figure (G-19) and areas (G-1); the world's dress (G-6 with the configuration's language) and figures' steps; the
board's Done column (G-22 with the clock); the card's Reopen on a decision an agent took (G-26); the city's start line (G-4); the request detail's live
states (G-21). No browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_gaps_chrome.py
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from test_interface_blocks import BLOCKS_DOM, INTERFACE, NODE, needs_node
from test_interface_mocks import LIVE

JS = INTERFACE / "js"
# The dataset's done tasks finished up to four hours before now: at noon UTC they are all of today, whatever the hour the test runs at.
NOON = "2026-06-15T12:00:00.000Z"
P, H, A = "3f9a1c07d2b4", "a84e6b2f0c19", "5c27d90e81fa"     # the dataset's three projects (js/mocks/content.js)

HEAD = r"""
import "@FAKE@";
import { setToken } from "@JS@/token.js";
globalThis.fetch = async () => new Response(JSON.stringify({ versions: {} }), { status: 200, headers: { "Content-Type": "application/json" } });
setToken("t".repeat(64));
const api = await import("@JS@/app/../api.js");
const { MOCKS, WORLD, CHECKED } = await import("@JS@/mocks/index.js");
for (const n of @LIVE@) MOCKS[n] = n === "versions" ? CHECKED : WORLD;
const chrome = await import("@JS@/app/models/chrome.js");
const { values: prefValues } = await import("@JS@/app/prefs.js");
const out = {};
/** The project's chrome reads as the shell holds them, with the gap reads named in `gaps` (the others left out: an older service's 404). */
async function readsOf(p, gaps) {
  const own = { status: await api.status(p), agents: await api.agents(p), pending: await api.pending(p), costs: await api.costs(p) };
  const fns = { agentStates: api.agentStates, doingNow: api.doingNow, platforms: api.platforms, credentials: api.credentials, live: api.live,
    configRead: api.configRead };
  for (const name of gaps) own[name] = await fns[name](p);
  return own;
}
const ALL = ["agentStates", "doingNow", "platforms", "credentials", "live", "configRead"];
"""


def run(tmp_path: Path, body: str, now: str | None = None) -> dict:
    """Run `body` under Node over the real client with the mocks on; it fills `out`. `now`, an ISO time, pins the clock the mocks read."""
    (tmp_path / "fake-dom.mjs").write_text(BLOCKS_DOM, encoding="utf-8")
    script = tmp_path / "gaps.mjs"
    pin = f'const PINNED = Date.parse("{now}"); Date.now = () => PINNED;\n' if now else ""
    script.write_text((pin + HEAD + body + "\nconsole.log(JSON.stringify(out));\n").replace("@LIVE@", json.dumps(sorted(LIVE))).replace("@JS@", JS.as_uri()).replace("@FAKE@", (tmp_path / "fake-dom.mjs").as_uri()),
                      encoding="utf-8")
    env = dict(os.environ)
    env.pop("OPENHORA_MOCKS", None)
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@needs_node
def test_the_chrome_draws_the_gap_reads_and_keeps_v1_without_them(tmp_path):
    got = run(tmp_path, f"""
const projects = await api.projects();
for (const [key, gaps] of [["with", ALL], ["without", []]]) {{
  const reads = {{ "{H}": await readsOf("{H}", gaps), "{P}": await readsOf("{P}", gaps) }};
  const harbor = chrome.chromeOf({{ projects, reads, chosen: "{H}", prefs: prefValues() }});
  const north = chrome.chromeOf({{ projects, reads, chosen: "{P}", prefs: prefValues() }});
  const rows = (m, id) => m.list.projects.find((p) => p.id === id);
  out[key] = {{
    ada: rows(harbor, "{H}").areas.flatMap((a) => a.agents).find((a) => a.id === "ada"),
    railAda: harbor.rail.agents.find((a) => a.id === "ada"),
    places: rows(north, "{P}").places.map((p) => [p.key, p.name, p.icon || null]),
    channelHash: chrome.placeHash("{P}", "channel-telegram"),
    credentials: north.top.credentials, live: harbor.top.live, phoneLive: harbor.phone.live, areas: rows(north, "{P}").areas.map((a) => a.name),
    canEdit: north.controls.canEdit,
  }};
}}
out.liveStates = (await api.agentStates("{H}")).agents.map((a) => [a.agent, a.state]);
out.northCreds = (await api.credentials("{P}")).credentials.map((c) => c.reference);
""")
    w, wo = got["with"], got["without"]
    # G-21 and G-24: ada works in harbor-app; its row shows its newest step and the rail its step line
    assert ["ada", "working"] in got["liveStates"] and w["ada"]["state"] == "working"
    assert w["ada"]["activity"] == "running a check the page check" and w["railAda"]["step"] == {"word": "running a check", "target": "the page check"}
    assert "activity" not in wo["ada"] and wo["railAda"].get("step") is None, "no doing-now read: no step line (v1)"
    # G-9: the channel row, last, by its platform, opening the channel's panel
    assert w["places"][-1] == ["channel-telegram", "Telegram", "message-square"] and w["channelHash"] == f"#/p/{P}/object/channel/telegram"
    assert not any(k.startswith("channel-") for k, _n, _l in wo["places"]), "no platforms read: no channel row (v1)"
    # G-20 and G-19: the meters by credential and the live figure, on the top bar and the phone alike
    assert [c["name"] for c in w["credentials"]] == got["northCreds"] and {c["unit"] for c in w["credentials"]} == {"runs", "usd"}
    assert w["live"] == {"usdPerMin": 0, "tokPerMin": 1800} and w["phoneLive"] == w["live"]
    assert wo["credentials"] == [] and wo["live"] is None
    # G-1: the areas of the configuration; the editor stays not offered (no editor mount yet)
    assert w["areas"][0] == "Reception" and "Engineering" in w["areas"] and w["canEdit"] is False


@needs_node
def test_the_world_wears_the_clocks_dress_and_a_working_figure_carries_its_step(tmp_path):
    got = run(tmp_path, f"""
const {{ worldOf, dressOf }} = await import("@JS@/app/world.js");
const projects = await api.projects();
const entry = projects.projects.find((p) => p.id === "{H}");
const reads = await readsOf("{H}", ALL);
out.figure = worldOf({{ entry, reads }}).figures.find((f) => f.id === "ada");
out.bare = worldOf({{ entry, reads: await readsOf("{H}", []) }}).figures.find((f) => f.id === "ada");
const clock = await api.clock();
out.clock = clock;
out.today = dressOf({{ clock, language: reads.configRead.language }});
out.days = ["2026-12-20T10:00:00Z", "2026-10-15T10:00:00Z", "2026-06-10T10:00:00Z", "2026-04-02T10:00:00Z"].map((now) => [
  dressOf({{ clock: {{ now, offset_minutes: 0 }}, language: "en" }}), dressOf({{ clock: {{ now, offset_minutes: 0 }}, language: "pt-BR" }})]);
out.off = dressOf({{ clock, language: "en", seasons: false }});
out.noClock = dressOf({{ clock: null, language: "en" }});
out.lateEve = dressOf({{ clock: {{ now: "2026-12-26T23:30:00Z", offset_minutes: 60 }}, language: "en" }});
""")
    assert got["figure"]["step"] == {"kind": "running a check", "target": "the page check"} and got["bare"]["step"] is None
    assert got["days"] == [["christmas", "christmas"], ["halloween", None], [None, "june"], [None, None]]
    assert got["off"] is None and got["noClock"] is None, "seasons off, or no clock read: no dress"
    assert got["lateEve"] is None, "the clock's local date (27 December at its offset) decides, not the UTC date"
    assert got["today"] in ("christmas", "halloween", None)


@needs_node
def test_the_board_draws_todays_done_tasks_from_their_history_and_the_clock_and_none_without_them(tmp_path):
    got = run(tmp_path, f"""
const board = await import("@JS@/app/models/board.js");
const status = await api.status("{P}");
const agents = await api.agents("{P}");
const clock = await api.clock();
const rooms = ["reception", "engineering", "content", "design"];
out.done = {{}};
out.bare = {{}};
out.ids = {{}};
for (const id of rooms) {{
  const ids = board.doneTasksOf({{ id, status, agents }});
  const histories = new Map();
  for (const t of ids) histories.set(t, await api.taskHistory("{P}", t));
  out.ids[id] = ids;
  const made = board.boardOf({{ id, status, agents, clock, histories }});
  out.done[id] = made && made.done ? made.done.map((r) => r.id) : null;
  const bare = board.boardOf({{ id, status, agents }});
  out.bare[id] = bare && bare.done ? bare.done.length : null;
}}
const yesterday = new Date(Date.parse(clock.now) - 86400000).toISOString();
out.old = board.doneToday({{ changes: [{{ task: 1, from: "running", to: "done", at: yesterday }}] }}, clock);
out.now = board.doneToday({{ changes: [{{ task: 1, from: "running", to: "done", at: clock.now }}] }}, clock);
""", now=NOON)
    drawn = [i for ids in got["done"].values() if ids for i in ids]
    assert drawn, "the dataset's done tasks of today are drawn in their rooms' Done column"
    assert all(n == 0 for n in got["bare"].values() if n is not None), "no clock or history: no Done row (v1)"
    for room, ids in got["ids"].items():
        assert got["done"][room] is None or set(got["done"][room]) <= {f"task:{i}" for i in ids}
    assert got["old"] is False and got["now"] is True


@needs_node
def test_a_decision_an_agent_took_offers_reopen_which_sends_the_reopen_once_and_a_refusal_stands(tmp_path):
    got = run(tmp_path, f"""
const card = await import("@JS@/app/models/card.js");
const {{ createDecision }} = await import("@JS@/app/mount/card.js");
const item = await api.pendingItem("{P}", 101);
const model = card.cardOf(item, {{ projectName: "northwind-site", now: new Date() }});
out.model = {{ actions: model.actions, by: model.resolved.by, reopened: model.resolved.reopened || false }};
out.person = card.cardOf({{ ...item, resolved_by: "person" }}, {{ projectName: "n", now: new Date() }}).actions;
out.after = card.cardOf(item, {{ projectName: "n", now: new Date(), reopened: true }}).resolved;
// the mount's controller over a stand-in cache that reads through the real client (the mock world)
const sent = [];
const reads = {{
  use(key, fn, ...args) {{ const e = {{ value: undefined, error: null, loaded: false }}; fn(...args).then((v) => {{ e.value = v; e.loaded = true; }});
    return {{ state: () => ({{ ...e }}), reload() {{}}, release() {{}} }}; }},
  can: () => true, pending: () => null,
}};
const counting = new Proxy(api, {{ get(t, k) {{ const f = t[k]; return typeof f === "function" && k === "reopen" ? (...a) => {{ sent.push(a); return f(...a); }} : f; }} }});
let draws = 0;
const ctx = {{ reads, api: counting, address: "127.0.0.1:8765", route: {{}} }};
const decision = createDecision({{ redraw: () => {{ draws += 1; }}, onNext: () => {{}} }});
decision.aim(ctx, "{P}", 101);
await new Promise((r) => setTimeout(r, 0));
decision.handlers.onReopen(101);
await new Promise((r) => setTimeout(r, 20));
out.first = decision.model({{ projectName: "n", left: 0 }}).resolved;
decision.handlers.onReopen(101);
out.sent = sent.length;
out.opened = (await api.pending("{P}")).pending.filter((p) => p.status === "open" || !p.status).map((p) => p.kind);
// a second card on the same decision (the page reloaded): the service refuses, and the refusal stands under Reopen
const again = createDecision({{ redraw: () => {{}}, onNext: () => {{}} }});
again.aim(ctx, "{P}", 101);
await new Promise((r) => setTimeout(r, 0));
again.handlers.onReopen(101);
await new Promise((r) => setTimeout(r, 20));
const refused = again.model({{ projectName: "n", left: 0 }});
out.refused = {{ failure: refused.failure, reopened: refused.resolved.reopened || false, sent: sent.length }};
""")
    assert got["model"]["actions"] == ["reopen"] and got["model"]["by"]["how"] == "agent" and got["model"]["by"]["agent"]["key"] == "clara"
    assert got["person"] == [], "a decision the person took offers no Reopen"
    assert got["after"]["reopened"] is True
    assert got["first"]["reopened"] is True and got["sent"] == 1, "one reopen; the card then says a new decision waits"
    assert got["refused"]["sent"] == 2 and got["refused"]["reopened"] is False and got["refused"]["failure"]["word"] == "reopen"
    assert "reopened already" in got["refused"]["failure"]["text"]


@needs_node
def test_the_city_draws_the_service_start_line_when_the_answer_gives_one(tmp_path):
    got = run(tmp_path, """
const city = await import("@JS@/app/models/city.js");
const { startOf } = await import("@JS@/app/mount/world.js");
const chromeModel = chrome.chromeOf({ projects: { projects: [] }, prefs: prefValues() });
const base = { projects: [], service: { state: "empty", command: null, message: null }, canvas: true, address: "", chrome: chromeModel, panel: null };
out.with = city.cityOf({ ...base, start: startOf({ projects: [], service_start: { label: "Start the service", command: "python3 runtime/cli.py serve" } }) }).startCommand;
out.without = "startCommand" in city.cityOf({ ...base, start: startOf(await api.projects()) });
""")
    assert got["with"] == "python3 runtime/cli.py serve"
    assert got["without"] is False, "today's projects answer gives no service_start: no start line"


@needs_node
def test_the_request_detail_takes_its_states_from_the_live_state_read(tmp_path):
    got = run(tmp_path, f"""
const {{ requestView }} = await import("@JS@/app/models/detail.js");
const status = await api.status("{H}");
const agents = await api.agents("{H}");
const id = status.requests.find((r) => (r.tasks || []).some((t) => t.agent === "ada")).id;
const live = await api.agentStates("{H}");
const forced = {{ ...live, agents: live.agents.map((a) => (a.agent === "ada" ? {{ ...a, state: "held" }} : a)) }};
const step = (v) => v.request.steps.find((s) => s.agent === "ada").agentState;
out.read = step(requestView({{ id, status, agents, liveStates: forced }}));
out.v1 = step(requestView({{ id, status, agents }}));
""")
    assert got["read"] == "held", "the live state read's word"
    assert got["v1"] in ("working", "idle", "queued", "held", "off", "waiting for you")
