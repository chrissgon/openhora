"""Tests of the world of the new page (`interface/js/app/world.js`, package B-2 of the new interface): a project's building as SCREEN-3's backdrop takes
it, built from the project's answers (the rooms in the twin list's order of world-layout REQ-82, one figure per agent with its state, decisions and look,
the tabs at every room's place in the plan, the figures at their room's desks, the break room's spots and the board, the cap of 24 drawn figures, the empty state's building), its painter, the agents'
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
ORIGIN = (320, 256)  # the building's top left in the picture (the outside's west and north margins)
SPOT_TO_POINT = (12, 34)  # a figure's top left is its spot minus the anchor of the character's art
ROOM_PX = (256, 192)
MAX_FIGURES = 24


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
    script = ('import * as W from "@JS@/app/world.js";\nimport * as P from "@JS@/office/building/plan.js";\nimport * as C from "@JS@/app/models/chrome.js";\nimport * as B from "@JS@/blocks/bust.js";\nimport * as R from "@JS@/app/routes.js";\n'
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


def area_keys(agents: dict) -> list:
    return [k for k, _ in areas(agents) if k != "reception"]


def slot_px(slot: int) -> dict:
    """The plan's rectangle of the area room of a slot, in building pixels: two columns of the core, then one column for every two slots."""
    return {"x": (2 + slot // 2) * ROOM_PX[0], "y": 0 if slot % 2 == 0 else 272, "w": ROOM_PX[0], "h": ROOM_PX[1]}


def plan_of(tmp_path: Path, own=None) -> dict:
    """The plan the world was made from, cut to what the cases read: each room's role, key, rectangle, desk spots and board, and the idle spots."""
    out = node(tmp_path, """
const plan = W.worldOf({ entry: E, reads: READS }).plan;
out.rooms = plan.rooms.map((r) => ({ role: r.role, key: r.key, px: r.px, desks: r.desks.map((d) => ({ x: d.x, y: d.y, dir: d.dir, sortY: d.sortY ?? null })),
  board: r.board ? { x: r.board.x, y: r.board.y, dir: r.board.dir, sortY: r.board.sortY ?? null } : null, marker: r.marker, lit: r.lit }));
out.idle = plan.idle.map((s) => ({ x: s.x, y: s.y, dir: s.dir, sortY: s.sortY ?? null }));
""", E=ENTRY, READS=reads() if own is None else own)
    return out


def point(spot: dict) -> dict:
    return {"x": ORIGIN[0] + spot["x"] - SPOT_TO_POINT[0], "y": ORIGIN[1] + spot["y"] - SPOT_TO_POINT[1]}


def depth(spot: dict) -> float:
    """The sort line of a figure at a spot: the spot's own (a seat sorts just after its furniture), else where its feet stand."""
    return ORIGIN[1] + (spot["sortY"] if spot.get("sortY") is not None else spot["y"])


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
    assert imports == ["./models/chrome.js", "./models/card.js", "../blocks/bust.js", "../blocks/world-dress-date.js", "./routes.js", "../office/look.js", "../office/building/plan.js", "./dress.js", "../office/idle-spots.js"], \
        "the world reads the chrome's state rules, the card's open rows (the owl's oldest decision), the bust's owl marker (the reception's avatar), the dress's date rule, the routes, the office's looks, the building's plan, the dress's decor and the idle life's spots, nothing else"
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
def test_every_room_has_a_tab_at_its_plan_place_and_no_caption(tmp_path):
    made = world(tmp_path)
    plan = plan_of(tmp_path)
    by_id = {r["id"]: r for r in made["rooms"]}
    role_id = {"reception": "reception", "archive": FIXED["archive"], "control": FIXED["control"], "break": FIXED["break"]}
    for room in plan["rooms"]:
        if room["role"] == "corridor" or (room["role"] == "area" and room["key"] is None):  # the corridor, and the unused slot (WP-1e) which has no tab
            continue
        room_id = role_id.get(room["role"]) or room["key"]
        assert by_id[room_id]["at"] == {"x": ORIGIN[0] + room["px"]["x"], "y": ORIGIN[1] + room["px"]["y"]}, f"{room_id}'s tab stands at its room's top left corner"
    assert all(r["at"] for r in made["rooms"]), "every room is drawn now"
    assert "notes" not in made and "markers" not in made


@needs_node
def test_each_area_takes_its_slot_in_the_configurations_order(tmp_path):
    agents = copy.deepcopy(AGENTS)
    agents["agents"].append(agent_row("writer", "marketing"))
    own = reads(agents=agents)
    plan = plan_of(tmp_path, own)
    keys = area_keys(agents)
    area_rooms = [r for r in plan["rooms"] if r["role"] == "area"]
    assert [r["key"] for r in area_rooms] == keys, "one room per area, in the configuration's order"
    assert [r["px"] for r in area_rooms] == [slot_px(i) for i in range(len(keys))]
    ids = [r["id"] for r in world(tmp_path, own)["rooms"]]
    assert len(ids) == len(set(ids)), "every room's id is unique (`area:<key>` in the plan, the area's key here)"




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
        assert figure["look"] == out["looks"][name], "the office's look of the agent's name; the reception's owl has no character look"
        assert figure["step"] is None, "no step bubble until the doing-now read (G-24)"
    owl = next(f for f in made["figures"] if f["id"] == PLANNING)
    assert owl["kind"] == "owl" and owl["drawn"]["pose"] == "sit", "the Reception's agent is the owl, drawn on its desk (WP-6)"
    assert all("kind" not in f for f in made["figures"] if f["id"] != PLANNING), "every other figure is an agent"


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
def test_a_figure_sits_at_its_rooms_desk_and_an_idle_one_stands_in_the_break_room(tmp_path):
    agents = copy.deepcopy(AGENTS)
    added = {"m-work": "marketing", "m-wait": "marketing", "m-queue": "marketing", "m-off": "marketing", "m-idle": "marketing", "r-idle": "research",
             "r-work": "research"}
    agents["agents"].extend(agent_row(n, p) for n, p in added.items())
    for row in agents["agents"]:
        if row["name"].startswith(("m-", "r-")):
            row["max_parallel"] = 4
    next(a for a in agents["agents"] if a["name"] == "m-off")["enabled"] = False
    next(a for a in agents["agents"] if a["name"] == "m-queue")["queued"] = 1
    status = copy.deepcopy(STATUS)
    status["requests"].append({"id": 990, "state": "running", "title": "t", "routing": None,
                               "tasks": [{"id": 991, "agent": "m-work", "state": "running", "title": "a"}, {"id": 992, "agent": "r-work", "state": "running", "title": "b"}]})
    pending = copy.deepcopy(PENDING)
    pending["pending"].append({"id": 999, "kind": "review", "agent": "m-wait", "created_at": "2026-12-19T00:00:00Z"})
    own = reads(agents=agents, status=status, pending=pending)
    made = world(tmp_path, own)
    plan = plan_of(tmp_path, own)
    fig = {f["id"]: f for f in made["figures"]}
    assert {k: fig[k]["state"] for k in added} == {"m-work": "working", "m-wait": "waiting", "m-queue": "queued", "m-off": "off", "m-idle": "idle",
                                                  "r-idle": "idle", "r-work": "working"}
    rooms = {r["key"]: r for r in plan["rooms"] if r["role"] == "area"}
    marketing = rooms["marketing"]
    names = [n for k, ns in areas(agents) if k == "marketing" for n in ns]
    home = {n: marketing["desks"][i] for i, n in enumerate(names) if i < len(marketing["desks"])}
    assert len(marketing["desks"]) == 4 and marketing["lit"], "four parallel slots give four desks in one row"
    for name, pose in (("m-work", "type"), ("m-queue", "wait")):
        assert fig[name]["drawn"] == {"pose": pose, "dir": home[name]["dir"], "seated": True, "at": point(home[name]), "depth": depth(home[name])}
    assert fig["m-wait"]["drawn"] == {"pose": "raise_hand", "dir": "up", "at": point(marketing["board"]), "depth": depth(marketing["board"])}, "the first agent that waits stands at its room's board"
    assert fig["m-off"]["drawn"] == {"pose": "sit", "dir": home["m-off"]["dir"], "seated": True, "at": point(home["m-off"]), "depth": depth(home["m-off"])}
    idle = [f["drawn"] for f in made["figures"] if f["state"] == "idle"]
    assert {fig["m-idle"]["drawn"]["pose"], fig["r-idle"]["drawn"]["pose"]} == {"stand"}, "idle agents stand in the break room (REQ-59)"
    assert [d["at"] for d in idle] == [point(s) for s in plan["idle"][:len(idle)]], "the next free spot of the break room, in the order the rooms come"
    assert [d["dir"] for d in idle] == [s["dir"] for s in plan["idle"][:len(idle)]]
    research = [n for k, ns in areas(agents) if k == "research" for n in ns]
    assert fig["r-work"]["drawn"]["at"] == point(rooms["research"]["desks"][research.index("r-work")]), "a working agent types at its own desk"


@needs_node
def test_a_second_agent_that_waits_sits_at_its_desk_when_the_board_is_taken(tmp_path):
    agents = copy.deepcopy(AGENTS)
    agents["agents"].extend(agent_row(n, "marketing") for n in ("w-1", "w-2"))
    for row in agents["agents"]:
        if row["name"].startswith("w-"):
            row["max_parallel"] = 2
    pending = copy.deepcopy(PENDING)
    pending["pending"].extend({"id": 900 + i, "kind": "review", "agent": n, "created_at": "2026-12-19T00:00:00Z"} for i, n in enumerate(("w-1", "w-2")))
    own = reads(agents=agents, pending=pending)
    made = world(tmp_path, own)
    plan = plan_of(tmp_path, own)
    room = next(r for r in plan["rooms"] if r["key"] == "marketing")
    first, second = (next(f for f in made["figures"] if f["id"] == n)["drawn"] for n in ("w-1", "w-2"))
    assert first["at"] == point(room["board"]) and first["dir"] == "up"
    assert second == {"pose": "raise_hand", "dir": room["desks"][1]["dir"], "seated": True, "at": point(room["desks"][1]), "depth": depth(room["desks"][1])}


def crowd(agents_per_area: int = 3, areas_count: int = 10):
    agents = copy.deepcopy(AGENTS)
    agents["agents"] = [a for a in agents["agents"] if a["name"] == PLANNING]
    for a in range(areas_count):
        for i in range(agents_per_area):
            row = agent_row(f"a{a}-{i}", f"area-{a}")
            row["max_parallel"] = 4
            row["queued"] = 1
            agents["agents"].append(row)
    return agents


@needs_node
def test_past_24_drawn_agents_the_rest_keep_their_twin_entries_only(tmp_path):
    agents = crowd()
    made = world(tmp_path, reads(agents=agents))
    named = [f for f in made["figures"] if f["id"] != PLANNING]
    assert len(named) == 30, "every agent is in the twin list"
    drawn = [f for f in named if "drawn" in f]
    assert len(drawn) == MAX_FIGURES, "the picture draws 24 figures at most"
    assert [f["id"] for f in drawn] == [f["id"] for f in named[:MAX_FIGURES]], "the first 24 in room order are the drawn ones"
    assert made["notDrawn"] == 6


@needs_node
def test_an_agents_desk_does_not_depend_on_the_others_states(tmp_path):
    agents = copy.deepcopy(AGENTS)
    for name in ("m-1", "m-2", "m-3"):
        row = agent_row(name, "marketing")
        row["queued"] = 1
        row["max_parallel"] = 4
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
    plan = plan_of(tmp_path, reads(agents=agents))
    wanted = [r["marker"] for r in plan["rooms"] if r["marker"]]
    assert len(wanted) == 2, "the plan marks the two area rooms the empty building would hold"
    # a marker is 24 art pixels high and 24 wide: it stands where a figure at the room's first desk would, its bottom edge on the desk's spot
    assert made["markers"] == [{"x": ORIGIN[0] + m["x"] - 12, "y": ORIGIN[1] + m["y"] - 24} for m in wanted]
    assert "notes" not in made, "no caption of art the port lacks"
    assert "notDrawn" not in made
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
out.owl = [W.agentLook("planning"), W.agentLook("Reception")].map((x) => x === B.OWL_LOOK);
out.figure = W.characterLook("planning") === undefined;
""", NAMES=names)
    assert out["same"] is True
    assert out["reception"] == [False, False, True], "the avatar lookup hands the reception's owl marker, and none for an empty name"
    assert out["owl"] == [True, True] and out["figure"] is True, "the owl marker is the avatars'; the figure's character look stays none"
    figures = world(tmp_path, reads())["figures"]
    assert next(f for f in figures if f["id"] == PLANNING)["kind"] == "owl", "the Reception has no look and is drawn as the owl"


@needs_node
def test_the_painter_paints_once_per_dress_and_plan(tmp_path):
    out = node(tmp_path, """
import * as D from "@JS@/app/dress.js";
const plan = W.worldOf({ entry: E, reads: READS }).plan;
const plain = D.paintPlan(null, plan);
const winter = D.paintPlan("winter", plan);
const bigger = D.paintPlan(null, P.planBuilding([{ key: "a", desks: 1 }, { key: "b", desks: 1 }, { key: "c", desks: 1 }, { key: "d", desks: 1 }, { key: "e", desks: 1 }]));
out.size = [plain.w, plain.h, winter.w, winter.h, bigger.w, bigger.h];
out.kept = plain === D.paintPlan(null, plan);
out.differs = plain.data.some((v, i) => v !== winter.data[i]);
out.stand = D.paintPlan(null) === D.paintDress(null);
""", E=ENTRY, READS=reads())
    assert out["size"][:4] == [1664, 1104, 1664, 1104], "the 1024 by 464 interior inside the margins of the outside: 320 and 256 round it"
    assert out["size"][4:] == [(2 + 3) * 256 + 640, 1104], "five areas take three project columns: the picture grows with the building"
    assert out["kept"] is True and out["differs"] is True
    assert out["stand"] is True, "with no plan the painter gives the plain stand-in building"


# --- the building view takes the world ---------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_building_view_draws_the_world_of_the_fixtures(tmp_path):
    body = """
import "@FAKE@";
import { buildingBackdrop } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
import { paintPlan } from "@JS@/app/dress.js";
const world = W.worldOf({ entry: E, reads: READS });
const el = buildingBackdrop({ world, paint: paintPlan })("desk");
console.log(JSON.stringify({
  tabs: Array.from(el.querySelectorAll("[data-room]")).map((n) => n.getAttribute("data-room")),
  figures: Array.from(el.querySelectorAll("[data-agent]")).map((n) => n.getAttribute("data-agent")),
  drawn: world.figures.filter((f) => f.drawn && (f.look || f.kind === "owl")).map((f) => f.id),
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


@needs_node
def test_past_24_the_building_twin_says_how_many_more_agents_are_not_drawn(tmp_path):
    body = """
import "@FAKE@";
import { buildingBackdrop } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
import { paintPlan } from "@JS@/app/dress.js";
const texts = (el) => Array.from(el.querySelectorAll(".wb-blk-wp-twin-btn")).map((n) => n.textContent);
const crowded = W.worldOf({ entry: E, reads: CROWD });
const own = W.worldOf({ entry: E, reads: READS });
console.log(JSON.stringify({
  notDrawn: crowded.notDrawn, ownNotDrawn: own.notDrawn === undefined ? 0 : own.notDrawn,
  crowded: texts(buildingBackdrop({ world: crowded, paint: paintPlan })("desk")),
  own: texts(buildingBackdrop({ world: own, paint: paintPlan })("desk")),
}));
"""
    for k, v in {"E": ENTRY, "READS": reads(), "CROWD": reads(agents=crowd())}.items():
        body = f"const {k} = {json.dumps(v)};\n" + body
    out = run_node(tmp_path, body)
    assert out["notDrawn"] == 6 and out["ownNotDrawn"] == 0
    assert any("24 agents" in t and "6 more agents are not drawn; they are listed below." in t for t in out["crowded"]), out["crowded"][:2]
    assert not any("more agent" in t for t in out["own"]), "no entry says it when every agent is drawn or has no place by itself"


@needs_node
def test_agents_sharing_a_room_each_get_a_desk_and_the_ones_past_the_fourth_are_not_drawn(tmp_path):
    def shared(count: int) -> dict:
        agents = copy.deepcopy(AGENTS)
        agents["agents"] = [a for a in agents["agents"] if a["name"] == PLANNING]
        for i in range(count):
            row = agent_row(f"s-{i}", "shared")
            row["max_parallel"] = 1
            row["queued"] = 1
            agents["agents"].append(row)
        return agents

    three = world(tmp_path, reads(agents=shared(3)))
    mine = [f for f in three["figures"] if f["id"].startswith("s-")]
    assert len([f for f in mine if "drawn" in f]) == 3 and len({(f["drawn"]["at"]["x"], f["drawn"]["at"]["y"]) for f in mine}) == 3, "a desk each"
    assert len([r for r in three["plan"]["rooms"] if r["key"] == "shared"][0]["desks"]) == 3
    assert "notDrawn" not in three
    six = world(tmp_path, reads(agents=shared(6)))
    assert len([f for f in six["figures"] if f["id"].startswith("s-") and "drawn" in f]) == 4
    assert six["notDrawn"] == 2, "the two agents with no desk are counted like the ones past the cap"


@needs_node
def test_the_world_carries_each_figures_room_and_the_idle_spots_in_world_pixels(tmp_path):
    made = world(tmp_path)
    assert all(isinstance(f["roomId"], str) and f["roomId"] for f in made["figures"]), "every figure names the room it belongs to (WP-IDLE)"
    spots = made["idleSpots"]
    assert spots and {s["kind"] for s in spots} >= {"coffee", "sofa", "pingpong", "talk", "water", "shelf"}
    plan = plan_of(tmp_path)
    kinds = node(tmp_path, "const p = W.worldOf({ entry: E, reads: READS }); out.k = p.plan.idle.length;", E=ENTRY, READS=reads())
    assert kinds["k"] == 44
    assert all(s["x"] == s["x"] and isinstance(s["depth"], (int, float)) for s in spots)
    assert plan["idle"], "the plan still gives the homes"


@needs_node
def test_idle_figures_stand_on_the_break_rooms_homes(tmp_path):
    agents = copy.deepcopy(AGENTS)
    agents["agents"].extend(agent_row(n, "marketing") for n in ("i-1", "i-2", "i-3"))
    own = reads(agents=agents)
    made = world(tmp_path, own)
    plan = plan_of(tmp_path, own)
    idle = [f["drawn"] for f in made["figures"] if f["state"] == "idle"]
    assert len(idle) >= 3
    homes = {(p["x"], p["y"]) for p in map(point, plan["idle"])}
    assert all((d["at"]["x"], d["at"]["y"]) in homes for d in idle), "each idle figure's place is one of the 44 homes"


# --- the building at another origin (CW3: the world's interiors are drawn alone, at the footprint's own corner) -----------------------------------------


@needs_node
def test_worldof_takes_the_buildings_origin_and_defaults_to_the_pictures(tmp_path):
    out = node(tmp_path, """
const at = (origin) => W.worldOf({ entry: E, reads: READS, ...(origin ? { origin } : {}) });
const home = at(null), explicit = at({ x: W.ORIGIN.x, y: W.ORIGIN.y }), zero = at({ x: 0, y: 0 }), far = at({ x: 1000, y: -40 });
out.same = JSON.stringify(home) === JSON.stringify(explicit);
out.origins = [home.origin, zero.origin, far.origin];
out.buildings = [zero.building, far.building, home.building];
const strip = (w, o) => JSON.stringify({ rooms: w.rooms.map((r) => [r.id, r.at.x - o.x, r.at.y - o.y]), figures: w.figures.map((f) => [f.id, f.drawn ? [f.drawn.at.x - o.x, f.drawn.at.y - o.y, f.drawn.depth - o.y] : null, f.reach ? [f.reach.x - o.x, f.reach.y - o.y] : null]),
  idle: w.idle.map((p) => [p.x - o.x, p.y - o.y]), spots: w.idleSpots.map((s) => [s.x - o.x, s.y - o.y, s.depth - o.y]), seed: w.seed });
out.moved = [strip(home, W.ORIGIN) === strip(zero, { x: 0, y: 0 }), strip(home, W.ORIGIN) === strip(far, { x: 1000, y: -40 })];
out.counts = [home.figures.filter((f) => f.drawn).length, zero.figures.filter((f) => f.drawn).length];
out.planSame = JSON.stringify(home.plan) === JSON.stringify(zero.plan);
""", E=ENTRY, READS=reads())
    assert out["same"], "no origin is the picture's origin, as before"
    assert out["origins"] == [{"x": 320, "y": 256}, {"x": 0, "y": 0}, {"x": 1000, "y": -40}]
    assert out["buildings"][0] == {"x": 0, "y": 0, "w": out["buildings"][2]["w"], "h": out["buildings"][2]["h"]} and out["buildings"][1]["x"] == 1000
    assert out["moved"] == [True, True], "every point of the world is the plan's plus the origin: rooms, figures, depths, reach, the idle homes and spots"
    assert out["counts"][0] == out["counts"][1] > 0 and out["planSame"], "the origin moves points only"
