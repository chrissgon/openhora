"""Tests of the effect gate of the step engine (runtime/steps.py, package P8) and of the rule that a review is harmless to pass: a kind
whose last step is a Gate opens an `effect` decision with the hash of the exact content and executes nothing; an effect answered
and not approved starts the task over from the step that reads; and a kind that declares a step performing an external effect
itself after a stop, or while it starts on its own, is refused when it is registered. The kinds are invented. A fake task stands in
for the store. No process, no model, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_steps_gate.py
"""
from __future__ import annotations

import dataclasses
import hashlib

import pytest

import standin_tree as st
from test_steps_engine import FakeTask

steps = st.load("steps")

HASH = hashlib.sha256(b"the exact content").hexdigest()


def gated(calls, name="gated", redo="read", extra=None):
    """An invented kind: read, think, and a gate `send` that opens an effect for the content."""
    def step(label, result):
        def run(ctx, state):
            calls.append(label)
            return result
        return run

    def open_effect(ctx, state):
        calls.append("open")
        return {"title": "Send it", "body": "The content, whole.", "payload_sha256": HASH, "payload": {"effect": {"bytes": 3}}}

    fields = dict(name=name, order=("read", "think", "send"), executors={"read": step("read", {"seen": 1}), "think": step("think", {"ok": True})},
                  gates={"send": steps.Gate(word="write", open=open_effect, redo=redo)})
    fields.update(extra or {})
    return steps.Kind(**fields)


def run(kind, task, state=None):
    state = state if state is not None else steps.new_state(kind)
    return steps.run(task.context({}), kind, state), state


# --- the gate ----------------------------------------------------------------------------------------------------------------------


def test_the_gate_opens_an_effect_decision_with_the_hash_of_the_content_and_executes_nothing():
    calls, task = [], FakeTask()
    kind = gated(calls)
    out, state = run(kind, task)
    assert calls == ["read", "think", "open"] and out["ok"] is True and out["stopped"] == "send"
    assert out["steps"] == {"read": "done", "think": "done", "send": "waiting"} and task.state == "waiting"
    decision = task.decisions_list[0]
    assert decision["kind"] == "effect" and decision["title"] == "Send it" and decision["body"] == "The content, whole."
    assert decision["payload"] == {"effect": {"bytes": 3}, "step": {"kind": "gated", "step": "send"}, "cycle": 0, "gate": "write"}
    assert state["decisions"]["send"] == decision["id"] == out["pending"]


def test_the_decision_carries_the_hash_in_the_pending_the_store_is_given():
    seen = {}

    class Spy(FakeTask):
        def move(self, word, note, pending, resolve, state):
            seen.update(pending or {})
            return super().move(word, note, pending, resolve, state)

    run(gated([]), Spy())
    assert seen["kind"] == "effect" and seen["payload_sha256"] == HASH


def test_an_effect_the_person_approved_is_recorded_done_and_runs_nothing_again():
    calls, task = [], FakeTask()
    kind = gated(calls)
    out, state = run(kind, task)
    decision = task.decisions_list[0]
    decision.update(status="resolved", resolution="approved")
    task.state = "running"
    out = steps.run(task.context({}), kind, state)
    assert calls == ["read", "think", "open"], "an approved effect was executed by the approval, not by the engine"
    assert steps.step_status(state, "send") == "done" and state["handled"]["send"] == decision["id"]


def test_an_effect_answered_and_not_approved_starts_over_from_the_step_that_reads_and_asks_again():
    calls, task = [], FakeTask()
    kind = gated(calls)
    out, state = run(kind, task)
    first = task.decisions_list[0]
    first.update(status="resolved", resolution="answered", answer="the page changed")
    task.state = "running"
    out = steps.run(task.context({}), kind, state)
    assert calls == ["read", "think", "open", "read", "think", "open"], "read again, then a new effect"
    assert out["stopped"] == "send" and len(task.decisions_list) == 2 and out["pending"] == task.decisions_list[1]["id"]
    second = task.decisions_list[1]
    assert second["payload"]["cycle"] == 1 and first["payload"]["cycle"] == 0, "a decision of the cycle before never passes the new gate"
    assert state["cycle"] == 1


def test_an_answer_that_is_the_old_decisions_does_not_pass_the_new_gate():
    calls, task = [], FakeTask()
    kind = gated(calls)
    out, state = run(kind, task)
    task.decisions_list[0].update(status="resolved", resolution="answered", answer="again")
    task.state = "running"
    steps.run(task.context({}), kind, state)
    task.state = "running"
    out = steps.run(task.context({}), kind, state)       # run again with the new decision still open: it is asked, not passed
    assert out["stopped"] == "send" and steps.step_status(state, "send") == "waiting"


def test_the_redo_step_can_be_a_later_one_and_earlier_steps_are_kept():
    calls, task = [], FakeTask()
    kind = gated(calls, redo="think")
    out, state = run(kind, task)
    task.decisions_list[0].update(status="resolved", resolution="answered", answer="x")
    task.state = "running"
    steps.run(task.context({}), kind, state)
    assert calls == ["read", "think", "open", "think", "open"]


# --- what a kind may declare -------------------------------------------------------------------------------------------------------


def refused(**fields):
    base = dict(name="odd", order=("a", "b", "c"), executors={"a": lambda c, s: {}, "b": lambda c, s: {}, "c": lambda c, s: {}})
    base.update(fields)
    with pytest.raises(ValueError) as why:
        steps.check_kind(steps.Kind(**base))
    return str(why.value)


def decision(ctx, state):
    return {"title": "t", "body": "b"}


def gate(redo="a", word="write"):
    return steps.Gate(word=word, open=lambda c, s: {"title": "t", "body": "b", "payload_sha256": HASH}, redo=redo)


REVIEWED = dict(order=("a", "review", "c"), executors={"a": lambda c, s: {}, "c": lambda c, s: {}}, stops=("review",),
                decisions={"review": decision})


def test_limit_30_a_kind_that_declares_a_step_performing_an_external_effect_itself_is_refused_when_it_is_registered():
    for fields in (dict(REVIEWED, effectful=("c",)), dict(REVIEWED, effectful=("a",)), dict(effectful=("a",)),
                   dict(effectful=("a",), unattended=True), dict(effectful=("zzz",))):
        why = refused(**fields)
        assert "performs no external effect itself" in why and "effect gate" in why, fields
    with pytest.raises(ValueError):
        steps.register(steps.Kind(name="odd-register", **dict(REVIEWED, effectful=("c",))))
    assert "odd-register" not in steps.REGISTRY


def test_a_gate_is_the_last_step_with_no_executor_an_earlier_redo_and_there_is_at_most_one():
    steps.check_kind(steps.Kind(name="fine", order=("a", "b"), executors={"a": lambda c, s: {}}, gates={"b": gate("a")}))
    assert "the gate" in refused(gates={"a": gate("a")})                                   # not the last step
    assert "the gate" in refused(gates={"c": gate("a")})                                   # has an executor
    assert "redo" in refused(order=("a", "b"), executors={"a": lambda c, s: {}}, gates={"b": gate("b")})
    assert "redo" in refused(order=("a", "b"), executors={"a": lambda c, s: {}}, gates={"b": gate("zzz")})
    assert "at most one" in refused(order=("a", "b", "c"), executors={"a": lambda c, s: {}}, gates={"b": gate(), "c": gate()})
    assert "the gate" in refused(order=("a", "b"), executors={"a": lambda c, s: {}}, gates={"b": "not a gate"})


def test_every_kind_this_checkout_registers_keeps_the_rule_no_step_performs_an_external_effect_itself():
    names = steps.load_builtin()
    assert {"ingest", "write-back", "output-page", "output-table", "export-csv", "export-xlsx", "export-docx", "export-pdf"} <= set(names)
    for name in names:
        kind = steps.REGISTRY[name]
        assert kind.effectful == (), name
        if kind.gates:
            assert kind.order[-1] in kind.gates and kind.order[-1] not in kind.executors, name
            if kind.unattended:      # a gated kind the dispatcher starts on its own: it must be one that only prepares a decision (see the test below)
                assert_unattended_kind_is_allowed(name, kind)


BOUND_PUBLISH_KINDS = {"week-post"}      # PB22: the one kind with a gate that resolves a provider and that the dispatcher may start; see the decision file docs/decisions/*-pb22-prepare-week-one-approval-per-post.md


def assert_unattended_kind_is_allowed(name, kind):
    """The rule for a kind the dispatcher may start on its own: it is harmless by property, or it is one of the BOUND_PUBLISH_KINDS, bound by name and by
    the identity of its functions."""
    if name in BOUND_PUBLISH_KINDS:
        assert_unattended_publish_kind_is_bound(name, kind)
    else:
        assert_unattended_gated_kind_is_harmless(name, kind)


def kind_differences(kind, base, args):
    """The fields of a step kind that differ from `base`'s, except `name` and `unattended`; `footprint` is compared by its result for `args`."""
    out = []
    for field in dataclasses.fields(kind):
        if field.name in ("name", "unattended"):
            continue
        a, b = getattr(kind, field.name), getattr(base, field.name)
        if field.name == "footprint":
            a, b = a(args), b(args)
        if a != b:
            out.append(field.name)
    return out


def assert_unattended_publish_kind_is_bound(name, kind):
    """The one exception to the rule below (PB22, REQ-28; narrowing limit L30 for this kind alone, decision of PB22): `week-post` is started by the
    dispatcher although the effect of its gate's word (`publish`) resolves a provider and a policy path exists. It is allowed because it is bound: its
    executor and its gate's opener are the very functions of `publish-post` (which prepares, reads, dry-runs and opens a decision and nothing more); its
    gate is the one `publish` gate, last, with no executor; the effect of that word is a step effect run only by the approval of the decision's hash;
    and neither module imports anything but the engine, the pure post document and, for the week kind, `publish-post`'s own module."""
    effects = st.load("effects")
    step_publish_post = st.load("step_publish_post")
    assert name in BOUND_PUBLISH_KINDS
    assert kind.order == ("prepare", "publish"), name
    assert list(kind.gates) == ["publish"] and kind.gates["publish"].word == "publish" and kind.gates["publish"].redo == "prepare", name
    module = effects.module_for("publish")
    assert module.STEP is True and module.GATE is False, f"{name}: the effect of the word `publish` is a step effect, run only on an approval"
    base = st.load("steps").REGISTRY["publish-post"]
    assert kind_differences(kind, base, {"post": "docs/social/posts/2027-10-11-launch.md", "platform": "linkedin"}) == [], f"{name}: a field of the kind is not publish-post's own"
    assert kind.executors == {"prepare": step_publish_post.prepare_post} and kind.executors["prepare"] is step_publish_post.prepare_post, name
    assert kind.gates["publish"].open is step_publish_post.open_post, name
    assert local_imports(st.REPO / "runtime" / "step_publish_post.py") <= {"steps", "publish_document"}
    assert local_imports(st.REPO / "runtime" / "step_week_post.py") <= {"steps", "publish_document", "step_publish_post"}


def assert_unattended_gated_kind_is_harmless(name, kind):
    """A kind with a gate is never started by the dispatcher on its own unless what it can do is a property, not a name: its gate's word has an effect
    module that resolves no provider (PROVIDER_CLASS is empty) and that no standing approval covers (POLICY is False), and its step module
    imports nothing but the engine and the pure document of its own word. What it writes, it writes only on the approval of the hash of its document.
    The one exception is `week-post`, bound by name and by function identity: assert_unattended_publish_kind_is_bound (PB22)."""
    effects = st.load("effects")
    for gate in kind.gates.values():
        module = effects.module_for(gate.word)
        assert module.PROVIDER_CLASS == "" and module.POLICY is False, f"{name}: the gate's effect resolves a provider or is covered by a policy"
        step_module = next(iter(kind.executors.values())).__module__
        imported = local_imports(st.REPO / "runtime" / f"{step_module}.py")
        assert imported <= {"steps", f"{gate.word}_document"}, f"{name}: {step_module} imports {sorted(imported - {'steps'})}"


def test_the_kinds_with_a_gate_the_dispatcher_may_start_are_only_those_whose_effect_calls_no_provider_and_no_policy_covers():
    names = steps.load_builtin()
    unattended = sorted(n for n in names if steps.REGISTRY[n].gates and steps.REGISTRY[n].unattended)
    assert unattended, "the property is asserted for at least one kind"
    for name in unattended:
        assert_unattended_kind_is_allowed(name, steps.REGISTRY[name])


def test_week_post_is_the_one_unattended_publish_kind_and_is_bound_to_publish_posts_own_steps():
    names = steps.load_builtin()
    publishing = sorted(n for n in names if steps.REGISTRY[n].gates and any(g.word == "publish" for g in steps.REGISTRY[n].gates.values()))
    assert publishing == ["publish-post", "week-post"]
    assert [n for n in publishing if steps.REGISTRY[n].unattended] == ["week-post"] and BOUND_PUBLISH_KINDS == {"week-post"}
    assert_unattended_publish_kind_is_bound("week-post", steps.REGISTRY["week-post"])
    harmless = st.load("step_publish_post")
    assert steps.REGISTRY["publish-post"].executors["prepare"] is harmless.prepare_post and steps.REGISTRY["week-post"].gates["publish"].open is harmless.open_post
    with pytest.raises(AssertionError):      # the rule is not a name list for any other kind: a different function behind the same name is refused
        other = steps.Kind(name="week-post", order=("prepare", "publish"), executors={"prepare": lambda c, s: {}}, gates=steps.REGISTRY["week-post"].gates)
        assert_unattended_publish_kind_is_bound("week-post", other)
    with pytest.raises(AssertionError):
        assert_unattended_publish_kind_is_bound("publish-post-2", steps.REGISTRY["week-post"])
    assert steps.REGISTRY["prepare-week"].unattended and steps.REGISTRY["prepare-week"].gates == {}, "the week's own kind has no gate: it opens no decision"



# --- the structure of limit L30: what a step module can reach ------------------------------------------------------------------------

STEP_MODULES = sorted((st.REPO / "runtime").glob("step_*.py"))
FORBIDDEN_IMPORTS = {"subprocess", "socket", "ssl", "http", "urllib", "requests", "ftplib", "smtplib"}
# The modules of the runtime that each step module may import, by name. A module that calls a provider (documents, board, effects, the
# operations layer, the resolver through project_config) is on no row of a kind that can be started by a sentence; `step_ingest` is the
# one that imports a source through the operations of the sources (it reads a file or a page and keeps a version), and says so here.
ALLOWED = {
    "step_ingest.py": {"drop", "ops_core", "ops_sources", "sources", "steps"},
    "step_export.py": {"steps", "workcopy"},
    "step_project_script.py": {"ops_core", "sources", "steps"},      # P9: a script's result is a version of a source, imported by the sources module; the provider and the evidence folder come through ctx.services
    "step_write_back.py": {"steps", "write_document"},
    "step_output.py": {"output_document", "steps", "table_data", "write_document"},
    "step_send_email.py": {"mail_refs", "phrases", "send_document", "steps"},      # W2: the message a reply answers (pure) and the sentences of the phrase table
    "step_publish_post.py": {"publish_document", "steps"},
    "step_prepare_week.py": {"manual_document", "publish_document", "steps", "week_document", "week_network"},      # PB29: the pure rules of a week published by hand; PB22: the pure week rules and post path; the tasks and the summary through ctx.services["week"]
    "step_week_post.py": {"publish_document", "step_publish_post", "steps"},      # PB22: publish-post's own prepare and open, unattended
    "step_attach_image.py": {"publish_document", "steps", "topics_document", "week_document", "week_network"},      # PB21: the post path rule and the content size (pure); the platform's data file is read as a file; PB23: the week form reads the calendar (pure) and the week's rows (pure)
    "step_design_decision.py": {"steps"},      # PB23: the engine only; the tasks through ctx.services["design_decision"]
    "step_topics_card.py": {"steps", "topics_document"},      # PB20: the pure topics document and the engine; the writes are in effect_topics.py alone
    "step_media.py": {"audio_set", "captions", "deliver_document", "draft_set", "publish_document", "steps", "theme", "workcopy"},      # V1b1: the pure review and theme, the pure set of sounds and its hash (VQ-P5-2), the pure draft record and its approval (VQ-P11-2), the pure delivery document, the post path rule (pure), the credential scan; the engine and the store through ctx.services
    "step_calendar_event.py": {"calendar_document", "steps"},
    "step_files.py": {"files_document", "phrases", "steps", "workcopy"},      # W4a: the pure document of a file write, the sentences, the engine; the writers are in effect_files.py alone
    "step_mailbox.py": {"mail_address", "mailbox_document", "send_document", "steps"},
    "step_tool_check.py": {"steps"},      # V7c: the check of the fetch tool's release, through the `tool_check` service alone
    "step_tasks_item.py": {"steps", "tasks_document"},      # CB-5: the pure document of a task change and the engine; the writers are in effect_tasks.py alone
    "step_ask_and_wait.py": {"ask_document", "phrases", "steps"},      # PB24: the pure text of the numbers question, the sentences of the phrase table and the engine; the ledger is read through the `published_posts` service, the notice through `notice`
}


def local_imports(path):
    import ast
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return {n for n in names if (st.REPO / "runtime" / f"{n}.py").exists()}


def test_limit_30_a_step_module_imports_only_the_modules_on_its_row_and_none_that_calls_a_provider():
    assert {p.name for p in STEP_MODULES} <= set(ALLOWED), "a new step module needs a row of ALLOWED, and a review of what it imports"
    for path in STEP_MODULES:
        imported = local_imports(path)
        assert imported <= ALLOWED[path.name], f"{path.name} imports {sorted(imported - ALLOWED[path.name])}"
        assert not imported & {"documents", "board", "effects", "effect_write", "ops", "ops_step_effects", "ops_step_seams", "project_config",
                               "isolated", "lab", "messaging"}, path.name


def test_limit_30_no_step_kind_module_writes_to_a_platform_runs_an_effect_or_reaches_the_network_itself():
    import ast
    for path in STEP_MODULES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                assert not {n.split(".")[0] for n in names} & FORBIDDEN_IMPORTS, f"{path.name} imports {names}"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value not in ("--confirmed", "--dry-run", "write", "push", "commit-files", "open-pr") or path.name == "step_write_back.py" \
                    and node.value == "write", f"{path.name} names {node.value!r}"
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("execute", "provider_call", "approval_add", "effect_done", "push", "write_text"), f"{path.name} reaches .{node.attr}"


def test_limit_30_the_documents_service_a_step_kind_is_given_can_only_read_and_stat(monkeypatch):
    seam = st.load("ops_step_seams")
    docs = st.load("documents")
    reader = seam.DocumentsReader({"documents": {"provider": "notion", "parent": "p", "expires": "2099-12-31"}}, str(st.REPO))
    assert {name for name in dir(reader) if not name.startswith("_")} == {"enabled", "provider", "problem", "read", "stat", "rows_state", "table_read"}
    assert seam.READ_VERBS == ("read", "stat", "table-read", "rows-state")
    seen = []
    monkeypatch.setattr(docs, "call", lambda cfg, root, verb, args, timeout=0: seen.append((verb, args)) or {"markdown": "x"})
    reader.read("a" * 32)
    reader.stat("a" * 32)
    reader.table_read("a" * 32)
    assert [v for v, _ in seen] == ["read", "stat", "table-read"]
    files = seam.EffectFiles({"data_dir": "/nowhere"})
    assert {name for name in dir(files) if not name.startswith("_")} == {"write", "read"}, "the effect files are written and read, never executed"


# What the kind `project-script` may reach in the two modules of its row that lead further: in `sources`, the names it uses to check, stage and import a source; in
# `ops_core` (read as `core`), the project's context and configuration and their error, not the modules it imports (`project_config` holds the resolver).
PROJECT_SCRIPT_REACH = {"sources": {"SourcesError", "_make_staging", "_workcopy", "check_id", "collect_outputs", "import_version", "inside",
                                    "provider_convert", "public_row", "register"},
                        "core": {"OpsError", "_config_of", "context"}}


def reached_names(source, name):
    """(the attributes a module's text reads of `name`, the lines that use `name` in any other way: an alias, an argument of getattr)."""
    import ast
    tree = ast.parse(source)
    reached = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == name]
    bases = {id(n.value) for n in reached}
    return {n.attr for n in reached}, [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == name and id(n) not in bases]


def test_the_project_script_kind_reaches_a_closed_set_of_names_of_the_sources_module_and_of_the_core():
    import ast
    text = (st.REPO / "runtime" / "step_project_script.py").read_text(encoding="utf-8")
    for name, allowed in PROJECT_SCRIPT_REACH.items():
        assert reached_names(text, name) == (allowed, []), name
    assert not PROJECT_SCRIPT_REACH["sources"] & {"_lazy", "_provider_env"}, "the provider is reached through ctx.services, never through the sources module"
    tree = ast.parse(text)
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module in ("sources", "ops_core")], "no `from <module> import`"
    renamed = {(a.name, a.asname) for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name in ("sources", "ops_core")}
    assert renamed == {("sources", None), ("ops_core", "core")}, "each is imported once, under the name the sets above are read by"
    assert reached_names("core.project_config.resolver('x')\ngetattr(core, 'lab')\n", "core") == ({"project_config"}, [2])


def names_a_script_service(source):
    """The names of the two services of the script provider that a step module's text holds as a string."""
    import ast
    return {n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and n.value in ("script_call", "deps")}


def test_no_step_module_but_the_project_scripts_names_the_services_that_start_the_script_provider():
    found = {p.name for p in STEP_MODULES if names_a_script_service(p.read_text(encoding="utf-8"))}
    assert found == {"step_project_script.py"}
    assert names_a_script_service('def run(ctx, state):\n    return ctx.services["script_call"](["--script", "/x"], 300)\n') == {"script_call"}


def test_the_script_services_a_step_kind_is_given_start_one_verb_each_in_the_minimum_environment(tmp_path, monkeypatch):
    import inspect
    seam = st.load("ops_step_seams")
    real = seam.project_config.resolver(str(st.REPO))
    resolved, seen = [], []

    class Spy:
        provider_environment = staticmethod(real.provider_environment)

        def call(self, cls, verb, args, **kw):
            seen.append((cls, verb, args, kw))
            return {"ok": True}

    monkeypatch.setattr(seam.project_config, "resolver", lambda workbench: resolved.append(workbench) or Spy())
    monkeypatch.setenv("OPENAI_API_KEY", "planted-" + "a1" * 10)
    monkeypatch.setenv("NOTION_TOKEN", "planted-" + "b2" * 10)
    workbench = str(tmp_path / "workbench")          # the checkout the project's configuration names, not the one this code is in
    cfg = {"workbench": workbench, "project": str(tmp_path), "data_dir": str(tmp_path / "data")}
    services = seam.services({"cfg": cfg})
    assert resolved == [] and seen == [], "nothing is resolved when the services are built"
    for name in ("script_call", "deps"):
        assert list(inspect.signature(services[name]).parameters) == ["args", "timeout"], f"{name} takes no verb"
    assert services["script_call"](("--kind", "py"), 300) == {"ok": True} and services["deps"](["--timeout", "900"], 900) == {"ok": True}
    env = real.provider_environment("script:project", None, ())
    assert seen == [("script:project", "run", ["--kind", "py"], {"root": workbench, "timeout": 300 + 180, "env": env}),
                    ("script:project", "deps", ["--timeout", "900"], {"root": workbench, "timeout": 900 + 180, "env": env})]
    assert resolved == [workbench, workbench]
    assert "OPENAI_API_KEY" not in env and "NOTION_TOKEN" not in env and "PATH" in env
    asked = []
    monkeypatch.setattr(seam.ops_sources, "_evidence_base", lambda: asked.append(1) or "the-evidence-folder")
    assert services["evidence_base"]() == "the-evidence-folder" and asked == [1], "looked up when it is called"


def test_the_source_id_pattern_of_the_write_back_is_the_sources():
    assert st.load("step_write_back").SOURCE_ID.pattern == st.load("sources").SOURCE_ID.pattern


def test_a_week_post_kind_with_an_extra_hook_or_another_field_fails_the_binding():
    """Every field of `week-post` equals `publish-post`'s except its name and `unattended`: a cleanup, a `prepared`, another `check` or a footprint fails."""
    steps = st.load("steps")
    steps.load_builtin()      # the kinds are registered when their modules load, which no other test may have done
    base, kind = steps.REGISTRY["publish-post"], steps.REGISTRY["week-post"]
    args = {"post": "docs/social/posts/2027-10-11-launch.md", "platform": "linkedin"}
    assert kind_differences(kind, base, args) == []
    for field, value in (("cleanup", {"prepare": lambda ctx, state: None}), ("prepared", lambda ctx, state, start: None), ("check", lambda args: None),
                         ("footprint", lambda args: ("docs/x.md",)), ("side_steps", ("prepare",))):
        assert kind_differences(dataclasses.replace(kind, **{field: value}), base, args) == [field], field
    with pytest.raises(AssertionError):
        assert_unattended_publish_kind_is_bound("week-post", dataclasses.replace(kind, cleanup={"prepare": lambda ctx, state: None}))
