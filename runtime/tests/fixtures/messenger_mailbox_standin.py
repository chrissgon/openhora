#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A stand-in messenger provider that listens and remembers its place, as the real ones do (runtime/tests/test_messaging_kept.py). The mailbox is the folder
STANDIN_DIR/box: a file `<nnn>.json` is one update, written there whole by the test. The provider writes each one, in the order of the names, as an update event and
then saves its place (STANDIN_DIR/place: the last name handed over), so a new start never gives it again. `again` in STANDIN_DIR/script.json is a list of
names it gives once more at every start, place or not (a provider that was killed before it saved). It looks at the box until its input ends, and goes on
for `linger` seconds after that. Every send is recorded in sent.jsonl (the chat and the message) and answered. No network.
"""
import json
import os
import sys
import threading
import time

PLATFORMS = ("chirp",)
CAPS = {"max_text": 4096, "buttons": True, "max_buttons": 6, "max_button_label": 40, "lists": False, "max_list_rows": 0, "url_buttons": True,
        "reply_context": True, "documents": False, "listen": True}
FOLDER = os.environ["STANDIN_DIR"]


def read(name, default):
    try:
        with open(os.path.join(FOLDER, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(name, value):
    path = os.path.join(FOLDER, name)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(path + ".part", path)


def main() -> int:
    if "capabilities" in sys.argv:
        print(json.dumps({**CAPS, **read("caps.json", {})}))
        return 0
    script, lock, ended = read("script.json", {}), threading.Lock(), threading.Event()

    def write(line):
        with lock:
            sys.stdout.write(json.dumps(line) + "\n")
            sys.stdout.flush()

    def give(name):
        write({"event": "update", "update": read(os.path.join("box", name), None)})

    def requests():
        count = 0
        for raw in sys.stdin:
            asked = json.loads(raw)
            with open(os.path.join(FOLDER, "sent.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"chat": asked.get("chat"), "message": asked.get("message")}) + "\n")
            count += 1
            write({"id": asked["id"], "ok": True, "message_id": f"m{os.getpid()}-{count}"})
        ended.set()

    save("pid", os.getpid())
    write({"event": "ready"})
    threading.Thread(target=requests, daemon=True).start()
    for name in script.get("again", []):
        give(name)
    until = None
    while until is None or time.monotonic() < until:
        if ended.is_set() and until is None:
            until = time.monotonic() + float(script.get("linger", 0))
        for name in sorted(n for n in os.listdir(os.path.join(FOLDER, "box")) if n.endswith(".json") and n > read("place", "")):
            give(name)
            save("place", name)
        time.sleep(0.02)
    return 0


if __name__ == "__main__":
    sys.exit(main())
