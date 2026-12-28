"""Tests of the interface's demo mode (R4-D1): the real interface with fictional data and no service, built by scripts/build_demo.py from
interface/ and interface/demo/. Offline: no browser, no model, no network. The world, the story and the bridge run headless under Node
with a fake clock and a fake scheduler; the fixtures are compared with what the real operations answer now (the stand-in tree of
standin_tree.py, through scripts/demo_fixtures.py). The built page was looked at in a browser pane by the package's report.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_demo.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

import standin_tree as st

REPO = st.REPO
INTERFACE = REPO / "interface"
DEMO = INTERFACE / "demo"
MOCKS = INTERFACE / "js" / "mocks"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the demo's modules are tested only by their text")
service = st.load("service")
ops = st.load("ops")


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


build_demo = load_script("build_demo")
demo_fixtures = load_script("demo_fixtures")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("built") / "site"
    build_demo.build(out)
    return out


def js_files(root: Path, skip=()):
    """The .js files under `root` except those under a skipped folder: each skip is the first parts of a path, such as ("vendor",)."""
    return [p for p in sorted(root.rglob("*.js")) if not any(p.relative_to(root).parts[:len(prefix)] == prefix for prefix in skip)]


# --- the built page makes no network call ---------------------------------------------------------------------------------------------

NETWORK = re.compile(r"\bfetch\(|XMLHttpRequest|\bWebSocket\b|\bEventSource\b|sendBeacon|\bnew\s+Request\b|https?://|\bimport\(\s*[^\s\"'`]")


def test_the_built_tree_holds_no_network_call_and_its_transport_is_the_demos(built):
    # Every JS file of the built tree, the page's own, the vendored library's and the demo's, holds none of these (the 3D library that was the one
    # exception, vendor/three/, left with the old page at the switch, X-1).
    assert not (built / "vendor" / "three").exists(), "the built tree carries no 3D library"
    offenders = []
    for path in js_files(built):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if NETWORK.search(line):
                offenders.append(f"{path.relative_to(built)}:{number}: {line.strip()[:80]}")
    # the same for the built page's styles and documents: no absolute URL, but the SVG namespace name that the vendored library's own data URIs hold
    for path in sorted(p for p in built.rglob("*") if p.suffix in (".css", ".html")):
        text = path.read_text(encoding="utf-8")
        found = re.findall(r"https?:[^\s'\"]*", text)
        allowed = path.relative_to(built).parts[:2] == ("vendor", "perfectui") and all(f == "http://www.w3.org/2000/svg" for f in found)
        assert not found or allowed, f"{path.relative_to(built)} holds an absolute URL: {found[:2]}"
    assert offenders == []
    assert (built / "js" / "transport.js").read_bytes() == (DEMO / "transport.js").read_bytes(), "the built page's js/transport.js is the demo's"
    assert not (built / "README.md").exists() and not list(built.rglob("tests")), "the built copy has no README and no tests"
    # the page's policy stays default-src 'self': no inline script, no inline style, no handler attribute in the page
    page = (built / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\ssrc=)", page) and "style=" not in page and not re.search(r"\son[a-z]+=", page)
    assert page.index("./demo/boot.js") < page.index("./js/app/main.js"), "boot.js runs before the shell (js/app/main.js)"
    assert page.index('href="./css/screens.css"') < page.index('href="./demo/demo.css"'), "the demo's sheet follows the page's last one"
    assert '<link rel="stylesheet" href="./demo/demo.css">' in page


def test_every_url_of_the_built_page_is_relative_and_every_import_resolves(built):
    # the demo is served from any folder path: no absolute path in the page, and every module import names a file of the built tree
    page = (built / "index.html").read_text(encoding="utf-8")
    for url in re.findall(r'(?:src|href)="([^"]+)"', page):
        assert url.startswith("./"), url
    for path in js_files(built, skip=(("vendor",),)):
        for target in re.findall(r"""(?:import|export)[^;]*?from\s+["']([^"']+)["']|import\(\s*["']([^"']+)["']""", path.read_text(encoding="utf-8")):
            spec = target[0] or target[1]
            assert spec.startswith("."), f"{path.relative_to(built)} imports {spec}: only relative imports"
            assert (path.parent / spec).resolve().is_file(), f"{path.relative_to(built)} imports {spec}, which is not in the built tree"


@needs_node
def test_every_javascript_file_of_the_demo_parses():
    for path in js_files(DEMO):
        done = subprocess.run([NODE, "--check", str(path)], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, f"{path.name}: {done.stderr}"


def test_only_api_js_imports_the_transport_and_only_it_calls_it():
    # a second caller is caught here as a second `fetch(` was: transport.js is imported by api.js alone and `transport(` is called there alone
    allowed = {"js/api.js", "js/transport.js", "demo/transport.js"}
    importers, callers = [], []
    for path in js_files(INTERFACE, skip=(("vendor",),)):
        rel_path = path.relative_to(INTERFACE).as_posix()
        text = path.read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/*")))
        if re.search(r"""from\s+["'](?:\./|\.\./)transport\.js["']|import\(\s*["'][^"']*transport\.js""", code):
            importers.append(rel_path)
        if re.search(r"\btransport\(", code):
            callers.append(rel_path)
    assert importers == ["js/api.js"], importers
    assert set(callers) <= allowed and "js/api.js" in callers, callers


def test_the_real_interface_has_one_transport_which_is_the_browsers_and_no_switch_to_the_demo():
    transport = (INTERFACE / "js" / "transport.js").read_text(encoding="utf-8")
    code = "\n".join(line for line in transport.splitlines() if not line.lstrip().startswith("//"))
    assert code.count("fetch(") == 1 and "export function transport(url, init)" in code
    assert not re.search(r"localStorage|sessionStorage|location|URLSearchParams|import |demo", code), "nothing in the real transport can switch it"
    api = (INTERFACE / "js" / "api.js").read_text(encoding="utf-8")
    assert not re.search(r"\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon", api) and len(re.findall(r"\btransport\(", api)) == 1
    for path in js_files(INTERFACE, skip=(("vendor",), ("demo",))):
        if path.name != "transport.js":
            assert not re.search(r"\bfetch\(|XMLHttpRequest|\bWebSocket\b|\bEventSource\b|sendBeacon", path.read_text(encoding="utf-8")), path.name
        # its comment says what the build does; the mock world (js/mocks/, the mock rule of api.js) is the demo's world too and says so
        if path.name != "transport.js" and path.relative_to(INTERFACE).parts[:2] != ("js", "mocks"):
            assert "demo" not in path.read_text(encoding="utf-8").lower().replace("demonstrat", ""), f"{path.name} names the demo"
    # the mocks reach the client through one door: api.js imports the mock table, and only the table and the demo's own files hold the world
    importers = sorted(p.relative_to(INTERFACE).as_posix() for p in js_files(INTERFACE, skip=(("vendor",),))
                       if re.search(r"""from\s+["'][^"']*mocks/index\.js["']""", p.read_text(encoding="utf-8")))
    assert importers == ["js/api.js"], importers
    holders = sorted(p.relative_to(INTERFACE).as_posix() for p in js_files(INTERFACE, skip=(("vendor",),))
                     if re.search(r"""from\s+["'][^"']*instance\.js["']""", p.read_text(encoding="utf-8")))
    assert holders == ["demo/boot.js", "demo/transport.js", "js/mocks/index.js"], holders
    page = (INTERFACE / "index.html").read_text(encoding="utf-8")
    assert "demo" not in page.lower(), "the real page does not load the demo"


# --- the service never serves the demo ------------------------------------------------------------------------------------------------


def test_the_service_never_serves_the_demos_files():
    held = types.SimpleNamespace(interface_dir=str(INTERFACE))
    assert service._static(held, "GET", "/js/transport.js")[0] == 200, "the real transport is served"
    for path in ("/demo/world.js", "/demo/boot.js", "/demo/fixtures/status.json", "/demo/demo.css", "/demo/../demo/world.js", "/DEMO/world.js",
                 "/Demo/fixtures/status.json", "/%64emo/world.js", "/demo/", "/demo"):
        assert service._static(held, "GET", path)[0] == 404, path


# --- what is in the demo is fictional ---------------------------------------------------------------------------------------------------

DOMAINS = {"northwind.example", "code.example", "prices.example", "notes-tools.example"}   # notes-tools.example: the imported skill's origin on board s18-c
DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test|local|edu|gov)\b")
EMAIL = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+")
HANDLE = re.compile(r"(?<![\w.])@[A-Za-z0-9_]{2,}")
# the type checker's pragma and the JSDoc tags of the type-checked modules (the screens page's) are words of the language, not handles
JSDOC = re.compile(r"(?<![\w.])@(?:ts-check|typedef|type|param|returns|template|property|callback|satisfies)\b")
# the words a real project or person would leave: built from pieces so that this file is not itself a hit
REAL = re.compile("|".join(["open" + "hora-brand", "bt" + "j", "tel" + "ar", "kyr" + "ios", "chris" + "sgon", "/Us" + "ers/", "/ho" + "me/(?!demo)"]), re.I)


def demo_texts():
    return [p for p in sorted(DEMO.rglob("*")) if p.is_file() and p.suffix in {".js", ".json", ".css"}]


def test_everything_in_the_demo_is_fictional():
    assert demo_texts()
    for path in demo_texts():
        text = path.read_text(encoding="utf-8")
        assert not REAL.search(text), f"{path.relative_to(INTERFACE)} names a real project, person or path"
        for domain in {m.group(0) for m in DOMAIN.finditer(text)}:
            assert domain in DOMAINS and domain.endswith((".example", ".test")), f"{path.relative_to(INTERFACE)}: the domain {domain} is not on the list of fictional ones"
        assert not EMAIL.findall(text) and (path.suffix == ".css" or not HANDLE.findall(JSDOC.sub("", text))), f"{path.relative_to(INTERFACE)} holds an address or a handle"
    # the only person is "Demo Person"; the projects are the screens' three fictional ones (demo/screens-data.js: one dataset, onboarding REQ-39)
    content = (MOCKS / "content.js").read_text(encoding="utf-8")
    assert 'PERSON = "Demo Person"' in content
    assert set(re.findall(r'name: "([a-z0-9-]+-[a-z]+)",\n    folder', content)) == {"northwind-site", "harbor-app", "atlas-docs"}
    screens = (DEMO / "screens-data.js").read_text(encoding="utf-8")
    for project in ("northwind-site", "harbor-app", "atlas-docs"):
        assert f'id: "{project}"' in screens, f"{project} is a project of the screens' dataset"
    agents = set(re.findall(r'\{ name: "([a-z]+)", pack: "[a-z]+"', content))
    assert agents == {"planning", "ada", "bruno", "clara"}, "the Reception and the screens' Ada, Bruno and Clara"
    for name in ("Ada", "Bruno", "Clara"):
        assert f'name: "{name}"' in screens and f'profile("{name}",' in content, f"{name}'s profile gives the name the screens show"


def test_the_skills_fixture_is_the_workbenchs_own_list_with_its_snapshot_commit():
    fixture = json.loads((MOCKS / "fixtures" / "skills.json").read_text(encoding="utf-8"))
    inventory = (REPO / "docs" / "inventory.md").read_text(encoding="utf-8")
    commit = re.search(r"Generated at commit `([0-9a-f]+)`", inventory).group(1)
    assert fixture["snapshot"]["commit"] == commit, "regenerate the fixtures: python3 scripts/demo_fixtures.py --write"
    names = {row["name"] for row in fixture["skills"]}
    assert names == {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
    for row in fixture["skills"]:
        assert [p["model"] for p in row["proof"]] == [m["model"] for m in fixture["models"]], "one pair per model the gate file lists, in its order"


# --- the fixtures are the operations' answers -------------------------------------------------------------------------------------------


def test_the_fixtures_have_the_keys_the_real_operations_answer_now():
    fixtures = demo_fixtures.build()
    assert demo_fixtures.differences(MOCKS / "fixtures", fixtures) == [], "run: python3 scripts/demo_fixtures.py --write"
    # the shapes the page reads are really there: every kind of decision, a request a router run holds, a task that runs
    kinds = {fixtures[f"pending-{k}"]["kind"] for k in ("plan", "question", "review", "effect", "acceptance")}
    assert kinds == {"plan", "question", "review", "effect", "acceptance"}
    assert any(r["routing"] for r in fixtures["status-routing"]["requests"])
    assert any(t["state"] == "running" for r in fixtures["status-live"]["requests"] for t in r["tasks"])


def test_the_generator_refuses_nothing_it_was_not_given_and_prints_its_help():
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "demo_fixtures.py"), "--help"], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0 and "--write" in done.stdout and "--check" in done.stdout
    none = subprocess.run([sys.executable, str(REPO / "scripts" / "demo_fixtures.py")], capture_output=True, text=True, timeout=30)
    assert none.returncode == 2


# --- the build ----------------------------------------------------------------------------------------------------------------------------


def test_the_build_script_prints_its_sizes_refuses_a_full_folder_and_replaces_only_its_own_build(tmp_path):
    out = tmp_path / "site"
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py"), "--out", str(out)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout)
    assert set(report) == {"out", "files", "total_bytes"} and report["total_bytes"] > 1_000_000 and report["files"] > 100 and report["out"] == str(out.resolve())
    again = subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py"), "--out", str(out)], capture_output=True, text=True, timeout=60)
    assert again.returncode == 1 and "not empty" in again.stderr and again.stdout == ""
    assert subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py"), "--out", str(out), "--replace"], capture_output=True, text=True, timeout=60).returncode == 0
    other = tmp_path / "mine"
    other.mkdir()
    (other / "notes.txt").write_text("not a build")
    refused = subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py"), "--out", str(other), "--replace"], capture_output=True, text=True, timeout=60)
    assert refused.returncode == 1 and (other / "notes.txt").is_file(), "--replace removes only an earlier build of the demo"
    helped = subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py"), "--help"], capture_output=True, text=True, timeout=30)
    assert helped.returncode == 0 and "--out" in helped.stdout
    assert subprocess.run([sys.executable, str(REPO / "scripts" / "build_demo.py")], capture_output=True, text=True, timeout=30).returncode == 2


# --- the world, the story and the bridge, headless --------------------------------------------------------------------------------------

HARNESS = r"""
import { createWorld } from "@MOCKS@/world.js";
import { createAutopilot, STEPS } from "@DEMO@/scenario.js";
import { createBridge, commandOf } from "@DEMO@/bridge.js";

const P = "3f9a1c07d2b4";
let now = Date.UTC(2026, 9, 11, 12, 0, 0);
let timers = [];
let next = 1;
const schedule = (fn, ms) => { const id = next++; timers.push({ id, fn, due: now + ms }); return id; };
const cancel = (id) => { timers = timers.filter((t) => t.id !== id); };
let inflight = 0;
const nap = () => new Promise((resolve) => setTimeout(resolve, 3));
const settle = async () => { do { await nap(); } while (inflight > 0); await nap(); };
function watch(world) {
  for (const name of ["apply", "reset"]) {
    const original = world[name];
    world[name] = async (...args) => { inflight += 1; try { return await original(...args); } finally { inflight -= 1; } };
  }
  return world;
}
async function advance(ms) {
  const end = now + ms;
  for (;;) {
    await settle();
    const due = timers.filter((t) => t.due <= end).sort((a, b) => a.due - b.due || a.id - b.id)[0];
    if (!due) break;
    timers = timers.filter((t) => t !== due);
    now = Math.max(now, due.due);
    due.fn();
  }
  now = end;
  await settle();
}
const fresh = (clock = () => now) => watch(createWorld({ now: clock, later: schedule, cancelLater: cancel }));
const get = async (world, path, query = "") => (await world.handle("GET", "/api/v1" + path, new URLSearchParams(query))).body;
const post = async (world, path, body = {}) => world.handle("POST", "/api/v1" + path, new URLSearchParams(), body);
const summary = async (world) => {
  const d = await world.dump();
  return Object.fromEntries(Object.values(d.projects).map((p) => [p.name, {
    requests: p.tasks.filter((t) => t.parent_id === null).map((t) => [t.id, t.title, t.state]),
    tasks: p.tasks.filter((t) => t.parent_id !== null).map((t) => [t.id, t.parent_id, t.key, t.state]),
    pending: p.pending.map((i) => ({ id: i.id, kind: i.kind, status: i.status, actions: i.actions, task: i.task_id, hash: i.payload_sha256 || (i.payload && i.payload.plan_sha256) || null })),
    accepted: p.accepted, routing: p.routing, agents: p.agents.map((a) => [a.name, a.mode, a.runs]),
  }]));
};
const withoutGeneration = (d) => { const { generation, ...rest } = d; return JSON.stringify(rest); };
const out = {};

// 1. the whole story, headless: every step posted in order, the world after each, and the replay back to the first state
{
  const world = fresh(() => Date.UTC(2026, 9, 11, 12, 0, 0));      // a clock that stands still: the replay is compared with the first state
  const posts = [];
  const routes = [];
  const ap = createAutopilot({ world, setRoute: (h) => routes.push(h), schedule, cancel, post: (m) => posts.push(m), reduced: false });
  const first = withoutGeneration(await world.dump());
  const snaps = [];
  let seen = 0;
  let before = null;
  await ap.play();
  for (let i = 0; i < 800 && !posts.some((m) => m.type === "ended"); i++) {
    await advance(100);
    const state = (await summary(world))["northwind-site"];
    while (seen < posts.length) {
      const m = posts[seen++];
      if (before && m.type === "step") snaps.push({ at: "end:" + before.id, route: null, state: before.state });
      snaps.push({ at: m.type + ":" + m.id, route: routes[routes.length - 1], state });
    }
    before = { id: posts.filter((m) => m.type === "step").pop().id, state };
  }
  out.posts = posts.slice(); out.snaps = snaps; out.routes = routes.slice();
  out.ticks = Math.round((now - Date.UTC(2026, 9, 11, 12, 0, 0)) / 1000);
  const last = withoutGeneration(await world.dump());
  out.changed = first !== last;
  await ap.replay();
  ap.pause();
  out.replayEqual = withoutGeneration(await world.dump()) === first;
  out.replayStatus = [ap.status, ap.index, routes[routes.length - 1]];
}

// 2. take over: the autopilot stops, nothing advances, play goes on from the step it stopped in
{
  const world = fresh();
  const posts = [];
  const ap = createAutopilot({ world, setRoute: () => {}, schedule, cancel, post: (m) => posts.push(m) });
  await ap.play();
  await advance(7000);
  const before = posts.length;
  out.tookOver = ap.takeOver();
  await advance(80000);
  out.afterTakeOver = [before, posts.length, ap.status, ap.index, ap.takeOver()];
  await ap.play();
  await advance(1000);
  out.resumed = [ap.status, ap.index, posts.length > before];
}

// 3. reduced motion: nothing advances by itself; play shows the next step at once; goto the step named, with what came before it
{
  const world = fresh();
  const posts = [];
  const routes = [];
  const ap = createAutopilot({ world, setRoute: (h) => routes.push(h), schedule, cancel, post: (m) => posts.push(m), reduced: true });
  await advance(60000);
  const idle = posts.length;
  await ap.play();
  await advance(60000);
  const afterOne = [posts.length, routes.length, timers.length];
  await ap.play();
  await ap.goto(3);
  const snap = (await summary(world))["northwind-site"];
  const cardRoute = routes[routes.length - 1];
  await ap.goto(STEPS.length - 1);
  out.reduced = { idle, afterOne, ids: posts.map((m) => m.type + ":" + m.id), goto3: snap, goto3Route: cardRoute, timers: timers.length, status: ap.status, last: routes[routes.length - 1] };
}

// 4. the approvals: a hash that is not the content's is refused, the content's own is taken, an earlier approval covers nothing new
{
  const world = fresh();
  for (const op of ["type-request", "open-plan"]) await world.apply({ op });
  const plan = (await get(world, `/projects/${P}/pending`)).pending.find((i) => i.kind === "plan");
  const poll = async (job) => { await get(world, `/jobs/${job.job}`); return get(world, `/jobs/${job.job}`); };
  const badPlan = await post(world, `/projects/${P}/pending/${plan.id}/approve`, { sha256: "0".repeat(64) });
  const badPlanJob = await poll(badPlan.body);
  const goodPlan = await post(world, `/projects/${P}/pending/${plan.id}/approve`, { sha256: plan.plan.plan_sha256 });
  const goodPlanJob = await poll(goodPlan.body);
  for (const op of ["finish-build", "release-build", "open-effect"]) await world.apply({ op });
  const effect = (await get(world, `/projects/${P}/pending`)).pending.find((i) => i.kind === "effect");
  const item = await get(world, `/projects/${P}/pending/${effect.id}`);
  const bad = await post(world, `/projects/${P}/pending/${effect.id}/approve`, { sha256: plan.plan.plan_sha256 });
  const badJob = await poll(bad.body);
  const nothing = await post(world, `/projects/${P}/pending/${effect.id}/approve`, {});
  const stillOpen = (await get(world, `/projects/${P}/pending/${effect.id}`)).status;
  const good = await post(world, `/projects/${P}/pending/${effect.id}/approve`, { sha256: item.payload_sha256 });
  const goodJob = await poll(good.body);
  const again = await post(world, `/projects/${P}/pending/${effect.id}/approve`, { sha256: item.payload_sha256 });
  out.approvals = {
    badPlan: [badPlan.status, badPlanJob.state, badPlanJob.error && badPlanJob.error.error], goodPlan: [goodPlan.status, goodPlanJob.state, goodPlanJob.result.plan_sha256 === plan.plan.plan_sha256],
    effectHashIsInBody: item.body.includes(item.payload_sha256) && item.payload_sha256 !== plan.plan.plan_sha256, effectHash: item.payload_sha256,
    bad: [bad.status, badJob.state, badJob.error.error, badJob.error.message.includes(item.payload_sha256)], nothing: [nothing.status, (await poll(nothing.body)).state], stillOpen,
    good: [good.status, goodJob.state, goodJob.result.task_state], again: (await poll(again.body)).state,
    effectBody: item.body, hashLength: item.payload_sha256.length,
  };
}

// 5. every route and write answers with the keys the fixtures have; the demo's refusals have the service's shape
{
  const world = fresh();
  const answers = [];
  const note = (name, answer) => answers.push({ name, status: answer.status, body: answer.body });
  const read = async (path, query) => { const a = await world.handle("GET", "/api/v1" + path, new URLSearchParams(query || "")); if (a.status === 200) note("GET " + path.replace(/\/p?[0-9a-f]{12}/, "/{p}").replace(/\/agents\/[a-z0-9-]+\//, "/agents/{name}/").replace(/\/[0-9]+$/, "/{id}"), a); return a; };
  const write = async (path, body, label) => { const a = await post(world, path, body); note("POST " + (label || path), a); if (a.status === 202) { await get(world, `/jobs/${a.body.job}`); note("GET /jobs/{id}", { status: 200, body: await get(world, `/jobs/${a.body.job}`) }); } return a; };
  const projectPaths = ["status", "pending", "agents", "conversation", "skills", "costs", "connections", "artifacts", "flows", "progress", "version", "commands", "tasks/2", "tasks/1", "pending/1", "artifact?path=docs/design/pricing-cards.md",
    "sources", "reminders", "agents/planning/profile", "agents/clara/profile"];
  const readAll = async () => { await read("/projects"); await read("/versions"); for (const p of ["3f9a1c07d2b4", "a84e6b2f0c19", "5c27d90e81fa"]) for (const path of projectPaths) { const [bare, query] = path.split("?"); await read(`/projects/${p}/${bare}`, query); } };
  await readAll();
  const B = "a84e6b2f0c19";
  const C = "5c27d90e81fa";
  await write(`/projects/${C}/pending/1/answer`, { text: "New users." }, "answer");
  await write(`/projects/${B}/pending/1/release`, {}, "release");
  await write(`/projects/${B}/requests`, { text: "Write the sync page", flow: "write-docs" }, "request-flow");
  const plain = await write(`/projects/${B}/requests`, { text: "Add a crash report screen." }, "request");
  await write(`/projects/${B}/requests/${plain.body.request}/route`, {}, "route");
  await write(`/projects/${B}/conversation`, { text: "Hello there" }, "say");
  await write(`/projects/${B}/conversation`, { text: "/status" }, "say-command");
  await write(`/projects/${B}/agents/ada/mode`, { mode: "stopped" }, "mode-down");
  const sayRequest = (await get(world, `/projects/${B}/conversation`)).messages.filter((m) => m.role === "assistant" && m.task_id).pop().task_id;
  await write(`/projects/${B}/requests/${sayRequest}/cancel`, {}, "cancel");
  for (const op of ["type-request", "open-plan"]) await world.apply({ op });
  const plan = (await get(world, `/projects/${P}/pending`)).pending.find((i) => i.kind === "plan");
  await write(`/projects/${P}/pending/${plan.id}/reject`, { note: "Not now." }, "reject");
  await readAll();
  for (const op of ["type-request", "open-plan", "approve-plan", "finish-build", "release-build", "open-effect"]) await world.apply({ op });
  await readAll();
  const effect = (await get(world, `/projects/${P}/pending`)).pending.find((i) => i.kind === "effect");
  await write(`/projects/${P}/pending/${effect.id}/reject`, {}, "reject-effect");
  const runs = (await get(world, `/projects/${P}/tasks/2`)).runs;
  await write(`/projects/${P}/runs/${runs[0].id}/verdict`, { word: "worked" }, "verdict");
  // the places' writes: a profile written over the text the page read, a proposal rejected by its hash, a source described again
  const ada = (await get(world, `/projects/${P}/agents/ada/profile`));
  await write(`/projects/${P}/agents/ada/profile`, { text: ada.text + "- Asks Clara for the sizes before a page is built.\n", base_sha256: ada.sha256 }, "profile-set");
  const reception = await get(world, `/projects/${P}/agents/planning/profile`);
  await write(`/projects/${P}/agents/planning/profile/reject`, { sha256: reception.proposal.sha256 }, "profile-reject");
  await write(`/projects/${P}/sources/pricing-plans/description`, { description: "The plans and their prices." }, "source-describe");
  const refusals = {};
  for (const [label, path, body] of [["answer-empty", `/projects/${P}/pending/${effect.id}/answer`, { text: "" }], ["go-ahead", `/projects/${P}/tasks/3/go-ahead`, {}], ["hand-over", `/projects/${P}/tasks/3/files`, { name: "a.txt", content_base64: "AA==" }],
    ["sync", `/projects/${P}/sync`, {}], ["dispatch", `/projects/${P}/dispatch`, {}], ["retry-ready", `/projects/${P}/tasks/3/retry`, {}], ["unknown-project", "/projects/ffffffffffff/status", null], ["unknown-route", `/projects/${P}/nothing`, null]]) {
    const a = body === null ? await world.handle("GET", "/api/v1" + path) : await post(world, path, body);
    refusals[label] = [a.status, a.body.error, typeof a.body.message];
  }
  const raw = await world.handle("GET", `/api/v1/projects/${P}/artifact/raw`, new URLSearchParams("path=docs/x.png"));
  refusals.raw = [raw.status, raw.body.error, raw.body.message];
  const up = await post(world, `/projects/${P}/agents/ada/mode`, { mode: "autonomous" });
  note("POST mode-up", up);
  const after = await world.handle("GET", `/api/v1/projects/${P}/status`);
  refusals.unaccepted = [after.status, after.body.error, after.body.next && after.body.next.includes("accept-config"), after.body.message.includes("accepted one is")];
  const list = (await get(world, "/projects")).projects.find((p) => p.id === P);
  const versions = (await get(world, "/versions")).versions[P];
  out.unaccepted = { upBody: up.body, list, versions, keepsOthers: (await world.handle("GET", `/api/v1/projects/${B}/status`)).status };
  await world.reset();
  out.afterReset = [(await world.handle("GET", `/api/v1/projects/${P}/status`)).status, (await get(world, "/versions")).versions[P].version];
  out.answers = answers;
  out.refusals = refusals;
}

// 7. a visitor who takes over and sends a request: the story still reaches its plan, on the request it made, and the visitor's router run ends
{
  const world = fresh();
  const routes = [];
  const ap = createAutopilot({ world, setRoute: (h) => routes.push(h), schedule, cancel, post: () => {} });
  await ap.play();
  await advance(7000);                      // the office step takes 6 s: now in the team step, before the story sends its message
  out.visitorTook = ap.takeOver();
  const sent = await post(world, `/projects/${P}/conversation`, { text: "Hello there" });
  await get(world, `/jobs/${sent.body.job}`);
  const mine = (await get(world, `/projects/${P}/conversation`)).messages.filter((m) => m.task_id).pop().task_id;
  await ap.play();                          // resumes the team step
  await advance(14000);                     // through the team step: the message, its plan card and the plan's approval
  const d = await world.dump();
  const P1 = d.projects[P];
  const story = P1.tasks.find((t) => t.parent_id === null && t.title === "Add the pricing page");
  const storyPlan = P1.pending.find((i) => i.kind === "plan" && story && i.task_id === story.id);
  out.visitor = {
    mine, story: story && story.id, routing: P1.routing, plan: routes.filter((r) => r.includes("/card/")).pop(), storyPlan: storyPlan && storyPlan.id,
    otherPlans: P1.pending.filter((i) => i.kind === "plan" && i !== storyPlan).map((i) => i.id),
    visitorRuns: P1.runs.filter((r) => r.task_id === mine).map((r) => r.status),
    visitorState: P1.tasks.find((t) => t.id === mine).state,
    storyTasks: P1.tasks.filter((t) => t.parent_id === (story && story.id)).map((t) => t.state),
    running: P1.runs.filter((r) => r.status === "running").map((r) => r.task_id),
  };
  // cancelling a request that a router run holds ends that run too
  const again = await post(world, `/projects/${P}/conversation`, { text: "Another line" });
  await get(world, `/jobs/${again.body.job}`);
  const theirs = (await world.dump()).projects[P];
  const held = theirs.routing && theirs.routing.request;
  await post(world, `/projects/${P}/requests/${held}/cancel`);
  const after = (await world.dump()).projects[P];
  out.cancelled = [Boolean(held), after.routing, after.runs.filter((r) => r.task_id === held).map((r) => r.status)];
}

// 6. the bridge: only the same origin and only the window that frames the demo are heard
{
  const heard = [];
  const handlers = [];
  const win = { addEventListener: (type, fn) => handlers.push(fn), removeEventListener: () => {} };
  const parent = { postMessage: (m, origin) => heard.push(["out", m, origin]) };
  const stranger = {};
  const ap = { play: () => heard.push("play"), pause: () => heard.push("pause"), replay: () => heard.push("replay"), goto: (n) => heard.push("goto" + n) };
  const bridge = createBridge({ win, parent, origin: "https://site.example", autopilot: ap });
  const send = (event) => handlers[0](event);
  send({ origin: "https://site.example", source: parent, data: { type: "play" } });
  send({ origin: "https://evil.example", source: parent, data: { type: "pause" } });
  send({ origin: "https://site.example", source: stranger, data: { type: "replay" } });
  send({ origin: "null", source: parent, data: { type: "replay" } });
  send({ origin: "https://site.example", source: parent, data: { type: "goto", step: 3 } });
  send({ origin: "https://site.example", source: parent, data: { type: "format-disk" } });
  send({ origin: "https://site.example", source: parent, data: "play" });
  send({ origin: "https://site.example", source: parent, data: null });
  send({ origin: "https://site.example", source: parent, data: { type: "goto", step: "3" } });
  bridge.post({ type: "ready", steps: STEPS.length });
  const alone = createBridge({ win, parent: win, origin: "https://site.example", autopilot: ap });
  alone.post({ type: "ready" });
  const opaque = createBridge({ win, parent, origin: "null", autopilot: ap });
  handlers[2]({ origin: "null", source: parent, data: { type: "play" } });      // a page with an opaque origin hears nobody
  opaque.post({ type: "ready" });
  out.opaque = [heard.length, opaque.heard, bridge.heard];
  out.bridge = { heard, plain: [commandOf({ origin: "o", source: parent, data: { type: "pause" } }, "o", parent), commandOf({ origin: "o", source: parent, data: { type: "x" } }, "o", parent)] };
}

// 8. the long-form panels' routes are not carried (404 not_mocked, whatever the method); the places answer from the world, and their writes are
// checked against the hash of the exact text the page drew
{
  const world = fresh(() => Date.UTC(2026, 9, 11, 12, 0, 0));
  const status = async (method, path, body = {}) => { const a = await world.handle(method, "/api/v1" + path, new URLSearchParams(), body); return [a.status, a.body.error || null, a.body.message || null]; };
  const longForms = {};
  for (const [method, path] of [["GET", "instructions"], ["POST", "instructions"], ["POST", "instructions/add"], ["GET", "attachments"], ["POST", "attachments/1/add"],
    ["GET", "routines"], ["POST", "routines"], ["POST", "routines/1/approve"], ["GET", "media"], ["POST", "media"], ["GET", "videos/900/captions"], ["POST", "videos"],
    ["GET", "videos/900/still"], ["GET", "video-catalogue"], ["GET", "video-checklist"], ["POST", "video-storyboard"]]) {
    longForms[`${method} ${path}`] = await status(method, `/projects/${P}/${path}`);
  }
  const refusals = { propose: await status("POST", `/projects/${P}/agents/planning/profile/propose`, { text: "x", base_sha256: "none" }) };
  const first = await get(world, `/projects/${P}/agents/planning/profile`);
  const proposal = first.proposal;
  const guards = {};
  guards.acceptOther = await status("POST", `/projects/${P}/agents/planning/profile/accept`, { sha256: first.sha256 });
  guards.acceptNone = await status("POST", `/projects/${P}/agents/planning/profile/accept`, {});
  guards.setStale = await status("POST", `/projects/${P}/agents/planning/profile`, { text: "# Reception\n", base_sha256: "0".repeat(64) });
  guards.setBadBase = await status("POST", `/projects/${P}/agents/planning/profile`, { text: "# Reception\n", base_sha256: "yes" });
  guards.unknownAgent = await status("GET", `/projects/${P}/agents/nobody/profile`);
  guards.unchanged = (await get(world, `/projects/${P}/agents/planning/profile`)).text === first.text;
  // the profile changes under the proposal: accepting it now would overwrite that change, so it is refused and the proposal is kept
  const changed = await world.handle("POST", `/api/v1/projects/${P}/agents/planning/profile`, new URLSearchParams(), { text: first.text + "- One more line.\n", base_sha256: first.sha256 });
  guards.acceptStale = await status("POST", `/projects/${P}/agents/planning/profile/accept`, { sha256: proposal.sha256 });
  const kept = await get(world, `/projects/${P}/agents/planning/profile`);
  out.places = {
    longForms, refusals, guards, first, changed: [changed.status, changed.body.written, changed.body.sha256 === kept.sha256], keptProposal: kept.proposal && kept.proposal.sha256 === proposal.sha256,
    sources: await get(world, `/projects/${P}/sources`), reminders: await get(world, `/projects/${P}/reminders`), otherSources: (await get(world, "/projects/a84e6b2f0c19/sources")).sources,
    ada: await get(world, `/projects/${P}/agents/ada/profile`),
  };
  // the places' writes the page sends change the world (the mock rule: a flow runs end to end), read after the answers above
  const placeWrites = {};
  for (const [label, path, body] of [["source-add", "sources", { source_id: "faq", source_type: "file", origin: "faq.csv" }],
    ["source-import", "sources/faq/files", { name: "faq.csv", content_base64: "cSxhCg==" }], ["source-refresh", "sources/pricing-plans/refresh", {}],
    ["remind", "reminders", { when: "in 2h", text: "x", to: "4be1c0a9d2734be1" }], ["forget", "reminders/1/forget", {}], ["restore", "reminders/1/restore", {}]]) {
    placeWrites[label] = await status("POST", `/projects/${P}/${path}`, body);
  }
  out.places.writes = placeWrites;
  out.places.afterWrites = { sources: (await get(world, `/projects/${P}/sources`)).sources.map((x) => x.id), reminders: await get(world, `/projects/${P}/reminders`) };
  // the proposal accepted by its own hash, over the profile it was made against: the profile is the proposal's text, and no proposal is left
  await world.reset();
  const again = await get(world, `/projects/${P}/agents/planning/profile`);
  const accepted = await world.handle("POST", `/api/v1/projects/${P}/agents/planning/profile/accept`, new URLSearchParams(), { sha256: again.proposal.sha256 });
  const after = await get(world, `/projects/${P}/agents/planning/profile`);
  out.places.accepted = { status: accepted.status, body: accepted.body, text: after.text === again.proposal.text, proposal: after.proposal, hash: after.sha256 === again.proposal.sha256 };
}

console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed")
    folder = tmp_path_factory.mktemp("harness")
    script = folder / "harness.mjs"
    script.write_text(HARNESS.replace("@DEMO@", DEMO.as_uri()).replace("@MOCKS@", MOCKS.as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


STEP_IDS = ["office", "team", "agent", "card", "reception", "archive", "control-room", "spend"]
P = "3f9a1c07d2b4"


@needs_node
def test_the_story_has_onboardings_eight_steps_in_order_with_their_durations_and_a_caption_key_each(run):
    # onboarding REQ-38 over the new screens; the agent-to-agent feed line waits for its read (G-33), so eight steps play (the plan's Q-6)
    scenario = (DEMO / "scenario.js").read_text(encoding="utf-8")
    assert re.findall(r'\{\s*id: "([a-z-]+)", seconds: (\d+), caption: "tour\.([a-z-]+)"', scenario) == [
        (i, s, i) for i, s in zip(STEP_IDS, ["6", "11", "6", "8", "8", "6", "6", "6"])]
    posts = run["posts"]
    assert [m["id"] for m in posts if m["type"] == "step"] == STEP_IDS
    assert [m["step"] for m in posts if m["type"] == "step"] == list(range(8)) and posts[-1]["type"] == "ended" and posts[-1]["id"] == "spend"
    assert all(m["caption"] == f"tour.{m['id']}" for m in posts)
    assert 56 <= run["ticks"] <= 58, "within 60 seconds: 57"


@needs_node
def test_the_story_shows_the_new_screens_routes_and_names_each_decision_by_its_number(run):
    # the office, the team channel and the plan card it opens, Ada's drawer, Bruno's post card, the Reception's board and the acceptance card,
    # the Archive, the control room and its spend meters: every route a route of js/app/routes.js, a decision named by the number the world gave it
    d = run["routes"]
    assert d[0] == f"#/p/{P}" and d[-1] == f"#/p/{P}/control/costs"
    cards = [r for r in d if "/card/" in r]
    assert d == [f"#/p/{P}", f"#/p/{P}/team", cards[0], f"#/p/{P}/agent/ada", cards[1], f"#/p/{P}/object/board/reception", cards[2],
                 f"#/p/{P}/object/archive/sources", f"#/p/{P}/control/skills", f"#/p/{P}/control/costs"]
    assert all(re.fullmatch(rf"#/p/{P}/card/[0-9]+", r) for r in cards) and len(set(cards)) == 3
    by = {s["at"]: s["state"] for s in run["snaps"]}
    pending = {p["id"]: p["kind"] for s in by.values() for p in s["pending"]}
    assert [pending[int(r.rsplit("/", 1)[1])] for r in cards] == ["plan", "effect", "acceptance"]


@needs_node
def test_the_story_moves_the_world_through_valid_states_and_ends_with_the_request_done(run):
    by = {s["at"]: s["state"] for s in run["snaps"]}
    spring = lambda s: next(r for r in s["requests"] if r[1] == "Add the pricing page")  # noqa: E731
    tasks = lambda s: [t[3] for t in s["tasks"] if t[1] == spring(s)[0]]  # noqa: E731
    assert not any(r[1] == "Add the pricing page" for r in by["step:office"]["requests"]), "the office shows the project before the request"
    assert not any(r[1] == "Add the pricing page" for r in by["step:team"]["requests"]), "the team message is sent inside the step"
    plans = [p for p in by["end:team"]["pending"] if p["kind"] == "plan"]
    assert plans and plans[-1]["status"] == "resolved", "the plan card opened by the message is approved by the end of its step"
    assert (spring(by["end:team"])[2], tasks(by["end:team"])) == ("planned", ["running", "planned"])
    assert tasks(by["step:agent"]) == ["running", "planned"], "Ada builds the page while her drawer is shown"
    assert tasks(by["step:card"]) == ["done", "waiting"] and any(p["kind"] == "effect" and p["status"] == "open" for p in by["step:card"]["pending"]), \
        "the build is reviewed and released, and the post stops at its gate"
    assert tasks(by["end:card"]) == ["done", "done"] and any(p["kind"] == "effect" and p["status"] == "resolved" for p in by["end:card"]["pending"]), "the effect is approved by the end of its step"
    assert spring(by["step:reception"])[2] == "planned" and any(p["kind"] == "acceptance" and p["status"] == "open" for p in by["step:reception"]["pending"]), \
        "all tasks done, the request waits for its acceptance on the Reception's board"
    for step in ("step:archive", "step:control-room", "step:spend"):
        assert spring(by[step])[2] == "done" and not [p for p in by[step]["pending"] if p["status"] == "open"], f"{step}: the request is done and nothing waits"
    assert not [t for t in by["step:spend"]["tasks"] if t[3] in ("running", "waiting", "ready")]
    assert run["changed"] and run["replayEqual"], "replay returns the world to its first state"
    assert run["replayStatus"][1] == 0 and run["replayStatus"][2] == f"#/p/{P}"


@needs_node
def test_every_open_decision_has_the_action_words_of_its_kind_as_the_runtime_gives_them(run):
    spec = importlib.util.spec_from_file_location("store_under_test", REPO / "providers" / "store" / "sqlite.py")
    store = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = store
    spec.loader.exec_module(store)
    seen = set()
    for snap in run["snaps"]:
        for item in snap["state"]["pending"]:
            real = ops._actions(store, {"kind": item["kind"], "status": item["status"]})
            assert item["actions"] == real, (snap["at"], item["kind"], item["status"])
            seen.add(item["kind"])
    assert seen == {"plan", "review", "effect", "acceptance", "question"}     # the question an agent answered under a delegation (world-gaps.js)
    for answer in run["answers"]:
        body = answer["body"]
        if answer["name"].startswith("GET /projects/{p}/pending") and isinstance(body, dict) and "kind" in body:
            assert body["actions"] == ops._actions(store, {"kind": body["kind"], "status": body["status"]})


@needs_node
def test_an_approval_is_checked_against_the_hash_of_the_exact_content(run):
    a = run["approvals"]
    assert a["badPlan"] == [202, "failed", "refused"] and a["goodPlan"] == [202, "done", True]
    assert a["effectHashIsInBody"] and len(a["effectHash"]) == 64 and a["effectHash"] in a["effectBody"]
    # an approval of another content (the plan's hash, as an earlier approval would have left) covers nothing: the effect stays open
    assert a["bad"] == [202, "failed", "refused", True] and a["nothing"] == [202, "failed"] and a["stillOpen"] == "open"
    assert a["good"] == [202, "done", "done"] and a["again"] == "failed", "approved once, and not again"
    text = re.search(r"Post:\n(.+)\n", a["effectBody"]).group(1)
    import hashlib
    assert a["effectHash"] == hashlib.sha256(json.dumps({"account": "northwind-site", "kind": "publish", "text": text}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@needs_node
def test_a_visitors_own_request_does_not_break_the_story(run):
    v = run["visitor"]
    assert run["visitorTook"] is True and v["mine"] == 4 and v["story"] == 5, "the visitor's request took the number the story had assumed"
    assert v["storyPlan"] and v["plan"] == f"#/p/{P}/card/{v['storyPlan']}", "the team step opens the plan card of the story's request, found by its title"
    assert v["routing"] is None and v["visitorRuns"] == ["ok"] and v["visitorState"] == "requested", "the visitor's router run ended; their request waits for its route"
    assert v["storyTasks"] == ["running", "planned"] and v["running"] == [6], "the story went on to its plan and its approval, and its first task runs"
    held, routing, runs = run["cancelled"]
    assert held and routing is None and runs == ["ok"], "cancelling a request ends the router run it held"


@needs_node
def test_taking_over_stops_the_autopilot_and_play_goes_on_from_the_step(run):
    assert run["tookOver"] is True
    before, after, status, index, again = run["afterTakeOver"]
    assert before == after and status == "paused" and index == 1 and again is False, "nothing advances after a take over"
    assert run["resumed"] == ["playing", 1, True]


@needs_node
def test_under_reduced_motion_the_autopilot_does_not_advance_by_itself(run):
    r = run["reduced"]
    assert r["idle"] == 0, "nothing at all until the parent moves it"
    assert r["afterOne"][0] == 1 and r["afterOne"][2] == 0, "play shows one step and leaves no timer"
    assert r["ids"][:2] == ["step:office", "step:team"] and r["ids"][-2:] == ["step:spend", "ended:spend"]
    assert r["timers"] == 0 and r["status"] == "ended" and r["last"].endswith("/control/costs")
    states = {t[2]: t[3] for t in r["goto3"]["tasks"] if t[2] in ("build-page", "launch-post")}
    assert states == {"build-page": "done", "launch-post": "done"}, "goto the card step: its changes and those before it are there"
    effect = next(p for p in r["goto3"]["pending"] if p["kind"] == "effect")
    assert r["goto3Route"] == f"#/p/{P}/card/{effect['id']}", "the step is shown on the route it ends on, its card named by number"


@needs_node
def test_the_bridge_hears_only_the_same_origin_and_the_window_that_frames_the_demo(run):
    heard = run["bridge"]["heard"]
    assert heard == ["play", "goto3", ["out", {"type": "ready", "steps": len(STEP_IDS)}, "https://site.example"]]
    assert run["bridge"]["plain"] == [{"type": "pause"}, None]
    assert run["opaque"] == [3, False, True], "an opaque origin hears nobody and says nothing; the bridge that heard a command says so"


# --- the ribbon: boot.js mounts SCREEN-27's ribbon frame around the page ---------------------------------------------------------------

BOOT = r"""
class Text { constructor(t) { this.data = String(t); this.parent = null; } get textContent() { return this.data; } }
class El {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.attrs = {}; this.children = []; this.parent = null; this.listeners = {}; this.disabled = false;
    const me = this;
    this.classList = { contains: (n) => me.cls().includes(n), toggle: (n, on) => { const s = new Set(me.cls()); (on === undefined ? !s.has(n) : on) ? s.add(n) : s.delete(n); me.attrs.class = [...s].join(" "); } }; }
  cls() { return (this.attrs.class || "").split(/\s+/).filter(Boolean); }
  get id() { return this.attrs.id || ""; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  detach(n) { if (n.parent) n.parent.children = n.parent.children.filter((c) => c !== n); }
  append(...items) { for (const it of items) { const n = it instanceof El || it instanceof Text ? it : new Text(it); this.detach(n); n.parent = this; this.children.push(n); } }
  prepend(n) { this.detach(n); n.parent = this; this.children.unshift(n); }
  insertBefore(n, ref) { this.detach(n); n.parent = this; this.children.splice(this.children.indexOf(ref), 0, n); }
  remove() { this.detach(this); this.parent = null; }
  contains(n) { for (let x = n; x; x = x.parent) if (x === this) return true; return false; }
  set textContent(v) { this.children = [new Text(v)]; }
  get textContent() { return this.children.map((c) => c.textContent).join(""); }
  *walk() { yield this; for (const c of this.children) if (c instanceof El) yield* c.walk(); }
  querySelector(sel) { const names = sel.split(",").map((s) => s.trim().replace(/^\./, "")); return [...this.walk()].find((n) => n !== this && names.some((c) => n.cls().includes(c))) || null; }
  click() { for (const fn of this.listeners.click || []) fn({}); }
}
globalThis.Node = El;
const body = new El("body");
const app = new El("div");
app.setAttribute("id", "app");
app.setAttribute("class", "wb-scr-app");
body.append(app);
const listeners = [];
let tick = null;
const document = { readyState: "interactive", body, activeElement: null, createElement: (t) => new El(t), createElementNS: (ns, t) => new El(t),
  getElementById: (id) => [...body.walk()].find((n) => n.id === id) || null, querySelectorAll: () => [], addEventListener() {} };
globalThis.document = document;
const reduced = @REDUCED@;
const win = { location: { hash: "", origin: "https://site.example" }, matchMedia: (q) => ({ matches: q.includes("reduced-motion") ? reduced : false, addEventListener() {} }),
  addEventListener: (type, fn, options) => listeners.push([type, Boolean(options && options.capture)]), removeEventListener() {},
  setInterval: (fn) => { tick = fn; return 1; }, clearInterval: () => { tick = null; }, setTimeout: () => 0, clearTimeout() {},      // the story's own timers never fire here
  sessionStorage: { setItem() {}, getItem() { return null; }, removeItem() {} } };
win.parent = win;
globalThis.window = win;
await import("@DEMO@/boot.js");
const frame = body.children[0];
const ribbon = frame.children[0];
const out = {
  first: frame.cls(), order: frame.children.map((c) => c.cls()), page: frame.children[1].children.map((c) => c.id), bodyKids: body.children.length,
  ribbon: ribbon.cls(), role: ribbon.getAttribute("role"), label: ribbon.getAttribute("aria-label"), parts: ribbon.children.map((c) => [c.tagName, c.textContent]),
  listeners, hashBefore: win.location.hash,
};
tick();                                                  // the page has not drawn yet: the autopilot waits
out.waited = [win.location.hash, Boolean(tick)];
app.append(Object.assign(new El("div"), { attrs: { class: "wb-scr-desk" } }));
tick();                                                  // the page drew its frame: the story starts on its first step (reduced motion: it waits)
for (let i = 0; i < 50 && !win.location.hash; i++) await new Promise((r) => setTimeout(r, 10));
out.started = [win.location.hash, tick === null];
const startOver = ribbon.children.find((c) => c.textContent === "Start over");
win.location.hash = "#/elsewhere";
startOver.click();
for (let i = 0; i < 200 && win.location.hash === "#/elsewhere"; i++) await new Promise((r) => setTimeout(r, 10));
out.afterStartOver = win.location.hash;
console.log(JSON.stringify(out));
process.exit(0);
"""


def run_boot(tmp_path: Path, reduced: bool) -> dict:
    script = tmp_path / f"boot-{reduced}.mjs"
    script.write_text(BOOT.replace("@DEMO@", DEMO.as_uri()).replace("@REDUCED@", "true" if reduced else "false"), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@needs_node
def test_boot_puts_the_page_in_screen_27s_ribbon_frame_with_the_strip_first(tmp_path):
    played = run_boot(tmp_path, reduced=False)
    assert played["bodyKids"] == 1 and "wb-blk-dm-frame" in played["first"], "the ribbon frame of blocks/ribbon-frame.js holds the page"
    assert [c[0] for c in played["order"]] == ["wb-blk", "wb-blk-dm-page"] and "wb-blk-dm-ribbon" in played["ribbon"], "the strip first, so Tab reaches it first"
    assert played["page"] == ["app"], "the page's own element stands in the height the strip leaves"
    assert played["role"] == "note" and played["label"] == "This is a demo with fictional data"
    assert played["parts"] == [["SPAN", "Demo · fictional data"], ["BUTTON", "Start over"]], "no Next step while motion is not reduced"
    assert {tuple(x) for x in played["listeners"]} >= {(t, True) for t in ("pointerdown", "wheel", "keydown", "touchstart")}, "the visitor's input takes over"
    assert played["waited"] == ["", True], "nothing plays before the page drew its frame"
    assert played["started"] == [f"#/p/{P}", True] and played["afterStartOver"] == f"#/p/{P}", "the story starts on the office, and Start over plays it again"
    reduced = run_boot(tmp_path, reduced=True)
    assert reduced["parts"] == [["SPAN", "Demo · fictional data"], ["BUTTON", "Next step"], ["BUTTON", "Start over"]], "Next step between the badge and Start over"
    assert reduced["started"] == ["", True], "under reduced motion the story waits for play"
    css = (DEMO / "demo.css").read_text(encoding="utf-8")
    boot = (DEMO / "boot.js").read_text(encoding="utf-8")
    assert "wb-demo-ribbon" not in css + boot and 'from "../js/blocks/ribbon-frame.js"' in boot, "the demo draws the block's ribbon, never its own"
    assert all(line.count("{") == line.count("}") <= 1 for line in css.splitlines() if "{" in line), "one-line rules"


@needs_node
def test_every_answer_and_write_of_the_world_has_only_keys_the_fixtures_have(run):
    fixtures = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (MOCKS / "fixtures").glob("*.json")}
    sk = demo_fixtures.skeleton
    merged = demo_fixtures.merge

    def union(*names):
        out = None
        for name in names:
            out = merged(out, sk(fixtures[name]))
        return out

    item = union(*[f"pending-{k}" for k in ("plan", "question", "review", "effect", "acceptance")])
    # what the gaps add to two answers of today's routes (world-gaps.js): when each source was last checked and the removed sources (G-28)
    sources_shape = union("sources")
    sources_shape["sources"] = [{**sources_shape["sources"][0], "last_checked": None}]
    sources_shape["removed"] = None
    shapes = {
        "GET /projects": union("projects"), "GET /versions": union("versions"), "GET /projects/{p}/status": {**union("status", "status-routing", "status-live"), "pending": union("pending")["pending"]},   # the same rows as `pending` (ops._listed)
        "GET /projects/{p}/pending": union("pending"), "GET /projects/{p}/pending/{id}": item, "GET /projects/{p}/agents": union("agents"),
        "GET /projects/{p}/conversation": union("conversation"), "GET /projects/{p}/skills": {"skills": sk(fixtures["skills"]["skills"]), "checks": sk(fixtures["skills"]["checks"]), "models": sk(fixtures["skills"]["models"]), "default_model": None, "recommended_model": None},
        "GET /projects/{p}/costs": union("costs"), "GET /projects/{p}/connections": union("connections"), "GET /projects/{p}/artifacts": union("artifacts"),
        "GET /projects/{p}/flows": union("flows"), "GET /projects/{p}/progress": union("progress"), "GET /projects/{p}/version": union("version"),
        "GET /projects/{p}/commands": union("commands"), "GET /projects/{p}/tasks/{id}": {**union("task", "task-live"), "pending": [item]}, "GET /jobs/{id}": union("job"),
        "GET /projects/{p}/artifact": union("artifact"), "GET /projects/{p}/sources": sources_shape, "GET /projects/{p}/reminders": {**union("reminders"), "recently_cancelled": None},   # G-12
        "GET /projects/{p}/agents/{name}/profile": union("profile"),
    }
    writes = fixtures["writes"]
    posts = {"answer": "answer", "release": "release", "request-flow": "request-flow", "request": "request", "route": "route", "say": "say", "say-command": "say",
             "mode-down": "set-mode-down", "cancel": "cancel", "reject": "reject", "reject-effect": "release", "verdict": "verdict", "mode-up": "set-mode-up",
             "profile-set": "profile-set", "profile-reject": "profile-reject", "source-describe": "source-describe"}

    def within(answer, allowed, where):
        if allowed is None or where.endswith((".result", ".error", ".by_model", ".by_failure")):
            return      # a leaf of the fixture: the result of a job is the operation's own answer, checked below
        if where == "GET /versions.versions":      # keyed by project id: one entry of the fixture stands for each (or {error} for one not accepted)
            for entry in answer.values():
                assert set(entry) <= set(next(iter(allowed.values()))) | {"error"}
            return
        if isinstance(answer, dict):
            assert isinstance(allowed, dict), f"{where}: a table where the fixture has none"
            for key, value in answer.items():
                assert key in allowed, f"{where}: the key {key!r} is not one the operations give"
                within(value, allowed[key], f"{where}.{key}")
        elif isinstance(answer, list) and answer and allowed:
            for element in answer:
                within(element, allowed[0] if isinstance(allowed, list) else allowed, f"{where}[]")

    checked = set()
    for entry in run["answers"]:
        name = entry["name"]
        if name.startswith("POST "):
            allowed = sk(writes[posts[name[5:]]])
            assert entry["status"] in (200, 202), (name, entry)
            body = entry["body"]
            if entry["status"] == 202:
                within(body, union("job"), name)
                continue
        else:
            allowed = shapes[name]
            assert entry["status"] == 200, (name, entry["status"], entry["body"])
            body = entry["body"]
        within(body, allowed, name)
        checked.add(name)
    assert {n for n in shapes} <= checked, sorted(set(shapes) - checked)
    # jobs: the result of each job write has the keys of the operation's answer
    for entry in run["answers"]:
        if entry["name"] == "GET /jobs/{id}" and entry["body"]["state"] == "done":
            result = entry["body"]["result"]
            assert any(set(result) <= set(sk(writes[w])) for w in ("approve-plan", "approve-effect", "release", "route", "say", "set-mode-down")), result


@needs_node
def test_what_the_demo_does_not_support_is_refused_in_the_services_own_shape(run):
    refusals = run["refusals"]
    for label in ("hand-over", "sync", "dispatch", "raw"):
        assert refusals[label][:2] == [409, "refused"], label
    assert refusals["go-ahead"][0] == 200, "a go-ahead changes the mock world (the mock rule)"
    assert "not part of the demo" in refusals["raw"][2]
    assert refusals["answer-empty"][:2] == [400, "usage"] and refusals["retry-ready"][:2] == [409, "refused"]
    assert refusals["unknown-project"][:2] == [404, "not_found"] and refusals["unknown-route"][:2] == [404, "not_found"]
    errors = json.loads((MOCKS / "fixtures" / "errors.json").read_text(encoding="utf-8"))
    assert set(errors["refused"]) == {"error", "message"}
    word = {"refused": "refused", "usage": "usage", "not_found": "not_found"}
    assert all(errors[k]["error"] == word[k] for k in word)


@needs_node
def test_a_move_down_of_a_mode_applies_and_a_move_up_leaves_the_configuration_unaccepted_as_the_runtime_does(run):
    down = next(a for a in run["answers"] if a["name"] == "POST mode-down")["body"]
    assert (down["mode"], down["accepted"], down["by"], down["next"]) == ("stopped", True, "code:narrowing", None)
    up = run["unaccepted"]["upBody"]
    assert up["accepted"] is False and up["by"] is None and up["next"].startswith("python3 ") and "accept-config" in up["next"] and up["config_sha256"] in up["next"]
    assert run["refusals"]["unaccepted"] == [412, "not_configured", True, True]
    listed = run["unaccepted"]["list"]
    assert listed["config"]["accepted"] is False and "message" in listed and "open_pending" not in listed
    assert run["unaccepted"]["versions"] == {"error": "not_configured"} and run["unaccepted"]["keepsOthers"] == 200
    assert run["afterReset"][0] == 200 and run["afterReset"][1] >= 100000, "reset starts the world again, and the change signal keeps growing"


@needs_node
def test_the_long_form_panels_routes_answer_not_mocked_whatever_the_method(run):
    # the long forms open on the running service, never in the demo: every route of theirs is 404 not_mocked, with a sentence, so that each
    # panel draws its own sentence and no write control (connections-control decision 28; js/app/models/longform.js NOT_MOCKED)
    for route, answer in run["places"]["longForms"].items():
        assert answer[:2] == [404, "not_mocked"] and answer[2], route


@needs_node
def test_the_places_answer_from_the_world_in_the_fixtures_shapes_and_refuse_what_the_demo_cannot_do(run):
    places = run["places"]
    for label, answer in places["refusals"].items():
        assert answer[:2] == [409, "refused"] and "not part of the demo" in answer[2], label
    # the places' writes change the mock world (the mock rule): a source added is listed, a reminder forgotten is in the recently cancelled
    assert all(answer[0] == 200 for answer in places["writes"].values()), places["writes"]
    assert places["afterWrites"]["sources"] == ["pricing-plans", "faq"]
    assert [r["id"] for r in places["afterWrites"]["reminders"]["recently_cancelled"]] == []        # forgotten, then restored at once
    assert len(places["afterWrites"]["reminders"]["open"]) == 2           # the one set, and the one restored as a new reminder
    fixtures = {name: json.loads((MOCKS / "fixtures" / f"{name}.json").read_text(encoding="utf-8")) for name in ("profile", "sources", "reminders")}
    first = places["first"]
    assert set(first) == set(fixtures["profile"]) and set(first["proposal"]) == set(fixtures["profile"]["proposal"])
    assert first["present"] and first["display_name"] == "Reception" and first["template"] is None and first["proposal"]["by"] == "agent:planning"
    import hashlib
    assert first["sha256"] == hashlib.sha256(first["text"].encode()).hexdigest(), "the hash is the hash of the exact text the page draws"
    assert first["proposal"]["sha256"] == hashlib.sha256(first["proposal"]["text"].encode()).hexdigest()
    assert first["proposal"]["base_sha256"] == first["sha256"] and first["characters"] == len(first["text"])
    assert [c["agent"] for c in first["added"]["colleagues"]] == ["ada", "bruno", "clara"] and [c["display_name"] for c in first["added"]["colleagues"]] == ["Ada", "Bruno", "Clara"]
    assert places["ada"]["display_name"] == "Ada" and places["ada"]["proposal"] is None and "eng-implement" in places["ada"]["added"]["skills"]
    source = places["sources"]["sources"][0]
    assert source["id"] == "pricing-plans" and source["catalog"]["sheets"][0]["rows"] == 3 and places["otherSources"] == []
    assert [c["name"] for c in source["catalog"]["sheets"][0]["columns"]] == ["plan", "month", "year"]
    assert places["sources"]["folder"] == "/home/demo/sources/northwind-site" and set(places["sources"]) - {"removed"} == set(fixtures["sources"])
    reminders = places["reminders"]
    assert set(reminders) - {"recently_cancelled"} == set(fixtures["reminders"]) and [r["status"] for r in reminders["open"]] == ["open"] and [r["status"] for r in reminders["not_sent"]] == ["missed"]
    assert reminders["now"] == "2026-10-11 12:00" and reminders["open"][0]["due"] == "2026-10-11 14:00", "the reminders are dated from the world's clock"


@needs_node
def test_a_profile_is_written_only_over_the_text_read_and_a_proposal_only_by_the_hash_of_its_exact_text(run):
    g = run["places"]["guards"]
    assert g["acceptOther"][:2] == [409, "refused"] and "changed since you read it" in g["acceptOther"][2], "a hash that is not the proposal's accepts nothing"
    assert g["acceptNone"][:2] == [409, "refused"]
    assert g["setStale"][:2] == [409, "refused"] and "nothing was written" in g["setStale"][2], "a profile is written only over the text whose hash the page read"
    assert g["setBadBase"][:2] == [400, "usage"] and g["unknownAgent"][:2] == [400, "usage"]
    assert g["unchanged"], "nothing refused changed the profile"
    assert run["places"]["changed"] == [200, True, True]
    assert g["acceptStale"][:2] == [409, "refused"] and "the proposal is kept" in g["acceptStale"][2] and run["places"]["keptProposal"], \
        "a proposal made against an older profile does not overwrite a newer one"
    accepted = run["places"]["accepted"]
    assert accepted["status"] == 200 and accepted["body"]["written"] and accepted["body"]["by"] == "agent:planning"
    writes = json.loads((MOCKS / "fixtures" / "writes.json").read_text(encoding="utf-8"))
    assert set(accepted["body"]) == set(writes["profile-accept"]), "the answer has the keys the operation gives"
    assert accepted["text"] and accepted["hash"] and accepted["proposal"] is None, "accepted by its own hash: the profile is the proposal's text, and no proposal is left"


def test_the_built_copy_holds_the_guides_pictures_and_the_demo_pages_show_each_column_its_theme(built):
    ids = ["project", "areas", "agents", "channels", "integrations", "sources", "phone-pairing", "profiles", "delegations", "autonomous-mode", "agent-chains"]
    for pid in ids:
        for theme in ("dark", "light"):
            assert (built / "guide" / f"{pid}-{theme}.webp").is_file(), f"guide/{pid}-{theme}.webp"
    for name, prefix in (("gallery.css", "gal"), ("screens-page.css", "spg")):
        css = (DEMO / name).read_text(encoding="utf-8")
        for mode, shown, hidden in (("dark", "is-dark", "is-light"), ("light", "is-light", "is-dark")):
            assert f":root .wb-{prefix}-{mode} .wb-blk-gd-pic > .wb-blk-gd-shot.{shown} {{ display: block; }}" in css, f"{name}: {mode} shows {shown}"
            assert f":root .wb-{prefix}-{mode} .wb-blk-gd-pic > .wb-blk-gd-shot.{hidden} {{ display: none; }}" in css, f"{name}: {mode} hides {hidden}"
