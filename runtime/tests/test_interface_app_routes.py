"""Tests of the new page's routes (`interface/js/app/routes.js`, package A-1): every route of world-layout REQ-18 parses and builds round-trip, each
object id is checked by the rule of its kind, the audit query keeps only its closed keys and the values that pass their lists, and a hash that names no
project is the city (one that names a project and nothing else it knows is that project's building). Offline: Node runs the module as it is.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_routes.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

INTERFACE = Path(__file__).resolve().parents[2] / "interface"
ROUTES = INTERFACE / "js" / "app" / "routes.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

P = "a1b2c3d4e5f6"          # a fictional project id: 12 lower-case hex characters, as the service gives one
Q = "0f0f0f0f0f0f"
NULLS = {"project": None, "agent": None, "decision": None, "kind": None, "objectId": None, "tab": None, "request": None, "task": None, "chain": None,
         "day": None, "filters": None}

PROBE = r"""
import * as routes from "@ROUTES@";
import * as audit from "@AUDIT@";
import { readFileSync } from "node:fs";
const calls = JSON.parse(readFileSync(0, "utf-8"));
const out = calls.map(([where, fn, args]) => {
  const module = where === "audit" ? audit : routes;
  if (fn === "@roundtrip") { const route = routes.parse(args[0]); const hash = routes.build(route); return { route, hash, again: routes.parse(hash) }; }
  if (fn === "keysOf") { const value = module[args[0]]; return Array.isArray(value) ? [...value] : Object.keys(value); }
  return module[fn](...args);
});
console.log(JSON.stringify(out));
"""


def call(tmp_path: Path, calls: list) -> list:
    """Run each (module, function, args) of `calls` in one Node process and return the results, in order."""
    script = tmp_path / "probe.mjs"
    script.write_text(PROBE.replace("@ROUTES@", ROUTES.as_uri()).replace("@AUDIT@", (INTERFACE / "js" / "blocks" / "audit-model.js").as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], input=json.dumps(calls), capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def parsed(tmp_path: Path, hashes: list) -> list:
    return call(tmp_path, [["routes", "parse", [h]] for h in hashes])


def route(name: str, base: str, overlay, **parts) -> dict:
    return {"name": name, "base": base, "overlay": overlay, **NULLS, **parts}


def building(project: str = P) -> dict:
    return route("building", "building", None, project=project)


CITY = route("city", "city", None)

# Every row of the plan's route table (section 2.1): the hash as the page writes it and the route it names.
TABLE = [
    ("#/city", CITY),
    ("#/inbox", route("inbox", "city", "drawer")),
    (f"#/p/{P}", building()),
    (f"#/p/{P}/agent/ada", route("agent", "building", "drawer", project=P, agent="ada")),
    (f"#/p/{P}/agent/Ada.v2_x-1", route("agent", "building", "drawer", project=P, agent="Ada.v2_x-1")),
    (f"#/p/{P}/card/42", route("card", "building", "drawer", project=P, decision=42)),
    (f"#/p/{P}/object/channel/whatsapp-cloud", route("object", "building", "drawer", project=P, kind="channel", objectId="whatsapp-cloud")),
    (f"#/p/{P}/object/archive/sources", route("object", "building", "drawer", project=P, kind="archive", objectId="sources")),
    (f"#/p/{P}/object/source/drive-2024-q4", route("object", "building", "drawer", project=P, kind="source", objectId="drive-2024-q4")),
    (f"#/p/{P}/object/board/marketing", route("object", "building", "drawer", project=P, kind="board", objectId="marketing")),
    (f"#/p/{P}/object/board/customer-care", route("object", "building", "drawer", project=P, kind="board", objectId="customer-care")),
    (f"#/p/{P}/object/board/reception", route("object", "building", "drawer", project=P, kind="board", objectId="reception")),
    (f"#/p/{P}/object/instructions/project", route("object", "building", "drawer", project=P, kind="instructions", objectId="project")),
    (f"#/p/{P}/object/held-files/project", route("object", "building", "drawer", project=P, kind="held-files", objectId="project")),
    (f"#/p/{P}/object/routines/project", route("object", "building", "drawer", project=P, kind="routines", objectId="project")),
    (f"#/p/{P}/object/videos/project", route("object", "building", "drawer", project=P, kind="videos", objectId="project")),
    (f"#/p/{P}/object/reminders/project", route("object", "building", "drawer", project=P, kind="reminders", objectId="project")),
    (f"#/p/{P}/control/skills", route("control", "building", "wide", project=P, tab="skills")),
    (f"#/p/{P}/control/costs", route("control", "building", "wide", project=P, tab="costs")),
    (f"#/p/{P}/control/connections", route("control", "building", "wide", project=P, tab="connections")),
    (f"#/p/{P}/edit", route("edit", "editor", None, project=P)),
    (f"#/p/{P}/guide", route("guide", "building", "drawer", project=P)),
    (f"#/p/{P}/audit", route("audit", "audit", None, project=P, filters={})),
    (f"#/p/{P}/audit?agent=ada&kind=question&request=12&level=N3&provenance=agent&resolution=under-delegation&day=2026-12-17",
     route("audit", "audit", None, project=P, filters={"agent": "ada", "kind": "question", "chain": "request:12", "level": "N3", "provenance": "agent",
                                                       "resolution": "under-delegation", "day": "2026-12-17"})),
    (f"#/p/{P}/audit?chain=7", route("audit", "audit", None, project=P, filters={"chain": "chain:7"})),
    (f"#/p/{P}/team", route("team", "building", "bottom", project=P)),
    (f"#/p/{P}/timelapse", route("timelapse", "building", "bottom", project=P)),
    (f"#/p/{P}/request/7", route("request", "building", "drawer", project=P, request=7)),
    (f"#/p/{P}/task/123456789", route("task", "building", "drawer", project=P, task=123456789)),
    (f"#/p/{P}/chain/0", route("chain", "building", "drawer", project=P, chain=0)),
    (f"#/p/{P}/agent-decisions/2026-12-19", route("agent-decisions", "building", "drawer", project=P, day="2026-12-19")),
    (f"#/p/{P}/inbox", route("inbox", "building", "drawer", project=P)),
]


@needs_node
def test_every_route_of_the_table_parses_to_its_route_and_builds_back_to_its_hash(tmp_path):
    results = call(tmp_path, [["routes", "@roundtrip", [h]] for h, _ in TABLE])
    for (hash_, expected), got in zip(TABLE, results):
        assert got["route"] == expected, hash_
        assert got["hash"] == hash_, f"{hash_} builds back as {got['hash']}"
        assert got["again"] == expected, hash_
    canon = call(tmp_path, [["routes", "isCanonical", [h]] for h, _ in TABLE])
    assert all(canon), [h for (h, _), ok in zip(TABLE, canon) if not ok]


@needs_node
def test_the_table_covers_every_route_name_object_kind_and_control_tab_the_module_knows(tmp_path):
    kinds, tabs, keys = call(tmp_path, [["routes", "keysOf", ["OBJECT_RULES"]], ["routes", "keysOf", ["CONTROL_TABS"]], ["routes", "keysOf", ["AUDIT_RULES"]]])
    text = ROUTES.read_text(encoding="utf-8")
    names = set(re.search(r"@typedef \{(.*?)\} RouteName", text).group(1).replace('"', "").replace(" ", "").split("|"))
    assert names == {r["name"] for _, r in TABLE}, "every route name is a row of the table, and the other way round"
    assert set(kinds) == {r["kind"] for _, r in TABLE if r["kind"]} == {"channel", "source", "archive", "board", "instructions", "held-files", "routines",
                                                                        "videos", "reminders"}, "connections-control's object kinds (world-layout REQ-71 but control)"
    assert tabs == ["skills", "costs", "connections"] and {r["tab"] for _, r in TABLE if r["tab"]} == set(tabs)
    assert keys == ["agent", "kind", "chain", "level", "provenance", "resolution", "day"], "the audit block's seven filters, in the bar's order"


@needs_node
def test_the_aliases_read_as_the_route_they_name_and_build_its_one_written_form(tmp_path):
    aliases = [
        ("#/", "#/city"), ("", "#/city"), ("#", "#/city"), ("#/city/", "#/city"), ("#city", "#/city"), ("#inbox", "#/inbox"), ("#/inbox/", "#/inbox"),
        (f"#/p/{P}/", f"#/p/{P}"), (f"#/p/{P}/control", f"#/p/{P}/control/skills"), (f"#/p/{P}/control/", f"#/p/{P}/control/skills"),
        (f"#/p/{P}/card/007", f"#/p/{P}/card/7"), (f"#/p/{P}/agent/ada/", f"#/p/{P}/agent/ada"),
        (f"#/p/{P}/team?agent=ada", f"#/p/{P}/team"),                                  # a query is read on the audit route only
        (f"#/p/{P}/audit?", f"#/p/{P}/audit"),
        (f"#/p/{P}/audit?day=2026-12-17&agent=ada", f"#/p/{P}/audit?agent=ada&day=2026-12-17"),   # the filters in the bar's order
        (f"#/p/{P}/audit?chain=3&request=4", f"#/p/{P}/audit?request=4"),               # the last of chain= and request= wins, as the audit block reads it
    ]
    got = call(tmp_path, [["routes", "canonical", [h]] for h, _ in aliases])
    assert got == [c for _, c in aliases]
    assert call(tmp_path, [["routes", "isCanonical", [h]] for h, c in aliases if h != c]) == [False] * sum(1 for h, c in aliases if h != c)


@needs_node
def test_a_hash_that_names_no_project_is_the_city(tmp_path):
    hashes = ["#/nothing", "#/p", f"#/p/{P.upper()}", "#/p/123", f"#/p/{P}0", "#/p//x", "#/inbox/x", "#/city/x", f"#/q/{P}", "#/agent/ada",
              "#/agent/ada", "javascript:alert(1)", f"//{P}", None, 42, {"hash": f"#/p/{P}"}]
    assert parsed(tmp_path, hashes) == [CITY] * len(hashes)


@needs_node
def test_a_project_hash_whose_rest_matches_no_form_is_the_projects_building(tmp_path):
    rests = [
        "floor/ada", "lobby", "lobby/conversation", "office", "nothing", "agent", "agent/", "agent/-ada", "agent/a%20b", "agent/" + "a" * 65,
        "agent/ada/chat", "card", "card/x", "card/1234567890", "card/-1", "card/1.5", "card/1/2", "request/", "task/abc", "chain/page-1036",
        "agent-decisions/2026-13-01", "agent-decisions/2026-02-30", "agent-decisions/2026-2-3", "agent-decisions/0999-01-01", "agent-decisions/today",
        "control/bad", "control/skills/x", "control/Skills", "edit/x", "guide/x", "team/x", "timelapse/1", "inbox/3", "audit/x",
    ]
    assert parsed(tmp_path, [f"#/p/{P}/{r}" for r in rests]) == [building()] * len(rests)


@needs_node
def test_each_object_id_is_checked_by_the_rule_of_its_kind(tmp_path):
    taken = [("channel", "x"), ("channel", "whatsapp-twilio"), ("channel", "a" * 32), ("channel", "0-"), ("source", "a" * 40), ("source", "notes-2"),
             ("source", "9"), ("board", "a" * 64), ("board", "sales-ops-2"), ("archive", "sources")]
    refused = [
        ("channel", "a" * 33), ("channel", "WhatsApp"), ("channel", "-x"), ("channel", "a_b"), ("channel", ""),
        ("source", "a" * 41), ("source", "-a"), ("source", "a_b"), ("source", "A"),
        ("archive", "source"), ("archive", "project"),
        ("board", "a" * 65), ("board", "area:marketing"), ("board", "Marketing"), ("board", "a--b"), ("board", "-a"), ("board", "a-"), ("board", "rec_eption"),
        ("instructions", "marketing"), ("held-files", "files"), ("routines", "Project"), ("videos", "v1"), ("reminders", ""),
        ("control", "skills"), ("floor", "ada"), ("constructor", "project"), ("toString", "project"), ("__proto__", "project"),
    ]
    got = parsed(tmp_path, [f"#/p/{P}/object/{k}/{i}" for k, i in taken + refused])
    for (kind, ident), result in zip(taken, got[:len(taken)]):
        assert result == route("object", "building", "drawer", project=P, kind=kind, objectId=ident), (kind, ident)
    for (kind, ident), result in zip(refused, got[len(taken):]):
        assert result == building(), f"{kind}/{ident} opens no panel"
    # one segment too many, or too few, opens no panel either
    assert parsed(tmp_path, [f"#/p/{P}/object/channel", f"#/p/{P}/object/channel/x/y", f"#/p/{P}/object"]) == [building()] * 3


@needs_node
def test_the_audit_query_keeps_only_its_closed_keys_and_the_values_that_pass_their_lists(tmp_path):
    cases = [
        ("q=free+text&search=x&agent=ada", {"agent": "ada"}),                               # no free text: an unknown key is left out
        ("kind=chat", {}), ("kind=question", {"kind": "question"}), ("kind=notice", {"kind": "notice"}),
        ("level=N9", {}), ("level=n3", {}), ("level=N0", {"level": "N0"}),
        ("provenance=someone", {}), ("provenance=external", {"provenance": "external"}),
        ("resolution=answered", {}), ("resolution=answered-by-agent", {"resolution": "answered-by-agent"}),
        ("day=2026-02-30", {}), ("day=yesterday", {}), ("day=2024-02-29", {"day": "2024-02-29"}),
        ("agent=%20ada", {}), ("agent=a%2Fb", {}), ("agent=", {}), ("agent=%E0%A4%A", {}),
        ("chain=page-1036", {}), ("request=x", {}), ("chain=1234567890", {}), ("chain=12", {"chain": "chain:12"}),
        ("agent=ada&agent=bruno", {"agent": "bruno"}),
        ("kind=question&&=x&level", {"kind": "question"}),
    ]
    got = parsed(tmp_path, [f"#/p/{P}/audit?{q}" for q, _ in cases])
    for (query, filters), result in zip(cases, got):
        assert result == route("audit", "audit", None, project=P, filters=filters), query


@needs_node
def test_the_audit_route_is_the_audit_blocks_own_link_and_a_builder_drops_a_value_that_fails_its_list(tmp_path):
    chosen = {"day": "2026-12-17", "resolution": "answered-by-agent", "chain": "chain:12", "agent": "clara", "kind": "delivery", "level": "N4",
              "provenance": "person"}
    ours, theirs, chain_link = call(tmp_path, [["routes", "auditHash", [P, chosen]], ["audit", "auditHref", [P, chosen]], ["audit", "chainHref", [P, "12"]]])
    assert ours == theirs, "the route and the audit block write the filters in one order and one form"
    assert chain_link == f"#/p/{P}/chain/12"
    assert call(tmp_path, [["routes", "isCanonical", [theirs]], ["routes", "isCanonical", [chain_link]]]) == [True, True], "the block's links are forms of the routes"
    dropped = call(tmp_path, [["routes", "auditHash", [P, {"agent": "ada", "kind": "gossip", "q": "free text", "day": "2026-13-01"}]]])
    assert dropped == [f"#/p/{P}/audit?agent=ada"]


@needs_node
def test_each_builder_writes_its_rows_hash(tmp_path):
    cases = [
        (["cityHash", []], "#/city"), (["inboxHash", []], "#/inbox"), (["inboxHash", [None]], "#/inbox"), (["inboxHash", [P]], f"#/p/{P}/inbox"),
        (["buildingHash", [P]], f"#/p/{P}"), (["agentHash", [P, "ada"]], f"#/p/{P}/agent/ada"), (["cardHash", [P, 42]], f"#/p/{P}/card/42"),
        (["objectHash", [P, "channel", "whatsapp-cloud"]], f"#/p/{P}/object/channel/whatsapp-cloud"),
        (["objectHash", [P, "held-files", "project"]], f"#/p/{P}/object/held-files/project"),
        (["controlHash", [P]], f"#/p/{P}/control/skills"), (["controlHash", [P, "costs"]], f"#/p/{P}/control/costs"),
        (["editHash", [P]], f"#/p/{P}/edit"), (["guideHash", [P]], f"#/p/{P}/guide"), (["auditHash", [P]], f"#/p/{P}/audit"),
        (["teamHash", [P]], f"#/p/{P}/team"), (["timelapseHash", [P]], f"#/p/{P}/timelapse"), (["requestHash", [P, 7]], f"#/p/{P}/request/7"),
        (["taskHash", [P, 9]], f"#/p/{P}/task/9"), (["chainHash", [P, 12]], f"#/p/{P}/chain/12"),
        (["dayHash", [P, "2026-12-19"]], f"#/p/{P}/agent-decisions/2026-12-19"),
    ]
    assert call(tmp_path, [["routes", fn, args] for (fn, args), _ in cases]) == [h for _, h in cases]


@needs_node
def test_a_builder_given_a_part_that_fails_its_rule_writes_the_nearest_route_that_holds(tmp_path):
    cases = [
        (["buildingHash", ["nope"]], "#/city"), (["agentHash", ["", "ada"]], "#/city"), (["build", [None]], "#/city"), (["build", [{"name": "card"}]], "#/city"),
        (["agentHash", [P, "a b"]], f"#/p/{P}"), (["agentHash", [P, "ada/../x"]], f"#/p/{P}"), (["cardHash", [P, -1]], f"#/p/{P}"),
        (["cardHash", [P, 1.5]], f"#/p/{P}"), (["cardHash", [P, 1234567890]], f"#/p/{P}"), (["cardHash", [P, "42"]], f"#/p/{P}"),
        (["objectHash", [P, "channel", "WhatsApp"]], f"#/p/{P}"), (["objectHash", [P, "control", "skills"]], f"#/p/{P}"),
        (["objectHash", [P, "toString", "project"]], f"#/p/{P}"), (["controlHash", [P, "widening"]], f"#/p/{P}"),
        (["dayHash", [P, "2026-02-30"]], f"#/p/{P}"), (["chainHash", [P, "page-1"]], f"#/p/{P}"), (["build", [{"name": "nothing", "project": P}]], f"#/p/{P}"),
        (["build", [{"name": "toString", "project": P}]], f"#/p/{P}"),
    ]
    assert call(tmp_path, [["routes", fn, args] for (fn, args), _ in cases]) == [h for _, h in cases]


@needs_node
def test_the_parent_of_a_route_is_its_base_and_the_city_has_none(tmp_path):
    hashes = [h for h, _ in TABLE]
    routes = parsed(tmp_path, hashes)
    parents = call(tmp_path, [["routes", "parentHash", [r]] for r in routes])
    for hash_, parent in zip(hashes, parents):
        if hash_ == "#/city":
            assert parent is None
        elif hash_ in ("#/inbox", f"#/p/{P}"):
            assert parent == "#/city", hash_
        else:
            assert parent == f"#/p/{P}", f"{hash_} closes to its building"


@needs_node
def test_switching_project_keeps_an_agents_drawer_only_where_the_agent_is_and_otherwise_opens_the_building(tmp_path):
    agent, card, audit_ = parsed(tmp_path, [f"#/p/{P}/agent/ada", f"#/p/{P}/card/4", f"#/p/{P}/audit?agent=ada"])
    got = call(tmp_path, [["routes", "switchHash", [agent, Q, True]], ["routes", "switchHash", [agent, Q, False]], ["routes", "switchHash", [card, Q, True]],
                          ["routes", "switchHash", [audit_, Q]], ["routes", "switchHash", [CITY, Q]]])
    assert got == [f"#/p/{Q}/agent/ada", f"#/p/{Q}", f"#/p/{Q}", f"#/p/{Q}", f"#/p/{Q}"]


@needs_node
def test_a_focus_change_of_the_camera_builds_its_route_and_the_city_form_closes_to_the_city_or_the_inbox(tmp_path):
    inbox, agent, plain = parsed(tmp_path, [f"#/p/{P}/inbox", f"#/p/{P}/agent/ada", CITY])
    got = call(tmp_path, [["routes", "focusHash", [inbox, Q, False]], ["routes", "focusHash", [agent, Q, True]], ["routes", "focusHash", [agent, Q, False]],
                          ["routes", "focusHash", [plain, Q, False]], ["routes", "cityFormOf", [inbox]], ["routes", "cityFormOf", [agent]], ["routes", "cityFormOf", [plain]]])
    assert got == [f"#/p/{Q}/inbox", f"#/p/{Q}/agent/ada", f"#/p/{Q}", f"#/p/{Q}", "#/inbox", "#/city", "#/city"], \
        "the inbox keeps its form between projects and the agent where it is; every other route is the project's building and closes to the city"


def test_the_module_is_pure_and_typed():
    text = ROUTES.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n")
    imports = re.findall(r'^import\b[^;]*?from\s+"([^"]+)";', text, re.M)
    assert imports == ["../blocks/audit-model.js"], "the routes read the audit block's closed lists and nothing else"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    for word in ("document", "window", "location", "history", "sessionStorage", "localStorage", "fetch", "api.js", "addEventListener"):
        assert not re.search(r"\b" + re.escape(word) + r"\b", code), f"routes.js names {word}: it is a pure parser and builder"
