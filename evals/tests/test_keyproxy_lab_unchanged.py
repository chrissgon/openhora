"""A run of the lab passes the key proxy no amount in dollars, and then nothing of the proxy may differ from what it was before it could
count them (issue 1590): what it forwards, what it answers and every state of the meter file. The recording fixtures/keyproxy-before-1590.json was made with
the key proxy of the commit before that change. (The command that starts it is held whole by test_executor_per_run.py.) Offline.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_keyproxy_lab_unchanged.py
Record again (only from a checkout whose proxy is the wanted reference): KEYPROXY_RECORD=1, the same command.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import test_keyproxy_meter as mt
from test_keyproxy_meter import make, provider, tls  # noqa: F401

RECORDING = Path(__file__).resolve().parent / "fixtures" / "keyproxy-before-1590.json"
JSON, SSE = {"Content-Type": "application/json"}, {"Content-Type": "text/event-stream"}
SONNET, DEEPSEEK = ("claude-sonnet-5-5", "claude-haiku-4-5"), ("deepseek/deepseek-v4.1-flash",)


def steps():
    """(name, route, models, options, [(path, body, the provider's answer, its headers)])."""
    ask = {"model": SONNET[0], "max_tokens": 128000, "messages": [{"role": "user", "content": "hi"}], "stream": True}
    chat = {"model": DEEPSEEK[0], "max_tokens": 32000, "messages": [{"role": "user", "content": "hi"}]}
    stream, whole = mt.fixture("anthropic_stream.sse"), mt.fixture("anthropic_message.json")
    return [
        ("anthropic", mt.ANTHROPIC, SONNET, {"budget": 5000000}, [
            (mt.MESSAGES, ask, stream, SSE), (mt.MESSAGES, {**ask, "model": SONNET[1]}, whole, JSON), (mt.COUNT, {"model": SONNET[0]}, b"{}", JSON),
            (mt.MESSAGES, {**ask, "model": "claude-opus-5-5"}, whole, JSON), (mt.MESSAGES, {"messages": []}, whole, JSON)]),
        ("openrouter", mt.OPENROUTER, DEEPSEEK, {"budget": 5000000, "pin": "deepinfra"}, [
            (mt.CHAT, chat, mt.fixture("openrouter_completion.json"), JSON), (mt.CHAT, {**chat, "stream": True}, mt.fixture("openrouter_stream.sse"), SSE),
            (mt.CHAT, {**chat, "models": ["x"]}, b"{}", JSON)]),
        ("over the budget", mt.ANTHROPIC, SONNET, {"budget": 5000}, [(mt.MESSAGES, ask, whole, JSON)] * 3),
        ("an answer that cannot be read", mt.ANTHROPIC, SONNET, {"budget": 5000}, [(mt.MESSAGES, ask, b"{}", JSON), (mt.MESSAGES, ask, whole, JSON)]),
        ("no budget", mt.ANTHROPIC, SONNET, {}, [(mt.MESSAGES, ask, whole, JSON)]),
    ]


def record(provider, make, monkeypatch):
    found = {}
    for name, route, models, options, asked in steps():
        run, states, answers = make(route, models, **options), [], []
        real = run.meter.write
        monkeypatch.setattr(run.meter, "write", lambda real=real, run=run, states=states: (real(), states.append(run.meter_path.read_text()))[0])
        first = len(provider.seen)
        for path, body, reply, headers in asked:
            provider.reply, provider.headers = reply, headers
            status, data = run.post(path, body, {"x-api-key": "made-up", "X-Session-Id": "s", "Accept-Encoding": "br, gzip"})
            for _ in range(1000):  # the end of a request is written, and then recorded, after its answer was read: wait for the record
                if json.loads(states[-1])["in_flight"] == 0 and states[-1] == run.meter_path.read_text():
                    break
                time.sleep(0.01)
            answers.append([status, data.decode()])
        forwarded = [{"path": s["path"], "body": s["body"].decode(), "headers": {k: v for k, v in s["headers"].items() if k != "Host"}}
                     for s in provider.seen[first:]]
        found[name] = {"answers": answers, "forwarded": forwarded, "meter": states}
    return found


def test_without_an_amount_in_dollars_nothing_of_the_key_proxy_differs(provider, make, monkeypatch):  # noqa: F811
    found = record(provider, make, monkeypatch)
    if os.environ.get("KEYPROXY_RECORD"):
        RECORDING.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    before = json.loads(RECORDING.read_text(encoding="utf-8"))
    assert set(found) == set(before)
    for name in before:
        assert found[name] == before[name], name
