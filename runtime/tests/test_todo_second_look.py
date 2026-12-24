"""The second look before the card of a finished task (conversation-4, #1380, limit L63): when the conversation's model names `todo-done`, code asks it whether the line says to mark that task
now (runtime/act_look.py), and only "now" reads the shown list or searches a task. The text of one act never travels with the other, and the model is a stand-in: nothing is called.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_todo_second_look.py
"""
from __future__ import annotations

import json

import pytest

import phrase_kit as pk
import standin_tree as st
from test_tasks_line import PT, SENDER, answer_op, desk, effect_doc, item_of, open_decisions, profiles, ready, say, writes, world  # noqa: F401
from test_tasks_line import calls_of

act_look = st.load("act_look")
interpreter_enable = st.load("interpreter_enable")
interpreter_route = st.load("interpreter_route")
turn_gate = st.load("turn_gate")

LINE = "apaga a tarefa comprar café"      # validate: allow english-only -- the Portuguese line under test
EN = {"language": "en"}


def look(word) -> str:
    return json.dumps({"v": 1, "look": word})


@pytest.fixture
def model(ready, monkeypatch):
    """The stand-in of both looks: `ready["answer"]["text"]` to the first, `ready["answer"]["look"]` to the second (None is a failed call), whose questions it keeps."""
    ready["answer"]["look"] = look("now")
    ready["looked"] = []
    second = {act_look.prompt_template(act): act for act in act_look.ANSWERS}

    def complete(route_id, system, user, **kw):
        if system in second:
            ready["looked"].append((second[system], json.loads(user)))
            said = ready["answer"]["look"]
            return {"ok": False, "code": "E_HTTP"} if said is None else {"ok": True, "text": said, "finish": "stop", "usage": {}, "latency_ms": 5}
        return {"ok": True, "text": ready["answer"]["text"], "finish": "stop", "usage": {}, "latency_ms": 5}
    monkeypatch.setattr(interpreter_route, "complete", complete)
    answer_op(ready, "todo-done", target="comprar café")
    return ready


def nothing_done(world) -> bool:
    return open_decisions(world) == [] and calls_of(world["google"]) == [] and calls_of(world["microsoft"]) == []


@pytest.mark.parametrize("answer, key", [(look("no"), "IX_ASK_AGAIN"), (look("unsure"), "IX_ASK_AGAIN"), ("yes, go", "IX_ASK_AGAIN"), (None, "IX_DOWN")], ids=["no", "unsure", "broken", "failed"])
def test_a_look_that_does_not_say_now_searches_nothing_and_opens_no_card(model, answer, key):
    model["answer"]["look"] = answer
    said = say(model, LINE)
    pk.assert_said(said["reply"], key, PT["cfg"])
    assert model["looked"] == [("finish-task", {"line": LINE, "thing": "comprar café"})] and said.get("resend") is None and nothing_done(model)


@pytest.mark.parametrize("language", ["pt-BR", "en"])
def test_a_request_to_delete_a_task_gets_its_own_sentence_in_both_languages(model, language):
    if language == "en":
        from test_ask import accept
        from test_tasks_ops import PROFILES, SENDERS
        from test_tasks_line import GOOGLE, MICROSOFT
        accept(model["path"], accounts={"google": GOOGLE, "microsoft": MICROSOFT, "default": "google"}, policies={k: v + ["interpret"] for k, v in PROFILES.items()}, messaging={"senders": SENDERS}, language="en")
    model["answer"]["look"] = look("delete")
    said = say(model, LINE)
    assert said["reply"].strip().endswith(phrases_text(language)) and said.get("resend") is None and nothing_done(model)


def phrases_text(language) -> str:
    return st.load("phrases").text("TODO_NO_DELETE", {"language": language})


def test_the_approved_sentence_is_said_as_written():
    assert phrases_text("pt-BR") == "Ainda não consigo apagar uma tarefa, então não fiz nada. Posso marcar a tarefa como feita: mande \"marcar como feita\" e o nome da tarefa."      # validate: allow english-only -- the sentence the maintainer approved
    assert phrases_text("en") == 'I cannot delete a task yet, so I did nothing. I can mark the task as done: send "mark as done" and the name of the task.'


def test_now_opens_one_card_and_changes_no_task_before_the_yes(model):
    said = say(model, "marca comprar café como feita")
    assert said.get("resend") is not None and len(model["looked"]) == 1 and len(open_decisions(model)) == 1
    assert effect_doc(model, {"pending": said["resend"], "task": item_of(model, {"pending": said["resend"]})["task_id"]})["operation"] == "complete"
    assert writes(model["google"]) == [] and writes(model["microsoft"]) == []


@pytest.mark.parametrize("why, slots", [("no-right", {"target": "comprar café"}), ("bad-service", {"target": "comprar café", "service": "notion"}), ("neither", {}), ("both", {"item": "2", "target": "café"})])
def test_a_line_that_can_end_in_no_card_costs_no_second_call(model, why, slots):
    answer_op(model, "todo-done", **slots)
    say(model, LINE, "telegram:556" if why == "no-right" else SENDER)      # 556 writes tasks and does not read them
    assert model["looked"] == [] and open_decisions(model) == [] and calls_of(model["google"]) == []


def test_adding_a_task_asks_no_second_question(model):
    answer_op(model, "todo-add", title="comprar café")
    assert say(model, "adiciona comprar café na lista").get("resend") is not None and model["looked"] == []


def test_a_number_picked_from_a_list_just_shown_asks_nothing_and_a_line_with_a_number_does(model):
    answer_op(model, "todo-list", service="google")
    asked = say(model, "o que tem na minha lista de tarefas do google?")
    say(model, "sim", plan_ok=asked["plan_confirm"])
    answer_op(model, "todo-done", item="2")
    assert say(model, "2").get("resend") is not None and model["looked"] == []
    model["answer"]["look"] = look("delete")
    asked = say(model, "o que tem na minha lista de tarefas do google?")      # a new list: a line that says more than the number is asked about
    answer_op(model, "todo-list", service="google")
    asked = say(model, "o que tem na minha lista de tarefas do google?")
    say(model, "sim", plan_ok=asked["plan_confirm"])
    answer_op(model, "todo-done", item="2")
    said = say(model, "apaga a 2")
    assert said.get("resend") is None and model["looked"] == [("finish-task", {"line": "apaga a 2", "thing": "number 2"})]


@pytest.mark.parametrize("digit", ["²", "２"], ids=["superscript", "full-width"])
def test_a_line_of_another_digit_is_no_number_picked_and_is_asked_about(model, digit):
    answer_op(model, "todo-list", service="google")
    asked = say(model, "o que tem na minha lista de tarefas do google?")
    say(model, "sim", plan_ok=asked["plan_confirm"])
    model["answer"]["look"] = look("unsure")
    answer_op(model, "todo-done", item="2")
    said = say(model, digit)
    assert said.get("resend") is None and model["looked"] == [("finish-task", {"line": digit, "thing": "number 2"})] and open_decisions(model) == []


def test_a_failed_second_call_is_counted_by_the_breaker(model, monkeypatch):
    real, seen = turn_gate.record, []
    monkeypatch.setattr(turn_gate, "record", lambda ok, *a: (seen.append(ok), real(ok, *a))[1])
    model["answer"]["look"] = None
    say(model, LINE)
    assert seen == [True, False], seen


def test_the_text_sent_for_one_act_holds_nothing_of_the_other():
    file, task = act_look.messages("delete-file", "x", "y")[0], act_look.messages("finish-task", "x", "y")[0]
    common = file.split("The act:")[0]
    assert common and task.startswith(common) and "===" not in file + task
    assert "to-do" not in file and "to the trash" not in task and '"delete"' not in file and '"delete"' in task


def test_delete_is_no_answer_for_a_file():
    assert act_look.read("delete-file", look("delete")) == "unsure" and act_look.read("finish-task", look("delete")) == "delete"


@pytest.mark.parametrize("pin", [None, "0" * 64])
def test_without_the_pin_of_this_text_neither_card_opens(model, monkeypatch, pin):
    real = interpreter_enable.active("pt-BR")
    entry = {k: v for k, v in real["entry"].items() if k != "act_look_prompt_sha256"}
    got = dict(real, entry=dict(entry, **({"act_look_prompt_sha256": pin} if pin else {})))
    monkeypatch.setattr(interpreter_enable, "active", lambda tag, path=None: got)
    said = say(model, LINE)
    pk.assert_said(said["reply"], "IX_ASK_AGAIN", PT["cfg"])
    assert model["looked"] == [] and nothing_done(model)


def test_the_second_call_takes_an_admission_of_its_own(model, monkeypatch):
    real, admitted = turn_gate.admit, []

    def admit(*a, **k):
        admitted.append(real(*a, **k))
        return admitted[-1]
    monkeypatch.setattr(turn_gate, "admit", admit)
    before = sum(turn_gate._days.values())
    say(model, "marca comprar café como feita")
    assert len(admitted) == 2 and admitted[0] is not admitted[1] and sum(turn_gate._days.values()) - before == 2


@pytest.mark.parametrize("how, key, lost", [("failed", "IX_DOWN", True), ("no", "IX_ASK_AGAIN", True), ("unsure", "IX_ASK_AGAIN", True), ("DAY", "IX_DAY", True), ("OFF_PERSON", "CONV_OFF_PERSON", False),
                                          ("NOT_TOLD", "IX_DOWN", False), ("delete", "TODO_NO_DELETE", False)])
def test_a_second_look_and_a_waiting_shall_i_go_ahead(model, monkeypatch, how, key, lost):
    """L65: a line that no model read or understood ends the waiting plan at once and the person is told, so the old yes runs nothing; a closed conversation and a line that waits for the notice keep it, and a request to delete a task, which was understood, ends it with no sentence."""
    answer_op(model, "todo-list", service="google")
    asked = say(model, "o que tem na minha lista de tarefas do google?")
    assert asked["plan_confirm"] and calls_of(model["google"]) == []
    answer_op(model, "todo-done", target="comprar café")
    if how == "failed":
        model["answer"]["look"] = None
    elif how in ("no", "unsure", "delete"):
        model["answer"]["look"] = look(how)
    else:
        real, admitted = turn_gate.admit, []

        def admit(*a, **k):
            admitted.append(1)
            return turn_gate.Refusal(getattr(turn_gate, how)) if len(admitted) == 2 else real(*a, **k)
        monkeypatch.setattr(turn_gate, "admit", admit)
    said = say(model, LINE)
    pk.assert_said(said["reply"], key, PT["cfg"])
    assert (st.load("phrases").text("PLAN_ENDED", PT["cfg"]) in said["reply"]) is lost, said["reply"]
    assert calls_of(model["google"]) == []
    say(model, "sim", plan_ok=asked["plan_confirm"])
    ended = lost or how == "delete"      # a line understood as an operation ends the plan with no sentence of its own
    assert (calls_of(model["google"]) == []) is ended and writes(model["google"]) == []
