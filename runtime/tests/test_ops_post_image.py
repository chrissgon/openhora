"""The image of a post for a messaging card (package PB19; runtime/ops_post_image.py): `post_image` hands the bridge the bytes of the project's file, only for a granted
messaging sender, for an open publish decision, and only when the bytes still hash to the document's image.sha256. The world is test_publish_post.py's: a stand-in
publisher provider and a stand-in tree. Offline, no model, no network; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_post_image.py
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_publish_post import CONTENT, IMAGE, PNG, content_file, effect_doc, opened, world  # noqa: F401  (the post world of test_publish_post.py)

ops = st.load("ops")
ops_post_image = st.load("ops_post_image")
effect_publish = st.load("effect_publish")
operations = st.load("operations")
messaging_cards = st.load("messaging_cards")
SENDER = "telegram:830461975213"


def granted(world):
    accept(world["path"], {"messaging": ["read", "approve-effect-publish"]})


def asked(world, item, channel="messaging", sender=SENDER):
    return ops_post_image.post_image(world["path"], item["id"], channel=channel, sender=sender)


def test_the_image_is_the_projects_file_checked_against_the_documents_sha256(world):  # noqa: F811
    task, item = opened(world)
    granted(world)
    got = asked(world, item)
    sha = hashlib.sha256(PNG).hexdigest()
    assert got == {"name": f"post-{sha[:12]}.png", "kind": "document", "data": PNG, "size": len(PNG), "sha256": sha}
    assert sha == effect_doc(world, task)["image"]["sha256"] and ops_post_image.KIND == messaging_cards.effect_kind({"effect_word": "publish"})


def test_ac_12_an_image_changed_after_preparation_is_refused_and_no_bytes_are_returned(world):  # noqa: F811
    task, item = opened(world)
    granted(world)
    Path(world["path"], IMAGE).write_bytes(PNG + b"changed")
    with pytest.raises(ops.OpsError) as no:
        asked(world, item)
    assert str(no.value) == ops_post_image.CHANGED


def test_an_image_that_became_a_link_or_is_missing_is_refused(world, tmp_path):  # noqa: F811
    task, item = opened(world)
    granted(world)
    path = Path(world["path"], IMAGE)
    other = tmp_path / "elsewhere.png"
    other.write_bytes(PNG)
    path.unlink()
    path.symlink_to(other)
    with pytest.raises(ops.OpsError) as no:
        asked(world, item)
    assert str(no.value) == ops_post_image.MISSING
    path.unlink()
    with pytest.raises(ops.OpsError) as gone:
        asked(world, item)
    assert str(gone.value) == ops_post_image.MISSING


@pytest.mark.parametrize("channel", ["terminal", "page", "chat", "mcp", None])
def test_any_channel_but_messaging_is_refused(world, channel):  # noqa: F811
    task, item = opened(world)
    granted(world)
    with pytest.raises(ops.OpsError):
        asked(world, item, channel=channel)


def test_a_sender_without_the_grant_and_a_call_naming_no_sender_are_refused(world):  # noqa: F811
    task, item = opened(world)
    with pytest.raises(ops.OpsError):
        asked(world, item)      # nothing granted
    granted(world)
    with pytest.raises(ops.OpsError):
        asked(world, item, sender=None)
    accept(world["path"], {"messaging": ["read", "approve-effect-send"]})      # another word's grant
    with pytest.raises(ops.OpsError):
        asked(world, item)


def test_a_text_only_post_and_another_effect_word_are_not_a_post_with_an_image(world):  # noqa: F811
    Path(world["path"], CONTENT).write_text(content_file(image=None), encoding="utf-8")
    task, item = opened(world)
    granted(world)
    with pytest.raises(ops.OpsError) as no:
        asked(world, item)
    assert str(no.value) == ops_post_image.NOT_A_POST
    full = ops.pending(world["path"], item["id"])
    assert full["effect_on_cards"] is True and "effect_image_sha256" not in full, "a text-only post behaves as before"
    with pytest.raises(ops.OpsError):
        ops_post_image.post_image(world["path"], 99999, channel="messaging", sender=SENDER)      # no such decision


def test_the_pending_view_names_the_image(world):  # noqa: F811
    task, item = opened(world)
    full = ops.pending(world["path"], item["id"])
    assert full["effect_on_cards"] is True and full["effect_image_sha256"] == hashlib.sha256(PNG).hexdigest()


def test_card_image_and_on_cards_agree_and_a_bad_sha_fails_closed(world):  # noqa: F811
    task, item = opened(world)
    doc = effect_doc(world, task)
    assert effect_publish.on_cards(doc) is True and effect_publish.card_image(doc) == doc["image"]["sha256"]
    bad = dict(doc, image=dict(doc["image"], sha256="nothex"))
    for answer in (effect_publish.on_cards, effect_publish.card_image):
        with pytest.raises(effect_publish.effects.EffectError):
            answer(bad)      # effect_facts catches it: the decision is then not on a card and names no image
    text_only = dict(doc, image=None)
    assert effect_publish.on_cards(text_only) is True and effect_publish.card_image(text_only) is None
    reply = {"effect": "publish"}      # the reply's document has no `operation`
    assert effect_publish.card_image(reply) is None


def test_read_image_returns_the_bytes_only_when_they_hash_to_the_given_sha256(world):  # noqa: F811
    sha = hashlib.sha256(PNG).hexdigest()
    got = ops_post_image.read_image(world["path"], IMAGE, sha, "image.png")
    assert got["data"] == PNG and got["kind"] == "document" and got["name"] == f"post-{sha[:12]}.png"
    with pytest.raises(ops.OpsError):
        ops_post_image.read_image(world["path"], IMAGE, "0" * 64, "image.png")
    with pytest.raises(ops.OpsError):
        ops_post_image.read_image(world["path"], "docs/assets/none.png", sha, "image.png")
    with pytest.raises(ops.OpsError):
        ops_post_image.read_image(world["path"], "../escape.png", sha, "image.png")


def test_the_helpers_are_not_rows_of_the_table_of_operations():
    names = {row["call"] for row in operations.OPERATIONS} if hasattr(operations, "OPERATIONS") else set()
    assert "post_image" not in names and "read_image" not in names
    assert callable(ops.post_image) and callable(ops.read_image)


def test_the_module_prints_its_text_on_help_and_exits_2_otherwise():
    script = str(st.RUNTIME / "ops_post_image.py")
    helped = subprocess.run([sys.executable, script, "--help"], capture_output=True, text=True, env={**os.environ})
    assert helped.returncode == 0 and "image of a post" in helped.stdout
    other = subprocess.run([sys.executable, script], capture_output=True, text=True, env={**os.environ})
    assert other.returncode == 2 and "image of a post" in other.stderr
