"""What a person typed on the page and did not send or save comes back at its place, while the page is open (KEEP-TYPED, issue 1494): the real shell
and the real mounts over two projects that have agents of the same names, and the store of the unsent text by itself.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_keep_typed.py
"""
from __future__ import annotations

import json
import re

from test_interface_app_card import OTHER, PID, node
from test_interface_app_projects_apart import AGENT, apart
from test_interface_blocks import INTERFACE, needs_node, run_node

JS = INTERFACE / "js"
CHAT = f"#/p/{PID}/agent/planning"

# the token asked again, and the settled layout changes; `dview` opens a drawer's tab, `again` closes the panel and opens the route once more
HELP = r"""
const gone = async () => { await go(routes.buildingHash(A)); };
const token2 = async () => { auth(); await settle(); app.stop(); app.start(); await settle(); };
const width = async (narrow) => { media.matches = narrow; media.fns.forEach((fn) => fn()); await settle(); };
const chat = async (p = A, a = PLANNING) => { await go(agentRoute(p, a)); await tab("Chat"); };
const value = (node) => (node ? node.value || "" : null);
const answer = async (v = { job: "j1", state: "done" }) => { pending.shift().resolve(v); await settle(); };
const fail = async (status = 409, words = "REFUSAL OF THE FIRST") => { pending.shift().reject(new ApiError(status, "refused", words)); await settle(); };
const notSent = () => all(".wb-blk-agd-msg.is-person").filter((n) => n.textContent.includes("not sent")).map((n) => one(".wb-blk-agd-msg-text", n).textContent);
"""


def drive(tmp_path, start: str, body: str, extra: str = "") -> dict:
    return node(tmp_path, apart(start, HELP + extra) + body)


# --- the store by itself ---------------------------------------------------------------------------------------------------------------------------


STORE = r"""
import "@FAKE@";
const writes = [];
for (const name of ["sessionStorage", "localStorage"]) {
  Object.defineProperty(globalThis, name, { configurable: true, value: { setItem: (k, v) => writes.push([name, k, v]), getItem: () => null, removeItem: () => {} } });
}
const { createUnsent, PLACES } = await import("@JS@/app/unsent.js");
let changes = 0;
const u = createUnsent({ changed: () => { changes += 1; } });
const out = { places: PLACES, frozen: Object.isFrozen(PLACES) };
const threw = (fn) => { try { fn(); return false; } catch (e) { return true; } };
out.refusedKeys = [threw(() => u.key("p", "token")), threw(() => u.key("p", "pairing")), threw(() => u.key("", "chat", "a")), threw(() => u.key(null, "chat"))];
const k = u.key("p", "chat", "ada"), other = u.key("q", "chat", "ada");
out.apart = k !== other && u.key("p", "chat", "ada") === k;
u.put(k, { text: "half" });
out.put = [u.get(k), u.get(other), changes];
u.put(k, { text: "" });
out.cleared = u.get(k);     // an emptied saved text is something typed
u.put(k, { text: null });
out.emptied = u.get(k);
u.put(k, { text: "kept", lines: [] });
u.put(k, { lines: [{ text: "l" }] });
out.merged = u.get(k);
u.drop(k);
out.dropped = u.get(k);
// one trip ends once, and `taken` clears only the text that was sent
u.put(k, { text: "sent" });
let trip = u.begin(k);
trip.taken();
trip.refused("twice", {});
out.taken = u.get(k);
u.put(k, { text: "sent" });
trip = u.begin(k);
u.put(k, { text: "sent, and more" });
trip.taken();
out.typedSince = u.get(k).text;
u.drop(k);
// a refusal nobody shows is late, oldest first; one that is shown is redrawn and is not
let drawn = 0;
u.put(k, { text: "one" });
u.put(other, { text: "two" });
const first = u.begin(k), second = u.begin(other);
changes = 0;
first.refused("no one", {});
second.refused("no two", {});
out.late = [u.late().project, u.late().place, u.late().id, u.get(k).refused, changes];
u.seen(k);
out.next = [u.late().project, u.get(k).refused];
u.show("panel", [other], () => { drawn += 1; });
out.shown = [u.late(), u.get(other).refused];
const third = u.begin(other);
third.refused("again", {});
out.redrawn = [drawn, u.late()];
u.show("panel", [], null);
u.begin(other).unknown({ posting: false });
out.unknown = u.late();
// after `forget`, what was begun before does nothing
u.put(k, { text: "secret" });
const before = [u.begin(k), u.begin(k), u.begin(other)];
u.forget();
changes = 0;
before[0].refused("late", { text: "secret" });
before[1].taken({ lines: [{ text: "secret" }] });
before[2].unknown({ text: "secret" });
out.forgot = [u.get(k), u.get(other), u.late(), changes];
out.writes = writes;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_store_keeps_by_project_place_and_id_in_memory_only(tmp_path):
    o = run_node(tmp_path, STORE)
    assert o["places"] == ["chat", "profile", "memory", "instructions", "description", "routine", "reminder"] and o["frozen"]
    assert o["refusedKeys"] == [True, True, True, True], "no token, no pairing code, and no key without a project"
    assert o["apart"] and o["put"] == [{"text": "half"}, None, 0], "typing tells nobody"
    assert o["cleared"] == {"text": ""} and o["emptied"] is None and o["merged"] == {"text": "kept", "lines": [{"text": "l"}]} and o["dropped"] is None
    assert o["taken"] is None and o["typedSince"] == "sent, and more"
    assert o["late"] == ["p", "chat", "ada", "no one", 2], o["late"]
    assert o["next"] == ["q", "no one"], "seen is no longer late; the words stay"
    assert o["shown"] == [None, "no two"] and o["redrawn"] == [1, None] and o["unknown"] is None
    assert o["forgot"] == [None, None, None, 0]
    assert o["writes"] == [], "nothing goes to the browser's storage"


def test_the_gate_and_the_pairing_never_name_the_store():
    for name in ("app/mount/entry.js", "app/mount/pair.js", "blocks/pairing.js", "screens/entry_gate.js"):
        assert "unsent" not in (JS / name).read_text(encoding="utf-8"), name


# --- the chat --------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_message_typed_and_the_drawer_closed_comes_back(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "Half a line");
await gone();
const shut = Boolean(one(".wb-blk-agd"));
await chat();
console.log(JSON.stringify({ shut, back: value(composer()), send: one(".wb-blk-agd-composer button").disabled === true }));
""")
    assert out == {"shut": False, "back": "Half a line", "send": False}, out


@needs_node
def test_a_message_of_one_project_and_agent_comes_back_there_and_nowhere_else(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "For the first");
await chat(B);
const other = value(composer());
await sendLine();
type(composer(), "For the second");
await chat(A, AGENT);
const agent = value(composer());
type(composer(), "For the first's other agent");
await chat(A);
const first = value(composer());
await chat(B);
const second = value(composer());
await chat(A, AGENT);
console.log(JSON.stringify({ other, agent, first, second, third: value(composer()), said: sent("say") }));
""")
    assert out == {"other": "", "agent": "", "first": "For the first", "second": "For the second", "third": "For the first's other agent", "said": []}, out


@needs_node
def test_a_message_comes_back_after_the_token_is_asked_again(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "Half a line");
auth(); await settle();
const gate = { drawer: Boolean(one(".wb-blk-agd")), text: root.textContent.includes("Half a line") };
app.stop(); app.start(); await settle();
await tab("Chat");
console.log(JSON.stringify({ gate, back: value(composer()) }));
""")
    assert out == {"gate": {"drawer": False, "text": False}, "back": "Half a line"}, out


@needs_node
def test_a_message_outlives_the_phone_width_and_a_card_opened_and_left(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "Half a line");
await width(true); await tab("Chat");
const phone = value(composer());
await width(false); await tab("Chat");
const desk = value(composer());
await go(routes.cardHash(A, 1));
await go(agentRoute(A, PLANNING)); await tab("Chat");
console.log(JSON.stringify({ phone, desk, back: value(composer()) }));
""")
    assert out == {"phone": "Half a line", "desk": "Half a line", "back": "Half a line"}, out


@needs_node
def test_a_message_emptied_is_not_kept_and_typing_does_not_draw_the_chat_again(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
const field = composer();
type(field, "Half");
type(field, "");
await gone();
await chat();
const emptied = value(composer());
const kept = composer();
type(kept, "He");
app.drawNow(); await settle();
type(kept, "Hello");
app.drawNow(); await settle();
console.log(JSON.stringify({ emptied, same: composer() === kept, text: value(composer()) }));
""")
    assert out == {"emptied": "", "same": True, "text": "Hello"}, out


@needs_node
def test_a_line_taken_is_gone_and_words_typed_while_it_was_on_its_way_stay(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
const during = value(composer());
await answer();
const after = value(composer());
await gone(); await chat();
const back = value(composer());
type(composer(), "Second line");
await sendLine();
type(composer(), "Words typed meanwhile");
await answer();
const stayed = value(composer());
await gone(); await chat();
console.log(JSON.stringify({ during, after, back, stayed, again: value(composer()), said: sent("say").map((c) => c[2]) }));
""")
    assert out == {"during": "The line", "after": "", "back": "", "stayed": "Words typed meanwhile", "again": "Words typed meanwhile",
                   "said": ["The line", "Second line"]}, out


@needs_node
def test_a_line_is_not_sent_twice_while_the_first_is_on_its_way(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
await sendLine();
await gone(); await chat();
await sendLine();
console.log(JSON.stringify({ said: sent("say").length }));
""")
    assert out == {"said": 1}, out


@needs_node
def test_send_pressed_while_another_write_is_out_changes_nothing(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Profile");
type(profile(), "A new profile");
button("Save", ".wb-blk-agd").click(); await settle();
await tab("Chat");
type(composer(), "The line");
await sendLine();
console.log(JSON.stringify({ said: sent("say").length, draft: value(composer()), text: chatText().includes("Nothing was asked here yet") }));
""", extra="api.profileSet = (...args) => { calls.push(['profileSet', ...args]); return new Promise(() => {}); };")
    assert out == {"said": 0, "draft": "The line", "text": True}, out


@needs_node
def test_a_refused_line_and_its_reason_come_back_with_their_drawer(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
await fail();
const here = { lines: notSent(), why: chatText().includes("REFUSAL OF THE FIRST"), field: value(composer()) };
await chat(B);
const other = { lines: notSent(), why: chatText().includes("REFUSAL OF THE FIRST") };
await gone(); await token2(); await chat();
console.log(JSON.stringify({ here, other, back: { lines: notSent(), why: chatText().includes("REFUSAL OF THE FIRST") } }));
""")
    assert out["here"] == {"lines": ["The line"], "why": True, "field": ""}, out
    assert out["other"] == {"lines": [], "why": False} and out["back"] == {"lines": ["The line"], "why": True}, out


@needs_node
def test_a_refused_line_sent_again_and_taken_is_not_drawn_as_refused(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
await fail();
type(composer(), "Another line");
await sendLine();
await fail(409, "SECOND REFUSAL");
type(composer(), "The line");
await sendLine();
await answer();
console.log(JSON.stringify({ lines: notSent() }));
""")
    assert out == {"lines": ["Another line"]}, out


@needs_node
def test_discard_takes_a_line_not_sent_away_and_the_reason_with_the_last_one(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "One"); await sendLine(); await fail();
type(composer(), "Two"); await sendLine(); await fail(409, "SECOND REFUSAL");
const links = () => all(".wb-blk-agd-msg button").filter((b) => b.textContent === "Discard");
const names = links().map((b) => b.attrs["aria-label"]);
links()[0].click(); await settle();
const one_left = { lines: notSent(), why: chatText().includes("SECOND REFUSAL") };
links()[0].click(); await settle();
const none = { lines: notSent(), why: chatText().includes("REFUSAL") };
await gone(); await chat();
console.log(JSON.stringify({ names, one_left, none, back: notSent() }));
""")
    assert out["names"] == ["Discard this message", "Discard this message"], out
    assert out["one_left"] == {"lines": ["Two"], "why": True} and out["none"] == {"lines": [], "why": False} and out["back"] == [], out


@needs_node
def test_a_line_of_one_agent_refused_while_another_is_open_stays_in_the_first_ones_chat(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "For Reception");
await sendLine();
await chat(A, AGENT);
await fail();
const second = { lines: notSent(), why: chatText().includes("REFUSAL OF THE FIRST") };
await chat();
console.log(JSON.stringify({ second, first: { lines: notSent(), why: chatText().includes("REFUSAL OF THE FIRST") } }));
""")
    assert out == {"second": {"lines": [], "why": False}, "first": {"lines": ["For Reception"], "why": True}}, out


@needs_node
def test_a_refused_token_is_no_refused_line(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
auth();
await fail(401, "no token");
app.stop(); app.start(); await settle();
await tab("Chat");
console.log(JSON.stringify({ lines: notSent(), field: value(composer()), why: chatText().includes("no token") }));
await sendLine();
""")
    assert out == {"lines": [], "field": "The line", "why": False}, out


@needs_node
def test_forgetting_the_token_drops_the_message_and_a_refusal_that_arrives_after(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat");
type(composer(), "The line");
await sendLine();
type(composer(), "More words");
all("button").find((b) => b.textContent === "Forget the token").click(); await settle();
await fail();
app.stop(); app.start(); await settle();
await tab("Chat");
console.log(JSON.stringify({ lines: notSent(), field: value(composer()), why: chatText().includes("REFUSAL") }));
""")
    assert out == {"lines": [], "field": "", "why": False}, out


# --- the profile and a memory ----------------------------------------------------------------------------------------------------------------------


# a service that keeps each project's profile and memory, ends a saved text with one new line, gives it a new hash and refuses an older one
SAVED = r"""
const FILE = { [A]: { text: "Profile of the first", sha256: "a".repeat(64) }, [B]: { text: "Profile of the second", sha256: "b".repeat(64) } };
const MEM = { [A]: [{ id: 1, sha256: "1".repeat(64), text: "Memory of the first" }], [B]: [{ id: 1, sha256: "2".repeat(64), text: "Memory of the second" }] };
let writes_done = 0;
const next = () => String(++writes_done + 4).repeat(64).slice(0, 64);
const cleaned = (t) => (t.trim() ? t.replace(/\n+$/, "") + "\n" : "");
api.profile = async (p, agent) => ({ agent, path: "p.md", present: true, characters: 10, cap: 2000, problem: null, proposal: null, ...FILE[p] });
api.profileSet = async (p, agent, text, base) => {
  calls.push(["profileSet", p, agent, text, base]);
  if (base !== FILE[p].sha256) { writeHook({ method: "POST" }); throw new ApiError(409, "refused", "The file changed since you read it."); }
  FILE[p] = { text: cleaned(text), sha256: next() };
  writeHook({ method: "POST" });
  return { ok: true };
};
api.memories = async (p) => ({ items: clone(MEM[p]) });
api.memoryEdit = async (p, agent, id, text, sha) => {
  calls.push(["memoryEdit", p, id, text, sha]);
  const item = MEM[p].find((m) => m.id === id);
  if (sha !== item.sha256) { writeHook({ method: "POST" }); throw new ApiError(409, "refused", "The memory changed since you read it."); }
  Object.assign(item, { text, sha256: next() });
  writeHook({ method: "POST" });
  return { ok: true };
};
const again = async () => { app.state(); writeHook({ method: "POST" }); await settle(); };     // the page reads once more
const prof = async (p = A, a = PLANNING) => { await go(agentRoute(p, a)); await tab("Profile"); };
const body = () => one(".wb-blk-agd-body");
const said = (words) => chatText().includes(words);
const press = async (w) => { button(w, ".wb-blk-agd").click(); await settle(); };
const saveMemory = async () => { all(".wb-blk-agd button").filter((b) => b.textContent === "Save").pop().click(); await settle(); };
const has = (w) => Boolean(button(w, ".wb-blk-agd"));
const memoryField = () => all(".wb-blk-agd textarea").filter((t) => t.attrs["aria-label"] === "Memory text")[0];
const edit = async () => { all(".wb-blk-agd button").filter((b) => b.attrs["aria-label"] === "Edit memory")[0].click(); await settle(); };
const newer = () => all(".wb-blk-agd .wb-blk-block").filter((n) => String(n.attrs["aria-label"] || "").startsWith("The new version")).map((n) => n.textContent);
const CHANGED = "This text changed after you started writing. Yours is not saved.";
"""
PROFILE = f"#/p/{PID}/agent/planning"


@needs_node
def test_a_profile_typed_comes_back_after_a_close_a_project_change_the_token_and_the_width(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const rest = { mark: said("Not saved yet."), discard: has("Discard changes") };
type(profile(), "Typed for the first");
const typed = { mark: said("Not saved yet."), discard: has("Discard changes"), described: Boolean(profile().attrs["aria-describedby"]) };
await gone(); await prof();
const closed = value(profile());
await prof(B);
const other = { text: value(profile()), mark: said("Not saved yet.") };
await prof(A, AGENT);
const agent = value(profile());
await prof();
const back = value(profile());
await token2(); await tab("Profile");
const asked = value(profile());
await width(true); await tab("Profile");
const phone = value(profile());
await width(false); await tab("Profile");
await go(routes.cardHash(A, 1)); await prof();
const opened = value(profile());
await press("Save");
console.log(JSON.stringify({ rest, typed, closed, other, agent, back, token: asked, phone, card: opened, saved: sent("profileSet").map((c) => [c[1], c[3], c[4] === "a".repeat(64)]),
  after: { mark: said("Not saved yet."), text: value(profile()).trim() } }));
""", extra=SAVED)
    assert out["rest"] == {"mark": False, "discard": False} and out["typed"] == {"mark": True, "discard": True, "described": True}, out
    for name in ("closed", "back", "token", "phone", "card"):
        assert out[name] == "Typed for the first", (name, out)
    assert out["other"] == {"text": "Profile of the second", "mark": False} and out["agent"] == "Profile of the first", out
    assert out["saved"] == [[PID, "Typed for the first", True]] and out["after"] == {"mark": False, "text": "Typed for the first"}, out


@needs_node
def test_a_profile_saved_typed_back_or_discarded_keeps_nothing(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const moved = async (words) => { await gone(); FILE[A] = { text: words, sha256: "c".repeat(64) }; await prof(); await again(); return value(profile()); };
type(profile(), "Half"); type(profile(), "Profile of the first\n");
const back = await moved("Changed elsewhere");
type(profile(), "Half again");
await press("Discard changes");
const discarded = { text: value(profile()), mark: said("Not saved yet."), focus: document.activeElement === profile() };
const after = await moved("Changed once more");
type(profile(), "Saved by me"); await press("Save");
const saved = await moved("Changed a third time");
console.log(JSON.stringify({ back, discarded, after, saved }));
""", extra=SAVED)
    assert out == {"back": "Changed elsewhere", "discarded": {"text": "Changed elsewhere", "mark": False, "focus": True}, "after": "Changed once more",
                   "saved": "Changed a third time"}, out


@needs_node
def test_two_saves_in_a_row_the_second_with_the_new_hash(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "First save"); await press("Save"); await again();
type(profile(), "Second save"); await press("Save"); await again();
console.log(JSON.stringify({ file: FILE[A].text, bases: sent("profileSet").map((c) => c[4]), changed: said(CHANGED), refused: said("changed since you read it") }));
""", extra=SAVED)
    assert out["file"] == "Second save\n" and out["bases"] == ["a" * 64, "5" * 64] and not out["changed"] and not out["refused"], out


@needs_node
def test_a_profile_typed_on_while_it_was_saved_is_built_on_what_was_saved(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "The first words");
button("Save", ".wb-blk-agd").click();
type(profile(), "The first words and more");
await settle(); await again();
const state = { text: value(profile()), changed: said(CHANGED), mark: said("Not saved yet.") };
await press("Save"); await again();
console.log(JSON.stringify({ state, file: FILE[A].text }));
""", extra=SAVED)
    assert out == {"state": {"text": "The first words and more", "changed": False, "mark": True}, "file": "The first words and more\n"}, out


@needs_node
def test_a_profile_reopened_over_a_changed_text_shows_both_and_keeps_the_guard(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "My words");
await gone();
FILE[A] = { text: "Written elsewhere", sha256: "c".repeat(64) };
await prof(); await again();
const first = { field: value(profile()), note: said(CHANGED), newer: newer(), mine: has("Save mine instead") };
await press("Save"); await again();
const refusedSave = { base: sent("profileSet").pop()[4][0], field: value(profile()), why: said("changed since you read it"), note: said(CHANGED), file: FILE[A].text };
FILE[A] = { text: "Written elsewhere again", sha256: "d".repeat(64) };
await again();
const moved = newer();
await press("Save mine instead"); await again();
console.log(JSON.stringify({ first, refusedSave, moved, sent: sent("profileSet").pop().slice(3).map((v) => v.slice(0, 8)), file: FILE[A].text, note: said(CHANGED), why: said("changed since you read it") }));
""", extra=SAVED)
    assert out["first"] == {"field": "My words", "note": True, "newer": ["Written elsewhere"], "mine": True}, out
    assert out["refusedSave"] == {"base": "a", "field": "My words", "why": True, "note": True, "file": "Written elsewhere"}, "Save writes over nothing"
    assert out["moved"] == ["Written elsewhere again"] and out["sent"] == ["My words", "d" * 8], out
    assert out["file"] == "My words\n" and not out["note"] and not out["why"], out


@needs_node
def test_a_profile_refused_is_said_where_it_was_typed_and_a_refused_token_is_not(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "My words");
api.profileSet = async () => { auth(); throw new ApiError(401, "refused", "no token"); };
await press("Save");
app.stop(); app.start(); await settle(); await tab("Profile");
const asked = { field: value(profile()), why: said("no token") };
let end;
api.profileSet = () => new Promise((resolve, reject) => { end = reject; });
await press("Save");
await prof(B);
end(new ApiError(409, "refused", "REFUSAL OF THE FIRST")); await settle();
const other = said("REFUSAL OF THE FIRST");
await prof(A, AGENT);
const agent = said("REFUSAL OF THE FIRST");
await prof();
console.log(JSON.stringify({ token: asked, other, agent, back: { field: value(profile()), why: said("REFUSAL OF THE FIRST") } }));
""", extra=SAVED)
    assert out == {"token": {"field": "My words", "why": False}, "other": False, "agent": False, "back": {"field": "My words", "why": True}}, out


@needs_node
def test_forgetting_the_token_drops_the_profile_and_the_memory(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "My words");
await edit(); type(memoryField(), "My memory words");
all("button").find((b) => b.textContent === "Forget the token").click(); await settle();
app.stop(); app.start(); await settle(); await tab("Profile");
console.log(JSON.stringify({ profile: value(profile()), editor: Boolean(memoryField()) }));
""", extra=SAVED)
    assert out == {"profile": "Profile of the first", "editor": False}, out


@needs_node
def test_a_memory_in_edit_comes_back_to_its_project_and_agent_alone(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
await edit();
const rest = said("Not saved yet.");
type(memoryField(), "Typed memory");
const mark = { mark: said("Not saved yet."), discard: has("Discard changes") };
await gone(); await prof();
const closed = value(memoryField());
await prof(B);
const other = { editor: Boolean(memoryField()), text: said("Memory of the second") };
await prof(A);
const back = value(memoryField());
await token2(); await tab("Profile");
const asked = value(memoryField());
await press("Cancel");
await gone(); await prof();
console.log(JSON.stringify({ rest, mark, closed, other, back, token: asked, cancelled: Boolean(memoryField()), sent: sent("memoryEdit") }));
""", extra=SAVED)
    assert out == {"rest": False, "mark": {"mark": True, "discard": False}, "closed": "Typed memory", "other": {"editor": False, "text": True},
                   "back": "Typed memory", "token": "Typed memory", "cancelled": False, "sent": []}, out


@needs_node
def test_a_memory_saved_over_a_changed_item_sends_the_hash_it_was_typed_over(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
await edit(); type(memoryField(), "My memory words");
MEM[A][0] = { id: 1, sha256: "c".repeat(64), text: "Written elsewhere" };
await again();
const drawn = { note: said(CHANGED), newer: newer() };
await saveMemory(); await again();
const first = { base: sent("memoryEdit").pop()[4][0], field: value(memoryField()), why: said("The memory changed"), item: MEM[A][0].text };
await press("Save mine instead"); await again();
console.log(JSON.stringify({ drawn, first, base: sent("memoryEdit").pop()[4][0], item: MEM[A][0].text, editor: Boolean(memoryField()) }));
""", extra=SAVED)
    assert out == {"drawn": {"note": True, "newer": ["Written elsewhere"]},
                   "first": {"base": "1", "field": "My memory words", "why": True, "item": "Written elsewhere"},
                   "base": "c", "item": "My memory words", "editor": False}, out


@needs_node
def test_a_memory_erased_meanwhile_drops_what_was_typed_for_it(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
await edit(); type(memoryField(), "My memory words");
await gone();
const kept = MEM[A][0];
MEM[A] = [];
await prof(); await again();
const erased = Boolean(memoryField());
MEM[A] = [kept];
await again();
console.log(JSON.stringify({ erased, later: Boolean(memoryField()) }));
""", extra=SAVED)
    assert out == {"erased": False, "later": False}, out


# --- the instructions ------------------------------------------------------------------------------------------------------------------------------


KEPT_INSTRUCTIONS = SAVED + r"""
const RULES = { [A]: { text: "Instructions of the first", sha256: "a".repeat(64) }, [B]: { text: "Instructions of the second", sha256: "b".repeat(64) } };
api.instructions = async (p) => ({ path: "i.md", present: true, characters: 10, cap: 4000, problem: null, ...RULES[p] });
api.instructionsSet = async (p, text, base) => {
  calls.push(["instructionsSet", p, text, base]);
  if (base !== RULES[p].sha256) throw new ApiError(409, "refused", "The instructions changed since you read them.");
  RULES[p] = { text: cleaned(text), sha256: next() };
  writeHook({ method: "POST" });
  return { written: true };
};
const rules = async (p = A) => { await go(routes.objectHash(p, "instructions", "project")); };
const press_on = async (w) => { all("button").filter((b) => b.textContent === w).pop().click(); await settle(); };
const there = (w) => all("button").some((b) => b.textContent === w);
const words = (w) => root.textContent.includes(w);
const field = () => value(area());
"""
INSTRUCTIONS = f"#/p/{PID}/object/instructions/project"


@needs_node
def test_instructions_typed_come_back_after_a_close_a_project_change_the_token_and_the_width(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
const rest = { mark: words("Not saved yet."), discard: there("Discard changes") };
type(area(), "Typed for the first");
const typed = { mark: words("Not saved yet."), discard: there("Discard changes"), described: Boolean(area().attrs["aria-describedby"]) };
const same = area();
await again();
const kept = area() === same;
await gone(); await rules();
const closed = field();
await rules(B);
const other = { text: field(), mark: words("Not saved yet.") };
await rules();
const back = field();
await token2();
const asked = field();
await width(true);
const phone = field();
await width(false);
await press_on("Save");
console.log(JSON.stringify({ rest, typed, kept, closed, other, back, asked, phone, saved: sent("instructionsSet").map((c) => [c[1], c[2], c[3] === "a".repeat(64)]),
  after: { mark: words("Not saved yet."), text: field().trim() } }));
""", extra=KEPT_INSTRUCTIONS)
    assert out["rest"] == {"mark": False, "discard": False} and out["typed"] == {"mark": True, "discard": True, "described": True} and out["kept"], out
    for name in ("closed", "back", "asked", "phone"):
        assert out[name] == "Typed for the first", (name, out)
    assert out["other"] == {"text": "Instructions of the second", "mark": False}, out
    assert out["saved"] == [[PID, "Typed for the first", True]] and out["after"] == {"mark": False, "text": "Typed for the first"}, out


@needs_node
def test_instructions_saved_discarded_typed_back_or_forgotten_keep_nothing(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
const moved = async (w) => { await gone(); RULES[A] = { text: w, sha256: "c".repeat(64) }; await rules(); await again(); return field(); };
type(area(), "Half"); type(area(), "Instructions of the first\n");
const back = await moved("Changed elsewhere");
type(area(), "Half again");
await press_on("Discard changes");
const discarded = { text: field(), mark: words("Not saved yet.") };
await gone(); await rules();
type(area(), "Reopened and discarded"); await gone(); await rules();
await press_on("Discard changes");
const reopened = { text: field(), focus: document.activeElement === area() };
const after = await moved("Changed once more");
type(area(), "Saved by me"); await press_on("Save"); await again();
const saved = await moved("Changed a third time");
type(area(), "Secret words");
all("button").find((b) => b.textContent === "Forget the token").click(); await settle();
app.stop(); app.start(); await settle();
console.log(JSON.stringify({ back, discarded, reopened, after, saved, forgot: field() }));
""", extra=KEPT_INSTRUCTIONS)
    assert out == {"back": "Changed elsewhere", "discarded": {"text": "Changed elsewhere", "mark": False},
                   "reopened": {"text": "Changed elsewhere", "focus": True}, "after": "Changed once more", "saved": "Changed a third time",
                   "forgot": "Changed a third time"}, out


@needs_node
def test_instructions_reopened_over_a_changed_text_show_both_and_keep_the_guard(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
type(area(), "My words");
await gone();
RULES[A] = { text: "Written elsewhere", sha256: "c".repeat(64) };
await rules(); await again();
const first = { field: field(), note: words(CHANGED), newer: newer_all(), mine: there("Save mine instead") };
await press_on("Save"); await again();
const refusedSave = { base: sent("instructionsSet").pop()[3][0], field: field(), why: words("changed since you read them"), note: words(CHANGED), file: RULES[A].text };
RULES[A] = { text: "Written elsewhere again", sha256: "d".repeat(64) };
await again();
const moved = newer_all();
await press_on("Save mine instead"); await again();
console.log(JSON.stringify({ first, refusedSave, moved, sent: sent("instructionsSet").pop().slice(2).map((v) => v.slice(0, 8)), file: RULES[A].text, note: words(CHANGED), why: words("changed since you read them") }));
""", extra=KEPT_INSTRUCTIONS + r"""
const newer_all = () => all(".wb-blk-block").filter((n) => String(n.attrs["aria-label"] || "").startsWith("The new version")).map((n) => n.textContent);
""")
    assert out["first"] == {"field": "My words", "note": True, "newer": ["Written elsewhere"], "mine": True}, out
    assert out["refusedSave"] == {"base": "a", "field": "My words", "why": True, "note": True, "file": "Written elsewhere"}, out
    assert out["moved"] == ["Written elsewhere again"] and out["sent"] == ["My words", "d" * 8], out
    assert out["file"] == "My words\n" and not out["note"] and not out["why"], out


@needs_node
def test_instructions_typed_on_while_saved_stay_and_are_built_on_what_was_saved(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
type(area(), "The first words");
all("button").filter((b) => b.textContent === "Save").pop().click();
type(area(), "The first words and more");
await settle(); await again();
const state = { text: field(), changed: words(CHANGED), mark: words("Not saved yet.") };
await gone(); await rules();
const back = field();
await press_on("Save"); await again();
console.log(JSON.stringify({ state, back, file: RULES[A].text }));
""", extra=KEPT_INSTRUCTIONS)
    assert out == {"state": {"text": "The first words and more", "changed": False, "mark": True}, "back": "The first words and more",
                   "file": "The first words and more\n"}, out


@needs_node
def test_instructions_refused_after_a_close_are_said_there_and_a_refused_token_is_not(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
type(area(), "My words");
api.instructionsSet = async () => { auth(); throw new ApiError(401, "refused", "no token"); };
await press_on("Save");
app.stop(); app.start(); await settle();
const asked = { field: field(), why: words("no token") };
let end;
api.instructionsSet = () => new Promise((resolve, reject) => { end = reject; });
await press_on("Save");
await gone(); await rules(B);
end(new ApiError(409, "refused", "REFUSAL OF THE FIRST")); await settle();
const other = words("REFUSAL OF THE FIRST");
await rules();
console.log(JSON.stringify({ asked, other, back: { field: field(), why: words("REFUSAL OF THE FIRST") } }));
""", extra=KEPT_INSTRUCTIONS)
    assert out == {"asked": {"field": "My words", "why": False}, "other": False, "back": {"field": "My words", "why": True}}, out


# --- a refusal that arrived where nobody was looking -----------------------------------------------------------------------------------------------

LATE = SAVED + r"""
const notice = () => { const n = one(".wb-blk-toast-term"); return n && /did not go through|was not saved/.test(n.textContent) ? n : null; };
const notices = () => all(".wb-blk-toast-term").filter((n) => /did not go through|was not saved/.test(n.textContent));
const noticed = () => notices().map((n) => ({ title: one(".wb-blk-toast-title", n)?.textContent, role: n.attrs.role, words: n.textContent }));
const act = async (w) => { all("button", notice()).filter((b) => b.textContent === w).pop().click(); await settle(); await settle(); };
const tabbed = () => all('.wb-blk-agd [role="tab"]').filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent)[0];
"""


@needs_node
def test_a_refusal_nobody_saw_is_said_once_naming_its_project_and_leads_there(tmp_path):
    out = drive(tmp_path, CHAT, r"""
const send = async (words) => { await chat(); type(area(), words); sendLine(); await settle(); };
await send("Ship it");
await gone(); await go(routes.buildingHash(B));
const before = noticed();
await fail(409, "REFUSAL ONE");
const seen = noticed();
const node_ = notice();
await again();
const same = notice() === node_;
await act("Open");
const opened = { hash: win.location.hash, tab: tabbed(), lines: notSent(), why: chatText().includes("REFUSAL ONE"), notices: noticed().length };
await gone(); await go(routes.buildingHash(B));
const afterwards = noticed().length;
await send("Ship two");
await gone(); await go(routes.buildingHash(B));
await fail(409, "REFUSAL TWO");
await act("Dismiss");
const dismissed = { notices: noticed().length, hash: win.location.hash };
await again();
const stays = noticed().length;
await chat();
console.log(JSON.stringify({ before: before.length, seen, same, opened, later: afterwards, dismissed, stays, kept: { lines: notSent().length, why: chatText().includes("REFUSAL TWO") } }));
""", extra=LATE)
    assert out["before"] == 0 and len(out["seen"]) == 1 and out["same"], out
    seen = out["seen"][0]
    assert seen["title"] == "Your message did not go through" and seen["role"] == "alert", out
    assert "It was for Reception, in " in seen["words"] and "Open it to read why." in seen["words"] and "REFUSAL ONE" not in seen["words"], out
    assert out["opened"]["tab"] == "Chat" and out["opened"]["why"] and out["opened"]["notices"] == 0 and len(out["opened"]["lines"]) == 1, out
    assert f"/p/{PID}/" in out["opened"]["hash"], out
    assert out["later"] == 0 and out["dismissed"]["notices"] == 0 and out["stays"] == 0, out
    assert out["kept"]["why"] and out["kept"]["lines"] == 2, out


@needs_node
def test_two_late_refusals_are_said_one_after_the_other_and_reaching_the_place_takes_the_notice(tmp_path):
    out = drive(tmp_path, CHAT, r"""
const send = async (words) => { await chat(); type(area(), words); sendLine(); await settle(); };
await send("Ship it"); await gone();
await go(agentRoute(A, AGENT)); await tab("Profile");
type(profile(), "My words"); await press("Save");
await gone(); await go(routes.buildingHash(B));
await fail(409, "REFUSAL OF THE CHAT");
const one_ = noticed();
await go(agentRoute(A, AGENT)); await tab("Profile");
end(new ApiError(409, "refused", "REFUSAL OF THE PROFILE")); await settle();
const seenThere = { notices: noticed().length, why: said("REFUSAL OF THE PROFILE") };
await gone(); await go(routes.buildingHash(B));
const still = noticed();
await chat();
console.log(JSON.stringify({ one: one_.length, title: one_[0]?.title, seenThere, still: still.length, after: noticed().length }));
""", extra=LATE + r"""
let end;
api.profileSet = () => new Promise((resolve, reject) => { end = reject; });
""")
    assert out["one"] == 1 and out["title"] == "Your message did not go through", out
    assert out["seenThere"] == {"notices": 1, "why": True}, "the profile's was seen at its place, the chat's still waits"
    assert out["still"] == 1 and out["after"] == 0, out


@needs_node
def test_a_refusal_seen_where_it_happened_raises_no_notice_and_neither_does_a_refused_token(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await chat(); type(area(), "Ship it"); sendLine(); await settle();
await fail(409, "SEEN HERE");
const here = noticed().length;
await gone(); await go(routes.buildingHash(B));
const left = noticed().length;
await chat(); type(area(), "Ship two"); sendLine(); await settle();
await gone();
pending.shift().reject(new ApiError(401, "refused", "no token")); await settle();
console.log(JSON.stringify({ here, left, token: noticed().length }));
""", extra=LATE)
    assert out == {"here": 0, "left": 0, "token": 0}, out


@needs_node
def test_a_failed_job_and_late_refusals_of_saved_texts_name_their_text_and_open_it(tmp_path):
    out = drive(tmp_path, f"#/p/{PID}/agent/{AGENT}", r"""
let endProfile, endRules;
api.profileSet = () => new Promise((resolve, reject) => { endProfile = reject; });
api.instructionsSet = () => new Promise((resolve, reject) => { endRules = reject; });
await tab("Profile"); type(profile(), "My profile words"); await press("Save");
await gone(); await rules(); type(area(), "My rules"); await press_on("Save");
await go(routes.buildingHash(B));
endProfile(new ApiError(409, "refused", "REFUSAL OF THE PROFILE")); await settle();
endRules(new ApiError(409, "refused", "REFUSAL OF THE RULES")); await settle();
const first = noticed();
await act("Open");
const profileThere = { focused: one(".wb-blk-agd").contains(document.activeElement), tab: tabbed(), why: said("REFUSAL OF THE PROFILE"), field: value(profile()), next: noticed() };
await act("Open");
console.log(JSON.stringify({ first, profileThere, rules: { field: field(), why: words("REFUSAL OF THE RULES"), notices: noticed().length, hash: win.location.hash } }));
""", extra=LATE + r"""
const RULES = { [A]: { text: "Instructions of the first", sha256: "a".repeat(64) }, [B]: { text: "Instructions of the second", sha256: "b".repeat(64) } };
api.instructions = async (p) => ({ path: "i.md", present: true, characters: 10, cap: 4000, problem: null, ...RULES[p] });
const rules = async (p = A) => { await go(routes.objectHash(p, "instructions", "project")); };
const press_on = async (w) => { all("button").filter((b) => b.textContent === w).pop().click(); await settle(); };
const words = (w) => root.textContent.includes(w);
const field = () => value(area());
""")
    assert len(out["first"]) == 1 and out["first"][0]["title"] == "Your text was not saved", out
    assert f"It is the profile of " in out["first"][0]["words"] and ", in " in out["first"][0]["words"], out
    there = out["profileThere"]
    assert there["focused"], "the panel takes the focus the notice's button held"
    assert there["tab"] == "Profile" and there["why"] and there["field"] == "My profile words", out
    assert len(there["next"]) == 1 and "It is the instructions, in " in there["next"][0]["words"], out
    assert out["rules"]["why"] and out["rules"]["field"] == "My rules" and out["rules"]["notices"] == 0 and "/object/instructions/" in out["rules"]["hash"], out


# --- a source's description and New routine --------------------------------------------------------------------------------------------------------


OTHERS = SAVED + r"""
const DESC = { [A]: "Description of the first", [B]: "Description of the second" };
api.sources = async (p) => ({ sources: [{ id: "prices", type: "file", status: "ok", description: DESC[p], origin: "p.md", version: 1, versions: 1 }], caps: {} });
api.sourceVersions = async () => ({ versions: [] });
api.whatLeaves = async () => ({ sources: {} });
api.sourceDescribe = async (p, id, text) => { calls.push(["sourceDescribe", p, id, text]); DESC[p] = text.trim() || null; writeHook({ method: "POST" }); return {}; };
api.routines = async () => ({ routines: [] });
api.flows = async () => ({ flows: [{ flow: "weekly-report", title: "Weekly report" }, { flow: "survey", title: "Survey" }] });
api.routineCreate = async (p, fields) => { calls.push(["routineCreate", p, fields]); writeHook({ method: "POST" }); return {}; };
const source = async (p = A) => { await go(routes.objectHash(p, "source", "prices")); };
const routines_ = async (p = A) => { await go(routes.objectHash(p, "routines", "project")); };
const press_on = async (w) => { all("button").filter((b) => b.textContent === w).pop().click(); await settle(); };
const there = (w) => all("button").some((b) => b.textContent === w);
const words = (w) => root.textContent.includes(w);
const desc = () => all("textarea").find((n) => n.attrs.id && n.attrs.id.endsWith("-desc"));
const pencil = async () => { all("button").find((b) => b.attrs["aria-label"] === "Edit description").click(); await settle(); };
const opened = () => Boolean(desc()) && !one(".wb-blk-pl-edit").hidden;
const inputs = () => all(".wb-blk-pl-panel input, .wb-blk-pl-panel select").length ? all(".wb-blk-pl-panel input, .wb-blk-pl-panel select") : all("input, select");
const named = (end) => all("input").concat(all("select")).find((n) => String(n.attrs.id || "").endsWith(`-${end}`));
const NINE = ["name", "flow", "every", "at", "weekday", "minutes", "model", "providers", "params"];
const nine = () => NINE.map((n) => named(n).value);
const fill = (values) => NINE.forEach((n, i) => { if (values[i] === null) return; const el = named(n); el.value = values[i];
  (el.listeners.input || []).forEach((f) => f({ target: el })); (el.listeners.change || []).forEach((f) => f({ target: el })); });
const FIRST = ["", "weekly-report", "day", "08:00", "1", "60", "", "", ""];
const MINE = ["mine", "survey", "week", "09:30", "2", "30", "example-model", "one,two", "a=1,b=2"];
"""
SOURCE = f"#/p/{PID}/object/source/prices"
ROUTINES_ROUTE = f"#/p/{PID}/object/routines/project"
CREATE_WORDS = "Create the routine (a draft)"


@needs_node
def test_a_description_typed_comes_back_after_a_close_a_project_change_and_the_token(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
await pencil();
type(desc(), "Typed for the first");
const mark = words("Not saved yet.");
await again();
await gone(); await source();
const closed = { text: value(desc()), open: opened() };
await source(B);
const other = { text: value(desc()), open: opened(), mark: words("Not saved yet.") };
await source();
const back = value(desc());
await token2();
const asked = value(desc());
all("button", one(".wb-blk-pl-edit")).find((b) => b.textContent === "Cancel").click(); await settle();
await gone(); await source();
const cancelled = { text: value(desc()), open: opened() };
await pencil(); type(desc(), "Saved by me"); await press_on("Save"); await again();
console.log(JSON.stringify({ mark, closed, other, back, asked, cancelled, sent: sent("sourceDescribe"), saved: { open: opened(), line: words("Description saved.") } }));
""", extra=OTHERS)
    assert out["mark"] and out["closed"] == {"text": "Typed for the first", "open": True}, out
    assert out["other"] == {"text": "Description of the second", "open": False, "mark": False}, out
    assert out["back"] == "Typed for the first" and out["asked"] == "Typed for the first", out
    assert out["cancelled"] == {"text": "Description of the first", "open": False}, out
    assert out["sent"] == [["sourceDescribe", PID, "prices", "Saved by me"]] and out["saved"] == {"open": False, "line": True}, out


@needs_node
def test_a_description_changed_meanwhile_is_not_written_over_without_being_asked(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
await pencil(); type(desc(), "My words");
await gone();
DESC[A] = "Written elsewhere";
await source(); await again();
const first = { text: value(desc()), newer: words("Written elsewhere"), mine: there("Save mine instead") };
await press_on("Save"); await again();
const held = { sent: sent("sourceDescribe").length, line: words("The description changed after you started writing. Read the new version below."), text: value(desc()) };
await press_on("Save mine instead"); await again();
console.log(JSON.stringify({ first, refused: held, sent: sent("sourceDescribe").map((c) => c[3]), line: words("The description changed after") }));
""", extra=OTHERS)
    assert out["first"] == {"text": "My words", "newer": True, "mine": True}, out
    assert out["refused"] == {"sent": 0, "line": True, "text": "My words"}, out
    assert out["sent"] == ["My words"] and not out["line"], out


@needs_node
def test_new_routine_comes_back_after_a_close_a_project_change_and_the_token(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
const first = nine();
fill(MINE);
await gone(); await routines_();
const closed = nine();
await routines_(B);
const other = nine();
await routines_();
const back = nine();
await token2();
const asked = nine();
await press_on(CREATE);
await again();
const created = { fields: nine(), said: words("Created as a draft"), sent: sent("routineCreate").map((c) => [c[1], c[2].name]) };
await gone(); await routines_();
console.log(JSON.stringify({ first, closed, other, back, asked, created, after: nine() }));
""", extra=OTHERS + f'const CREATE = "{CREATE_WORDS}";\n')
    assert out["first"] == ["", "weekly-report", "day", "08:00", "1", "60", "", "", ""], out
    mine = ["mine", "survey", "week", "09:30", "2", "30", "example-model", "one,two", "a=1,b=2"]
    for name in ("closed", "back", "asked"):
        assert out[name] == mine, (name, out)
    assert out["other"] == out["first"], out
    assert out["created"] == {"fields": out["first"], "said": True, "sent": [[PID, "mine"]]} and out["after"] == out["first"], out


@needs_node
def test_a_late_refusal_of_a_routine_and_a_description_is_said_and_stays_at_its_place(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
let endRoutine, endDesc;
api.routineCreate = () => new Promise((resolve, reject) => { endRoutine = reject; });
api.sourceDescribe = () => new Promise((resolve, reject) => { endDesc = reject; });
fill(MINE); await press_on(CREATE);
await source(); await pencil(); type(desc(), "My words"); await press_on("Save");
await gone(); await routines_(B);
endRoutine(new ApiError(409, "refused", "REFUSAL OF THE ROUTINE")); await settle();
const onOther = { why: words("REFUSAL OF THE ROUTINE"), fields: nine()[0] };
endDesc(new ApiError(409, "refused", "REFUSAL OF THE DESCRIPTION")); await settle();
const first = noticed();
await act("Open");
const routine = { why: words("REFUSAL OF THE ROUTINE"), fields: nine() };
const second = noticed();
await act("Open");
console.log(JSON.stringify({ onOther, first, routine, second, source: { why: words("REFUSAL OF THE DESCRIPTION"), text: value(desc()), notices: noticed().length } }));
""", extra=OTHERS + f'const CREATE = "{CREATE_WORDS}";\n' + r"""
const notices = () => all(".wb-blk-toast-term").filter((n) => /was not saved/.test(n.textContent));
const noticed = () => notices().map((n) => n.textContent);
const act = async (w) => { all("button", notices()[0]).filter((b) => b.textContent === w).pop().click(); await settle(); await settle(); };
""")
    assert out["onOther"] == {"why": False, "fields": ""}, out
    assert len(out["first"]) == 1 and "It is the new routine, in " in out["first"][0], out
    assert out["routine"]["why"] and out["routine"]["fields"][0] == "mine", out
    assert len(out["second"]) == 1 and "It is the description of prices, in " in out["second"][0], out
    assert out["source"] == {"why": True, "text": "My words", "notices": 0}, out


# --- New reminder (#1523) ----------------------------------------------------------------------------------------------------------------


REMINDER = OTHERS + r"""
const PEOPLE = { recipients: [{ ref: "aaaaaaaaaaaaaaaa", shown: "Telegram 1", profile: "staff" }, { ref: "bbbbbbbbbbbbbbbb", shown: "Telegram 2", profile: "staff" }], listed: 2 };
const WAITING = [];
api.reminders = async () => ({ now: "2026-10-18 14:02", zone: "BRT", open: WAITING.slice(), not_sent: [], limits: {} });
api.reminderRecipients = async () => PEOPLE;
api.remind = async (p, when, text, options) => { calls.push(["remind", p, when, text, options]); WAITING.push({ id: 1, due: "2026-10-19 10:00", zone: "BRT", status: "open", for: "Telegram 2 (staff)", created_by: "page", text }); writeHook({ method: "POST" }); return { reminder: { id: 1, for: "Telegram 2 (staff)" }, reply: "Reminder #1 set for 2026-10-19 10:00 (BRT)." }; };
const reminders_ = async (p = A) => { await go(routes.objectHash(p, "reminders", "project")); };
const box = (end) => all("input").concat(all("textarea"), all("select")).find((n) => String(n.attrs.id || "").endsWith(`rem-${end}`));
const chosenOf = (n) => { const o = n.querySelectorAll("option").find((x) => x.attrs.selected !== undefined); return o ? o.attrs.value : ""; };
const three = () => [box("time").attrs.value ?? "", box("text").textContent, chosenOf(box("to"))];
const writeForm = async (values) => { ["time", "text", "to"].forEach((e, i) => { const n = box(e); n.value = values[i]; (n.listeners.input || []).forEach((f) => f({ target: n })); }); await settle(); };
"""
REMINDERS_ROUTE = f"#/p/{PID}/object/reminders/project"


@needs_node
def test_new_reminder_comes_back_after_back_a_close_a_project_change_and_the_token_and_goes_once_it_is_set(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder");
await writeForm(["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]);
await press_on("Back to reminders"); await press_on("New reminder");
const back = three();
await gone(); await reminders_(); await press_on("New reminder");
const closed = three();
await reminders_(B); await press_on("New reminder");
const other = three();
await reminders_(); await token2(); await press_on("New reminder");
const asked = three();
await writeForm(asked);      // the stand-in document gives a field drawn with a value none of its own
await press_on("Set reminder"); await again();
const told = words("It goes to Telegram 2 (staff).");
await press_on("New reminder");
console.log(JSON.stringify({ back, closed, other, asked, said: told, sent: sent("remind"), after: three() }));
""", extra=REMINDER)
    mine = ["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]
    for name in ("back", "closed", "asked"):
        assert out[name] == mine, (name, out)
    assert out["other"] == ["", "", ""] and out["after"] == ["", "", ""], out
    assert [len(c[4].pop("press")) for c in out["sent"]] == [32], out
    assert out["said"] and out["sent"] == [["remind", PID, "10:00", "Call the supplier.", {"to": "bbbbbbbbbbbbbbbb"}]], out


@needs_node
def test_a_late_refusal_of_a_reminder_is_said_and_opens_the_form_with_what_was_typed(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
let end;
api.remind = () => new Promise((resolve, reject) => { end = reject; });
await press_on("New reminder");
await writeForm(["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]);
await press_on("Set reminder"); await gone();
end(new ApiError(409, "refused", "REFUSAL OF THE REMINDER")); await settle();
const notice = all(".wb-blk-toast-term").filter((n) => /not confirmed/.test(n.textContent));
const told = notice.map((n) => n.textContent);
all("button", notice[0]).filter((b) => b.textContent === "Open").pop().click(); await settle(); await settle();
console.log(JSON.stringify({ said: told, why: words("REFUSAL OF THE REMINDER"), fields: three() }));
""", extra=REMINDER)
    assert len(out["said"]) == 1 and "It is the new reminder, in " in out["said"][0], out
    assert out["why"] and out["fields"] == ["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"], out


@needs_node
def test_one_reminder_is_sent_while_the_first_press_is_out_also_after_a_close(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
let end;
api.remind = (p, when, text, options) => { calls.push(["remind", p, when, text, options]); return new Promise((resolve) => { end = resolve; }); };
const button_ = () => all("button").filter((b) => b.textContent === "Set reminder").pop();
await press_on("New reminder");
await writeForm(["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]);
await press_on("Set reminder"); await press_on("Set reminder");
await gone(); await reminders_(); await press_on("New reminder");
await writeForm(three());
const off = "aria-disabled" in button_().attrs;
await press_on("Set reminder");
WAITING.push({ id: 1, due: "2026-10-19 10:00", zone: "BRT", status: "open", for: "Telegram 2 (staff)", created_by: "page", text: "Call the supplier." });
end({ reminder: { id: 1, for: "Telegram 2 (staff)" }, reply: "Reminder #1 set for 2026-10-19 10:00 (BRT)." }); await again();
const told = words("It goes to Telegram 2 (staff).");
await press_on("New reminder");
console.log(JSON.stringify({ off, sent: sent("remind").length, told, after: three() }));
""", extra=REMINDER)
    assert out["off"] and out["sent"] == 1, out
    assert out["told"] and out["after"] == ["", "", ""], out


@needs_node
def test_a_reminder_with_no_answer_for_60_seconds_says_it_may_be_set_and_is_not_sent_again(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
const held = [];
const real = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => (ms === 60000 ? (held.push(fn), 0) : real(fn, ms, ...rest));
let end;
api.remind = (p, when, text, options) => { calls.push(["remind", p, when, text, options]); return new Promise((resolve) => { end = resolve; }); };
await press_on("New reminder");
await writeForm(["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]);
await press_on("Set reminder");
held.forEach((fn) => fn()); await again();
const maybe = words("No answer came, so the reminder may have been set. Look under Waiting before you set it again.");
const kept = three();
WAITING.push({ id: 1, due: "2026-10-19 10:00", zone: "BRT", status: "open", for: "Telegram 2 (staff)", created_by: "page", text: "Call the supplier." });
end({ reminder: { id: 1, for: "Telegram 2 (staff)" }, reply: "Reminder #1 set for 2026-10-19 10:00 (BRT)." }); await again();
const told = words("It goes to Telegram 2 (staff).");
await press_on("New reminder");
console.log(JSON.stringify({ waited: held.length, maybe, kept, told, sent: sent("remind").length, after: three() }));
""", extra=REMINDER)
    assert out["waited"] and out["maybe"] and out["kept"] == ["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"], out
    assert out["sent"] == 1 and out["told"] and out["after"] == ["", "", ""], "an answer that comes late says so and empties the form"


# --- after the first review (#1523) --------------------------------------------------------------------------------------------------------


AFTER = REMINDER + r"""
const presses = () => sent("remind").map((c) => c[4].press);
const button_ = () => all("button").filter((b) => b.textContent === "Set reminder").pop();
const held = [];
const real = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => (ms === 60000 ? (held.push(fn), 0) : real(fn, ms, ...rest));
const late = async () => { held.splice(0).forEach((fn) => fn()); await again(); };
const ends = [];
api.remind = (p, when, text, options) => { calls.push(["remind", p, when, text, options]); return new Promise((resolve, reject) => { ends.push({ resolve, reject }); }); };
const done = { reminder: { id: 1, for: "Telegram 2 (staff)" }, reply: "Reminder #1 set for 2026-10-19 10:00 (BRT)." };
const set_ = () => WAITING.push({ id: 1, due: "2026-10-19 10:00", zone: "BRT", status: "open", for: "Telegram 2 (staff)", created_by: "page", text: "x" });
const SAME = ["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"];
const pressSet = async () => { await writeForm(three()); await press_on("Set reminder"); };
const MAYBE = "No answer came, so the reminder may have been set.";
"""


@needs_node
def test_the_same_words_go_with_the_same_press_until_an_answer_comes_and_changed_words_are_a_new_press(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder"); await late();
await pressSet(); ends[1].reject(new ApiError(0, "network", "x")); await settle();
await pressSet(); ends[2].reject(new ApiError(409, "refused", "REFUSED")); await settle();
await pressSet(); await late();
await writeForm(["10:00", "Call the supplier now.", "bbbbbbbbbbbbbbbb"]); await press_on("Set reminder"); await late();
await writeForm(["10:00", "Call the supplier now.", "aaaaaaaaaaaaaaaa"]); await press_on("Set reminder");
set_(); ends[5].resolve(done); await again();
await press_on("New reminder"); await writeForm(["10:00", "Call the supplier now.", "aaaaaaaaaaaaaaaa"]); await press_on("Set reminder");
console.log(JSON.stringify({ presses: presses() }));
""", extra=AFTER)
    p = out["presses"]
    assert all(re.fullmatch(r"[0-9a-f]{32}", x) for x in p), p
    assert p[0] == p[1] == p[2], "no answer came: the same press"
    assert len({p[0], p[3], p[4], p[5], p[6]}) == 5, "a refusal, other words, another person and an answer each end a press"


@needs_node
def test_a_refusal_opens_the_form_from_the_list_and_a_late_one_takes_the_place_of_may_have_been_set(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder"); await press_on("Back to reminders");
ends[0].reject(new ApiError(409, "refused", "REFUSAL ONE")); await again();
const fromList = [words("REFUSAL ONE"), three()];
await pressSet(); await late();
const maybe = words(MAYBE);
await press_on("Back to reminders");
ends[1].reject(new ApiError(409, "refused", "REFUSAL TWO")); await again();
console.log(JSON.stringify({ fromList, maybe, after: [words("REFUSAL TWO"), words(MAYBE), three()] }));
""", extra=AFTER)
    mine = ["10:00", "Call the supplier.", "bbbbbbbbbbbbbbbb"]
    assert out["fromList"] == [True, mine] and out["maybe"] and out["after"] == [True, False, mine], out


@needs_node
def test_a_person_who_is_gone_is_said_to_be_gone_and_the_one_who_is_left_is_not_chosen(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
let people = { recipients: PEOPLE.recipients.slice(0, 1), listed: 1 };
api.reminderRecipients = async () => people;
api.reminderRecipients = async () => people;
await token2(); await reminders_(); await press_on("New reminder");
const alone = box("to").querySelectorAll("option").length;
people = { recipients: [{ ref: "bbbbbbbbbbbbbbbb", shown: "Telegram 1", profile: "staff" }], listed: 1 };
await again();
const toldGone = words("That person can no longer get a reminder from this project. Choose the person again.");
const untouched = chosenOf(box("to"));
await writeForm(["10:00", "x", ""]); await again(); await press_on("Back to reminders"); await press_on("New reminder");
console.log(JSON.stringify({ alone, gone: toldGone, untouched, after: chosenOf(box("to")), still: words("Choose the person again.") }));
""", extra=AFTER)
    assert out == {"alone": 1, "gone": True, "untouched": "", "after": "", "still": True}, out


@needs_node
def test_a_project_that_waits_is_said_in_the_pages_words_and_the_alert_is_put_in_once(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
const alerts = () => all(".wb-blk-pl-err").filter((n) => n.attrs.role === "alert");
let waits = false;
const real_ = api.reminderRecipients;
api.reminderRecipients = async (...a) => { if (waits) throw new ApiError(412, "not_accepted", "run accept-config /home/x --sha256 1"); return real_(...a); };
await token2(); await reminders_(); await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder");
ends[0].reject(new ApiError(412, "not_accepted", "run accept-config /home/x --sha256 1")); await settle();
const first = [words("This project's settings wait to be accepted. Until then its agents do not work."), words("accept-config"), alerts().length];
await again(); await press_on("Back to reminders"); await press_on("New reminder");
const redrawn = alerts().length;
await pressSet(); ends[1].reject(new ApiError(409, "refused", "REFUSAL")); await settle();
const nextAlerts = alerts().map((n) => n.textContent);
waits = true;
await again();
const times = () => root.textContent.split("This project's settings wait to be accepted.").length - 1;
waits = true; await pressSet(); ends[2].reject(new ApiError(412, "not_accepted", "x")); await again();
const once = times();
console.log(JSON.stringify({ once, first, redrawn, next: nextAlerts, read: [words("This project's settings wait to be accepted. Until then its agents do not work."), words("accept-config")] }));
""", extra=AFTER)
    assert out == {"first": [True, False, 1], "redrawn": 0, "next": ["REFUSAL"], "read": [True, False], "once": 1}, out


@needs_node
def test_a_late_success_keeps_what_was_typed_since_and_a_401_and_emptied_fields_leave_the_button_right(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
let readCount = 0;
const real_ = api.reminderRecipients;
api.reminderRecipients = async (...a) => { readCount += 1; return real_(...a); };
await token2(); await reminders_(); await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder");
await writeForm(["", "", ""]); await press_on("Back to reminders"); await press_on("New reminder");
await writeForm(SAME);
const offOnWay = "aria-disabled" in button_().attrs;
const before = readCount;
ends[0].reject(new ApiError(409, "refused", "REFUSED")); await settle();
const readAgain = readCount > before;
await pressSet(); await late();
await writeForm(["11:00", "Another one.", "aaaaaaaaaaaaaaaa"]);
set_(); ends[1].resolve(done); await again();
const kept = three();
await pressSet(); ends[2].reject(new ApiError(401, "token", "no")); await settle();
await token2(); await reminders_(); await press_on("New reminder");
await writeForm(three());
console.log(JSON.stringify({ offOnWay, readAgain, kept, offAfter401: "aria-disabled" in button_().attrs }));
""", extra=AFTER)
    assert out == {"offOnWay": True, "readAgain": True, "kept": ["11:00", "Another one.", "aaaaaaaaaaaaaaaa"], "offAfter401": False}, out


# --- what is typed never presses a button, and the focus is given back by a key (#1523) --------------------------------------------------------


TYPING = AFTER + r"""
const active = () => { const n = document.activeElement; return n ? [n.tagName, String(n.attrs.id || n.attrs["aria-label"] || n.textContent || "").replace(/^.*rem-/, "rem-")] : null; };
const typeOn = async (end, value) => { const n = box(end); n.focus(); n.value = value; (n.listeners.input || []).forEach((f) => f({ target: n })); await settle(); };
const theButton = (word) => all("button").filter((b) => b.textContent === word).pop();
const range = [];
Object.getPrototypeOf(document.createElement("textarea")).setSelectionRange = function (from, to) { this.selectionStart = from; this.selectionEnd = to; range.push([from, to]); };
const row = (id) => ({ id, due: "2026-10-19 10:00", zone: "BRT", status: "open", for: "Telegram 2 (staff)", created_by: "page", text: "old" });
"""


@needs_node
def test_a_success_that_arrives_while_the_person_types_keeps_the_newer_text_and_gives_no_button_the_focus(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
WAITING.push(row(9));
await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder");
await typeOn("text", "Call the supplier. And then ");
set_(); ends[0].resolve(done); await again();
const kept = [box("text").textContent, box("time").attrs.value, active(), words("Reminder #1 set for 2026-10-19 10:00 (BRT)."), Boolean(theButton("Forget"))];
await pressSet();
console.log(JSON.stringify({ kept, sent: sent("remind").length, fresh: presses()[0] !== presses()[1], gone: words("Reminder #1 set for") }));
""", extra=TYPING)
    assert out["kept"] == ["Call the supplier. And then ", "10:00", ["TEXTAREA", "rem-text"], True, False], out
    assert out["sent"] == 2 and out["fresh"] and not out["gone"], "what was typed since is a new reminder, and the line leaves with its press"


@needs_node
def test_a_change_of_view_after_set_puts_the_focus_on_close_and_never_on_forget(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
WAITING.push(row(9));
await press_on("New reminder"); await writeForm(SAME);
const set = theButton("Set reminder"); set.focus(); set.click(); await settle();
const onWay = [active(), "disabled" in theButton("Set reminder").attrs, theButton("Set reminder").attrs["aria-disabled"]];
theButton("Set reminder").click(); await settle();
set_(); ends[0].resolve(done); await again();
console.log(JSON.stringify({ onWay, sent: sent("remind").length, view: Boolean(theButton("Forget")), after: active() }));
""", extra=TYPING)
    assert out["onWay"] == [["BUTTON", "Set reminder"], False, "true"], "the button stays where the focus is, and does nothing while its press is out"
    assert out["sent"] == 1 and out["view"] and out["after"] == ["BUTTON", "Close"], out


@needs_node
def test_a_list_that_changes_while_the_person_types_keeps_the_caret_and_the_selection(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder");
await typeOn("text", "Order the flour");
box("text").selectionStart = 2; box("text").selectionEnd = 5;
const before = box("text");
WAITING.push(row(9)); await again();
console.log(JSON.stringify({ anew: before !== box("text"), at: active(), value: box("text").value, range: range.slice(-1) }));
""", extra=TYPING)
    assert out == {"anew": True, "at": ["TEXTAREA", "rem-text"], "value": "Order the flour", "range": [[2, 5]]}, out


@needs_node
def test_the_focus_of_one_project_is_not_given_to_the_same_control_of_another(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
WAITING.push(row(9));
await again();
theButton("Forget").focus();
const first = [active(), String(document.activeElement.attrs["data-key"])];
await reminders_(B);
const row_ = [active(), root.contains(document.activeElement), String(document.activeElement.attrs["data-key"] || "")];
await press_on("New reminder"); box("time").focus();
await reminders_();
console.log(JSON.stringify({ first, row: row_, field: [active(), root.contains(document.activeElement), String(document.activeElement.attrs["data-key"] || "")] }));
""", extra=TYPING)
    assert out["first"] == [["BUTTON", "Forget"], f"{PID} forget 9"], out
    assert out["row"][0] != ["BUTTON", "Forget"] or not out["row"][1], out
    node, shown, key = out["field"]
    assert not shown or node[0] not in ("INPUT", "TEXTAREA", "SELECT") or key.startswith(f"{PID} "), out


@needs_node
def test_choose_a_person_chosen_again_stays_chosen(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder");
await writeForm(["10:00", "x", "bbbbbbbbbbbbbbbb"]); await writeForm(["10:00", "x", ""]);
await press_on("Back to reminders"); await press_on("New reminder");
console.log(JSON.stringify({ who: chosenOf(box("to")), gone: words("Choose the person again.") }));
""", extra=AFTER)
    assert out == {"who": "", "gone": False}, out


@needs_node
def test_a_401_that_comes_after_the_60_seconds_is_no_refusal(tmp_path):
    out = drive(tmp_path, REMINDERS_ROUTE, r"""
await press_on("New reminder"); await writeForm(SAME);
await press_on("Set reminder"); await late();
ends[0].reject(new ApiError(401, "token", "NO TOKEN")); await again();
console.log(JSON.stringify({ maybe: words(MAYBE), said: words("NO TOKEN") }));
""", extra=AFTER)
    assert out == {"maybe": True, "said": False}, out
