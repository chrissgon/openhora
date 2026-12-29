"""Every panel of the page says its state (PAGE-STATES, #1511): one walk over the panels with each read held, refused, broken, not in the service, and of
a project that is marked or waits to be accepted. Then what the panel does with the focus and with Try again. The harness of test_interface_app_card.py; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_panel_states.py
"""
from __future__ import annotations

import json

import pytest

import test_interface_app_card as cards
import test_interface_app_chain as chain
import test_interface_app_detail as detail
from test_interface_app_reads import needs_node

# each panel's address and the words of its head, in the order the walk opens them
PANELS = {
    "/task/2": "Task 2", "/request/4": "Request #4", "/chain/1": "Messages of this chain", "/card/13": "Decision #13",
    "/object/instructions/project": "Instructions",
    "/object/held-files/project": "Held files", "/object/routines/project": "Routines", "/object/videos/project": "Videos",
    "/object/board/reception": "Reception", "/agent/planning": "Reception", "/control": "Control room", "/control/costs": "Control room",
    "/control/connections": "Control room", "/agent-decisions/2026-09-30": "Decisions agents took on", "/guide": "Setup guide",
}
BOARD, DAY = "/object/board/reception", "/agent-decisions/2026-09-30"
NEWER = "This needs a newer openhora service."
FAILED = "This could not be read."
WAITS = "This project's settings wait to be accepted. Until then its agents do not work."
CLOSED = "this project does not let the page read this"
SAID = "The settings of this project cannot be read. Nothing new starts in it until they are corrected."
INSIDE = ("internal error", "no such route", "/a/path", "accept-config", "[object")   # what no panel says
NOT_THERE = {"/task/2": "There is no task #2 in this project.", "/card/13": "There is no decision #13 in this project."}
# what an older service still lets two of them say
OLDER = {"/guide": ""}
ANSWERS = {
    "held": None,
    "refused": [403, "refused", CLOSED], "broke": [500, "internal", "internal error"], "absent": [404, "not_found", "no such route, project or file"],
    "gone": [409, "refused", "no task 2"], "waits": [412, "not_configured", "the configuration /a/path/runtime.json is not accepted"],
    "marked": [412, "not_configured", "/a/path/runtime.json is not valid JSON"],
    # what the store says of itself, and a status with no words: neither is the page's to draw
    "store": [409, "refused", "the store at /a/path/tasks.sqlite is at schema version 99: update the workbench"],
    "no-database": [412, "not_configured", "the store at /a/path/tasks.sqlite: no database: run init first"],
    "limited": [429, "usage", ""],
    "unknown": [404, "not_found", "no such project"],
}
NO_PROJECT = "The service has no such project."
ACCEPT = "openhora accept-config /a/path"      # the command the service gives with the 412 of settings that wait


def page(state: str, start: str = "", *, phone: bool = False) -> str:
    """The real shell with every read of the project in `state`, on a computer or a phone."""
    entry = {**cards.ENTRY, **({"problem": "settings", "message": SAID, "config": {"accepted": False}} if state == "marked" else {})}
    if state == "unknown":      # the address names a project the service's list does not hold
        entry = {**entry, "id": "ffffffffffff"}
    body = cards.app_prelude(f"#/p/{cards.PID}{start}", projects={"projects": [entry]})
    # every function of the client that is not a list of projects answers the same: the panels' reads are not listed here, so a new one is walked too
    body = body.replace("const root = document", "const ANSWER = " + json.dumps(ANSWERS[state] + [ACCEPT] if state == "waits" else ANSWERS[state]) + r""";
const NOW = { answer: ANSWER, asked: [], ok: {}, held: [] };
// the reads that are out, answered when a test says so: with what stands in `ok`, else with the failure that stands in `answer`
const free = () => { for (const read of NOW.held.splice(0)) { if (NOW.answer) read.no(new ApiError(...NOW.answer)); else if (read.name in NOW.ok) read.ok(clone(NOW.ok[read.name])); else NOW.held.push(read); } };
const KEPT = ["projects", "versions", "onAuthFailure", "onWrite", "tokenFile"];
const every = new Proxy(api, { get: (all, name) => (KEPT.includes(String(name)) || typeof name !== "string" ? all[name]
  : () => {
    NOW.asked.push(name);
    if (NOW.by && NOW.by[name]) return Promise.reject(new ApiError(...NOW.by[name]));
    if (NOW.answer) return Promise.reject(new ApiError(...NOW.answer));
    return name in NOW.ok ? Promise.resolve(clone(NOW.ok[name])) : new Promise((ok, no) => NOW.held.push({ name, ok, no }));
  }) });
const root = document""", 1).replace("api, token });", "api: every, token });", 1)
    assert "api: every" in body
    return (body.replace("const media = { matches: false", "const media = { matches: true", 1) if phone else body) + "app.start();\nawait settle();\n"


def walk(tmp_path, state: str, routes: list[str], phone: bool) -> dict:
    """What each panel draws, one opened after the other in one page."""
    return cards.node(tmp_path, page(state, phone=phone) + r"""
const out = {};
for (const route of """ + json.dumps(routes) + r""") {
  win.location.hash = `#/p/""" + cards.PID + r"""${route}`;
  await settle();
  const place = one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
  const shown = place && !place.hidden ? place : null;
  out[route] = shown ? { text: shown.textContent, again: all("button", shown).filter((b) => b.textContent === "Try again" && !b.hidden).length,
    loading: all(".wb-blk-loading", shown).length, status: all('[role="status"]', shown).length, sheet: place.attrs["aria-label"] || "" } : null;
}
console.log(JSON.stringify(out));
""")


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
@pytest.mark.parametrize("state", list(ANSWERS))
def test_every_panel_says_its_state_under_its_own_name(tmp_path, state, phone):
    routes = list(NOT_THERE) if state == "gone" else list(PANELS)
    seen = walk(tmp_path, state, routes, phone)
    for route in routes:
        panel = seen[route]
        assert panel, f"{route} draws nothing while its reads are {state}"
        text, where = panel["text"], f"{route}, {state}: {panel['text']!r}"
        assert PANELS[route] in text, where
        assert not phone or PANELS[route].lower() in panel["sheet"].lower(), f"the sheet has the name of what stood in it before: {panel['sheet']!r}, {where}"
        assert not [word for word in INSIDE if word in text], where
        assert panel["loading"] == (1 if state == "held" else 0), where
        if state == "held":
            assert "Loading" in text and not panel["again"] and panel["status"] == 1, where
        elif state in ("broke", "store", "no-database", "limited"):
            assert FAILED in text and panel["again"], where
        else:
            words = {"refused": CLOSED, "absent": NEWER, "gone": NOT_THERE.get(route), "waits": WAITS, "marked": SAID, "unknown": NO_PROJECT}[state]
            if state == "absent" and route in OLDER:
                assert OLDER[route] in text, where
                continue
            assert words in text, where
            assert state not in ("waits", "marked") or panel["status"] == 1, f"the note is told: {where}"
            assert not panel["again"], f"asking again changes nothing: {where}"


# a press on a control of the frame, as a person opens a panel: the focus is on it when the address changes
PRESSED = r"""
const opener = all("button", root).find((b) => !b.hidden);
opener.focus();
"""


@needs_node
def test_try_again_reads_again_and_the_focus_stays_in_the_panel(tmp_path):
    seen = cards.node(tmp_path, page("broke") + PRESSED + r"""
win.location.hash = `#/p/""" + cards.PID + r"""/task/2`;
await settle();
const place = one(".wb-scr-overlay");
const at = () => place.contains(document.activeElement);
const out = { opened: at(), before: NOW.asked.filter((name) => name === "task").length };
NOW.answer = [403, "refused", "this project does not let the page read this"];
const again = all("button", place).find((b) => b.textContent === "Try again");
again.focus();
again.click();
await settle();
console.log(JSON.stringify({ ...out, after: NOW.asked.filter((name) => name === "task").length, text: place.textContent, kept: at() }));
""")
    assert seen["opened"], "a panel a press opened and that says why it cannot be drawn takes the focus"
    assert seen["after"] == seen["before"] + 1, seen
    assert CLOSED in seen["text"] and FAILED not in seen["text"], seen
    assert seen["kept"], "the button that was pressed is gone, and the focus stays in the panel"


@needs_node
def test_a_loading_panel_takes_no_focus_and_its_close_gives_it_back(tmp_path):
    seen = cards.node(tmp_path, page("held") + PRESSED + r"""
win.location.hash = `#/p/""" + cards.PID + r"""/task/2`;
await settle();
const place = one(".wb-scr-overlay");
const out = { kept: document.activeElement === opener };
const close = all("button", place).find((b) => b.attrs["aria-label"] === "Close");
close.focus();
close.click();
await settle();
console.log(JSON.stringify({ ...out, open: !place.hidden && place.textContent.includes("Task 2"), back: document.activeElement === opener }));
""")
    assert seen == {"kept": True, "open": False, "back": True}


def test_the_sentence_of_a_failed_read_is_written_in_one_place():
    """The maintainer may word it again: one line changes it everywhere the page draws it."""
    held = {path.relative_to(cards.INTERFACE / "js").as_posix(): path.read_text(encoding="utf-8") for path in (cards.INTERFACE / "js").rglob("*.js")}
    assert [name for name, text in sorted(held.items()) if f'"{FAILED}"' in text] == ["format.js"]
    assert not [name for name, text in held.items() if "The read failed." in text]


# --- after review 1 ----------------------------------------------------------------------------------------------------------------------

TASK_ID = detail.TASK["task"]["id"]
REQUEST = next(r for r in detail.STATUS["requests"] if r["tasks"])["id"]
INSTRUCTIONS = {"present": True, "sha256": "a" * 64, "text": "Bake less.\n", "path": "INSTRUCTIONS.md", "characters": 11, "cap": 4000, "problem": None}

# what the reads answer once they answer, and the helpers of the tests below
KIT = r"""
const READY = { status: """ + json.dumps(detail.STATUS) + r""", task: """ + json.dumps(detail.TASK) + r""", agents: """ + json.dumps(detail.AGENTS) + r""",
  instructions: """ + json.dumps(INSTRUCTIONS) + r""", clock: { day_start: "2026-09-30T00:00:00Z", day_end: "2026-10-01T00:00:00Z", offset_minutes: 0 } };
const go = async (tail) => { win.location.hash = `#/p/""" + cards.PID + r"""${tail}`; await settle(); };
const desk = () => one(".wb-scr-overlay");
const button = (label, node = desk()) => all("button", node).find((b) => b.textContent === label);
const closeOf = (node = desk()) => all("button", node).find((b) => b.attrs["aria-label"] === "Close");
const at = () => document.activeElement;
const answer = async (with_) => { NOW.answer = with_; NOW.ok = with_ ? {} : READY; free(); await settle(); };
// a reload waits for the one before it: the reads still out are answered first, as the service's would be (the chrome's too, so with a failure)
const reload = async () => {
  const stands = NOW.answer;
  NOW.answer = stands || [500, "internal", "internal error"];
  for (const read of NOW.held.splice(0)) read.no(new ApiError(...NOW.answer));
  NOW.answer = stands;
  await settle(); writeHook({ method: "POST" }); await settle();
};
const markedNow = async () => { ANSWERS.projects = { projects: [{ ...ANSWERS.projects.projects[0], problem: "settings", message: """ + json.dumps(SAID) + r""",
  config: { accepted: false } }] }; NOW.answer = ["""+ json.dumps(412) + r""", "not_configured", "/a/path/runtime.json is not valid JSON"]; await reload(); };
const elsewhere = () => all("button", root).filter((b) => !b.hidden && b !== opener && !desk().contains(b))[0];
"""


def scene(tmp_path, state: str, body: str, *, start: str = "", phone: bool = False) -> dict:
    return cards.node(tmp_path, page(state, start, phone=phone) + KIT + body)


def model_of(tmp_path, body: str) -> dict:
    return cards.node(tmp_path, 'import { panelStateOf, failureOf } from "@JS@/app/models/panel-state.js";\n' + body)


@needs_node
def test_only_a_403_has_the_services_own_sentence_drawn(tmp_path):
    seen = model_of(tmp_path, r"""
const drawn = [];
for (let status = 400; status < 600; status++) {
  if (status > 429 && status < 500) continue;
  if (status === 403) continue;
  for (const gone of ["", "There is no task #2 in this project."]) {
    for (const next of [null, "openhora accept-config /a/path"]) {
      const state = failureOf({ status, word: "refused", message: "the store at /a/path/tasks.sqlite", next }, gone);
      if (state.text.includes("/a/path")) drawn.push(`${status} ${gone}`);
    }
  }
}
console.log(JSON.stringify({ drawn, said: failureOf({ status: 403, word: "refused", message: "not from this device" }) }));
""")
    assert seen["drawn"] == []
    assert seen["said"] == {"kind": "refused", "text": "not from this device", "retry": False}


@needs_node
def test_a_412_is_about_acceptance_only_when_the_settings_wait(tmp_path):
    seen = model_of(tmp_path, r"""
const read = (error) => ({ value: undefined, error, loaded: true });
const kept = { value: { tasks: [] }, error: null, loaded: true };
const no = { status: 412, word: "not_configured", message: "no database", next: null };
const accepted = { state: "not-accepted", accepted: true, message: "no database" };
const waits = { state: "not-accepted", message: null };
const ready = { state: "ready", message: null };       // no read of the chrome was refused: only the panel's own
console.log(JSON.stringify({
  accepted: panelStateOf(accepted, [read(no)]), own: panelStateOf(ready, [read(no)]), loading: panelStateOf(accepted, [{ value: undefined, error: null, loaded: false }]),
  waits: panelStateOf(waits, [read(no)]), command: panelStateOf(accepted, [read({ ...no, next: "openhora accept-config /a/path" })]),
  kept: panelStateOf(waits, [kept]),
  gone: panelStateOf({ state: "ready" }, [{ value: { id: 1 }, error: { status: 404, word: "not_found", message: "no such task" }, loaded: true }], { gone: "Gone." }),
}));
""")
    assert seen["accepted"] == {"kind": "failed", "text": FAILED, "retry": True}
    assert seen["own"] == seen["accepted"], "a 412 of the panel's own read in a project that is ready"
    assert seen["loading"]["kind"] == "loading"
    assert seen["waits"]["text"] == WAITS and seen["command"]["text"] == WAITS
    assert seen["kept"] is None, "settings that wait to be accepted leave what was read where it is"
    assert seen["gone"] == {"kind": "gone", "text": "Gone.", "retry": False}, "a 404 after an answer: the thing is gone"


@needs_node
def test_the_shell_tells_a_412_of_an_accepted_project_from_settings_that_wait(tmp_path):
    seen = cards.node(tmp_path, r"""
import { serviceStateOf } from "@JS@/app/main.js";
const of = (accepted, error) => serviceStateOf({ route: { project: "p" }, failure: null, errors: [error],
  list: { value: { projects: [{ id: "p", config: { accepted } }] }, error: null, loaded: true } });
const no = { status: 412, word: "not_configured", message: "no database", next: null };
console.log(JSON.stringify([of(true, no), of(false, no), of(true, { ...no, next: "openhora accept-config /a/path" })]));
""")
    assert [bool(state.get("accepted")) for state in seen] == [True, False, False]


@needs_node
def test_close_gives_the_focus_back_to_what_opened_the_request(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/request/""" + str(REQUEST) + r"""");
await answer(null);
closeOf().focus(); closeOf().click(); await settle();
console.log(JSON.stringify({ back: at() === opener, open: !desk().hidden }));
""")
    assert seen == {"back": True, "open": False}


@needs_node
@pytest.mark.parametrize("tail", ["/task/2", "/object/instructions/project", "/request/" + str(REQUEST), BOARD], ids=["task", "instructions", "request", "board"])
def test_the_focus_is_never_taken_from_who_stands_elsewhere(tmp_path, tail):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go(""" + json.dumps(tail) + r""");
const other = elsewhere();
other.focus();
await answer([500, "internal", "internal error"]);
const out = { failed: at() === other, text: desk().textContent.includes("could not be read") };
button("Try again").click();
other.focus();
NOW.ok = READY; NOW.answer = null; free(); await reload();
console.log(JSON.stringify({ ...out, drawn: !desk().textContent.includes("could not be read"), ready: at() === other }));
""")
    assert seen == {"failed": True, "text": True, "drawn": True, "ready": True}


@needs_node
def test_a_try_again_that_succeeds_keeps_the_focus_in_the_panel(tmp_path):
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go("/object/instructions/project");
const again = button("Try again");
again.focus();
NOW.answer = null; NOW.ok = READY;
again.click(); await settle();
console.log(JSON.stringify({ drawn: Boolean(one("textarea", desk())), inside: desk().contains(at()) }));
""")
    assert seen == {"drawn": True, "inside": True}
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go("/request/""" + str(REQUEST) + r"""");
const again = button("Try again");
again.focus();
NOW.answer = null; NOW.ok = READY;
again.click(); await settle();
const held = desk().contains(at()) && at().attrs["aria-label"];
closeOf().click(); await settle();
console.log(JSON.stringify({ held, back: at() === opener }));
""")
    assert seen == {"held": "Close", "back": True}


@needs_node
def test_try_again_says_that_it_reads_and_a_second_failure_is_told_once(tmp_path):
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go("/request/""" + str(REQUEST) + r"""");
const first = one(".wb-blk-tfail", desk());
const press = button("Try again");
press.focus();
const count = () => NOW.asked.filter((name) => name === "status").length;
NOW.answer = null;
const before = count();
press.click(); press.click(); await settle();
const out = { asked: count() - before, disabled: press.attrs["aria-disabled"], kept: at() === press };
await new Promise((r) => setTimeout(r, 400));
out.late = press.textContent;
NOW.answer = [500, "internal", "internal error"]; free(); await settle();
const second = one(".wb-blk-tfail", desk());
const button2 = button("Try again");
console.log(JSON.stringify({ ...out, told: second !== first && all('[role="alert"]', desk()).length === 1, on: at() === button2,
  ready: !button2.attrs["aria-disabled"] }));
""")
    assert seen == {"asked": 1, "disabled": "true", "kept": True, "late": "Loading...", "told": True, "on": True, "ready": True}


@needs_node
def test_a_waiting_panel_closed_with_no_opener_leaves_the_focus_on_the_page(tmp_path):
    seen = scene(tmp_path, "broke", r"""
await settle();
const panel = desk().children[0];
closeOf().focus(); closeOf().click(); await settle();
console.log(JSON.stringify({ open: !desk().hidden, out: !panel.contains(at()), on: Boolean(at()) && root.contains(at()) }));
""", start="/object/held-files/project")
    assert seen == {"open": False, "out": True, "on": True}


@needs_node
def test_a_project_marked_while_the_person_types_never_puts_the_focus_on_close(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/object/instructions/project");
await answer(null);
one("textarea", desk()).focus();
await markedNow();
const out = { said: desk().textContent.includes(""" + json.dumps(SAID) + r"""), inside: desk().contains(at()), close: at() === closeOf() };
// and when the project can be read again, with no press of the person
delete ANSWERS.projects.projects[0].problem;
ANSWERS.projects.projects[0].config = { accepted: true };
NOW.answer = null; NOW.ok = READY;
writeHook({ method: "POST" }); await settle();
console.log(JSON.stringify({ ...out, form: Boolean(one("textarea", desk())), after: desk().contains(at()), onClose: at() === closeOf() }));
""")
    assert seen == {"said": True, "inside": True, "close": False, "form": True, "after": True, "onClose": False}
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/object/instructions/project");
await answer(null);
const other = elsewhere();
other.focus();
await markedNow();
console.log(JSON.stringify({ said: desk().textContent.includes(""" + json.dumps(SAID) + r"""), kept: at() === other }));
""")
    assert seen == {"said": True, "kept": True}


# --- what the review found no test for ------------------------------------------------------------------------------------------------------


@needs_node
def test_the_same_state_drawn_again_is_not_told_again(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/task/2");
const line = one(".wb-blk-loading", desk());
// every read but the panel's answers: the mount draws again with the panel's own still out
const out_ = NOW.held.filter((read) => read.name !== "task");
NOW.held = NOW.held.filter((read) => read.name === "task");
for (const read of out_) read.no(new ApiError(500, "internal", "internal error"));
await settle();
console.log(JSON.stringify({ same: one(".wb-blk-loading", desk()) === line && Boolean(line) }));
""")
    assert seen == {"same": True}


@needs_node
def test_a_long_form_comes_back_after_a_wait_and_goes_when_the_project_is_marked(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/object/instructions/project");
await answer(null);
const was = desk().textContent;
ANSWERS.projects = { projects: [{ ...ANSWERS.projects.projects[0], problem: "settings", message: "Marked." }] };
await reload();
const waited = desk().textContent.includes("Marked.");
delete ANSWERS.projects.projects[0].problem;
await reload();
console.log(JSON.stringify({ waited, back: Boolean(one("textarea", desk())) }));
""")
    assert seen == {"waited": True, "back": True}
    seen = scene(tmp_path, "held", PRESSED + r"""
READY.mediaList = { recordings: [] };
await go("/object/videos/project");
await answer(null);
await markedNow();
console.log(JSON.stringify({ said: desk().textContent.includes(""" + json.dumps(SAID) + r""") }));
""")
    assert seen == {"said": True}


@needs_node
def test_on_the_phone_a_waiting_panel_put_down_closes_the_route(tmp_path):
    seen = scene(tmp_path, "broke", r"""
await go("/task/2");
const sheet = () => one(".wb-blk-psheet");
for (const fn of sheet().listeners.keydown) fn({ key: "Escape", stopPropagation() {}, preventDefault() {} });      // the sheet's own way down
await settle();
console.log(JSON.stringify({ hash: win.location.hash }));
""", phone=True)
    assert seen["hash"] == f"#/p/{cards.PID}"


@needs_node
@pytest.mark.parametrize("tail,read", [("/request/4", "status"), ("/chain/1", "chain"), ("/object/held-files/project", "attachments")])
def test_try_again_of_each_panel_asks_for_its_read(tmp_path, tail, read):
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go(""" + json.dumps(tail) + r""");
const count = () => NOW.asked.filter((name) => name === """ + json.dumps(read) + r""").length;
const before = count();
button("Try again").click(); await settle();
console.log(JSON.stringify({ more: count() - before }));
""")
    assert seen == {"more": 1}


@needs_node
def test_a_loading_task_keeps_the_way_back_and_a_route_with_no_panel_takes_it_away(tmp_path):
    seen = scene(tmp_path, "held", r"""
import { openTask } from "@JS@/app/mount/detail.js";
openTask({ go: (h) => { win.location.hash = h; } }, """ + json.dumps(cards.PID) + r""", 2, { name: "the board", hash: `#/p/""" + cards.PID + r"""/object/board/project` });
await settle();
const out = { back: Boolean(button("Back to the board")) };
await go("");
console.log(JSON.stringify({ ...out, left: desk().textContent.includes("Task 2") }));
""")
    assert seen == {"back": True, "left": False}


@needs_node
def test_on_the_phone_the_focus_on_the_sheets_handle_stays_there(tmp_path):
    seen = scene(tmp_path, "held", r"""
await go("/task/2");
const grip = all("button", one(".wb-blk-psheet")).find((b) => (b.attrs["aria-label"] || "").startsWith("Panel size"));
grip.focus();
NOW.answer = [500, "internal", "internal error"]; free(); await settle();
console.log(JSON.stringify({ said: one(".wb-blk-psheet").textContent.includes("could not be read"), kept: at() === grip }));
""", phone=True)
    assert seen == {"said": True, "kept": True}


# --- after review 2 ----------------------------------------------------------------------------------------------------------------------


@needs_node
@pytest.mark.parametrize("tail", ["/task/2", "/request/" + str(REQUEST), "/object/instructions/project", BOARD], ids=["task", "request", "instructions", "board"])
def test_a_mark_while_the_person_stands_elsewhere_moves_no_focus_from_a_drawn_panel(tmp_path, tail):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go(""" + json.dumps(tail) + r""");
await answer(null);
const other = elsewhere();
other.focus();
await markedNow();
console.log(JSON.stringify({ said: desk().textContent.includes(""" + json.dumps(SAID) + r"""), kept: at() === other }));
""")
    assert seen == {"said": True, "kept": True}


@needs_node
def test_a_404_of_a_drawn_task_moves_no_focus_from_who_stands_elsewhere(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/task/2");
await answer(null);
const other = elsewhere();
other.focus();
NOW.by = { task: [404, "not_found", "no such task"] };
await reload();
console.log(JSON.stringify({ said: desk().textContent.includes("There is no task #2"), kept: at() === other }));
""")
    assert seen == {"said": True, "kept": True}


@needs_node
def test_try_again_works_on_a_panel_left_with_its_read_out_and_opened_again(tmp_path):
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go("/task/2");
await go("/task/3");
await go("/task/2");
NOW.answer = null;
button("Try again").click();
await go("/task/3");
await go("/task/2");
const again = button("Try again");
const before = again.attrs["aria-disabled"] || null;
again.click(); await settle();
console.log(JSON.stringify({ before, pressed: again.attrs["aria-disabled"] || null }));
""")
    assert seen == {"before": None, "pressed": "true"}


@needs_node
@pytest.mark.parametrize("field", ["input", "textarea"])
def test_a_panel_opened_under_who_types_takes_no_focus(tmp_path, field):
    """The browser's Back opens a panel without a press: a field someone types in is not what opened it."""
    seen = scene(tmp_path, "broke", r"""
await settle();
const typed = document.createElement(""" + json.dumps(field) + r""");
root.children[0].append(typed);
typed.focus();
await go("/task/2");
const out = { failed: at() === typed };
await go("");
typed.focus();
NOW.answer = null; NOW.ok = {};
await go("/request/""" + str(REQUEST) + r"""");
await answer(null);
console.log(JSON.stringify({ ...out, drawn: desk().textContent.includes("#""" + str(REQUEST) + r""""), slow: at() === typed }));
""")
    assert seen == {"failed": True, "drawn": True, "slow": True}


@needs_node
@pytest.mark.parametrize("tail", ["/task/2", "/chain/1", "/object/instructions/project"], ids=["task", "chain", "instructions"])
def test_a_route_with_no_panel_takes_the_waiting_one_off_and_keeps_none(tmp_path, tail):
    """The frame hears a screen for as long as the page lives, so what a mount keeps stays: the panel of a mount that ended is not part of it."""
    seen = scene(tmp_path, "broke", r"""
import v8 from "node:v8";
import vm from "node:vm";
v8.setFlagsFromString("--expose-gc");
const collect = vm.runInNewContext("gc");
await go(""" + json.dumps(tail) + r""");
const sheet = () => one(".wb-blk-psheet");
let panel = all(".wb-blk-pl", sheet()).find((node) => node.textContent.includes("could not be read"));
const ref = new WeakRef(panel);
const out = { stood: Boolean(panel) };
panel = null;
// read again: the mount draws its own panel, which the frame hears from then on
NOW.answer = null; NOW.ok = READY;
// (pressed with no name kept here: a button holds its panel)
if (""" + json.dumps(tail != "/chain/1") + r""") { all("button", sheet()).find((b) => b.textContent === "Try again").click(); await settle(); }
await go("");
// the sheet keeps what it held last until something else is opened in it
await go(""" + json.dumps("/object/held-files/project" if tail != "/object/instructions/project" else "/task/3") + r""");
document.activeElement = null;
await settle(); collect(); await settle(); collect();
console.log(JSON.stringify({ ...out, kept: Boolean(ref.deref()) }));
""", phone=True)
    assert seen == {"stood": True, "kept": False}


def test_the_waiting_panel_imports_no_mount():
    text = (cards.INTERFACE / "js" / "app" / "waiting.js").read_text(encoding="utf-8")
    assert "./mount/" not in text


# --- what review 2 found no test for --------------------------------------------------------------------------------------------------------


@needs_node
def test_a_mark_while_the_focus_is_on_close_leaves_it_on_close(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/object/instructions/project");
await answer(null);
closeOf().focus();
await markedNow();
console.log(JSON.stringify({ close: at() === closeOf() }));
""")
    assert seen == {"close": True}


@needs_node
def test_close_returns_to_the_opener_of_a_panel_answered_while_the_person_stood_elsewhere(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/request/""" + str(REQUEST) + r"""");
const other = elsewhere();
other.focus();
await answer(null);
closeOf().focus(); closeOf().click(); await settle();
console.log(JSON.stringify({ back: at() === opener }));
""")
    assert seen == {"back": True}


@needs_node
def test_a_task_that_comes_back_after_a_wait_still_closes_to_its_opener(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/task/2");
await answer(null);
let gone = true;
// twice: what the waiting panel itself remembers of the opener is used up the first time
for (let i = 0; i < 2; i++) {
  closeOf().focus();
  NOW.by = { task: [404, "not_found", "no such task"] };
  await reload();
  gone = gone && desk().textContent.includes("There is no task #2");
  delete NOW.by;
  await reload();
}
closeOf().focus(); closeOf().click(); await settle();
console.log(JSON.stringify({ gone, back: at() === opener }));
""")
    assert seen == {"gone": True, "back": True}


@needs_node
def test_on_the_phone_a_waiting_panel_closed_with_no_opener_leaves_the_focus_on_the_handle(tmp_path):
    seen = scene(tmp_path, "broke", r"""
await go("/task/2");
const sheet = () => one(".wb-blk-psheet");
const grip = all("button", sheet()).find((b) => (b.attrs["aria-label"] || "").startsWith("Panel size"));
closeOf(sheet()).focus(); closeOf(sheet()).click(); await settle();
console.log(JSON.stringify({ grip: at() === grip }));
""", phone=True)
    assert seen == {"grip": True}


@needs_node
def test_the_command_to_accept_is_told_when_any_read_gives_it_and_a_marked_project_always_has_a_sentence(tmp_path):
    seen = cards.node(tmp_path, r"""
import { serviceStateOf } from "@JS@/app/main.js";
import { panelStateOf } from "@JS@/app/models/panel-state.js";
const no = { status: 412, word: "not_configured", message: "no database", next: null };
console.log(JSON.stringify({ shell: serviceStateOf({ route: { project: "p" }, failure: null, errors: [no, { ...no, message: "not accepted", next: "openhora accept-config /a/path" }],
  list: { value: { projects: [{ id: "p", config: { accepted: true } }] }, error: null, loaded: true } }),
  marked: panelStateOf({ state: "not-accepted", problem: true, message: null }, []) }));
""")
    assert seen["shell"] == {"state": "not-accepted", "command": "openhora accept-config /a/path", "message": "not accepted"}
    assert seen["marked"] == {"kind": "closed", "text": "This project cannot be read now.", "retry": False}


# --- the lists, the drawer and the guide ------------------------------------------------------------------------------------------------------


@needs_node
@pytest.mark.parametrize("state, said", [("refused", CLOSED), ("broke", "The agents could not be read."), ("absent", NEWER), ("waits", WAITS), ("marked", SAID),
                                         ("unknown", ""), ("held", "Loading the agents...")])
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_building_whose_agents_cannot_be_read_says_why_and_counts_nothing(tmp_path, state, said, phone):
    out = cards.node(tmp_path, page(state, phone=phone) + r"""
const list = one(".wb-blk-ll");
console.log(JSON.stringify({ text: root.textContent, list: list ? list.textContent : "" }));
""")
    assert said in out["text"] and (state == "held" or "Loading the agents" not in out["text"]), out["text"]
    assert not [word for word in INSIDE if word in out["list"]], out["list"]
    if not phone and state not in ("held", "unknown"):
        assert said in out["list"] and out["list"].startswith("Back to the city---"), f"nothing was counted: {out['list']!r}"


@needs_node
@pytest.mark.parametrize("state, said", [("refused", CLOSED), ("broke", "The decisions could not be read."), ("store", "The decisions could not be read."),
                                         ("waits", WAITS), ("marked", SAID), ("no-database", "The decisions could not be read.")])
def test_the_inbox_names_the_project_it_could_not_ask_and_never_says_that_nothing_waits(tmp_path, state, said):
    out = cards.node(tmp_path, page(state, "/inbox") + r"""
const panel = one(".wb-scr-overlay");
console.log(JSON.stringify({ text: panel.textContent, again: all("button", panel).filter((b) => b.textContent === "Try again").length }));
""")
    assert said in out["text"] and cards.ENTRY["name"] in out["text"] and "Nothing waits" not in out["text"], out["text"]
    assert not [word for word in INSIDE if word in out["text"]], out["text"]
    assert out["again"] == (1 if said == "The decisions could not be read." else 0), out


@needs_node
def test_a_412_of_an_accepted_project_with_no_command_is_not_about_acceptance_in_the_list(tmp_path):
    out = cards.node(tmp_path, page("no-database") + r"""
console.log(JSON.stringify({ list: one(".wb-blk-ll").textContent }));
""")
    assert "The agents could not be read." in out["list"] and WAITS not in out["list"], out["list"]


@needs_node
def test_the_loading_drawer_is_drawn_again_for_another_agent(tmp_path):
    seen = scene(tmp_path, "held", r"""
await go("/agent/planning");
const first = desk().textContent;
await go("/agent/ivo");
console.log(JSON.stringify({ first, next: desk().textContent }));
""")
    assert "Loading Reception..." in seen["first"], seen
    assert "Loading ivo..." in seen["next"] and "Loading Reception" not in seen["next"], seen


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
@pytest.mark.parametrize("route", ["/inbox", "/agent/planning", "/guide"], ids=["inbox", "drawer", "guide"])
def test_try_again_that_succeeds_keeps_the_focus_inside_the_panel_of_a_list(tmp_path, route, phone):
    seen = scene(tmp_path, "broke", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go(""" + json.dumps(route) + r""");
const again = button("Try again", panel());
again.focus();
NOW.answer = null; NOW.ok = { ...READY, pending: { pending: [] }, setup: { parts: [], quick_conversation: null }, projects: ANSWERS.projects };
again.click();
await settle(); free(); await settle();
console.log(JSON.stringify({ gone: !button("Try again", panel()), inside: panel().contains(at()) }));
""", phone=phone)
    assert seen["gone"] and seen["inside"], seen


@needs_node
def test_a_panel_of_another_thing_is_opened_not_put_in_the_place_of_the_one_drawn(tmp_path):
    """Task 2 drawn, a control outside pressed, a failing task 3 opened: the focus goes to the new panel, as for any press."""
    seen = scene(tmp_path, "held", PRESSED + r"""
await go("/task/2");
await answer(null);
const other = elsewhere();
other.focus();
NOW.by = { task: [500, "internal", "internal error"] };
await go("/task/3");
console.log(JSON.stringify({ inside: desk().contains(at()) }));
""")
    assert seen == {"inside": True}


@needs_node
def test_a_profile_that_could_not_be_read_says_nothing_of_the_services_own_words(tmp_path):
    out = cards.node(tmp_path, r"""
import { profileOf } from "@JS@/app/models/drawer.js";
const of = (status) => profileOf({ value: null, loaded: true, error: { status, message: "the store at /a/path/tasks.sqlite is locked", next: null } }, new Map(), null).profile;
console.log(JSON.stringify([403, 404, 409, 412, 500].map((status) => of(status).error)));
""")
    assert out == ["the store at /a/path/tasks.sqlite is locked", NEWER, FAILED, FAILED, FAILED], out


# --- the control room, the counts it does not know, the words of the inside ----------------------------------------------------------------------


@needs_node
def test_a_count_that_was_not_read_has_no_number_in_its_head(tmp_path):
    """Costs said "Runs 0" over nine runs, and Connections "Groups 0", where the service does not have that read."""
    out = scene(tmp_path, "held", r"""
NOW.ok = { agents: READY.agents, costs: { rows: [], totals: {}, caps: [] }, connections: { classes: [], secrets: [] } };
for (const name of ["agentRuns", "runs", "configRead", "live"]) NOW.by = { ...(NOW.by || {}), [name]: [404, "not_found", "no such route, project or file"] };
const heads = () => all("section", desk()).map((s) => ({ name: s.attrs["aria-label"], text: s.textContent, counts: all(".pui-badge", s.children[0]).length }));
// the chrome's reads were asked before `by` stood: the held ones of those names are refused here
const refuseBy = () => { for (const read of NOW.held.filter((r) => NOW.by[r.name])) { NOW.held.splice(NOW.held.indexOf(read), 1); read.no(new ApiError(...NOW.by[read.name])); } };
const settled = async () => { refuseBy(); free(); await settle(); refuseBy(); free(); await settle(); };
await go("/control/costs"); await settled();
const costs = heads();
await go("/control/connections"); await settled();
console.log(JSON.stringify({ costs, connections: heads() }));
""")
    unread = [s for tab in out.values() for s in tab if NEWER in s["text"]]
    assert {s["name"] for s in unread} >= {"Runs", "Groups"}, out
    assert not [s for s in unread if s["counts"]], unread


@needs_node
def test_the_runs_a_limit_does_not_count_are_said_beside_it(tmp_path):
    out = cards.node(tmp_path, r"""
import { statsOf } from "@JS@/app/models/drawer.js";
const agent = { name: "ivo", max_runs_per_day: 8, runs_today: 0, caps_in_use: { runs: true } };
const text = (more) => statsOf({ ...agent, ...more }).meters[0].parts[0].text;
console.log(JSON.stringify([text({ runs_total_today: 4 }), text({}), text({ runs_total_today: 0 }), text({ runs_today: 3, runs_total_today: 3 })]));
""")
    assert out == ["0 of 4 runs count toward this limit", "0 on a subscription or free credential", "0 on a subscription or free credential",
                   "3 on a subscription or free credential"]


@needs_node
def test_a_note_for_who_sets_the_service_up_is_not_drawn_on_a_class_that_was_not_found(tmp_path):
    out = cards.node(tmp_path, r"""
import { connectionsModel } from "@JS@/app/models/control.js";
const note = "set OPENHORA_IMAGE_KEY or add it to the store";
const of = (found, note) => connectionsModel({ connections: { classes: [{ class: "image", found, note, skills: [] }] } }).model.classes[0].note;
console.log(JSON.stringify([of(false, note), of(true, note), of(false, "no provider is chosen")]));
""")
    assert out == ["Nothing is set up for this yet.", "set OPENHORA_IMAGE_KEY or add it to the store", "no provider is chosen"]


@needs_node
def test_the_words_of_a_run_that_failed_name_nothing_of_the_inside(tmp_path):
    out = cards.node(tmp_path, r"""
import { FAILURE } from "@JS@/app/models/detail.js";
import { heldSentence } from "@JS@/app/models/board.js";
console.log(JSON.stringify([FAILURE.adapter, FAILURE.internal, heldSentence("dispatch off")]));
""")
    assert out == ["Stopped by an error", "An error in openhora", "openhora is not starting tasks by itself now."]


@needs_node
def test_an_agent_held_while_nothing_starts_says_so_in_the_pages_words(tmp_path):
    out = cards.node(tmp_path, r"""
import { drawerOf } from "@JS@/app/models/drawer.js";
const read = (value) => ({ value, error: null, loaded: true });
const agents = read({ agents: [{ name: "ivo", enabled: true, mode: "ask" }] });
const status = read({ tasks: [{ id: 1, agent: "ivo", state: "ready", title: "Bake" }], requests: [], held: [{ task_id: 1, agent: "ivo", reason: "dispatch off", next: "openhora run-next" }] });
const none = { value: null, error: null, loaded: false };
const out = drawerOf({ project: "a", agent: "ivo", now: new Date(), agents, status, pending: read({ pending: [] }), profile: none, conversation: none, memory: {} });
console.log(JSON.stringify(out.drawer.now.now.held || null));
""")
    assert out == {"reason": "openhora is not starting tasks by itself now.", "label": "Run in the terminal", "command": "openhora run-next"}


@needs_node
def test_a_part_of_a_tab_draws_no_words_of_the_service_and_offers_no_try_again_that_cannot_help(tmp_path):
    out = cards.node(tmp_path, r"""
import { partOf } from "@JS@/app/models/control.js";
const of = (status, message) => partOf({ value: null, loaded: true, error: { status, message, next: null } }, "Imported");
console.log(JSON.stringify([of(500, "/a/path is locked"), of(412, "the store at /a/path: no database"), of(409, "/a/path"), of(403, "the page may not read this")]));
""")
    assert out == [{"section": "Imported", "kind": "error", "text": FAILED}] * 3 + [{"section": "Imported", "kind": "error", "text": "the page may not read this", "retry": False}]


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
@pytest.mark.parametrize("tail", ["/control", "/control/costs", "/control/connections"])
def test_try_again_that_succeeds_keeps_the_focus_inside_the_control_room(tmp_path, tail, phone):
    seen = scene(tmp_path, "broke", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go(""" + json.dumps(tail) + r""");
const again = button("Try again", panel());
again.focus();
NOW.answer = null; NOW.ok = { ...READY, skills: { skills: [] }, costs: { rows: [], totals: {}, caps: [] }, connections: { classes: [], secrets: [] }, projects: ANSWERS.projects };
again.click();
await settle(); free(); await settle();
console.log(JSON.stringify({ text: panel().textContent, inside: panel().contains(at()) }));
""", phone=phone)
    # what stands now is the tab itself; a part whose own read is still out keeps its failure
    assert {"/control": "Imported", "/control/costs": "Live figures", "/control/connections": "Requirement classes"}[tail] in seen["text"] and seen["inside"], seen


# --- the decision card ------------------------------------------------------------------------------------------------------------------------

QUESTION = json.loads(json.dumps(cards.ITEMS["question"]))
CARD = f"/card/{QUESTION['id']}"


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_try_again_of_a_card_reads_the_decision_and_keeps_the_focus_in_it(tmp_path, phone):
    seen = scene(tmp_path, "broke", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go(""" + json.dumps(CARD) + r""");
const again = button("Try again", panel());
again.focus();
const before = NOW.asked.filter((name) => name === "pendingItem").length;
NOW.answer = null; NOW.ok = { ...READY, pendingItem: """ + json.dumps(QUESTION) + r""", projects: ANSWERS.projects };
again.click();
await settle(); free(); await settle();
console.log(JSON.stringify({ reads: NOW.asked.filter((name) => name === "pendingItem").length - before, card: Boolean(one(".wb-blk-dcd", panel())),
  inside: panel().contains(at()) }));
""", phone=phone)
    assert seen == {"reads": 1, "card": True, "inside": True}


@needs_node
def test_a_mark_and_its_end_keep_what_was_typed_on_the_card_and_move_no_focus_to_close(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go(""" + json.dumps(CARD) + r""");
NOW.answer = null; NOW.ok = { ...READY, pendingItem: """ + json.dumps(QUESTION) + r""" }; free(); await settle();
const field = () => one("input", desk()) || one("textarea", desk());
field().focus(); type(field(), "two loaves");
const entry = ANSWERS.projects.projects[0];
await markedNow();
const said = desk().textContent;
const closed = at() === closeOf();
ANSWERS.projects = { projects: [{ ...entry }] }; delete ANSWERS.projects.projects[0].problem;
NOW.answer = null; NOW.ok = { ...READY, pendingItem: """ + json.dumps(QUESTION) + r""" }; await reload(); free(); await settle();
console.log(JSON.stringify({ said, closed, typed: field() ? field().value : null }));
""")
    assert SAID in seen["said"] and f"Decision #{QUESTION['id']}" in seen["said"] and not seen["closed"], seen
    assert seen["typed"] == "two loaves", seen


@needs_node
def test_the_card_of_a_decision_that_is_not_there_closes_to_the_building(tmp_path):
    seen = scene(tmp_path, "gone", PRESSED + r"""
await go("/card/13");
const out = { stays: win.location.hash.endsWith("/card/13"), text: desk().textContent };
closeOf().click(); await settle();
console.log(JSON.stringify({ ...out, after: win.location.hash, shut: desk().hidden }));
""")
    assert seen["stays"] and "There is no decision #13 in this project." in seen["text"], seen
    assert seen["after"] == f"#/p/{cards.PID}" and seen["shut"], seen


@needs_node
def test_a_loading_card_says_no_words_of_the_service(tmp_path):
    """The inbox draws the card from its row of the list while its own read fails."""
    out = cards.node(tmp_path, r"""
import { createDecision } from "@JS@/app/mount/card.js";
const ROW = { id: 7, kind: "question", title: "Which bread?", created_at: "2026-12-27T08:00:00Z" };
const drawn = (error) => {
  const d = createDecision({ redraw() {}, onNext() {} });
  d.aim({ reads: { use: () => ({ state: () => ({ value: undefined, error, loaded: true }), release() {}, reload: async () => {} }), can: () => true,
    pending: () => ({ value: { pending: [ROW] } }), project: () => ({ config: { accepted: true } }) }, api: { pendingItem: () => {} }, address: "127.0.0.1:1", chrome: null }, "p", ROW.id);
  const failure = d.model({ projectName: "P", left: 0 }).failure;
  return failure ? failure.text : null;
};
console.log(JSON.stringify([500, 409, 412].map((status) => drawn({ status, word: "refused", message: "the store at /a/path/tasks.sqlite is locked" }))));
""")
    assert out == [FAILED] * 3


@needs_node
@pytest.mark.parametrize("tail", ["/task/2", "/object/instructions/project", "/chain/1", "/card/13", BOARD, DAY],
                         ids=["task", "long-form", "chain", "card", "board", "day"])
def test_a_panel_of_the_phone_that_left_is_not_kept_by_the_frame(tmp_path, tail):
    """The frame hears a screen for as long as the page lives: a mount that ends takes its hook off, or every opening keeps a panel."""
    seen = scene(tmp_path, "held", r"""
import v8 from "node:v8";
import vm from "node:vm";
v8.setFlagsFromString("--expose-gc");
const collect = vm.runInNewContext("gc");
import { createWorld } from """ + json.dumps((cards.INTERFACE / "js" / "mocks" / "world.js").as_uri()) + r""";
const world = createWorld();
const CHAIN = (await world.handle("GET", "/api/v1/projects/""" + chain.NORTHWIND + r"""/chains/1", new URLSearchParams(), null)).body;
NOW.answer = null; NOW.ok = { ...READY, chain: CHAIN, activitySummary: { day: "2026-09-30", reviews_approved: [], delegated_beyond: [], delegated_total: 0 } };
const sheet = () => one(".wb-blk-psheet");
await go(""" + json.dumps(tail) + r""");
free(); await settle(); free(); await settle();
let node = all('[role="region"]', sheet()).find((n) => (n.attrs["aria-label"] || "").startsWith(""" + json.dumps(PANELS[tail].split(" 2")[0]) + r""") && (""" + json.dumps(tail.startswith("/card")) + r""" || !n.textContent.includes("Loading..."))) || null;
const ref = node ? new WeakRef(node) : null;
node = null;
await go("");
await go("/object/held-files/project");
document.activeElement = null;
await settle(); collect(); await settle(); collect();
console.log(JSON.stringify({ stood: Boolean(ref), kept: Boolean(ref && ref.deref())}));
""", phone=True)
    assert seen == {"stood": True, "kept": False}


# --- the boards and the decisions of a day --------------------------------------------------------------------------------------------------

SUMMARY = {"day": "2026-09-30", "reviews_approved": [], "delegated_beyond": [], "delegated_total": 0, "delegated_lines": 0}


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_room_no_agent_stands_in_says_so_with_no_try_again(tmp_path, phone):
    seen = scene(tmp_path, "held", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go("/object/board/nobody");
NOW.answer = null; NOW.ok = READY; free(); await settle();
console.log(JSON.stringify({ text: panel().textContent, again: all("button", panel()).filter((b) => b.textContent === "Try again").length,
  boxed: all(".wb-blk-pl-empty", panel()).length }));
""", phone=phone)
    assert 'This project has no room "nobody".' in seen["text"] and "Nobody" in seen["text"], seen
    assert seen["again"] == 0 and seen["boxed"] == 1, seen


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
@pytest.mark.parametrize("tail", [BOARD, DAY], ids=["board", "day"])
def test_try_again_of_a_board_and_of_a_day_reads_again_and_keeps_the_focus_inside(tmp_path, tail, phone):
    seen = scene(tmp_path, "broke", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go(""" + json.dumps(tail) + r""");
const again = button("Try again", panel());
again.focus();
const read = """ + json.dumps("status" if tail == BOARD else "activitySummary") + r""";
const before = NOW.asked.filter((name) => name === read).length;
NOW.answer = null; NOW.ok = { ...READY, clock: {}, activitySummary: """ + json.dumps(SUMMARY) + r""", projects: ANSWERS.projects };
again.click();
await settle(); free(); await settle();
console.log(JSON.stringify({ more: NOW.asked.filter((name) => name === read).length - before, gone: !button("Try again", panel()), inside: panel().contains(at()) }));
""", phone=phone)
    assert seen == {"more": 1, "gone": True, "inside": True}


@needs_node
def test_a_days_failure_is_told_once_until_try_again_and_its_button_says_that_it_reads(tmp_path):
    seen = scene(tmp_path, "broke", PRESSED + r"""
await go("/agent-decisions/2026-09-30");
const alert = () => one('[role="alert"]', desk());
const first = alert();
writeHook({ method: "POST" }); await settle();
const same = alert() === first;
const press = button("Try again");
press.focus();
NOW.answer = null;
press.click(); press.click(); await settle();
const out = { same, disabled: press.attrs["aria-disabled"] };
await new Promise((r) => setTimeout(r, 400));
out.late = press.textContent;
NOW.answer = [500, "internal", "internal error"]; free(); await settle();
console.log(JSON.stringify({ ...out, told: alert() !== first && all('[role="alert"]', desk()).length === 1, on: at() === button("Try again"),
  ready: !button("Try again").attrs["aria-disabled"] }));
""")
    assert seen == {"same": True, "disabled": "true", "late": "Loading...", "told": True, "on": True, "ready": True}


@needs_node
def test_a_days_loading_line_is_not_told_again_by_a_redraw(tmp_path):
    seen = scene(tmp_path, "held", r"""
await go("/agent-decisions/2026-09-30");
const line = one(".wb-blk-loading", desk());
const others = NOW.held.filter((read) => read.name !== "activitySummary");
NOW.held = NOW.held.filter((read) => read.name === "activitySummary");
for (const read of others) read.no(new ApiError(500, "internal", "internal error"));
await settle();
console.log(JSON.stringify({ same: Boolean(line) && one(".wb-blk-loading", desk()) === line }));
""")
    assert seen == {"same": True}


@needs_node
def test_a_day_with_delegations_the_feed_shows_never_says_that_agents_took_none(tmp_path):
    """The read's total counts the ones the feed shows; this list holds only those past them, so nothing listed is not none taken."""
    seen = scene(tmp_path, "held", r"""
NOW.ok = { activitySummary: """ + json.dumps({**SUMMARY, "delegated_total": 3, "delegated_lines": 3}) + r""" };
await go("/agent-decisions/2026-09-30");
const panel = desk();
const region = all('[role="region"]', panel)[0].attrs["aria-label"];
console.log(JSON.stringify({ text: panel.textContent, region }));
""")
    assert "Agents took no decision" not in seen["text"] and "beyond the first 10 shown in the feed" in seen["text"], seen
    assert seen["region"] == "Decisions agents took on 2026-09-30", seen


@needs_node
def test_a_board_held_by_no_read_of_the_day_never_says_that_the_room_has_no_task(tmp_path):
    """The room's only tasks are done ones: while the clock is out nothing says whether today's are among them."""
    out = cards.node(tmp_path, r"""
import { boardOf } from "@JS@/app/models/board.js";
const done = (done_at) => ({ requests: [{ id: 1, tasks: [{ id: 2, title: "Bake", state: "done", done_at }] }], pending: [], held: [] });
const input = { id: "reception", agents: { agents: [] } };
const clock = { day_start: "2026-12-27T00:00:00Z", day_end: "2026-12-28T00:00:00Z" };
console.log(JSON.stringify({
  out: boardOf({ ...input, status: done("2026-12-27T09:00:00Z") }),
  failed: boardOf({ ...input, status: done("2026-12-27T09:00:00Z"), clockError: true }).state,
  read: boardOf({ ...input, status: done("2026-12-27T09:00:00Z"), clock }).done.length,
  none: boardOf({ ...input, status: { requests: [], pending: [] } }).state,
}));
""")
    assert out == {"out": None, "failed": "ready", "read": 1, "none": "ready"}


@needs_node
def test_a_held_row_of_a_board_says_the_pages_sentence_and_never_the_runtimes_word(tmp_path):
    out = cards.node(tmp_path, r"""
import { boardOf, HELD_SENTENCES } from "@JS@/app/models/board.js";
const reasons = [...Object.keys(HELD_SENTENCES).filter((r) => !["agent at max_parallel", "project at max_running", "artifact in use", "a code task of the request runs",
  "could not start, tried again shortly"].includes(r)), "a_new_reason_of_the_runtime"];
const tasks = reasons.map((reason, i) => ({ id: i + 1, title: reason, state: "ready" }));
const held = reasons.map((reason, i) => ({ task_id: i + 1, reason, next: reason === "credential" ? "kept at /a/path/.env" : null,
  commands: i % 2 ? [{ command: "openhora run-next" }] : [] }));
const rows = boardOf({ id: "reception", agents: { agents: [] }, status: { requests: [{ id: 1, tasks }], pending: [], held } }).todo;
console.log(JSON.stringify(rows.map((row, i) => ({ reason: reasons[i], said: row.held ? `held: ${row.held.reason}` : row.extra, want: `held: ${HELD_SENTENCES[reasons[i]] || HELD_SENTENCES.other}` }))));
""")
    assert len(out) > 10
    assert [row for row in out if row["said"] != row["want"]] == []


# --- after the review of part 4 -------------------------------------------------------------------------------------------------------------

# one room with a task to do, a decision that waits, and nothing done; the clock of the day the tasks end on
ROOM = r"""
const CLOCK = { day_start: "2026-09-30T00:00:00Z", day_end: "2026-10-01T00:00:00Z", offset_minutes: -180 };
const task = (id, state, more = {}) => ({ id, title: "Bake", state, ...more });
const roomOfTasks = (tasks) => ({ requests: [{ id: 1, title: "Bread", tasks }], pending: [], held: [] });
READY.agents = { agents: [] };
const panel = () => one(PLACE);
// the clock is asked as the page starts, before a test says how it answers: the reads already out are refused here
const clockFails = async (name = "clock") => { for (const read of NOW.held.filter((r) => r.name === name)) { NOW.held.splice(NOW.held.indexOf(read), 1); read.no(new ApiError(500, "internal", "internal error")); } await settle(); };
const bySection = (name) => all("section", panel()).find((s) => s.attrs["aria-label"] === name);
"""


def room(tmp_path, body: str, *, phone: bool = False, state: str = "held") -> dict:
    return scene(tmp_path, state, ROOM.replace("PLACE", json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay")) + body, phone=phone)


def test_the_held_sentences_say_what_is_true_of_every_case_of_their_reason():
    text = (cards.INTERFACE / "js" / "app" / "models" / "board.js").read_text(encoding="utf-8")
    for line in ('image: "The place where the tasks run is not ready. See what is missing in the connections."', 'credential: "The access key of the model was not found or cannot be read."',
                 'waiting: "It waits for another task or request to end."', 'other: "openhora could not start this task now, and the reason was not recorded. It tries again by itself."',
                 '"start it by hand": "openhora never starts this kind of task by itself; run it from the terminal."'):
        assert line in text, line


@needs_node
@pytest.mark.parametrize("clock", ["held", "failed", "read"])
def test_a_day_shows_a_time_only_once_the_runtimes_clock_is_read(tmp_path, clock):
    seen = scene(tmp_path, "held", r"""
NOW.ok = { activitySummary: """ + json.dumps({**SUMMARY, "reviews_approved": [{"decision": 7, "task": 6, "at": "2026-09-30T13:00:00Z"}]}) + r""",
  pendingItem: { id: 7, kind: "review", title: "Bake" } };
if (""" + json.dumps(clock) + r""" === "read") NOW.ok.clock = { offset_minutes: -180 };
if (""" + json.dumps(clock) + r""" === "failed") NOW.by = { clock: [500, "internal", "internal error"] };
await go("/agent-decisions/2026-09-30");
if (""" + json.dumps(clock) + r""" === "failed") for (const read of NOW.held.filter((r) => r.name === "clock")) { NOW.held.splice(NOW.held.indexOf(read), 1); read.no(new ApiError(500, "internal", "internal error")); }
free(); await settle(); free(); await settle();
const row = one(".wb-blk-tk-row", desk());
console.log(JSON.stringify({ time: one(".wb-blk-tk-time", row).textContent, name: row.attrs["aria-label"] }));
""")
    if clock == "read":
        assert seen["time"] == "10:00" and seen["name"].endswith(", task #6, 10:00"), seen
    else:
        assert seen == {"time": "", "name": "review, Bake, approved between agents, task #6"}


@needs_node
def test_a_decision_whose_later_read_failed_is_named_by_its_number(tmp_path):
    seen = cards.node(tmp_path, r"""
import { dayOf } from "@JS@/app/models/day.js";
const summary = { value: { reviews_approved: [{ decision: 7, task: 6, at: "2026-09-30T13:00:00Z" }] }, error: null, loaded: true };
const item = { value: { id: 7, kind: "review", title: "Bake" }, error: { status: 404, word: "not_found", message: "no such decision" }, loaded: true };
console.log(JSON.stringify(dayOf("2026-09-30", { summary, items: { 7: item } }).reviews[0].title));
""")
    assert seen == "Decision 7"


@needs_node
def test_the_done_column_says_that_it_loads_while_the_clock_is_out(tmp_path):
    seen = room(tmp_path, r"""
NOW.ok = { ...READY, status: roomOfTasks([task(2, "planned"), task(3, "done", { done_at: "2026-09-30T09:00:00Z" })]) };
delete NOW.ok.clock;
await go("/object/board/reception"); free(); await settle();
const done = bySection("Done");
const out = { text: done && done.textContent, loading: done ? all(".wb-blk-loading", done).length : 0, counts: done ? all(".pui-badge", done).length : -1 };
const line = done && one(".wb-blk-loading", done);
writeHook({ method: "POST" }); await settle();
out.same = Boolean(line) && one(".wb-blk-loading", bySection("Done")) === line;
NOW.ok.clock = CLOCK; free(); await settle();
console.log(JSON.stringify({ ...out, after: all(".wb-blk-loading", panel()).length, done: all(".pui-badge", bySection("Done")).length }));
""")
    assert "Loading..." in seen["text"], seen
    assert (seen["loading"], seen["counts"], seen["same"], seen["after"], seen["done"]) == (1, 0, True, 0, 1), seen


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_clock_that_alone_failed_is_read_again_by_try_again(tmp_path, phone):
    seen = room(tmp_path, r"""
NOW.ok = { ...READY, status: roomOfTasks([task(2, "planned"), task(3, "done", { done_at: "2026-09-30T09:00:00Z" })]) };
delete NOW.ok.clock;
NOW.by = { clock: [500, "internal", "internal error"] };
await go("/object/board/reception"); await clockFails(); free(); await settle();
const count = () => NOW.asked.filter((name) => name === "clock").length;
const first = one(".wb-blk-tfail", panel());
writeHook({ method: "POST" }); await settle();
const out = { said: panel().textContent.includes("What was done today could not be read."), same: one(".wb-blk-tfail", panel()) === first };
let press = button("Try again", panel());
press.focus();
let before = count();
press.click(); await settle();
out.again = count() - before;
out.told = one(".wb-blk-tfail", panel()) !== first && all(".wb-blk-tfail", panel()).length === 1;
press = button("Try again", panel());
out.on = at() === press && !press.attrs["aria-disabled"];
delete NOW.by; NOW.ok.clock = CLOCK;
press.click(); await settle(); free(); await settle();
console.log(JSON.stringify({ ...out, gone: !button("Try again", panel()), inside: panel().contains(at()), done: Boolean(bySection("Done")) }));
""", phone=phone)
    assert seen == {"said": True, "same": True, "again": 1, "told": True, "on": True, "gone": True, "inside": True, "done": True}


@needs_node
@pytest.mark.parametrize("state, done_at", [("done", "2026-09-29T09:00:00Z"), ("cancelled", None), (None, None)], ids=["done-before", "cancelled", "none"])
def test_a_room_with_finished_tasks_says_that_no_task_is_open(tmp_path, state, done_at):
    seen = room(tmp_path, r"""
const state = """ + json.dumps(state) + r""";
NOW.ok = { ...READY, status: roomOfTasks(state ? [task(3, state, { done_at: """ + json.dumps(done_at) + r""" || undefined })] : []), clock: CLOCK };
await go("/object/board/reception"); free(); await settle();
console.log(JSON.stringify(panel().textContent));
""")
    assert ("No open task in this room." if state else "No task in this room yet.") in seen, seen


@needs_node
@pytest.mark.parametrize("cached", [False, True], ids=["cold", "read-before"])
@pytest.mark.parametrize("row", ["task", "decision"])
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_row_of_a_board_takes_the_focus_into_what_it_opens(tmp_path, phone, row, cached):
    seen = room(tmp_path, PRESSED + r"""
const item = """ + json.dumps(cards.ITEMS["question"]) + r""";
NOW.ok = { ...READY, status: """ + json.dumps(detail.STATUS) + r""", agents: """ + json.dumps(detail.AGENTS) + r""", pendingItem: item, clock: CLOCK };
const rows = () => all(".wb-blk-pl-task", panel()).filter((b) => b.attrs["data-id"].startsWith(""" + json.dumps(row) + r"""));
const pressRow = async () => { const b = rows()[0]; b.focus(); b.click(); await settle(); };
if (""" + json.dumps(cached) + r""") { await go("/object/board/reception"); free(); await settle(); await pressRow(); free(); await settle(); await go(""); }
opener.focus();
await go("/object/board/reception"); free(); await settle();
await pressRow();
const close = () => all("button", panel()).find((b) => b.attrs["aria-label"] === "Close");
const first = at() === close();
free(); await settle();
console.log(JSON.stringify({ first, then: at() === close(), board: rows().length }));
""", phone=phone)
    assert seen == {"first": True, "then": True, "board": 0}


@needs_node
def test_two_rows_with_one_title_have_keys_made_of_their_ids(tmp_path):
    seen = room(tmp_path, r"""
NOW.ok = { ...READY, status: roomOfTasks([task(2, "planned"), task(4, "planned")]), clock: CLOCK,
  activitySummary: { reviews_approved: [{ decision: 7, task: 6, at: "2026-09-30T13:00:00Z" }, { decision: 8, task: 6, at: "2026-09-30T13:00:00Z" }] },
  pendingItem: { kind: "review", title: "Bake" } };
const keys = (cls) => all(cls, panel()).map((b) => b.attrs["data-key"]);
await go("/object/board/reception"); free(); await settle();
const board = keys(".wb-blk-pl-task");
await go("/agent-decisions/2026-09-30"); free(); await settle(); free(); await settle();
console.log(JSON.stringify({ board, day: keys(".wb-blk-tk-row") }));
""")
    assert seen == {"board": ["task task:2", "task task:4"], "day": ["decision 7", "decision 8"]}


@needs_node
def test_a_day_of_a_marked_project_is_not_named_as_a_read_that_failed(tmp_path):
    seen = cards.node(tmp_path, page("marked", DAY) + r"""
console.log(JSON.stringify(all('[role="region"]', one(".wb-scr-overlay"))[0].attrs["aria-label"]));
""")
    assert seen == "Decisions agents took on 2026-09-30"


@needs_node
def test_another_days_try_again_is_not_off_for_the_read_of_the_one_left(tmp_path):
    seen = scene(tmp_path, "broke", r"""
await go("/agent-decisions/2026-09-30");
NOW.answer = null;
button("Try again").click(); await settle();
NOW.by = { activitySummary: [500, "internal", "internal error"] };
await go("/agent-decisions/2026-09-29"); await settle();
console.log(JSON.stringify(button("Try again").attrs["aria-disabled"] || null));
""")
    assert seen is None


@needs_node
def test_a_board_of_another_room_is_opened_not_put_in_the_place_of_the_one_drawn(tmp_path):
    seen = scene(tmp_path, "held", PRESSED + r"""
await go(""" + json.dumps(BOARD) + r""");
await answer(null);
const other = elsewhere();
other.focus();
await go("/object/board/nobody");
console.log(JSON.stringify(desk().contains(at())));
""")
    assert seen is True


@needs_node
def test_the_sentence_of_why_a_task_is_held_is_not_cut(tmp_path):
    seen = room(tmp_path, r"""
NOW.ok = { ...READY, status: { ...roomOfTasks([task(2, "ready")]), held: [{ task_id: 2, reason: "stopped" }] }, clock: CLOCK };
await go("/object/board/reception"); free(); await settle();
const line = all(".wb-blk-t-muted", panel()).find((n) => n.textContent.startsWith("held: "));
console.log(JSON.stringify(line.attrs.class));
""")
    assert "wb-blk-pl-cut" not in seen, seen


# --- after the second review ----------------------------------------------------------------------------------------------------------------

DONE_ROOM = r"""
const DONE = () => roomOfTasks([task(2, "planned"), task(3, "done", { done_at: "2026-09-30T09:00:00Z" })]);
const asked = () => { const out = NOW.asked.filter((name) => ["status", "agents", "clock"].includes(name)); NOW.asked.length = 0; return out.sort(); };
"""


@needs_node
@pytest.mark.parametrize("broken", ["status", "agents"])
def test_try_again_of_a_board_reads_only_what_failed(tmp_path, broken):
    seen = room(tmp_path, DONE_ROOM + r"""
NOW.ok = { ...READY, status: DONE(), clock: CLOCK };
NOW.by = { """ + broken + r""": [500, "internal", "internal error"] };
await go("/object/board/reception"); await clockFails(""" + json.dumps(broken) + r"""); free(); await settle();
delete NOW.by;
asked();
button("Try again", panel()).click(); await settle();
console.log(JSON.stringify(asked()));
""")
    assert seen == [broken]


@needs_node
def test_try_again_of_a_clock_that_alone_failed_reads_the_clock_only(tmp_path):
    seen = room(tmp_path, DONE_ROOM + r"""
NOW.ok = { ...READY, status: DONE() };
NOW.by = { clock: [500, "internal", "internal error"] };
await go("/object/board/reception"); await clockFails(); free(); await settle();
asked();
button("Try again", panel()).click(); await settle();
console.log(JSON.stringify(asked()));
""")
    assert seen == ["clock"]


@needs_node
@pytest.mark.parametrize("cached", [False, True], ids=["cold", "read-before"])
@pytest.mark.parametrize("row", ["task", "decision"])
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_back_to_the_board_from_what_a_row_opened_puts_the_focus_on_its_close(tmp_path, phone, row, cached):
    seen = room(tmp_path, PRESSED + r"""
const item = """ + json.dumps(cards.ITEMS["question"]) + r""";
NOW.ok = { ...READY, status: """ + json.dumps(detail.STATUS) + r""", agents: """ + json.dumps(detail.AGENTS) + r""", pendingItem: item, clock: CLOCK };
const rows = () => all(".wb-blk-pl-task", panel()).filter((b) => b.attrs["data-id"].startsWith(""" + json.dumps(row) + r"""));
opener.focus();
await go("/object/board/reception"); free(); await settle();
rows()[0].focus(); rows()[0].click(); await settle();
if (""" + json.dumps(cached) + r""") { free(); await settle(); }
// the browser takes the focus from a node it removes or hides, to the page's body
document.activeElement = null;
await go("/object/board/reception"); free(); await settle();
console.log(JSON.stringify(at() === all("button", panel()).find((b) => b.attrs["aria-label"] === "Close")));
""", phone=phone)
    assert seen is True


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_row_of_a_day_takes_the_focus_into_what_it_opens_and_back_on_close(tmp_path, phone):
    seen = room(tmp_path, PRESSED + r"""
NOW.ok = { ...READY, clock: CLOCK, activitySummary: { reviews_approved: [{ decision: 7, task: 6, at: "2026-09-30T13:00:00Z" }] },
  pendingItem: """ + json.dumps(cards.ITEMS["question"]) + r""" };
const close = () => all("button", panel()).find((b) => b.attrs["aria-label"] === "Close");
opener.focus();
await go("/agent-decisions/2026-09-30"); free(); await settle(); free(); await settle();
const row = one(".wb-blk-tk-row", panel());
row.focus(); row.click(); await settle();
const out = { first: at() === close() };
free(); await settle();
out.then = at() === close() && !one(".wb-blk-tk-row", panel());
document.activeElement = null;
await go("/agent-decisions/2026-09-30"); free(); await settle();
console.log(JSON.stringify({ ...out, back: at() === close() }));
""", phone=phone)
    # on a computer what was opened gives the focus back to what it took it from, outside the drawer: it is not lost, and it is left there
    assert seen == {"first": True, "then": True, "back": phone}, seen


@needs_node
def test_a_board_left_by_no_press_moves_no_focus_into_the_next_panel(tmp_path):
    seen = room(tmp_path, PRESSED + r"""
NOW.ok = { ...READY, status: """ + json.dumps(detail.STATUS) + r""", agents: """ + json.dumps(detail.AGENTS) + r""", clock: CLOCK };
await go("/object/board/reception"); free(); await settle();
const other = elsewhere();
other.focus();
await go("/task/2"); free(); await settle();
console.log(JSON.stringify(at() === other));
""")
    assert seen is True


@needs_node
def test_the_clocks_failure_of_one_rooms_board_is_not_kept_for_another(tmp_path):
    seen = room(tmp_path, r"""
NOW.ok = { ...READY, status: { requests: [{ id: 1, title: "Bread", tasks: [task(2, "planned"), task(4, "planned", { agent: "teo" })] }], pending: [], held: [] },
  agents: { agents: [{ name: "teo", pack: "code", enabled: true }] } };
NOW.by = { clock: [500, "internal", "internal error"] };
const key = () => one(".wb-blk-tfail", panel()).children.find((n) => n.tagName === "BUTTON").attrs["data-key"];
await go("/object/board/reception"); await clockFails(); free(); await settle();
const first = key();
await go("/object/board/code"); free(); await settle();
console.log(JSON.stringify([first, key()]));
""")
    assert seen == ["again clock Reception", "again clock Code"], seen


@needs_node
def test_a_clock_that_answers_after_the_board_is_left_draws_nothing_on_it(tmp_path):
    seen = room(tmp_path, DONE_ROOM + r"""
NOW.ok = { ...READY, status: DONE() };
delete NOW.ok.clock;
NOW.by = { clock: [500, "internal", "internal error"] };
await go("/object/board/reception"); await clockFails(); free(); await settle();
const old = panel().children[0];
const failure = one(".wb-blk-tfail", old);
delete NOW.by;
button("Try again", old).click(); await settle();
await go("");
NOW.ok.clock = CLOCK; free(); await settle();
console.log(JSON.stringify(one(".wb-blk-tfail", old) === failure));
""")
    assert seen is True


@needs_node
def test_a_failed_clock_beside_other_rows_says_no_loading(tmp_path):
    seen = room(tmp_path, DONE_ROOM + r"""
NOW.ok = { ...READY, status: DONE() };
NOW.by = { clock: [500, "internal", "internal error"] };
await go("/object/board/reception"); await clockFails(); free(); await settle();
console.log(JSON.stringify(all(".wb-blk-loading", panel()).length));
""")
    assert seen == 0


@needs_node
def test_a_delegated_decision_with_no_time_yet_is_named_without_one(tmp_path):
    seen = scene(tmp_path, "held", r"""
NOW.ok = { activitySummary: { reviews_approved: [], delegated_total: 11, delegated_beyond: [{ decision: 17, task: 17, resolving_agent: "ivo", delegation: "prices", at: "2026-09-30T14:00:00Z" }] },
  pendingItem: { id: 17, kind: "question", title: "Bake" } };
await go("/agent-decisions/2026-09-30"); free(); await settle(); free(); await settle();
console.log(JSON.stringify(one(".wb-blk-tk-row", desk()).attrs["aria-label"]));
""")
    assert seen.startswith("question, Bake, decided by ivo") and not seen.rstrip().endswith(","), seen
