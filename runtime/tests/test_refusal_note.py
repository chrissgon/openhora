"""Tests of why a post or a pull request was refused, said in the person's language (runtime/refusal_note.py; package REFUSAL-NOTE, #1391): the reason is
kept with its phrase and values beside the English sentence, the terminal and the page's data say it whole, a text stored before is shown as it is, and no
hash an approval is bound to moves. Offline; the publisher and the code provider are stand-ins.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_refusal_note.py
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

import standin_tree as st
from test_effects import TAGS, gate_project, provider_calls, shown_gate, tree  # noqa: F401  (a fixture)
from test_publish_post import CONTENT, IMAGE, add, approve, content_file, fire, opened, run_task, world  # noqa: F401  (a fixture)

cards = st.load("messaging_cards")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_steps = st.load("ops_steps")
ops_task_run = st.load("ops_task_run")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")
steps = st.load("steps")

PT, EN = {"language": "pt-BR"}, {"language": "en"}
HIDDEN = "Pay" + TAGS
KEY = "sk-" + "ant-" + "api03-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"
NEAR = ["HIDDEN_CHARACTERS_NEAR", {"words": "Pay"}]


def speak(path, tag, **more):
    """Set the project's language (and more of its configuration) and accept it."""
    config = Path(path) / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "language": tag, **more}))
    read = ops.config(path)
    ops.accept_config(path, read["sha256"], widen=read["widening_sha256"])


def write(world, **values):
    (Path(world["path"]) / CONTENT).write_text(content_file(**values), encoding="utf-8")


def row_of(path, task):
    ctx = ops_core.context(path)
    return ctx["store"].task_get(ctx["conn"], task)


def status_note(path, task, channel=None):
    return next(t["note"] for r in ops.status(path, channel=channel)["requests"] for t in r["tasks"] if t["id"] == task)


def said(key, cfg, **fields):
    return phrases.text(key, cfg, **fields)


# --- a post -----------------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", [PT, EN])
@pytest.mark.parametrize("where", ["text", "comment"])
def test_a_refused_post_says_why_whole_in_the_language_of_the_person(world, cfg, where):
    speak(world["path"], cfg["language"])
    write(world, **{where: HIDDEN})
    task = add(world)
    out = run_task(world, task)
    row, want = row_of(world["path"], task), said("HIDDEN_CHARACTERS_NEAR", cfg, words="Pay")
    assert row["note"] == "prepare: content_refused post -- " + said("HIDDEN_CHARACTERS_NEAR", EN, words="Pay") and '"Pay"' in want
    assert row["step_state"]["failure"]["said"] == NEAR and "said" not in json.dumps(out)
    assert [ops.task(world["path"], task, channel=c)["task"]["note"] for c in ("terminal", "page", "chat")] == [want] * 3
    assert status_note(world["path"], task) == want
    assert ops.task(world["path"], task, channel="messaging", sender="telegram:830461975213")["task"]["note"] == want
    for channel in (None, "mcp"):
        assert ops.task(world["path"], task, channel=channel)["task"]["note"] == row["note"]


REASONS = {"a key": (dict(text=f"The key: {KEY}"), "REFUSED_POST_SECRET"), "a mark": (dict(status="blocked"), "REFUSED_POST_BLOCKED")}


@pytest.mark.parametrize("name", REASONS)
def test_the_other_reasons_of_a_post_have_their_phrase_and_a_key_is_in_no_record(world, name):
    speak(world["path"], "pt-BR")
    values, key = REASONS[name]
    write(world, **values)
    task = add(world)
    run_task(world, task)
    row = row_of(world["path"], task)
    assert row["step_state"]["failure"]["said"] == [key, {}] and KEY not in json.dumps(row, default=str)
    assert status_note(world["path"], task) == said(key, PT)


def test_a_post_or_an_image_that_is_not_there_and_a_post_already_published_have_their_phrase(world):
    speak(world["path"], "pt-BR")
    first, second = add(world), add(world)
    approve(world, opened(world)[1])
    fire(world)
    run_task(world, first)
    assert status_note(world["path"], first) == said("REFUSED_POST_PUBLISHED", PT)
    (Path(world["path"]) / CONTENT).unlink()
    run_task(world, second)
    assert status_note(world["path"], second) == said("REFUSED_POST_MISSING", PT)


def test_a_post_whose_image_is_gone_or_changed_while_it_was_prepared_has_its_phrase(world, monkeypatch):
    speak(world["path"], "pt-BR")
    post, real = st.load("step_publish_post"), st.load("step_publish_post")._read
    for key, image in (("REFUSED_POST_IMAGE_CHANGED", lambda *a: b"another"), ("REFUSED_POST_IMAGE_MISSING", lambda ctx, rel, *rest: real(ctx, "docs/assets/gone.png", *rest))):
        monkeypatch.setattr(post, "_read", lambda ctx, rel, limit, field, what, image=image: (image if what == "image" else real)(ctx, rel, limit, field, what))
        task = add(world)
        run_task(world, task)
        assert status_note(world["path"], task) == said(key, PT)


@pytest.mark.parametrize("where", ["text", "comment"])
@pytest.mark.parametrize("control", ["\x07", "\x7f", "\x1b"])
def test_an_ordinary_control_character_is_one_nobody_can_see_too(world, where, control):
    speak(world["path"], "pt-BR")
    write(world, **{where: f"Pay{control} now"})
    task = add(world)
    run_task(world, task)
    assert status_note(world["path"], task) == said("HIDDEN_CHARACTERS_NEAR", PT, words="Pay now")


@pytest.mark.parametrize("why", ["an image that is not there", "a text that is too long"])
def test_a_post_the_publishing_skill_does_not_accept_has_its_phrase_and_no_command(world, why):
    speak(world["path"], "pt-BR")
    if why == "a text that is too long":
        write(world, text="word " * 4000)
    else:
        (Path(world["path"]) / IMAGE).unlink()
    task = add(world)
    assert run_task(world, task)["code"] == "payload_refused"
    assert status_note(world["path"], task) == said("REFUSED_POST_NOT_ACCEPTED", PT)


def test_the_page_reads_a_task_and_the_state_in_the_language_of_its_profile(world):
    speak(world["path"], "en", policies={"mine": {"groups": ["read"], "sentence_language": "pt-BR"}}, channels={"page": "mine"})
    write(world, text=HIDDEN)
    task = add(world)
    run_task(world, task)
    note = lambda channel: ops.task(world["path"], task, channel=channel)["task"]["note"]  # noqa: E731
    assert (note("page"), note("terminal")) == tuple(said("HIDDEN_CHARACTERS_NEAR", cfg, words="Pay") for cfg in (PT, EN))
    with phrases.scope("pt-BR"):      # a line of the conversation: the language of the one who is answered
        assert note("chat") == note("page")
    assert [status_note(world["path"], task, channel) for channel in (None, "terminal", "page")] == [note("terminal"), note("terminal"), note("page")]
    stuck = lambda channel: ops.progress(world["path"], channel=channel)  # noqa: E731
    for channel in ("terminal", "page"):
        assert stuck(channel)["progress"]["stuck"][0]["note"] == note(channel) and note(channel) in stuck(channel)["text"]


def test_a_hidden_character_beside_a_key_says_no_word_of_the_text(world):
    write(world, text=HIDDEN, comment=f"The \u200bkey: {KEY[:12]}\u200b{KEY[12:]}")
    task = add(world)
    run_task(world, task)
    row = row_of(world["path"], task)
    assert row["step_state"]["failure"]["said"] == ["HIDDEN_CHARACTERS", {}] and KEY not in json.dumps(row) and "Pay" not in json.dumps(row["step_state"])


def test_the_reason_is_gone_once_the_post_is_right(world):
    speak(world["path"], "pt-BR")
    write(world, text=HIDDEN)
    task = add(world)
    run_task(world, task)
    write(world)
    ops.retry(world["path"], task)
    assert ops_steps.run_step(world["path"], task)["task_state"] == "waiting"
    assert row_of(world["path"], task)["step_state"]["failure"] is None and status_note(world["path"], task) is None


def failed(**record):
    record = {"step": "prepare", "code": "content_refused", "field": "post", "provider": "", "next": said("HIDDEN_CHARACTERS_NEAR", EN, words="Pay"), "said": NEAR, **record}
    return {"state": "failed", "note": "prepare: content_refused post -- " + said("HIDDEN_CHARACTERS_NEAR", EN, words="Pay"), "step_state": {"failure": record}}


def test_only_a_note_that_is_the_one_its_record_makes_is_said():
    row = failed()
    assert refusal_note.note(row, PT) == said("HIDDEN_CHARACTERS_NEAR", PT, words="Pay")
    old = copy.deepcopy(row)
    del old["step_state"]["failure"]["said"]
    for other in (old, {**row, "note": "stopped by a signal"}, {**row, "state": "blocked"}, {**row, "step_state": None}, {**row, "step_state": {"failure": None}},
                  failed(next="another"), failed(code=None), {**row, "note": None}):
        assert refusal_note.note(other, PT) == other["note"]


@pytest.mark.parametrize("bad", [None, "HIDDEN_CHARACTERS", [], ["HIDDEN_CHARACTERS"], ["HIDDEN_CHARACTERS", {"words": "a"}], ["HIDDEN_CHARACTERS_NEAR", {}],
                                 ["HIDDEN_CHARACTERS_NEAR", {"words": "a", "x": "b"}], ["HIDDEN_CHARACTERS_NEAR", {"words": ["a"]}], ["HIDDEN_CHARACTERS_NEAR", {"words": 3}],
                                 ["HIDDEN_CHARACTERS_NEAR", {"words": ""}], ["HIDDEN_CHARACTERS_NEAR", {"words": "a" * 61}], ["HIDDEN_CHARACTERS_NEAR", {"words": "a\nb"}],
                                 ["HIDDEN_CHARACTERS_NEAR", {"words": "a\u202eb"}], ["HIDDEN_CHARACTERS_NEAR", {"words": "a\u2028b"}], ["HIDDEN_CHARACTERS_NEAR", {"words": "a\u3164b"}], ["QUEUED", {}], [["HIDDEN_CHARACTERS"], {}],
                                 ["REFUSED_PR_BRANCHES", {}]])
def test_a_record_that_is_not_in_its_form_is_never_said(bad):
    row = failed(said=bad)
    assert refusal_note.note(row, PT) == row["note"]
    assert "said" not in steps.failure_record("prepare", steps.StepFailure("content_refused"), "")


def test_a_value_is_drawn_as_text_and_never_read_as_a_template():
    row = failed(said=["HIDDEN_CHARACTERS_NEAR", {"words": "{words} {0.__class__}"}])
    assert '"{words} {0.__class__}"' in refusal_note.note(row, PT)


# --- a pull request ---------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", [PT, EN])
@pytest.mark.parametrize("where", ["title", "body"])
def test_a_refused_pull_request_says_why_in_the_language_of_the_person_and_never_effect(tree, cfg, where):  # noqa: F811
    case = gate_project(tree, gate=shown_gate(tree, **{where: HIDDEN}))
    speak(case["path"], cfg["language"])
    number = case["item"]["id"]
    stored = ops.pending(case["path"], number)
    lead = "The pull request was not opened: " + said("REFUSED_PR_HIDDEN_NEAR", EN, words="Pay") + "\n\n"
    want = said("REFUSED_PR_NOT_OPENED", cfg) + " " + said("REFUSED_PR_HIDDEN_NEAR", cfg, words="Pay") + "\n\n"
    assert stored["body"].startswith(lead) and stored["payload"]["effect"] == {"opened": False, "why": lead[len("The pull request was not opened: "):-3], "said": ["REFUSED_PR_HIDDEN_NEAR", {"words": "Pay"}]}
    for channel in ("terminal", "page", "chat"):
        shown = ops.pending(case["path"], number, channel=channel)
        assert shown["body"] == want + stored["body"][len(lead):] and {**shown, "body": 0} == {**stored, "body": 0}
        listed = [p for p in ops.task(case["path"], stored["task_id"], channel=channel)["pending"] if p["id"] == number]
        assert listed[0]["body"] == shown["body"]
    assert ops.pending(case["path"], number, channel="messaging", sender="telegram:830461975213")["body"] == want + stored["body"][len(lead):]
    assert ops.pending(case["path"], number, channel="mcp")["body"] == stored["body"]
    assert "effect" not in want.lower() and "efeito" not in want.lower()


def test_the_page_reads_a_refused_pull_request_in_the_language_of_its_profile(tree):  # noqa: F811
    case = gate_project(tree, gate=shown_gate(tree, HIDDEN))
    speak(case["path"], "en", policies={"mine": {"groups": ["read"], "sentence_language": "pt-BR"}}, channels={"page": "mine"})
    for channel, cfg in (("page", PT), ("terminal", EN)):
        assert ops.pending(case["path"], case["item"]["id"], channel=channel)["body"].startswith(said("REFUSED_PR_NOT_OPENED", cfg))


def test_no_hash_moves_for_a_refused_pull_request_whatever_the_language_of_the_one_who_is_served(tree):  # noqa: F811
    case = gate_project(tree, gate=shown_gate(tree, HIDDEN))
    speak(case["path"], "pt-BR")
    number, hashes = case["item"]["id"], set()
    for tag in (None, "en", "pt-BR"):
        with phrases.scope(tag):      # the bridge reads with no channel, inside the scope of the sender it serves
            hashes.add(cards.content_sha256(ops.pending(case["path"], number)))
    assert len(hashes) == 1
    assert [ops.pending(case["path"], number, channel=c)["payload_sha256"] for c in (None, "terminal", "page")] == [None] * 3 and provider_calls(tree) == []


def test_no_hash_moves_for_an_open_pull_request_and_it_is_approved_with_it(tree):  # noqa: F811
    case = gate_project(tree)
    speak(case["path"], "pt-BR")
    item = case["item"]
    digest = hashlib.sha256(Path(item["payload"]["effect_file"]).read_bytes()).hexdigest()
    seen = [ops.pending(case["path"], item["id"], channel=c) for c in (None, "terminal", "page")]
    assert {s["payload_sha256"] for s in seen} == {digest} == {cards.content_sha256(s) for s in seen} and {s["body"] for s in seen} == {item["body"]}
    assert "said" not in json.dumps([item["payload"], json.loads(Path(item["payload"]["effect_file"]).read_text())])
    assert ops.approve(case["path"], item["id"], digest, channel="page")["task_state"] == "done"


PARSED = {"repository": "example-org/web", "base": "main", "head": "wb/request-1", "title": "T", "body": "B"}
FOUND = {"recovered": True, "payload_sha256": "0" * 64}
CHANGED = {"files": [], "removed": [], "blocked": False}


@pytest.mark.parametrize("key,effect,parsed,found,made,current", [
    ("REFUSED_GATE_NO_KIND", "push", PARSED, FOUND, {}, None),
    ("REFUSED_PR_TEXT_MISSING", "create", None, {"recovered": False, "why": "no file"}, {}, None),
    ("REFUSED_PR_TEXT_LACKS", "create", None, FOUND, {}, None),
    ("REFUSED_PR_TEXT_FORM", "create", {**PARSED, "body": ""}, FOUND, {}, None),
    ("REFUSED_PR_BRANCHES", "create", {**PARSED, "base": "develop"}, FOUND, {}, None),
    ("REFUSED_PR_HIDDEN_NEAR", "create", {**PARSED, "title": HIDDEN}, FOUND, {}, None),
    ("REFUSED_PR_HIDDEN", "create", {**PARSED, "title": "1\u200b2"}, FOUND, {}, None),
    ("REFUSED_PR_CHANGES_BLOCKED", "create", PARSED, FOUND, {"blocked": True}, None),
    ("REFUSED_PR_CHANGES_UNREAD", "create", PARSED, FOUND, {"file": "gone.json"}, None),
    ("REFUSED_PR_CHANGES_UNREAD", "create", PARSED, FOUND, {"error": "the change set could not be computed"}, None),
    ("REFUSED_PR_CHANGES_UNREAD", "create", PARSED, FOUND, {"error": "the change set could not be computed"}, {**CHANGED, "files": [{"path": "a"}]}),
    ("REFUSED_PR_NO_CHANGES", "create", PARSED, FOUND, {}, CHANGED),
    ("REFUSED_PR_NOT_SET_UP", "create", PARSED, FOUND, {}, None)])
def test_each_reason_found_at_the_gate_is_kept_with_its_own_phrase(tmp_path, key, effect, parsed, found, made, current):
    ctx = {"cfg": {"code": None if key == "REFUSED_PR_NOT_SET_UP" else {"provider": "github", "repo": "example-org/web", "base": "main", "branch_prefix": "wb/"}},
           "store": type("Store", (), {"BODY_MAX": 65536})}
    if found["recovered"]:
        text = "no form" if parsed is None else "Repository: {repository}\nBase \u2190 head: {base} \u2190 {head}\nTitle: {title}\nBody:\n{body}\n".format(**parsed)
        (tmp_path / "payload.md").write_text(text, encoding="utf-8")
        found = {**found, "payload_file": str(tmp_path / "payload.md")}
    if made.get("file"):
        folder = tmp_path / ops_task_run.changeset.FOLDER
        folder.mkdir()
        (folder / ops_task_run.changeset.JSON_FILE).write_text("not a change set", encoding="utf-8")
    out = ops_task_run._effect_or_review(ctx, {"id": 2, "parent_id": 1}, {"id": 1}, str(tmp_path), {"kind": "review", "body": "The reply.", "payload": {}}, found,
                                         {"summary": made}, {"current": current}, effect, ["integration:vcs"])
    record = out["payload"]["effect"]
    assert record["said"][0] == key and out["body"] == refusal_note.opening(record["why"], record["said"]) + "\n\nThe reply."
    fields = record["said"][1]
    assert refusal_note.decision(out, PT)["body"].endswith(said(key, PT, **fields) + "\n\nThe reply.")


def review(key, why="a reason", **record):
    said_ = [key, {}]
    return {"kind": "review", "body": refusal_note.opening(why, said_) + "\n\nThe reply.", "payload": {"effect": {"opened": False, "why": why, "said": said_, **record}}}


@pytest.mark.parametrize("cfg", [PT, EN])
@pytest.mark.parametrize("key", sorted(set(refusal_note.PULL_REQUEST) - {"REFUSED_PR_HIDDEN_NEAR", "REFUSED_PR_TEXT_LACKS"}))
def test_each_reason_of_a_pull_request_is_said_without_its_technical_detail(key, cfg):
    body = refusal_note.decision(review(key, "the change set: x/y.py"), cfg)["body"]
    lead = "" if key == refusal_note.NO_KIND else said("REFUSED_PR_NOT_OPENED", cfg) + " "
    assert body == lead + said(key, cfg) + "\n\nThe reply."


def test_a_review_stored_before_or_edited_is_shown_as_it_is():
    old = {"kind": "review", "body": "No effect was opened: a reason.\n\nThe reply.", "payload": {"effect": {"opened": False, "why": "a reason"}}}
    good = review("REFUSED_PR_BRANCHES")
    for item in (old, {**good, "body": "Another text"}, {**good, "kind": "question"}, {**good, "payload": None}, review("REFUSED_PR_BRANCHES", said=["REFUSED_POST_MISSING", {}]),
                 review("REFUSED_PR_BRANCHES", opened=True), {**good, "body": None}):
        assert refusal_note.decision(item, PT) == item


def test_no_sentence_of_a_refusal_has_a_technical_word():
    for key in refusal_note.KEYS | {"REFUSED_PR_NOT_OPENED"}:
        for cfg in (PT, EN):
            sentence = said(key, cfg, **({"words": "Pay"} if key.endswith("_NEAR") else {})).lower()
            assert not [w for w in ("effect", "efeito", "payload", "gate", "json", "hash", "commit", "computer", "computador", "branch", "script") if w in sentence], key


# --- #1155: the sentences of a step that ended "nothing to do" -------------------------------------------------------------------------------------------


def test_every_code_a_kind_declares_has_its_sentence_in_both_languages():
    steps.load_builtin()
    codes = {code for kind in steps.REGISTRY.values() for code in kind.nothing}
    assert codes >= {"no_posts_planned", "no_reply"}
    for key in ["NOTHING_" + code.upper() for code in codes] + ["NOTHING_UPSTREAM"]:
        assert phrases.en(key) != phrases.text(key, PT)


@pytest.mark.parametrize("cfg", [EN, PT])
def test_a_note_of_nothing_to_do_is_said_in_the_language_of_the_person_and_only_the_stored_sentence(cfg):
    for key in ("NOTHING_NO_POSTS_PLANNED", "NOTHING_NO_REPLY", "NOTHING_UPSTREAM"):
        row = {"state": "cancelled", "nothing_code": "no_posts_planned", "note": phrases.en(key)}
        assert refusal_note.note(row, cfg) == phrases.text(key, cfg)
        assert refusal_note.note({**row, "nothing_code": None}, cfg) == phrases.en(key)
        assert refusal_note.note({**row, "note": phrases.en(key) + "!"}, cfg) == phrases.en(key) + "!"


def test_status_and_task_say_it_in_the_projects_language_and_carry_the_code_only_when_there_is_one(world):
    speak(world["path"], "pt-BR")
    ctx = ops_core.context(world["path"])
    store, conn = ctx["store"], ctx["conn"]
    made = store.step_task_add(conn, key="topics", title="Topics", text="x", step="ingest")
    later = store.step_task_add(conn, key="copy", title="Copy", text="x", step="ingest", request_id=made["request"], depends_on=["topics"])
    before = ops.status(world["path"])["requests"][0]
    assert "nothing_code" not in before and all("nothing_code" not in t for t in before["tasks"])
    store.task_claim(conn, made["task"])
    store.step_task_nothing(conn, made["task"], code="no_posts_planned", note=phrases.en("NOTHING_NO_POSTS_PLANNED"), note_after=phrases.en("NOTHING_UPSTREAM"))
    [request] = ops.status(world["path"])["requests"]
    assert request["nothing_code"] == "no_posts_planned"
    assert [t["nothing_code"] for t in request["tasks"]] == ["no_posts_planned"] * 2
    assert [t["note"] for t in request["tasks"]] == [phrases.text(k, PT) for k in ("NOTHING_NO_POSTS_PLANNED", "NOTHING_UPSTREAM")]
    assert ops.task(world["path"], later["task"], channel="terminal")["task"]["note"] == phrases.text("NOTHING_UPSTREAM", PT)
    assert ops.task(world["path"], made["request"], channel="terminal")["task"]["note"] == phrases.text("NOTHING_NO_POSTS_PLANNED", PT)
    assert ops.progress(world["path"])["progress"]["stuck"] == []
