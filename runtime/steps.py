#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step engine: how a step task runs, one step after another, resumably, with stops for the person (package P5).

A step task is a task of a request that runs no skill (providers/store/sqlite.py, "the step task"): code runs it, in a process of
its own, and no model is involved. Its *kind* is a word of the registry below, and the kind declares everything that is specific
to the work: the steps in the order they run, which of them stop for the person, the function that executes each step, the files
the task may write (its footprint, which the admission rule weighs against the files other tasks write) and how its arguments are
checked. The engine knows none of that: it imports no module of any feature (no captions, no media, no theme, no converter), so a
kind is a module of its own, `runtime/step_<kind>.py`, that registers itself, and adding a kind adds a file and edits no step of
the engine. The kinds registered today: `ingest` (runtime/step_ingest.py), which wraps `sources.import_version`. The kinds that
write a file (P8) and the media pipeline of the short-video rebase register the same way.

  Kind(name, order, executors, stops=(), decisions={}, footprint=..., check=..., cleanup={}, side_steps={}, errors=(), prepared=None,
       rejected={}, unattended=False, brings_source=False, networked=False, gates={}, effectful=(), vet=None, routine_slot=None, stop_rules={})
  register(kind) / kind_of(name) / load_builtin()   the registry; load_builtin imports every runtime/step_*.py
  plan_task(kind, args, key=, title=, text=, ...)   a plan's task for a step: the kind, its checked arguments (canonical, so the plan
                                                    hash covers them) and the footprint the kind derived. StepFailure when the kind is
                                                    unknown or the arguments are refused
  add_task(store, conn, kind, args, key=, ...)      the same, added to a request through store.step_task_add
  new_state(kind) / summary(kind, state) / next_step(kind, state)   the engine's progress, kept in the task row (`step_state`)
  run(ctx, kind, state)                             run the steps from the first that is not done, until a stop, a failure or the end
  prepare_again(ctx, kind, state, step)             start over from a step: it and every later one become pending and the files they made
                                                    are removed by the kind's cleanup
  read_file(ctx, path, limit)                       the one way a kind reads a file of the project: a link anywhere on the way is
                                                    refused (every component is opened with O_NOFOLLOW), never the sources folder
  write_file(ctx, path, data)                       the one way a kind writes a file in the project: inside its declared footprint only,
                                                    never in or into the sources folder, through O_NOFOLLOW at every step

Nothing creates a step task today but tests and the store's own functions: the flow files learn the key `step` with P6, and a plan
that carries a step task is built by plan.from_flow from a flow that has one.

Rules that hold here, each with a test (runtime/tests/test_steps_engine.py):

  - A step already done is not run again. A step that fails leaves the task `failed` and resumable at that step: a retry of the task
    starts there, with the earlier results kept.
  - Every result is recorded as closed words and numbers (a code, a count, a hash, a name, an id). The text of a document, a page or a
    tool's output is never in the state, in a task's note or in a decision's body: a refusal is read for its closed code only.
  - A stop opens one pending decision of kind `question` on the task and leaves it `waiting`. The answer makes the task ready again, and
    the next run goes on after the stop only if the answer is the verdict `continue`: the word `stop` ends the step `failed` (code
    `rejected`, the kind's `rejected` hook first), and any other text is no verdict, so the person is asked again. A decision is bound to
    the stop and to the cycle it was opened in (its payload names the kind, the step and the cycle, which prepare_again advances), so
    an answer given before a step was prepared again never passes the stop of the new cycle, and a decision already handled passes
    nothing a second time.
  - A `reply` stop (PB24) waits for the person's text and any non-empty answer ends it, whatever it says: it is no verdict, and the text is kept with the decision
    in the store, never in the state. A question nobody answers lapses: code (never a person's word) resolves it `lapsed` by its `lapse_at`, the task runs again and
    asks once more with a reminder line before the question, and after the stop's `asks` questions the stop ends unanswered (the kind decides what that means).
  - The only stop that is not a reply is `review`, and a review is harmless to pass: any channel can say `continue`. So no step performs an external effect
    itself (a kind that declares one, `effectful`, is refused when it is registered). Every external effect goes through the effect gate: a kind's last step may be a Gate,
    which has no executor and opens an `effect` decision whose hash is the hash of the exact content (P8). The person approves that
    hash in the terminal or on the page and no other channel (runtime/ops.py approve), code reads the effect file by that hash and
    executes it (runtime/ops_step_effects.py), and only then is the task `done`. An effect answered instead of approved (the target
    changed: only code answers a step's approval) writes nothing and starts the task over from the gate's `redo` step.
  - The request of the task cancelled: the engine stops without a word of failure (Cancelled).
  - Nothing here runs a model, and nothing leaves the machine unless a kind's executor does it.

The engine is given a Context by the process that runs the task (runtime/ops_steps.py): `move`, `save`, `alive`, `decisions`, `now` and
the services a kind asks for. It calls the store through those callbacks and nothing else.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import dataclasses
import datetime
import errno
import hashlib
import importlib
import os
import re
import sys
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import quotes  # noqa: E402  (`unquoted`: the one reading of a pair of quotes)

OWNER = "runtime"                         # the agent of every step task (a copy of the store's STEP_OWNER; a test holds them equal)
STOPS = ("review", "draft-review", "reply")        # the words a kind's stops may use: the person reviews what was made (a draft of it, VQ-P11, is one more thing made); a reply stop waits for the person's text, which ends the stop whatever it says (PB24). No `approval`: see the module text
CONTINUE, STOP_WORD = "continue", "stop"  # the verdicts of a stop; any other answer is no verdict
VERDICTS = (CONTINUE, STOP_WORD)
LINK_ERRNOS = (errno.ELOOP, errno.ENOTDIR)  # what O_NOFOLLOW | O_DIRECTORY answers for a link where a folder must be (the platform's own numbers)
PLACEHOLDER = re.compile(r"<[^<>/]*>")
REL_PATH = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
VERDICT_LINE = "Answer \"continue\" to go on, or \"stop\" to end this step. Any other answer is no verdict: you will be asked again."
NOT_A_VERDICT = "Your last answer was neither \"continue\" nor \"stop\", so nothing went on. "
STATE_VERSION = 1
REPLY = "reply"                           # PB24: a stop that waits for the person's text; any non-empty answer ends it
LAPSED = "lapsed"                         # the resolution code writes on a reply question nobody answered in time (providers/store pending_lapse)
REPLY_LINE = "Reply to this message with your answer."
LAPSE_RANGE = (60, 7 * 86400)             # seconds a reply question may stay open before it lapses
ASKS_MAX = 5
BACK = "back"                             # what a StopRule `ready` answers when the answer cannot pass and the task goes back to the rule's `back` step (VQ-P11-2)
RESTART = "restart"                       # what a gate or a stop answers when the task starts over from an earlier step
KIND_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
STEP_NAME = re.compile(r"[a-z][a-z0-9-]{0,30}")
CODE = re.compile(r"[a-z][a-z0-9_]{1,40}")
FIELD = re.compile(r"[A-Za-z0-9_.\[\]-]{0,40}")
FOOTPRINT_MAX = 20                        # paths a kind may declare for one task (the store's STEP_FOOTPRINT_MAX)
BUILTIN = re.compile(r"step_[a-z0-9_]+\.py")


class StepFailure(Exception):
    """A step that stopped: a closed `code`, the `field` it names (never text), the `provider` word and what to do next
    (`next`: a command the person runs, or one fixed sentence). `detail` is the exact sentence of a service, which may quote an address, a subject or a file
    name: it is returned to the one who started the step (the engine's result) and is never stored, in the task's note or in its state (W2). `said` is `next` as a phrase,
    (key, fields), when it has one: it is kept in the failure record beside `next` and is not in the engine's result (runtime/refusal_note.py)."""

    def __init__(self, code: str, field: str = "", provider: str = "", next: str = "", *, detail: str = "", said=None):
        super().__init__(f"{code} {field}".strip())
        self.code, self.field, self.provider, self.next, self.detail, self.said = code, field, provider, next, detail, said


class Cancelled(Exception):
    """The request of the task was cancelled: the engine stops without a word of failure."""


class NothingToDo(Exception):
    """An executor found nothing to do (#1155): the task ends, neither done nor failed, with a closed `code` its kind declares
    (`Kind.nothing`), and the tasks that depend on it end the same way. Only an executor may end this way."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclasses.dataclass(frozen=True)
class Kind:
    """What a step kind declares.

    name        lowercase words joined by hyphens: the word the task row carries (`step_kind`)
    order       the names of the steps, in the order they run
    executors   {step: function(ctx, state) -> dict}: it does the step and returns its result, closed words and numbers; a step
                that stops for the person has no executor
    stops       the steps (a subset of STOPS) where the task waits for the person; each needs a decision builder
    decisions   {stop: function(ctx, state) -> {"title", "body"[, "payload"]}}: the question the person answers, in fixed words
    footprint   function(args) -> the project paths a task of this kind may write, as declared paths (a placeholder is a wildcard):
                derived from the kind, never from free text
    check       function(args) -> the arguments, checked and normalised; StepFailure("bad_args", field) when they are refused
    cleanup     {step: function(ctx, state)}: removes the files the step made, when it is prepared again
    side_steps  {step: function(state) -> bool}: a step that runs when it is due, is recorded like the others, never fails the task
                (its failure is recorded `skipped`) and is not listed in the summary
    errors      exception classes of the kind's own modules whose `code` and `field` become a StepFailure
    prepared    function(ctx, state, index): called after a step is prepared again, with the index of the first step reset
    rejected    {stop: function(ctx, state)}: what the kind does when the person answers `stop` at that stop (before the step fails with
                the code `rejected`); a stop with no hook only fails
    unattended  whether the dispatcher may start a task of this kind on its own (a routine, a round): False unless the kind says so; a
                task of a kind that is not unattended starts only by the person's own start (run-next, run-step)
    networked   whether a task of this kind reaches the network (the project script of package P9, with the destinations it declares): a routine
                whose flow holds one is made and changed only in the terminal or on the page (limit L33, runtime/ops_routines.py)
    brings_source  whether the kind's `source` argument names a source the tasks after it receive (`ingest`): a flow's task that
                depends on such a step receives that source (flow_files.sources_of), and the flow check counts it (runtime/flow_check.py)
    gates       {step: Gate}: the step that opens an external effect for the person's approval. At most one, and the last of the order;
                it has no executor. See Gate
    stop_rules  {stop: StopRule}: what a stop does besides asking (VQ-P11): it may be not due (a stop that is not due is recorded `done` with no question), an answer
                may send the task back to an earlier step, and the verdict `continue` may be refused by a check. See StopRule
    restarts    {(step, code): earlier step}: a failure of `step` with that code is not a failure of the task: the task is prepared again from the earlier step and the run goes on
                (VQ-P11-2: a draft's record that is gone or no longer the edit's)
    effectful   refused for every kind: no step performs an external effect itself. A review is passed by one word from any channel, and
                a step before it is no safer, so every external effect goes through a gate (a static test over runtime/step_*.py holds
                the kinds to it)
    routine_slot  function(args, workbench_root) -> a JSON object, or None: what a routine's approved content must hold for a task of this kind
                (runtime/routines.py `scripts`; steps.routine_slots): for the project script, its sha256, destinations, lock sha256 and the
                definition hash of the script image, so that a change to any of them stops the routine and asks
    vet         function(project, args, protected) -> None, or None: for a kind whose arguments name files of the project (a script and its
                hash), it reads them and raises StepFailure when they are not what the arguments say or may not be used. It runs when a plan
                is built and again before the plan is approved (steps.vet; runtime/ops_flows.py), so a hash written by hand is checked
                before anyone approves it, not only when the step runs
    nothing     the closed codes with which an executor of this kind may end the task "nothing to do" (NothingToDo); empty: it never does.
                A kind that declares one has written no file and opened no effect when it raises it: the steps before the one that raises write nothing
                of the project (nobody undoes them), and a gate is always the last step and has no executor
    """

    name: str
    order: tuple
    executors: dict
    stops: tuple = ()
    decisions: dict = dataclasses.field(default_factory=dict)
    footprint: Callable = lambda args: ()
    check: Callable = lambda args: args
    cleanup: dict = dataclasses.field(default_factory=dict)
    side_steps: dict = dataclasses.field(default_factory=dict)
    errors: tuple = ()
    prepared: Callable = None
    rejected: dict = dataclasses.field(default_factory=dict)
    unattended: bool = False
    brings_source: bool = False
    networked: bool = False
    gates: dict = dataclasses.field(default_factory=dict)
    effectful: tuple = ()
    vet: Callable = None
    routine_slot: Callable = None
    stop_rules: dict = dataclasses.field(default_factory=dict)
    restarts: dict = dataclasses.field(default_factory=dict)
    nothing: tuple = ()

    def steps(self) -> tuple:
        """The steps the summary lists: the order, without the side steps."""
        return tuple(n for n in self.order if n not in self.side_steps)


@dataclasses.dataclass(frozen=True)
class Gate:
    """The effect gate of a kind: its last step opens an external effect for the person's approval and executes nothing.

    word   the side-effect word of the effect kind (runtime/effects.py KINDS) whose module executes it at the approval
    open   function(ctx, state) -> {"title", "body", "payload_sha256"[, "payload"]}: the decision's title, its body (the exact content,
           the hash and the command that approves) and the sha256 of the effect document the approval covers
    redo   the step to start over from when the effect is answered and not approved (the target changed): the step that reads
    """

    word: str
    open: Callable
    redo: str


@dataclasses.dataclass(frozen=True)
class Ask:
    """What a StopRule `ready` answers when a `continue` is not the word on the stop: `line` leads the question that is asked again."""
    line: str


@dataclasses.dataclass(frozen=True)
class StopRule:
    """What a stop of a kind does besides asking the person (VQ-P11). Every part is optional; a stop with no rule asks every time and goes on at `continue`.

    due    function(state) -> bool: whether the stop asks at all; when it is false the stop is recorded `done` with the result {"waived": True} and nothing is asked
    back   (step, answer): an answer to the stop that is exactly `answer` (a code wrote it: an edit of the captions) prepares the task again from `step` and the run goes on from
           there; `step` is an earlier step that is not a stop or a side step
    verdict_line  the closing line of the stop's question in place of VERDICT_LINE (a stop whose `continue` means something the generic line does not say)
    lapse_after  (a `reply` stop only, PB24) seconds after which an unanswered question lapses (code resolves it `lapsed`, the task runs again)
    asks   (a `reply` stop only) how many questions the stop opens before it ends unanswered; with more than one, `lapse_after` and `again_line` are needed
    again_line  (a `reply` stop only) the line that leads every question after the first: a text, or a function(ctx) -> text for a line said in the project's language
    ready  function(ctx, state, found) -> None, BACK or Ask: called when the person answered `continue` (`found` is the answered decision: its payload names what the answer is about, its
           `actor` says who answered), before the stop is recorded `done`; BACK sends the task to the rule's `back` step (the answer is about something that is no longer there; a rule with
           no `back` that answers BACK is a programming error and raises), `Ask(line)` says the answer is not the word on this stop (it came from someone who could not see what it is about):
           the stop asks again, with `line` before the question, and fails nothing; a StepFailure it raises fails the stop, so the answer passes nothing (the decision is handled, and a
           retry of the task asks again)
    """

    due: Callable = None
    back: tuple = None
    ready: Callable = None
    verdict_line: object = None      # a text, or (a `reply` stop) a function(ctx) -> text
    lapse_after: int = None
    asks: int = 1
    again_line: object = None


@dataclasses.dataclass
class Context:
    """What the process that runs the task gives the engine.

    move(word, note, pending, resolve, state)   move the task (`running`, `waiting` with a pending decision, `failed`, `done`, or
                                                `nothing` with the code as the note) and
                                                store the engine's state with the move; returns {"pending_id"}; raises Cancelled when
                                                the request was cancelled
    save(state)                                 store the engine's state without moving the task; raises Cancelled likewise
    alive()                                     raises Cancelled when the request of the task was cancelled, and Stopped (a BaseException of the
                                                process that runs it) while a cancel or a stop of the task is under way (R18); write_file asks it
    decisions()                                 the task's pending decisions, [{"id", "status", "resolution", "answer", "payload"}]
    now()                                       the time as text (ISO 8601)
    footprint                                   the paths the task may write, as its kind declared them (write_file reads it)
    protected(path)                             whether a path may never be written (the sources folder): write_file refuses it
    services                                    {name: what a kind asks for}: the seams a test replaces
    """

    task_id: int
    request_id: int
    project: str
    args: dict
    move: Callable
    save: Callable
    alive: Callable
    decisions: Callable
    now: Callable
    footprint: tuple = ()
    protected: Callable = lambda path: False
    services: dict = dataclasses.field(default_factory=dict)


# --- the registry ------------------------------------------------------------------------------------------------------------

REGISTRY = {}


def check_kind(kind: Kind) -> None:
    """A kind is well formed or ValueError says how it is not: a name, an order of distinct step names, an executor for every step
    that does not stop, a decision for every stop, stops from the closed list, side steps that are steps, distinct "nothing to do" codes of the engine's shape."""
    if not isinstance(kind.name, str) or not KIND_NAME.fullmatch(kind.name) or len(kind.name) > 40:
        raise ValueError(f"step kind {kind.name!r}: a name is lowercase words joined by hyphens, at most 40 characters")
    order = tuple(kind.order)
    codes = tuple(kind.nothing)
    if len(set(codes)) != len(codes) or not all(isinstance(c, str) and CODE.fullmatch(c) for c in codes):
        raise ValueError(f"step kind {kind.name}: its `nothing` codes are distinct codes")
    if not order or len(set(order)) != len(order) or not all(isinstance(n, str) and STEP_NAME.fullmatch(n) for n in order):
        raise ValueError(f"step kind {kind.name}: its order is a list of distinct step names")
    unknown = [s for s in kind.stops if s not in STOPS or s not in order]
    if unknown:
        raise ValueError(f"step kind {kind.name}: a stop is one of {', '.join(STOPS)} and a step of its order: {unknown[0]}")
    for name in order:
        if name in kind.stops:
            if name not in kind.decisions:
                raise ValueError(f"step kind {kind.name}: the stop {name} has no decision")
        elif name in kind.gates:
            continue
        elif name not in kind.executors:
            raise ValueError(f"step kind {kind.name}: the step {name} has no executor")
    extra = [n for n in list(kind.executors) + list(kind.decisions) + list(kind.side_steps) + list(kind.cleanup) if n not in order]
    if extra:
        raise ValueError(f"step kind {kind.name}: {extra[0]} is not a step of its order")
    if any(n in kind.stops for n in kind.side_steps) or len(kind.side_steps) == len(order):
        raise ValueError(f"step kind {kind.name}: a side step is not a stop, and some step is not a side step")
    _check_effects(kind, order)
    _check_stop_rules(kind, order)


def _check_stop_rules(kind: Kind, order: tuple) -> None:
    """The rules of the stops (VQ-P11): each names a stop of the kind, and a `back` names an earlier step that is neither a stop nor a side step. The `restarts` of a kind are checked
    here too: each key is a step that runs an executor and a failure code, each target an earlier step that is neither a stop nor a side step."""
    for name, rule in kind.stop_rules.items():
        if name not in kind.stops or not isinstance(rule, StopRule):
            raise ValueError(f"step kind {kind.name}: a stop rule is for a stop, and is a StopRule: {name}")
        _check_reply_rule(kind, name, rule)
        if rule.back is not None:
            ok = isinstance(rule.back, tuple) and len(rule.back) == 2 and isinstance(rule.back[1], str) and rule.back[1].strip() and rule.back[0] in order[:order.index(name)]
            if not ok or rule.back[0] in kind.side_steps or rule.back[0] in kind.stops:
                raise ValueError(f"step kind {kind.name}: the `back` of {name} is (an earlier step that is not a stop or a side step, the answer)")
    for key, target in kind.restarts.items():
        ok = isinstance(key, tuple) and len(key) == 2 and isinstance(key[0], str) and isinstance(key[1], str) and key[1] and key[0] in kind.executors and key[0] in order and key[0] not in kind.side_steps
        if not ok:
            raise ValueError(f"step kind {kind.name}: a `restarts` key is (a step of the kind that runs an executor, a failure code): {key!r}")
        if target not in order[:order.index(key[0])] or target in kind.side_steps or target in kind.stops:
            raise ValueError(f"step kind {kind.name}: the `restarts` target of {key[0]} is an earlier step that is not a stop or a side step: {target!r}")


def _check_reply_rule(kind: Kind, name: str, rule: StopRule) -> None:
    """The fields of a StopRule that only a `reply` stop has (PB24)."""
    if name != REPLY:
        if rule.lapse_after is not None or rule.asks != 1 or rule.again_line is not None:
            raise ValueError(f"step kind {kind.name}: `lapse_after`, `asks` and `again_line` are for a reply stop: {name}")
        return
    if rule.back is not None or rule.ready is not None:
        raise ValueError(f"step kind {kind.name}: a reply stop has no `back` and no `ready`: {name}")
    if rule.lapse_after is not None and (type(rule.lapse_after) is not int or not LAPSE_RANGE[0] <= rule.lapse_after <= LAPSE_RANGE[1]):
        raise ValueError(f"step kind {kind.name}: `lapse_after` of {name} is a whole number of seconds from {LAPSE_RANGE[0]} to {LAPSE_RANGE[1]}")
    if type(rule.asks) is not int or not 1 <= rule.asks <= ASKS_MAX:
        raise ValueError(f"step kind {kind.name}: `asks` of {name} is a whole number from 1 to {ASKS_MAX}")
    again = rule.again_line
    if rule.asks > 1 and (rule.lapse_after is None or not (callable(again) or (isinstance(again, str) and again.strip()))):
        raise ValueError(f"step kind {kind.name}: a reply stop that asks more than once needs `lapse_after` and an `again_line`: {name}")


def _check_effects(kind: Kind, order: tuple) -> None:
    """The rules about external effects (P8). A gate is the last step of the order, has no executor and is not a stop or a side step, its
    `redo` is an earlier step, and there is at most one. `effectful` is refused for every kind: no step performs an external effect
    itself (the field exists so that a kind which tries to declare one is refused, with the reason, and not ignored)."""
    if len(kind.gates) > 1:
        raise ValueError(f"step kind {kind.name}: a kind has at most one gate")
    for name, gate in kind.gates.items():
        if name != order[-1] or name in kind.executors or name in kind.stops or name in kind.side_steps or not isinstance(gate, Gate) \
                or not callable(gate.open) or not isinstance(gate.word, str) or not gate.word:
            raise ValueError(f"step kind {kind.name}: the gate {name} is the last step, has no executor, is not a stop or a side step, and is a Gate")
        if gate.redo not in order[:order.index(name)] or gate.redo in kind.side_steps or gate.redo in kind.stops:
            raise ValueError(f"step kind {kind.name}: the gate's redo is an earlier step that is not a stop or a side step")
    if kind.effectful:
        raise ValueError(f"step kind {kind.name}: a step task performs no external effect itself, whatever the step and whether or not "
                         "the kind starts on its own: a review is passed by one word from any channel, so every external effect goes "
                         "through the effect gate (the hash of the exact content, from the terminal or the page)")


def register(kind: Kind) -> Kind:
    """Add a kind to the registry. A name taken, or a kind that is not well formed: ValueError."""
    check_kind(kind)
    if kind.name in REGISTRY:
        raise ValueError(f"step kind {kind.name} is registered already")
    REGISTRY[kind.name] = kind
    return kind


def load_builtin() -> list:
    """Import every runtime/step_*.py so that its kind registers itself; returns the kind names registered. The modules are
    the checkout's own: the engine names none of them."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    for name in sorted(os.listdir(HERE)):
        if BUILTIN.fullmatch(name):
            found = getattr(importlib.import_module(name[:-3]), "KIND", None)    # a module already imported registered itself once
            if isinstance(found, Kind) and found.name not in REGISTRY:
                register(found)
    return sorted(REGISTRY)


def sourcing_kinds() -> tuple:
    """The names of the registered kinds that bring a source in (Kind.brings_source), sorted."""
    load_builtin()
    return tuple(sorted(n for n, k in REGISTRY.items() if k.brings_source))


def kind_of(name) -> Kind:
    """The registered kind of that name, or StepFailure(unknown_kind): a task whose kind this checkout does not have fails."""
    if name not in REGISTRY:
        load_builtin()
    if name not in REGISTRY:
        raise StepFailure("unknown_kind", "step")
    return REGISTRY[name]


# --- the task a plan or a request adds -----------------------------------------------------------------------------------------


def footprint_of(kind: Kind, args: dict) -> list:
    """The paths a task of this kind with these arguments may write, as the kind declares them: sorted, distinct, at most
    FOOTPRINT_MAX. A kind that declares something else than relative paths is refused by the store's checks."""
    found = list(kind.footprint(args) or ())
    if len(found) > FOOTPRINT_MAX or not all(isinstance(p, str) for p in found):
        raise StepFailure("bad_footprint", "footprint")
    return sorted(set(found))


def routine_slots(tasks, workbench_root: str) -> list:
    """The entries a routine's approved content holds for the step tasks of a flow (Kind.routine_slot), each with the task's key. A
    task of a kind that has none, or a skill task, gives nothing. A kind this checkout does not have is skipped here (the limit of
    runtime/ops_routines.py local_reason refuses it)."""
    out = []
    for t in tasks or []:
        if isinstance(t, dict) and t.get("step"):
            try:
                kind = kind_of(t["step"])
            except StepFailure:
                continue
            found = kind.routine_slot(t.get("args") if isinstance(t.get("args"), dict) else {}, workbench_root) if kind.routine_slot else None
            if found is not None:
                out.append({"key": t.get("key"), "kind": kind.name, **found})
    return out


def vet(project: str, kind_name: str, args, protected=lambda path: False) -> None:
    """Run the kind's vet hook over a task's arguments in a project (nothing for a kind that has none). StepFailure when it refuses."""
    kind = kind_of(kind_name)
    if kind.vet is not None:
        kind.vet(project, args if isinstance(args, dict) else {}, protected)


ACCOUNT_ARGS = {"send-email": ("account", "reply", "reply_pin", "channel", "sender")}      # a kind that is also a plain kind (the outbox's send) and has arguments only an operation writes (W2)
ACCOUNT_WORDS = ("calendar", "mailbox", "files", "tasks")      # the gate words of a step kind that is only ever a write to the person's own accounts; account_start.WORDS also holds `send`, whose kind `send-email` is the outbox's too and is told apart by ACCOUNT_ARGS


ACCOUNT_ARGS_SHOWN = ("operation", "account", "calendar", "folder", "event", "file", "attachment", "list")      # the arguments of an account write that are closed words, names `accounts` gives and ids


def is_account_step(kind_name, args=None) -> bool:
    """Whether a step task writes to the person's own accounts: its kind has a gate that opens an effect whose word is in ACCOUNT_WORDS, or its kind is also a plain
    kind (ACCOUNT_ARGS) and its arguments carry one that only an operation writes (an e-mail from the person's own account: the outbox's `send-email` without them).
    False for an unknown kind and for None."""
    try:
        if any(gate.word in ACCOUNT_WORDS for gate in kind_of(kind_name).gates.values()):
            return True
    except StepFailure:
        return False
    return isinstance(args, dict) and any(name in args for name in ACCOUNT_ARGS.get(kind_name, ()))


def public_args(args, kind_name=None) -> dict:
    """The arguments of an account write as a reader who may not read the person's own mail, calendar and files sees them: only the closed ones
    (ACCOUNT_ARGS_SHOWN, words, numbers and ids). The title, the notes, the text, a file's name, a path and a sender are the person's or someone else's words.
    A kind that is also a plain kind (ACCOUNT_ARGS) shows none: its arguments are the addresses, the subject, the text and who asked."""
    if kind_name in ACCOUNT_ARGS:
        return {}
    return {key: value for key, value in (args if isinstance(args, dict) else {}).items() if key in ACCOUNT_ARGS_SHOWN and isinstance(value, (str, int)) and not isinstance(value, bool)}


def plan_task(kind_name: str, args, *, key: str, title: str, text: str, depends_on=(), milestone: bool = False, account_write: bool = False) -> dict:
    """A plan's task for a step: {"key", "step", "args", "footprint", "agent", "title", "text", "depends_on", "milestone",
    "web"}. The arguments are the kind's checked ones, so the plan hash (runtime/plan.py plan_hash) covers exactly what will run;
    the footprint is derived from the kind and the arguments. StepFailure when the kind is unknown or the arguments are refused."""
    kind = kind_of(kind_name)
    if not account_write and any(gate.word in ACCOUNT_WORDS for gate in kind.gates.values()):
        raise StepFailure("not_plannable", "step", "", "a change to the person's own account is started by its own operation, never by a plan or a flow")
    if not account_write and isinstance(args, dict) and any(name in args for name in ACCOUNT_ARGS.get(kind.name, ())):
        raise StepFailure("not_plannable", "step", "", "an e-mail from the person's own account is started by its own operation, never by a plan or a flow")
    checked = kind.check(args if args is not None else {})
    if not isinstance(checked, dict):
        raise StepFailure("bad_args", "args")
    return {"key": key, "step": kind.name, "args": checked, "footprint": footprint_of(kind, checked), "agent": OWNER,
            "title": title, "text": text, "depends_on": list(depends_on), "milestone": bool(milestone), "web": False}


def add_task(store, conn, kind_name: str, args, *, key: str, title: str, text: str, request_id=None, depends_on=None,
             milestone: bool = False, account_write: bool = False) -> dict:
    """Add a step task through the store (store.step_task_add) with the arguments the kind checked and the footprint it derived.
    Returns the store's {"request", "task", "state"}."""
    planned = plan_task(kind_name, args, key=key, title=title, text=text, depends_on=depends_on or (), milestone=milestone, account_write=account_write)
    return store.step_task_add(conn, key=key, title=title, text=text, step=planned["step"], args=planned["args"],
                               footprint=planned["footprint"], request_id=request_id, depends_on=depends_on, milestone=milestone)


# --- the state ------------------------------------------------------------------------------------------------------------------


def new_state(kind: Kind) -> dict:
    return {"version": STATE_VERSION, "kind": kind.name, "steps": {}, "failure": None, "decisions": {}, "cycle": 0, "handled": {}}


def state_of(kind: Kind, stored) -> dict:
    """The engine's state of a task: new when the task never ran, else the stored one. StepFailure(state_unreadable) when what is
    stored is not the state of this kind."""
    if stored is None:
        return new_state(kind)
    if not isinstance(stored, dict) or stored.get("version") != STATE_VERSION or stored.get("kind") != kind.name \
            or not isinstance(stored.get("steps"), dict) or not isinstance(stored.get("decisions"), dict):
        raise StepFailure("state_unreadable", "step_state")
    return stored


def step_status(state: dict, name: str) -> str:
    return (state["steps"].get(name) or {}).get("status", "pending")


def summary(kind: Kind, state: dict) -> dict:
    """Every step and its status, in order: what a shell shows of the task."""
    return {name: step_status(state, name) for name in kind.steps()}


def next_step(kind: Kind, state: dict):
    """The first step that is not done, or None."""
    for name in kind.steps():
        if step_status(state, name) != "done":
            return name
    return None


# --- what a failure is -----------------------------------------------------------------------------------------------------------


def failure_record(name: str, failure: StepFailure, at: str) -> dict:
    code = failure.code if CODE.fullmatch(failure.code or "") else "failed"
    return {"step": name, "code": code, "field": failure.field if FIELD.fullmatch(failure.field or "") else "",
            "provider": failure.provider if CODE.fullmatch(failure.provider or "") else "", "next": failure.next, "at": at, **({"said": list(failure.said)} if failure.said else {})}


START_AGAIN = "STEP_START_AGAIN"      # the phrase of a failure that names nothing to do: no step has an effect outside before its approval, so to start it again is safe
START_AGAIN_SENTENCE = "Start this step again. If it stops in the same place, cancel this request."      # its English, the phrase table's (a test compares them)


def with_next(failure: StepFailure) -> StepFailure:
    """The failure as the engine keeps it: one with no `next` of its own gets the one fixed sentence, with its `said`."""
    if not failure.next:
        failure.next, failure.said = START_AGAIN_SENTENCE, (START_AGAIN, {})
    return failure


def note_of(step: str, failure: StepFailure) -> str:
    """The task's note for a failed step: the step, the closed code, the field it names and the sentence that says what to do."""
    return note_text(failure_record(step, failure, ""))


def note_text(record: dict) -> str:
    """The note a failure record makes: what runtime/refusal_note.py compares a stored note with."""
    text = f"{record['step']}: {record['code']}" + (f" {record['field']}" if record["field"] else "")
    return text + (f" -- {record['next']}" if record["next"] else "")


FAILURE_NOTE = re.compile(rf"{STEP_NAME.pattern}: {CODE.pattern}(?: {FIELD.pattern})? -- ")      # what note_text makes, up to the sentence


def quotes_failure(text) -> bool:
    """Whether a text holds the note of a failed step with the sentence after its code: `prepare: name_taken name -- ...`. An old answer of the conversation is a text
    and nothing else, so its form is all there is to tell by, and the note of a step that writes to no account counts too."""
    return isinstance(text, str) and FAILURE_NOTE.search(text) is not None


# --- running -------------------------------------------------------------------------------------------------------------------


def _execute(ctx: Context, kind: Kind, state: dict, name: str) -> dict:
    """One step's executor; whatever goes wrong inside it is a StepFailure with a closed code. Cancelled passes through, and so does a
    NothingToDo with a code the kind declares, from a step that is not a side step."""
    try:
        outcome = kind.executors[name](ctx, state)
    except (StepFailure, Cancelled):
        raise
    except NothingToDo as e:
        if e.code not in kind.nothing or name in kind.side_steps:
            raise StepFailure("undeclared_outcome", name[:40]) from None
        raise
    except kind.errors as e:
        raise StepFailure(getattr(e, "code", "failed"), getattr(e, "field", "")) from None
    except OSError:   # a full disk, a folder that cannot be written: a closed word, never the system's message
        raise StepFailure("io_error", "") from None
    except (KeyError, TypeError, AttributeError, ValueError, IndexError, RecursionError):   # a result that has not the shape its step promises
        raise StepFailure("step_output_invalid", name[:40]) from None
    except Exception:   # a bug of the kind: the failure is a closed record on the step, never its message
        raise StepFailure("step_error", name[:40]) from None
    if not isinstance(outcome, dict):
        raise StepFailure("step_output_invalid", name[:40])
    return outcome


def verdict_of(answer):
    """The verdict an answer is: `continue` or `stop` when the whole answer is that word (case, a closing full stop and one pair of quotes around it
    aside: `quotes.unquoted`), else None. Free text is never a verdict."""
    text = (answer or "").strip().rstrip(".").strip()
    inner = quotes.unquoted(text)
    if inner is not None:
        text = inner.strip().rstrip(".").strip()
    text = text.casefold()
    return text if text in VERDICTS else None


def _decision_of(ctx: Context, kind: Kind, state: dict, name: str):
    """The newest pending decision of this task that is for this stop of this kind in the stop's current cycle and that no run has
    handled yet, or None. A decision names its kind, step and cycle in its payload, so it is found again whatever the state recorded,
    and a decision of an earlier cycle (before prepare_again) or one already handled is never found."""
    want = {"kind": kind.name, "step": name}
    cycle, handled = state.get("cycle", 0), (state.get("handled") or {}).get(name, 0)
    mine = [d for d in ctx.decisions() if (d.get("payload") or {}).get("step") == want
            and (d.get("payload") or {}).get("cycle", 0) == cycle and d["id"] > handled]
    return max(mine, key=lambda d: d["id"]) if mine else None


def _guarded(name: str, build: Callable, *args):
    """Call a kind's function for a step; whatever it raises but a StepFailure or Cancelled is a closed failure of the step."""
    try:
        return build(*args)
    except (StepFailure, Cancelled):
        raise
    except Exception:
        raise StepFailure("step_error", name[:40]) from None


def _stop_at(ctx: Context, kind: Kind, state: dict, name: str):
    """A stop. The person answered its decision with `continue`: the step is done and None is returned, the run goes on. With `stop`:
    the kind's hook, then the step fails (`rejected`). With any other text: no verdict, a new decision says so. Otherwise the decision is
    opened (the task becomes `waiting` with it, and any other open decision of the task is cancelled) and the stop is returned.
    A kind's StopRule (VQ-P11) adds three things: a stop that is not due is `done` with no question, an answer that is the rule's `back` words
    prepares the task again from the rule's step (RESTART), and the check `ready` runs before `continue` passes the stop."""
    rule = kind.stop_rules.get(name)
    if rule is not None and rule.due is not None and not _guarded(name, rule.due, state):
        state["steps"][name] = {"status": "done", "at": ctx.now(), "result": {"waived": True}}
        state["decisions"].pop(name, None)
        ctx.save(state)
        return None
    if name == REPLY:
        return _reply_at(ctx, kind, state, name, rule)
    found = _decision_of(ctx, kind, state, name)
    lead = ""
    if found is not None and found.get("status") == "resolved" and found.get("resolution") == "answered":
        state.setdefault("handled", {})[name] = found["id"]          # one decision passes or ends the stop once
        if rule is not None and rule.back is not None and (found.get("answer") or "").strip() == rule.back[1]:
            prepare_again(ctx, kind, state, rule.back[0])
            return RESTART
        verdict = verdict_of(found.get("answer"))
        if verdict == CONTINUE:
            checked = _guarded(name, rule.ready, ctx, state, found) if rule is not None and rule.ready is not None else None
            if isinstance(checked, str) and checked == BACK:
                if rule.back is None:
                    raise ValueError(f"step kind {kind.name}: the stop {name} answered BACK from `ready` and has no `back` step")      # a programming error, never a pass
                prepare_again(ctx, kind, state, rule.back[0])
                return RESTART
            if not isinstance(checked, Ask):
                state["steps"][name] = {"status": "done", "at": ctx.now(), "result": {}}
                state["decisions"].pop(name, None)
                state["failure"] = None
                ctx.save(state)
                return None
            lead = checked.line.strip() + "\n\n"      # the answer was not the word on this stop: it is asked again, with the line first
        elif verdict == STOP_WORD:
            if name in kind.rejected:
                _guarded(name, kind.rejected[name], ctx, state)
            raise StepFailure("rejected", name[:40], "", "retry the task to be asked again, or prepare the step again")
        else:
            lead = NOT_A_VERDICT
    built = _guarded(name, kind.decisions[name], ctx, state)
    pending = {"kind": "question", "title": built["title"], "body": lead + built["body"] + "\n\n" + ((rule.verdict_line if rule is not None and rule.verdict_line else None) or VERDICT_LINE),
               "payload": {**(built.get("payload") or {}), "step": {"kind": kind.name, "step": name},
                           "cycle": state.get("cycle", 0), "verdicts": list(VERDICTS)}}
    state["steps"][name] = {"status": "waiting", "at": ctx.now(), "result": {}}
    state["failure"] = None
    moved = ctx.move("waiting", None, pending, None, state)
    state["decisions"][name] = moved["pending_id"]
    ctx.save(state)
    return {"ok": True, "stopped": name, "pending": moved["pending_id"]}


def _said(value, ctx: Context) -> str:
    """A rule's line: the text, or what the function it is gives for this run."""
    return (value(ctx) if callable(value) else value) or ""


def _iso(moment: datetime.datetime) -> str:
    return moment.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")


def _reply_at(ctx: Context, kind: Kind, state: dict, name: str, rule):
    """A reply stop (PB24): it asks, and any non-empty answer ends it, whatever it says; the text is the decision's, never the state's (the step's result holds
    {"answered", "decision", "asks", "first"}). A question nobody answered by its `lapse_at` is resolved `lapsed` by code (the store's pending_lapse), and the next run
    asks again with the rule's `again_line` before the question, or, after the rule's `asks` questions, ends the stop unanswered. `lapse_at` is fixed from the first
    question (`first + n * lapse_after`), so a late run does not move it."""
    found = _decision_of(ctx, kind, state, name)
    res = (state["steps"].get(name) or {}).get("result") or {}
    asked, first = int(res.get("asks", 0)), res.get("first")
    lead = ""
    if found is not None and found.get("status") == "resolved":
        state.setdefault("handled", {})[name] = found["id"]          # one decision passes or ends the stop once
        resolution = found.get("resolution")
        answered = resolution == "answered" and (found.get("answer") or "").strip() != ""
        limit = rule.asks if rule is not None else 1
        if answered or (resolution == LAPSED and asked >= limit):
            state["steps"][name] = {"status": "done", "at": ctx.now(), "result": {"answered": answered, "decision": found["id"], "asks": asked, "first": first}}
            state["decisions"].pop(name, None)
            state["failure"] = None
            ctx.save(state)
            return None
        if resolution == LAPSED and rule is not None:
            lead = _said(rule.again_line, ctx).strip() + "\n\n"
    built = _guarded(name, kind.decisions[name], ctx, state)
    if first is None:
        first = ctx.now()
    payload = {**(built.get("payload") or {}), "step": {"kind": kind.name, "step": name}, "cycle": state.get("cycle", 0), "reply": True}
    if rule is not None and rule.lapse_after is not None:
        start = datetime.datetime.fromisoformat(first)
        payload["lapse_at"] = _iso(start + datetime.timedelta(seconds=(asked + 1) * rule.lapse_after))
    closing = _said(rule.verdict_line, ctx) if rule is not None and rule.verdict_line else REPLY_LINE
    pending = {"kind": "question", "title": built["title"], "body": lead + built["body"] + "\n\n" + closing, "payload": payload}
    state["steps"][name] = {"status": "waiting", "at": ctx.now(), "result": {"asks": asked + 1, "first": first}}
    state["failure"] = None
    moved = ctx.move("waiting", None, pending, None, state)
    state["decisions"][name] = moved["pending_id"]
    ctx.save(state)
    return {"ok": True, "stopped": name, "pending": moved["pending_id"]}


def _gate_at(ctx: Context, kind: Kind, state: dict, name: str):
    """The effect gate. When the gate's decision was resolved: `approved` (code executed the effect and the task is done: the step is
    recorded done), or `answered` (the target changed) or `sent_back` (a no to the week's topics): nothing was written, so the steps from the gate's `redo` are
    prepared again and RESTART is returned, the run going on from there). Otherwise the decision is opened: kind `effect`, its hash the
    one the kind's `open` gave, bound to the stop and the cycle like a stop's (the task becomes `waiting` with it) and the stop is
    returned. Nothing is executed here."""
    gate = kind.gates[name]
    found = _decision_of(ctx, kind, state, name)
    if found is not None and found.get("status") == "resolved":
        state.setdefault("handled", {})[name] = found["id"]
        if found.get("resolution") == "approved":
            state["steps"][name] = {"status": "done", "at": ctx.now(), "result": {}}
            state["decisions"].pop(name, None)
            state["failure"] = None
            ctx.save(state)
            return None
        prepare_again(ctx, kind, state, gate.redo)
        return RESTART
    built = _guarded(name, gate.open, ctx, state)
    pending = {"kind": "effect", "title": built["title"], "body": built["body"], "payload_sha256": built["payload_sha256"],
               "payload": {**(built.get("payload") or {}), "step": {"kind": kind.name, "step": name},
                           "cycle": state.get("cycle", 0), "gate": gate.word}}
    state["steps"][name] = {"status": "waiting", "at": ctx.now(), "result": {}}
    state["failure"] = None
    moved = ctx.move("waiting", None, pending, None, state)
    state["decisions"][name] = moved["pending_id"]
    ctx.save(state)
    return {"ok": True, "stopped": name, "pending": moved["pending_id"]}


def _side_step(ctx: Context, kind: Kind, state: dict, name: str) -> None:
    """Run a side step when it is due and not done. A failure is recorded as `skipped` with its closed code and field and nothing
    else moves: not the task, not a decision that may be open, not the failure of the task."""
    if step_status(state, name) == "done" or not kind.side_steps[name](state):
        return
    ctx.alive()
    try:
        outcome = _execute(ctx, kind, state, name)
    except StepFailure as failure:
        state["steps"][name] = {"status": "skipped", "at": ctx.now(), "result": {
            "code": failure_record(name, failure, "")["code"], "field": failure_record(name, failure, "")["field"]}}
    else:
        state["steps"][name] = {"status": "done", "at": ctx.now(), "result": outcome}
    ctx.save(state)


def run(ctx: Context, kind: Kind, state: dict) -> dict:
    """Run the steps from the first that is not done, until a stop, a failure or the end. The task is `running` while this runs
    (the process that runs it claimed it). Returns {"ok": True, "done": True, "steps"} at the end (the task is `done`),
    {"ok": True, "stopped": step, "pending": id, "steps"} at a stop (the task is `waiting`), {"ok": True, "nothing": code, "steps"}
    when an executor found nothing to do (the task is `cancelled` with the code; neither `done` nor `failed`), or {"ok": False, "failed": step,
    "code", "field", "next", "steps"} (the task is `failed` and resumes at that step); a cancelled request gives {"ok": False,
    "failed": None, "code": "cancelled", ...}. It never raises for a step."""
    name, result = None, {"ok": True, "done": True}
    try:
        while True:
            restart = False
            for name in kind.order:
                if name in kind.side_steps:
                    _side_step(ctx, kind, state, name)
                    continue
                if step_status(state, name) == "done":
                    continue
                ctx.alive()
                if name in kind.gates:
                    stopped = _gate_at(ctx, kind, state, name)
                    if stopped == RESTART:
                        restart = True
                        break
                    if stopped is not None:
                        result = stopped
                        break
                    continue
                if name in kind.stops:
                    stopped = _stop_at(ctx, kind, state, name)
                    if stopped == RESTART:
                        restart = True
                        break
                    if stopped is not None:
                        result = stopped
                        break
                    continue
                try:
                    outcome = _execute(ctx, kind, state, name)
                except NothingToDo as ended:
                    state["steps"][name] = {"status": "nothing", "at": ctx.now(), "result": {"code": ended.code}}
                    state["failure"] = None
                    ctx.alive()      # a stop or a cancel at this moment wins and ends the task as today
                    ctx.move("nothing", ended.code, None, None, state)
                    result = {"ok": True, "nothing": ended.code}
                    break
                except StepFailure as failure:
                    back = kind.restarts.get((name, failure.code))
                    if back is None:
                        raise
                    prepare_again(ctx, kind, state, back)
                    restart = True
                    break
                state["steps"][name] = {"status": "done", "at": ctx.now(), "result": outcome}
                state["failure"] = None
                ctx.save(state)
            else:
                ctx.alive()
                state["failure"] = None
                ctx.move("done", None, None, None, state)
            if not restart:
                break
    except StepFailure as failure:
        name = name or kind.order[0]
        with_next(failure)
        state["steps"][name] = {"status": "failed", "at": ctx.now(), "result": {}}
        state["failure"] = failure_record(name, failure, ctx.now())
        try:
            ctx.move("failed", note_of(name, failure), None, None, state)
        except Cancelled:
            return {"ok": False, "failed": None, "code": "cancelled", "field": "", "next": "", "steps": summary(kind, state)}
        return {"ok": False, "failed": name, "code": state["failure"]["code"], "field": state["failure"]["field"],
                "next": failure.next, **({"detail": failure.detail} if failure.detail else {}), "steps": summary(kind, state)}
    except Cancelled:
        return {"ok": False, "failed": None, "code": "cancelled", "field": "", "next": "", "steps": summary(kind, state)}
    return {**result, "steps": summary(kind, state)}


def prepare_again(ctx: Context, kind: Kind, state: dict, step: str) -> dict:
    """Start the task over from `step`: that step and every later one become pending, the files they made are removed (the kind's
    cleanup), and a decision recorded for them is forgotten. A side step is not prepared here. The caller moves the task
    (a failed task is retried); this changes only the engine's state. Returns {"reset": the steps that were reset}."""
    if step not in kind.order or step in kind.side_steps:
        raise StepFailure("unknown_step", "step")
    start = kind.order.index(step)
    reset = [n for n in kind.order[start:] if n in state["steps"]]
    for name in kind.order[start:]:
        if name in kind.cleanup:
            kind.cleanup[name](ctx, state)
        state["steps"].pop(name, None)
        state["decisions"].pop(name, None)
    state["cycle"] = state.get("cycle", 0) + 1       # a decision of the cycle before never passes a stop of this one
    if kind.prepared is not None:
        kind.prepared(ctx, state, start)
    state["failure"] = None
    ctx.save(state)
    return {"reset": reset}


def _segment(pattern: str):
    return re.compile("[^/]+".join(re.escape(p) for p in PLACEHOLDER.split(pattern)))


def in_footprint(footprint, rel: str) -> bool:
    """Whether the relative path is one a task may write: it matches a declared path of its footprint, a placeholder standing for one
    path segment, or lies under a declared folder (a path ending in "/")."""
    parts = rel.split("/")
    for declared in footprint:
        folder = declared.endswith("/")
        want = declared.rstrip("/").split("/")
        if (len(parts) > len(want) if folder else len(parts) == len(want)) and \
                all(_segment(w).fullmatch(have) for w, have in zip(want, parts)):
            return True
    return False


def read_file(ctx: Context, rel: str, limit: int) -> bytes:
    """The one way a kind reads a file of the project: a plain relative path (as write_file's), opened component by component from a
    descriptor of the project's folder with O_NOFOLLOW, so that a link anywhere on the way (a linked folder included) is refused, and
    never a path the context protects (the sources folder, checked on the path as given and on the real one). The file must be a regular
    file; at most `limit` bytes are returned, and one byte more means it was over (StepFailure too_large). StepFailure: bad_path,
    protected_path, missing (not there, not a regular file, or a link), path_unsafe, too_large."""
    if not isinstance(rel, str) or not REL_PATH.fullmatch(rel) or any(p in (".", "..") for p in rel.split("/")):
        raise StepFailure("bad_path", "path")
    root = os.path.realpath(ctx.project)
    full = os.path.join(root, *rel.split("/"))
    if ctx.protected(full) or ctx.protected(os.path.realpath(full)):
        raise StepFailure("protected_path", "path")
    opened = []
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        opened.append(fd)
        parts = rel.split("/")
        for part in parts[:-1]:
            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            opened.append(fd)
        last = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        opened.append(last)
        if os.fstat(last).st_mode & 0o170000 != 0o100000:     # not a regular file
            raise StepFailure("missing", "path")
        with os.fdopen(os.dup(last), "rb") as f:
            data = f.read(limit + 1)
    except StepFailure:
        raise
    except OSError as e:
        raise StepFailure("path_unsafe" if e.errno in LINK_ERRNOS else "missing", "path") from None
    finally:
        for descriptor in opened:
            os.close(descriptor)
    if len(data) > limit:
        raise StepFailure("too_large", "path")
    return data


def write_file(ctx: Context, rel: str, data: bytes) -> dict:
    """Write one file in the project: the one way a kind writes. The path is relative and plain (letters, digits, dots, hyphens and
    underscores in segments), must lie inside the footprint the kind declared for the task, and may not be, or lie inside, what the
    context protects (the sources folder, limits L23 and L26). Every folder on the way is opened with O_NOFOLLOW (a link anywhere is
    refused) and the file is made under a temporary name and renamed over its place, so a reader never sees half a file. Returns
    {"path", "bytes", "sha256"}. A task that was stopped or whose request was cancelled writes nothing: `ctx.alive()` is asked first (R18).
    StepFailure: bad_path, outside_footprint, protected_path, path_unsafe, io_error."""
    import hashlib
    ctx.alive()
    if not isinstance(rel, str) or not REL_PATH.fullmatch(rel) or any(p in (".", "..") for p in rel.split("/")) \
            or not isinstance(data, (bytes, bytearray)):
        raise StepFailure("bad_path", "path")
    if not in_footprint(ctx.footprint, rel):
        raise StepFailure("outside_footprint", "path")
    root = os.path.realpath(ctx.project)
    parts = rel.split("/")
    if ctx.protected(os.path.join(root, *parts)):
        raise StepFailure("protected_path", "path")
    opened = []
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        opened.append(fd)
        for part in parts[:-1]:
            try:
                os.mkdir(part, 0o755, dir_fd=fd)
            except FileExistsError:
                pass
            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            opened.append(fd)
        temporary = f".tmp-{os.getpid()}-{os.urandom(4).hex()}"
        out = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=fd)
        try:
            with os.fdopen(out, "wb") as f:
                f.write(bytes(data))
            os.replace(temporary, parts[-1], src_dir_fd=fd, dst_dir_fd=fd)
        except BaseException:
            try:
                os.unlink(temporary, dir_fd=fd)
            except OSError:
                pass
            raise
    except OSError as e:
        raise StepFailure("path_unsafe" if e.errno in LINK_ERRNOS else "io_error", "path") from None
    finally:
        for descriptor in opened:
            os.close(descriptor)
    return {"path": rel, "bytes": len(data), "sha256": hashlib.sha256(bytes(data)).hexdigest()}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    print(__doc__.strip(), file=sys.stdout if argv in (["--help"], ["-h"]) else sys.stderr)
    return 0 if argv in (["--help"], ["-h"]) else 2


if __name__ == "__main__":
    sys.exit(main())
