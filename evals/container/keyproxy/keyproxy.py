#!/usr/bin/env python3
"""The key proxy of the eval network: one proxy runs per run, serves the one model of that run and holds the one key its provider route names, so that a run never does.

evals/executor.py starts one in a container of its own for each run that is passed a held key, named after the
run's container, on an internal network of its own where only the run and its key proxy sit (a run on the web
gets a network that is not internal, also its own), with its key in its environment and the folder where it
writes its meter mounted. The route file (route-<provider>.json) describes the provider; the model, its pin and
the model names it may send come from the gate file's entry of the run's model, as arguments. A run container
gets a placeholder in the key's variable and, in the variable its route names ("base_url_env"), the base URL of
its proxy. The run's runner sends its calls there over plain HTTP, and the proxy forwards each to the one
provider host the route names, over HTTPS, with an Authorization header made from the key it alone holds. It:
  - forwards only a request whose target is a path under the route's prefix (/api/v1/ for OpenRouter, /v1/ for
    Anthropic), in origin form, and whose path (the query is not part of it) is one of the route's "paths", the
    model endpoints the runner uses; an absolute URL, another path, a path with a "." or ".." segment and CONNECT
    are refused, and nothing of them is forwarded;
  - serves one model: it reads the JSON body of every POST to a model endpoint and refuses (403, with the reason)
    a request whose "model" is not one of the names given with --upstream-model, or that has none, or that carries a
    key the route lists in "refuse_body_keys" (OpenRouter: "models" and "route", which pick other models); a body
    that is not a JSON object in UTF-8, or that repeats a key (two readers could take different ones), is refused (400),
    so is one with another Content-Type or a Content-Encoding (415), and so is any other method on a model endpoint (405);
  - never routes by the Host header: the upstream is fixed when the proxy starts;
  - removes every header that can carry a credential a run sends or makes up (Authorization,
    Proxy-Authorization, x-api-key, api-key, x-goog-api-key, anthropic-auth-token, cookie, and any header
    whose name has auth, api-key (or api_key), token, secret, cookie, credential or password in it), forwards
    every other header unchanged (a session id or an idempotency key is not a credential), and adds one Authorization of its own;
  - when started with --pin, sets "provider": {"only": [that name], "allow_fallbacks": false} in the body of every POST to a path that ends in /chat/completions;
  - sets Accept-Encoding, when a run sends one, to what the run offered among the encodings it can decode (gzip,
    deflate, identity; identity when none is left), so that the usage of every response can be read: the one header
    besides the credential ones that it changes;
  - on the OpenRouter route sets "usage": {"include": true} in the body of every chat completion, so that the final
    chunk of every answer reports its tokens, whatever the run asked for;
  - counts the tokens of every response of its run by the four kinds the runtime prices (input, output,
    cache_read, cache_write) from the "usage" the provider reports (the Anthropic Messages response, streamed or
    not; the OpenRouter chat completion, streamed or not: a streamed one reports its usage in its last chunk),
    and writes the count to the file --meter names, after each response, in a folder that only this container
    mounts: a run never sees it. A response it cannot read is counted as unknown and named there, never guessed.
    Counting never logs or keeps content: only the usage object is read out of a response as it passes;
  - answers a request to a model endpoint with 429 and a body that names the budget when the tokens counted plus the
    ones reserved by the requests under way reach --budget-tokens: each request under way reserves its body's
    max_tokens (the route's "default_reserve_tokens" when it has none) until its answer is counted. Input tokens are
    not reserved, so the count can pass the budget by the input of the requests that were under way, and a request
    already under way is never cut off;
  - when started with --budget-usd and --prices (the task runtime; a test of the lab passes neither), counts dollars too:
    each answer at the price of the model its request named and of the size of its prompt, and the web searches the provider
    made for it, in the meter file as "usd"; where the provider says what an answer cost, the larger of the two. It answers
    429 once the dollars counted reach the amount. The most a request can cost is reserved while it is under way: its prompt,
    a token for each byte of its body, and the longest answer it asks for. A request that finds no room only because of the
    ones under way waits for them, behind those that came before it (ROOM_WAIT_SECONDS at most, then 503, which is no limit of an account); one that is alone is
    let through while the amount is not reached. So the count can pass the amount by one request, whatever a run sends at once.
    A request that would cost something its answer's count does not show (priced_apart()) is refused;
  - for a run without the web (every run it is not started with --web for), forwards only a request whose parts it knows (FORMS): every
    key and every kind of its body, at every depth, contents sent in the body included, its query and its anthropic-beta header. Anything
    else is refused (400, counted as "form"), so that what the run may reach is what its network says;
  - fails closed: once a metered answer could not be read, so that the run's tokens can no longer be counted, it
    answers every later request to a model endpoint with 429 saying so;
  - writes the meter when a request is admitted and when it ends, with the requests under way ("in_flight"), and on
    SIGTERM records each answer still being read as unknown before it exits, so that a run that ends in the middle of a
    request is never counted short in silence;
  - when the run hangs up in the middle of an answer, keeps reading the provider's answer to its end (at most the
    route's timeout and DRAIN_LIMIT bytes) and counts it: a run cannot leave an answer uncounted by leaving;
  - passes the response through as it arrives, so a streamed answer streams, with the route's timeout
    ("timeout_seconds", the egress proxy's own) on the run's side and on the provider's;
  - logs one line per request (method, path without its query, status, bytes, milliseconds): never a
    header, never a body and never the text of an upstream error.
Egress: when HTTPS_PROXY is set (the executor sets the eval network's egress proxy), the connection to the
provider is a CONNECT tunnel through it, so the egress proxy's allow list still applies.

Usage:
  keyproxy.py --route <route-provider.json> --upstream-model <name> [--upstream-model <name> ...]
              [--model <id>] [--pin <provider>] [--run <id>] [--meter <file>] [--budget-tokens <n>]
              [--budget-usd <amount> --prices <JSON: {upstream model: price entry}>] [--web]
              [--listen <address>] [--port <n>] [--upstream <https URL>] [--cafile <pem>]
The key is read from the environment variable the route names ("secret"); without it the proxy does not
start (exit 2). --upstream and --cafile put a test's stand-in in the provider's place; the executor passes
them only when its caller does, and a real run never does.
"""
import argparse
import hashlib
import http.client
import http.server
import json
import os
import re
import select
import signal
import socket
import ssl
import sys
import threading
import time
import urllib.parse
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
# Hop-by-hop headers (RFC 9110, section 7.6.1), and the old proxy ones: they describe one connection.
HOP = frozenset(("connection", "keep-alive", "proxy-connection", "proxy-authenticate", "proxy-authorization", "te",
                 "trailer", "trailers", "transfer-encoding", "upgrade"))
NOT_FORWARDED = HOP | {"authorization", "host", "content-length", "expect"}
# A header that can carry a credential is never forwarded: the run holds a placeholder and the proxy adds the
# only credential a call carries. A name in the explicit set, or a name with one of these words anywhere in it,
# is dropped; every other header is forwarded unchanged, so that the call reaching the provider is the one the
# runner made, apart from its credentials. A block list and a pattern, not an allow list, by decision
# (docs/decisions.md, 2026-10-15): an allow list would change the request a runner sends whenever a runner adds a
# harmless header. The pattern leaves out "key" and "session" alone: the measured runners send a session id
# (X-Claude-Code-Session-Id, X-Session-Id, x-session-affinity, x-parent-session-id) and an idempotency key on
# every call, and none of them is a credential.
CREDENTIAL_HEADERS = frozenset(("x-api-key", "api-key", "x-goog-api-key", "anthropic-auth-token", "cookie",
                                "proxy-authorization", "authorization"))
CREDENTIAL_NAME = re.compile(r"auth|api[-_]?key|token|secret|cookie|credential|password")
NOT_RETURNED = HOP | {"content-length"}
BLOCK = 65536
USAGE_STYLES = ("anthropic-messages", "openrouter-chat")  # how a route's responses report their usage
KINDS = ("input", "output", "cache_read", "cache_write")  # the four kinds runtime/costs.py prices
BODY_LIMIT = 32 * 1024 * 1024  # the most of one non-streamed response the meter will read to find its usage
EVENT_LIMIT = 8 * 1024 * 1024  # the most of one streamed event it will hold
ACCEPTED = ("gzip", "deflate", "identity")  # the encodings UsageReader decodes: all the upstream is asked for
CHUNK = 65536  # the most of a compressed answer expanded at once
DECODED_LIMIT = 1 << 30  # the most one answer may expand to before it is given up on as unreadable
DRAIN_LIMIT = 64 * 1024 * 1024  # the most of an answer read on after the run hung up
ROOM_WAIT_SECONDS = 240  # the longest a request waits for the dollars reserved by the ones under way (the runners wait 600)
LONGEST_ANSWER = 128_000  # the answer reserved for a request that names no longest one
WHOLE_WINDOW = 1_000_000  # the prompt reserved for a request whose bytes do not say its size: the largest window of the models
PROMPT_EXTRA = 2000  # what a provider adds to a prompt by itself (the text that explains the tools: at most 804 tokens and 974 for one tool)
PICTURE_TOKENS = 6000  # the prompt reserved for one picture sent in the body, above the most a model counts for one
PLAIN_BLOCKS = frozenset(("text", "thinking", "redacted_thinking", "tool_use", "server_tool_use", "web_search_tool_result"))  # their bytes say their size
KEEPS_DOCUMENTS = "clear_thinking_20251015"  # the one edit of a conversation that leaves its documents in; the runner of the Claude models asks for it
WEB_SEARCH_USD = 0.01  # one search of the provider's web search tool (platform.claude.com, pricing, read 2026-12-28)
PRICED_APART = {"speed": ("standard",), "inference_geo": ("global",)}  # body keys whose other values change the price
UNKNOWN_LISTED = 20  # the unreadable responses the meter file names one by one (the count is always whole)


class RouteError(ValueError):
    pass


class BodyError(Exception):
    def __init__(self, status, why):
        super().__init__(why)
        self.status = status


def credential_header(name):
    """True when a request header can carry a credential, by its name (the rule is above CREDENTIAL_HEADERS)."""
    name = name.lower()
    return name in CREDENTIAL_HEADERS or CREDENTIAL_NAME.search(name) is not None


def load_route(path, upstream=None):
    """The route of a provider's route file (route-<provider>.json); upstream replaces its provider (a test's
    stand-in). A route describes a provider and never a model or a pin: those come from the gate file's entry of
    the model and reach the proxy as arguments. Raises RouteError."""
    with open(path, encoding="utf-8") as f:
        route = json.load(f)
    if upstream:
        route = {**route, "upstream": upstream}
    if "provider_only" in route:
        raise RouteError("a route has no provider_only: the pin of a model is the gate file's entry of that model")
    u = urllib.parse.urlsplit(route["upstream"])
    if u.scheme != "https" or not u.hostname or u.path not in ("", "/") or u.query or u.fragment or u.username or u.password:
        raise RouteError("the upstream must be https://<host>[:<port>] with nothing after it")
    prefix = route["prefix"]
    if not (isinstance(prefix, str) and prefix.startswith("/") and prefix.endswith("/") and len(prefix) > 1):
        raise RouteError("the prefix must be a path that starts and ends with /")
    for key in ("port", "timeout_seconds", "max_body_bytes"):
        if not (isinstance(route.get(key), int) and route[key] > 0):
            raise RouteError(f"{key} must be a positive number")
    if not (isinstance(route.get("secret"), str) and route["secret"]):
        raise RouteError("secret must name the variable that holds the key")
    paths = route.get("paths")
    if not (isinstance(paths, list) and paths and all(isinstance(p, str) for p in paths)):
        raise RouteError("paths must be a non-empty list of the paths the route forwards")
    for p in paths:
        if not (allowed(p, prefix) and p != prefix and "?" not in p and not p.endswith("/")):
            raise RouteError(f"the path {p!r} must be a path under the prefix, without a query and without a trailing /")
    if route.get("usage") not in USAGE_STYLES:
        raise RouteError(f"usage must be one of {', '.join(USAGE_STYLES)}: how the provider's responses report their tokens")
    metered = route.get("metered")
    if not (isinstance(metered, list) and metered and all(p in paths for p in metered)):
        raise RouteError("metered must list the paths, among the route's paths, whose responses carry the usage to count")
    reserve = route.get("default_reserve_tokens")
    if not (isinstance(reserve, int) and not isinstance(reserve, bool) and reserve > 0):
        raise RouteError("default_reserve_tokens must be a positive number: what a request without max_tokens reserves")
    refused = route.get("refuse_body_keys", [])
    if not (isinstance(refused, list) and all(isinstance(k, str) and k for k in refused)):
        raise RouteError("refuse_body_keys must list the body keys the route refuses")
    base_path = route.get("base_path")
    if base_path is not None and not (isinstance(base_path, str) and (base_path == "" or base_path.startswith("/"))):
        raise RouteError("base_path must be empty or a path that starts with /")
    return route


def allowed(target, prefix):
    """True when a request target is a path under prefix, in origin form, with no "." or ".." segment."""
    if not target.startswith(prefix) or any(c in target for c in "\\#") or any(ord(c) < 33 or ord(c) > 126 for c in target):
        return False
    path = urllib.parse.urlsplit(target).path
    for form in (path, urllib.parse.unquote(path)):
        if any(segment in (".", "..") for segment in form.split("/")):
            return False
    return True


def no_duplicates(pairs):
    """object_pairs_hook: an object that repeats a key is refused, since two readers could take different ones."""
    found = {}
    for key, value in pairs:
        if key in found:
            raise ValueError(f"duplicate key {key!r}")
        found[key] = value
    return found


def decodable(value):
    """The Accept-Encoding to give the upstream: what a run offered among ACCEPTED, in their order, else identity."""
    offered = {t.split(";")[0].strip().lower() for t in str(value).split(",")}
    return ", ".join(e for e in ACCEPTED if e in offered) or "identity"


def egress_of(value):
    """(host, port) of an http:// egress proxy URL, or None."""
    if not value:
        return None
    u = urllib.parse.urlsplit(value)
    if u.scheme != "http" or not u.hostname:
        raise RouteError("HTTPS_PROXY must be http://<host>:<port>")
    return u.hostname, u.port or 80


# --- the meter ----------------------------------------------------------------------------------------------


def whole(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def anthropic_usage(usage):
    """({kind: tokens}, None) from the usage object of an Anthropic Messages response, or (None, why). The input
    count is the provider's own: it leaves out the tokens read from and written to the cache."""
    if not isinstance(usage, dict):
        return None, "the response has no usage object"
    read, written = usage.get("cache_read_input_tokens") or 0, usage.get("cache_creation_input_tokens") or 0
    if not (whole(usage.get("input_tokens")) and whole(usage.get("output_tokens")) and whole(read) and whole(written)):
        return None, "the usage object lacks a count of input or output tokens, or holds one that is not a whole number"
    return {"input": usage["input_tokens"], "output": usage["output_tokens"], "cache_read": read, "cache_write": written}, None


def openrouter_usage(usage):
    """({kind: tokens}, None) from the usage object of an OpenRouter chat completion, or (None, why). The provider's
    prompt count includes the cached tokens, so the input is what is left after the cache reads and writes."""
    if not isinstance(usage, dict):
        return None, "the response has no usage object"
    details = usage.get("prompt_tokens_details") if isinstance(usage.get("prompt_tokens_details"), dict) else {}
    read, written = details.get("cached_tokens") or 0, details.get("cache_write_tokens") or 0
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if not (whole(prompt) and whole(completion) and whole(read) and whole(written)):
        return None, "the usage object lacks a count of prompt or completion tokens, or holds one that is not a whole number"
    if read + written > prompt:
        return None, "the usage object counts more cached tokens than prompt tokens"
    return {"input": prompt - read - written, "output": completion, "cache_read": read, "cache_write": written}, None


def beside_tokens(usage):
    """{"searches": web searches the provider made, "said_usd": the cost it states}, each only when the usage says it."""
    found = {}
    if isinstance(usage, dict):
        used, cost = usage.get("server_tool_use"), usage.get("cost")
        if isinstance(used, dict) and whole(used.get("web_search_requests")):
            found["searches"] = used["web_search_requests"]
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and 0 <= cost < float("inf"):
            found["said_usd"] = float(cost)
    return found


class UsageReader:
    """Reads the usage out of one response as its bytes pass, keeping nothing else of it. feed() every block;
    finish() returns ({kind: tokens}, None) or (None, why). A response it cannot read (an encoding it does not
    decode, a stream that ends before its usage, a usage of another shape) is never guessed."""

    def __init__(self, style, content_type, content_encoding):
        self.style, self.problem, self.decoder = style, None, None
        kind = (content_type or "").lower()
        self.stream = "text/event-stream" in kind
        if not (self.stream or "json" in kind):
            self.problem = "the response is neither JSON nor an event stream"
        encoding = (content_encoding or "identity").strip().lower()
        if encoding in ("gzip", "x-gzip"):
            self.decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif encoding == "deflate":
            self.decoder = zlib.decompressobj()
        elif encoding not in ("", "identity"):
            self.problem = self.problem or "the response uses a content encoding the key proxy does not decode"
        self.buffer = bytearray()
        self.start = self.delta = self.last = None
        self.extra = {}  # what a usage says beside the tokens, for MoneyMeter: the web searches, the cost the provider states
        self.decoded = 0

    def feed(self, block):
        if self.problem:
            return
        if not self.decoder:
            return self.take(block)
        try:
            # Expanded CHUNK bytes at a time, each taken (and bounded) before the next: a small answer cannot expand in
            # memory past the limits all at once.
            self.take(self.decoder.decompress(block, CHUNK))
            while self.decoder.unconsumed_tail and not self.problem:
                self.take(self.decoder.decompress(self.decoder.unconsumed_tail, CHUNK))
        except zlib.error:
            self.problem = "the response could not be decoded"

    def take(self, data):
        self.decoded += len(data)
        if self.decoded > DECODED_LIMIT:
            self.problem = "the response expands to more than the key proxy reads"
            self.buffer.clear()
            return
        if self.stream:
            self.buffer += data
            while True:
                end = self.buffer.find(b"\n")
                if end < 0:
                    break
                line = bytes(self.buffer[:end])
                del self.buffer[:end + 1]
                self.line(line)
            if len(self.buffer) > EVENT_LIMIT:
                self.problem = "an event of the stream is larger than the key proxy reads"
                self.buffer.clear()
        else:
            self.buffer += data
            if len(self.buffer) > BODY_LIMIT:
                self.problem = "the response is larger than the key proxy reads"
                self.buffer.clear()

    def line(self, line):
        line = line.strip()
        if not line.startswith(b"data:"):
            return
        text = line[5:].strip()
        if not text or text == b"[DONE]":
            return
        try:
            event = json.loads(text)
        except ValueError:
            return
        if not isinstance(event, dict):
            return
        if self.style == "anthropic-messages":
            kind = event.get("type")
            if kind == "message_start":
                message = event.get("message")
                self.start = message.get("usage") if isinstance(message, dict) else None
            elif kind == "message_delta" and isinstance(event.get("usage"), dict):
                self.delta = {**(self.delta or {}), **{k: v for k, v in event["usage"].items() if v is not None}}
            elif kind == "error":
                self.problem = "the stream carried an error event"
        elif isinstance(event.get("usage"), dict):
            self.last = event["usage"]

    def finish(self, complete=True):
        if self.decoder and not self.problem:
            try:
                while not self.problem:  # what the decoder still holds, a chunk at a time
                    data = self.decoder.decompress(self.decoder.unconsumed_tail, CHUNK)
                    if not data:
                        break
                    self.take(data)
                self.take(self.decoder.flush())
            except zlib.error:
                self.problem = "the response could not be decoded"
        if self.problem:
            return None, self.problem
        if not complete:
            return None, "the response was cut off before its usage"
        def convert(usage):
            self.extra = beside_tokens(usage)
            return (anthropic_usage if self.style == "anthropic-messages" else openrouter_usage)(usage)
        if self.stream:
            if self.buffer:
                self.line(bytes(self.buffer))
            if self.style == "anthropic-messages":
                if not isinstance(self.start, dict) or self.delta is None:
                    return None, "the stream has no message_start or no final message_delta usage"
                return convert({**self.start, **self.delta})
            return convert(self.last) if self.last is not None else (None, "the stream has no usage in any chunk")
        try:
            body = json.loads(bytes(self.buffer))
        except ValueError:
            return None, "the response is not JSON"
        return convert(body.get("usage") if isinstance(body, dict) else None)


class Meter:
    """The count of one run: the tokens of every response by the four kinds, the responses it could not read, the
    requests it refused, and the budget. write() leaves it in the meter file after every change; the runner reads
    that file when the run ends, from a folder the run container never mounts. It is written when a request is admitted
    and when it ends too, with the number of requests under way ("in_flight"), so that a reader can wait for them."""

    def __init__(self, path=None, run=None, model=None, budget=None):
        self.path, self.run, self.model, self.budget = path, run, model, budget
        self.counts = {kind: 0 for kind in KINDS}
        self.responses, self.unknown, self.unknown_responses = 0, [], 0
        self.refused = {"model": 0, "budget": 0, "uncountable": 0}
        self.reserved = 0  # the max_tokens of the requests under way
        self.in_flight = 0  # the requests under way, written in the file: a run that ends mid-request is not silently short
        self.open = {}  # ticket -> path of each metered request under way whose answer is not counted yet
        self.held = {}  # ticket -> the tokens reserved for a request under way, until its answer is counted or it ends
        self.tickets = 0
        self.lock = threading.Lock()
        self.failed = False

    def total(self):
        return sum(self.counts.values())

    def exhausted(self):
        return self.budget is not None and self.total() + self.reserved >= self.budget

    def uncountable(self):
        """True once a metered answer could not be read: the run's tokens can no longer be counted."""
        return self.unknown_responses > 0

    def admit(self, reserve, path=None, model=None, gone=None, most=None):
        """Let a request in, reserving `reserve` tokens for it, unless the tokens counted and the ones reserved by the
        requests under way already reach the budget. The check and the reservation are one step, so parallel
        requests cannot all pass it. Returns the request's ticket (a whole number above 0), or 0 when it is refused.
        path, for a request whose answer is metered, is kept until the answer is counted (abandon()). model, gone and
        most are for MoneyMeter."""
        with self.lock:
            return self.take(reserve, path)

    def take(self, reserve, path):
        """admit() with the lock held."""
        if self.budget is not None and self.total() + self.reserved >= self.budget:
            self.refused["budget"] += 1
            self.write()
            return 0
        self.reserved += reserve
        self.in_flight += 1
        self.tickets += 1
        self.held[self.tickets] = reserve
        if path:
            self.open[self.tickets] = path
        self.write()
        return self.tickets

    def unreserve(self, ticket):
        """Give back what a ticket still holds, once: a ticket whose reservation was already given back (when its
        answer was counted) holds nothing. Called with the lock held."""
        self.reserved = max(0, self.reserved - self.held.pop(ticket, 0))

    def release(self, reserve, ticket=0):
        """The request is over: it is no longer under way, and what it still holds is given back. A request whose
        answer was counted gave its reservation back then (add(), add_unknown()), so this takes nothing twice.
        `reserve` is only for a call without a ticket."""
        with self.lock:
            if ticket:
                self.unreserve(ticket)
            else:
                self.reserved = max(0, self.reserved - reserve)
            self.in_flight = max(0, self.in_flight - 1)
            self.open.pop(ticket, None)
            self.write()

    def abandon(self):
        """The key proxy is stopping (SIGTERM) with answers still being read: each is recorded as unknown, so that the
        run's tokens are a lower bound and flagged, never a silent zero."""
        with self.lock:
            for path in self.open.values():
                self.responses += 1
                self.unknown_responses += 1
                if len(self.unknown) < UNKNOWN_LISTED:
                    self.unknown.append({"path": path[:200], "why": "the key proxy stopped while this answer was still being read"})
            self.open.clear()
            self.write()

    def add(self, usage, ticket=0, extra=None):
        with self.lock:
            self.count(usage, ticket)

    def count(self, usage, ticket):
        """add() with the lock held."""
        self.responses += 1
        self.open.pop(ticket, None)
        self.unreserve(ticket)  # counted: the room it held is counted now, in the same step
        for kind in KINDS:
            self.counts[kind] += usage[kind]
        self.write()

    def add_unknown(self, path, why, ticket=0):
        with self.lock:
            self.responses += 1
            self.open.pop(ticket, None)
            self.unreserve(ticket)
            self.unknown_responses += 1
            if len(self.unknown) < UNKNOWN_LISTED:
                self.unknown.append({"path": path[:200], "why": why})
            self.write()

    def no_room(self):
        return False

    def why_stopped(self):
        return f"its budget of {self.budget} tokens is reached ({self.total()} counted, {self.reserved} reserved by requests under way)"

    def refuse(self, kind):
        with self.lock:
            self.refused[kind] = self.refused.get(kind, 0) + 1  # "form" is in the file only when there was one
            self.write()

    def snapshot(self):
        return {"run": self.run, "model": self.model, "responses": self.responses, **self.counts, "total": self.total(),
                "unknown_responses": self.unknown_responses, "unknown": self.unknown, "refused": self.refused,
                "budget_tokens": self.budget, "reserved": self.reserved, "in_flight": self.in_flight,
                "budget_reached": self.budget is not None and self.total() >= self.budget,
                "counting_failed": self.uncountable()}

    def write(self):
        """The meter file, replaced whole (a reader never sees half of it). Returns False when it could not be written."""
        if not self.path:
            return True
        try:
            temporary = self.path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as f:
                json.dump(self.snapshot(), f)
            os.replace(temporary, self.path)
            return True
        except OSError:
            self.failed = True
            return False


def beyond_bytes(content, tools, documents):
    """The most tokens a message's content adds beyond its own bytes; None when its bytes do not say it: something the provider fetches, a
    block this reader does not know. A picture adds PICTURE_TOKENS; a reference to a tool adds that tool's definition again (tools: {name:
    its bytes}); a document sent whole is added to the list `documents` by the hash of its data, once for each time it appears, for
    most_tokens() to look up."""
    if not isinstance(content, list):
        return 0
    total = 0
    for block in content:
        kind = block.get("type") if isinstance(block, dict) else "text" if isinstance(block, str) else None
        if not isinstance(kind, str):
            return None
        if kind in PLAIN_BLOCKS:
            continue
        held = block.get({"image": "source", "document": "source", "image_url": "image_url", "file": "file"}.get(kind, ""))
        data = None
        if isinstance(held, dict):  # the data in the body itself: never an address or the id of a stored file
            data = held.get("data") if held.get("type") == "base64" else held.get("url") if kind == "image_url" else held.get("file_data") if kind == "file" else None
            if kind in ("image_url", "file") and not str(data).startswith("data:"):
                data = None
        if kind == "tool_result":
            more = beyond_bytes(block.get("content"), tools, documents)
        elif kind == "tool_reference":
            more = tools.get(block["tool_name"]) if isinstance(block.get("tool_name"), str) else None
        elif kind in ("image", "image_url") and isinstance(data, str) and data:
            more = PICTURE_TOKENS
        elif kind in ("document", "file") and isinstance(data, str) and data:
            documents.append(hashlib.sha256(data.encode("utf-8", "replace")).hexdigest())
            more = 0
        else:
            more = None
        if more is None:
            return None
        total += more
    return total


def most_tokens(doc, size, sized=None):
    """(prompt, answer, documents): the most tokens a request can be billed for, from its body and the number of its bytes: a token is at
    least one byte. A prompt whose bytes do not say its size is the whole window: a tool the provider runs (a web search adds what it
    found), what beyond_bytes() cannot tell, and a document this run sends for the first time, whose pages count for more than its bytes.
    sized is {(model, hash of a document): the tokens of an answered prompt that held it}: a document of which that is known adds that
    many, so that the requests after the first one are not held back by it."""
    model, messages, listed = doc.get("model"), doc.get("messages"), doc.get("tools")
    listed, documents, tools = listed if isinstance(listed, list) else [], [], {}
    for tool in listed:
        if isinstance(tool, dict) and isinstance(tool.get("name"), str):
            tools[tool["name"]] = tools.get(tool["name"], 0) + len(json.dumps(tool, ensure_ascii=False).encode("utf-8", "replace"))
    more = [beyond_bytes(m.get("content"), tools, documents) if isinstance(m, dict) else None for m in messages] if isinstance(messages, list) else [0]
    more.append(beyond_bytes(doc.get("system"), tools, documents))
    more += [(sized or {}).get((model, digest)) for digest in documents]
    served = any(isinstance(t, dict) and t.get("type") not in (None, "custom", "function") for t in listed)
    unsaid = served or None in more or any(doc.get(k) for k in ("plugins", "mcp_servers", "container", "web_search_options"))
    asked = [v for v in (doc.get("max_tokens"), doc.get("max_completion_tokens")) if whole(v) and v >= 1]
    answers = doc["n"] if whole(doc.get("n")) and doc["n"] > 1 else 1
    prompt = WHOLE_WINDOW if unsaid else min(WHOLE_WINDOW, size + PROMPT_EXTRA + sum(more))
    kept = all(kind == KEEPS_DOCUMENTS for kind in edit_types(doc))  # else the provider may take a document out before it counts the prompt
    return prompt, (max(asked) if asked else LONGEST_ANSWER) * answers, documents if kept else []


def edit_types(doc):
    """The types of the edits the provider is asked to make to the conversation (context_management); None for one that is not in its form."""
    asked = doc.get("context_management")
    edits = asked.get("edits", []) if isinstance(asked, dict) else [] if asked is None else [None]
    return [e["type"] if isinstance(e, dict) and isinstance(e.get("type"), str) else None for e in edits] if isinstance(edits, list) else [None]


def priced_apart(doc):
    """What of a request would cost something the count of its answer does not show at the price of its model, or None: another price of the
    same tokens (PRICED_APART); a summary of the conversation by the provider, whose tokens are only in usage.iterations; another model,
    as an adviser or in the place of this one. The pinned runners ask for none of them."""
    for key, plain in PRICED_APART.items():
        if doc.get(key) is not None and doc[key] not in plain:
            return key
    for key in ("compaction", "fallbacks"):
        if doc.get(key):
            return key
    if any(kind is None or not kind.startswith("clear_") for kind in edit_types(doc)):
        return "context_management"
    tools = doc.get("tools") if isinstance(doc.get("tools"), list) else []
    return "advisor" if any(isinstance(t, dict) and str(t.get("type")).startswith("advisor") for t in tools) else None


def price_problem(entry):
    """Why a model's price entry cannot be counted with, or None: it needs a price above 0 for the input and the output."""
    if not isinstance(entry, dict):
        return "is not an object"
    for key, value in entry.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float("inf"):
            return f"has no number of 0 or more for {key}"
    return None if entry.get("input_usd_per_mtok", 0) > 0 and entry.get("output_usd_per_mtok", 0) > 0 else "has no price for the input or the output"


def rates(entry, prompt=None):
    """{kind: dollars per million tokens} of a request whose prompt has this many tokens (None: the dearest tier). Past
    "long_over_prompt_tokens" the "long_" prices hold. A cache write is priced at the dearest of its prices (the 1-hour one),
    and a kind with no price at the dearest one of a prompt token: never lower than the bill."""
    over = entry.get("long_over_prompt_tokens")
    tier = "long_" if over is not None and (prompt is None or prompt > over) else ""

    def of(name):
        return entry.get(tier + name, entry.get(name))
    found = {kind: of(f"{kind}_usd_per_mtok") for kind in KINDS}
    written = [v for v in (found["cache_write"], of("cache_write_1h_usd_per_mtok")) if v is not None]
    found["cache_write"] = max(written) if written else None
    dearest = max(v for kind, v in found.items() if kind != "output" and v is not None)
    return {kind: dearest if v is None else v for kind, v in found.items()}


class MoneyMeter(Meter):
    """A Meter that counts dollars too and stops the run at an amount: only the task runtime asks for one. prices is
    {upstream model: price entry of runtime/prices.json}."""

    def __init__(self, path=None, run=None, model=None, budget=None, *, usd, prices):
        super().__init__(path, run, model, budget)
        self.limit_usd, self.prices = usd, prices
        self.usd, self.reserved_usd = 0.0, 0.0
        self.asked = {}  # ticket -> the model its request named, and the documents it sent (their hashes)
        self.sized = {}  # (model, hash of a document) -> the tokens of the smallest answered prompt that held it
        self.held_usd = {}  # ticket -> the dollars reserved until its answer is counted or it ends
        self.room = threading.Condition(self.lock)
        self.line = []  # the requests that wait for room, the oldest first: a newer one never passes an older one

    def fits(self, longest):
        """True when a request that can cost this much has room beside the ones under way; one that is alone always has."""
        return not self.reserved_usd or self.usd + self.reserved_usd + longest <= self.limit_usd

    def reached(self):
        return self.usd >= self.limit_usd - 1e-9

    def admit(self, reserve, path=None, model=None, gone=None, most=None):
        """Meter.admit(), with the dollars too. most is most_tokens() of the request. A request that is not metered costs nothing, so it
        reserves nothing and does not wait."""
        prompt, answer, documents = most or (0, reserve, ())
        price = rates(self.prices[model], prompt)
        longest = (prompt * max(v for kind, v in price.items() if kind != "output") + answer * price["output"]) / 1e6 if path else 0.0
        with self.room:
            deadline, me = time.monotonic() + ROOM_WAIT_SECONDS, object()
            if path:
                self.line.append(me)
            try:
                while path and not self.reached() and not self.uncountable() and not (self.line[0] is me and self.fits(longest)):
                    if time.monotonic() >= deadline or (gone is not None and gone()):
                        self.refused["no_room"] = self.refused.get("no_room", 0) + 1  # not the amount: the runner tries again
                        self.write()
                        return 0
                    self.room.wait(1)
            finally:
                if path:
                    self.line.remove(me)
                    self.room.notify_all()  # the next in the line may fit beside this one
            if self.reached() or self.uncountable():  # an answer that could not be read while this one waited
                self.refused["budget" if self.reached() else "uncountable"] += 1
                self.write()
                return 0
            ticket = self.take(reserve, path)
            if ticket:
                self.asked[ticket], self.held_usd[ticket] = (model, documents), longest
                self.reserved_usd = sum(self.held_usd.values())
                self.write()
            return ticket

    def unreserve(self, ticket):
        super().unreserve(ticket)
        if self.held_usd.pop(ticket, None) is not None:
            self.reserved_usd = sum(self.held_usd.values())
            self.room.notify_all()

    def release(self, reserve, ticket=0):
        super().release(reserve, ticket)
        with self.lock:
            self.asked.pop(ticket, None)

    def add(self, usage, ticket=0, extra=None):
        """extra is UsageReader.extra: {"searches", "said_usd"} of the answer."""
        extra = extra or {}
        with self.lock:
            (model, documents), prompt = self.asked[ticket], sum(usage[kind] for kind in KINDS if kind != "output")
            for digest in documents:
                self.sized[model, digest] = min(prompt, self.sized.get((model, digest), prompt))
            price = rates(self.prices[model], prompt)
            counted = sum(usage[kind] * price[kind] for kind in KINDS) / 1e6 + extra.get("searches", 0) * WEB_SEARCH_USD
            self.usd += max(counted, extra.get("said_usd", 0.0))
            self.count(usage, ticket)

    def why_stopped(self):
        if self.reached():
            return f"its limit of {self.limit_usd:.2f} dollars is reached ({self.usd:.4f} counted)"
        if self.total() + self.reserved >= (self.budget or float("inf")):
            return super().why_stopped()
        if self.uncountable():
            return "an answer could not be read, so its cost can no longer be counted"
        return f"the requests under way may use what is left of its limit of {self.limit_usd:.2f} dollars: try again"

    def no_room(self):
        """True when a request was turned away only because of the ones under way: nothing of the run ended."""
        return not self.reached() and not self.uncountable() and self.total() + self.reserved < (self.budget or float("inf"))

    def snapshot(self):
        return {**super().snapshot(), "usd": round(self.usd, 6), "limit_usd": self.limit_usd,
                "reserved_usd": round(self.reserved_usd, 6), "limit_usd_reached": self.reached()}


# --- the requests of a run without the web --------------------------------------------------------------------
#
# What such a run may send, by the way its route reports its usage: every key and every kind, at every depth. The lists hold what the pinned
# runners send (evals/tests/fixtures/keyproxy-runner-forms.json) and plain settings of the answer. What is not listed is refused, so a part a
# provider adds later is closed until somebody has read what it does. A shape below is a function: of a value, the words for the first part it
# does not know (they name no value of the request), or None.


def plain(value):
    """A text, a number, true, false or nothing."""
    return None if value is None or isinstance(value, (str, int, float)) else "a value of another shape"


def own(value):
    """What the run hands to its own tool or says of it (an input, a schema): nothing in it is asked of the provider."""
    return None


def sent(value):
    """A content that is in the request itself: a data: URL, never an address."""
    return None if isinstance(value, str) and value.startswith("data:") else "a content that is not in the request"


def many(shape):
    def look(value):
        if not isinstance(value, list):
            return "a list of another shape"
        return next((found for found in map(shape, value) if found), None)
    return look


def keys(what, **shapes):
    """An object with these keys alone. A key that holds null asks for nothing, whatever its name."""
    def look(value):
        if not isinstance(value, dict):
            return f"{what} of another shape"
        for key, held in value.items():
            found = None if held is None else shapes[key](held) if key in shapes else f"a key of {what}"
            if found:
                return found
        return None
    return look


def kinds(what, **shapes):
    """An object whose "type" is one of these, with the keys of that type alone."""
    looks = {kind: keys(what, type=plain, **found) for kind, found in shapes.items()}

    def look(value):
        kind = value.get("type") if isinstance(value, dict) else None
        return looks[kind](value) if isinstance(kind, str) and kind in looks else f"a kind of {what}"
    return look


def text_or(shape):
    return lambda value: None if isinstance(value, str) else shape(value)


def words(*known):
    return lambda value: None if isinstance(value, str) and value in known else "a word"


def tool_name(value):
    """The name of a function of the run's own, in the letters both pinned runners use: any other may be a name the provider gives a meaning."""
    return None if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value) else "a name of a tool"


def anthropic_form():
    cached = {"cache_control": keys("a cache mark", type=plain, ttl=plain)}
    data = {"media_type": plain, "data": plain}
    text = {"text": plain, **cached}
    image = {"source": kinds("source", base64=data), **cached}
    document = {"source": kinds("source", base64=data, text=data,
                                content={"content": text_or(many(kinds("content", text=text, image=image)))}),
                "title": plain, "context": plain, "citations": keys("content", enabled=plain), **cached}
    reference = {"tool_name": plain}
    found = kinds("content", tool_search_tool_search_result={"tool_references": many(kinds("content", tool_reference=reference))},
                  tool_search_tool_result_error={"error_code": plain, "error_message": plain})
    settings = {"name": plain, "defer_loading": plain, **cached}
    custom = {**settings, "description": plain, "input_schema": own, "input_examples": own, "strict": plain, "eager_input_streaming": plain}
    typed = kinds("tool", custom=custom, **{f"tool_search_tool_{way}{day}": settings for way in ("regex", "bm25") for day in ("", "_20251119")})

    def tool(value):  # a tool of the run's own needs no type here
        return typed({**value, "type": "custom"} if isinstance(value, dict) and value.get("type") is None else value)
    named = keys("a tool", type=plain, name=plain)

    def changed(value):  # a tool a message adds: by its name, or as a whole tool of the run's own
        if isinstance(value, dict) and value.get("type") == "tool_reference":
            return named(value)
        return kinds("tool", tool_definition={"definition": tool})(value)
    blocks = kinds(
        "content", text=text, image=image, document=document, thinking={"thinking": plain, "signature": plain}, redacted_thinking={"data": plain},
        tool_use={"id": plain, "name": plain, "input": own, "caller": kinds("caller", direct={}), **cached},
        tool_result={"tool_use_id": plain, "is_error": plain, **cached,
                     "content": text_or(many(kinds("content", text=text, image=image, document=document, tool_reference=reference)))},
        tool_addition={"tool": changed, **cached}, tool_removal={"tool": named, **cached},
        server_tool_use={"id": plain, "name": words("tool_search_tool_regex", "tool_search_tool_bm25"), "input": own, **cached},
        tool_search_tool_result={"tool_use_id": plain, "content": found, **cached})
    effort = keys("an output setting", effort=plain)
    return keys(
        "the body", messages=many(keys("a message", role=plain, content=text_or(many(blocks)), output_config=effort)),
        system=text_or(many(kinds("content", text=text))), tools=many(tool), output_config=effort, metadata=keys("the metadata", user_id=plain),
        tool_choice=kinds("tool choice", **{kind: {"name": plain, "disable_parallel_tool_use": plain} for kind in ("auto", "any", "tool", "none")}),
        thinking=kinds("thinking", **{kind: {"budget_tokens": plain, "display": plain} for kind in ("adaptive", "enabled", "disabled")}),
        context_management=keys("an edit", edits=many(kinds("edit", clear_thinking_20251015={"keep": plain}))), stop_sequences=many(plain), **cached,
        **{key: plain for key in ("inference_geo", "max_tokens", "model", "service_tier", "speed", "stream", "temperature", "top_k", "top_p")})


def openrouter_form():
    cached = {"cache_control": keys("a cache mark", type=plain, ttl=plain)}
    blocks = kinds("content", text={"text": plain, **cached}, image_url={"image_url": keys("a picture", url=sent, detail=plain), **cached},
                   file={"file": keys("a file", filename=plain, file_data=sent), **cached})
    function = keys("a tool", name=tool_name, description=plain, parameters=own, strict=plain)
    called = kinds("tool", function={"id": plain, "index": plain, "function": keys("a tool", name=plain, arguments=plain)})
    said = {"id": plain, "format": plain, "index": plain}
    reasons = kinds("reasoning", **{"reasoning.text": {**said, "text": plain, "signature": plain}, "reasoning.summary": {**said, "summary": plain},
                                    "reasoning.encrypted": {**said, "data": plain}})
    chosen = kinds("tool choice", function={"function": keys("a tool", name=tool_name)}, auto={})      # the pinned runner sends {"type": "auto"} too
    return keys(
        "the body", messages=many(keys("a message", role=plain, content=text_or(many(blocks)), name=plain, tool_call_id=plain, tool_calls=many(called),
                                       reasoning=plain, reasoning_content=plain, reasoning_details=many(reasons), refusal=plain, **cached)),
        tools=many(kinds("tool", function={"function": function, **cached})),
        tool_choice=lambda value: (words("auto", "none", "required") if isinstance(value, str) else chosen)(value) and "a kind of tool choice",
        provider=keys("the provider setting", only=many(plain), order=many(plain), allow_fallbacks=plain), usage=keys("the usage setting", include=plain),
        reasoning=keys("the reasoning setting", effort=plain, max_tokens=plain, enabled=plain, exclude=plain),
        stream_options=keys("the stream setting", include_usage=plain), stop=text_or(many(plain)), **cached,
        **{key: plain for key in ("frequency_penalty", "include_reasoning", "logprobs", "max_completion_tokens", "max_tokens", "min_p", "model",
                                  "parallel_tool_calls", "presence_penalty", "prompt_cache_key", "reasoning_effort", "repetition_penalty", "seed", "service_tier",
                                  "session_id", "stream", "temperature", "top_a", "top_k", "top_logprobs", "top_p", "user", "verbosity")})


FORMS = {"anthropic-messages": anthropic_form(), "openrouter-chat": openrouter_form()}
# The features a request turns on by a header (anthropic-beta, or a name that ends so): those the pinned runner of the Claude models names.
# Nothing asks the OpenRouter route for one.
FEATURES = {"anthropic-messages": frozenset((
    "advanced-tool-use-2025-11-20", "claude-code-20250219", "context-management-2025-06-27", "effort-2025-11-24", "extended-cache-ttl-2025-04-11",
    "fallback-credit-2026-06-01", "interleaved-thinking-2025-05-14", "mid-conversation-tool-changes-2026-07-01", "oauth-2025-04-20",
    "per-turn-control-2026-07-01", "thinking-display-updates-2026-08-18", "thinking-token-count-2026-05-13", "token-counting-2024-11-01")),
    "openrouter-chat": frozenset()}
QUERIES = {"anthropic-messages": ("", "beta=true"), "openrouter-chat": ("",)}
JSON_BODY = re.compile(r"application/json(?:\s*;\s*charset=(?:utf-8|\"utf-8\"))?", re.IGNORECASE)


def unknown_part(doc, style, headers=(), query=""):
    """What a request of a run without the web carries that this proxy does not know (FORMS, FEATURES, QUERIES), in words that name no value
    of the request, or None: the request is then forwarded as it is."""
    if query not in QUERIES[style]:
        return "a query"
    for name, value in headers:
        if name.lower().endswith("anthropic-beta") and not {w.strip() for w in value.split(",") if w.strip()} <= FEATURES[style]:
            return "a feature"
    return FORMS[style](doc)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "keyproxy"
    sys_version = ""

    def setup(self):
        self.timeout = self.server.route["timeout_seconds"]  # the run's side: a silent client is dropped
        super().setup()

    def log_message(self, format, *args):  # noqa: A002 - the base class's name
        """The base class's own lines are not written: every line this proxy writes is note()'s."""

    def note(self, status, sent, started):
        path = urllib.parse.urlsplit(self.path).path if self.path.startswith("/") else "(not a path)"
        self.server.log(f"keyproxy: {self.command} {path[:200]} {status} {sent}B {int((time.monotonic() - started) * 1000)}ms")

    def refuse(self, status, why, started, body=None, kind="text/plain; charset=utf-8"):
        body = body if body is not None else (why + "\n").encode("utf-8")
        self.send_response_only(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True
        self.note(status, len(body), started)

    def do_CONNECT(self):  # noqa: N802 - the base class's naming
        self.refuse(405, "the key proxy is not a forward proxy", time.monotonic())

    def read_body(self, limit):
        """The request body (None when the request has none), at most limit bytes."""
        encoding = (self.headers.get("Transfer-Encoding") or "").strip().lower()
        if encoding:
            if encoding != "chunked":
                raise BodyError(501, "only the chunked transfer encoding is accepted")
            data = bytearray()
            while True:
                try:
                    size = int(self.rfile.readline(1024).split(b";")[0].strip(), 16)
                except ValueError:
                    raise BodyError(400, "a chunk of the request body is malformed") from None
                if size == 0:
                    while self.rfile.readline(8192) not in (b"\r\n", b"\n", b""):
                        pass
                    return bytes(data)
                if size < 0 or len(data) + size > limit:
                    raise BodyError(413, "the request body is larger than the key proxy accepts")
                chunk = self.rfile.read(size)
                if len(chunk) != size:
                    raise BodyError(400, "the request body ended early")
                data += chunk
                self.rfile.readline(8)
        length = self.headers.get("Content-Length")
        if length is None:
            return None
        try:
            n = int(length)
        except ValueError:
            raise BodyError(400, "Content-Length is not a number") from None
        if n < 0:
            raise BodyError(400, "Content-Length is not a number")
        if n > limit:
            raise BodyError(413, "the request body is larger than the key proxy accepts")
        data = self.rfile.read(n)
        if len(data) != n:
            raise BodyError(400, "the request body ended early")
        return data

    def budget_error(self, started):
        meter = self.server.meter
        if meter.no_room():  # 503, not 429: a runner tries both again, and what it says at the end is no exhausted account
            text = f"the eval key proxy has no room for this request yet: {meter.why_stopped()}"
            body = json.dumps({"type": "error", "error": {"type": "api_error", "code": 503, "message": text}}).encode("utf-8")
            return self.refuse(503, text, started, body=body, kind="application/json")
        text = f"the eval key proxy stopped this run: {meter.why_stopped()}"
        body = json.dumps({"type": "error", "error": {"type": "rate_limit_error", "code": 429, "message": text}}).encode("utf-8")
        self.refuse(429, text, started, body=body, kind="application/json")

    def gone(self):
        """True when the run closed its side while its request waited: nobody would read the answer."""
        try:
            return bool(select.select([self.connection], [], [], 0)[0]) and self.connection.recv(1, socket.MSG_PEEK) == b""
        except OSError:
            return True

    def uncountable_error(self, started):
        text = "the eval key proxy stopped this run: an answer could not be read, so its tokens can no longer be counted"
        body = json.dumps({"type": "error", "error": {"type": "rate_limit_error", "code": 429, "message": text}}).encode("utf-8")
        self.refuse(429, text, started, body=body, kind="application/json")

    def forward(self):
        started, route = time.monotonic(), self.server.route
        if not allowed(self.path, route["prefix"]):
            return self.refuse(403, f"the key proxy forwards {route['prefix']} of its one provider and nothing else", started)
        rpath = urllib.parse.urlsplit(self.path).path  # the query is not part of the path
        if rpath not in route["paths"]:
            return self.refuse(403, f"the key proxy forwards only {', '.join(route['paths'])} of its one provider", started)
        if self.command != "POST":
            return self.refuse(405, "the key proxy forwards POST only to a model endpoint", started)
        if any(part.strip().lower() not in ("", "identity") for value in self.headers.get_all("Content-Encoding") or () for part in value.split(",")):
            return self.refuse(415, "the key proxy reads the request body to check its model and accepts it unencoded only", started)
        kinds_said = self.headers.get_all("Content-Type") or [""]
        if len(kinds_said) != 1 or not JSON_BODY.fullmatch(kinds_said[0].strip()):  # the provider could read the same bytes as something else
            return self.refuse(415, "the key proxy reads the request body to check its model and accepts application/json in UTF-8 only", started)
        try:
            body = self.read_body(route["max_body_bytes"])
        except BodyError as e:
            return self.refuse(e.status, str(e), started)
        try:
            doc = json.loads((body or b"").decode("utf-8"), object_pairs_hook=no_duplicates)  # json alone would take UTF-16 and UTF-32 too
            if not isinstance(doc, dict):
                raise ValueError("not an object")
        except ValueError:
            return self.refuse(400, "the key proxy could not read the request body as a JSON object without a repeated key", started)
        model = doc.get("model")
        if not (isinstance(model, str) and model in self.server.upstream_models):
            if self.server.meter:
                self.server.meter.refuse("model")
            return self.refuse(403, "the key proxy of this run serves one model; this request names another, or none", started)
        picked = [k for k in route.get("refuse_body_keys", ()) if k in doc]
        if picked:  # a fallback list or a route picks other models than the one this proxy serves
            if self.server.meter:
                self.server.meter.refuse("model")
            return self.refuse(403, f"the key proxy of this run serves one model; a request that carries {picked[0]!r} may pick another", started)
        meter = self.server.meter
        apart = priced_apart(doc) if isinstance(meter, MoneyMeter) else None
        if apart:
            meter.refuse("model")
            return self.refuse(403, f"the key proxy of this run counts dollars at the standard price of its model; {apart!r} costs something else", started)
        strange = None if self.server.web else unknown_part(doc, route["usage"], self.headers.items(), urllib.parse.urlsplit(self.path).query)
        if strange:
            if meter:
                meter.refuse("form")
            text = f"the key proxy of this run forwards only the requests it knows for a run without the web; this one carries {strange} it does not know"
            body = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "code": 400, "message": text}}).encode("utf-8")
            return self.refuse(400, text, started, body=body, kind="application/json")
        if meter and meter.uncountable():
            meter.refuse("uncountable")
            return self.uncountable_error(started)
        wants = doc.get("max_tokens")
        # A max_tokens below 1 (or not a whole number) reserves nothing, so it reserves the route's default, a floor.
        reserve = wants if isinstance(wants, int) and not isinstance(wants, bool) and wants >= 1 else route["default_reserve_tokens"]
        self.ticket = 0
        if meter:
            self.ticket = meter.admit(reserve, rpath if rpath in route["metered"] else None, model, self.gone,
                                      most_tokens(doc, len(body), meter.sized) if isinstance(meter, MoneyMeter) else None)
            if not self.ticket:
                return self.budget_error(started)
        try:
            self.send_upstream(rpath, doc, body, started, route)
        finally:
            if meter:
                meter.release(reserve, self.ticket)

    def send_upstream(self, rpath, doc, body, started, route):
        changed = False
        if self.server.pin and rpath.endswith("/chat/completions"):
            # The model's entry pins one upstream provider: the request says so, whatever the run asked for.
            doc["provider"] = {"only": [self.server.pin], "allow_fallbacks": False}
            changed = True
        if self.server.meter and route["usage"] == "openrouter-chat" and rpath in route["metered"]:
            doc["usage"] = {"include": True}  # every answer reports its tokens, whatever the run asked for
            changed = True
        if changed:
            body = json.dumps(doc).encode("utf-8")
        listed = {t.strip().lower() for v in self.headers.get_all("Connection") or [] for t in v.split(",")}
        headers = [(k, v) for k, v in self.headers.items()
                   if k.lower() not in NOT_FORWARDED and k.lower() not in listed and not credential_header(k)]
        if self.server.meter:
            # The one header besides the credentials this proxy changes: the encodings it can decode. A response in
            # another encoding (br, zstd) could not be read for its usage, and a run's tokens must be counted where
            # the run cannot change them, never fall back to what the run reports.
            headers = [(k, decodable(v) if k.lower() == "accept-encoding" else v) for k, v in headers]
        conn = None
        try:
            conn = self.server.connect()
            conn.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", self.server.host_header)
            for k, v in headers:
                conn.putheader(k, v)
            conn.putheader("Authorization", self.server.authorization)
            if body is not None:
                conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body)
            resp = conn.getresponse()
        except (OSError, http.client.HTTPException, ValueError) as e:
            if conn:
                conn.close()
            return self.refuse(502, f"the key proxy could not reach the provider ({type(e).__name__})", started)
        reader = None
        if self.server.meter and rpath in route["metered"] and 200 <= resp.status < 300:
            reader = UsageReader(route["usage"], resp.getheader("Content-Type"), resp.getheader("Content-Encoding"))
        settled = []

        def settle(complete):
            """Count the response once, when its last byte is known and before the run is given it: a run that sends
            its next request the moment it has read this answer meets a budget that already includes it."""
            if reader is None or settled:
                return
            settled.append(complete)
            usage, why = reader.finish(complete)
            if usage is not None:
                self.server.meter.add(usage, self.ticket, reader.extra)
            else:
                self.server.meter.add_unknown(rpath, why, self.ticket)
        try:
            status, sent = self.relay(resp, reader, settle)
            self.note(status, sent, started)
        except (OSError, http.client.HTTPException) as e:  # the run went away, or the provider stopped mid-answer
            self.close_connection = True
            self.note(f"{resp.status} interrupted ({type(e).__name__})", 0, started)
        finally:
            conn.close()
            settle(False)  # a response that did not end is counted as one that was cut off

    def relay(self, resp, reader=None, settle=None):
        """Send the provider's answer to the run as it arrives. Returns (status, bytes of body sent). reader, when
        there is one, is shown each block on its way: what it does never delays or changes what the run receives.
        settle(True) is called once the answer has been read to its end: before the last block goes to the run when
        the length is known, before the closing chunk otherwise."""
        self.send_response_only(resp.status, resp.reason)
        for k, v in resp.getheaders():
            if k.lower() not in NOT_RETURNED:
                self.send_header(k, v)
        no_body = self.command == "HEAD" or resp.status in (204, 304) or 100 <= resp.status < 200
        length = None if resp.chunked else resp.getheader("Content-Length")
        if length is not None:
            self.send_header("Content-Length", length)
        elif not no_body:
            self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        sent = 0
        if no_body:
            return resp.status, 0
        expected = int(length) if length is not None and length.strip().isdigit() else None
        read, gone, deadline = 0, False, None
        while True:
            block = resp.read1(BLOCK)
            if not block:
                break
            if reader is not None:
                try:
                    reader.feed(block)
                except Exception:  # noqa: BLE001 - counting must never break the run's answer
                    reader.problem = reader.problem or "the key proxy could not read the response"
            read += len(block)
            if settle is not None and expected is not None and read >= expected:
                settle(True)  # the last block: counted before the run has it
            if gone:  # the run hung up: the answer is still read to its end, and counted
                if read > DRAIN_LIMIT or time.monotonic() > deadline:
                    raise OSError("the answer went on after the run hung up for longer than the key proxy reads")
                continue
            try:
                self.wfile.write(block if length is not None else b"%x\r\n%s\r\n" % (len(block), block))
                sent += len(block)
            except OSError:
                gone, self.close_connection = True, True
                deadline = time.monotonic() + self.server.route["timeout_seconds"]
        if expected is not None and read < expected:
            raise http.client.IncompleteRead(b"", expected - read)
        if settle is not None:
            settle(True)  # a chunked answer ends here, before its closing chunk
        if length is None and not gone:
            try:
                self.wfile.write(b"0\r\n\r\n")
            except OSError:
                gone = True
        return (f"{resp.status} (the run hung up)" if gone else resp.status), sent

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = forward  # noqa: N815


class KeyProxy(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # a run's runner may open many connections at once; the default backlog of 5 refuses them

    def __init__(self, address, route, key, cafile=None, egress=None, log=None, *, upstream_models, pin=None, meter=None, web=False):
        if not key or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise RouteError(f"{route['secret']} holds a character a header cannot carry")
        models = frozenset(upstream_models or ())
        if not models or not all(isinstance(m, str) and m for m in models):
            raise RouteError("the key proxy needs the names of the model it serves (upstream_models)")
        if pin is not None and not (isinstance(pin, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]{0,79}", pin)):
            raise RouteError("the pin must name one upstream provider")
        self.route, self.authorization = route, "Bearer " + key
        self.upstream_models, self.pin, self.meter, self.web = models, pin, meter, web
        u = urllib.parse.urlsplit(route["upstream"])
        self.upstream_host, self.upstream_port, self.host_header = u.hostname, u.port or 443, u.netloc
        self.context = ssl.create_default_context(cafile=cafile)
        self.egress, self._log, self._lock = egress, log or sys.stderr, threading.Lock()
        super().__init__(address, Handler)

    def connect(self):
        """An HTTPS connection to the provider: through the egress proxy's tunnel when there is one."""
        timeout = self.route["timeout_seconds"]
        if self.egress:
            conn = http.client.HTTPSConnection(self.egress[0], self.egress[1], timeout=timeout, context=self.context)
            conn.set_tunnel(self.upstream_host, self.upstream_port)
            return conn
        return http.client.HTTPSConnection(self.upstream_host, self.upstream_port, timeout=timeout, context=self.context)

    def log(self, line):
        with self._lock:
            print(line, file=self._log, flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="keyproxy.py", description=__doc__.strip().split("\n\n")[0])
    parser.add_argument("--route", required=True, help="the provider's route file (route-<provider>.json)")
    parser.add_argument("--upstream-model", action="append", default=[], dest="upstream_models",
                        help="a model name the run may send in a request body (repeat; at least one)")
    parser.add_argument("--model", default=None, help="the run's model id, named in the meter file")
    parser.add_argument("--pin", default=None, help="the one upstream provider a chat completion is pinned to")
    parser.add_argument("--run", default=None, help="the run's id, named in the meter file")
    parser.add_argument("--meter", default=None, help="the file the count is written to after every response")
    parser.add_argument("--budget-tokens", type=int, default=None, help="answer 429 once this many tokens are counted")
    parser.add_argument("--budget-usd", type=float, default=None, help="answer 429 once this many dollars are counted (needs --prices)")
    parser.add_argument("--prices", default=None, help="JSON: the price entry of each --upstream-model")
    parser.add_argument("--web", action="store_true", help="the run has the web: its requests are not held to FORMS")
    parser.add_argument("--listen", default="0.0.0.0", help="the address to listen on (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="the port to listen on (default: the route's)")
    parser.add_argument("--upstream", default=None, help="https://<host>[:<port>] in the provider's place (a test's stand-in)")
    parser.add_argument("--cafile", default=None, help="the certificates that verify the upstream (a test's stand-in)")
    args = parser.parse_args(argv)
    try:
        route = load_route(args.route, args.upstream)
        egress = egress_of(os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"))
    except (OSError, ValueError, KeyError) as e:
        print(f"keyproxy: the route is not valid: {e}", file=sys.stderr)
        return 2
    if not args.upstream_models:
        print("keyproxy: no --upstream-model: the key proxy serves one model and must be told which", file=sys.stderr)
        return 2
    if args.budget_tokens is not None and args.budget_tokens < 1:
        print("keyproxy: --budget-tokens must be a positive number", file=sys.stderr)
        return 2
    if (args.budget_usd is None) != (args.prices is None):
        print("keyproxy: --budget-usd and --prices go together", file=sys.stderr)
        return 2
    prices = None
    if args.prices is not None:
        try:
            prices = json.loads(args.prices)
        except ValueError:
            prices = None
        if not isinstance(prices, dict) or not 0 < args.budget_usd < float("inf"):
            print("keyproxy: --budget-usd must be a positive amount and --prices a JSON object", file=sys.stderr)
            return 2
        for name in args.upstream_models:  # a model the run may call and nobody can price: the amount could not be kept
            why = price_problem(prices.get(name))
            if why:
                print(f"keyproxy: the price of {name} {why}: the run's dollars could not be counted, so it does not start", file=sys.stderr)
                return 2
    key = (os.environ.pop(route["secret"], "") or "").strip()
    if not key:
        print(f"keyproxy: {route['secret']} is not set: the key proxy holds no key and does not start", file=sys.stderr)
        return 2
    given = (args.meter, args.run, args.model, args.budget_tokens)
    meter = Meter(*given) if prices is None else MoneyMeter(*given, usd=args.budget_usd, prices=prices)
    if not meter.write():
        print("keyproxy: cannot write the meter file: the run's tokens could not be counted, so it does not start", file=sys.stderr)
        return 2
    try:
        server = KeyProxy((args.listen, args.port or route["port"]), route, key, args.cafile, egress,
                          upstream_models=args.upstream_models, pin=args.pin, meter=meter, web=args.web)
    except (OSError, ValueError) as e:
        print(f"keyproxy: cannot start: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    def stop(*_):
        meter.abandon()  # an answer still being read is recorded as unknown before the proxy exits
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    server.log(f"keyproxy: listening on port {server.server_address[1]}, forwarding {route['prefix']} to "
               f"{route['upstream']}" + (" through the egress proxy" if egress else ""))
    try:
        server.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
