"""What a second review of KEEP-TYPED (issue 1494) found: the wait for the read after a Save ends at the first read that started after the answer,
whatever it holds; a late notice of a routine opens its form; a Discard during a Save; a send given up says so.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_keep_typed_reads.py
"""
from __future__ import annotations

from test_interface_app_card import PID
from test_interface_app_keep_typed import (CHAT, CREATE_WORDS, INSTRUCTIONS, KEPT_INSTRUCTIONS, LATE, OTHERS, PROFILE, ROUTINES_ROUTE, SAVED, drive)
from test_interface_blocks import needs_node

# a read answers with what was there when it was asked, and waits while `holdReads` holds; `failNext` makes the next read of a saved text fail
SNAP = r"""
let gate = null, failing = 0;
const holdReads = () => { let go; gate = new Promise((r) => { go = r; }); return async () => { gate = null; go(); await settle(); }; };
for (const name of ["profile", "instructions", "memories"]) {
  const read = api[name];
  if (!read) continue;
  api[name] = async (...a) => {
    const found = clone(await read(...a));
    if (failing) { failing -= 1; throw new ApiError(500, "refused", "read failed"); }
    if (gate) await gate;
    return found;
  };
}
const elsewhere = (words, sha) => { FILE[A] = { text: words, sha256: sha.repeat(64) }; };
const state = () => ({ field: value(profile()).trim(), note: said(CHANGED), mark: said("Not saved yet.") });
const old_ = "Profile of the first";
"""

NO_ANSWER = "No answer came. Your message may have arrived: look above before you send it again."

# a timer of a minute or more is kept, fired by the case, and seen cleared
TIMERS = r"""
const slow = [], cleared = [];
const realTimeout = globalThis.setTimeout, realClear = globalThis.clearTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => { if (ms < 60000) return realTimeout(fn, ms, ...rest); const t = { fn, ms }; slow.push(t); return t; };
globalThis.clearTimeout = (t) => { if (t && t.ms >= 60000) cleared.push(t.ms); else realClear(t); };
const conversation_ = [];
api.conversation = async () => ({ conversation: "project", messages: clone(conversation_) });
const giveUp = async () => { slow.shift().fn(); await settle(); };
const no_answer = () => chatText().includes("No answer came.");
"""

ROUTINE = OTHERS + f'const CREATE = "{CREATE_WORDS}";\n' + r"""
const disclosure = () => one("details.wb-blk-pl-new");
const unfold = async () => { one("summary", disclosure()).click(); disclosure().open = !disclosure().open; await settle(); };
const viewed = [];
Node.prototype.scrollIntoView = function () { viewed.push(this.textContent); };
"""


# --- the read that ends the wait --------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_file_put_back_after_a_save_is_noticed_by_the_read_after_the_answer(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
// taken, and put back before any read: every read after the answer holds what was there before the Save
api.profileSet = async (p, agent, text, base) => {
  calls.push(["profileSet", p, agent, text, base]);
  if (base !== FILE[p].sha256) throw new ApiError(409, "refused", "The file changed since you read it.");
  return { sha256: "f".repeat(64) };
};
type(profile(), "Saved words");
await press("Save"); await again();
const untouched = state();
type(profile(), "Saved words two");
const release = holdReads();
await press("Save");
type(profile(), "Saved words two and more");
await release(); await again();
const typed = state();
await press("Save"); await again();
console.log(JSON.stringify({ untouched, typed, file: FILE[A].text }));
""", extra=SAVED + SNAP)
    assert out["untouched"] == {"field": "Profile of the first", "note": False, "mark": False}, out
    assert out["typed"] == {"field": "Saved words two and more", "note": True, "mark": True} and out["file"] == "Profile of the first", out


@needs_node
def test_the_first_read_after_the_answer_ends_the_wait_with_anothers_text(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const real = api.profileSet;
let other = "e";
api.profileSet = async (...a) => { await real(...a); const sha256 = FILE[A].sha256; elsewhere("Theirs", other); return { sha256 }; };
type(profile(), "Mine"); profile().focus();
await press("Save");
const untouched = state();
other = "f";
type(profile(), "Second");
const release = holdReads();
button("Save", ".wb-blk-agd").click();
type(profile(), "Second and more");
await settle(); await release(); await again();
const typed = { ...state(), newer: newer() };
api.profileSet = real;
await press("Save"); await again();
const held = FILE[A].text;
await press("Save mine instead"); await again();
console.log(JSON.stringify({ untouched, typed, held, file: FILE[A].text.trim(), end: state() }));
""", extra=SAVED + SNAP)
    assert out["untouched"] == {"field": "Theirs", "note": False, "mark": False}, out
    assert out["typed"] == {"field": "Second and more", "note": True, "mark": True, "newer": ["Theirs"]}, out
    assert out["held"] == "Theirs" and out["file"] == "Second and more", out


@needs_node
def test_a_read_on_its_way_when_the_answer_came_does_not_end_the_wait_nor_does_a_failed_one(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "Saved words");
let release = holdReads();
app.state(); writeHook({ method: "POST" }); await settle();
gate = null;                       // the read of the old text stays held; the ones asked from now answer
failing = 1;
await press("Save");
const failed = state();
await release();
const stale = state();
await again();
console.log(JSON.stringify({ failed, stale, read: state() }));
""", extra=SAVED + SNAP)
    for name in ("failed", "stale", "read"):
        assert out[name] == {"field": "Saved words", "note": False, "mark": False}, (name, out)


@needs_node
def test_instructions_put_back_after_a_save_are_noticed(tmp_path):
    out = drive(tmp_path, INSTRUCTIONS, r"""
type(area(), "Saved words");
const real = api.instructionsSet;
api.instructionsSet = async (...a) => { await real(...a); const written = RULES[A].sha256; RULES[A] = { text: "Instructions of the first", sha256: "a".repeat(64) }; return { sha256: written }; };
const release = holdReads();
all("button").filter((b) => b.textContent === "Save").pop().click();
type(area(), "Saved words and more");
await settle(); await release(); await again();
const typed = { field: field(), note: words(CHANGED) };
await press_on("Save"); await again();
console.log(JSON.stringify({ typed, file: RULES[A].text }));
""", extra=KEPT_INSTRUCTIONS + SNAP)
    assert out == {"typed": {"field": "Saved words and more", "note": True}, "file": "Instructions of the first"}, out


@needs_node
def test_a_memory_put_back_after_a_save_is_noticed_without_a_hash_in_the_answer(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
let let_go;
api.memoryEdit = async () => { await new Promise((r) => { let_go = r; }); return { ok: true }; };     // taken, and put back before any read
await edit();
type(memoryField(), "Mine");
await saveMemory();
await tab("Now"); await tab("Profile");     // the screen closed the editor at the press; a drawing of the tab gives it back
type(memoryField(), "Mine and more");
let_go(); await settle(); await again();
console.log(JSON.stringify({ field: value(memoryField()), note: said(CHANGED), held: MEM[A][0].text }));
""", extra=SAVED + SNAP)
    assert out == {"field": "Mine and more", "note": True, "held": "Memory of the first"}, out


# --- a second Save before the read, and a Discard during a Save -----------------------------------------------------------------------------------


@needs_node
def test_the_refusal_of_a_second_save_sent_before_the_read_goes_with_the_read(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
type(profile(), "First");
const release = holdReads();
await press("Save");
type(profile(), "First and second");
await press("Save");
const refused_ = said("changed since you read it");
await release(); await again();
const read = { ...state(), why: said("changed since you read it") };
await press("Save"); await again();
console.log(JSON.stringify({ refused_, read, file: FILE[A].text.trim() }));
""", extra=SAVED + SNAP)
    assert out == {"refused_": True, "read": {"field": "First and second", "note": False, "mark": True, "why": False}, "file": "First and second"}, out


@needs_node
def test_a_second_save_refused_after_the_read_has_built_on_the_first_says_nothing(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const real = api.profileSet; let refuse_;
type(profile(), "First");
const release = holdReads();
await press("Save");
api.profileSet = () => new Promise((resolve, reject) => { refuse_ = reject; });
type(profile(), "First and second");
await press("Save");
await release(); await again();
refuse_(new ApiError(409, "refused", "The file changed since you read it.")); await settle();
console.log(JSON.stringify({ ...state(), why: said("changed since you read it") }));
""", extra=SAVED + SNAP)
    assert out == {"field": "First and second", "note": False, "mark": True, "why": False}, out


@needs_node
def test_a_discard_during_a_save_that_is_taken_ends_on_what_the_file_holds(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const real = api.profileSet; let let_go;
api.profileSet = async (...a) => { await new Promise((r) => { let_go = r; }); return real(...a); };
type(profile(), "Sent words"); await press("Save");
await press("Discard changes");
profile().focus();
let_go(); await settle(); await again();
const focused = state();
type(profile(), "Third words"); await press("Save");
await press("Discard changes");
type(profile(), "Typed after the discard");
let_go(); await settle(); await again();
console.log(JSON.stringify({ focused, typed: state(), file: FILE[A].text.trim() }));
""", extra=SAVED + SNAP)
    assert out["focused"] == {"field": "Sent words", "note": False, "mark": False}, out
    assert out["typed"] == {"field": "Typed after the discard", "note": False, "mark": True} and out["file"] == "Third words", out


@needs_node
def test_save_mine_instead_moves_the_kept_hash_only_when_pressed(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "Mine"); await gone();
elsewhere("Theirs", "c"); await prof(); await again();
type(profile(), "Mine still"); await gone(); await prof();
await press("Save"); await again();
const plain = sent("profileSet").pop()[4][0];
await press("Save mine instead"); await again();
console.log(JSON.stringify({ plain, mine: sent("profileSet").pop()[4][0] }));
""", extra=SAVED + SNAP)
    assert out == {"plain": "a", "mine": "c"}, out


@needs_node
def test_the_refusal_of_a_second_save_stays_when_the_read_holds_anothers_text(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const real = api.profileSet;
api.profileSet = async (...a) => { const got = await real(...a); const sha256 = FILE[A].sha256; elsewhere("Theirs", "e"); api.profileSet = real; return { sha256 }; };
type(profile(), "First");
const release = holdReads();                 // the read after the answer holds another's text
await press("Save");
type(profile(), "First and second");
await press("Save");
await release(); await again();
console.log(JSON.stringify({ ...state(), why: said("changed since you read it") }));
""", extra=SAVED + SNAP)
    assert out == {"field": "First and second", "note": True, "mark": True, "why": True}, out


@needs_node
def test_a_save_mine_instead_that_fails_leaves_the_kept_hash_where_it_was(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile"); type(profile(), "Mine"); await gone();
elsewhere("Theirs", "c"); await prof(); await again();
api.profileSet = async () => { throw new ApiError(500, "refused", "no disk"); };
await press("Save mine instead"); await again();
console.log(JSON.stringify(state()));
""", extra=SAVED + SNAP)
    assert out == {"field": "Mine", "note": True, "mark": True}, out


@needs_node
def test_the_field_is_described_by_no_note_that_is_gone(tmp_path):
    out = drive(tmp_path, PROFILE, r"""
await tab("Profile");
const ids = () => (profile().attrs["aria-describedby"] || "").split(" ").filter(Boolean);
for (const words of ["one", "two", "three"]) { type(profile(), words); await again(); }
await tab("Now"); await tab("Profile"); await again();
const typed = ids().map((id) => Boolean(one(`#${id}`)));
await press("Discard changes"); await again();
console.log(JSON.stringify({ typed, after: ids() }));
""", extra=SAVED)
    assert out == {"typed": [True], "after": []}, out


# --- a new routine --------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_open_on_the_late_notice_of_a_routine_shows_its_form_and_the_sentence(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
const rest = disclosure().open === true;
let end;
api.routineCreate = () => new Promise((resolve, reject) => { end = reject; });
await unfold(); await again();
const kept_open = disclosure().open === true;
fill(MINE); await press_on(CREATE);
await gone();
end(new ApiError(409, "refused", "REFUSAL OF THE ROUTINE")); await settle();
viewed.length = 0;
all("button", one(".wb-blk-toast-term")).find((b) => b.textContent === "Open").click(); await settle(); await settle();
console.log(JSON.stringify({ rest, kept_open, open: disclosure().open === true, seen: viewed.some((t) => t.includes("REFUSAL OF THE ROUTINE")) }));
""", extra=ROUTINE)
    assert out == {"rest": False, "kept_open": True, "open": True, "seen": True}, out


@needs_node
def test_a_routine_created_while_away_is_said_in_its_own_project_in_an_open_form(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
let done;
api.routineCreate = () => new Promise((r) => { done = r; });
fill(MINE); await press_on(CREATE);
await gone(); done({}); await settle();
viewed.length = 0;
await routines_(B);
const other = { said: words("Created as a draft"), open: disclosure().open === true };
await routines_();
console.log(JSON.stringify({ other, own: { said: words("Created as a draft"), open: disclosure().open === true, seen: viewed.some((t) => t.includes("Created as a draft")) } }));
""", extra=ROUTINE)
    assert out == {"other": {"said": False, "open": False}, "own": {"said": True, "open": True, "seen": True}}, out


@needs_node
def test_a_routine_created_after_the_project_changed_under_the_panel_is_not_said_there(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
let done;
api.routineCreate = () => new Promise((r) => { done = r; });
fill(MINE); await press_on(CREATE);
await routines_(B);
done({}); await settle();
console.log(JSON.stringify({ said: words("Created as a draft") }));
""", extra=ROUTINE)
    assert out == {"said": False}, out


@needs_node
def test_a_refusal_that_arrives_in_a_folded_form_opens_it_and_comes_into_view(tmp_path):
    out = drive(tmp_path, ROUTINES_ROUTE, r"""
let end;
api.routineCreate = () => new Promise((resolve, reject) => { end = reject; });
await unfold();
fill(MINE); await press_on(CREATE);
await unfold();
const folded = disclosure().open === true;
viewed.length = 0;
end(new ApiError(409, "refused", "REFUSAL OF THE ROUTINE")); await settle();
console.log(JSON.stringify({ folded, open: disclosure().open === true, seen: viewed.some((t) => t.includes("REFUSAL OF THE ROUTINE")) }));
""", extra=ROUTINE)
    assert out == {"folded": False, "open": True, "seen": True}, out


# --- a send given up ------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_send_given_up_says_so_until_the_next_send_or_edit_or_the_line_is_seen(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat"); type(composer(), "One"); await sendLine(); await giveUp();
const said_ = chatText().includes(SENTENCE);
await gone(); await chat();
const reopened = no_answer();
type(composer(), "One more"); await settle();
const edited = no_answer();
await sendLine(); await giveUp();
await sendLine();
const sent_again = no_answer();
await giveUp();
conversation_.push({ id: 7, author: "person", text: "One more", created_at: "2026-01-01T10:00:00Z" });
writeHook({ method: "POST" }); await settle();
console.log(JSON.stringify({ said_, reopened, edited, sent_again, seen: no_answer(), field: value(composer()) }));
""", extra=TIMERS + f'const SENTENCE = "{NO_ANSWER}";\n')
    assert out == {"said_": True, "reopened": True, "edited": False, "sent_again": False, "seen": False, "field": "One more"}, out


@needs_node
def test_an_answer_clears_the_timer_of_its_send(tmp_path):
    out = drive(tmp_path, CHAT, r"""
await tab("Chat"); type(composer(), "One"); await sendLine(); await answer();
type(composer(), "Two"); await sendLine(); await fail(409, "WHY");
console.log(JSON.stringify({ cleared }));
""", extra=TIMERS)
    assert out == {"cleared": [60000, 60000]}, out
