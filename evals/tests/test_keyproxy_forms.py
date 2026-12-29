"""Tests of the requests the key proxy forwards for a run without the web: those it knows, as they are, and no other (FORMS of
evals/container/keyproxy/keyproxy.py). fixtures/keyproxy-runner-forms.json holds the forms the two pinned runners send, taken from what they
sent through the proxy to a stand-in provider (pictures, documents, files, helpers, a skill, tools loaded later), every text cut to one letter.
Offline: no docker, no model, no real key.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_keyproxy_forms.py
"""
from __future__ import annotations

import http.client
import importlib.util
import json
from pathlib import Path

import pytest

import test_keyproxy_meter as mt
from test_keyproxy_meter import make, provider, tls  # noqa: F401

kp = mt.kp
RUNNERS = json.loads((Path(__file__).resolve().parent / "fixtures" / "keyproxy-runner-forms.json").read_text(encoding="utf-8"))
STYLE = {mt.MESSAGES: "anthropic-messages", mt.CHAT: "openrouter-chat"}
ROUTE = {mt.MESSAGES: mt.ANTHROPIC, mt.CHAT: mt.OPENROUTER}
MODEL = {mt.MESSAGES: "claude-sonnet-5-5", mt.CHAT: "deepseek/deepseek-v4.1-flash"}
REPLY = {mt.MESSAGES: "anthropic_message.json", mt.CHAT: "openrouter_completion.json"}
OUTSIDE = "https://files.example/a"


def said(path, *content, **keys):
    """A plain request of a route with these contents in its one message and these keys in its body."""
    return {"model": MODEL[path], "max_tokens": 10, "messages": [{"role": "user", "content": [{"type": "text", "text": "hi"}, *content]}], **keys}


def held(kind, source):
    return {"type": kind, "source": source}


A, C = mt.MESSAGES, mt.CHAT
DATA = {"type": "base64", "media_type": "image/png", "data": "eA=="}
OWN = {"name": "own", "input_schema": {"type": "object"}}


def asked(block):
    """A tool the assistant called, as the conversation holds it."""
    return {**said(A), "messages": [{"role": "assistant", "content": [block]}]}


def part(**keys):
    """A message of the OpenRouter route with these keys beside its text."""
    return {**said(C), "messages": [{"role": "assistant", "content": "hi", **keys}]}


UNKNOWN = {
    "a key of the body": [(A, said(A, a_new_key=1)), (A, said(A, Model="x")), (C, said(C, a_new_key={})), (C, said(C, a_second_key=[])),
                          (A, said(A, compaction={"tools": [OWN]})), (A, said(A, fallback_credit_token="x")), (C, said(C, trace={})),
                          (C, said(C, prediction={"type": "content", "content": [{"type": "image_url", "image_url": {"url": OUTSIDE}}]}))],
    "a key of a message": [(A, {**said(A), "messages": [{"role": "user", "content": "hi", "a_new_key": 1}]}),
                           (C, {**said(C), "messages": [{"role": "user", "content": "hi", "a_new_key": 1}]})],
    "a message of another shape": [(A, {**said(A), "messages": ["hi"]})],
    "a kind of tool": [(A, said(A, tools=[OWN, {"type": "a_new_tool_20300101", "name": "x"}])), (A, said(A, tools=[{"type": "a_new_toolset"}])),
                       (A, said(A, tools=[{"type": ["custom"]}])), (A, said(A, tools=["x"])), (A, said(A, tools=[{"type": "custom\n"}])),
                       (C, said(C, tools=[{"type": "vendor:a_new_tool"}])), (C, said(C, tools=[{"function": {}}])),
                       (A, said(A, {"type": "tool_addition", "tool": {"type": "tool_definition", "definition": {"type": "a_new_tool_20300101"}}})),
                       (A, said(A, {"type": "tool_addition", "tool": {"type": "a_new_reference"}}))],
    "a key of tool": [(A, said(A, tools=[{**OWN, "type": "custom", "url": OUTSIDE, "a_server": "x"}])), (A, said(A, tools=[{**OWN, "url": OUTSIDE}])),
                      (A, said(A, {"type": "tool_addition", "tool": {"type": "tool_definition", "definition": {**OWN, "url": OUTSIDE}}}))],
    "a kind of tool choice": [(C, said(C, tool_choice={"type": "vendor:a_new_tool"})), (C, said(C, tool_choice="a_new_word")), (C, said(C, tool_choice=["auto"])),
                              (C, said(C, tool_choice={"type": "function", "function": {"name": "vendor:own"}})),
                              (A, said(A, tool_choice={"type": "a_new_tool_20300101"})), (A, said(A, tool_choice="auto"))],
    "a name of a tool": [(C, said(C, tools=[{"type": "function", "function": {"name": name, "parameters": {"type": "object"}}}])) for name in ("vendor:own", "own\n", "", "a/b", "\u00f3wn", 1)],
    "a kind of edit": [(A, said(A, context_management={"edits": [{"type": "a_new_edit_20300101"}]}))],
    "a kind of content": [(A, said(A, {"type": "a_new_block"})), (C, said(C, {"type": "a_new_part"})), (A, said(A, {"text": "no type"})), (A, said(A, "hi")),
                          (A, said(A, system=[{"type": "a_new_block"}])), (A, said(A, {"type": "tool_result", "content": [{"type": "a_new_block"}]})),
                          (A, said(A, {"type": "compaction", "content": "x"})), (C, said(C, {"type": "input_audio", "input_audio": {"data": OUTSIDE, "format": "wav"}}))],
    "a kind of caller": [(A, asked({"type": "tool_use", "id": "x", "name": "own", "input": {}, "caller": {"type": "a_new_caller"}}))],
    "a word": [(A, asked({"type": "server_tool_use", "id": "x", "name": "a_new_tool", "input": {"query": "x"}}))],
    "a kind of reasoning": [(C, part(reasoning_details=[{"type": "a_new_kind"}]))],
    "a key of reasoning": [(C, part(reasoning_details=[{"type": "reasoning.text", "text": "x", "url": OUTSIDE}]))],
    "a key of source": [(A, said(A, held("image", {**DATA, "url": OUTSIDE}))), (A, said(A, held("document", {"type": "text", "media_type": "text/plain", "data": "x", "file_id": "x"})))],
    "a key of a file": [(C, said(C, {"type": "file", "file": {"file_id": "x"}}))],
    "a kind of source": [
        (A, said(A, held("image", {"type": "url", "url": OUTSIDE}))), (A, said(A, held("document", {"type": "url", "url": OUTSIDE}))),
        (A, said(A, held("document", {"type": "file", "file_id": "x"}))), (A, said(A, held("image", "x"))),
        (A, said(A, {"type": "tool_result", "content": [held("image", {"type": "url", "url": OUTSIDE})]})),
        (A, said(A, held("document", {"type": "content", "content": [held("image", {"type": "url", "url": OUTSIDE})]})))],
    "a content that is not in the request": [
        (C, said(C, {"type": "image_url", "image_url": {"url": OUTSIDE}})), (C, said(C, {"type": "file", "file": {"filename": "a", "file_data": OUTSIDE}}))],
    "a value of another shape": [(A, said(A, {"type": "text", "text": {"type": "url", "url": OUTSIDE}})), (A, said(A, metadata={"user_id": ["x"]}))]}
CASES = [(why, path, doc) for why, found in UNKNOWN.items() for path, doc in found]


@pytest.mark.parametrize("runner", sorted(RUNNERS))
def test_what_the_pinned_runners_send_is_forwarded(provider, make, runner):  # noqa: F811
    path, doc = RUNNERS[runner]["path"], RUNNERS[runner]["body"]
    run = make(ROUTE[path], (doc["model"],))
    provider.reply = mt.fixture(REPLY[path])
    sent = json.dumps(doc).encode()
    assert run.post(path, sent)[0] == 200
    got = provider.seen[-1]["body"]
    assert got == sent if path == mt.MESSAGES else json.loads(got) == {**doc, "usage": {"include": True}}
    assert "form" not in run.idle()["refused"]      # the file of a run that met no refusal has the keys it always had


@pytest.mark.parametrize("why, path, doc", CASES)
def test_a_part_it_does_not_know_is_refused_and_nothing_is_forwarded(provider, make, why, path, doc):  # noqa: F811
    run = make(ROUTE[path], (MODEL[path],))
    status, body = run.post(path, doc)
    found = json.loads(body)["error"]
    assert status == 400 and found["type"] == "invalid_request_error" and f"carries {why} it does not know" in found["message"]
    assert provider.seen == [] and run.idle()["refused"] == {"model": 0, "budget": 0, "uncountable": 0, "form": 1}


@pytest.mark.parametrize("web, asked, status, counted", [
    (False, {}, 200, None), (False, {"tools": [{"type": "a_new_tool_20300101", "name": "x"}]}, 400, "form"), (True, {"tools": [{"type": "a_new_tool_20300101", "name": "x"}]}, 200, None),
    (False, {"fallbacks": [{"model": "x"}]}, 403, "model"), (True, {"fallbacks": [{"model": "x"}]}, 403, "model")])      # another price is said first, as before
def test_with_a_limit_in_dollars_the_rule_holds_for_a_model_no_list_has_and_a_refusal_costs_nothing(provider, make, monkeypatch, web, asked, status, counted):  # noqa: F811
    model, price = "claude-someone-9-1", {"input_usd_per_mtok": 1, "output_usd_per_mtok": 2}
    monkeypatch.setattr(kp, "Meter", lambda path, run, model, budget: kp.MoneyMeter(path, run, model, budget, usd=5.0, prices={model: price}))
    run = make(mt.ANTHROPIC, (model,), web=web)
    provider.reply = mt.fixture(REPLY[A])
    assert run.post(A, {**said(A), "model": model, **asked})[0] == status
    found = run.idle()
    assert (found["usd"] > 0) is (status == 200) and found["reserved_usd"] == 0 and len(provider.seen) == (status == 200)
    assert {k: n for k, n in found["refused"].items() if n} == ({counted: 1} if counted else {})


def raw(run, path, body, *headers):
    """The status of a request with these headers exactly, a name twice when it is given twice."""
    conn = http.client.HTTPConnection("127.0.0.1", run.server.server_address[1], timeout=20)
    conn.putrequest("POST", path)
    for name, value in (*headers, ("Content-Length", str(len(body)))):
        conn.putheader(name, value)
    conn.endheaders(body)
    try:
        return conn.getresponse().status
    finally:
        conn.close()


JSON = ("Content-Type", "application/json")
PLAIN = json.dumps(said(A)).encode()


@pytest.mark.parametrize("web", [False, True])      # the model and the cost of a run with the web are read from the same bytes
@pytest.mark.parametrize("headers, body, status", [
    ([JSON], PLAIN, 200), ([("content-type", "Application/JSON; charset=UTF-8")], PLAIN, 200), ([JSON, ("Content-Encoding", "identity"), ("Content-Encoding", "identity")], PLAIN, 200),
    ([JSON, ("Content-Encoding", "identity"), ("Content-Encoding", "deflate")], PLAIN, 415), ([JSON, ("Content-Encoding", "identity, gzip")], PLAIN, 415),
    ([("Content-Type", "application/json; charset=utf-7")], PLAIN, 415), ([("Content-Type", "multipart/form-data; boundary=x")], PLAIN, 415), ([], PLAIN, 415),
    ([JSON, ("Content-Type", "text/plain")], PLAIN, 415), ([("Content-Type", "application/json; a=b")], PLAIN, 415),
    ([JSON], json.dumps(said(A)).encode("utf-16"), 400), ([JSON], json.dumps(said(A)).encode("utf-16-le"), 400), ([JSON], json.dumps(said(A)).encode("utf-32"), 400),
    ([JSON], b"\xef\xbb\xbf" + PLAIN, 400), ([JSON], PLAIN.replace(b"hi", b"h\xff"), 400)], ids=range(15))
def test_a_body_has_one_reading_or_is_refused(provider, make, web, headers, body, status):  # noqa: F811
    run = make(mt.ANTHROPIC, (MODEL[A],), web=web)
    provider.reply = mt.fixture(REPLY[A])
    assert raw(run, A, body, *headers) == status and len(provider.seen) == (status == 200)


@pytest.mark.parametrize("path, headers, why", [
    (A + "?beta=true", [("anthropic-beta", "claude-code-20250219,effort-2025-11-24"), ("anthropic-beta", "oauth-2025-04-20")], None), (A + "?beta=true&a=b", [], "a query"), (C + "?a=b", [], "a query"),
    (A, [("anthropic-beta", "claude-code-20250219, a-new-feature-2030-01-01")], "a feature"), (A, [("anthropic-beta", "oauth-2025-04-20"), ("Anthropic-Beta", "a-new-one")], "a feature"),
    (C, [("x-anthropic-beta", "claude-code-20250219")], "a feature")])
def test_the_query_and_the_features_of_a_header_are_held_to_the_same_rule(provider, make, path, headers, why):  # noqa: F811
    bare = path.partition("?")[0]
    provider.reply = mt.fixture(REPLY[bare])
    for web in (False, True):
        run, before = make(ROUTE[bare], (MODEL[bare],), web=web), len(provider.seen)
        assert raw(run, path, json.dumps(said(bare)).encode(), JSON, *headers) == (400 if why and not web else 200)
        assert len(provider.seen) - before == (0 if why and not web else 1) and run.idle()["refused"].get("form", 0) == (1 if why and not web else 0)


def test_a_function_of_the_run_is_named_and_chosen_as_before():
    for name in ("own", "apply_patch", "own-Tool_2"):
        named = {"type": "function", "function": {"name": name}}
        assert kp.unknown_part(said(C, tools=[named], tool_choice=named), STYLE[C]) is None


def test_a_key_that_holds_nothing_asks_for_nothing():
    assert kp.unknown_part(said(A, {"type": "text", "text": "x", "a_new_key": None}, a_new_key=None), STYLE[A]) is None


def test_the_count_of_tokens_is_held_to_the_same_rule(provider, make):  # noqa: F811
    run = make(mt.ANTHROPIC, (MODEL[A],))
    for _ in range(2):
        assert run.post(mt.COUNT, {"model": MODEL[A], "messages": [], "a_new_key": 1})[0] == 400 and provider.seen == []
    assert run.idle()["refused"]["form"] == 2


def test_the_requests_of_a_run_with_the_web_are_forwarded_as_before(provider, make):  # noqa: F811
    for number, (_, path, doc) in enumerate(CASES):
        run = make(ROUTE[path], (MODEL[path],), web=True)
        provider.reply = mt.fixture(REPLY[path])
        assert run.post(path, doc)[0] == 200 and len(provider.seen) == number + 1


def test_the_refusal_is_no_exhausted_account_and_no_refused_key(make, tmp_path):  # noqa: F811
    spec = importlib.util.spec_from_file_location("execution_forms", mt.FOLDER.parents[1] / "execution.py")
    ex = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ex)
    said_by_proxy = make(mt.ANTHROPIC, (MODEL[A],)).post(A, said(A, a_new_key=1))[1].decode()
    (tmp_path / "raw.json").write_text(json.dumps({"is_error": True, "api_error_status": 400, "result": "API Error: 400 " + said_by_proxy}), encoding="utf-8")
    (tmp_path / "stderr.log").write_text(said_by_proxy, encoding="utf-8")
    for adapter in sorted((mt.FOLDER.parents[2] / "adapters").glob("*/eval.json")):
        markers = json.loads(adapter.read_text(encoding="utf-8"))
        assert ex.account_limit(str(tmp_path), markers["account_limit"]) is None and not any(m in said_by_proxy for m in markers["refusal_markers"])
    assert ex.auth_refusal(str(tmp_path)) is None


def test_the_words_of_a_refusal_name_nothing_of_the_request():
    for _, path, doc in CASES:
        assert kp.unknown_part(doc, STYLE[path]) in UNKNOWN
