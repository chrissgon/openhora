"""Tests of the dollars the key proxy counts for a run of the task runtime (issue 1590): each answer at the price of the model its request
named and of the size of its prompt, the stop at the amount, and what a request does that finds no room. The stand-in provider and the
fixtures are those of test_keyproxy_meter.py; the prices are the committed ones. Offline: no docker, no model, no real key.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_keyproxy_money.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import test_keyproxy_meter as mt
from test_keyproxy_meter import make, provider, tls  # noqa: F401

kp = mt.kp
TABLE = json.loads((Path(__file__).resolve().parents[2] / "runtime" / "prices.json").read_text(encoding="utf-8"))["models"]
SONNET, HAIKU, OLD = "claude-sonnet-5-5", "claude-haiku-5-5", "claude-haiku-4-5"


def entry(model):
    return {k: v for k, v in TABLE[model if "/" in model else "anthropic/" + model].items() if k.endswith("_usd_per_mtok") or k == "long_over_prompt_tokens"}


PRICES = {m: entry(m) for m in (SONNET, HAIKU, OLD)}


def usage(**kinds):
    return {**{k: 0 for k in kp.KINDS}, **kinds}


def meter(usd=5.0, budget=100_000_000, prices=PRICES):
    return kp.MoneyMeter(budget=budget, usd=usd, prices=prices)


def spent(model, **kinds):
    m = meter()
    m.add(usage(**kinds), m.admit(1, "/v1/messages", model))
    return m.snapshot()["usd"]


def test_an_answer_costs_what_its_model_and_the_size_of_its_prompt_say():
    assert spent(HAIKU, cache_read=100_000) == 0.001  # at the threshold: the base price, 0.01 a million
    assert spent(HAIKU, cache_read=100_001) == pytest.approx(0.005, abs=1e-6)  # past it: 0.05
    assert spent(HAIKU, input=60_000, cache_read=60_000, output=1000) == pytest.approx(0.06 * 0.5 + 0.06 * 0.05 + 0.0025)
    assert spent(OLD, cache_read=1_000_000) == 0.1  # the older model costs ten times the base price of the new one
    assert spent(SONNET, cache_write=1_000_000) == 4.0  # the 1-hour price, the dearest of the two
    assert spent(SONNET, input=1_000_000, output=100_000, cache_read=1_000_000) == 3.1


def test_a_kind_with_no_price_costs_the_dearest_prompt_token():
    m = meter(prices={"m": entry("openrouter/deepseek/deepseek-v4.1-flash")})
    m.add(usage(cache_write=1_000_000), m.admit(1, None, "m"))
    assert m.snapshot()["usd"] == 0.14


@pytest.fixture
def paid(make, monkeypatch):  # noqa: F811
    """A run's key proxy with an amount in dollars, in front of the stand-in provider."""
    def paid(usd, models=(SONNET,), budget=100_000_000, web=False):
        monkeypatch.setattr(mt.kp, "Meter", lambda path, run, model, budget: kp.MoneyMeter(path, run, model, budget, usd=usd, prices=PRICES))
        return make(mt.ANTHROPIC, models, budget=budget, web=web)
    return paid


def test_the_request_after_the_amount_is_refused_and_never_forwarded(provider, paid):  # noqa: F811
    run = paid(0.015)
    provider.reply = mt.fixture("anthropic_message.json")  # 0.01054 dollars: 2095 in, 503 out, 1200 read, 300 written
    assert [run.post(mt.MESSAGES, {"model": SONNET, "max_tokens": 1})[0] for _ in range(3)] == [200, 200, 429]
    found = run.idle()
    assert len(provider.seen) == 2 and found["usd"] == pytest.approx(2 * 0.01054) and found["limit_usd_reached"] is True
    assert found["refused"]["budget"] == 1 and found["budget_reached"] is False  # the tokens are far from their own stop
    assert b"dollars is reached (0.0211 counted)" in run.post(mt.MESSAGES, {"model": SONNET})[1]


def test_the_second_stop_in_tokens_still_holds(provider, paid):  # noqa: F811
    run = paid(1000, budget=5000)
    provider.reply = mt.fixture("anthropic_message.json")
    assert [run.post(mt.MESSAGES, {"model": SONNET})[0] for _ in range(3)] == [200, 200, 429]
    assert run.idle()["budget_reached"] is True and run.file()["limit_usd_reached"] is False


def test_a_request_with_no_room_waits_for_the_ones_under_way_and_is_not_refused(provider, paid):  # noqa: F811
    """The runner asks for 128,000 tokens a request: 1.28 dollars each on this model. Three fit in 5 dollars, the fourth waits."""
    run = paid(5.0)
    provider.reply, provider.gate = mt.fixture("anthropic_message.json"), threading.Event()
    with ThreadPoolExecutor(4) as pool:
        asked = [pool.submit(run.post, mt.MESSAGES, {"model": SONNET, "max_tokens": 128000}) for _ in range(4)]
        for _ in range(100):
            if len(provider.seen) == 3:
                break
            time.sleep(0.02)
        time.sleep(0.3)
        assert len(provider.seen) == 3 and run.file()["in_flight"] == 3 and 3.84 < run.file()["reserved_usd"] < 3.9
        provider.gate.set()
        assert [a.result()[0] for a in asked] == [200] * 4
    found = run.idle()
    assert found["refused"] == {"model": 0, "budget": 0, "uncountable": 0} and found["reserved_usd"] == 0 and found["responses"] == 4


def test_requests_at_once_cannot_all_take_the_last_room(provider, paid):  # noqa: F811
    run = paid(0.015)
    provider.reply = mt.fixture("anthropic_message.json")
    with ThreadPoolExecutor(8) as pool:
        got = sorted(a.result()[0] for a in [pool.submit(run.post, mt.MESSAGES, {"model": SONNET, "max_tokens": 128000}) for _ in range(8)])
    assert got == [200, 200] + [429] * 6 and len(provider.seen) == 2


def test_a_wait_that_ends_with_no_room_is_not_the_stop_of_the_run(monkeypatch):
    monkeypatch.setattr(kp, "ROOM_WAIT_SECONDS", 0)
    m = meter()
    assert all(m.admit(128000, "x", SONNET) for _ in range(3)) and m.admit(128000, "x", SONNET) == 0
    found = m.snapshot()
    assert found["refused"]["no_room"] == 1 and found["refused"]["budget"] == 0 and not found["limit_usd_reached"] and m.no_room() and "try again" in m.why_stopped()


def test_a_run_that_went_away_while_it_waited_asks_the_provider_for_nothing():
    m = meter()
    for _ in range(3):
        m.admit(128000, "x", SONNET)
    assert m.admit(128000, "x", SONNET, lambda: True) == 0 and m.snapshot()["in_flight"] == 3


@pytest.mark.parametrize("arguments, said", [
    (["--budget-usd=5"], "go together"), (["--prices={}"], "go together"), (["--budget-usd=0", "--prices={}"], "positive amount"),
    (["--budget-usd=nan", "--prices={}"], "positive amount"), (["--budget-usd=5", "--prices=["], "positive amount"),
    (["--budget-usd=5", "--prices={}"], "the price of m"), (["--budget-usd=5", '--prices={"m": {"input_usd_per_mtok": 1}}'], "the price of m"),
    (["--budget-usd=5", '--prices={"m": {"input_usd_per_mtok": 0, "output_usd_per_mtok": 0}}'], "the price of m")])
def test_an_amount_that_could_not_be_kept_does_not_start(arguments, said):
    done = subprocess.run([sys.executable, "-B", str(mt.FOLDER / "keyproxy.py"), f"--route={mt.ANTHROPIC}", "--upstream-model=m", *arguments],
                          capture_output=True, text=True, timeout=30, env={"CLAUDE_CODE_OAUTH_TOKEN": "fake"})
    assert done.returncode == 2 and said in done.stderr


# --- what a request can cost at most (the review of 2026-12-28) ----------------------------------------------------------


def most(size=1000, **doc):
    return kp.most_tokens({"messages": [], **doc}, size)[:2]


def picture(**source):
    return {"role": "user", "content": [{"type": "tool_result", "content": [{"type": "image", "source": source}]}]}


def test_the_prompt_is_reserved_a_token_for_each_byte_and_the_answer_by_the_larger_name():
    assert most(max_tokens=1, max_completion_tokens=9) == (3000, 9) and most(max_tokens=9, max_completion_tokens=1) == (3000, 9)
    assert most() == (3000, 128_000) and most(max_tokens=True) == (3000, 128_000)
    assert most(max_tokens=10, n=4) == (3000, 40)
    assert most(messages=[picture(type="base64", data="x")], max_tokens=1) == (9000, 1)
    assert most(messages=[{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:x"}}]}], max_tokens=1) == (9000, 1)


@pytest.mark.parametrize("doc", [
    {"tools": [{"type": "web_search_20260209", "name": "web_search"}]}, {"plugins": [{"id": "web"}]}, {"mcp_servers": [{}]}, {"container": "c"},
    {"messages": [picture(type="url", url="https://a.example")]}, {"messages": [picture(type="file", file_id="f")]},
    {"messages": [{"role": "user", "content": [{"type": "document", "source": {"type": "base64", "data": "x"}}]}]},
    {"messages": [{"role": "user", "content": [{"type": "document", "source": {"type": "url", "url": "https://a.example"}}]}]},
    {"messages": [{"role": "user", "content": [{"type": "file", "file": {"file_data": "https://a.example/a.pdf"}}]}]},
    {"messages": [{"role": "user", "content": [{"type": "tool_result", "content": [{"type": "tool_reference", "tool_name": "not in the tools"}]}]}]},
    {"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://a.example"}}]}]},
    {"messages": [{"role": "user", "content": [{"type": "a block of tomorrow"}]}]}, {"messages": ["not a message"]}])
def test_a_prompt_whose_bytes_do_not_say_its_size_reserves_the_whole_window(doc):
    assert most(max_tokens=1, **doc) == (1_000_000, 1)


def test_what_the_runners_send_is_told_by_its_bytes():
    assert most(tools=[{"name": "Bash", "input_schema": {}}, {"type": "function", "function": {}}, {"type": "custom", "name": "x"}], max_tokens=1, messages=[
        {"role": "user", "content": "hi"}, {"role": "assistant", "content": [{"type": "thinking", "thinking": "t"}, {"type": "tool_use", "input": {"url": "https://a.example", "type": "url"}}]},
        {"role": "user", "content": [{"type": "tool_result", "content": "text"}]}], system=[{"type": "text", "text": "s"}]) == (3000, 1)


def test_a_flood_of_large_prompts_passes_the_limit_by_one_request_at_most(provider, paid):  # noqa: F811
    """The review sent 60 requests at once, each with 200,000 tokens to write to the cache and an answer of one: 24 dollars on a limit of 5."""
    answer = json.loads(mt.fixture("anthropic_message.json"))
    answer["usage"] = {"input_tokens": 0, "output_tokens": 1, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 200_000}
    run = paid(5.0)
    provider.reply = json.dumps(answer).encode()
    body = json.dumps({"model": SONNET, "max_tokens": 1, "messages": [{"role": "user", "content": "x" * 200_000}]}).encode()
    with ThreadPoolExecutor(30) as pool:
        got = [a.result()[0] for a in [pool.submit(run.post, mt.MESSAGES, body) for _ in range(30)]]
    found = run.idle()
    assert 5.0 <= found["usd"] <= 5.81 and sorted(set(got)) == [200, 429] and found["refused"]["budget"] == got.count(429)


def test_a_wait_that_ends_is_answered_with_a_503_that_reads_as_no_exhausted_account(provider, paid, monkeypatch):  # noqa: F811
    monkeypatch.setattr(kp, "ROOM_WAIT_SECONDS", 0)
    run = paid(1.0)
    provider.reply, provider.gate = mt.fixture("anthropic_message.json"), threading.Event()
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(run.post, mt.MESSAGES, {"model": SONNET, "max_tokens": 90_000})
        for _ in range(200):
            if provider.seen:
                break
            time.sleep(0.01)
        status, data = run.post(mt.MESSAGES, {"model": SONNET, "max_tokens": 90_000})
        held, provider.gate = provider.gate, None
        assert run.post(mt.COUNT, {"model": SONNET})[0] == 200  # it costs nothing: it reserves nothing and does not wait
        held.set()
        assert first.result()[0] == 200
    assert status == 503 and json.loads(data)["error"]["type"] == "api_error" and b"no room for this request yet" in data
    markers = [m for a in ("claude-code", "agents-dir") for m in json.loads((mt.FOLDER.parents[2] / "adapters" / a / "eval.json").read_text())["account_limit"]]
    assert not [m for m in markers if m.encode() in data]


def test_a_web_search_and_the_cost_the_provider_states_are_counted(provider, make, paid, monkeypatch):  # noqa: F811
    answer = json.loads(mt.fixture("anthropic_message.json"))
    answer["usage"]["server_tool_use"] = {"web_search_requests": 3}
    run = paid(5.0)
    provider.reply = json.dumps(answer).encode()
    run.post(mt.MESSAGES, {"model": SONNET, "max_tokens": 1})
    assert run.idle()["usd"] == pytest.approx(0.01054 + 0.03)
    m = meter()
    for said, usd in ((0.5, 0.5), (0.0, 0.502)):  # the larger of the two
        m.add(usage(output=200), m.admit(1, "x", SONNET), {"said_usd": said})
        assert m.snapshot()["usd"] == pytest.approx(usd)


def test_a_streamed_answer_tells_its_searches_too():
    reader = kp.UsageReader("anthropic-messages", "text/event-stream", None)
    for event in ({"type": "message_start", "message": {"usage": {"input_tokens": 1, "output_tokens": 1}}},
                  {"type": "message_delta", "usage": {"output_tokens": 2, "server_tool_use": {"web_search_requests": 2}}}):
        reader.feed(b"data: " + json.dumps(event).encode() + b"\n\n")
    assert reader.finish()[0]["output"] == 2 and reader.extra == {"searches": 2}


@pytest.mark.parametrize("asked, status", [
    ({"speed": "fast"}, 403), ({"inference_geo": "us"}, 403), ({"speed": "standard", "inference_geo": "global"}, 200),
    # the provider summarises: the tokens are in usage.iterations, and zero in the count (platform.claude.com, read 2026-12-28)
    ({"compaction": {"type": "summarize"}}, 403), ({"context_management": {"edits": [{"type": "compact_20260112"}]}}, 403),
    ({"context_management": {"edits": [{"type": "an edit of tomorrow"}]}}, 403), ({"context_management": {"edits": [{"type": []}]}}, 403),
    ({"fallbacks": [{"model": "claude-opus-5-5"}]}, 403), ({"tools": [{"type": "advisor_20260301", "name": "advisor", "model": "claude-opus-5-5"}]}, 403),
    # what the pinned runner sends
    ({"context_management": {"edits": [{"type": "clear_thinking_20251015", "keep": "all"}]}, "thinking": {"type": "adaptive"}, "output_config": {"effort": "medium"}}, 200),
    ({"context_management": {"edits": [{"type": "clear_tool_uses_20250919"}]}, "fallbacks": None, "compaction": None}, 200)])
def test_a_request_whose_cost_its_count_would_not_show_is_refused(provider, paid, asked, status):  # noqa: F811
    run = paid(5.0, web=True)      # what a run without the web may send is test_keyproxy_forms.py's
    provider.reply = mt.fixture("anthropic_message.json")
    assert run.post(mt.MESSAGES, {"model": SONNET, "max_tokens": 1, **asked})[0] == status


def test_a_large_request_is_not_passed_by_the_small_ones_that_come_after_it(provider, paid):  # noqa: F811
    """The second review: two helpers in a loop served 62 requests while one web search, which reserves the whole window, got none."""
    run, stop = paid(4.0, web=True), threading.Event()  # the large one can cost 4.01: it goes in alone
    provider.reply = mt.fixture("anthropic_message.json")
    real = provider.RequestHandlerClass.do_POST

    def slow(handler):
        time.sleep(0.1)
        real(handler)
    provider.RequestHandlerClass = type("Slow", (provider.RequestHandlerClass,), {"do_POST": slow})
    small, large = {"model": SONNET, "max_tokens": 1000}, {"model": SONNET, "max_tokens": 1000, "tools": [{"type": "web_search_20260209", "name": "web_search"}]}

    def helper(wait):
        time.sleep(wait)
        while not stop.is_set():
            assert run.post(mt.MESSAGES, small)[0] == 200
    with ThreadPoolExecutor(4) as pool:
        helpers = [pool.submit(helper, 0), pool.submit(helper, 0.05)]
        try:
            time.sleep(0.3)
            asked = pool.submit(run.post, mt.MESSAGES, large)
            for _ in range(500):  # until it stands in the line
                if run.meter.line:
                    break
                time.sleep(0.002)
            before = len(provider.seen)
            assert asked.result(timeout=10)[0] == 200
            passed = [json.loads(s["body"]) for s in provider.seen[before:]]
        finally:
            stop.set()
        assert all(h.result() is None for h in helpers)
    first = next(i for i, body in enumerate(passed) if "tools" in body)
    assert first <= 2  # only what was already let in
    assert run.meter.line == [] and run.idle()["reserved_usd"] == 0


def test_the_ones_behind_go_on_when_the_first_in_the_line_leaves():
    m = meter()
    first = m.admit(128000, "x", SONNET)
    left = threading.Event()
    with ThreadPoolExecutor(2) as pool:
        large = pool.submit(m.admit, 128000, "x", SONNET, left.is_set, (1_000_000, 128_000, ()))
        while not m.line and not large.done():
            time.sleep(0.002)
        small = pool.submit(m.admit, 1000, "x", SONNET)
        time.sleep(0.1)
        assert not small.done() and len(m.line) == 2  # it would fit, and waits its turn
        left.set()
        assert large.result(timeout=5) == 0 and small.result(timeout=5) > first
    assert m.line == [] and m.snapshot()["refused"]["no_room"] == 1


# --- what the pinned tools send in a long session (run offline on 2026-12-28 against a stand-in provider) ------------------

LOADED = {"name": "NotebookEdit", "description": "d" * 500, "input_schema": {}, "defer_loading": True}
PDF = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": "JVBERi0x"}}


def told(content, documents=(), **doc):
    """The prompt reserved for a request of 1,000 bytes that holds this content."""
    return kp.most_tokens({"model": SONNET, "messages": [{"role": "user", "content": content}], **doc}, 1000, dict(documents))[0]


@pytest.mark.parametrize("content", [
    "text", [{"type": "text", "text": "t"}], [{"type": "thinking", "thinking": "t", "signature": "s"}], [{"type": "tool_use", "id": "t", "name": "Bash", "input": {}}],
    [{"type": "tool_result", "content": "t", "is_error": True}], [{"type": "tool_result", "content": [{"type": "text", "text": "t"}]}]])
def test_the_plain_blocks_of_a_session_are_told_by_their_bytes(content):
    assert told(content) == 3000
    assert kp.most_tokens({"messages": [{"role": "system", "content": "s"}, {"role": "tool", "content": "t"}, {"role": "assistant", "content": None}]}, 1000)[0] == 3000


def test_a_tool_loaded_by_a_search_adds_its_definition_for_each_reference_and_not_the_window():
    """claude keeps the reference in the conversation: every later request of the run carries it, and the definition in its tools."""
    size = len(json.dumps(LOADED).encode())
    found = {"type": "tool_result", "content": [{"type": "tool_reference", "tool_name": "NotebookEdit"}]}
    assert told([found], tools=[LOADED]) == 3000 + size and told([found, found], tools=[LOADED]) == 3000 + 2 * size
    assert told([found]) == 1_000_000  # a tool whose definition is not in the request


@pytest.mark.parametrize("block", [PDF, {"type": "tool_result", "content": [PDF]}, {"type": "file", "file": {"filename": "", "file_data": "data:application/pdf;base64,JVBERi0x"}}])
def test_a_document_reserves_the_window_once_and_then_what_it_was_counted_for(block):
    """A PDF stays in the conversation. Its pages count for more than its bytes, so the first request with it reserves the window; its answer
    says the size of a prompt that held it."""
    doc = {"model": SONNET, "max_tokens": 10, "messages": [{"role": "user", "content": [block]}]}
    m = meter()
    first = kp.most_tokens(doc, 1000, m.sized)
    assert first[0] == 1_000_000 and len(first[2]) == 1
    m.add(usage(input=20_000), m.admit(1, "x", SONNET, None, first))
    assert kp.most_tokens(doc, 1000, m.sized)[0] == 23_000
    m.add(usage(input=70_000), m.admit(1, "x", SONNET, None, kp.most_tokens(doc, 51_000, m.sized)))
    assert kp.most_tokens(doc, 51_000, m.sized)[0] == 73_000  # the smallest prompt that held it, never the last
    assert kp.most_tokens({**doc, "model": HAIKU}, 1000, m.sized)[0] == 1_000_000  # another model counts in another way


def test_a_document_is_not_known_before_an_answer_was_counted(provider, paid):  # noqa: F811
    run = paid(50.0)
    provider.reply = mt.fixture("anthropic_message.json")
    doc = {"model": SONNET, "max_tokens": 10, "messages": [{"role": "user", "content": [PDF]}]}
    seen, real = [], run.meter.admit
    run.meter.admit = lambda *a: (seen.append(a[4][0]), real(*a))[1]
    assert [run.post(mt.MESSAGES, doc)[0] for _ in range(2)] == [200, 200]
    assert seen[0] == 1_000_000 and seen[1] < 10_000


def test_a_prompt_is_never_more_than_the_window():
    assert most(size=3_000_000, max_tokens=1) == (1_000_000, 1)


# --- the third look ----------------------------------------------------------------------------------------------------


def test_a_document_counts_each_time_it_appears(provider, paid):  # noqa: F811
    """One PDF learned at 100,000 tokens, then 9 copies of it in each of 20 requests at once: 16.40 dollars on a limit of 5."""
    known = {(SONNET, kp.hashlib.sha256(b"JVBERi0x").hexdigest()): 100_000}
    assert told([PDF] * 9, known) == 903_000 and told([PDF, {"type": "tool_result", "content": [PDF]}], known) == 203_000
    answer = json.loads(mt.fixture("anthropic_message.json"))
    run = paid(5.0)

    def ask(copies, tokens):
        answer["usage"] = {"input_tokens": 0, "output_tokens": 1, "cache_read_input_tokens": 0, "cache_creation_input_tokens": tokens}
        provider.reply = json.dumps(answer).encode()
        return lambda: run.post(mt.MESSAGES, {"model": SONNET, "max_tokens": 1, "messages": [{"role": "user", "content": [PDF] * copies}]})[0]
    assert ask(1, 100_000)() == 200
    many = ask(9, 900_000)
    with ThreadPoolExecutor(20) as pool:
        got = [a.result() for a in [pool.submit(many) for _ in range(20)]]
    assert got.count(200) == 2 and got.count(429) == 18 and run.idle()["usd"] < 5.0 + 3.7  # one request over, and no more


@pytest.mark.parametrize("edits, learned", [
    ({"edits": [{"type": "clear_thinking_20251015", "keep": "all"}]}, True), ({"edits": []}, True), ({}, True), (None, True),
    ({"edits": [{"type": "clear_thinking_20251015"}, {"type": "clear_tool_uses_20250919"}]}, False), ({"edits": [{"type": "an edit of tomorrow"}]}, False),
    ({"edits": "x"}, False), ("x", False), ({"edits": [{"type": []}]}, False), ({"edits": ["x"]}, False)])
def test_the_size_of_a_document_is_not_learned_from_a_prompt_that_may_no_longer_hold_it(edits, learned):
    doc = {"model": SONNET, "max_tokens": 1, "messages": [{"role": "user", "content": [PDF]}], **({} if edits is None else {"context_management": edits})}
    m = meter()
    m.add(usage(input=500), m.admit(1, "x", SONNET, None, kp.most_tokens(doc, 1000, m.sized)))
    assert bool(m.sized) is learned
    known = {(SONNET, kp.hashlib.sha256(b"JVBERi0x").hexdigest()): 100_000}
    assert kp.most_tokens(doc, 1000, known)[0] == 103_000  # what is known already still holds: an edit only takes away


@pytest.mark.parametrize("block", [{"type": []}, {"type": {}}, {"type": 1}, {"type": None}, {}, {"type": "tool_result", "content": [{"type": "tool_reference", "tool_name": []}]},
                                   {"type": "tool_reference"}, {"type": "image", "source": {"type": "base64", "data": []}}, {"type": "document", "source": {"type": "base64", "data": []}}, 7])
def test_a_block_of_another_shape_reserves_the_window_and_raises_nothing(block):
    assert told([block], tools=[{"name": [], "type": []}, 7]) == 1_000_000 and told([block]) == 1_000_000
