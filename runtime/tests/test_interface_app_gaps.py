"""Tests of the page's reading of a route the service lacks (API-B0): `interface/js/app/models/gaps.js` (`routeMissing`, `threadsOpen`), the four
helpers that now call it (places, day, pair), and the G-32 gate: with the threads closed the drawer's chat and the Team channel read nothing, send
nothing and draw the one sentence; the planning agent's chat is unchanged.

The pure parts run under Node. The drawer and the Team channel run in the shell over the kits of their own test files (the drawer's `drive`, the
feed's `prelude`), with a client that says the threads are closed.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_gaps.py
"""
from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

import standin_tree as st
from test_interface_app_drawer import NAMES, PLANNING, PID, drive
from test_interface_app_feed import prelude
from test_interface_app_places import mount_run
from test_interface_blocks import INTERFACE, needs_node, run_node

service = st.load("service")
JS = INTERFACE / "js"
NEWER = "This needs a newer openhora service."
NO_ROUTE = "no such route, project or file"
REAL404 = {"status": 404, "word": "not_found", "message": NO_ROUTE}
REAL405 = {"status": 405, "word": "method", "message": "this path does not take that method"}
PROJ404 = {"status": 404, "word": "not_found", "message": "no such project"}
CHOSEN_NAME = "Spring Prices.csv"
PLAIN_NAME = "Spring-Prices.csv"     # the name the file goes under when it is sent (models/upload-name.js)
CHOSEN_BYTES = b"item,price\nlinen apron,24.00\n"


def node_module(tmp_path: Path, body: str, mocks: bool = True) -> dict:
    """Run an ES module that fills `out`, with the mocks on (the default) or OPENHORA_MOCKS=off, and return `out`."""
    env = dict(__import__("os").environ)
    env.pop("OPENHORA_MOCKS", None)
    if not mocks:
        env["OPENHORA_MOCKS"] = "off"
    script = tmp_path / "gaps.mjs"
    script.write_text(body.replace("@JS@", JS.as_uri()) + "\nconsole.log(JSON.stringify(out));\n", encoding="utf-8")
    done = subprocess.run([shutil.which("node"), str(script)], capture_output=True, text=True, timeout=120, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


# --- the helpers, pure -------------------------------------------------------------------------------------------------------------------------


def test_the_sentences_the_page_matches_are_the_services_own():
    assert service.WORDS["not_found"] == NO_ROUTE
    assert service.WORDS["method"] == REAL405["message"]


@needs_node
def test_the_two_not_there_sentences_are_the_runtimes(tmp_path):
    store = (st.REPO / "providers" / "store" / "sqlite.py").read_text(encoding="utf-8")
    said = {re.sub(r"\{\w+\}", "7", m) for m in re.findall(r'raise StoreError\(f"(no (?:task|pending decision) \{\w+\})"\)', store)}
    assert said == {"no task 7", "no pending decision 7"}, "the store's two sentences, as the service answers them with 409"
    out = node_module(tmp_path, r"""
import { notHeld } from "@JS@/app/models/gaps.js";
const out = { said: """ + json.dumps(sorted(said)) + r""".map((message) => notHeld({ status: 409, word: "refused", message })),
  other: [notHeld({ status: 409, word: "refused", message: "no task 7 is ready" }), notHeld({ status: 409, word: "busy", message: "another run holds the project" }),
    notHeld(""" + json.dumps(REAL404) + r"""), notHeld(""" + json.dumps(REAL405) + r"""), notHeld({ status: 500, word: "internal", message: "no task 7" }), notHeld(null)],
  project: notHeld(""" + json.dumps(PROJ404) + r""") };
""")
    assert out["said"] == [True, True] and out["project"] is True
    assert out["other"] == [False] * 6


@needs_node
def test_a_missing_route_is_the_services_default_404_or_a_405_method(tmp_path):
    out = node_module(tmp_path, r"""
import { NO_ROUTE, routeMissing } from "@JS@/app/models/gaps.js";
const yes = [{ status: 404, word: "not_found", message: "" }, { status: 404, word: "not_found", message: "not_found" },
  { status: 404, word: "not_found", message: NO_ROUTE }, { status: 405, word: "method", message: "this path does not take that method" }];
const no = [{ status: 404, word: "not_found", message: "no such project" }, { status: 404, word: "not_found", message: "no such chain" },
  { status: 405, word: "other" }, { status: 409, word: "refused", message: "x" }, null, undefined];
const out = { yes: yes.map(routeMissing), no: no.map(routeMissing), sentence: NO_ROUTE };
""")
    assert out["yes"] == [True, True, True, True]
    assert out["no"] == [False, False, False, False, False, False]
    assert out["sentence"] == NO_ROUTE


@needs_node
def test_the_four_places_draw_the_one_sentence_for_the_real_services_answers(tmp_path):
    out = node_module(tmp_path, f"""
import * as places from "@JS@/app/models/places.js";
import * as day from "@JS@/app/models/day.js";
import * as pair from "@JS@/app/models/pair.js";
const REAL404 = {json.dumps(REAL404)}, REAL405 = {json.dumps(REAL405)}, PROJ = {json.dumps(PROJ404)};
const out = {{
  words: places.errorWords(REAL404), projWords: places.errorWords(PROJ),
  placesMissing: places.isMissing(REAL404),
  dayReal: day.missingRoute(REAL404), dayProj: day.missingRoute(PROJ),
  pairReal: pair.refusalOf(REAL404), pair405: pair.refusalOf(REAL405), pairProj: pair.refusalOf(PROJ),
  needs: pair.NEEDS_NEWER,
}};
""")
    assert out["words"] == NEWER and out["placesMissing"] is True
    assert out["projWords"] == "no such project"
    assert out["dayReal"] is True and out["dayProj"] is False
    assert out["pairReal"] == out["needs"] == NEWER
    assert out["pair405"] == NEWER
    assert out["pairProj"] == "no such project"


@needs_node
def test_a_service_without_add_and_import_gets_source_add_then_source_import_on_the_real_404(tmp_path):
    # the places test of the older service, with the real service's 404 (its own sentence) in place of an empty one
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
fail.sourceAddAndImport = apiError(404, "not_found", "no such route, project or file");
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, TEXT)]);
buttons(t.panel(), "Add source")[0].click();
await settle(); t.redraw();
out.writes = calls.filter((c) => !["sources", "projects"].includes(c[0]));
out.text = t.panel().textContent;
""", NAME=CHOSEN_NAME, TEXT=CHOSEN_BYTES.decode())
    content = base64.b64encode(CHOSEN_BYTES).decode()
    assert out["writes"] == [
        ["sourceAddAndImport", PID, {"source_id": "spring-prices", "name": CHOSEN_NAME, "content_base64": content}],
        ["sourceAdd", PID, "spring-prices", "file", CHOSEN_NAME, {}],
        ["sourceImport", PID, "spring-prices", PLAIN_NAME, content],
    ], "the origin is the person's own name, the file goes under its plain name"
    assert "Source added: spring-prices." in out["text"]


@needs_node
def test_the_threads_open_only_when_the_client_says_so(tmp_path):
    out = node_module(tmp_path, r"""
import { threadsOpen } from "@JS@/app/models/gaps.js";
const seen = [];
const probe = new Proxy({ onAuthFailure() {} }, { get(target, key) {
  if (key in target || typeof key !== "string" || key === "then" || !/^[a-z]/.test(key)) return target[key];
  return async () => { seen.push(key); throw new Error("no"); };
} });
const out = {
  yes: threadsOpen({ threadsOpen: () => true }), no: threadsOpen({}), yesString: threadsOpen({ threadsOpen: () => "yes" }),
  nothing: threadsOpen(null), proxy: threadsOpen(probe), proxyCalls: seen.length,
};
""")
    assert out == {"yes": True, "no": False, "yesString": False, "nothing": False, "proxy": False, "proxyCalls": 0}


@needs_node
def test_the_real_client_opens_the_threads_only_while_conversation_answers_from_the_world(tmp_path):
    on = node_module(tmp_path, r"""
const api = await import("@JS@/api.js");
const { MOCKS, WORLD } = await import("@JS@/mocks/index.js");
const out = { live: api.threadsOpen() };     // API-B1: the table holds no `conversation` line, the service answers it
MOCKS.conversation = WORLD;
out.on = api.threadsOpen();
delete MOCKS.conversation;
out.without = api.threadsOpen();
""")
    off = node_module(tmp_path, r"""
const api = await import("@JS@/api.js");
const out = { on: api.threadsOpen() };
""", mocks=False)
    assert on == {"live": False, "on": True, "without": False}
    assert off == {"on": False}
    demo = (INTERFACE / "demo" / "transport.js").read_text(encoding="utf-8")
    real = (JS / "transport.js").read_text(encoding="utf-8")
    assert "export const ANSWERS_FROM_MEMORY = true;" in demo
    assert "export const ANSWERS_FROM_MEMORY = false;" in real


# --- the gate in the page -------------------------------------------------------------------------------------------------------------------------


CLOSED_CHAT = r"""
await tab("Chat");
out.text = body().textContent;
out.composers = drawer().querySelectorAll(".wb-blk-agd-composer").length;
out.conversation = calls.filter((c) => c[0] === "conversation");
"""


@needs_node
def test_a_closed_agent_thread_is_not_read_and_draws_the_one_sentence_with_no_composer(tmp_path):
    plant = "(api) => ({ ...api, threadsOpen: () => false })"
    o = drive(tmp_path, CLOSED_CHAT, agent=next(n for n in NAMES if n != PLANNING), plant=plant)
    assert o["conversation"] == [], "a closed thread is not read"
    assert NEWER in o["text"]
    assert o["composers"] == 0, "no composer for a closed thread"
    o2 = drive(tmp_path, CLOSED_CHAT, agent=PLANNING, plant=plant)
    assert o2["conversation"] == [["conversation", PID, {"conversation": "project"}]], "the planning agent's thread is read"
    assert o2["composers"] == 1


@needs_node
def test_a_closed_team_thread_is_not_read_and_the_team_route_says_the_one_sentence(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/team") + r"""
known.threadsOpen = () => false;
app.start();
await settle();
console.log(JSON.stringify({ conversation: named("conversation").length, off: text(".wb-blk-team-off"),
  fields: all(root, ".wb-blk-tcomp-text").length, says: named("say").length }));
""")
    assert out["conversation"] == 0, "the Team channel is not read"
    assert out["off"] == NEWER
    assert out["fields"] == 0, "no composer for a closed channel"
    assert out["says"] == 0
