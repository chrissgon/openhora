"""Tests of the team channel (package C-4 of the new interface): `interface/js/app/models/team.js` and the mount of SCREEN-7,
`interface/js/app/mount/team.js`, with the send the feed part (`interface/js/app/mount/feed.js`) holds for the panel's Team column.

In v1 the Team tab is the project's conversation (D-10): the rows come from `GET /projects/{p}/conversation` with the conversation `project`, the
person's lines as their own and the others as the reception's, and a message goes to `say`, followed to its end. The model is checked under Node
against the demo fixture of the conversation; the mount runs in the shell over the kit's fake document (the prelude of `test_interface_app_feed.py`)
and is checked to call `say` once with the text as typed, the job followed, the field cleared, the text kept with the block's error when the send
fails, nothing sent where the page may not send, and nothing sent by the erase control until the team erase lands (G-37). Names and ids come from the
fixture files (rule 3b).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_team.py
"""
from __future__ import annotations

import json

from test_interface_app_feed import AGENTS, MESSAGES, PID, fixture, prelude
from test_interface_blocks import needs_node, run_node

CONVERSATION = fixture("conversation")
NOT_AN_AGENT = next(n for n in ("nobody", "nobody-else", "no-such-agent") if n not in AGENTS)


# --- the model, pure ------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_channel_rows_come_from_the_conversation_the_persons_lines_and_the_receptions(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as t from "@JS@/app/models/team.js";
import { clock } from "@JS@/format.js";
import { shownName, PLANNING } from "@JS@/app/models/chrome.js";
const ANSWER = """ + json.dumps(CONVERSATION) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const queued = { ...ANSWER, messages: ANSWER.messages.map((m) => (m.role === "user" ? { ...m, queued: true } : m)) };
const rail = { project: "x", agents: AGENTS.map((id) => ({ id, room: "r", state: id === PLANNING ? "working" : "idle" })), accepted: true, statesRead: true, selected: null };
console.log(JSON.stringify({
  items: t.teamItems(ANSWER, { agents: AGENTS, state: "idle" }), times: ANSWER.messages.map((m) => clock(m.created_at)),
  queued: t.teamItems(queued).filter((i) => i.kind === "person").map((i) => i.status),
  none: [t.teamItems(null), t.teamItems({}), t.teamItems({ messages: "no" })], reception: shownName(PLANNING), PLANNING,
  states: [t.receptionState(rail), t.receptionState({ ...rail, accepted: false }), t.receptionState({ ...rail, agents: null }), t.receptionState(null)],
  model: t.teamModel({ answer: ANSWER, canSend: true }), withDraft: t.teamModel({ canSend: false, draft: "" }).draft, CONVERSATION: t.CONVERSATION,
}));
""")
    items, messages = out["items"], MESSAGES
    assert len(items) == len(messages), "one row per message, in the service's order"
    for item, message in zip(items, messages):
        if message["role"] == "user":
            assert item["kind"] == "person" and "status" not in item, "the person's own line, not queued"
        else:
            assert item["kind"] == "agent" and item["agent"] == out["reception"] and item["agentId"] == out["PLANNING"] and item["state"] == "idle", \
                "every other line is the reception's, the planning agent's"
        assert "".join(p for p in item["parts"] if isinstance(p, str)) == message["text"], "the text as the service gave it"
    assert [i["time"] for i in items] == out["times"]
    assert out["queued"] and set(out["queued"]) == {"queued"}, "a line that waits for the end of a run is marked queued"
    assert out["none"] == [[], [], []], "no answer, no row"
    assert out["states"] == ["working", "not-accepted", "loading", "loading"], "the reception's state is the rail's, or loading while not read"
    assert out["model"]["canSend"] is True and out["model"]["error"] is None and "draft" not in out["model"], "no draft: the field keeps what is typed"
    assert out["withDraft"] == "" and out["CONVERSATION"] == "project", "the project's one conversation (D-10)"


@needs_node
def test_a_mention_is_a_chip_only_for_an_agent_of_the_project_and_the_text_is_kept_whole(tmp_path):
    first, second = AGENTS[1], AGENTS[2]
    text = f"@{first} and @{NOT_AN_AGENT}, ask {second}@x or @{second}."
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as t from "@JS@/app/models/team.js";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const TEXT = """ + json.dumps(text) + r""";
const parts = t.partsOf(TEXT, AGENTS);
console.log(JSON.stringify({ parts, joined: parts.map((p) => (typeof p === "string" ? p : `@${p.mention}`)).join(""), empty: t.partsOf("", AGENTS),
  href: [t.agentHref("000000000000", "Reception"), t.agentHref("000000000000", AGENTS[1])] }));
""")
    mentions = [p["mention"] for p in out["parts"] if isinstance(p, dict)]
    assert mentions == [first, second], "an agent of the project is a chip; another name and an address stay text"
    assert out["joined"] == text, "nothing of the text is lost or changed"
    assert out["empty"] == [""]
    assert out["href"] == ["#/p/000000000000/agent/planning", f"#/p/000000000000/agent/{AGENTS[1]}"], "the reception's name opens the planning agent"


@needs_node
def test_a_send_that_did_not_go_through_gets_the_blocks_error_word(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import * as t from "@JS@/app/models/team.js";
const refused = "20 lines or requests already wait for the end of the run: nothing was stored";
console.log(JSON.stringify([
  t.sendError({ name: "ApiError", status: 0, word: "network", message: "The service could not be reached." }),
  t.sendError({ name: "ApiError", status: 413, word: "too_large", message: "too large" }),
  t.sendError({ name: "ApiError", status: 409, word: "refused", message: refused }),
  t.sendError({ error: "refused", message: refused, status: 409 }),
  t.sendError({ error: "internal", message: "The operation failed.", status: 500 }),
  t.sendError({ name: "AbortError" }), t.sendError(null),
]));
""")
    assert out == ["not-sent", "too-long", "queue-full", "queue-full", "not-sent", None, None]


# --- the mount, in the shell ----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_team_route_draws_the_conversation_and_a_send_goes_to_say_once_and_is_followed(tmp_path):
    text = f"@{AGENTS[1]} please check the pricing page"
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team") + r"""
const TEXT = """ + json.dumps(text) + r""";
app.start();
await settle();
const opened = { overlay: app.state().overlay, rows: all(root, ".wb-blk-team-chat li").length, conversation: named("conversation").map((c) => c.slice(1)),
  chips: all(root, ".wb-blk-team-chat .pui-chip").length };
const field = one(".wb-blk-tcomp-text");
field.value = TEXT;
one(".wb-blk-tcomp-send").click();
one(".wb-blk-tcomp-send").click();
await settle();
console.log(JSON.stringify({ opened, say: named("say"), polled: named("pollJob"), field: field.value, note: Boolean(one(".wb-blk-team-foot .wb-blk-note")),
  writes: writes().map((c) => c[0]) }));
""")
    assert out["opened"]["overlay"] == "team" and out["opened"]["rows"] == len(MESSAGES)
    assert out["opened"]["conversation"] and all(c == [PID, {"conversation": "project"}] for c in out["opened"]["conversation"])
    assert out["say"] == [["say", PID, text]], "one send, the text as typed, mentions as plain text (D-10); a second click while it is sent sends nothing"
    assert out["polled"] == [["pollJob", str(fixture("job")["job"])]], "the send's job is followed to its end"
    assert out["field"] == "" and out["note"] is False, "the field is cleared once the service took the line"
    assert out["writes"] == ["say"], "say is the only write"


@needs_node
def test_a_send_refused_for_a_full_queue_keeps_the_text_and_says_why(tmp_path):
    refused = {"error": "refused", "message": "20 lines or requests already wait for the end of the run: nothing was stored", "status": 409}
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", job_state="failed", job_error=refused) + r"""
import { TEAM_WORDS } from "@JS@/blocks/team.js";
app.start();
await settle();
const field = one(".wb-blk-tcomp-text");
field.value = "hello team";
one(".wb-blk-tcomp-send").click();
await settle();
console.log(JSON.stringify({ field: field.value, note: text(".wb-blk-team-foot .wb-blk-note"), words: TEAM_WORDS.errors["queue-full"], say: named("say").length }));
""")
    assert out["say"] == 1 and out["field"] == "hello team", "the text is put back in the field"
    assert out["words"] in out["note"], "the block's own sentence for a full queue"


@needs_node
def test_a_send_that_cannot_reach_the_service_keeps_the_text_and_says_so(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", say_fails=[0, "network", "The service could not be reached."]) + r"""
import { TEAM_WORDS } from "@JS@/blocks/team.js";
app.start();
await settle();
const field = one(".wb-blk-tcomp-text");
field.value = "hello team";
one(".wb-blk-tcomp-send").click();
await settle();
console.log(JSON.stringify({ field: field.value, note: text(".wb-blk-team-foot .wb-blk-note"), words: TEAM_WORDS.errors["not-sent"], polled: named("pollJob").length }));
""")
    assert out["field"] == "hello team" and out["words"] in out["note"] and out["polled"] == 0


@needs_node
def test_where_the_page_may_not_send_no_composer_is_drawn_and_nothing_is_sent(tmp_path):
    refusal = [412, "not_configured", "The project's configuration is not accepted yet.", "openhora accept-config --project /home/demo/shop"]
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", failing={"status": refusal, "agents": refusal, "costs": refusal, "pending": refusal,
                                                                  "conversation": refusal}) + r"""
import { TEAM_WORDS } from "@JS@/blocks/team.js";
app.start();
await settle();
const panel = one(".wb-scr-panel");
const off = text(".wb-blk-team-off");
const composer = Boolean(panel.querySelector(".wb-blk-tcomp"));
await settle();
console.log(JSON.stringify({ off, composer, words: TEAM_WORDS.withheld, say: named("say").length }));
""")
    assert out["off"] == out["words"] and out["composer"] is False and out["say"] == 0


@needs_node
def test_the_erase_control_sends_nothing_until_the_team_erase_lands(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team") + r"""
app.start();
await settle();
const calls0 = calls.length;
one(".wb-blk-team-head button").click();
await settle();
console.log(JSON.stringify({ writes: writes(), dialog: Boolean(one(".wb-blk-dialog")), hash: win.location.hash, overlay: app.state().overlay }));
""")
    assert out["writes"] == [] and out["dialog"] is False and out["overlay"] == "team", "G-37: no erase in the service yet; nothing opens and nothing is sent"


@needs_node
def test_on_a_phone_the_channel_stands_in_the_sheet_at_full_and_closing_it_closes_the_route(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", matches=True) + r"""
app.start();
await settle();
const sheet = one(".wb-blk-psheet");
const body = sheet.querySelector(".wb-blk-psheet-body");
const opened = { base: app.state().base, overlay: app.state().overlay, full: sheet.cls().includes("is-full"), card: Boolean(body.querySelector(".wb-scr-07-pcard")),
  rows: body.querySelectorAll(".wb-blk-team-chat li").length };
const field = body.querySelector(".wb-blk-tcomp-text");
field.value = "from the phone";
body.querySelector(".wb-blk-tcomp-send").click();
await settle();
const sent = named("say");
(sheet.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", stopPropagation() {}, preventDefault() {} }));
await settle();
console.log(JSON.stringify({ opened, sent, hash: win.location.hash, overlay: app.state().overlay, building: routes.buildingHash(P) }));
""")
    assert out["opened"] == {"base": "phone", "overlay": "team", "full": True, "card": True, "rows": len(MESSAGES)}
    assert out["sent"] == [["say", PID, "from the phone"]]
    assert out["hash"] == out["building"] and out["overlay"] is None, "the sheet going down closes the team route to the building"
