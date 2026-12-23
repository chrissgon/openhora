#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A whole bridge over the mailbox stand-in, and the operations stand-in it and the in-process tests of runtime/tests/test_messaging_kept.py share.

Usage: messaging_kept_driver.py <folder>      (the folder holds bench/ with the provider, shop/, state/ and standin/)

`say` records `start` and `end` in <folder>/said.jsonl; a line that begins with "slow" waits for <folder>/release. While <folder>/block exists, `pending` waits
(it holds the bridge's main thread). `stop_runs` adds a line to <folder>/stops.jsonl. SIGTERM stops as runtime/messaging.py's own handler does. No network.
"""
import json
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import messaging  # noqa: E402
import messaging_provider as providers  # noqa: E402
import operations  # noqa: E402

SENDER = "830461975213"
POLICY = ["read", "talk", "answer", "release", "reject-cancel", "approve-plans"]


class Ops:
    """The operations layer as far as the bridge reads it. `base` None (in process): nothing is written and nothing waits."""
    OpsError = type("OpsError", (Exception,), {"code": 1})
    operations = operations

    def __init__(self, base=None, platform="chirp", data="data"):
        self.base, self.platform, self.data = base, platform, data
        self.senders, self.accepted, self.broken = [SENDER], True, False
        self.items, self.calls, self.on_say, self.typed = {}, [], None, {}
        self.paused, self.lists, self.where = set(), {}, []      # by project folder name: not accepted, its own senders; where each call ran

    def record(self, name, value):
        if self.base:
            with open(os.path.join(self.base, name), "a", encoding="utf-8") as f:
                f.write(json.dumps(value) + "\n")

    def wait_while(self, condition):
        while condition():
            time.sleep(0.02)

    def config(self, project):
        if self.broken:
            raise self.OpsError("runtime.json cannot be read")
        name = os.path.basename(project)
        return {"path": project, "sha256": "a" * 64, "accepted": self.accepted and name not in self.paused, "data_dir": self.data,
                "messaging": {"senders": {self.platform: list(self.lists.get(name, self.senders))}, "notices": "text", "page_url": None}, "channels": {"messaging": POLICY}}

    def pending(self, project, pending_id=None, **more):
        if pending_id is not None:
            return dict(self.items[pending_id])
        if self.base and os.path.exists(os.path.join(self.base, "block")):
            self.record("blocked.jsonl", 1)
            self.wait_while(lambda: os.path.exists(os.path.join(self.base, "block")))
        return {"pending": [dict(i) for i in self.items.values() if i["status"] == "open"]}

    def say(self, project, text=None, **more):
        self.calls.append(("say", text))
        self.where.append(os.path.basename(project))
        self.record("said.jsonl", {"start": text})
        if self.on_say is not None:
            self.on_say(text)
        if self.base and text.startswith("slow"):
            self.wait_while(lambda: not os.path.exists(os.path.join(self.base, "release")))
        self.record("said.jsonl", {"end": text})
        typed = self.typed.get(text) or ("/" + text if text.split()[0] in ("release", "reject") else None)
        if typed:      # a decision said in words: the layer hands back the typed line it stands for
            return {"reply": None, "typed": typed}
        return {"reply": "Noted: " + text, "request_id": 1, "pending_id": None, "ran": True, "queued": False}

    def act(self, project, name, more):
        self.where.append(os.path.basename(project))
        self.calls.append((name, more.get("pending_id")))
        return {}

    def approve(self, project, **more):
        return self.act(project, "approve", more)

    def reject(self, project, **more):
        return self.act(project, "reject", more)

    def release(self, project, **more):
        return self.act(project, "release", more)

    def stop_runs(self):
        self.record("stops.jsonl", 1)
        return {}


def main():
    base = sys.argv[1]

    def on_signal(_signum, _frame):
        if not getattr(on_signal, "seen", False):
            on_signal.seen = True
            raise messaging.Stop()

    signal.signal(signal.SIGTERM, on_signal)
    messenger = providers.Messenger("chirp", root=os.path.join(base, "bench"))
    return messaging.serve([os.path.join(base, "shop")], "chirp", notice_every=3600, ops_module=Ops(base, data=os.path.join(base, "data")),
                           messenger=messenger, state_dir=os.path.join(base, "state"))


if __name__ == "__main__":
    sys.exit(main())
