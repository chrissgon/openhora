"""Every panel of the page says its state (PAGE-STATES, #1511): one walk over the panels with each read held, refused, broken, not in the service, and of
a project that is marked or waits to be accepted. Then what the panel does with the focus and with Try again. The harness of test_interface_app_card.py; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_panel_states.py
"""
from __future__ import annotations

import json

import pytest

import test_interface_app_card as cards
from test_interface_app_reads import needs_node

# each panel's address and the words of its head, in the order the walk opens them
PANELS = {
    "/task/2": "Task 2", "/request/4": "Request #4", "/chain/1": "Messages of this chain", "/object/instructions/project": "Instructions",
    "/object/held-files/project": "Held files", "/object/routines/project": "Routines", "/object/videos/project": "Videos",
}
NEWER = "This needs a newer openhora service."
FAILED = "This could not be read."
WAITS = "This project's settings wait to be accepted. Until then its agents do not work."
CLOSED = "this project does not let the page read this"
SAID = "The settings of this project cannot be read. Nothing new starts in it until they are corrected."
INSIDE = ("internal error", "no such route", "/a/path", "accept-config", "[object")   # what no panel says
NOT_THERE = {"/task/2": "There is no task #2 in this project."}
# what an older service still lets two of them say
OLDER = {}
ANSWERS = {
    "held": None,
    "refused": [403, "refused", CLOSED], "broke": [500, "internal", "internal error"], "absent": [404, "not_found", "no such route, project or file"],
    "gone": [409, "refused", "no task 2"], "waits": [412, "not_configured", "the configuration /a/path/runtime.json is not accepted"],
    "marked": [412, "not_configured", "/a/path/runtime.json is not valid JSON"],
}


def page(state: str, start: str = "", *, phone: bool = False) -> str:
    """The real shell with every read of the project in `state`, on a computer or a phone."""
    entry = {**cards.ENTRY, **({"problem": "settings", "message": SAID, "config": {"accepted": False}} if state == "marked" else {})}
    body = cards.app_prelude(f"#/p/{cards.PID}{start}", projects={"projects": [entry]})
    # every function of the client that is not a list of projects answers the same: the panels' reads are not listed here, so a new one is walked too
    body = body.replace("const root = document", "const ANSWER = " + json.dumps(ANSWERS[state]) + r""";
const NOW = { answer: ANSWER, asked: [] };
const KEPT = ["projects", "versions", "onAuthFailure", "onWrite", "tokenFile"];
const every = new Proxy(api, { get: (all, name) => (KEPT.includes(String(name)) || typeof name !== "string" ? all[name]
  : () => { NOW.asked.push(name); return NOW.answer ? Promise.reject(new ApiError(...NOW.answer)) : new Promise(() => {}); }) });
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
        elif state == "broke":
            assert FAILED in text and panel["again"], where
        else:
            words = {"refused": CLOSED, "absent": NEWER, "gone": NOT_THERE.get(route), "waits": WAITS, "marked": SAID}[state]
            if state == "absent" and route in OLDER:
                assert OLDER[route] in text, where
                continue
            assert words in text, where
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
