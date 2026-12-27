"""What a review of KEEP-TYPED (issue 1494) found: the focus while a read redraws the drawer, the read that has not come yet after a Save, a save
whose answer was lost, a send whose answer never comes, and the cases no test held.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_keep_typed_faults.py
"""
from __future__ import annotations

from test_interface_app_card import PID
from test_interface_app_keep_typed import (CHAT, CREATE_WORDS, INSTRUCTIONS, KEPT_INSTRUCTIONS, LATE, OTHERS, PROFILE, ROUTINES_ROUTE, SAVED,
                                           SOURCE, drive)
from test_interface_blocks import needs_node, run_node

# the fake document drops the focus of nothing by itself; a browser drops it with every node taken out of its place, also one put back
BLURS = r"""
const blur = (n) => { const a = document.activeElement; if (a && n && n.contains && n.contains(a)) document.activeElement = null; };
{
  const p = Node.prototype, { remove, append, insertBefore, replaceChildren } = p;
  p.remove = function () { if (this.parent) blur(this); remove.call(this); };
  p.append = function (...items) { items.forEach((n) => { if (n && n.parent) blur(n); }); append.apply(this, items); };
  p.insertBefore = function (n, ref) { if (n.parent) blur(n); insertBefore.call(this, n, ref); };
  p.replaceChildren = function (...items) { this.children.forEach(blur); replaceChildren.apply(this, items); };
}
const focused = () => document.activeElement;
"""

# reads of a saved text wait while `holdReads` holds them
HELD = r"""
let gate = null;
const holdReads = () => { let go; gate = new Promise((r) => { go = r; }); return () => { gate = null; go(); }; };
for (const name of ["profile", "instructions", "memories"]) {
  const read = api[name];
  if (read) api[name] = async (...a) => { if (gate) await gate; return read(...a); };
}
"""

# a timer of a minute or more is kept, and fired by the case
TIMERS = r"""
const slow = [];
const realTimeout = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => (ms >= 60000 ? slow.push({ fn, ms }) : realTimeout(fn, ms, ...rest));
"""

ROUTINE = OTHERS + f'const CREATE = "{CREATE_WORDS}";\n'


# --- the focus while the drawer is drawn again -------------------------------------------------------------------------------------------------


@needs_node
def test_a_read_that_changes_the_drawer_leaves_the_focus_in_the_field_being_typed_in(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
const out = {};
const typing = async (name, field, change) => {
  field().focus(); type(field(), `words in the ${name}`);
  change(); await again();
  out[name] = { focus: focused() === field(), value: value(field()), changed: said(CHANGED) || name === "chat" };
};
await tab("Profile");
await typing("profile", profile, () => { FILE[A] = { text: "Elsewhere", sha256: "c".repeat(64) }; });
await press("Discard changes");
await edit();
await typing("memory", memoryField, () => { MEM[A][0] = { id: 1, sha256: "d".repeat(64), text: "Elsewhere" }; });
await press("Cancel");
await tab("Chat");
await typing("chat", composer, () => { said_lines.push({ id: 1, role: "person", text: "A line from the phone", at: "2026-01-01T10:00:00Z" }); });
console.log(JSON.stringify(out));
""", extra=SAVED + BLURS + r"""
const said_lines = [];
api.conversation = async () => ({ conversation: "project", messages: clone(said_lines) });
""")
    for name in ("profile", "memory", "chat"):
        assert out[name] == {"focus": True, "value": f"words in the {name}", "changed": True}, (name, out)


@needs_node
def test_enter_on_save_keeps_the_focus_on_save_and_save_mine_ends_in_the_field(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
const save = () => all("button").filter((b) => b.textContent === "Save").pop();
type(area(), "My words");
save().focus(); save().click(); await settle(); await again();
const saved = focused() ? focused().textContent : null;
type(area(), "My words again");
RULES[A] = { text: "Elsewhere", sha256: "c".repeat(64) }; await again();
const mine = () => all("button").find((b) => b.textContent === "Save mine instead");
mine().focus(); mine().click(); await settle(); await again();
const rules_ = focused() === area();
await go(agentRoute(A, PLANNING)); await tab("Profile");
type(profile(), "My profile");
FILE[A] = { text: "Elsewhere", sha256: "c".repeat(64) }; await again();
mine().focus(); mine().click(); await settle(); await again();
console.log(JSON.stringify({ saved, rules: rules_, profile: focused() === profile() }));
""", extra=KEPT_INSTRUCTIONS + BLURS)
    assert out == {"saved": "Save", "rules": True, "profile": True}, out


# --- after a Save, before its read ------------------------------------------------------------------------------------------------------------


@needs_node
def test_typing_on_before_the_read_of_a_save_is_no_conflict_with_oneself(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "First words");
let release = holdReads();
await press("Save");
const waiting = { mark: said("Not saved yet."), note: said(CHANGED) };
type(profile(), "First words and more");
const more = { mark: said("Not saved yet."), note: said(CHANGED) };
release(); await settle(); await again();
const read = { field: value(profile()), note: said(CHANGED), mark: said("Not saved yet.") };
await press("Save"); await again();
console.log(JSON.stringify({ waiting, more, read, file: FILE[A].text, why: said("changed since you read it") }));
""", extra=SAVED + HELD)
    assert out == {"waiting": {"mark": False, "note": False}, "more": {"mark": True, "note": False},
                   "read": {"field": "First words and more", "note": False, "mark": True}, "file": "First words and more\n", "why": False}, out


@needs_node
def test_save_mine_instead_leaves_no_mark_or_note_while_its_read_is_on_the_way(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "Mine"); await gone();
FILE[A] = { text: "Elsewhere", sha256: "c".repeat(64) }; await prof(); await again();
const release = holdReads();
await press("Save mine instead");
const waiting = { field: value(profile()), note: said(CHANGED), mark: said("Not saved yet."), mine: has("Save mine instead") };
await gone(); await prof();
const reopened = value(profile());
release(); await settle(); await again();
console.log(JSON.stringify({ waiting, reopened, end: { field: value(profile()).trim(), note: said(CHANGED), mark: said("Not saved yet.") } }));
""", extra=SAVED + HELD)
    assert out == {"waiting": {"field": "Mine", "note": False, "mark": False, "mine": False}, "reopened": "Mine",
                   "end": {"field": "Mine", "note": False, "mark": False}}, out


@needs_node
def test_instructions_typed_on_before_the_read_of_a_save_are_no_conflict(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
type(area(), "First words");
const release = holdReads();
await press_on("Save");
const waiting = { mark: words("Not saved yet."), note: words(CHANGED) };
type(area(), "First words and more");
const more = { note: words(CHANGED) };
release(); await settle(); await again();
const read = { field: field(), note: words(CHANGED), mark: words("Not saved yet.") };
await press_on("Save"); await again();
console.log(JSON.stringify({ waiting, more, read, file: RULES[A].text }));
""", extra=KEPT_INSTRUCTIONS + HELD)
    assert out == {"waiting": {"mark": False, "note": False}, "more": {"note": False},
                   "read": {"field": "First words and more", "note": False, "mark": True}, "file": "First words and more\n"}, out


# --- a save whose answer was lost -------------------------------------------------------------------------------------------------------------


LOST = r"""
for (const name of ["profileSet", "instructionsSet", "memoryEdit", "sourceDescribe"]) {
  const real = api[name];
  if (real) api[name] = async (...a) => { await real(...a); writeHook({ method: "POST" }); throw new ApiError(0, "unreachable", "ANSWER LOST"); };
}
"""


@needs_node
def test_a_refusal_of_a_text_that_is_saved_after_all_leaves(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "My words"); await press("Save"); await again();
const prof_ = { why: said("ANSWER LOST"), mark: said("Not saved yet.") };
await gone(); await prof();
prof_.later = said("ANSWER LOST");
await edit(); type(memoryField(), "My memory"); await saveMemory(); await again();
const memory = { why: said("ANSWER LOST"), mark: said("Not saved yet.") };
await go(routes.objectHash(A, "instructions", "project"));
type(area(), "My rules"); all("button").filter((b) => b.textContent === "Save").pop().click(); await settle(); await again();
const rules_ = { why: root.textContent.includes("ANSWER LOST"), mark: root.textContent.includes("Not saved yet."), file: RULES[A].text };
console.log(JSON.stringify({ profile: prof_, memory, rules: rules_ }));
""", extra=KEPT_INSTRUCTIONS + LOST)
    assert out["profile"] == {"why": False, "mark": False, "later": False}, out
    assert out["memory"] == {"why": False, "mark": False}, out
    assert out["rules"] == {"why": False, "mark": False, "file": "My rules\n"}, out


@needs_node
def test_a_refusal_of_a_description_that_is_saved_after_all_leaves(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
await pencil(); type(desc(), "My words"); await press_on("Save"); await again();
await gone(); await source();
console.log(JSON.stringify({ why: words("ANSWER LOST"), mark: words("Not saved yet."), saved: DESC[A] }));
""", extra=OTHERS + LOST)
    assert out == {"why": False, "mark": False, "saved": "My words"}, out


@needs_node
def test_a_description_whose_lost_answer_arrives_before_the_read_closes_when_it_is_read_as_saved(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
await pencil(); type(desc(), "My words"); await press_on("Save");
const lost = { why: words("ANSWER LOST"), open: opened() };
writeHook({ method: "POST" }); await again();
console.log(JSON.stringify({ lost, why: words("ANSWER LOST"), mark: words("Not saved yet."), open: opened(), saved: DESC[A] }));
""", extra=OTHERS + r"""
api.sourceDescribe = async (p, id, text) => { DESC[p] = text; throw new ApiError(0, "unreachable", "ANSWER LOST"); };
""")
    assert out == {"lost": {"why": True, "open": True}, "why": False, "mark": False, "open": False, "saved": "My words"}, out


@needs_node
def test_a_description_read_as_saved_before_its_lost_answer_arrives_keeps_no_refusal(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
await pencil(); type(desc(), "My words"); await press_on("Save"); await again(); await again();
console.log(JSON.stringify({ why: words("ANSWER LOST"), mark: words("Not saved yet."), open: opened(), saved: DESC[A] }));
""", extra=OTHERS + LOST)
    assert out == {"why": False, "mark": False, "open": False, "saved": "My words"}, out


# --- discarded while the save is on its way -----------------------------------------------------------------------------------------------------


@needs_node
def test_a_text_discarded_while_its_save_is_out_does_not_come_back_with_the_refusal(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
let end;
const never = () => new Promise((resolve, reject) => { end = reject; });
api.profileSet = never; api.instructionsSet = never;
const deny = async () => { end(new ApiError(409, "refused", "NOPE")); await settle(); };
await tab("Profile"); type(profile(), "Mine"); await press("Save"); await press("Discard changes"); await deny();
await gone(); await prof();
const prof_ = { field: value(profile()), why: said("NOPE"), mark: said("Not saved yet.") };
await go(routes.objectHash(A, "instructions", "project"));
type(area(), "My rules"); all("button").filter((b) => b.textContent === "Save").pop().click(); await settle();
await press_on("Discard changes"); await deny();
await gone(); await rules();
console.log(JSON.stringify({ profile: prof_, rules: { field: field(), why: words("NOPE") } }));
""", extra=KEPT_INSTRUCTIONS)
    assert out == {"profile": {"field": "Profile of the first", "why": False, "mark": False},
                   "rules": {"field": "Instructions of the first", "why": False}}, out


@needs_node
def test_a_description_cancelled_while_its_save_is_out_does_not_come_back(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
let end;
api.sourceDescribe = () => new Promise((resolve, reject) => { end = reject; });
await pencil(); type(desc(), "My words"); await press_on("Save");
all("button", one(".wb-blk-pl-edit")).find((b) => b.textContent === "Cancel").click(); await settle();
end(new ApiError(409, "refused", "NOPE")); await settle();
const here = { open: opened(), why: words("NOPE") };
await gone(); await source();
console.log(JSON.stringify({ here, back: { open: opened(), why: words("NOPE") } }));
""", extra=OTHERS)
    assert out == {"here": {"open": False, "why": False}, "back": {"open": False, "why": False}}, out


# --- a routine created while the panel was closed ----------------------------------------------------------------------------------------------


@needs_node
def test_a_routine_created_while_the_form_was_away_is_said_when_it_is_shown(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
let done;
api.routineCreate = (p) => new Promise((r) => { done = r; });
fill(MINE); await press_on(CREATE);
await gone(); done({}); await settle();
await routines_();
const closed = { fields: nine(), said: words("Created as a draft") };
await gone(); await routines_();
const once = words("Created as a draft");
fill(MINE); await press_on(CREATE);
await gone(); await routines_();
done({}); await settle();
console.log(JSON.stringify({ closed, once, reopened: { fields: nine(), said: words("Created as a draft") }, first: FIRST }));
""", extra=ROUTINE)
    assert out["closed"] == {"fields": out["first"], "said": True} and out["once"] is False, out
    assert out["reopened"] == {"fields": out["first"], "said": True}, out


# --- a send whose answer never comes -------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_send_with_no_answer_is_given_up_after_a_minute_and_can_be_sent_again(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat"); type(composer(), "One"); await sendLine();
const waits = slow.map((t) => t.ms);
await sendLine();
const held = sent("say").length;
slow.shift().fn(); await settle();
const after = { field: value(composer()), why: notSent() };
await gone(); await chat();
await sendLine();
console.log(JSON.stringify({ waits, held, after, again: sent("say").length }));
""", extra=TIMERS)
    assert out == {"waits": [60000], "held": 1, "after": {"field": "One", "why": []}, "again": 2}, out


# --- what no test held ----------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_401_releases_the_send_and_a_line_resent_after_it_is_sent(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat"); type(composer(), "One"); await sendLine();
await fail(401, "no token");
app.stop(); app.start(); await settle(); await tab("Chat");
await sendLine();
console.log(JSON.stringify({ said: sent("say").length }));
""")
    assert out == {"said": 2}, out


@needs_node
def test_a_401_is_no_refusal_of_a_description_or_a_routine(tmp_path):
    out = drive(tmp_path, SOURCE, r"""
const no = async () => { auth(); throw new ApiError(401, "refused", "NO TOKEN HERE"); };
api.sourceDescribe = no; api.routineCreate = no;
const back = async () => { app.stop(); app.start(); await settle(); };
await pencil(); type(desc(), "My words"); await press_on("Save"); await back();
const description = { why: words("NO TOKEN HERE"), text: value(desc()) };
await routines_(); fill(MINE); await press_on(CREATE); await back();
console.log(JSON.stringify({ description, routine: { why: words("NO TOKEN HERE"), name: nine()[0] } }));
""", extra=ROUTINE)
    assert out == {"description": {"why": False, "text": "My words"}, "routine": {"why": False, "name": "mine"}}, out


@needs_node
def test_a_profile_typed_on_after_it_came_back_keeps_the_hash_it_was_typed_over(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "My words"); await gone();
FILE[A] = { text: "Elsewhere", sha256: "c".repeat(64) }; await prof(); await again();
type(profile(), "My words and more");
await gone(); await prof();
await press("Save");
console.log(JSON.stringify({ base: sent("profileSet").pop()[4][0], file: FILE[A].text }));
""", extra=SAVED)
    assert out == {"base": "a", "file": "Elsewhere"}, out


@needs_node
def test_discard_takes_the_line_it_stands_under(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await chat();
for (const w of ["First line", "Second line"]) { type(composer(), w); await sendLine(); await fail(409, "WHY"); }
// the first is in the conversation after all, so only the second is drawn as not sent
said_lines.push({ id: 1, author: "person", text: "First line", created_at: "2026-01-01T10:00:00Z" });
writeHook({ method: "POST" }); await settle();
const before = notSent();
all(".wb-blk-agd-msg button").filter((b) => b.textContent === "Discard")[0].click(); await settle();
console.log(JSON.stringify({ before, left: notSent() }));
""", extra=r"""
const said_lines = [];
api.conversation = async () => ({ conversation: "project", messages: clone(said_lines) });
""")
    assert out == {"before": ["Second line"], "left": []}, out


@needs_node
def test_a_refusal_of_a_place_that_is_not_on_screen_stays_a_notice(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
let end; api.profileSet = () => new Promise((resolve, reject) => { end = reject; });
await tab("Profile"); type(profile(), "My words"); await press("Save");
await tab("Chat");
end(new ApiError(409, "refused", "NOPE")); await settle();
console.log(JSON.stringify({ notices: noticed().length }));
""", extra=LATE)
    assert out == {"notices": 1}, out


@needs_node
def test_a_refusal_the_person_saw_is_gone_once_the_text_is_taken(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "My words");
const real = api.profileSet;
api.profileSet = async () => { throw new ApiError(409, "refused", "NOPE"); };
await press("Save");
const refused_ = said("NOPE");
api.profileSet = real;
await press("Save"); await again();
await gone(); await prof();
console.log(JSON.stringify({ refused_, after: said("NOPE") }));
""", extra=SAVED)
    assert out == {"refused_": True, "after": False}, out


@needs_node
def test_a_text_taken_leaves_no_refusal_said_while_it_was_on_its_way(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
const { createUnsent } = await import("@JS@/app/unsent.js");
const u = createUnsent();
const k = u.key("p", "chat", "ada");
u.put(k, { text: "one" });
const first = u.begin(k), second = u.begin(k);
first.refused("an older line's refusal");
second.taken();
console.log(JSON.stringify({ entry: u.get(k), late: u.late() }));
""")
    assert out == {"entry": None, "late": None}, out


@needs_node
def test_a_resend_keeps_the_line_of_a_failed_job(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await chat(); type(composer(), "One"); await sendLine(); await answer({ job: 1, state: "running" });
const failed = notSent();
type(composer(), "One"); await sendLine(); await answer({ job: 2, state: "running" });
console.log(JSON.stringify({ failed, after: notSent() }));
""", extra=r"""
api.pollJob = async (id) => (String(id) === "1" ? { job: id, state: "failed", error: { message: "JOB FAILED" } } : new Promise(() => {}));
""")
    assert out == {"failed": ["One"], "after": ["One"]}, out


@needs_node
def test_the_end_of_a_job_releases_the_line_that_was_on_its_way(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await chat(); type(composer(), "One"); await sendLine(); await answer({ job: 1, state: "running" });
console.log(JSON.stringify({ empty: chatText().includes("Nothing was asked here yet") }));
""", extra=r"""
api.pollJob = async (id) => ({ job: id, state: "done" });
""")
    assert out == {"empty": True}, out


@needs_node
def test_the_services_own_notice_comes_before_a_late_refusal(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await chat(); type(composer(), "One"); await sendLine(); await gone();
await fail(409, "WHY");
const before = one(".wb-blk-toast-term .wb-blk-toast-title").textContent;
const down = async () => { throw new ApiError(0, "unreachable", "down"); };
for (const name of ["projects", "versions", "pending", "status", "agents", "costs"]) api[name] = down;
writeHook({ method: "POST" }); await settle();
console.log(JSON.stringify({ before, titles: all(".wb-blk-toast-term .wb-blk-toast-title").map((n) => n.textContent) }));
""")
    assert out["before"] == "Your message did not go through" and out["titles"][0] != out["before"], out
