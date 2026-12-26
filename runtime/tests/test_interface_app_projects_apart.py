"""What is typed, sent, refused or loaded for one project is never shown in, or sent to, another (LIVE-FIX, review 2): the real shell and the real
mounts over two projects that have agents of the same names and their own texts and hashes, and what a part of the page does when an answer comes back
after it was taken away.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_projects_apart.py
"""
from __future__ import annotations

import json

from test_interface_app_card import OTHER, PID, app_prelude, fixture, node, two_projects
from test_interface_blocks import needs_node

PLANNING = "planning"
AGENT = next(a["name"] for a in fixture("agents")["agents"] if a["name"] != PLANNING)


def apart(start: str, extra: str = "") -> str:
    """The shell over two projects: profile, instructions and conversations of their own; `say` waits until the case answers it."""
    return app_prelude(start, projects=two_projects(), pending={}, items={}) + r"""
const A = """ + json.dumps(PID) + r""", B = """ + json.dumps(OTHER) + r""", AGENT = """ + json.dumps(AGENT) + r""", PLANNING = "planning";
const word_of = (p) => (p === A ? "first" : "second");
const sha = (p) => (p === A ? "a" : "b").repeat(64);
api.threadsOpen = () => true;
api.profile = async (p, agent) => ({ agent, path: "p.md", present: true, sha256: sha(p), characters: 10, cap: 2000, problem: null, text: `Profile of the ${word_of(p)}`, proposal: null });
api.instructions = async (p) => ({ path: "i.md", present: true, sha256: sha(p), characters: 10, cap: 2000, text: `Instructions of the ${word_of(p)}`, problem: null });
api.conversation = async (p) => ({ conversation: "project", messages: [] });
api.profileSet = async (...args) => { calls.push(["profileSet", ...args]); return { ok: true }; };
api.instructionsSet = async (...args) => { calls.push(["instructionsSet", ...args]); return { written: true }; };
const pending = [];
api.say = (...args) => { calls.push(["say", ...args]); return new Promise((resolve, reject) => pending.push({ resolve, reject })); };
const sent = (name) => calls.filter((c) => c[0] === name);
const agentRoute = (p, a) => routes.agentHash(p, a);
const go = async (hash) => { app.go(hash); await settle(); };
const tab = async (w) => { all('[role="tab"]', one(".wb-blk-agd")).filter((t) => t.textContent === w)[0].click(); await settle(); };
const composer = () => one(".wb-blk-agd-composer textarea");
const sendLine = async () => { one(".wb-blk-agd-composer button").click(); await settle(); };
const chatText = () => (one(".wb-blk-agd-body") || { textContent: "" }).textContent;
const profile = () => all(".wb-blk-agd textarea").filter((t) => t.attrs["aria-label"] === "Profile text")[0];
const button = (w, sel) => all(`${sel} button`).filter((b) => b.textContent === w)[0];
const area = () => one("textarea");
const refused = () => { const e = new ApiError(409, "refused", "REFUSAL OF THE FIRST"); pending.shift().reject(e); };
""" + extra + r"""
app.start(); await settle();
"""


@needs_node
def test_instructions_typed_for_one_project_are_not_shown_or_saved_in_the_other(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}/object/instructions/project") + r"""
const first = area().value || area().textContent;
type(area(), "Typed for the first");
await go(routes.objectHash(B, "instructions", "project"));
const second = area().value || area().textContent;
type(area(), "Typed for the second");
const save = all("button").filter((b) => b.textContent === "Save");
save[save.length - 1].click(); await settle();
console.log(JSON.stringify({ first, second, saved: sent("instructionsSet") }));
""")
    assert out["second"] == "Instructions of the second", out
    assert out["saved"] == [["instructionsSet", OTHER, "Typed for the second", "b" * 64]]


@needs_node
def test_a_profile_typed_for_one_projects_agent_is_not_shown_or_saved_in_the_others_agent_of_the_same_name(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}/agent/{AGENT}") + r"""
await tab("Profile");
type(profile(), "Typed for the first");
await go(agentRoute(B, AGENT));
await tab("Profile");
const second = profile().value || profile().textContent;
button("Save", ".wb-blk-agd").click(); await settle();
console.log(JSON.stringify({ second, saved: sent("profileSet") }));
""")
    assert out["second"] == "Profile of the second", out
    assert out["saved"] == [["profileSet", OTHER, AGENT, "Profile of the second", "b" * 64]]


@needs_node
def test_a_chat_draft_of_one_project_is_not_in_the_other_projects_composer(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}/agent/planning") + r"""
await tab("Chat");
type(composer(), "Draft for the first");
await go(agentRoute(B, PLANNING));
await tab("Chat");
const second = composer().value || "";
await sendLine();
console.log(JSON.stringify({ second, said: sent("say") }));
""")
    assert out == {"second": "", "said": []}


@needs_node
def test_a_late_refusal_or_answer_of_one_project_leaves_the_other_projects_chat_and_draft_alone(tmp_path):
    for name, end in (("refusal", "refused();"), ("answer", 'pending.shift().resolve({ ok: true });')):
        (tmp_path / name).mkdir()
        out = node(tmp_path / name, apart(f"#/p/{PID}/agent/planning") + r"""
await tab("Chat");
type(composer(), "Line of the first");
await sendLine();
await go(agentRoute(B, PLANNING));
await tab("Chat");
type(composer(), "Draft of the second");
""" + end + r"""
await settle();
console.log(JSON.stringify({ draft: composer().value, text: chatText(), said: sent("say").map((c) => c[1]), notes: root.textContent.includes("REFUSAL OF THE FIRST") }));
""")
        assert out["draft"] == "Draft of the second", (name, out)
        assert out["notes"] is False and "Line of the first" not in out["text"] and out["said"] == [PID], (name, out)


@needs_node
def test_a_drawer_closed_while_a_line_is_on_its_way_stays_closed_when_the_answer_comes(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}/agent/planning") + r"""
await tab("Chat");
type(composer(), "Line of the first");
await sendLine();
await go(routes.buildingHash(A));
const before = Boolean(one(".wb-blk-agd"));
refused();
await settle();
console.log(JSON.stringify({ before, after: Boolean(one(".wb-blk-agd")), hash: win.location.hash }));
""")
    assert out == {"before": False, "after": False, "hash": f"#/p/{PID}"}


TEAM = r"""
all('[role="tab"]').filter((t) => t.textContent.startsWith("Team"))[0].click(); await settle();
const field = () => one(".wb-blk-tcomp-text");
const teamText = () => one(".wb-blk-tcomp-text").closest(".wb-blk-team, section, div").parentNode.textContent;
"""


@needs_node
def test_the_team_channels_field_keeps_each_projects_own_text_and_a_late_refusal_waits_for_its_project(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}") + TEAM + r"""
type(field(), "Team line of the first");
await go(routes.teamHash(B));
const second = field().value;
type(field(), "Team line of the second");
await go(routes.teamHash(A));
const back = field().value;
one(".wb-blk-tcomp-send").click(); await settle();
await go(routes.teamHash(B));
refused(); await settle();
const late = { field: field().value, error: all('.wb-blk-team [role="alert"]').map((n) => n.textContent) };
await go(routes.teamHash(A));
console.log(JSON.stringify({ second, back, late, first: { field: field().value, error: all('.wb-blk-team [role="alert"]').map((n) => n.textContent) }, said: sent("say").map((c) => c.slice(1, 3)) }));
""")
    assert out["second"] == "", out
    assert out["back"] == "Team line of the first"
    assert out["late"] == {"field": "Team line of the second", "error": []}, out
    assert out["first"]["field"] == "Team line of the first" and out["first"]["error"], "the refusal and its text are there on the first project"
    assert out["said"] == [[PID, "Team line of the first"]]


@needs_node
def test_words_searched_in_one_projects_feed_are_not_searched_in_the_other(tmp_path):
    feed = r"""
api.feedDay = async (p) => ({ day: "2026-10-01", lines: [], counts: {} });
api.feedSearch = async (...args) => { calls.push(["feedSearch", ...args]); return { days: [], results: [] }; };
"""
    out = node(tmp_path, apart(f"#/p/{PID}", feed) + r"""
all('[role="tab"]').filter((t) => t.textContent.startsWith("Feed"))[0].click(); await settle();
const search = () => all("input").filter((i) => i.attrs["aria-label"] === "Search the feed")[0];
const wait = () => new Promise((r) => globalThis.setTimeout(r, 600));
type(search(), "words of the first"); await wait(); await settle();
await go(routes.buildingHash(B)); await wait(); await settle();
const second = search().value || "";
await go(routes.buildingHash(A)); await wait(); await settle();
console.log(JSON.stringify({ second, back: search().value, searched: [...new Set(sent("feedSearch").map((c) => `${c[1]}|${c[2]}`))] }));
""")
    assert out["second"] == "", out
    assert out["back"] == "words of the first" and out["searched"] == [f"{PID}|words of the first"], out


@needs_node
def test_a_day_picked_in_one_projects_feed_is_not_the_others_and_comes_back(tmp_path):
    feed = r"""
api.feedDay = async (...args) => { calls.push(["feedDay", ...args]); return { day: (args[1] || {}).day || "2026-10-01", lines: [], counts: {} }; };
api.clock = async () => ({ today: "2026-10-01", now: "2026-10-01T12:00:00Z", offset_minutes: 0 });
"""
    out = node(tmp_path, apart(f"#/p/{PID}", feed) + r"""
all('[role="tab"]').filter((t) => t.textContent.startsWith("Feed"))[0].click(); await settle();
const day = () => all("select").filter((i) => i.attrs["aria-label"] === "Day")[0];
day().value = "2026-09-30"; (day().listeners.change || []).forEach((fn) => fn({ target: day() })); await settle();
await go(routes.buildingHash(B));
const second = day().value;
await go(routes.buildingHash(A));
console.log(JSON.stringify({ second, back: day().value, asked: [...new Set(sent("feedDay").map((c) => `${c[1]}|${(c[2] || {}).day || ""}`))] }));
""")
    assert out["second"] == "" and out["back"] == "2026-09-30", out
    assert out["asked"] == [f"{PID}|", f"{PID}|2026-09-30", f"{OTHER}|"], out


@needs_node
def test_a_search_still_waiting_for_the_typing_to_pause_is_dropped_when_the_project_changes(tmp_path):
    feed = r"""
api.feedDay = async () => ({ day: "2026-10-01", lines: [], counts: {} });
api.feedSearch = async () => ({ days: [], results: [] });
const waiting = new Set();      // the pause's timers neither run nor cleared
const realSet = globalThis.setTimeout, realClear = globalThis.clearTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => {
  if (!(ms > 100)) return realSet(fn, ms, ...rest);
  const id = realSet(() => { waiting.delete(id); fn(); }, ms, ...rest);
  waiting.add(id);
  return id;
};
globalThis.clearTimeout = (id) => { waiting.delete(id); realClear(id); };
"""
    out = node(tmp_path, apart(f"#/p/{PID}", feed) + r"""
all('[role="tab"]').filter((t) => t.textContent.startsWith("Feed"))[0].click(); await settle();
const search = () => all("input").filter((i) => i.attrs["aria-label"] === "Search the feed")[0];
const before = waiting.size;
type(search(), "words of the first");
const typed = waiting.size - before;
await go(routes.buildingHash(B));
console.log(JSON.stringify({ typed, left: waiting.size - before }));
""")
    assert out == {"typed": 1, "left": 0}, out


@needs_node
def test_a_redraw_of_the_same_project_keeps_the_overlay_and_what_is_typed_in_it(tmp_path):
    out = node(tmp_path, apart(f"#/p/{PID}/agent/planning") + r"""
await tab("Chat");
const field = composer();
type(field, "Half a line");
await go(agentRoute(A, PLANNING));
console.log(JSON.stringify({ same: composer() === field, text: composer().value }));
""")
    assert out == {"same": True, "text": "Half a line"}, out

