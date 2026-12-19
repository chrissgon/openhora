#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The messaging bridge's part of a post with an image (package PB19): the image, sent as a file of its own before the post's card, and confirmed by the provider in that chat.

`send(bridge, project, item, chat, settings)` is called by `Bridge._send_card` for the card of a publish effect whose decision names the image it must deliver first
(`effect_image_sha256`, from runtime/effect_publish.py `card_image`), before the card is built for sending. It answers:

  {"state": "sent", "sha256"}   the provider confirmed the file in that chat (`document_failed is False`): the card may offer its approval, and is recorded with that sha256
  {"state": "failed", ...}      the app cannot be sent a file, the operations layer refused the image, the bytes are not the decision's image, the file is larger than the app takes,
                                or the provider did not confirm it (a provider that cannot tell is a failure): the card is built with no approval and says the post is approved on the page
  None                          the platform deferred the send: nothing is recorded and the card is tried again

The operations layer decides which file is the image (runtime/ops_post_image.py `post_image`: the sender's right, the decision, the hash of the file in the project); this module asks for it
through `bridge.ops`, checks the bytes against the decision's own sha256 again, sends them as kind `document` (never a photo: the bytes the person receives are the bytes the hash covers), and
says one sentence. It reads no store, no file and no credential, and logs no name, no path and no byte.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import attachments  # noqa: E402
import messaging_file  # noqa: E402
import messaging_provider as provider  # noqa: E402

KEY = "POST_IMAGE"
FAILED = {"state": "failed", "sha256": None}
SHA256 = re.compile(r"[0-9a-f]{64}")


def applies(item: dict) -> bool:
    """A card whose decision says the whole effect fits on a card AND names the image it must deliver first (`effect_image_sha256`, 64 hex)."""
    sha = item.get("effect_image_sha256")
    return item.get("kind") == "effect" and item.get("effect_on_cards") is True and isinstance(sha, str) and SHA256.fullmatch(sha) is not None


def send_image(bridge, project: dict, chat: str, got: dict, settings: dict, expected_sha256: str, key: str = KEY) -> dict:
    """Send `got` ({"name", "data", ...}) to `chat` as a DOCUMENT: {"state": "sent", "sha256"} only when the provider confirmed it
    (`document_failed is False`) and the id of its message; {"state": "deferred", "sha256": None} when the platform deferred; FAILED otherwise. `key` is the phrase that
    captions the file (PB19's own by default; PB29's hand-over gives its own). Reused by PB29."""
    limits = messaging_file.limits(bridge.messenger.capabilities())
    if limits is None:
        bridge.log("this app cannot be sent a file: the post is approved on the page")
        return dict(FAILED)
    data = got.get("data") if isinstance(got, dict) else None
    if not isinstance(data, (bytes, bytearray)) or not data:
        return dict(FAILED)
    sha = hashlib.sha256(bytes(data)).hexdigest()
    if sha != expected_sha256 or sha != got.get("sha256"):
        bridge.log("the image of a post is not the one its decision names: nothing was sent")
        return dict(FAILED)
    if len(data) > limits["max_bytes"]:
        bridge.log("the image of a post is larger than this app takes")
        return dict(FAILED)
    text = bridge.t(key, project=project, size=attachments.size_text(len(data), settings), sha12=sha[:12])
    message = {"text": text, "actions": [], "link": None, "document": None}
    try:
        sent = bridge.deliver_file(chat, message, {"name": got["name"], "kind": "document", "data": bytes(data)})
    except provider.MessengerError as e:
        if e.kind == "deferred":
            return {"state": "deferred", "sha256": None}
        bridge.log(f"the image of a post could not be sent ({e.kind})")
        if e.kind == "not-configured":
            raise
        return dict(FAILED)
    if getattr(sent, "document_failed", True) is not False:      # a provider that cannot tell is a failure: the card is then not approvable
        bridge.log("the image of a post was not delivered: its card has no approval")
        return dict(FAILED)
    return {"state": "sent", "sha256": sha, "message_id": str(sent) if sent else None}      # PB29: the id of the file's message, for the ledger of a hand-over


def send(bridge, project: dict, item: dict, chat: str, settings: dict):
    """The image of the publish decision `item` to `chat`, before its card: send_image's answer, or None when the platform deferred
    (bridge.defer is called, nothing is recorded, the card is tried again)."""
    try:
        got = bridge.ops.post_image(project["path"], item["id"], channel="messaging", sender=bridge.key(chat))
    except bridge.ops.OpsError as e:
        bridge.log(f"the image of a post was refused ({getattr(e, 'code', 1)})")
        return dict(FAILED)
    answer = send_image(bridge, project, chat, got, settings, item["effect_image_sha256"])
    if answer["state"] == "deferred":
        bridge.defer(project, item, chat)
        return None
    return answer


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
