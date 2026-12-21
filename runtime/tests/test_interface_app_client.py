"""The client functions of the new page's places (package A-4, gap G-3 of the new interface's plan): the 13 functions of interface/js/api.js that read and
write an agent's profile, the project's sources and its reminders. Each is run under Node over the real api.js and a stand-in for `fetch`, and the
request it sends is checked against the service's own table: the route it names (runtime/service.py `match`), the operation that route calls, and the
body, which the service's own `arguments` (or, for the file route, its upload rule) must take as it is. The token travels as the bearer header alone.
The values sent (the agent, the source, the reminder, the hashes) are read from the demo fixtures that scripts/demo_fixtures.py writes from the real
operations, never typed here. No browser, no service, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_client.py
"""
from __future__ import annotations

import json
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
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the client is tested only by its text")

TOKEN = "t" * 64
PROJECT = "3f9a1c07d2b4"
# The 13 functions of G-3, the operation each one's route calls, and whether it writes. The ten writes are the ones the plan names (B-1's derived
# write set must hold them).
FUNCTIONS = {
    "profile": "profile", "profileSet": "profile-set", "profileAccept": "profile-accept", "profileReject": "profile-reject",
    "sources": "sources", "sourceAdd": "source-add", "sourceImport": "source-import", "sourceRefresh": "source-refresh", "sourceDescribe": "source-describe",
    "reminders": "reminders", "remind": "remind", "reminderForget": "reminder-forget", "reminderRestore": "reminder-restore",
}
WRITES = ["profileSet", "profileAccept", "profileReject", "sourceAdd", "sourceImport", "sourceRefresh", "sourceDescribe", "remind", "reminderForget",
          "reminderRestore"]
NOT_ADDED = ("profilePropose", "mediaRemove")     # an agent only proposes; "removed for good" has no screen that calls it


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def values() -> dict:
    """What the calls send, read from the fixtures: the agent and its hashes, the source and its file, the reminder and the listed sender."""
    profile, catalog, reminders = fixture("profile"), fixture("sources"), fixture("reminders")
    source = catalog["sources"][0]
    return {"project": PROJECT, "agent": profile["agent"], "text": profile["proposal"]["text"], "base": profile["sha256"],
            "proposal": profile["proposal"]["sha256"], "source": source["id"], "file": source["catalog"]["name"], "type": source["type"],
            "origin": source["origin"], "description": source["description"], "reminder": reminders["open"][0]["id"],
            "when": "in 2h", "words": reminders["open"][0]["text"], "to": "telegram:4040404040"}


CALLS = r"""
import { setToken } from "@JS@/token.js";

const V = @VALUES@;
const seen = [];
let answer = { status: 200, body: { ok: true } };
globalThis.fetch = async (url, init) => {
  seen.push({ method: init.method, url, headers: init.headers, credentials: init.credentials, body: init.body === undefined ? null : JSON.parse(init.body) });
  const given = answer;
  return { ok: given.status < 300, status: given.status, json: async () => given.body };
};
setToken("@TOKEN@");
const api = await import("@JS@/api.js");
const out = { calls: {} };
const record = async (name, call) => { const before = seen.length; const got = await call(); out.calls[name] = { request: seen[before], answer: got, count: seen.length - before }; };
await record("profile", () => api.profile(V.project, V.agent));
await record("profileSet", () => api.profileSet(V.project, V.agent, V.text, V.base));
await record("profileAccept", () => api.profileAccept(V.project, V.agent, V.proposal));
await record("profileReject", () => api.profileReject(V.project, V.agent, V.proposal));
await record("sources", () => api.sources(V.project));
await record("sourceAdd", () => api.sourceAdd(V.project, V.source, V.type, V.origin, { description: V.description }));
await record("sourceImport", () => api.sourceImport(V.project, V.source, V.file, "aXRlbSxwcmljZQo="));
await record("sourceRefresh", () => api.sourceRefresh(V.project, V.source));
await record("sourceDescribe", () => api.sourceDescribe(V.project, V.source, V.description));
await record("reminders", () => api.reminders(V.project));
await record("remind", () => api.remind(V.project, V.when, V.words, { to: V.to }));
await record("reminderForget", () => api.reminderForget(V.project, V.reminder));
await record("reminderRestore", () => api.reminderRestore(V.project, V.reminder));
// a source added with no description sends none; an odd id is encoded as one path part
await record("sourceAddBare", () => api.sourceAdd(V.project, V.source, V.type, V.origin));
await record("profileOdd", () => api.profile(V.project, "a/b?c"));
// a refusal comes back as the client's error, with the service's word and sentence; a signal reaches fetch
answer = { status: 409, body: { error: "refused", message: "the profile changed since you read it" } };
try { await api.profileSet(V.project, V.agent, V.text, V.base); out.refused = null; } catch (e) { out.refused = [e.name, e.status, e.word, e.message, e.refused]; }
console.log(JSON.stringify(out));
"""


def run_node(tmp_path: Path, given: dict) -> dict:
    script = tmp_path / "client.mjs"
    script.write_text(CALLS.replace("@VALUES@", json.dumps(given)).replace("@TOKEN@", TOKEN).replace("@JS@", JS.as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def sent(tmp_path_factory) -> dict:
    if NODE is None:
        pytest.skip("node is not installed")
    return run_node(tmp_path_factory.mktemp("client"), values())


def exported() -> dict:
    """Each exported function of api.js and its body."""
    source = CLIENT.read_text(encoding="utf-8")
    return {re.match(r"\w+", chunk).group(0): chunk.split("\n}\n", 1)[0] for chunk in source.split("\nexport function ")[1:]}


# --- the functions and their routes, by the text --------------------------------------------------------------------------------------------


def test_the_thirteen_functions_are_exported_and_the_ten_writes_are_posts():
    bodies = exported()
    assert set(FUNCTIONS) <= set(bodies), sorted(set(FUNCTIONS) - set(bodies))
    posts = {name for name, body in bodies.items() if 'send("POST"' in body}
    assert set(WRITES) <= posts, "every write of G-3 sends a POST, so a write set derived from api.js holds it"
    assert not ({"profile", "sources", "reminders"} & posts), "the three reads send a GET"
    assert len(WRITES) == 10 and len(FUNCTIONS) == 13
    for name in NOT_ADDED:
        assert name not in bodies, f"{name} is not a function of the page"


def test_the_url_routes_of_a_source_are_not_called_by_the_page():
    source = CLIENT.read_text(encoding="utf-8")
    assert "/import`" not in source and "/refresh/files`" not in source, "the page imports and refreshes from a file or with no body only"


def test_each_write_is_one_the_pages_policy_is_asked_about():
    permissions = (JS / "permissions.js").read_text(encoding="utf-8")
    ops = dict(re.findall(r"^\s+(\w+): \"([a-z-]+)\",$", re.search(r"export const OPS = Object\.freeze\(\{(.*?)\n\}\);", permissions, re.S).group(1), re.M))
    for name in WRITES:
        assert ops.get(name) == FUNCTIONS[name], f"{name} is gated by `can` on the operation {FUNCTIONS[name]}"
        assert "page" in operations.by_name(FUNCTIONS[name])["channels"], f"{FUNCTIONS[name]} is an operation the page may call"


# --- what each function sends ---------------------------------------------------------------------------------------------------------------


EXPECTED = {
    "profile": ("GET", "/agents/{agent}/profile", None),
    "profileSet": ("POST", "/agents/{agent}/profile", {"text": "{text}", "base_sha256": "{base}"}),
    "profileAccept": ("POST", "/agents/{agent}/profile/accept", {"sha256": "{proposal}"}),
    "profileReject": ("POST", "/agents/{agent}/profile/reject", {"sha256": "{proposal}"}),
    "sources": ("GET", "/sources", None),
    "sourceAdd": ("POST", "/sources", {"source_id": "{source}", "source_type": "{type}", "origin": "{origin}", "description": "{description}"}),
    "sourceImport": ("POST", "/sources/{source}/files", {"name": "{file}", "content_base64": "aXRlbSxwcmljZQo="}),
    "sourceRefresh": ("POST", "/sources/{source}/refresh", {}),
    "sourceDescribe": ("POST", "/sources/{source}/description", {"description": "{description}"}),
    "reminders": ("GET", "/reminders", None),
    "remind": ("POST", "/reminders", {"when": "{when}", "text": "{words}", "to": "{to}"}),
    "reminderForget": ("POST", "/reminders/{reminder}/forget", {}),
    "reminderRestore": ("POST", "/reminders/{reminder}/restore", {}),
}


def filled(value, given: dict):
    if isinstance(value, dict):
        return {k: filled(v, given) for k, v in value.items()}
    return value.format(**given) if isinstance(value, str) else value


@needs_node
@pytest.mark.parametrize("name", sorted(FUNCTIONS))
def test_each_function_sends_its_route_with_the_token_as_the_bearer_header_and_a_body_the_service_takes(sent, name):
    given = values()
    method, tail, body = EXPECTED[name]
    call = sent["calls"][name]
    request = call["request"]
    assert call["count"] == 1, "one request for one call"
    assert call["answer"] == {"ok": True}, "the answer is what the service answered"
    path = f"/api/v1/projects/{PROJECT}" + filled(tail, given)
    assert (request["method"], request["url"]) == (method, path)
    assert request["headers"]["Authorization"] == f"Bearer {TOKEN}" and request["credentials"] == "omit"
    assert TOKEN not in request["url"] and TOKEN not in json.dumps(request["body"]), "the token travels as the bearer header only"
    if method == "POST":
        assert request["headers"]["Content-Type"] == "application/json"
        assert request["body"] == filled(body, given)
    else:
        assert request["body"] is None and "?" not in request["url"], "a read sends no body and no query"
    # the service's own table: the route, its operation, and the body as the service reads it
    found = service.match(method, request["url"])
    assert found is not None, f"{method} {request['url']} is not a route of the service"
    route, params = found
    assert route["op"] == FUNCTIONS[name]
    row = operations.by_name(route["op"])
    assert "page" in row["channels"], f"{route['op']} is an operation the page may call"
    if route["upload"]:
        assert set(request["body"]) == {"name", "content_base64"} and service.UPLOAD_NAME.fullmatch(request["body"]["name"])
    elif method == "POST":
        taken = service.arguments(row, route, params, request["body"], False)
        assert set(taken) >= set(route["bind"]) | set(request["body"]), (name, taken)
    else:
        assert route["take"] == () and service.arguments(row, route, params, {}, True) is not None


@needs_node
def test_a_source_added_with_no_description_sends_none_and_an_odd_part_is_encoded(sent):
    bare = sent["calls"]["sourceAddBare"]["request"]
    assert "description" not in bare["body"] and set(bare["body"]) == {"source_id", "source_type", "origin"}
    odd = sent["calls"]["profileOdd"]["request"]
    assert odd["url"] == f"/api/v1/projects/{PROJECT}/agents/a%2Fb%3Fc/profile", "an agent's name is one path part, encoded"


@needs_node
def test_a_refusal_is_the_clients_error_with_the_services_word_and_sentence(sent):
    assert sent["refused"] == ["ApiError", 409, "refused", "the profile changed since you read it", True]


# --- the fixtures the functions read --------------------------------------------------------------------------------------------------------


def test_the_three_fixtures_hold_what_the_handlers_send():
    profile, catalog, reminders = fixture("profile"), fixture("sources"), fixture("reminders")
    assert re.fullmatch(r"[0-9a-f]{64}", profile["sha256"]) and re.fullmatch(r"[0-9a-f]{64}", profile["proposal"]["sha256"])
    assert profile["proposal"]["base_sha256"] == profile["sha256"], "the proposal was made against the profile the answer shows"
    assert profile["proposal"]["by"].startswith("agent:"), "an agent proposed it"
    assert catalog["sources"] and catalog["sources"][0]["versions"] >= 1 and catalog["sources"][0]["status"] == "ok"
    assert reminders["open"] and reminders["not_sent"] and reminders["not_sent"][0]["why"]
    for row in reminders["open"] + reminders["not_sent"]:
        assert "4040404040" not in json.dumps(row), "a reminder names the sender's profile, never the sender's id"
