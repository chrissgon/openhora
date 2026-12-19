#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The image of a post for a messaging card (package PB19): the bytes of the image a publish card is for, checked against the effect document's sha256, and nothing else.

`post_image(project, pending_id, channel=None, sender=None)` and `read_image(project_dir, source, sha256, name)` are public helpers of the operations layer, not rows of the table of
operations: only the messaging bridge calls `post_image` (runtime/messaging_post_image.py), as the channel `messaging` and as the sender the card is for. `post_image` answers
`{"name", "kind": "document", "data", "size", "sha256"}` for the open publish decision `pending_id`, and refuses (core.OpsError, code 1) unless all of these hold:

  - the channel is `messaging`, and the sender's profile covers `approve` for a publish effect (the check the approval itself makes);
  - the decision is open, an effect, and the effect of a gate whose word is `publish` of a step task;
  - its document (read by the hash the decision carries) is a post that publish_document.check accepts, with an image;
  - the image's file in the project is a regular file, with no link on the way, at most publish_document.IMAGE_MAX bytes, and it still hashes to the document's image.sha256.

The grant `approve-effect-publish` is the consent for the image to pass through the messaging provider's servers (decision of 2026-12-18: its text says so). It writes nothing, sends nothing
and logs nothing. The approval stays a decision of the hash of the exact post, which covers the image: the file is sent first so that the bytes the person receives are the bytes the hash covers.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import effect_send  # noqa: E402
import effects  # noqa: E402
import ops_actor  # noqa: E402
import ops_core as core  # noqa: E402
import ops_grants  # noqa: E402
import ops_step_effects  # noqa: E402
import publish_document  # noqa: E402

CHANNEL = "messaging"
KIND = "effect:" + publish_document.WORD      # = messaging_cards.effect_kind({"effect_word": "publish"}) (a test compares)
NAME = "post-{sha12}.{ext}"
NOT_A_POST = "this decision is not a post with an image"
MISSING = "the post's image is missing, is a link or is not a regular file of the project"
CHANGED = "the post's image is not the one it was prepared with: approve it in the terminal or on the page once it is prepared again"


def read_image(project_dir: str, source: str, sha256: str, name: str) -> dict:
    """{"name": NAME, "kind": "document", "data", "size", "sha256"} of the project's file `source`, only when its bytes hash to `sha256`
    (core.OpsError MISSING or CHANGED otherwise). Read with effect_send.read_project_file (no link on the way), at most publish_document.IMAGE_MAX.
    `name` is the image's name in the document (`image.<ext>`): its extension names the file. Reused by PB29's hand-over."""
    try:
        data = effect_send.read_project_file(project_dir, source, publish_document.IMAGE_MAX)
    except (OSError, ValueError):
        raise core.OpsError(MISSING, 1) from None
    found = hashlib.sha256(data).hexdigest()
    if not data or found != sha256:
        raise core.OpsError(CHANGED, 1)
    ext = name.rsplit(".", 1)[-1] if isinstance(name, str) and "." in name else "bin"
    return {"name": NAME.format(sha12=found[:12], ext=ext), "kind": "document", "data": data, "size": len(data), "sha256": found}


def post_image(project: str, pending_id, channel=None, sender=None) -> dict:
    """The image of the open publish decision `pending_id` for a messaging sender (read_image's answer). Refuses (core.OpsError, code 1) unless:
    the channel is messaging; ops_actor.guard(ctx, "approve", channel, sender, kind=KIND) passes; the decision is open and an effect;
    ops_step_effects.step_effect_of(ctx, item) is not None and its gate's word is publish_document.WORD (any step kind: publish-post today,
    PB22's prepare-week tomorrow); ops_grants.effect_document(ctx, item) (read by the decision's own hash) is a document publish_document.check
    accepts, with operation "post" and an image; and read_image accepts the file."""
    if channel != CHANNEL:
        raise core.OpsError("the image of a post is for a messaging app only", 1)
    ctx = core.context(project)
    ops_actor.guard(ctx, "approve", channel, sender, kind=KIND)
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    if item.get("status") != "open" or item.get("kind") != "effect":
        raise core.OpsError(NOT_A_POST, 1)
    found = ops_step_effects.step_effect_of(ctx, item)
    if found is None or found[2].word != publish_document.WORD:
        raise core.OpsError(NOT_A_POST, 1)
    doc = ops_grants.effect_document(ctx, item)
    try:
        publish_document.check(doc)
    except (effects.EffectError, ValueError):
        raise core.OpsError(NOT_A_POST, 1) from None
    image = doc.get("image")
    if doc.get("operation") != publish_document.OPERATION or not isinstance(image, dict):
        raise core.OpsError(NOT_A_POST, 1)
    return read_image(ctx["cfg"]["project"], image["source"], image["sha256"], image["name"])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
