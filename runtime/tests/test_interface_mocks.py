"""The mock rule of the page's client (interface/js/api.js and interface/js/mocks/): every function the page calls is written with its real request and
returns its mock until its line is deleted from the mock table (the maintainer's direction of 2026-12-19).

What is checked, under Node over the real api.js with the mocks on (this file's own runs drop the OPENHORA_MOCKS=off the runtime's tests set):
  - every function of the client but the token file's read is `return mocked("<its name>", () => send(...))`, and the table holds one line for each;
  - every function of a route the service does not have yet carries its gap's mark and names the route its design names, which is no route of the
    service today (a gap that lands loses its mark);
  - each mock answers in the real shape: a route the service has in the keys of its fixture (interface/js/mocks/fixtures/, written from the real
    operations), a gap in the shape its design names (runtime/tests/fixtures/interface_gap_shapes.json, derived from the designs' shape files);
  - deleting a mock's line sends the real request, and OPENHORA_MOCKS=off sends every real request;
  - the token stays real: the token file's read and the token check of `versions` reach the service, and a 401 there is the page's 401;
  - writes change the mock world, so a flow runs end to end, and an approval is checked against the hash of the exact content.
No browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_mocks.py
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

service = st.load("service")
operations = st.load("operations")

INTERFACE = st.REPO / "interface"
JS = INTERFACE / "js"
CLIENT = JS / "api.js"
TABLE = JS / "mocks" / "index.js"
FIXTURES = JS / "mocks" / "fixtures"
SHAPES = json.loads((Path(__file__).parent / "fixtures" / "interface_gap_shapes.json").read_text(encoding="utf-8"))["functions"]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

NOT_MOCKED = {"onAuthFailure", "onWrite", "tokenFile", "pollJob", "threadsOpen"}   # threadsOpen: not a request, whether the G-32 threads are open

# The functions of the routes the service does not have yet: their gap, method and route (the plan's section 5 and the designs' route tables).
GAPS = {
    "configRead": ("G-1", "GET", "/projects/{p}/config"), "standingList": ("G-2", "GET", "/projects/{p}/standing"), "clock": ("G-6", "GET", "/clock"),
    "setup": ("G-7", "GET", "/projects/{p}/setup"), "emptyPlaces": ("G-8", "GET", "/projects/{p}/empty-places"),
    "platforms": ("G-9", "GET", "/projects/{p}/platforms"), "whatLeaves": ("G-10", "GET", "/projects/{p}/what-leaves"),
    "reminderRecipients": ("G-11", "GET", "/projects/{p}/reminder-recipients"), "importedSkills": ("G-13", "GET", "/projects/{p}/imported"),
    "interpreterStatus": ("G-14", "GET", "/projects/{p}/interpreter"), "feedDay": ("G-15", "GET", "/projects/{p}/feed"),
    "feedSearch": ("G-16", "POST", "/projects/{p}/feed/search"), "requestLines": ("G-17", "GET", "/projects/{p}/requests/{id}/lines"),
    "runs": ("G-18", "GET", "/projects/{p}/runs"), "live": ("G-19", "GET", "/projects/{p}/live"), "credentials": ("G-20", "GET", "/projects/{p}/credentials"),
    "agentStates": ("G-21", "GET", "/projects/{p}/agent-states"), "taskHistory": ("G-22", "GET", "/projects/{p}/tasks/{id}/history"),
    "timeline": ("G-23", "GET", "/projects/{p}/timeline"), "doingNow": ("G-24", "GET", "/projects/{p}/doing-now"),
    "activitySummary": ("G-25", "GET", "/projects/{p}/activity/summary"), "reopen": ("G-26", "POST", "/projects/{p}/pending/{id}/reopen"),
    "layout": ("G-27", "GET", "/projects/{p}/layout"), "layoutSet": ("G-27", "POST", "/projects/{p}/layout"),
    "sourceRemove": ("G-28", "POST", "/projects/{p}/sources/{name}/remove"), "sourceRestore": ("G-28", "POST", "/projects/{p}/sources/{name}/restore"),
    "sourceVersions": ("G-29", "GET", "/projects/{p}/sources/{name}/versions"), "sourceVersionText": ("G-29", "GET", "/projects/{p}/sources/{name}/versions/{n}/text"),
    "sourceVersionFile": ("G-29", "GET", "/projects/{p}/sources/{name}/versions/{n}/file"),
    "sourceAddAndImport": ("G-30", "POST", "/projects/{p}/sources/add-and-import"), "sourceConnections": ("G-31", "GET", "/projects/{p}/source-connections"),
    "sourceBrowse": ("G-31", "GET", "/projects/{p}/source-browse/{provider}"), "agentMessages": ("G-33", "GET", "/projects/{p}/agent-messages"),
    "chain": ("G-34", "GET", "/projects/{p}/chains/{id}"), "chainHolding": ("G-34", "GET", "/projects/{p}/chain-holding"),
    "autonomousWork": ("G-35", "GET", "/projects/{p}/agents/{name}/autonomous-work"), "delegations": ("G-36", "GET", "/projects/{p}/delegations"),
    "memories": ("G-37", "GET", "/projects/{p}/agents/{name}/memories"), "memoryEdit": ("G-37", "POST", "/projects/{p}/agents/{name}/memories/{id}"),
    "memoryErase": ("G-37", "POST", "/projects/{p}/agents/{name}/memories/{id}/erase"), "memoryEraseAll": ("G-37", "POST", "/projects/{p}/agents/{name}/memories/erase-all"),
    "threadErase": ("G-37", "POST", "/projects/{p}/agents/{name}/thread/erase"), "teamErase": ("G-37", "POST", "/projects/{p}/conversations/team/erase"),
    "pairCode": ("G-38", "POST", "/pair-code"), "phoneAccess": ("G-38", "GET", "/phone-access"), "devices": ("G-38", "GET", "/devices"),
    "pairingCheck": ("G-38", "GET", "/pairing-check"), "pairing": ("G-38", "POST", "/pairing"),
}

# API-B1: the reads whose route the service has, and every gap line (their routes answer 404 on today's service: the page draws Q-1's sentence).
LIVE_READS = {"projects", "version", "versions", "status", "pending", "pendingItem", "flows", "flowCheck", "routines", "instructions", "profile",
    "sources", "attachments", "reminders", "task", "progress", "agents", "conversation", "skills", "costs", "connections", "artifacts", "artifact",
    "artifactRaw", "mediaList", "captionsRead", "videoDownload", "videoStill", "videoCatalogue", "videoChecklist", "videoLookStillFile",
    "videoStoryboardFile", "videoWatch", "videoMediaFile", "videoCredits", "videoRenderScan", "audioList", "audioListenFile", "commands", "job"}
# API-B2: the writes that change one local file or row, bound to the hash the page read, with no model and no effect.
LIVE_WRITES = {"flowSave", "routinePause", "routineCancel", "instructionsSet", "instructionsAdd", "profileSet", "profileAccept", "profileReject",
    "sourceDescribe", "reminderForget", "reminderRestore", "verdict"}
# API-B3: the writes that bring a file in (a source added, imported or refreshed, a held file added or discarded, a file staged or handed over).
LIVE_FILES = {"sourceAdd", "sourceImport", "sourceRefresh", "attachmentAdd", "attachmentDiscard", "stageFile", "handOver"}
# API-B4a: the stops (a decision rejected, a request cancelled, a running task stopped); nothing starts from them.
LIVE_STOPS = {"reject", "cancel", "stopTask"}
# API-B4b: the decisions that start work (answer, release, approve, retry, go-ahead, a request and its route, the planning agent's conversation).
LIVE_DECISIONS = {"answer", "release", "approve", "retry", "goAhead", "route", "request", "say"}
# API-B5a: the settings that narrow or wait (a mode narrowed, a model fixed, a routine created as a draft); none releases work by itself.
LIVE_SETTINGS = {"setMode", "setModel", "routineCreate"}
# API-B5b: the consents and the schedules (an agent's consent, a routine's consent, approval and resume): principle 9's page writes.
LIVE_CONSENTS = {"giveConsent", "routineChange", "routineApprove", "routineResume"}
# API-B6a: a video started, run and its words saved (local work), the looks and the storyboard drawn; the reminder's write (no form is offered for it
# until the recipients read exists) and the three writes of the audio library that have no control yet.
LIVE_VIDEO = {"mediaIn", "videoNew", "videoRun", "captionsEdit", "videoLookStills", "videoStoryboard"}
LIVE_HIDDEN = {"remind", "audioRemove", "audioRole", "audioStarter"}
# API-B6b: what sends words out or downloads, what spends model money, and the approvals by hash. The mock table is empty.
LIVE_SOURCES = {"videoMediaFind", "videoMediaFetchPicks", "audioFind", "audioFetch", "audioKeep"}
LIVE_MONEY = {"videoMediaWebsearch", "videoMediaScanExplain", "videoDirect"}
# API-B7: the stored set read back, so that a review opened again searches nothing.
LIVE_SET = {"videoMediaSet", "pressJob"}
LIVE_APPROVALS = {"videoMediaApprove", "videoMediaApproveAsset", "videoAudioApprove", "videoDraftApprove"}
LIVE_REST = LIVE_SOURCES | LIVE_MONEY | LIVE_APPROVALS
LIVE = LIVE_READS | set(GAPS) | LIVE_WRITES | LIVE_FILES | LIVE_STOPS | LIVE_DECISIONS | LIVE_SETTINGS | LIVE_CONSENTS | LIVE_VIDEO | LIVE_HIDDEN | LIVE_REST | LIVE_SET
P, H, A = "3f9a1c07d2b4", "a84e6b2f0c19", "5c27d90e81fa"     # the dataset's three projects (js/mocks/content.js)

# How each function is called in the runs below (JavaScript, `api` the client). A function of a long-form panel's video or audio route is called too:
# its mock answers 404 not_mocked (those panels open on the running service), which is a state the page draws.
CALLS = {
    "projects": "api.projects()", "version": f"api.version('{P}')", "versions": "api.versions()", "status": f"api.status('{P}')", "pending": f"api.pending('{H}')",
    "pendingItem": f"api.pendingItem('{H}', 1)", "answer": f"api.answer('{A}', 1, 'New users.')", "release": f"api.release('{H}', 1)", "approve": f"api.approve('{P}', 999, 'x')",
    "reject": f"api.reject('{P}', 999)", "flows": f"api.flows('{P}')", "flowCheck": f"api.flowCheck('{P}', 'launch-page')", "flowSave": f"api.flowSave('{P}', {{ name: 'x' }})",
    "routines": f"api.routines('{P}')", "routineCreate": f"api.routineCreate('{P}', {{}})", "routineChange": f"api.routineChange('{P}', 1, {{}})",
    "routineApprove": f"api.routineApprove('{P}', 1)", "routinePause": f"api.routinePause('{P}', 1)", "routineResume": f"api.routineResume('{P}', 1)",
    "routineCancel": f"api.routineCancel('{P}', 1)", "instructions": f"api.instructions('{P}')", "instructionsSet": f"api.instructionsSet('{P}', 'x', 'none')",
    "instructionsAdd": f"api.instructionsAdd('{P}', 'x', 'none')", "profile": f"api.profile('{P}', 'ada')", "profileSet": f"api.profileSet('{P}', 'ada', 'x', 'none')",
    "profileAccept": f"api.profileAccept('{P}', 'planning', 'x')", "profileReject": f"api.profileReject('{P}', 'planning', 'x')", "sources": f"api.sources('{P}')",
    "sourceAdd": f"api.sourceAdd('{P}', 'faq', 'file', 'faq.csv')", "sourceImport": f"api.sourceImport('{P}', 'pricing-plans', 'p.csv', 'cSxhCg==')",
    "sourceRefresh": f"api.sourceRefresh('{P}', 'pricing-plans')", "sourceDescribe": f"api.sourceDescribe('{P}', 'pricing-plans', 'The plans.')",
    "attachments": f"api.attachments('{P}')", "attachmentAdd": f"api.attachmentAdd('{P}', 1)", "attachmentDiscard": f"api.attachmentDiscard('{P}', 1)",
    "reminders": f"api.reminders('{P}')", "remind": f"api.remind('{P}', 'in 2h', 'Check the page.', {{ recipient: '4be1c0a9d273' }})",
    "reminderForget": f"api.reminderForget('{P}', 1)", "reminderRestore": f"api.reminderRestore('{P}', 1)", "request": f"api.request('{P}', 'Write the FAQ')",
    "route": f"api.route('{P}', 1)", "stageFile": f"api.stageFile('{P}', 1, 'a.txt', 'AA==')", "cancel": f"api.cancel('{P}', 999)", "stopTask": f"api.stopTask('{H}', 2)",
    "task": f"api.task('{H}', 2)", "retry": f"api.retry('{P}', 2)", "goAhead": f"api.goAhead('{H}', 3)", "handOver": f"api.handOver('{P}', 2, 'a.txt', 'AA==')",
    "verdict": f"api.verdict('{P}', 1, 'worked')", "setMode": f"api.setMode('{P}', 'bruno', 'stopped')", "setModel": f"api.setModel('{P}', 'bruno', 'auto')",
    "giveConsent": f"api.giveConsent('{P}', 'bruno', {{}})", "progress": f"api.progress('{P}')", "agents": f"api.agents('{P}')", "conversation": f"api.conversation('{P}')",
    "skills": f"api.skills('{P}')", "costs": f"api.costs('{P}')", "connections": f"api.connections('{P}')", "artifacts": f"api.artifacts('{P}')",
    "artifact": f"api.artifact('{P}', 'docs/brand/voice.md')", "artifactRaw": f"api.artifactRaw('{P}', 'docs/a.png')", "mediaList": f"api.mediaList('{P}')",
    "mediaIn": f"api.mediaIn('{P}', new Blob(['x']))", "videoNew": f"api.videoNew('{P}', 'm', 'p')", "videoRun": f"api.videoRun('{P}', 1)",
    "captionsRead": f"api.captionsRead('{P}', 1)", "captionsEdit": f"api.captionsEdit('{P}', 1, 1, [])", "videoDownload": f"api.videoDownload('{P}', 1)",
    "videoStill": f"api.videoStill('{P}', 1)", "videoCatalogue": f"api.videoCatalogue('{P}')", "videoChecklist": f"api.videoChecklist('{P}')",
    "videoLookStills": f"api.videoLookStills('{P}', 1)", "videoLookStillFile": f"api.videoLookStillFile('{P}', 1, 'a.png')", "videoStoryboard": f"api.videoStoryboard('{P}', 'p')",
    "videoStoryboardFile": f"api.videoStoryboardFile('{P}', 'k', 'sheet.png')", "videoWatch": f"api.videoWatch('{P}', 1)", "videoMediaFind": f"api.videoMediaFind('{P}', 1)",
    "videoMediaFetchPicks": f"api.videoMediaFetchPicks('{P}', 1)", "videoMediaApprove": f"api.videoMediaApprove('{P}', 1)", "videoMediaWebsearch": f"api.videoMediaWebsearch('{P}', 1)",
    "videoMediaScanExplain": f"api.videoMediaScanExplain('{P}', 1)", "videoDirect": f"api.videoDirect('{P}', 1)",
    "videoMediaApproveAsset": f"api.videoMediaApproveAsset('{P}', 1, 's', 'h', false)", "videoMediaFile": f"api.videoMediaFile('{P}', 1, 'sheet.png')",
    "videoCredits": f"api.videoCredits('{P}', 1)", "videoMediaSet": f"api.videoMediaSet('{P}', 1)", "pressJob": f"api.pressJob('{P}', '{'a' * 32}')", "videoRenderScan": f"api.videoRenderScan('{P}', 1)", "audioList": f"api.audioList('{P}')",
    "audioRemove": f"api.audioRemove('{P}', 1, false)", "audioFind": f"api.audioFind('{P}', 'music', 'calm')", "audioFetch": f"api.audioFetch('{P}', 1, 1)",
    "audioKeep": f"api.audioKeep('{P}', 1, 1, null, false)", "audioRole": f"api.audioRole('{P}', 1, {{ role: 'intro' }})", "audioStarter": f"api.audioStarter('{P}')",
    "audioListenFile": f"api.audioListenFile('{P}', 'a.wav')", "videoAudioApprove": f"api.videoAudioApprove('{P}', 1)", "videoDraftApprove": f"api.videoDraftApprove('{P}', 1)",
    "commands": f"api.commands('{P}')", "say": f"api.say('{P}', 'hello @ada', {{ conversation: 'team' }})",
    "job": "api.job('1')",
    "configRead": f"api.configRead('{P}')", "standingList": f"api.standingList('{P}')", "clock": "api.clock()", "setup": f"api.setup('{P}')",
    "emptyPlaces": f"api.emptyPlaces('{A}')", "platforms": f"api.platforms('{P}')", "whatLeaves": f"api.whatLeaves('{P}')",
    "reminderRecipients": f"api.reminderRecipients('{P}')", "importedSkills": f"api.importedSkills('{P}')", "interpreterStatus": f"api.interpreterStatus('{P}')",
    "feedDay": f"api.feedDay('{P}')", "feedSearch": f"api.feedSearch('{P}', 'pricing')", "requestLines": f"api.requestLines('{P}', 1)", "runs": f"api.runs('{H}')",
    "live": f"api.live('{H}')", "credentials": f"api.credentials('{P}')", "agentStates": f"api.agentStates('{H}')", "taskHistory": f"api.taskHistory('{P}', 2)",
    "timeline": f"api.timeline('{H}')", "doingNow": f"api.doingNow('{H}')", "activitySummary": f"api.activitySummary('{P}', TODAY)", "reopen": f"api.reopen('{P}', 101)",
    "layout": f"api.layout('{P}')", "layoutSet": f"api.layoutSet('{P}', {{ schema: 1, rooms: [] }}, 'none')", "sourceRemove": f"api.sourceRemove('{P}', 'pricing-plans')",
    "sourceRestore": f"api.sourceRestore('{P}', 'pricing-plans')", "sourceVersions": f"api.sourceVersions('{P}', 'pricing-plans')",
    "sourceVersionText": f"api.sourceVersionText('{P}', 'pricing-plans', 1)", "sourceVersionFile": f"api.sourceVersionFile('{P}', 'pricing-plans', 1)",
    "sourceAddAndImport": f"api.sourceAddAndImport('{P}', {{ source_id: 'notes', name: 'notes.txt', content_base64: 'aGk=' }})",
    "sourceConnections": f"api.sourceConnections('{P}')", "sourceBrowse": f"api.sourceBrowse('{P}', 'google-drive')", "agentMessages": f"api.agentMessages('{P}')",
    "chain": f"api.chain('{P}', 1)", "chainHolding": f"api.chainHolding('{P}')", "autonomousWork": f"api.autonomousWork('{P}', 'ada')", "delegations": f"api.delegations('{P}')",
    "memories": f"api.memories('{P}', 'ada')", "memoryEdit": f"api.memoryEdit('{P}', 'planning', 1, 'x', 'x')", "memoryErase": f"api.memoryErase('{P}', 'planning', 1, 'x')",
    "memoryEraseAll": f"api.memoryEraseAll('{P}', 'bruno')", "threadErase": f"api.threadErase('{P}', 'ada')", "teamErase": f"api.teamErase('{P}')",
    "pairCode": "api.pairCode()", "phoneAccess": "api.phoneAccess()", "devices": "api.devices()", "pairingCheck": "api.pairingCheck()", "pairing": "api.pairing('ZZZZZZ', 'Phone')",
}
# The fixture of each route the service has whose mock answers 200 (`None`: the answer is checked by its own test, a job is checked against job.json).
FIXTURE_OF = {
    "projects": "projects", "version": "version", "versions": "versions", "status": "status", "pending": "pending", "pendingItem": "pending-review",
    "flows": "flows", "profile": "profile", "sources": "sources", "reminders": "reminders", "task": "task-live", "agents": "agents", "conversation": "conversation",
    "skills": "skills", "costs": "costs", "connections": "connections", "artifacts": "artifacts", "artifact": "artifact", "commands": "commands", "progress": "progress",
    "sourceDescribe": "writes.source-describe", "sourceAdd": None, "release": "job", "answer": "writes.answer", "say": "job", "request": "writes.request", "goAhead": None,
    "stopTask": None, "remind": None, "sourceImport": None, "sourceRefresh": None, "reminderForget": None, "reminderRestore": None, "setMode": "writes.set-mode-down",
}
# What the gaps add to the answers of two routes the service has (G-12, G-28): these keys are allowed beside the fixture's.
ADDED = {"sources": {"removed"}, "sources.sources[]": {"last_checked"}, "reminders": {"recently_cancelled"}}


def node_env(mocks: bool) -> dict:
    env = dict(os.environ)
    env.pop("OPENHORA_MOCKS", None)
    if not mocks:
        env["OPENHORA_MOCKS"] = "off"
    return env


HEAD = r"""
import { setToken } from "@JS@/token.js";
const seen = [];
let reply = () => ({ status: 200, body: { versions: {} } });
globalThis.fetch = async (url, init) => {
  seen.push({ method: init.method, url, auth: (init.headers || {}).Authorization || null, body: init.body === undefined ? null : init.body });
  const r = reply(url, init);
  return new Response(JSON.stringify(r.body), { status: r.status, headers: { "Content-Type": "application/json" } });
};
setToken("@TOKEN@");
const api = await import("@JS@/api.js");
const { MOCKS } = await import("@JS@/mocks/index.js");
const { WORLD, CHECKED } = await import("@JS@/mocks/index.js");
const useWorld = (...names) => { for (const n of names) MOCKS[n] = n === "versions" ? CHECKED : WORLD; };
const TODAY = new Date().toISOString().slice(0, 10);
const out = {};
const take = async (call) => {
  try {
    const got = await call();
    return { ok: true, value: got instanceof Blob ? { blob: await got.text() } : got };
  } catch (e) {
    return { ok: false, status: e.status, word: e.word, message: e.message };
  }
};
"""


def run_node(tmp_path: Path, body: str, mocks: bool = True) -> dict:
    script = tmp_path / "mocks.mjs"
    script.write_text((HEAD + body + "\nconsole.log(JSON.stringify(out));\n").replace("@JS@", JS.as_uri()).replace("@TOKEN@", "t" * 64), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=120, env=node_env(mocks))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def exported(source: str) -> list:
    return re.findall(r"^export (?:async )?function (\w+)\(", source, re.M)


def table_names() -> list:
    return re.findall(r"^  (\w+): (?:WORLD|CHECKED),", TABLE.read_text(encoding="utf-8"), re.M)


def shape(path: str) -> tuple:
    return tuple("*" if re.fullmatch(r"\{\w+\}|\$\{.*\}", part) else part for part in path.split("/"))


# --- the rule, in the text --------------------------------------------------------------------------------------------------------------------


def test_every_function_but_the_token_files_read_is_mocked_by_its_own_name_with_one_line_in_the_table():
    source = CLIENT.read_text(encoding="utf-8")
    names = exported(source)
    mocked = [n for n in names if n not in NOT_MOCKED]
    for name in mocked:
        body = source[source.index(f"function {name}("):]
        body = body[:body.index("\n}\n")]
        assert re.search(rf'return mocked\("{name}", \(\) => send\(', body), f"{name} is not `return mocked(\"{name}\", () => send(...))`"
        assert body.count("send(") == 1, f"{name} sends one request"
    assert "mocked(" not in source[source.index("export function tokenFile("):source.index("export function tokenFile(") + 400], "the token file's read is never mocked"
    entries = table_names()
    assert len(entries) == len(set(entries)), "one line per function"
    assert sorted(entries) == sorted(set(mocked) - LIVE), set(entries) ^ (set(mocked) - LIVE)
    assert LIVE <= set(mocked), LIVE - set(mocked)
    assert set(CALLS) == set(mocked), set(CALLS) ^ set(mocked)
    # the rule is written where a maintainer looks: the top of api.js, the table, and the interface's readme
    assert "THE MOCK RULE" in source and "THE MOCK RULE" in TABLE.read_text(encoding="utf-8")
    assert "## The mock rule" in (INTERFACE / "README.md").read_text(encoding="utf-8")


def test_each_gap_function_is_marked_with_its_gap_and_names_the_route_its_design_names_which_the_service_does_not_have():
    source = CLIENT.read_text(encoding="utf-8")
    marks = {}
    for mark in re.finditer(r"^// A route the service does not have yet: (G-\d+)(?: \(.*\))?\.\n/\*\*.*?\*/\nexport function (\w+)\(", source, re.M | re.S):
        marks[mark.group(2)] = mark.group(1)
    assert set(marks) == set(GAPS), set(marks) ^ set(GAPS)
    routes = {(r["method"], shape(r["pattern"])) for r in service.ROUTES}
    for name, (gap, method, route) in GAPS.items():
        assert marks[name] == gap, (name, marks[name], gap)
        body = source[source.index(f"function {name}("):]
        body = body[:body.index("\n}\n")]
        call = re.search(r'send\("(GET|POST)", (["`])([^"`]*)\2', body)
        assert call and call.group(1) == method and shape(call.group(3)) == shape(route), (name, call and call.groups(), route)
        assert (method, shape(route)) not in routes, f"{name}: {method} {route} is a route of the service now; take its mark away"
        if name not in LIVE:
            assert f"// {gap}" in TABLE.read_text(encoding="utf-8").split(f"  {name}: ", 1)[1].split("\n", 1)[0], f"the table's line of {name} names {gap}"


# --- the answers --------------------------------------------------------------------------------------------------------------------------


def skeleton_of(value):
    if isinstance(value, dict):
        return {k: skeleton_of(v) for k, v in value.items()}
    if isinstance(value, list):
        return [skeleton_of(value[0])] if value and isinstance(value[0], (dict, list)) else []
    return None


def merged(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = merged(out.get(k), v) if k in out else v
        return out
    if isinstance(a, list) and isinstance(b, list):
        return [merged(a[0] if a else None, b[0] if b else None)] if (a or b) else []
    return a if a is not None else b


def within(answer, allowed, where, extra):
    """Every key of the answer is a key the fixture has (or one a gap adds, ADDED), at every depth the fixture describes."""
    if allowed is None or where.endswith((".result", ".error", ".payload", ".catalog", ".by_model", ".by_failure", ".versions")):
        return
    if isinstance(answer, dict) and isinstance(allowed, dict):
        for key, value in answer.items():
            assert key in allowed or key in extra.get(where.split(" ", 1)[1] if " " in where else where, set()), f"{where}: {key!r} is not a key the operation gives"
            within(value, allowed.get(key), f"{where}.{key}", extra)
    elif isinstance(answer, list) and isinstance(allowed, list) and allowed:
        for element in answer:
            within(element, allowed[0], f"{where}[]", extra)


def check_shape(value, skel, where):
    """A value against a key skeleton of a design's shape: required keys there, no key beyond a closed object's, words from their list."""
    if "any" in skel:
        errors = []
        for option in skel["any"]:
            try:
                check_shape(value, option, where)
                return
            except AssertionError as e:
                errors.append(str(e))
        raise AssertionError(f"{where}: matches no form: {errors[:3]}")
    if "enum" in skel:
        assert value in skel["enum"], f"{where}: {value!r} is not one of {skel['enum']}"
        return
    kind = skel.get("type")
    if kind == "null":
        assert value is None, f"{where}: not null"
    elif kind == "object":
        assert isinstance(value, dict), f"{where}: not an object"
        for key in skel.get("required", []):
            assert key in value, f"{where}: the key {key!r} is missing"
        for key, item in value.items():
            if key in skel.get("keys", {}):
                check_shape(item, skel["keys"][key], f"{where}.{key}")
            elif "values" in skel:
                check_shape(item, skel["values"], f"{where}.{key}")
            else:
                assert not skel.get("closed"), f"{where}: the key {key!r} is not in the shape"
    elif kind == "array":
        assert isinstance(value, list), f"{where}: not an array"
        for n, item in enumerate(value):
            check_shape(item, skel.get("items", {}), f"{where}[{n}]")
    elif kind == "string":
        assert isinstance(value, str), f"{where}: not text"
    elif kind == "integer":
        assert isinstance(value, int) and not isinstance(value, bool), f"{where}: not an integer"
    elif kind == "number":
        assert isinstance(value, (int, float)) and not isinstance(value, bool), f"{where}: not a number"
    elif kind == "boolean":
        assert isinstance(value, bool), f"{where}: not true or false"


@pytest.fixture(scope="module")
def answers(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed")
    lines = "\n".join(f"out[{json.dumps(name)}] = await take(() => {call});" for name, call in CALLS.items() if name not in LIVE)
    return run_node(tmp_path_factory.mktemp("answers"), lines + "\nout.__seen = seen;")


@needs_node
def test_every_mock_of_a_route_the_service_has_answers_with_the_keys_of_its_fixture(answers):
    fixtures = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in FIXTURES.glob("*.json")}
    pending = None
    for kind in ("plan", "question", "review", "effect"):
        pending = merged(pending, skeleton_of(fixtures[f"pending-{kind}"]))
    for name, fixture in FIXTURE_OF.items():
        if name in LIVE:
            continue
        got = answers[name]
        assert got["ok"], (name, got)
        if fixture is None:
            continue
        if fixture.startswith("writes."):
            allowed = skeleton_of(fixtures["writes"][fixture[7:]])
        elif fixture == "pending-review":
            allowed = pending
        else:
            allowed = skeleton_of(fixtures[fixture])
        if name == "task":
            allowed["pending"] = [pending]
        if name == "status":
            allowed = merged(allowed, merged(skeleton_of(fixtures["status-live"]), skeleton_of(fixtures["status-routing"])))
        within(got["value"], allowed, name, ADDED)
        if isinstance(allowed, dict) and name in ("projects", "sources", "reminders", "profile", "costs"):     # the answers that always carry every key
            assert set(allowed) <= set(got["value"]), (name, set(allowed) - set(got["value"]))
    if "sources" not in LIVE:
        assert {"removed"} <= set(answers["sources"]["value"])
    if "reminders" not in LIVE:
        assert "recently_cancelled" in answers["reminders"]["value"]


@needs_node
def test_every_mock_of_a_route_the_service_does_not_have_answers_in_the_shape_its_design_names(answers):
    checked = []
    for name in [n for n in GAPS if n not in LIVE]:
        got = answers[name]
        if name in ("sourceVersionFile",):
            assert got["ok"] and "Starter" in got["value"]["blob"], "the original file's bytes"
            continue
        if name in ("memoryEdit", "memoryErase", "pairing"):
            assert not got["ok"] and got["status"] == 409 and got["word"] == "refused", (name, got)     # drawn from a stale hash, or a wrong code: refused
            continue
        assert got["ok"], (name, got)
        check_shape(got["value"], SHAPES[name]["answer"], name)
        checked.append(name)
    assert len(checked) == len([n for n in GAPS if n not in LIVE]) - len({"sourceVersionFile", "memoryEdit", "memoryErase", "pairing"} - LIVE)
    # G-11 and G-12: a reminder by its recipient's reference answers in the design's shape of `remind`, the list in the design's shape of `reminders`
    if "remind" not in LIVE:
        check_shape(answers["remind"]["value"], SHAPES["remind"]["answer"], "remind")
    if "reminders" not in LIVE:
        check_shape(answers["reminders"]["value"], SHAPES["reminders"]["answer"], "reminders")


@needs_node
def test_the_mocks_answer_from_memory_and_reach_the_service_only_for_the_token_check(answers):
    urls = [s["url"] for s in answers["__seen"]]
    assert urls == ([] if "versions" in LIVE else ["/api/v1/versions"]), urls
    assert all(s["auth"] == "Bearer " + "t" * 64 for s in answers["__seen"])
    # the long-form panels' video and audio routes answer not_mocked (their panels open on the running service): the state the page draws
    for name in [n for n in ("videoCatalogue", "audioList", "mediaList", "captionsRead") if n not in LIVE]:
        assert not answers[name]["ok"] and answers[name]["status"] == 404 and answers[name]["word"] == "not_mocked", name


# --- going live -----------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_deleting_a_mocks_line_sends_that_functions_real_request_and_only_that_one(tmp_path):
    body = [f"useWorld(...{json.dumps(sorted(CALLS))});"]      # every line put back, so that the rule is shown for each function
    PROBE = CALLS["agents"]
    for name, call in CALLS.items():
        body.append(f"""{{ const before = seen.length; const kept = MOCKS[{json.dumps(name)}]; delete MOCKS[{json.dumps(name)}];
  out[{json.dumps(name)}] = {{ got: await take(() => {call}), sent: seen.slice(before) }}; MOCKS[{json.dumps(name)}] = kept;
  out[{json.dumps(name)}].other = await take(() => {PROBE}); out[{json.dumps(name)}].after = seen.length - before; }}""")
    got = run_node(tmp_path, "\n".join(body))
    routes = [(r["method"], shape(r["pattern"])) for r in service.ROUTES]
    for name, entry in got.items():
        sent = entry["sent"]
        assert len(sent) == 1, (name, sent)
        method, url = sent[0]["method"], sent[0]["url"].split("?")[0]
        assert entry["after"] == 1, f"{name}: the other functions keep their mocks"
        if name in GAPS:
            gap, gap_method, route = GAPS[name]
            bare = url[len("/api/v1"):] if url.startswith("/api/v1") else url
            assert method == gap_method and len(shape(bare)) == len(shape(route)), (name, method, url, route)
            assert all(a == b or b == "*" for a, b in zip(bare.split("/"), shape(route))), (name, url, route)
        else:
            assert url.startswith("/api/v1/"), (name, url)
            parts = tuple(url[len("/api/v1"):].split("/"))
            assert any(m == method and len(s) == len(parts) and all(a == b or b == "*" for a, b in zip(parts, s)) for m, s in routes), (name, method, url)


@needs_node
def test_with_every_mock_off_each_function_sends_its_real_request(tmp_path):
    body = "\n".join(f"{{ const before = seen.length; await take(() => {call}); out[{json.dumps(name)}] = seen.length - before; }}" for name, call in CALLS.items())
    got = run_node(tmp_path, body, mocks=False)
    assert got == {name: 1 for name in CALLS}


# --- the token stays real ---------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_token_files_read_and_the_token_check_reach_the_service_and_a_refused_token_is_the_pages_401(tmp_path):
    got = run_node(tmp_path, """
let refused = 0;
api.onAuthFailure(() => { refused += 1; });
reply = (url) => (url === "/token-file" ? { status: 200, body: { token_file: "/x", commands: {} } } : { status: 200, body: { versions: {} } });
out.tokenFile = await take(() => api.tokenFile());
out.accepted = await take(() => api.versions());
reply = () => ({ status: 401, body: { error: "token", message: "the token is not the service's" } });
out.refused = await take(() => api.versions());
out.refusedCount = refused;
reply = () => { throw new TypeError("no service"); };
out.gone = await take(() => api.versions());
out.sent = seen.map((s) => [s.url, s.auth === null]);
""")
    assert got["tokenFile"]["ok"] and got["tokenFile"]["value"]["token_file"] == "/x"
    assert got["accepted"]["ok"] and got["accepted"]["value"] == {"versions": {}}, "versions is live: the service's own answer"
    assert not got["refused"]["ok"] and got["refused"]["status"] == 401 and got["refusedCount"] == 1, "a refused token is the page's 401: the gate comes back"
    assert not got["gone"]["ok"] and got["gone"]["status"] == 0, "no service, no answer: the mocks never stand in for the service's check"
    assert got["sent"] == [["/token-file", True], ["/api/v1/versions", False], ["/api/v1/versions", False], ["/api/v1/versions", False]]


@needs_node
def test_with_no_token_a_mocked_read_is_refused_as_the_real_one_is(tmp_path):
    got = run_node(tmp_path, """
const { clearToken } = await import("@JS@/token.js");
clearToken();
let refused = 0;
api.onAuthFailure(() => { refused += 1; });
out.read = await take(() => api.agents("3f9a1c07d2b4"));
out.refused = refused;
out.sent = seen.length;
""")
    assert not got["read"]["ok"] and got["read"]["status"] == 401 and got["refused"] == 1 and got["sent"] == 0


# --- writes change the world ----------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_plan_approved_by_its_exact_hash_leaves_the_inbox_and_its_tasks_appear_and_a_wrong_hash_is_refused(tmp_path):
    got = run_node(tmp_path, f"""
useWorld(...{json.dumps(sorted(LIVE))});
let writes = 0;
api.onWrite(() => {{ writes += 1; }});
const made = await api.request('{P}', 'Write the FAQ page');
const job = await api.route('{P}', made.request, {{ flow: 'launch-page' }});
await api.pollJob(job.job, 200);
const open = (await api.pending('{P}')).pending.find((p) => p.kind === 'plan');
const item = await api.pendingItem('{P}', open.id);
const wrong = await api.approve('{P}', open.id, '0'.repeat(64));
out.wrong = await api.pollJob(wrong.job, 200);
out.stillOpen = (await api.pending('{P}')).pending.some((p) => p.id === open.id);
const approved = await api.approve('{P}', open.id, item.payload.plan_sha256);
out.done = (await api.pollJob(approved.job, 200)).state;
out.leftInbox = !(await api.pending('{P}')).pending.some((p) => p.id === open.id);
const status = await api.status('{P}');
out.tasks = status.requests.find((r) => r.id === made.request).tasks.map((t) => t.key);
out.planKeys = item.payload.tasks.map((t) => t.key);
out.writes = writes;
""")
    assert got["wrong"]["state"] == "failed" and got["wrong"]["error"]["error"] == "refused" and got["stillOpen"], "a hash that is not the exact content's is refused"
    assert got["done"] == "done" and got["leftInbox"] and got["tasks"] == got["planKeys"] and got["writes"] >= 4


@needs_node
def test_writes_change_the_mock_world_so_each_flow_runs_end_to_end(tmp_path):
    got = run_node(tmp_path, f"""
useWorld(...{json.dumps(sorted(LIVE))});
await api.setMode('{P}', 'bruno', 'stopped');
out.mode = (await api.agents('{P}')).agents.find((a) => a.name === 'bruno').mode;
out.offState = (await api.agentStates('{P}')).agents.find((a) => a.agent === 'bruno').state;
await api.sourceAdd('{P}', 'faq', 'file', 'faq.csv', {{ description: 'The questions.' }});
out.sources = (await api.sources('{P}')).sources.map((s) => s.id);
await api.sourceRemove('{P}', 'faq');
const removed = await api.sources('{P}');
out.afterRemove = [removed.sources.map((s) => s.id), removed.removed.map((s) => s.id)];
await api.sourceRestore('{P}', 'faq');
out.afterRestore = (await api.sources('{P}')).sources.map((s) => s.id);
const reopened = await api.reopen('{P}', 101);
out.reopened = (await api.pending('{P}')).pending.some((p) => p.id === reopened.pending);
out.again = await take(() => api.reopen('{P}', 101));
out.personTaken = await take(() => api.reopen('{P}', 1));
const mem = (await api.memories('{P}', 'ada')).items[0];
out.staleErase = await take(() => api.memoryErase('{P}', 'ada', mem.id, '0'.repeat(64)));
await api.memoryErase('{P}', 'ada', mem.id, mem.sha256);
out.erased = (await api.memories('{P}', 'ada')).items.find((m) => m.id === mem.id).state;
const layout = await api.layout('{P}');
await api.layoutSet('{P}', {{ schema: 1, rooms: [] }}, layout.sha256);
out.staleLayout = await take(() => api.layoutSet('{P}', {{ schema: 1, rooms: [] }}, 'none'));
out.layoutPresent = (await api.layout('{P}')).present;
const code = await api.pairCode();
out.access = (await api.phoneAccess()).code.state;
out.paired = await take(() => api.pairing(code.code, 'Work phone'));
out.devices = (await api.devices()).devices.length;
await api.remind('{P}', 'in 1h', 'Call the printer.', {{ recipient: '9f02d6e81b5c' }});
out.reminders = (await api.reminders('{P}')).open.map((r) => r.text);
await api.say('{P}', 'Is the page ready? @clara', {{ conversation: 'team' }});
const team = (await api.conversation('{P}', {{ conversation: 'team' }})).messages;
out.team = team.slice(-2).map((m) => m.role);
out.found = (await api.feedSearch('{P}', 'pricing cards')).days.length > 0;
out.noWords = await take(() => api.feedSearch('{P}', '  '));
""")
    assert got["mode"] == "stopped" and got["offState"] == "off", "pausing an agent changes its state"
    assert got["sources"] == ["pricing-plans", "faq"], "adding a source lists it"
    assert got["afterRemove"] == [["pricing-plans"], ["faq"]] and got["afterRestore"] == ["pricing-plans", "faq"]
    assert got["reopened"] and got["again"]["status"] == 409 and got["personTaken"]["status"] == 409, "only a decision an agent took is reopened, once"
    assert got["staleErase"]["status"] == 409 and got["erased"] == "erased", "an erase names the hash of the item it was drawn from"
    assert got["staleLayout"]["status"] == 409 and got["layoutPresent"] is True
    assert got["access"] == "live" and got["paired"]["ok"] and got["devices"] == 2
    assert "Call the printer." in got["reminders"]
    assert got["team"] == ["user", "assistant"] and got["found"] and got["noWords"]["status"] == 400


def test_the_batches_live_set_is_the_reads_the_gaps_and_the_writes_so_far():
    assert len(LIVE_READS) == 40 and len(GAPS) == 48 and len(LIVE_WRITES) == 12 and len(LIVE_FILES) == 7 and len(LIVE_STOPS) == 3 and len(LIVE_DECISIONS) == 8 and len(LIVE_SETTINGS) == 3 and len(LIVE_CONSENTS) == 4 and len(LIVE_VIDEO) == 6 and len(LIVE_HIDDEN) == 4 and len(LIVE_REST) == 12 and len(LIVE_SET) == 2 and len(LIVE) == 149
    source = CLIENT.read_text(encoding="utf-8")
    for name in LIVE_READS:
        body = source[source.index(f"function {name}("):]
        body = body[:body.index("\n}\n")]
        assert 'send("GET"' in body or "send('GET'" in body, f"{name} is a read"
    for name in LIVE_WRITES | LIVE_FILES | LIVE_STOPS | LIVE_DECISIONS | LIVE_SETTINGS | LIVE_CONSENTS | LIVE_VIDEO | LIVE_HIDDEN | LIVE_REST:
        body = source[source.index(f"function {name}("):]
        body = body[:body.index("\n}\n")]
        assert 'send("POST"' in body, f"{name} is a write"
    assert not {"sync", "dispatch"} & set(exported(source)), "no control: they come back with one (a sync writes to outside platforms, a dispatch starts paid runs)"
    assert table_names() == [] and re.search(r"^export const MOCKS = \{\};$", TABLE.read_text(encoding="utf-8"), re.M), "no function is mocked"


@needs_node
def test_the_first_writes_send_only_what_their_route_takes(tmp_path):
    body = "\n".join(f"{{ const before = seen.length; await take(() => {CALLS[name]}); out[{json.dumps(name)}] = seen.slice(before); }}" for name in sorted(LIVE_WRITES))
    got = run_node(tmp_path, body, mocks=False)
    routes = [(r["method"], shape(r["pattern"]), r) for r in service.ROUTES]
    assert set(got) == LIVE_WRITES
    for name, sent in got.items():
        assert len(sent) == 1, (name, sent)
        method, url = sent[0]["method"], sent[0]["url"].split("?")[0]
        parts = tuple(url[len("/api/v1"):].split("/"))
        found = [r for m, s, r in routes if m == method and len(s) == len(parts) and all(a == b or b == "*" for a, b in zip(parts, s))]
        assert found, (name, method, url)
        route = found[0]
        row = operations.by_name(route["op"])
        args = {a["name"]: a for a in row["args"]}
        allowed = [n for n in (args if route["take"] is None else route["take"]) if n not in route["bind"] and n not in set(route["hidden"])]
        given = set(json.loads(sent[0]["body"]) or {}) if sent[0]["body"] else set()
        assert given <= set(allowed), (name, sorted(given - set(allowed)), allowed)
        required = {n for n in allowed if args[n].get("required")}
        assert required <= given, (name, sorted(required - given))


@needs_node
def test_the_file_writes_send_only_what_their_route_takes(tmp_path):
    body = "\n".join(f"{{ const before = seen.length; await take(() => {CALLS[name]}); out[{json.dumps(name)}] = seen.slice(before); }}" for name in sorted(LIVE_FILES))
    got = run_node(tmp_path, body, mocks=False)
    routes = [(r["method"], shape(r["pattern"]), r) for r in service.ROUTES]
    assert set(got) == LIVE_FILES
    for name, sent in got.items():
        assert len(sent) == 1, (name, sent)
        method, url = sent[0]["method"], sent[0]["url"].split("?")[0]
        parts = tuple(url[len("/api/v1"):].split("/"))
        found = [r for m, s, r in routes if m == method and len(s) == len(parts) and all(a == b or b == "*" for a, b in zip(parts, s))]
        assert len(found) == 1, (name, method, url)
        route = found[0]
        if route["upload"]:
            payload = json.loads(sent[0]["body"])
            assert set(payload) == {"name", "content_base64"}, (name, sorted(payload))
            assert isinstance(payload["name"], str) and isinstance(payload["content_base64"], str), name
            assert service.UPLOAD_NAME.fullmatch(payload["name"]), (name, payload["name"])
            base64.b64decode(payload["content_base64"], validate=True)
            continue
        row = operations.by_name(route["op"])
        args = {a["name"]: a for a in row["args"]}
        allowed = [n for n in (args if route["take"] is None else route["take"]) if n not in route["bind"] and n not in set(route["hidden"])]
        given = set(json.loads(sent[0]["body"]) or {}) if sent[0]["body"] else set()
        assert given <= set(allowed), (name, sorted(given - set(allowed)), allowed)
        required = {n for n in allowed if args[n].get("required")}
        assert required <= given, (name, sorted(required - given))


def sent_matches_routes(tmp_path: Path, calls: dict) -> None:
    """Run each call of `calls` (name -> JavaScript) with the mocks off and check that it sends one request, to exactly one route of the service, with
    only the keys that route takes and every required one."""
    body = "\n".join(f"{{ const before = seen.length; await take(() => {js}); out[{json.dumps(name)}] = seen.slice(before); }}" for name, js in sorted(calls.items()))
    got = run_node(tmp_path, body, mocks=False)
    routes = [(r["method"], shape(r["pattern"]), r) for r in service.ROUTES]
    assert set(got) == set(calls)
    for name, sent in got.items():
        assert len(sent) == 1, (name, sent)
        method, url = sent[0]["method"], sent[0]["url"].split("?")[0]
        parts = tuple(url[len("/api/v1"):].split("/"))
        found = [r for m, s, r in routes if m == method and len(s) == len(parts) and all(a == b or b == "*" for a, b in zip(parts, s))]
        assert len(found) == 1, (name, method, url)
        route = found[0]
        row = operations.by_name(route["op"])
        args = {a["name"]: a for a in row["args"]}
        allowed = [n for n in (args if route["take"] is None else route["take"]) if n not in route["bind"] and n not in set(route["hidden"])]
        given = set(json.loads(sent[0]["body"]) or {}) if sent[0]["body"] else set()
        assert given <= set(allowed), (name, sorted(given - set(allowed)), allowed)
        required = {n for n in allowed if args[n].get("required")}
        assert required <= given, (name, sorted(required - given))


@needs_node
def test_the_stops_send_only_what_their_route_takes(tmp_path):
    sent_matches_routes(tmp_path, {name: CALLS[name] for name in LIVE_STOPS})


@needs_node
def test_the_decisions_send_only_what_their_route_takes(tmp_path):
    # `say` goes with the planning agent's shape: the service's `say` takes only `text`; `{conversation}` is G-32 and is sent only while threadsOpen
    calls = {name: CALLS[name] for name in LIVE_DECISIONS}
    calls["say"] = f"api.say('{P}', 'Write the FAQ page')"
    sent_matches_routes(tmp_path, calls)


@needs_node
def test_the_settings_send_only_what_their_route_takes(tmp_path):
    # routineCreate goes with the fields the page's form sends (models/longform.js routineFields): the route requires a name and a flow
    calls = {name: CALLS[name] for name in LIVE_SETTINGS}
    calls["routineCreate"] = f"api.routineCreate('{P}', {{ name: 'evening', flow: 'weekly-report', every: 'minutes', minutes: 30 }})"
    sent_matches_routes(tmp_path, calls)


@needs_node
def test_the_consents_send_only_what_their_route_takes(tmp_path):
    # each goes with the fields its page caller sends: the four of the agent's consent, the routine's consent, the approval's hash
    calls = {name: CALLS[name] for name in LIVE_CONSENTS}
    calls["giveConsent"] = f"api.giveConsent('{P}', 'bruno', {{ model: 'example-model-c', mode: 'autonomous', config_sha256: 'c', warning_sha256: 'w' }})"
    calls["routineChange"] = f"api.routineChange('{P}', 1, {{ consent: true, warning_sha256: 'w' }})"
    calls["routineApprove"] = f"api.routineApprove('{P}', 1, 'x')"
    sent_matches_routes(tmp_path, calls)


@needs_node
def test_the_video_writes_send_only_what_their_route_takes(tmp_path):
    calls = {name: CALLS[name] for name in LIVE_VIDEO - {"mediaIn"}}
    calls["captionsEdit"] = f"api.captionsEdit('{P}', 1, 1, [{{ op: 'edit', index: 0, text: 'x' }}])"
    sent_matches_routes(tmp_path, calls)


@needs_node
def test_the_upload_of_a_recording_sends_the_bytes_to_the_one_stream_route(tmp_path):
    got = run_node(tmp_path, f"await take(() => {CALLS['mediaIn']}); out.sent = seen.map((s) => [s.method, s.url, typeof s.body]);", mocks=False)
    route = next(r for r in service.ROUTES if r["op"] == "media-in")
    assert route["stream"] and got["sent"] == [["POST", f"/api/v1/projects/{P}/media", "object"]], "the file itself, never a JSON text"


@needs_node
def test_the_writes_with_no_control_send_only_what_their_route_takes(tmp_path):
    calls = {name: CALLS[name] for name in LIVE_HIDDEN}
    calls["remind"] = f"api.remind('{P}', 'in 2h', 'Check the page.', {{ to: 'telegram:1' }})"     # the route takes no `recipient` yet (G-11)
    calls["audioRole"] = f"api.audioRole('{P}', 'calm', {{ role: 'intro' }})"
    calls["audioRemove"] = f"api.audioRemove('{P}', 'calm', false)"
    sent_matches_routes(tmp_path, calls)


@needs_node
def test_with_the_table_as_shipped_every_write_and_gap_reaches_the_service_for_the_example_projects_too(tmp_path):
    """The mock world answers an example project's id with example data: with no line for a function, no press on a real project whose id equals one can be
    answered that way."""
    names = sorted(LIVE - LIVE_READS - {"versions"})
    body = []
    for name in names:
        for project in (P, H, A):
            call = re.sub(f"{P}|{H}|{A}", project, CALLS[name])
            body.append(f"{{ const before = seen.length; await take(() => {call}); out[{json.dumps(name + ' ' + project)}] = seen.length - before; }}")
    got = run_node(tmp_path, "\n".join(body))
    assert got == {f"{name} {project}": 1 for name in names for project in (P, H, A)}


@needs_node
def test_the_videos_costly_outgoing_and_approving_writes_send_only_what_their_route_takes(tmp_path):
    # each with the arguments its page caller sends
    calls = {name: CALLS[name] for name in LIVE_REST}
    calls["videoMediaFind"] = f"api.videoMediaFind('{P}', 1, 'a')"
    calls["videoMediaWebsearch"] = f"api.videoMediaWebsearch('{P}', 1, 'a')"
    calls["videoMediaScanExplain"] = f"api.videoMediaScanExplain('{P}', 1, 'a')"
    calls["videoDirect"] = f"api.videoDirect('{P}', 1, 'shorter cards', 'a')"
    calls["videoMediaApprove"] = f"api.videoMediaApprove('{P}', 1, 'a')"
    calls["videoMediaApproveAsset"] = f"api.videoMediaApproveAsset('{P}', 1, 'beat7', 'a', 'a')"
    calls["videoAudioApprove"] = f"api.videoAudioApprove('{P}', 1, 'a')"
    calls["videoDraftApprove"] = f"api.videoDraftApprove('{P}', 1, 'a')"
    calls["videoMediaFetchPicks"] = f"api.videoMediaFetchPicks('{P}', 1, 'a')"
    calls["audioFind"] = f"api.audioFind('{P}', 'music', 'calm', 'a')"
    calls["audioFetch"] = f"api.audioFetch('{P}', 'f', 'c1', 'a')"
    calls["audioKeep"] = f"api.audioKeep('{P}', 'f', 'c1', '', true)"
    sent_matches_routes(tmp_path, calls)
