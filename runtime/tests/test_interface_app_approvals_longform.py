"""The exact-content guards of the long-form panel (package C-7 of the new interface; the plan's section 7.3, paths 3 and 7): a write bound to a hash
sends the hash the service gave with the content the page drew, never one read at the click (AGENTS.md principle 11; connections-control REQ-39,
REQ-88).

Path 3, the routines' approval: "Approve this content" sends the sha256 of the `routines` answer whose preview was drawn (the block's `onApprove(name)`
carries none, so the mount keeps the drawn answer's), and a changed preview refuses: content the service changed after the drawing is refused by the
service with the drawn hash, and a newer answer the page read but has not drawn yet sends nothing. The routine's own consent sends the sha256 the
page computes of the warning text it drew. A preview whose hash is missing offers no approval.

Path 7, the instructions: a Save sends the base sha256 read with the text drawn, also when a later read brought another file while the person typed
(the service then refuses, and the person's text stays with the reason); a file that was not there sends the word `none`.

Each path is checked against a planted copy of the mount that reads the hash at the click: the same scenario fails it, so the guard has teeth. No hash
is drawn in either form (decision 31). Offline: Node, the kit's fake document, the real read cache over a fake client (the harness of
`test_interface_app_longform.py`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_approvals_longform.py
"""
from __future__ import annotations

import json
import re

import pytest

from test_interface_app_longform import HASH_A, HASH_B, JS_APP, MOUNT, PID, ROUTINES, WARNING_SHA, instructions_answer, node, preview_of, state_of
from test_interface_blocks import INTERFACE, needs_node

# The two ways a mount could read the hash at the click instead of keeping the drawn one, planted in a copy of the mount.
APPROVE_LINE = "await ctx.api.routineApprove(p, shown.id, shown.sha256, shown.language);"
APPROVE_PLANT = "const fresh = await ctx.api.routines(p, { id: shown.id }); await ctx.api.routineApprove(p, shown.id, fresh.approve.sha256, shown.language);"
BASE_LINE = "const base = model.instructionsBase(ins.answer);"
BASE_PLANT = "const base = model.instructionsBase(await ctx.api.instructions(p));"


def planted(tmp_path, line: str, plant: str):
    """A copy of the mount, outside the repository, with `line` replaced by `plant` and its imports pointed at the real modules."""
    source = MOUNT.read_text(encoding="utf-8")
    assert source.count(line) == 1, f"the mount holds the line the plant replaces: {line}"
    source = source.replace(line, plant)
    source = re.sub(r'from "\.\./\.\./', f'from "{(INTERFACE / "js").as_uri()}/', source)
    source = re.sub(r'from "\.\./', f'from "{JS_APP.as_uri()}/', source)
    source = re.sub(r'from "\./', f'from "{(JS_APP / "mount").as_uri()}/', source)
    target = tmp_path / "planted" / "longform.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return target


# --- path 3: the routines' approval -------------------------------------------------------------------------------------------------------------

APPROVE = r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const drawnText = textOf(panel().querySelector(".wb-blk-pl-preview"));
// the service's content moves after the drawing; the page has not read it again
S.answers.routine["1"] = @MOVED@;
const start = calls.length;
press(panel().querySelector(".wb-blk-pl-preview"), "Approve this content");
await settle();
// the reads made between the click and the approval it sent (a read after the answer is the panel's own)
const until = calls.findIndex((c, i) => i >= start && c[0] === "routineApprove");
const readAtClick = calls.slice(start, until < 0 ? calls.length : until).filter((c) => c[0] === "routines").length;
const first = { sent: sent("routineApprove"), readAtClick, line: textOf(rowOf(panel(), "morning")) };
// the read after the refusal draws the new content; approving it sends its hash
const box = panel().querySelector(".wb-blk-pl-preview");
const second = { preview: textOf(box) };
if (box) {
  press(box, "Approve this content");
  await settle();
}
second.sent = sent("routineApprove").slice(1);
console.log(JSON.stringify({ drawnText, first, second }));
"""


def approve_scenario(tmp_path, mount_path=MOUNT) -> dict:
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A)})
    return node(tmp_path, scenario, APPROVE.replace("@MOVED@", json.dumps(preview_of(ROUTINES[0], HASH_B))), mount_path)


def check_approve(out: dict) -> None:
    assert HASH_A not in out["drawnText"] and HASH_A[:12] not in out["drawnText"], "the content's hash is never drawn (decision 31)"
    assert out["first"]["sent"] == [[PID, 1, HASH_A, None]], "Approve sends the hash of the preview drawn, never the one the service holds at the click"
    assert out["first"]["readAtClick"] == 0, "nothing is read at the click"
    assert "nothing was approved" in out["first"]["line"], "the service refuses the drawn hash of content it changed, and the refusal is drawn"
    assert out["second"]["sent"] == [[PID, 1, HASH_B, None]], "once the new content is drawn, its approval sends its hash"


@needs_node
def test_path_3_approve_sends_the_hash_of_the_preview_drawn_and_a_changed_preview_refuses(tmp_path):
    check_approve(approve_scenario(tmp_path))


@needs_node
def test_path_3_a_mount_that_reads_the_hash_at_the_click_fails_the_guard(tmp_path):
    out = approve_scenario(tmp_path, planted(tmp_path, APPROVE_LINE, APPROVE_PLANT))
    with pytest.raises(AssertionError):
        check_approve(out)
    assert out["first"]["sent"] == [[PID, 1, HASH_B, None]], "the planted mount approved content the person never saw: the guard caught it"


@needs_node
def test_path_3_a_newer_answer_not_drawn_yet_sends_nothing(tmp_path):
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A)})
    out = node(tmp_path, scenario, r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const button = named(panel().querySelector(".wb-blk-pl-preview"), "Approve this content")[0];
// the cache reads the new content, and the page is not drawn again before the click
hold = true;
S.answers.routine["1"] = @MOVED@;
await reads.reload("write");
await settle();
button.click();
await settle();
const held = { sent: sent("routineApprove"), line: textOf(rowOf(panel(), "morning")), changed: CHANGED };
hold = false;
m.update(ctx());
await settle();
press(panel().querySelector(".wb-blk-pl-preview"), "Approve this content");
await settle();
console.log(JSON.stringify({ held, after: sent("routineApprove") }));
""".replace("@MOVED@", json.dumps(preview_of(ROUTINES[0], HASH_B))))
    assert out["held"]["sent"] == [] and out["held"]["changed"] in out["held"]["line"], "content read and not drawn is not approved, and the line says why"
    assert out["after"] == [[PID, 1, HASH_B, None]], "drawn, it is approved by its own hash"


@needs_node
def test_path_3_the_routines_consent_sends_the_warning_hash_given_with_the_warning_drawn_and_no_hash_offers_no_approval(tmp_path):
    consent = preview_of(ROUTINES[0], HASH_A, consent=True)
    out = node(tmp_path, state_of(tmp_path, "routines", routine={"1": consent}), r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
S.answers.routine["1"].approve.warning_sha256 = "e".repeat(64);      // the service's answer moves; the page has not read it
press(panel().querySelector(".wb-blk-pl-preview"), "Give this routine's consent");
await waitFor(() => sent("routineChange").length === 1, () => calls);      // the mount hashes the warning first
await settle();
const consent = sent("routineChange");
m.dispose();
S.answers.routine["1"] = @EMPTY@;
m = mount(ctx());
await settle();
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
console.log(JSON.stringify({ consent, preview: Boolean(panel().querySelector(".wb-blk-pl-preview")), approve: named(panel(), "Approve this content").length,
  approved: sent("routineApprove").length }));
""".replace("@EMPTY@", json.dumps(preview_of(ROUTINES[0], ""))))
    assert out["consent"] == [[PID, 1, {"consent": True, "warning_sha256": WARNING_SHA}]], "the consent covers the warning drawn, by the hash of its text"
    assert out["preview"] is False and out["approve"] == 0 and out["approved"] == 0, "a preview with no hash draws no approval and sends none"


# --- path 3: the language the routine's preview showed ---------------------------------------------------------------------------------------------

LANGUAGE_PLANT = ("const read = rt.preview.state().value.content.language; "
                  "await ctx.api.routineApprove(p, shown.id, shown.sha256, typeof read === \"string\" && read ? read : null);")


def spoken(language) -> dict:
    """The preview of the first routine, its content with `language` (None: no key), the hash kept."""
    answer = json.loads(json.dumps(preview_of(ROUTINES[0], HASH_A)))
    if language is not None:
        answer["content"]["language"] = language
    return answer


def language_scenario(tmp_path, drawn, later, mount_path=MOUNT) -> dict:
    """Draw the preview of `drawn`; the cache then reads `later` and the page is not drawn again before the press."""
    scenario = state_of(tmp_path, "routines", routine={"1": spoken(drawn)})
    return node(tmp_path, scenario, r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const box = panel().querySelector(".wb-blk-pl-preview");
const terms = [...box.walk()].filter((n) => n.tagName === "DT").map((n) => n.textContent);
const values = [...box.walk()].filter((n) => n.tagName === "DD").map((n) => n.textContent);
const line = terms.indexOf("Language") < 0 ? null : values[terms.indexOf("Language")];
const button = named(box, "Approve this content")[0];
hold = true;
S.answers.routine["1"] = @LATER@;
await reads.reload("write");
await settle();
button.click();
await settle();
console.log(JSON.stringify({ line, sent: sent("routineApprove") }));
""".replace("@LATER@", json.dumps(spoken(later))), mount_path)


@needs_node
@pytest.mark.parametrize("drawn, later, shown", [("pt-BR", "pt-BR", "pt-BR"), ("pt-BR", "es", "pt-BR"), (None, "es", None), (5, "es", None), ("", "es", None)],
                         ids=["drawn", "changed-after", "arrived-after", "not-a-string", "empty"])
def test_path_3_approve_sends_the_language_of_the_answer_drawn(tmp_path, drawn, later, shown):
    out = language_scenario(tmp_path, drawn, later)
    assert out["line"] == shown, "the language line is the drawn answer's, and there is none for a language that is not a non-empty string"
    assert out["sent"] == [[PID, 1, HASH_A, shown]], "the hash and the language sent are both the drawn ones"


@needs_node
def test_path_3_a_mount_that_reads_the_language_at_the_click_fails_the_guard(tmp_path):
    out = language_scenario(tmp_path, "pt-BR", "es", planted(tmp_path, APPROVE_LINE, LANGUAGE_PLANT))
    assert out["line"] == "pt-BR" and out["sent"] == [[PID, 1, HASH_A, "es"]], "the planted mount said it showed a language nobody saw: the case above catches it"


# --- path 3: a preview whose content changed while it was open ----------------------------------------------------------------------------------

CHANGED_WHILE_OPEN = "The content changed. Read it again before you approve."


@needs_node
def test_path_3_a_preview_redrawn_with_other_content_says_so_until_it_is_closed_or_opened_again(tmp_path):
    same = preview_of(ROUTINES[0], HASH_A)
    same["model_word"] = "example-model-redrawn"       # drawn again, the same content hash
    other = preview_of(ROUTINES[0], HASH_B)
    out = node(tmp_path, state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A)}), r"""
const box = () => panel().querySelector(".wb-blk-pl-preview");
const look = () => {
  const lines = [...box().walk()].filter((n) => n.attrs.role === "status");
  return { lines: lines.map((n) => n.textContent), top: lines.length === 1 && box().children[0] === lines[0], text: textOf(box()) };
};
const read = async (answer) => { S.answers.routine["1"] = answer; await reads.reload("write"); await settle(); };
const open = async () => { press(rowOf(panel(), "morning"), "Review and approve"); await settle(); };
const out = {};
await open();
out.opened = look();
await read(@SAME@);
out.same = look();
await read(@OTHER@);
out.other = look();
await read({ ...@OTHER@, model_word: "example-model-again" });
out.after = look();
press(box(), "Approve this content");
await settle();
out.sent = sent("routineApprove");
await open();
await read(@FIRST@);
await read(@OTHER@);
press(box(), "Close");
await settle();
await open();
out.reopened = look();
await read(@FIRST@);
out.changedAgain = look();
await open();
out.openedAgain = look();
console.log(JSON.stringify(out));
""".replace("@SAME@", json.dumps(same)).replace("@OTHER@", json.dumps(other)).replace("@FIRST@", json.dumps(preview_of(ROUTINES[0], HASH_A))))
    assert out["opened"]["lines"] == [] and out["same"]["lines"] == [], "nothing is said when the preview opens, nor when the same content is drawn again"
    assert "example-model-redrawn" in out["same"]["text"], "it was drawn again"
    for key in ("other", "after"):
        assert out[key]["lines"] == [CHANGED_WHILE_OPEN] and out[key]["top"], f"{key}: one line, at the top of the preview, for the person to read"
    assert out["sent"] == [[PID, 1, HASH_B, None]], "the approval sends what is drawn"
    assert out["reopened"]["lines"] == [], "closed and opened again, the line is gone"
    assert out["changedAgain"]["lines"] == [CHANGED_WHILE_OPEN] and out["openedAgain"]["lines"] == [], "opened again with the preview open, it is gone too"


# The keyboard: Enter presses what holds the focus (a button's click; the line, a `div`, has none).
KEYS = r"""
const box = () => panel().querySelector(".wb-blk-pl-preview");
const lineOf = () => (box() ? box().querySelector("[role=status]") : null);
const on = () => {
  const a = document.activeElement;
  return a && a === lineOf() ? "the line" : a ? `${a.tagName} ${a.textContent}` : null;
};
const enter = async () => { document.activeElement.click(); await settle(); };
const read = async (answer) => { S.answers.routine["1"] = answer; await reads.reload("write"); await settle(); };
const open = async () => { press(rowOf(panel(), "morning"), "Review and approve"); await settle(); };
const scrolled = [];
FakeNode.prototype.scrollIntoView = function () { scrolled.push(this.attrs.role || this.tagName); };
const out = {};
"""


def keys(tmp_path, first: dict, body: str, **answers) -> dict:
    scenario = state_of(tmp_path, "routines", routine={"1": first}, **answers)
    script = 'import { FakeNode } from "@FAKE@";\n' + KEYS + body + "\nconsole.log(JSON.stringify(out));\n"
    for name, value in (("@A@", preview_of(ROUTINES[0], HASH_A)), ("@B@", preview_of(ROUTINES[0], HASH_B))):
        script = script.replace(name, json.dumps(value))
    return node(tmp_path, scenario, script)


@needs_node
def test_path_3_a_second_enter_after_the_consent_approves_nothing(tmp_path):
    out = keys(tmp_path, preview_of(ROUTINES[0], HASH_A, consent=True), r"""
await open();
named(box(), "Give this routine's consent")[0].focus();
S.answers.routine["1"] = @B@;      // what the service gives once the consent is written
await enter();
await waitFor(() => sent("routineChange").length === 1, () => calls);      // the mount hashes the warning first
await settle();
out.focus = on();
await enter();
out.approved = sent("routineApprove");
""")
    assert out["approved"] == [], "the content the consent made was not read: a second Enter approves nothing"
    assert out["focus"] == "the line"


@needs_node
def test_path_3_each_change_of_an_open_preview_takes_the_focus_to_the_line_and_the_same_content_does_not(tmp_path):
    out = keys(tmp_path, preview_of(ROUTINES[0], HASH_A), r"""
await open();
const approveButton = () => named(box(), "Approve this content")[0];
approveButton().focus();
await read({ ...@A@, model_word: "example-model-redrawn" });
out.same = on();
await read(@B@);
out.first = on();
await enter();
out.sent = sent("routineApprove");
approveButton().focus();
await read(@A@);
out.second = on();
await read({ ...@A@, model_word: "example-model-again" });
out.kept = on();
""")
    assert out["same"] == "BUTTON Approve this content", "the same content drawn again leaves the focus where it was"
    assert out["first"] == "the line" and out["sent"] == [], "somebody else changed the content: Enter approves nothing"
    assert out["second"] == "the line", "a second change says so again"
    assert out["kept"] == "the line"


@needs_node
def test_path_3_a_change_does_not_steal_the_focus_from_elsewhere_and_brings_the_line_into_view(tmp_path):
    out = keys(tmp_path, preview_of(ROUTINES[0], HASH_A), r"""
await open();
named(rowOf(panel(), "morning"), "Cancel")[0].focus();
await read(@B@);
out.row = on();
out.rowScrolled = scrolled.splice(0);
const name = [...panel().querySelector("details").walk()].find((n) => n.tagName === "INPUT");
name.focus();
await read(@A@);
out.field = document.activeElement === name;
out.fieldScrolled = scrolled.splice(0);
await read({ ...@A@, model_word: "example-model-redrawn" });
out.sameScrolled = scrolled.splice(0);
""")
    assert out["row"] == "BUTTON Cancel" and out["field"] is True, "the focus stays where the person put it"
    assert out["rowScrolled"] == ["status"] and out["fieldScrolled"] == ["status"], "and the line is brought into view, at each change"
    assert out["sameScrolled"] == []


@needs_node
def test_path_3_a_preview_that_comes_back_with_other_content_after_an_answer_that_could_not_be_read_says_so(tmp_path):
    out = keys(tmp_path, preview_of(ROUTINES[0], HASH_A), r"""
const gap = { ...@A@, approve: undefined };      // the service could not work out what an approval covers
const lines = () => (lineOf() ? 1 : 0);
await open();
await read(gap);
out.gone = box() === null;
await read(@A@);
out.sameBack = lines();
await read(gap);
await read(@B@);
out.otherBack = lines();
await open();
out.opened = lines();
await read(gap);
press(rowOf(panel(), "morning"), "Review and approve");
await read(@A@);
out.openedInTheGap = lines();
""")
    assert out == {"gone": True, "sameBack": 0, "otherBack": 1, "opened": 0, "openedInTheGap": 0}


CONSENT_LINE = "act(name, async () => ctx.api.routineChange(p, shown.id, { consent: true, warning_sha256: await sha256Hex(warning, subtle) }));"
CONSENT_PLANT = ("act(name, async () => { const fresh = await ctx.api.routines(p, { id: shown.id }); "
                 "return ctx.api.routineChange(p, shown.id, { consent: true, warning_sha256: fresh.approve.warning_sha256 }); });")
GIVEN_ELSE = r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
press(panel().querySelector(".wb-blk-pl-preview"), "Give this routine's consent");
await waitFor(() => sent("routineChange").length === 1, () => calls);      // the mount hashes the warning first
await settle();
console.log(JSON.stringify({ consent: sent("routineChange") }));
"""


@needs_node
def test_path_3_the_routines_consent_hashes_the_text_it_drew_never_the_hash_the_answer_gives(tmp_path):
    given = preview_of(ROUTINES[0], HASH_A, consent=True)
    given["approve"]["warning_sha256"] = "d" * 64          # the answer's hash is not the hash of the warning it carries
    scenario = state_of(tmp_path, "routines", routine={"1": given})
    out = node(tmp_path, scenario, GIVEN_ELSE)
    assert out["consent"] == [[PID, 1, {"consent": True, "warning_sha256": WARNING_SHA}]], "the hash is the drawn text's, computed by the page"
    plant = node(tmp_path, scenario, GIVEN_ELSE, mount_path=planted(tmp_path, CONSENT_LINE, CONSENT_PLANT))
    assert plant["consent"] != out["consent"], "a mount that sends the answer's hash fails the same scenario"


@needs_node
def test_path_3_without_crypto_subtle_the_routines_consent_sends_nothing_and_names_the_terminal(tmp_path):
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A, consent=True)})
    out = node(tmp_path, scenario, r"""
Object.defineProperty(globalThis, "crypto", { value: undefined, configurable: true });
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
press(panel().querySelector(".wb-blk-pl-preview"), "Give this routine's consent");
await settle();
console.log(JSON.stringify({ consent: sent("routineChange"), line: textOf(rowOf(panel(), "morning")), hash: NOT_HERE.hash }));
""")
    assert out["consent"] == [] and out["hash"] in out["line"] and "routine-change --consent" in out["line"]


@needs_node
def test_path_3_without_the_consent_group_the_routines_consent_sends_nothing(tmp_path):
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A, consent=True)},
                        allowed=["routine-approve", "routine-change", "routines", "flows"])
    out = node(tmp_path, scenario, r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
press(panel().querySelector(".wb-blk-pl-preview"), "Give this routine's consent");
await settle();
console.log(JSON.stringify({ consent: sent("routineChange"), line: textOf(rowOf(panel(), "morning")), said: NOT_HERE.consentGroup }));
""")
    assert out["consent"] == [] and out["said"] in out["line"]


# --- path 7: the instructions ---------------------------------------------------------------------------------------------------------------------

SAVE = r"""
const p = panel();
const drawnText = textOf(p);
type(p.querySelector("textarea"), "My own words.");
// the file changes on disk while the person types, and a reload reads it: the field keeps the person's text and its base
S.answers.instructions = @MOVED@;
await reads.reload("write");
await settle();
const start = calls.length;
press(panel(), "Save");
await settle();
const until = calls.findIndex((c, i) => i >= start && c[0] === "instructionsSet");
const readAtClick = calls.slice(start, until < 0 ? calls.length : until).filter((c) => c[0] === "instructions").length;
console.log(JSON.stringify({ drawnText, sent: sent("instructionsSet"), readAtClick,
  text: panel().querySelector("textarea").textContent, error: textOf(panel().querySelector(".wb-blk-pl-error")) }));
"""


def save_scenario(tmp_path, mount_path=MOUNT) -> tuple[dict, dict]:
    scenario = state_of(tmp_path, "instructions")
    moved = instructions_answer(tmp_path / "moved", "Someone else's words.\n")
    out = node(tmp_path, scenario, SAVE.replace("@MOVED@", json.dumps(moved)), mount_path)
    return out, {"drawn": scenario["answers"]["instructions"], "moved": moved}


def check_save(out: dict, answers: dict) -> None:
    drawn = answers["drawn"]
    assert drawn["sha256"] not in out["drawnText"] and drawn["sha256"][:12] not in out["drawnText"], "the file's hash is never drawn (decision 31)"
    assert out["sent"] == [[PID, "My own words.", drawn["sha256"]]], "Save sends the base read with the text drawn, never one read later"
    assert out["readAtClick"] == 0, "nothing is read at the click"
    assert out["text"] == "My own words." and "changed since you read it" in out["error"], "the service refuses; the text stays with the reason"


@needs_node
def test_path_7_save_sends_the_base_read_with_the_text_drawn(tmp_path):
    out, answers = save_scenario(tmp_path)
    check_save(out, answers)


@needs_node
def test_path_7_a_mount_that_reads_the_base_at_the_click_fails_the_guard(tmp_path):
    out, answers = save_scenario(tmp_path, planted(tmp_path, BASE_LINE, BASE_PLANT))
    with pytest.raises(AssertionError):
        check_save(out, answers)
    assert out["sent"] == [[PID, "My own words.", answers["moved"]["sha256"]]], "the planted mount overwrote a file the person never saw: the guard caught it"


@needs_node
def test_path_7_a_file_that_was_not_there_is_saved_on_the_word_none(tmp_path):
    out = node(tmp_path, state_of(tmp_path, "instructions", instructions=instructions_answer(tmp_path / "empty", None)), r"""
type(panel().querySelector("textarea"), "First words.");
press(panel(), "Save");
await settle();
console.log(JSON.stringify({ sent: sent("instructionsSet") }));
""")
    assert out["sent"] == [[PID, "First words.", "none"]]


@needs_node
def test_path_3_a_newer_answer_not_drawn_yet_sends_no_consent_and_says_why(tmp_path):
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A, consent=True)})
    out = node(tmp_path, scenario, r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const button = named(panel().querySelector(".wb-blk-pl-preview"), "Give this routine's consent")[0];
// the cache reads other content (another model), and the page is not drawn again before the click
hold = true;
S.answers.routine["1"] = @MOVED@;
await reads.reload("write");
await settle();
button.click();
await settle();
console.log(JSON.stringify({ consent: sent("routineChange"), line: textOf(rowOf(panel(), "morning")), changed: CHANGED }));
""".replace("@MOVED@", json.dumps(preview_of(ROUTINES[0], HASH_B, consent=True))))
    assert out["consent"] == [] and out["changed"] in out["line"], "a consent for content not drawn is not sent, and the line says why"


@needs_node
def test_path_3_once_the_consent_is_given_the_preview_draws_no_consent_press(tmp_path):
    scenario = state_of(tmp_path, "routines", routine={"1": preview_of(ROUTINES[0], HASH_A)})
    out = node(tmp_path, scenario, r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const pv = panel().querySelector(".wb-blk-pl-preview");
console.log(JSON.stringify({ consent: named(pv, "Give this routine's consent").length, approve: named(pv, "Approve this content").length }));
""")
    assert out["consent"] == 0 and out["approve"] == 1, "a preview that needs no consent draws none and keeps the approval"


@needs_node
def test_path_3_the_preview_draws_a_project_script_with_its_destinations_and_the_instructions_line(tmp_path):
    row = preview_of(ROUTINES[0], HASH_A)
    row["content"] = {**row["content"], "scripts": [{"script": "scripts/fetch.py", "sha256": "f" * 64, "destinations": ["api.example.com", "files.example.com"],
                                                       "lock_sha256": None, "image_definition": "x"}], "instructions": "9" * 64}
    out = node(tmp_path, state_of(tmp_path, "routines", routine={"1": row}), r"""
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
console.log(JSON.stringify({ text: textOf(panel().querySelector(".wb-blk-pl-preview")) }));
""")
    assert "Scripts" in out["text"] and "scripts/fetch.py (sends to api.example.com, files.example.com)" in out["text"], "the script and its destinations are drawn whole"
    assert "Standing instructions" in out["text"] and "f" * 64 not in out["text"] and "9" * 64 not in out["text"], "no hash of a part is drawn"
