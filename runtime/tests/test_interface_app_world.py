"""Tests of the world of the new page (`interface/js/app/world.js`, package B-2 of the new interface): a project's building as SCREEN-3's backdrop takes
it, built from the project's answers (the rooms in the twin list's order of world-layout REQ-82, one figure per agent with its state, decisions and look,
the tabs and figures only where the ported art holds their place, the caption of the art it lacks, the empty state's building), its painter, the agents'
look from `js/office/look.js` and the route each room opens (REQ-4). The module is pure, so it runs under Node over the demo fixtures
(`interface/js/mocks/fixtures/`, the real operations' answers). Every name, id and count a case checks is read from those fixture files and worked out here,
never typed as a literal (the plan's section 6, rule 3b); the cases of the figures' places change copies of the fixtures' own answers. One case draws the
world in the building view's backdrop over the fake document.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_world.py
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from test_interface_blocks import INTERFACE, needs_node, run_node

WORLD = INTERFACE / "js" / "app" / "world.js"
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"

PLANNING = "planning"
# the ids of the rooms that are not a board, and the art's geometry, as world.js states them (its contract with the C-1 mount and the screen)
FIXED = {"archive": "place:archive", "control": "place:control", "break": "place:break-room"}
BOARD = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
BREAK_ROOM_BOX = (310, 660)
AREA_ROOM_BOX = (670, 1000)
FIGURE = (24, 34)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
STATUS = fixture("status")
AGENTS = fixture("agents")
PENDING = fixture("pending")
ENTRY = PROJECTS["projects"][0]
PID = ENTRY["id"]


def reads(**changes) -> dict:
    """The project's answers as the fixtures hold them, with `changes` replacing a read (None leaves it out)."""
    own = {"status": STATUS, "agents": AGENTS, "pending": PENDING}
    own.update(changes)
    return {k: v for k, v in own.items() if v is not None}


def node(tmp_path: Path, body: str, **values) -> dict:
    """Run `body` (it sets `out`) with the world as `W`, the chrome's models as `C`, the routes as `R` and the looks as `L`; `values` become constants."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in values.items())
    script = ('import * as W from "@JS@/app/world.js";\nimport * as C from "@JS@/app/models/chrome.js";\nimport * as R from "@JS@/app/routes.js";\n'
              f'import * as L from "@JS@/office/look.js";\n{consts}const out = {{}};\n{body}\nconsole.log(JSON.stringify(out));\n')
    return run_node(tmp_path, script)


def world(tmp_path: Path, own=None, entry=ENTRY, setting="important") -> dict | None:
    return node(tmp_path, "out.world = W.worldOf({ entry: E, reads: READS, setting: S });", E=entry, READS=reads() if own is None else own, S=setting)["world"]


# --- what the fixtures say, worked out here --------------------------------------------------------------------------------------------------------


def owner(row: dict) -> str:
    return row.get("agent") or PLANNING


def area_key(agent: dict) -> str:
    return "reception" if agent["name"] == PLANNING else (agent.get("pack") or agent["name"])


def area_name(key: str) -> str:
    if key == "reception":
        return "Reception"
    words = re.sub(r"[-_]+", " ", key).strip()
    return words[:1].upper() + words[1:] if words else key


def areas(agents: dict) -> list:
    """[(key, [agent names])] in the configuration's order, the reception's room first."""
    ordered = [a for a in agents["agents"] if a["name"] == PLANNING] + [a for a in agents["agents"] if a["name"] != PLANNING]
    rooms: dict = {}
    for a in ordered:
        rooms.setdefault(area_key(a), []).append(a["name"])
    return list(rooms.items())


def shown(name: str) -> str:
    return "Reception" if name == PLANNING else name


def art_area(agents: dict) -> str | None:
    keys = [k for k, _ in areas(agents) if k != "reception"]
    return "marketing" if "marketing" in keys else (keys[0] if keys else None)


def agent_row(name: str, pack: str) -> dict:
    """A copy of the fixtures' first area agent under another name and pack."""
    row = copy.deepcopy(next(a for a in AGENTS["agents"] if a["name"] != PLANNING))
    row.update({"name": name, "pack": pack, "queued": 0, "enabled": True, "acting_mode": None})
    return row


# --- the module stays pure ---------------------------------------------------------------------------------------------------------------------------


def test_the_module_is_type_checked_and_pure():
    text = WORLD.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n"), "a new module of js/app carries the pragma"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    imports = re.findall(r'^\s*import\b.*?from\s+"([^"]+)"', code, re.M)
    assert imports == ["./models/chrome.js", "../blocks/world-dress-date.js", "./routes.js", "../office/look.js", "../office/art/decor/scenes.js"], \
        "the world reads the chrome's state rules, the dress's date rule, the routes, the office's looks and the ported art, nothing else"
    dress = (WORLD.parent.parent / "blocks" / "world-dress-date.js").read_text(encoding="utf-8")
    assert not re.findall(r'^\s*import\b', dress, re.M), "the dress's date rule is pure: it imports nothing"
    for word in ("document", "window", "location", "history", "localStorage", "sessionStorage", "fetch(", "setTimeout", "addEventListener", "api."):
        assert word not in code, f"the world is pure: `{word}` is the shell's or a mount's"


def test_the_fixtures_hold_what_the_cases_need():
    assert ENTRY["config"]["accepted"] is True
    assert any(a["name"] == PLANNING for a in AGENTS["agents"]) and any(a["name"] != PLANNING for a in AGENTS["agents"])
    assert PENDING["pending"], "the fixtures hold an open decision"


# --- the rooms ---------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_rooms_follow_the_twin_lists_order_with_their_agents_and_waiting_dot(tmp_path):
    made = world(tmp_path)
    rooms = areas(AGENTS)
    area_rooms = [(k, names) for k, names in rooms if k != "reception"]
    expected_ids = ["reception", FIXED["archive"], FIXED["control"], *[k for k, _ in area_rooms], FIXED["break"]]
    assert [r["id"] for r in made["rooms"]] == expected_ids, "REQ-82: the Reception, the Archive, the control room, the areas in order, the break room"
    assert [r["name"] for r in made["rooms"]] == ["Reception", "Archive", "Control room", *[area_name(k) for k, _ in area_rooms], "Break room"]
    counts = dict(rooms)
    by_id = {r["id"]: r for r in made["rooms"]}
    for key, names in rooms:
        assert by_id[key]["agents"] == len(names)
    for fixed in FIXED.values():
        assert by_id[fixed]["agents"] == 0
    owners = {owner(d) for d in PENDING["pending"]}
    for key, names in counts.items():
        assert bool(by_id[key].get("waiting")) == bool(owners & set(names)), f"the amber dot of {key} counts its decisions (REQ-4)"
    assert by_id[FIXED["break"]]["opens"] is False, "the break room's tab opens nothing"
    assert all(r.get("opens", True) for r in made["rooms"] if r["id"] != FIXED["break"])
    assert made["project"] == ENTRY["name"] and made["scale"] == 2 and made["dress"] is None, "no clock read yet (G-6): no dress"
    assert made["setting"] == "important"


@needs_node
def test_only_the_rooms_the_art_holds_have_a_tab_and_the_others_are_named_in_the_caption(tmp_path):
    made = world(tmp_path)
    placed = {r["id"]: r["at"] for r in made["rooms"] if r["at"]}
    assert set(placed) == {art_area(AGENTS), FIXED["break"]}, "the art holds the break room and one area room only"
    assert placed[FIXED["break"]]["x"] == BREAK_ROOM_BOX[0] and placed[art_area(AGENTS)]["x"] == AREA_ROOM_BOX[0]
    [note] = made["notes"]
    assert note["text"].endswith(": building art not exported yet")
    for room in made["rooms"]:
        assert (room["name"] in note["text"]) == (room["at"] is None), f"{room['name']} is in the caption only when the art lacks it"
    assert "markers" not in made


@needs_node
def test_the_marketing_area_takes_the_arts_area_room(tmp_path):
    agents = copy.deepcopy(AGENTS)
    agents["agents"].append(agent_row("writer", "marketing"))
    made = world(tmp_path, reads(agents=agents))
    assert [r["id"] for r in made["rooms"] if r["at"] and r["id"] != FIXED["break"]] == ["marketing"], "the art's area room is drawn as Marketing's"


# --- the figures -------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_one_figure_per_agent_with_its_state_decisions_room_and_look(tmp_path):
    out = node(tmp_path, """
const world = W.worldOf({ entry: E, reads: READS });
out.world = world;
out.states = Object.fromEntries(C.agentStates(READS, true));
out.looks = Object.fromEntries(NAMES.map((n) => [n, n === "planning" ? null : L.lookFor(n.toLowerCase())]));
""", E=ENTRY, READS=reads(), NAMES=[a["name"] for a in AGENTS["agents"]])
    made = out["world"]
    expected = [name for _, names in areas(AGENTS) for name in names]
    assert [f["id"] for f in made["figures"]] == expected, "each agent once, room by room"
    rooms = {name: area_name(key) for key, names in areas(AGENTS) for name in names}
    for figure in made["figures"]:
        name = figure["id"]
        assert figure["name"] == shown(name)
        assert figure["room"] == rooms[name]
        assert figure["state"] == out["states"][name], "the chrome's state words (activity REQ-42) until the live state read (G-21)"
        assert figure["decisions"] == sum(1 for d in PENDING["pending"] if owner(d) == name)
        assert figure["look"] == out["looks"][name], "the office's look of the agent's name; the reception's owl is not drawn yet"
        assert figure["step"] is None, "no step bubble until the doing-now read (G-24)"
    assert "drawn" not in next(f for f in made["figures"] if f["id"] == PLANNING)


@needs_node
def test_the_twin_list_holds_every_room_then_its_figures_once(tmp_path):
    body = """
import "@FAKE@";
import { twinEntries } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
console.log(JSON.stringify({ entries: twinEntries(W.worldOf({ entry: E, reads: READS })) }));
"""
    for k, v in {"E": ENTRY, "READS": reads()}.items():
        body = f"const {k} = {json.dumps(v)};\n" + body
    out = run_node(tmp_path, body)
    entries = out["entries"]
    figures = [e["id"] for e in entries if e["kind"] == "figure"]
    assert sorted(figures) == sorted(a["name"] for a in AGENTS["agents"]), "every agent once in the twin list"
    assert [e["name"] for e in entries if e["kind"] == "room"][:3] == ["Reception", "Archive", "Control room"]


@needs_node
def test_a_figure_is_drawn_only_where_the_art_holds_its_place(tmp_path):
    agents = copy.deepcopy(AGENTS)
    added = {"m-work": "marketing", "m-wait": "marketing", "m-queue": "marketing", "m-off": "marketing", "m-idle": "marketing", "other-idle": "research",
             "other-work": "research"}
    agents["agents"].extend(agent_row(n, p) for n, p in added.items())
    next(a for a in agents["agents"] if a["name"] == "m-off")["enabled"] = False
    next(a for a in agents["agents"] if a["name"] == "m-queue")["queued"] = 1
    status = copy.deepcopy(STATUS)
    status["requests"].append({"id": 990, "state": "running", "title": "t", "routing": None,
                               "tasks": [{"id": 991, "agent": "m-work", "state": "running", "title": "a"}, {"id": 992, "agent": "other-work", "state": "running", "title": "b"}]})
    pending = copy.deepcopy(PENDING)
    pending["pending"].append({"id": 999, "kind": "review", "agent": "m-wait", "created_at": "2026-12-19T00:00:00Z"})
    made = world(tmp_path, reads(agents=agents, status=status, pending=pending))
    fig = {f["id"]: f for f in made["figures"]}
    assert {k: fig[k]["state"] for k in added} == {"m-work": "working", "m-wait": "waiting", "m-queue": "queued", "m-off": "off", "m-idle": "idle",
                                                  "other-idle": "idle", "other-work": "working"}
    poses = {k: (fig[k]["drawn"]["pose"], fig[k]["drawn"]["dir"]) for k in ("m-work", "m-wait", "m-queue")}
    assert poses == {"m-work": ("type", "up"), "m-wait": ("raise_hand", "down"), "m-queue": ("wait", "up")}
    assert fig["m-off"]["drawn"]["pose"] == "sit"
    assert fig["m-idle"]["drawn"]["pose"] == "stand" and fig["other-idle"]["drawn"]["pose"] == "stand", "idle agents walk in the break room (REQ-59)"
    assert "drawn" not in fig["other-work"], "an agent at work in a room the art lacks stays in the twin list"
    for figure in made["figures"]:
        if "drawn" not in figure:
            continue
        assert figure["look"], "only a figure with a look is drawn"
        at = figure["drawn"]["at"]
        box = BREAK_ROOM_BOX if figure["state"] == "idle" else AREA_ROOM_BOX
        assert box[0] <= at["x"] and at["x"] + FIGURE[0] <= box[1] and 0 <= at["y"] and at["y"] + FIGURE[1] <= 292, f"{figure['id']} stands inside its room"
    spots = [(f["drawn"]["at"]["x"], f["drawn"]["at"]["y"]) for f in made["figures"] if "drawn" in f]
    assert len(spots) == len(set(spots)), "no two figures on one spot"


@needs_node
def test_the_art_runs_out_of_places_before_the_twin_list_does(tmp_path):
    agents = copy.deepcopy(AGENTS)
    agents["agents"].extend(agent_row(f"desk-{i}", "marketing") for i in range(12))
    agents["agents"].extend(agent_row(f"rest-{i}", "research") for i in range(12))
    for row in agents["agents"]:
        if row["name"].startswith("desk-"):
            row["enabled"] = False
    made = world(tmp_path, reads(agents=agents))
    desks = [f for f in made["figures"] if f["id"].startswith("desk-")]
    rest = [f for f in made["figures"] if f["id"].startswith("rest-")]
    assert len(desks) == 12 and len(rest) == 12, "every agent is in the twin list"
    assert sum("drawn" in f for f in desks) == 8, "the art's area room has eight desks"
    idle_drawn = sum("drawn" in f for f in made["figures"] if f["state"] == "idle")
    assert idle_drawn == 8, "the break room holds eight idle figures"


@needs_node
def test_an_agents_desk_does_not_depend_on_the_others_states(tmp_path):
    agents = copy.deepcopy(AGENTS)
    for name in ("m-1", "m-2", "m-3"):
        row = agent_row(name, "marketing")
        row["queued"] = 1
        agents["agents"].append(row)
    before = world(tmp_path, reads(agents=agents))
    changed = copy.deepcopy(agents)
    next(a for a in changed["agents"] if a["name"] == "m-1")["queued"] = 0
    after = world(tmp_path, reads(agents=changed))

    def drawn(made, name):
        return next(f for f in made["figures"] if f["id"] == name).get("drawn")

    assert drawn(before, "m-1") and drawn(before, "m-2") and drawn(before, "m-3"), "each queued agent has its own desk"
    assert len({json.dumps(drawn(before, n)["at"]) for n in ("m-1", "m-2", "m-3")}) == 3
    assert drawn(after, "m-1")["pose"] == "stand", "the agent that became idle goes to the break room"
    assert drawn(after, "m-2")["at"] == drawn(before, "m-2")["at"] and drawn(after, "m-3")["at"] == drawn(before, "m-3")["at"], "the others keep their desks"


@needs_node
def test_a_project_not_accepted_draws_every_figure_not_accepted(tmp_path):
    made = world(tmp_path, {**reads(), "notAccepted": True})
    assert {f["state"] for f in made["figures"]} == {"not-accepted"}


# --- the empty and loading states --------------------------------------------------------------------------------------------------------------------


@needs_node
def test_no_area_agent_gives_the_empty_states_building_and_no_agents_read_gives_none(tmp_path):
    agents = {**AGENTS, "agents": [a for a in AGENTS["agents"] if a["name"] == PLANNING]}
    made = world(tmp_path, reads(agents=agents))
    assert [r["id"] for r in made["rooms"]] == ["reception", FIXED["archive"], FIXED["control"], FIXED["break"]], "EDGE-19: those rooms alone"
    assert [f["id"] for f in made["figures"]] == [PLANNING]
    assert len(made["markers"]) >= 1, "the dashed markers where the area rooms would stand"
    [note] = made["notes"]
    assert "no area rooms" in note["text"]
    assert world(tmp_path, reads(agents=None)) is None, "no world until the agents read answers (the loading state)"
    assert world(tmp_path, {}) is None


# --- the routes, the looks and the painter -----------------------------------------------------------------------------------------------------------


@needs_node
def test_each_room_opens_its_board_or_its_panel_and_the_break_room_nothing(tmp_path):
    out = node(tmp_path, """
const world = W.worldOf({ entry: E, reads: READS });
out.routes = world.rooms.map((r) => [r.id, W.roomHash(E.id, r.id)]);
out.expect = world.rooms.map((r) => [r.id, r.id === W.ROOM_IDS.archive ? R.objectHash(E.id, "archive", "sources") : r.id === W.ROOM_IDS.control ? R.controlHash(E.id)
  : r.id === W.ROOM_IDS.breakRoom ? null : R.objectHash(E.id, "board", r.id)]);
out.bad = W.roomHash(E.id, "Not A Key");
out.parsed = out.routes.filter(([, h]) => h).map(([id, h]) => [id, R.parse(h)]);
""", E=ENTRY, READS=reads())
    assert out["routes"] == out["expect"]
    assert out["bad"] is None
    for room_id, route in out["parsed"]:
        assert route["project"] == PID
        if room_id == FIXED["control"]:
            assert route["name"] == "control"
        else:
            assert route["name"] == "object"
    for room_id in FIXED.values():
        assert not BOARD.match(room_id), "no area key can take a fixed room's id"


@needs_node
def test_the_look_of_an_agent_is_the_offices_whatever_the_case_and_none_for_the_reception(tmp_path):
    names = [a["name"] for a in AGENTS["agents"] if a["name"] != PLANNING]
    out = node(tmp_path, """
out.same = NAMES.every((n) => JSON.stringify(W.agentLook(n)) === JSON.stringify(L.lookFor(n.toLowerCase()))
  && JSON.stringify(W.agentLook(n.toUpperCase())) === JSON.stringify(W.agentLook(n)));
out.reception = [W.agentLook("planning"), W.agentLook("Reception"), W.agentLook("")].map((x) => x === undefined);
""", NAMES=names)
    assert out["same"] is True
    assert out["reception"] == [True, True, True]


@needs_node
def test_the_painter_paints_the_outside_once_per_dress(tmp_path):
    out = node(tmp_path, """
const plain = W.paintBuilding(null);
const again = W.paintBuilding(null);
const winter = W.paintBuilding("winter");
out.size = [plain.w, plain.h, winter.w, winter.h];
out.kept = plain === again;
out.differs = plain.data.some((v, i) => v !== winter.data[i]);
""")
    assert out["size"] == [1344, 584, 1344, 584]
    assert out["kept"] is True and out["differs"] is True


# --- the building view takes the world ---------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_building_view_draws_the_world_of_the_fixtures(tmp_path):
    body = """
import "@FAKE@";
import { buildingBackdrop } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
const world = W.worldOf({ entry: E, reads: READS });
const el = buildingBackdrop({ world, paint: W.paintBuilding })("desk");
console.log(JSON.stringify({
  tabs: Array.from(el.querySelectorAll("[data-room]")).map((n) => n.getAttribute("data-room")),
  figures: Array.from(el.querySelectorAll("[data-agent]")).map((n) => n.getAttribute("data-agent")),
  drawn: world.figures.filter((f) => f.drawn && f.look).map((f) => f.id),
  placed: world.rooms.filter((r) => r.at).map((r) => r.id),
  label: el.getAttribute("aria-label"),
}));
"""
    for k, v in {"E": ENTRY, "READS": reads()}.items():
        body = f"const {k} = {json.dumps(v)};\n" + body
    out = run_node(tmp_path, body)
    assert out["tabs"] == out["placed"]
    assert sorted(out["figures"]) == sorted(out["drawn"])
    assert out["label"] == f"{ENTRY['name']}, the building"
