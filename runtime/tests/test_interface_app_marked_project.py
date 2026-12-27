"""Tests of what the page draws for a project the service cannot read (PAGE-SPEED, #1510): the service's own sentence in the list and in the panels, never
"wait to be accepted", no terminal command, and the other projects whole. The harness of test_interface_app_card.py; no browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_marked_project.py
"""
from __future__ import annotations

import json

import pytest

import test_interface_app_card as cards
from test_interface_app_reads import needs_node

SAID = "The saved work of this project cannot be read. Work in it may not start until this is fixed."
NEWER = "A sentence of a newer service."
WAITS = "wait to be accepted"
OTHER = cards.other_id(cards.PID)


def marked(word: str = "store", said: str = SAID) -> dict:
    return {"id": OTHER, "name": "Candle shop", "folder": "/work/candle-shop", "config": {"accepted": False}, "problem": word, "message": said,
            "permissions": None}


def page(route: str, entry: dict) -> str:
    """The real shell on a route of the marked project, whose reads fail as the real service's do; `open` settles it and `seen` is what it draws."""
    failing = {name: [500, "internal", "internal error"] for name in ("status", "agents", "costs", "flows")}
    out = cards.app_prelude(f"#/p/{OTHER}{route}", projects={"projects": [cards.ENTRY, entry]}, failing=failing)
    return out.replace("const listeners = {};", 'api.task = async () => { throw new ApiError(500, "internal", "internal error"); };\nconst listeners = {};', 1) + r"""
app.start();
await settle();
const seen = () => ({ text: root.textContent, list: one(".wb-blk-ll") ? one(".wb-blk-ll").textContent : "", state: app.state() });
"""


@needs_node
def test_the_service_state_of_a_marked_project_is_its_sentence_without_a_command(tmp_path):
    out = cards.node(tmp_path, r"""
import { serviceStateOf } from "@JS@/app/main.js";
const list = { value: """ + json.dumps({"projects": [cards.ENTRY, marked()]}) + r""", error: null, loaded: true };
const route = { name: "building", project: """ + json.dumps(OTHER) + r""" };
console.log(JSON.stringify(serviceStateOf({ route, list, failure: null, errors: [{ status: 412, message: "accept it", next: "accept-config" }], agents: false })));
""")
    assert out == {"state": "not-accepted", "command": None, "message": SAID, "problem": True}


@needs_node
@pytest.mark.parametrize("route", ["", "/agent/planning", "/task/3", "/request/3"])
def test_a_marked_project_says_its_sentence_in_the_list_and_the_panel(tmp_path, route):
    out = cards.node(tmp_path, page(route, marked()) + "console.log(JSON.stringify(seen()));")
    assert out["list"].count(SAID) == 1, out["list"]
    assert WAITS not in out["text"] and "not accepted" not in out["text"].lower() and "accept-config" not in out["text"]
    if route:
        assert out["text"].count(SAID) >= 2, "the panel says it too"


@needs_node
def test_a_word_of_a_newer_service_draws_that_service_s_sentence(tmp_path):
    out = cards.node(tmp_path, page("/agent/planning", marked("moon", NEWER)) + "console.log(JSON.stringify(seen()));")
    assert out["list"].count(NEWER) == 1 and out["text"].count(NEWER) >= 2 and WAITS not in out["text"]


# what a screen reader hears of the page: the words of every label and title of a part that is shown
LABELS = r"""
const labels = () => { const out = []; const walk = (n) => { if (n.hidden) return; if (n.attrs) for (const a of ["aria-label", "title"]) if (n.attrs[a]) out.push(n.attrs[a]); (n.children || []).forEach(walk); };
  walk(root); return out.join("\\n"); };
"""


@needs_node
def test_a_project_that_breaks_while_the_page_is_open_draws_nothing_read_before(tmp_path):
    healthy = {"id": OTHER, "name": "Candle shop", "folder": "/work/candle-shop", "config": {"accepted": True}}
    out = cards.node(tmp_path, cards.app_prelude(f"#/p/{OTHER}", projects={"projects": [cards.ENTRY, healthy]}) + LABELS + r"""
app.start();
await settle();
const before = labels();
ANSWERS.projects.projects[1] = """ + json.dumps(marked()) + r""";
writeHook({ method: "POST" });
await settle();
await settle();
console.log(JSON.stringify({ before, after: labels() , text: root.textContent }));
""")
    assert "Reception, " in out["before"], "the agents were drawn while the project could be read"
    assert SAID in out["text"] and "not accepted" not in (out["after"] + out["text"]).lower() and "Reception, " not in out["after"], out["after"]


@needs_node
def test_a_task_read_before_the_project_was_marked_gives_way_to_the_sentence(tmp_path):
    out = cards.node(tmp_path, cards.app_prelude(f"#/p/{OTHER}/task/3", projects={"projects": [cards.ENTRY, marked("fault")]}) + r"""
api.task = async () => ({ task: { id: 3, title: "Write the price list", state: "failed", agent: "ada" }, runs: [] });
app.start();
await settle();
console.log(JSON.stringify({ text: root.textContent }));
""")
    assert out["text"].count(SAID) >= 2 and "Write the price list" not in out["text"], out["text"]


@needs_node
def test_a_project_that_recovers_says_nothing_more(tmp_path):
    out = cards.node(tmp_path, page("", marked()) + r"""
const before = seen();
ANSWERS.projects.projects[1] = { id: ANSWERS.projects.projects[1].id, name: "Candle shop", folder: "/work/candle-shop", config: { accepted: true } };
for (const name of Object.keys(FAILING)) delete FAILING[name];
writeHook({ method: "POST" });
await settle();
await settle();
console.log(JSON.stringify({ before, after: seen() }));
""")
    assert SAID in out["before"]["text"] and SAID not in out["after"]["text"], out["after"]["list"]


@needs_node
def test_the_city_s_list_says_it_under_the_project_s_name_and_the_others_are_whole(tmp_path):
    out = cards.node(tmp_path, r"""
import { chromeOf } from "@JS@/app/models/chrome.js";
const model = chromeOf({ projects: """ + json.dumps({"projects": [cards.ENTRY, marked()]}) + r""", reads: {}, prefs: {} });
console.log(JSON.stringify({ state: model.list.state, projects: model.list.projects }));
""")
    assert out["state"] == "ready"
    assert [p.get("note") for p in out["projects"]] == [None, SAID]


@needs_node
def test_a_marked_project_s_feed_says_its_sentence_and_loads_nothing(tmp_path):
    out = cards.node(tmp_path, page("", marked()) + r"""
one(".wb-blk-feed-handle").click();
await settle();
console.log(JSON.stringify({ feed: one(".wb-blk-feedcol").textContent }));
""")
    assert SAID in out["feed"] and "Loading" not in out["feed"], out["feed"]


@needs_node
def test_a_marked_project_without_a_sentence_of_the_service_has_one_of_the_page(tmp_path):
    entry = marked()
    del entry["message"]
    out = cards.node(tmp_path, page("/agent/planning", entry) + "console.log(JSON.stringify(seen()));")
    own = "This project cannot be read now."
    assert out["list"].count(own) == 1 and out["text"].count(own) >= 2 and WAITS not in out["text"], out["text"]


@needs_node
def test_the_city_s_list_draws_the_sentence_under_the_name(tmp_path):
    out = cards.node(tmp_path, cards.app_prelude("#/", projects={"projects": [cards.ENTRY, marked()]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ list: one(".wb-blk-ll").textContent }));
""")
    assert out["list"].count(SAID) == 1, out["list"]
