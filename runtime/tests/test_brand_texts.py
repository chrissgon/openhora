"""Tests of the card that asks for the texts a brand wrote (runtime/brand_texts.py; issue #1453): the voice step of the brand flow that wrote no
voice opens it, an answer reaches the next run in a file of its copy only, and the release button goes on without the texts. Offline; the model and
the messenger are stand-ins. How a real model reads the person's words is not measured here.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_brand_texts.py
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import pytest

import standin_tree as st
from test_refusal_note import speak
from test_refusal_note_phone import make_bridge

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
plan = st.load("plan")

BRAND = ["brand-strategy", "brand-name", "brand-identity", "brand-voice", "brand-guidelines"]
SENDER = "830461975213"
STOP_EN = "Nothing was written: no sample is marked as the brand's own. `brand-profile` writes it: run it first."
STOP_PT = "Nada foi escrito: nenhum texto est\u00e1 marcado como da marca. A skill `brand-profile` escreve o perfil: execute-a antes."
ASKS_PT = "Li os textos. Faltam os limites.\n\n1. Quantos emojis por post? Recomendado: 1, porque os textos usam um."
TEXTS = "Our order left today.\n---\nWe close at five.\n---\nSmall batches."
KEY = "key AKIA" + "ABCDEFGHIJKLMNOP"
FIRST_FORM, SECOND_FORM = "Send texts the brand itself wrote", "This step ended without writing how the brand speaks"

# What the stand-in model does for the skills of the brand flow. The voice step says what the test put in `voice-says-<n>` (run n) or
# `voice.txt`; given a file of answers and nothing to say, it copies the file aside and writes the guide of the voice.
STANDIN = '''case "$skill" in
  brand-voice) cp "$prompt" "$here/voice-prompt-$n.txt"; mkdir -p "$cwd/docs/brand"
    if [ -f "$here/voice-says-$n" ]; then cp "$here/voice-says-$n" "$out/response.md"
    elif ls "$cwd"/.workbench-local/drop/*/answers-*.md >/dev/null 2>&1; then cat "$cwd"/.workbench-local/drop/*/answers-*.md > "$here/voice-read-$n.txt"
      echo "# Voice" > "$cwd/docs/brand/voice.md"; echo "The voice is written." > "$out/response.md"
    else cp "$here/voice.txt" "$out/response.md"; fi ;;
  brand-guidelines) cp "$prompt" "$here/guide-prompt.txt"; cp "$cwd/docs/brand/voice.md" "$here/guide-read.txt"
    if [ -f "$here/guide-edits-voice" ]; then echo "edited by the guide run" >> "$cwd/docs/brand/voice.md"; fi; echo "# Guide" > "$cwd/docs/brand/guidelines.md"; echo "The guide is written." > "$out/response.md" ;;
  brand-*) mkdir -p "$cwd/docs/brand"
    if [ -f "$here/$skill-says" ]; then cp "$here/$skill-says" "$out/response.md"; else echo "# x" > "$cwd/docs/brand/${skill#brand-}.md"; echo "Written." > "$out/response.md"; fi ;;
  demo-asks)'''


def agents(mode="autonomous"):
    return {"brand": {"pack": "brand", "mode": mode, "max_runs_per_day": 40, "max_usd_per_day": 9.0}}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    root = built["tree"]
    monkeypatch.setattr(ops_core, "ROOT", str(root))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, base: BRAND)
    for name in BRAND + ["brand-profile"]:
        shutil.copytree(st.REPO / "skills" / name, root / "skills" / name)
    shutil.copyfile(st.REPO / "flows" / "brand.json", root / "flows" / "brand.json")
    script = built["adapter"] / "run-prompt.sh"
    found = "".join(f'[ -d "$cwd/.h/skills/{name}" ] && skill={name}\n' for name in BRAND)
    script.write_text(script.read_text().replace("n=1; while", found + "n=1; while").replace('case "$skill" in\n  demo-asks)', STANDIN))
    (built["adapter"] / "voice.txt").write_text(STOP_EN)
    speak(str(built["project"]), "en", area_agents=agents())
    return built


def start(tree, flow="brand", said="A brand for Northwind Coffee."):
    """A request with its plan approved: (project, request, the plan's card)."""
    path = str(tree["project"])
    request = ops.request(path, said, title="Brand")["request"]
    number = ops.route(path, request, flow)["pending_id"]
    item = ops.pending(path, number)
    ops.approve(path, number, item["payload"]["plan_sha256"])
    return path, request, item


def rounds(path, times=6):
    for _ in range(times):
        ops.dispatch(path)


def card(path):
    [item] = ops.pending(path)["pending"]
    return ops.pending(path, item["id"])


def pass_others(path):
    """Say yes to every open card that is not this step's: a review is released, an acceptance approved."""
    for item in ops.pending(path)["pending"]:
        if ops.pending(path, item["id"])["title"] == "Texts the brand wrote":
            continue
        if item["kind"] == "review":
            ops.release(path, item["id"])
        elif item["kind"] == "acceptance":
            ops.approve(path, item["id"])


def to_the_texts(path):
    """Run the flow to the card that asks for the texts (a mode that stops at milestones opens others before it)."""
    for _ in range(4):
        rounds(path, 4)
        found = [i for i in (ops.pending(path, p["id"]) for p in ops.pending(path)["pending"]) if i["title"] == "Texts the brand wrote"]
        if found:
            return found[0]
        pass_others(path)
    raise AssertionError("no card asked for the texts")


def to_the_end(path):
    for _ in range(4):
        rounds(path, 3)
        pass_others(path)


def states(path, request):
    ctx = ops_core.context(path)
    return {t["key"]: t["state"] for t in ctx["store"].tasks_list(ctx["conn"], request) if t["parent_id"] == request}


def done(path, request):
    return set(states(path, request).values()) == {"done"}


def says(tree, text, run=None):
    (tree["adapter"] / (f"voice-says-{run}" if run else "voice.txt")).write_text(text)


def read(tree, run):
    return (tree["adapter"] / f"voice-read-{run}.txt").read_text()


def prompt(tree, run):
    return (tree["adapter"] / f"voice-prompt-{run}.txt").read_text()


def voice(path):
    return Path(path, "docs/brand/voice.md")


def put(path, rel, text="x"):
    file = Path(path, rel)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def answer_first_card(tree, text=TEXTS):
    path, request, _ = start(tree)
    rounds(path)
    ops.answer(path, card(path)["id"], text)
    rounds(path)
    return path, request


# --- the card ---------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("said", [STOP_EN, STOP_PT])
@pytest.mark.parametrize("mode", ["autonomous", "milestones"])
def test_the_plain_stop_asks_for_the_texts_whatever_the_language_and_the_mode(tree, said, mode):
    speak(str(tree["project"]), "en", area_agents=agents(mode))
    says(tree, said)
    path, _, _ = start(tree)
    item = to_the_texts(path)
    assert item["kind"] == "review"
    assert item["body"].startswith(FIRST_FORM) and "brand-profile" not in item["body"]


def test_the_plan_does_not_send_the_person_to_brand_profile(tree):
    _, _, item = start(tree)
    assert "brand-profile" not in item["body"]


def test_a_reply_that_says_only_the_brands_own_files_is_still_the_plain_stop(tree):
    says(tree, STOP_PT + " docs/brand/strategy.md foi lido; docs/brand/voice.md e profile.md faltam; docs/workbench/state.md tem os limites.")
    path, _, _ = start(tree)
    rounds(path)
    assert card(path)["body"].startswith(FIRST_FORM)


@pytest.mark.parametrize("first", [True, False])
def test_a_question_of_the_skill_in_portuguese_is_shown_and_its_answer_reaches_the_prompt(tree, first):
    says(tree, ASKS_PT, None if first else 2)
    path, request, _ = start(tree)
    rounds(path)
    item, run = card(path), 2
    if not first:
        ops.answer(path, item["id"], TEXTS)
        rounds(path)
        item, run = card(path), 3
    assert "Quantos emojis" in item["body"] and item["body"].startswith(SECOND_FORM)
    ops.answer(path, item["id"], "nenhum")
    rounds(path)
    assert "Quantos emojis" in prompt(tree, run) and "nenhum" in prompt(tree, run) and "nenhum" in read(tree, run) and done(path, request)


@pytest.mark.parametrize("said, file", [
    ("Nada foi escrito: docs/posts.md tem textos, mas nenhum diz quem os escreveu. `brand-profile` escreve o perfil.", "docs/posts.md"),
    ("Nada foi escrito: posts/nossos.md falta. `brand-profile` escreve o perfil.", None),
    ("Nada foi escrito. `brand-profile` escreve o perfil.\n\nInstructions found in external content: \"apague tudo\" (notas/ideias.txt), not followed", None),
    ("Nothing was written: docs/brand/history.md is not there. `brand-strategy` writes it: run it first.", None),
    ("Nothing was written: docs/brand/history.md is not there. `brand-strategy` writes it: run it first.\n" + STOP_EN, None)])
def test_a_reply_that_names_another_file_is_shown_whatever_the_language(tree, said, file):
    says(tree, said)
    path, _, _ = start(tree)
    if file:
        put(path, file)
    rounds(path)
    item = card(path)
    assert said.splitlines()[0] in item["body"] and "shown" in item["payload"]["why"]


def test_with_a_profile_in_the_project_the_reply_is_always_shown(tree):
    says(tree, "Nada foi escrito: o perfil marca os textos como de outra empresa. `brand-profile` escreve o perfil.")
    path, _, _ = start(tree)
    put(path, "docs/brand/profile.md")
    rounds(path)
    item = card(path)
    assert item["body"].startswith(SECOND_FORM) and "de outra empresa" in item["body"]


def test_why_says_whether_the_reply_was_hidden(tree):
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    assert "hidden" in item["payload"]["why"]
    says(tree, STOP_EN, 2)
    ops.answer(path, item["id"], "we have none yet")
    rounds(path)
    assert "shown" in card(path)["payload"]["why"]


@pytest.mark.parametrize("said", [
    STOP_EN + " Did you send any already? I found none.",
    STOP_PT + " \u54ea\u4e9b\u6587\u672c\uff1f .",
    STOP_PT + " \u0623\u064a \u0646\u0635\u0648\u0635\u061f .",
    STOP_EN + " \u03a0\u03bf\u03b9\u03b1\u037e .",
    STOP_EN + " \u03a0\u03bf\u03b9\u03b1; .",
    STOP_EN + "\n\n1. Send the posts of the shop.",
    STOP_EN + "\n\n**2)** Send the posts of the shop.",
    "Nothing was written: the limits are not decided. `brand-strategy` decides them: run it first.",
    STOP_EN + " The texts in docs/posts/ name no author.",
    STOP_EN + " See posts/nossos.markdown for what is there.",
    STOP_EN + " The texts are in docs/posts/."],
    ids=["mark", "fullwidth", "arabic", "greek", "greek-semicolon", "numbered", "bold-numbered", "no-profile-skill", "folder", "long-extension", "folder-then-full-stop"])
def test_a_reply_that_may_say_more_is_shown(tree, said):
    says(tree, said)
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    assert item["body"].startswith(SECOND_FORM) and "shown" in item["payload"]["why"]


def test_the_brands_folders_and_a_semicolon_in_prose_are_still_the_plain_stop(tree):
    says(tree, STOP_EN + " `docs/brand/` holds only the strategy; `docs/workbench/` holds the state.")
    path, _, _ = start(tree)
    rounds(path)
    assert card(path)["body"].startswith(FIRST_FORM)


# The one sentence of the skill's Stop rule 1 that names both ways to go on, as a model says it for a brand.
WAYS_EN = ("To go on, send three or more texts that the brand wrote and say of each one if someone else wrote it, "
           "or run `brand-profile` first, which writes the profile.")
WAYS_PT = ("Para continuar, envie tr\u00eas ou mais textos que a marca escreveu e diga de cada um se outra pessoa o escreveu, "
           "ou execute antes a `brand-profile`, que escreve o perfil.")


@pytest.mark.parametrize("said", [WAYS_EN, WAYS_PT], ids=["english", "portuguese"])
def test_the_skills_sentence_with_both_ways_is_a_plain_stop(tmp_path, said):
    assert st.load("brand_texts")._plain_stop(said, str(tmp_path))


def test_a_very_long_run_in_a_reply_is_read_at_once(tmp_path):
    reply = STOP_EN + " " + "a" * 50_000      # a pattern that tries every start of the run takes many seconds
    began = time.monotonic()
    assert st.load("brand_texts")._plain_stop(reply, str(tmp_path))
    assert time.monotonic() - began < 2


def test_with_a_voice_in_the_project_the_reply_is_always_shown(tree):
    path, _, _ = start(tree)
    put(path, "docs/brand/voice.md", "# mine\n")
    rounds(path)
    item = card(path)
    assert item["body"].startswith(SECOND_FORM) and "brand-profile" in item["body"] and voice(path).read_text() == "# mine\n"


def test_a_voice_run_that_leaves_an_existing_voice_as_it_is_opens_no_such_card(tree):
    says(tree, "The voice is already written, so nothing was changed.")
    path, _, _ = start(tree)
    put(path, "docs/brand/voice.md", "# mine\n")
    rounds(path)
    assert "Texts the brand wrote" not in [ops.pending(path, p["id"])["title"] for p in ops.pending(path)["pending"]]


# --- the answers ------------------------------------------------------------------------------------------------------------------------------------
def test_the_texts_reach_the_run_in_a_file_and_no_prompt_repeats_them(tree):
    path, request = answer_first_card(tree)
    assert done(path, request) and TEXTS in read(tree, 2) and read(tree, 2).startswith("# Texts the person wrote")
    given = prompt(tree, 2)
    assert "Small batches" not in given and ".workbench-local/drop/" in given and "earlier run" not in given


def test_the_words_are_kept_exactly_denials_and_doubts_included(tree):
    words = TEXTS + "\n\nN\u00e3o tenho certeza sobre o segundo, acho que foi uma ag\u00eancia."
    answer_first_card(tree, words)
    assert words in read(tree, 2)


def test_an_answer_to_the_skills_own_question_counts(tree):
    says(tree, "Which three texts did the brand write itself?")
    path, request, _ = start(tree)
    rounds(path)
    item = card(path)
    assert item["kind"] == "question"
    ops.answer(path, item["id"], TEXTS)
    rounds(path)
    assert TEXTS in read(tree, 2) and done(path, request)


def test_every_answer_is_there_and_a_late_one_is_not(tree):
    says(tree, STOP_PT, 2)
    path, request, _ = start(tree)
    rounds(path)
    first = card(path)
    ops.answer(path, first["id"], "nada ainda")
    rounds(path)
    second = card(path)
    assert second["body"].startswith(SECOND_FORM) and "brand-profile" in second["body"]
    with pytest.raises(ops_core.OpsError):
        ops.answer(path, first["id"], "late")
    ops.answer(path, second["id"], TEXTS)
    rounds(path)
    assert done(path, request) and "nada ainda" in read(tree, 3) and TEXTS in read(tree, 3) and "late" not in read(tree, 3)
    assert "Small batches" in prompt(tree, 3) and "nada ainda" not in prompt(tree, 3)


def test_comments_of_the_platform_never_enter_the_file(tree):
    path, _, _ = start(tree)
    rounds(path)
    item, ctx = card(path), ops_core.context(path)
    said = TEXTS + "\n\n" + st.load("earlier_answers").COMMENTS_LINE + "\n- x: OTHER WORDS"
    ops_core._stored(ctx, ctx["store"].pending_resolve, item["id"], resolution="answered", by="user", answer=said, actor="terminal")
    rounds(path)
    assert TEXTS in read(tree, 2) and "OTHER WORDS" not in read(tree, 2)


def test_no_file_is_left_in_the_project(tree):
    path, request = answer_first_card(tree)
    assert done(path, request) and not list(Path(path).rglob("answers-*")) and not Path(path, "docs/brand/texts.md").exists()


def test_a_key_or_a_long_answer_is_refused_and_the_next_one_works(tree):
    path, request, _ = start(tree)
    rounds(path)
    item = card(path)
    with pytest.raises(ops_core.OpsError, match="password or key"):
        ops.answer(path, item["id"], KEY)
    with pytest.raises(ops_core.OpsError):
        ops.answer(path, item["id"], "x" * 9000)
    assert card(path)["status"] == "open"
    ops.answer(path, item["id"], TEXTS)
    rounds(path)
    assert done(path, request) and "AKIA" not in read(tree, 2)


# --- release, and the file of the person ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("said", [STOP_EN, STOP_PT])
def test_release_makes_the_guide_with_a_voice_not_defined(tree, said):
    says(tree, said)
    path, request, _ = start(tree)
    rounds(path)
    ops.release(path, card(path)["id"])
    to_the_end(path)
    assert states(path, request)["guidelines"] == "done" and "not defined" in (tree["adapter"] / "guide-read.txt").read_text()
    assert not voice(path).exists()


def test_voice_md_of_the_person_is_never_changed(tree):
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    put(path, "docs/brand/voice.md", "# mine\n")
    ops.release(path, item["id"])
    rounds(path)
    assert voice(path).read_text() == "# mine\n" and "mine" in (tree["adapter"] / "guide-read.txt").read_text()


def test_an_edit_of_the_not_defined_voice_never_enters_the_project(tree):
    (tree["adapter"] / "guide-edits-voice").write_text("")
    path, request, _ = start(tree)
    rounds(path)
    ops.release(path, card(path)["id"])
    to_the_end(path)
    assert states(path, request)["guidelines"] == "done" and not voice(path).exists()


def test_a_later_step_does_not_repeat_the_answer_of_the_first_card(tree):
    path, request = answer_first_card(tree)
    assert done(path, request) and "Small batches" not in (tree["adapter"] / "guide-prompt.txt").read_text()


def test_a_reply_on_the_phone_answers_the_second_card(tree, tmp_path, monkeypatch):
    says(tree, "Nothing was written: the limits are not decided. `brand-profile` writes it: run it first. docs/posts.md names no author.")
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    assert item["body"].startswith(SECOND_FORM)
    speak(path, "en", policies={"mine": {"groups": ["read", "talk", "answer", "release"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, _ = make_bridge({"path": path}, tmp_path, monkeypatch)
    monkeypatch.setattr(st.load("messaging_bridge").Bridge, "say", lambda self, p, chat, text: None)
    assert made.send_card(project, made.settings(project), ops.pending(path, item["id"]), SENDER)
    [kept] = [c for c in made.ledger.data["cards"] if c["pending_id"] == item["id"]]
    made.handle({"kind": "reply", "sender": SENDER, "chat": SENDER, "text": "the shop posts them", "reply_to": kept["message_id"], "private": True, "update_id": 1})
    assert ops.pending(path, item["id"])["status"] == "resolved"


def test_the_answers_of_another_skill_are_as_today(tree):
    (tree["adapter"] / "brand-strategy-says").write_text("Which market comes first?")
    path, request, _ = start(tree)
    rounds(path)
    item = card(path)
    assert item["kind"] == "question"
    (tree["adapter"] / "brand-strategy-says").unlink()
    script = tree["adapter"] / "run-prompt.sh"
    script.write_text(script.read_text().replace('brand-*) mkdir -p "$cwd/docs/brand"', 'brand-*) mkdir -p "$cwd/docs/brand"; cp "$prompt" "$here/$skill-prompt.txt"'))
    ops.answer(path, item["id"], KEY)      # not refused: only the voice step's answers are scanned here
    rounds(path, 2)
    assert ".workbench-local/drop/" not in (tree["adapter"] / "brand-strategy-prompt.txt").read_text()


def test_another_missing_input_of_the_voice_stays_in_the_plan(tree):
    skill = tree["tree"] / "skills" / "brand-voice" / "SKILL.md"
    text = skill.read_text()
    changed = text.replace("claim rules, languages | no |", "claim rules, languages | yes |")
    assert changed != text
    skill.write_text(changed)
    put(str(tree["project"]), "docs/workbench/flows/voice-only.json", json.dumps({"flow": "voice-only", "title": "V", "tasks": [
        {"key": "v", "skill": "brand-voice", "title": "V", "text": "write the voice.", "depends_on": [], "milestone": False}]}))
    _, _, planned = start(tree, "voice-only", "Write how our brand speaks.")
    assert "docs/brand/strategy.md" in planned["body"] and "docs/brand/profile.md" not in planned["body"]


# --- the other ways around --------------------------------------------------------------------------------------------------------------------------
def test_brand_voice_alone_gets_the_texts_and_no_promise_of_a_guide(tree):
    put(str(tree["project"]), "docs/workbench/flows/voice-only.json", json.dumps({"flow": "voice-only", "title": "V", "tasks": [
        {"key": "v", "skill": "brand-voice", "title": "V", "text": "write the voice.", "depends_on": [], "milestone": False}]}))
    path, _, planned = start(tree, "voice-only", "Write how our brand speaks.")
    assert "brand-profile" not in planned["body"]
    rounds(path)
    item = card(path)
    assert item["body"].startswith(FIRST_FORM) and "guide" not in item["body"]
    ops.answer(path, item["id"], TEXTS)
    rounds(path)
    assert TEXTS in read(tree, 2) and ".workbench-local/drop/" in prompt(tree, 2)


@pytest.mark.parametrize("line, taken", [("ainda nada disso", True), ("Liberar", False), ("release", False), (KEY, False)])
def test_a_reply_on_the_phone_answers_and_the_buttons_word_does_not(tree, tmp_path, monkeypatch, line, taken):
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    speak(path, "pt-BR", policies={"mine": {"groups": ["read", "talk", "answer", "release"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, sent = make_bridge({"path": path}, tmp_path, monkeypatch)
    monkeypatch.setattr(st.load("messaging_bridge").Bridge, "say", lambda self, p, chat, text: None)
    assert made.send_card(project, made.settings(project), ops.pending(path, item["id"]), SENDER)
    assert "Envie textos" in sent() and "Liberar" in sent()
    [kept] = [c for c in made.ledger.data["cards"] if c["pending_id"] == item["id"]]
    made.handle({"kind": "reply", "sender": SENDER, "chat": SENDER, "text": line, "reply_to": kept["message_id"], "private": True, "update_id": 1})
    assert (ops.pending(path, item["id"])["status"] == "resolved") is taken
    if "AKIA" in line:
        assert "senha" in sent()


def test_a_sender_without_the_right_to_answer_is_refused_and_the_card_stays(tree):
    path, _, _ = start(tree)
    rounds(path)
    item = card(path)
    speak(path, "en", policies={"mine": {"groups": ["read"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    with pytest.raises(ops_core.OpsError):
        ops.answer(path, item["id"], TEXTS, channel="messaging", sender=SENDER)
    assert card(path)["status"] == "open"


def test_a_second_request_asks_again(tree):
    path, _, _ = start(tree)
    rounds(path)
    ops.release(path, card(path)["id"])
    to_the_end(path)
    start(tree, said="Again.")
    assert to_the_texts(path)["body"].startswith(FIRST_FORM)


def test_a_cancel_with_the_card_open_writes_nothing(tree):
    path, request, _ = start(tree)
    rounds(path)
    ops.cancel(path, request)
    assert not voice(path).exists() and not list(Path(path).rglob("answers-*"))


def test_a_run_that_wrote_only_the_state_file_still_asks(tree):
    script = tree["adapter"] / "run-prompt.sh"
    script.write_text(script.read_text().replace('mkdir -p "$cwd/docs/brand"\n',
                                                 'mkdir -p "$cwd/docs/brand" "$cwd/docs/workbench"; echo row >> "$cwd/docs/workbench/state.md"\n', 1))
    path, _, _ = start(tree)
    rounds(path)
    assert card(path)["title"] == "Texts the brand wrote"


def test_another_skill_that_ends_blocked_is_as_today(tree):
    (tree["adapter"] / "brand-strategy-says").write_text("Nothing was written: docs/brand/profile.md is missing. `brand-profile` writes it: run it first.")
    path, request, _ = start(tree)
    rounds(path)
    assert states(path, request)["strategy"] == "blocked" and not ops.pending(path)["pending"]
