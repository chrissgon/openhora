"""The routes the agent drawer leads to and keeps, in the real shell (`interface/js/app/main.js`) over the fake window, document and client of
`test_interface_app_card.py`, with the mounts of the drawer (`interface/js/app/mount/drawer.js`), the card (`mount/card.js`) and the inbox
(`mount/inbox.js`):

- a decision opened from an agent's drawer names the drawer (the plan's section 2.3, FLOW-4 step 7): the card shows "Back to <agent>", and Back
  returns to the drawer (B7);
- the project switch keeps an agent's drawer open when the chosen project's agents hold that agent, else it opens the chosen project's building
  (FLOW-2 step 3; B9);
- a focused field that holds typed text keeps Escape in the inbox's expanded card: the inbox stays and the shell closes nothing; an empty field lets
  Escape close it (B2). The press is sent as a browser sends it (`PRESS` of `test_interface_app_drawer.py`), then to the shell's window listener.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_drawer_routes.py
"""
from __future__ import annotations

import copy
import json

from test_interface_app_card import ENTRY, KINDS, PENDING, PID, PROJECTS, app_prelude, items_of, node, other_id
from test_interface_app_drawer import PRESS
from test_interface_blocks import needs_node

PLANNING = "planning"
OTHER_PID = other_id(PID)
TWO = {"projects": [*PROJECTS["projects"], dict(copy.deepcopy(ENTRY), id=OTHER_PID, name=f"{ENTRY.get('name') or PID} two")]}
# the decisions the planning agent holds (a decision with no `agent` is the planning agent's), oldest first as the drawer lists them
HELD = sorted((row for row in PENDING["pending"] if (row.get("agent") or PLANNING) == PLANNING), key=lambda r: (r["created_at"], r["id"]))


@needs_node
def test_a_decision_opened_from_an_agents_drawer_shows_back_to_the_agent_and_back_returns_to_the_drawer(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/agent/{PLANNING}") + r"""
app.start();
await settle();
const drawerHash = win.location.hash;
const row = all(".wb-blk-agd-row")[0];
const named = row.attrs["aria-label"];
row.click();
await settle();
const opened = { hash: win.location.hash, overlay: app.state().overlay, back: one(".wb-blk-dcd-back") ? one(".wb-blk-dcd-back").textContent : null };
one(".wb-blk-dcd-back").click();
await settle();
console.log(JSON.stringify({ drawerHash, named, opened, after: win.location.hash, overlay: app.state().overlay }));
""")
    first = HELD[0]
    assert out["named"] == first["title"], "the first row of Needs you is the agent's oldest open decision"
    assert out["opened"]["hash"] == f"#/p/{PID}/card/{first['id']}" and out["opened"]["overlay"] == "card"
    assert out["opened"]["back"] == f"Back to {PLANNING}", "the card names the drawer it was opened from"
    assert out["after"] == out["drawerHash"] and out["overlay"] == "drawer", "Back returns to the agent's drawer"


@needs_node
def test_a_decision_opened_from_a_chat_answer_shows_back_to_the_agent(tmp_path):
    first = HELD[0]
    said = {"messages": [{"id": 1, "role": "assistant", "author": PLANNING, "text": f"#{first['id']} plan: {first['title']}", "created_at": "2026-10-01T08:00:00Z"}]}
    out = node(tmp_path, app_prelude(f"#/p/{PID}/agent/{PLANNING}") + f"const SAID = {json.dumps(said)};\n" + r"""
api.conversation = async () => structuredClone(SAID);
app.start();
await settle();
all('[role="tab"]').filter((t) => t.textContent === "Chat")[0].click();
await settle();
one(".wb-blk-agd-msg").querySelector("button").click();
await settle();
console.log(JSON.stringify({ hash: win.location.hash, back: one(".wb-blk-dcd-back") ? one(".wb-blk-dcd-back").textContent : null }));
""")
    assert out == {"hash": f"#/p/{PID}/card/{first['id']}", "back": f"Back to {PLANNING}"}


SWITCH = r"""
app.start();
await settle();
const agentsAsked = () => calls.filter((c) => c[0] === "agents" && c[1] === TARGET).length;
const before = agentsAsked();
await app.switchTo(TARGET);
await settle();
console.log(JSON.stringify({ hash: win.location.hash, overlay: app.state().overlay, asked: agentsAsked() - before }));
"""


def switch(tmp_path, start: str) -> dict:
    return node(tmp_path, app_prelude(start, projects=TWO, pending={PID: PENDING, OTHER_PID: PENDING}) + f"const TARGET = {json.dumps(OTHER_PID)};\n" + SWITCH)


@needs_node
def test_the_project_switch_keeps_the_agents_drawer_when_the_chosen_project_has_that_agent(tmp_path):
    out = switch(tmp_path, f"#/p/{PID}/agent/{PLANNING}")
    assert out["hash"] == f"#/p/{OTHER_PID}/agent/{PLANNING}" and out["overlay"] == "drawer", \
        "the chosen project's agents hold the agent: its drawer opens in the new project (FLOW-2 step 3)"
    assert out["asked"] <= 1, "the chosen project's agents are read once at most"


@needs_node
def test_the_project_switch_opens_the_building_when_the_chosen_project_lacks_the_agent_or_no_drawer_is_open(tmp_path):
    absent = switch(tmp_path, f"#/p/{PID}/agent/nobody-here")
    assert absent["hash"] == f"#/p/{OTHER_PID}" and absent["overlay"] is None, "an agent the chosen project lacks: its building"
    card = switch(tmp_path, f"#/p/{PID}/card/{HELD[0]['id']}")
    assert card["hash"] == f"#/p/{OTHER_PID}" and card["overlay"] is None, "any other route opens the chosen project's building"


@needs_node
def test_a_typed_field_in_the_inbox_keeps_escape_and_an_empty_one_lets_the_inbox_close(tmp_path):
    out = node(tmp_path, PRESS + app_prelude(f"#/p/{PID}/inbox", items=items_of(*KINDS)) + r"""
app.start();
await settle();
// a text field of the decision the inbox expands (its note or its answer), not one of the chrome's
const field = all("textarea, input", card()).filter((n) => n.tagName === "TEXTAREA" || !["checkbox", "radio", "button", "hidden"].includes(String(n.attrs.type || "text")))[0];
const inInbox = Boolean(field) && all(".wb-blk-drawer").some((d) => d.contains(field));
const shell = (event) => { for (const fn of (listeners.keydown || []).slice()) fn(event); };
field.value = "A note typed and not sent";
(field.listeners.input || []).forEach((fn) => fn({ target: field }));
const typed = pressKey(field, "Escape", shell);
await settle();
const kept = { hash: win.location.hash, overlay: app.state().overlay, value: field.value };
field.value = "";
const empty = pressKey(field, "Escape", shell);
await settle();
console.log(JSON.stringify({ found: inInbox, typed, kept, empty, after: { hash: win.location.hash, overlay: app.state().overlay } }));
""")
    assert out["found"] is True, "the inbox's expanded decision has a field, inside the inbox's drawer"
    assert out["typed"]["reached"] is False, "the press stops at the inbox: neither the inbox, its card nor the shell sees it"
    assert out["kept"] == {"hash": f"#/p/{PID}/inbox", "overlay": "inbox", "value": "A note typed and not sent"}, "the inbox and the draft stay"
    assert out["after"]["overlay"] is None and out["after"]["hash"] == f"#/p/{PID}", "an empty field lets Escape close the inbox"
