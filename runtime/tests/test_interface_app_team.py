"""Tests of the team channel (package C-4 of the new interface): `interface/js/app/models/team.js` and the mount of SCREEN-7,
`interface/js/app/mount/team.js`, with the send the feed part (`interface/js/app/mount/feed.js`) holds for the panel's Team column.

The Team tab is the conversation `team` (G-32): the rows come from `GET /projects/{p}/conversation` with the conversation `team`, the person's lines
as their own and every other as its author's (the reception's when a row names none), and a message goes to `say`, followed to its end. The model is
checked under Node against the demo fixture of the conversation; the mount runs in the shell over the kit's fake document (the prelude of
`test_interface_app_feed.py`) and is checked to call `say` once with the text as typed, the job followed, the field cleared, the text kept with the
block's error when the send fails, nothing sent where the page may not send, and the channel's erase (G-37) opened, confirmed and refused in its
dialog. Names and ids come from the fixture files (rule 3b).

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
  SAY: t.SAY_OPTIONS,
  authored: t.teamModel({ answer: { messages: [{ id: 1, author: "person", text: "hi" }, { id: 2, author: AGENTS[1], text: "yes" }, { id: 3, author: AGENTS[2], text: "ok" },
    { id: 4, role: "assistant", text: "noted" }] }, state: "working", rail, canSend: true }).items.map((i) => [i.kind, i.agentId || null, i.state || null]),
  erase: [t.eraseOf(ANSWER), t.eraseOf({ ...ANSWER, live_count: 40 }, 3), t.eraseOf(null)],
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
    assert out["withDraft"] == "" and out["CONVERSATION"] == "team" and out["SAY"] == {"conversation": "team"}, "the team channel (G-32)"
    assert out["authored"] == [["person", None, None], ["agent", AGENTS[1], "idle"], ["agent", AGENTS[2], "idle"], ["agent", out["PLANNING"], "working"]], \
        "a row is its author's, with the rail's state; a row with no author is the reception's"
    assert out["erase"] == [{"messages": len(MESSAGES), "memories": 0}, {"messages": 40, "memories": 3}, {"messages": 0, "memories": 0}], \
        "the erase dialog counts the channel's live messages"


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
  t.sendError({ name: "ApiError", status: 400, word: "usage", message: "Your message is too long: shorten it." }),
  t.sendError({ error: "internal", message: "", status: 500 }),
]));
""")
    assert out == ["not-sent", "too-long", "queue-full", "queue-full", {"said": "The operation failed."}, None, None,
                   {"said": "Your message is too long: shorten it."}, "refused"], "the service answered: its sentence, never \"unreachable\""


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
    assert out["opened"]["conversation"] == [[PID, {"conversation": "team"}]], "the team channel, read once (the panel's read and the route's are one)"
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
def test_a_text_over_the_limit_keeps_the_text_and_says_the_services_own_sentence(tmp_path):
    sentence = "Your message is too long: it has 9,120 characters and the limit is 8,000. Nothing was done."
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", job_state="failed", job_error={"error": "usage", "message": sentence, "status": 400}) + r"""
import { TEAM_WORDS } from "@JS@/blocks/team.js";
app.start();
await settle();
const field = one(".wb-blk-tcomp-text");
field.value = "hello team";
one(".wb-blk-tcomp-send").click();
await settle();
console.log(JSON.stringify({ field: field.value, note: text(".wb-blk-team-foot .wb-blk-note"), kept: TEAM_WORDS.kept, say: named("say").length }));
""")
    assert out["say"] == 1 and out["field"] == "hello team", "the text is put back in the field"
    assert out["note"] == f"{sentence} {out['kept']}", "the service's own sentence, then where the text is"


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


ERASE = r"""
api.teamErase = async (project, options) => {
  calls.push(["teamErase", project, options]);
  if (ERASE_FAILS) throw new ApiError(...ERASE_FAILS);
  return { erased_messages: [], count_messages: 0, erased_memories: [], count_memories: 0, derived_memories: [], checkpoint: "done", not_reached: [] };
};
app.start();
await settle();
const body = one(".wb-blk-psheet-body");
const eraser = () => Array.from(body.querySelectorAll(".wb-scr-07-phead button")).pop();
const dialog = () => Array.from(root.querySelectorAll("dialog")).filter((d) => d.open)[0] || null;
const press = (word) => Array.from(dialog().querySelectorAll("button")).filter((b) => b.textContent === word)[0].click();
"""


@needs_node
def test_the_erase_control_opens_the_dialog_and_erase_sends_the_team_erase_once(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", matches=True) + "const ERASE_FAILS = null;\n" + ERASE + r"""
eraser().click();
await settle();
const lead = dialog() ? dialog().textContent : "";
press("Cancel");
await settle();
const cancelled = { open: Boolean(dialog()), erased: named("teamErase").length };
eraser().click();
await settle();
press("Erase");
await settle();
console.log(JSON.stringify({ lead, cancelled, erased: named("teamErase"), open: Boolean(dialog()), overlay: app.state().overlay }));
""")
    assert f"{len(MESSAGES)} messages" in out["lead"] or f"{len(MESSAGES)} message " in out["lead"], "the dialog counts the channel's messages"
    assert out["cancelled"] == {"open": False, "erased": 0}, "Cancel sends nothing"
    assert out["erased"] == [["teamErase", PID, {"withMemories": False}]] and out["open"] is False and out["overlay"] == "team"


@needs_node
def test_a_refused_team_erase_keeps_the_dialog_open_with_the_services_sentence(tmp_path):
    refused = [409, "refused", "A run of the team is under way: nothing was erased."]
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team", matches=True) + f"const ERASE_FAILS = {json.dumps(refused)};\n" + ERASE + r"""
eraser().click();
await settle();
press("Erase");
await settle();
console.log(JSON.stringify({ open: Boolean(dialog()), text: dialog() ? dialog().textContent : "", erased: named("teamErase").length }));
""")
    assert out["open"] and refused[2] in out["text"] and out["erased"] == 1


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
