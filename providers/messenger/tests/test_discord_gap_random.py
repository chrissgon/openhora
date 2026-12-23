"""Random orders of start, drop, fresh Identify, live message, send, look, crash and stop over the real Listener, Places and StopBridge (DISCORD-GAP): nobody is told
"send it again" when the newest thing they wrote was served. Seeded, one chat, no thread, no sleep, no network.
Run: uv run --with pytest==9.1.1 pytest providers/messenger/tests/test_discord_gap_random.py"""
from __future__ import annotations

import random
import sys
import types
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3] / "runtime" / "tests")]
import test_discord_gap as gap  # noqa: E402
import test_messaging_stop as stops  # noqa: E402

kit, discord, providers = gap.kit, gap.discord, stops.providers
EVENTS = ["person", "look"] * 4 + ["take", "fresh", "drop", "card"] * 2 + ["tick", "crash", "leave"]


class Life(stops.World):
    def __init__(self, base, seed):
        base.mkdir()
        super().__init__(base)
        self.rng, self.clock, self.ops.senders, self.meanwhile, self.told = random.Random(seed), 0, [gap.USER], None, 0
        self.front, self.served, self.lines, self.wrong = gap.Dated(), [-1], [], []      # `served`: ids
        self.front.routes[2] = (*self.front.routes[2][:2], [lambda _, body: self.write(gap.bot, body["content"])])
        self.front.routes[-1] = (*self.front.routes[-1][:2], [lambda *a: self.rng.choice([gap.Dated.page(self.front, *a)] * 3 + [kit.http_error(500)])])
        self.crash()

    def write(self, who, text):
        self.clock += self.rng.choice([1, 5, 600])
        self.lines.append(text)
        if text == stops.STOPPED:      # the claim of this file; kept, not raised: the bridge catches what a send raises
            self.told += 1
            self.wrong += [] if any(int(m["id"]) > max(self.served) for m in self.front.history if m["author"]["id"] == gap.USER) else [list(self.lines)]
        self.front.history.append({**who(self.clock), "content": text})
        return self.front.history[-1]

    def crash(self):      # the process is gone with what it held, and a new one starts
        self.up, session, run = False, providers.ListenSession(None, "discord", None, None), types.SimpleNamespace(stale=False)
        sink = types.SimpleNamespace(write=lambda data: session.take(run, data[:-1]), flush=lambda: None)
        transport = types.SimpleNamespace(connect=lambda _: kit.Conn(kit.hello(), kit.ready(), discord.Closed(None)))
        self.li = discord.Listener(kit.TOKEN, api=discord.Api(kit.TOKEN), transport=transport, out=discord.Out(sink), stdin=None, pause=lambda _: False, log=self.log.append)
        found, self.li.missed_in = self.li.missed_in, lambda *a: (found(*a), self.meanwhile and getattr(self, self.meanwhile)())[0]      # another thread, before the look takes the lock
        self.chat.session, self.chat.send = session, lambda chat, m: providers.Sent(self.li.send(chat, {**m, "actions": [], "link": None, "document": None}, [0]))
        self.bridge = self.start()

    def fresh(self):
        self.clock, self.up = self.clock + 60, True
        self.front.date = gap.NOW + self.clock
        self.li.connection(False)

    def drop(self):
        self.up = False

    def person(self):
        made = self.write(gap.message, f"m{len(self.lines)}")
        if self.up:
            self.li.apply(kit.Conn(), self.li.gateway.on_payload({"op": 0, "t": "MESSAGE_CREATE", "s": 9, "d": made}))
            self.rng.random() < .7 and self.take()

    def take(self):
        while self.chat.session.inbox:
            self.bridge.handle(self.chat.session.inbox.popleft())

    def serve(self, update):
        self.served += [int(m["id"]) for m in self.front.history if m["content"] == update["text"]]      # none for a mark
        self.rng.random() < .5 and self.card()

    def tick(self):
        self.chat.session.generation and self.bridge.tick()

    def card(self):
        self.chat.session.generation and self.chat.send(gap.USER, {"text": "a card"})

    def look(self):
        ends = [self.li.looks.get() for _ in range(self.li.looks.qsize())]
        self.meanwhile = self.rng.choice([None, "person", "fresh", "card", "tick", "drop"])
        ends and self.li.look(ends[-1])
        self.meanwhile = None

    def leave(self):      # a stop with a message left, then one sent while the platform is off
        self.person()
        self.bridge.finish()
        self.crash()
        self.person()
        self.fresh()


def test_nobody_is_told_to_send_again_what_was_served(tmp_path, monkeypatch):
    told, bridge = 0, stops.stop_module.bridge.Bridge
    monkeypatch.setattr(discord.os, "fsync", lambda _: None)
    monkeypatch.setattr(bridge, "tick", lambda _: None)
    for seed in range(300):
        monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / str(seed) / "state"))
        life = Life(tmp_path / str(seed), seed)
        monkeypatch.setattr(bridge, "handle", lambda _, update: life.serve(update))
        monkeypatch.setattr(discord, "OPENER", life.front)
        for event in ["fresh", *life.rng.choices(EVENTS, k=40)]:
            getattr(life, event)()
        assert not life.wrong, f"seed {seed}"
        told += life.told
    assert told > 100      # the sentence is said, so the claim is looked at
