"""Offline tests of providers/resolve.py: a requirement class resolves to one provider script.

They live here because scripts/test_dirs.py discovers providers/<class>/tests, not a tests folder directly
under providers/. Every workbench below is a temporary folder with empty provider files; nothing is run.

Run: uv run --with pytest pytest scripts/tests/test_provider_resolve.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "providers" / "resolve.py"
spec = importlib.util.spec_from_file_location("workbench_provider_resolve_under_test", SCRIPT)
resolve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resolve)


def workbench(tmp_path, *files, **serving):
    """A workbench with empty provider files. A keyword gives a publisher the platforms it declares:
    workbench(tmp, "publisher/one.py", one=("chirp",)) writes `PLATFORMS = ("chirp",)` into publisher/one.py."""
    root = tmp_path / "wb"
    for rel in files:
        path = root / "providers" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        platforms = serving.get(path.stem)
        path.write_text("" if platforms is None else f"import nothing_installed\nPLATFORMS = {tuple(platforms)!r}\n")
    (root / "providers").mkdir(parents=True, exist_ok=True)
    return root


def cli(args, env=None):
    base = {"PATH": "/usr/bin:/bin"}
    return subprocess.run([sys.executable, str(SCRIPT), *args], env={**base, **(env or {})},
                          capture_output=True, text=True, timeout=30)


def test_class_maps_to_its_folder_and_variables():
    assert resolve.folder("publisher:chirp") == "publisher"
    assert resolve.folder("generator:image") == "generator"
    assert resolve.folder("integration:vcs") == "vcs"
    assert resolve.folder("integration:issue-tracker") == "issue-tracker"
    assert resolve.variables("publisher:chirp") == ["PUBLISHER_CHIRP_PROVIDER", "PUBLISHER_PROVIDER"]
    assert resolve.variables("publisher:<platform>") == ["PUBLISHER_PROVIDER"]  # a placeholder means "any"
    assert resolve.variables("generator:image") == ["GENERATOR_IMAGE_PROVIDER", "GENERATOR_PROVIDER"]
    assert resolve.variables("integration:vcs") == ["INTEGRATION_VCS_PROVIDER"]  # no shared fallback
    assert resolve.variables("integration:issue-tracker") == ["INTEGRATION_ISSUE_TRACKER_PROVIDER"]


RENAMED = [("reader:email", "mailbox", "MAILBOX_PROVIDER"), ("sender:email", "mailer", "MAILER_PROVIDER"),
           ("scheduler:job", "scheduler", "SCHEDULER_PROVIDER"), ("store:runtime", "store", "STORE_PROVIDER")]


@pytest.mark.parametrize("cls, old, variable", RENAMED)
def test_the_four_renamed_classes_keep_their_folder_and_their_variable(cls, old, variable):
    """Decision 14a: only the class name changed. By the derivation the other classes use, reader:email would
    give providers/reader/ and READER_EMAIL_PROVIDER; the table keeps what exists on users' machines."""
    assert resolve.folder(cls) == old and resolve.variables(cls) == [variable]
    assert resolve.folder(old) == old and resolve.variables(old) == [variable]  # the old name is an alias
    assert resolve.canonical(old) == cls and resolve.canonical(cls) == cls
    assert resolve.split_class(old) == resolve.split_class(cls) == tuple(cls.split(":"))
    assert cls in resolve.LISTED and old not in resolve.LISTED


def test_an_old_name_resolves_to_the_same_script_and_reports_the_new_class(tmp_path):
    root = workbench(tmp_path, "store/sqlite.py", "mailbox/gmail.py", "scheduler/launchd.py", "scheduler/systemd.py")
    for cls, old, variable in RENAMED:
        if old == "mailer":
            continue  # no implementation ships
        new = resolve.resolve(cls, root=root, env={}, platform="darwin")
        assert resolve.resolve(old, root=root, env={}, platform="darwin") == new and new["class"] == cls
        assert new["variables"] == [variable] and f"/providers/{old}/" in new["path"]
    r = cli(["--class", "store"], {"WORKBENCH_ROOT": str(root)})
    assert r.returncode == 0 and r.stdout.strip().endswith("providers/store/sqlite.py")
    assert "old name of the class store:runtime" in r.stderr
    assert cli(["--class", "store:runtime"], {"WORKBENCH_ROOT": str(root)}).stderr == ""


@pytest.mark.parametrize("cls", ["nope", "../x:y", "integration", "publisher:Chirp Net", "a:b:c", "", "scheduler/../x",
                                 "scheduler:foo", "store:x", "mailbox:x", "reader:rss", "reader", "sender", "mailbox:email",
                                 # RS4: a bare role is not a class; every class is <role>:<target>
                                 "publisher", "search", "generator", "publisher:"])
def test_unknown_class_is_refused(cls):
    with pytest.raises(resolve.UnknownClass):
        resolve.resolve(cls, env={})


def test_environment_wins_most_specific_first(tmp_path):
    root = workbench(tmp_path, "publisher/one.py", "publisher/two.py", "publisher/auth.py",
                     one=("chirp",), two=("chirp", "flock"))
    env = {"PUBLISHER_PROVIDER": "one", "PUBLISHER_CHIRP_PROVIDER": "two"}
    got = resolve.resolve("publisher:chirp", root=root, env=env)
    assert (got["implementation"], got["source"], got["variable"]) == ("two", "environment", "PUBLISHER_CHIRP_PROVIDER")
    assert got["path"] == str(root.resolve() / "providers" / "publisher" / "two.py")
    got = resolve.resolve("publisher:chirp", root=root, env={"PUBLISHER_PROVIDER": "one"})
    assert (got["implementation"], got["variable"]) == ("one", "PUBLISHER_PROVIDER")
    assert resolve.implementations("publisher:chirp", root=root) == ["one", "two"]  # auth.py is a helper


# --- a class with a parameter: the implementations declare the platforms they serve (RS1) -------------

def test_a_publisher_is_chosen_among_the_implementations_that_serve_the_platform(tmp_path):
    root = workbench(tmp_path, "publisher/one.py", one=("chirp",))
    assert resolve.resolve("publisher:chirp", root=root, env={})["implementation"] == "one"
    with pytest.raises(resolve.Unresolved) as e:  # before: the only implementation resolved for any platform
        resolve.resolve("publisher:flock", root=root, env={})
    assert "serves flock" in str(e.value) and "PLATFORMS" in str(e.value)


def test_a_second_publisher_does_not_break_the_first(tmp_path):
    root = workbench(tmp_path, "publisher/one.py", "publisher/two.py", one=("chirp",), two=("flock",))
    for platform, name in (("chirp", "one"), ("flock", "two")):
        got = resolve.resolve(f"publisher:{platform}", root=root, env={})
        assert (got["implementation"], got["source"]) == (name, "only-implementation")
    # The general variable is a preference: set for the first platform, it is passed over for the second.
    env = {"PUBLISHER_PROVIDER": "one"}
    assert resolve.resolve("publisher:flock", root=root, env=env)["implementation"] == "two"
    assert resolve.resolve("publisher:chirp", root=root, env=env)["source"] == "environment"
    # The variable of one platform, and the caller's configuration, are exact: a wrong name is an error.
    for kwargs in ({"env": {"PUBLISHER_FLOCK_PROVIDER": "one"}}, {"env": {}, "implementation": "one"}):
        with pytest.raises(resolve.Unresolved) as e:
            resolve.resolve("publisher:flock", root=root, **kwargs)
        assert "does not serve flock" in str(e.value) and "['two']" in str(e.value)


def test_two_implementations_of_one_platform_need_a_choice_and_the_placeholder_means_any(tmp_path):
    root = workbench(tmp_path, "publisher/one.py", "publisher/two.py", "publisher/old.py",
                     one=("chirp",), two=("chirp", "flock"))
    with pytest.raises(resolve.Unresolved) as e:
        resolve.resolve("publisher:chirp", root=root, env={})
    assert "PUBLISHER_CHIRP_PROVIDER" in str(e.value) and "['one', 'two']" in str(e.value)
    assert resolve.resolve("publisher:flock", root=root, env={})["implementation"] == "two"
    assert resolve.serving("publisher:<platform>", root=root) == ["old", "one", "two"]
    assert resolve.platform_of("publisher:chirp") == "chirp" and resolve.platform_of("publisher:<platform>") is None
    assert resolve.platform_of("integration:vcs") is None and resolve.platform_of("store") is None


def test_the_declaration_is_read_as_text_and_a_file_that_declares_nothing_serves_nothing(tmp_path):
    root = workbench(tmp_path, "publisher/one.py", "publisher/old.py", "publisher/odd.py", one=("chirp", "flock"))
    (root / "providers/publisher/odd.py").write_text("PLATFORMS = compute()\n    PLATFORMS = ('chirp',)\n")
    assert resolve.served_platforms("publisher:chirp", "one", root=root) == ["chirp", "flock"]  # never imported
    assert resolve.served_platforms("publisher:chirp", "old", root=root) == []
    assert resolve.served_platforms("publisher:chirp", "odd", root=root) == []
    assert resolve.served_platforms("publisher:chirp", "absent", root=root) == []
    (root / "providers/publisher/odd.py").write_text('PLATFORMS = ["chirp", "Not A Name", 3]  # served\n')
    assert resolve.served_platforms("publisher:chirp", "odd", root=root) == ["chirp"]


def test_the_serves_line_is_found_after_a_long_module_docstring_and_a_file_that_is_not_text_declares_nothing(tmp_path):
    root = workbench(tmp_path, "writer/late.py", "writer/plain.py", "writer/binary.py", "writer/other.py")
    docstring = '"""' + ("A long account of what the writer does. " * 400) + '"""\n'      # about 16000 characters, past the old read of 8192
    assert len(docstring) > 8192
    (root / "providers/writer/late.py").write_text(docstring + 'SERVES = "writer:files"\n')
    (root / "providers/writer/binary.py").write_bytes(b"\xff\xfe\x00 not text")
    (root / "providers/writer/other.py").write_text(docstring + 'SERVES = "writer:calendar"\n')
    assert resolve.serves_class("writer:files", "late", root=root) and resolve.serves_class("writer:files", "late", root=root, strict=True)
    assert not resolve.serves_class("writer:calendar", "late", root=root)
    assert not resolve.serves_class("writer:files", "other", root=root) and resolve.serves_class("writer:calendar", "other", root=root, strict=True)
    assert resolve.serves_class("writer:files", "plain", root=root) and not resolve.serves_class("writer:files", "plain", root=root, strict=True)
    assert resolve.serves_class("writer:files", "binary", root=root) and not resolve.serves_class("writer:files", "binary", root=root, strict=True)
    assert resolve.implementations("writer:files", root=root) == ["binary", "late", "plain"]


def test_scheduler_default_follows_the_platform(tmp_path):
    root = workbench(tmp_path, "scheduler/launchd.py", "scheduler/systemd.py")
    for platform, name in (("darwin", "launchd"), ("linux", "systemd")):
        got = resolve.resolve("scheduler:job", root=root, env={}, platform=platform)
        assert (got["implementation"], got["source"]) == (name, "platform-default")
    got = resolve.resolve("scheduler:job", root=root, env={"SCHEDULER_PROVIDER": "launchd"}, platform="linux")
    assert (got["implementation"], got["source"]) == ("launchd", "environment")
    with pytest.raises(resolve.Unresolved) as e:
        resolve.resolve("scheduler:job", root=root, env={}, platform="win32")
    assert "SCHEDULER_PROVIDER" in str(e.value) and "launchd" in str(e.value)


def test_the_only_implementation_resolves_and_none_or_several_do_not(tmp_path):
    root = workbench(tmp_path, "store/sqlite.py", "vcs/github.py", "vcs/gitlab.py", "scheduler/launchd.py")
    got = resolve.resolve("store:runtime", root=root, env={})
    assert (got["implementation"], got["source"]) == ("sqlite", "only-implementation")
    # A platform default that is not shipped is not chosen; the only implementation is.
    assert resolve.resolve("scheduler:job", root=root, env={}, platform="linux")["implementation"] == "launchd"
    with pytest.raises(resolve.Unresolved) as e:
        resolve.resolve("integration:vcs", root=root, env={})
    assert "INTEGRATION_VCS_PROVIDER" in str(e.value)
    with pytest.raises(resolve.Unresolved) as e:
        resolve.resolve("sender:email", root=root, env={})
    assert "MAILER_PROVIDER" in str(e.value) and "providers/mailer/" in str(e.value)


def test_a_name_is_never_a_path(tmp_path):
    root = workbench(tmp_path, "scheduler/launchd.py", "publisher/one.py", "publisher/auth.py", one=("chirp",))
    for bad in ("../../tmp/x", "/tmp/x", "auth", "LAUNCHD", "nope", "launchd.py", ""):
        with pytest.raises(resolve.Unresolved):
            resolve.resolve("scheduler:job", root=root, env={}, implementation=bad)
        if bad:
            with pytest.raises(resolve.Unresolved):
                resolve.resolve("publisher:chirp", root=root, env={"PUBLISHER_PROVIDER": bad})


def test_an_explicit_implementation_wins_over_the_environment(tmp_path):
    root = workbench(tmp_path, "scheduler/launchd.py", "scheduler/systemd.py")
    got = resolve.resolve("scheduler:job", root=root, env={"SCHEDULER_PROVIDER": "systemd"}, platform="linux",
                          implementation="launchd")
    assert (got["implementation"], got["source"]) == ("launchd", "configuration")


def test_workbench_root_comes_from_the_variable_then_from_the_script(tmp_path):
    root = workbench(tmp_path, "store/sqlite.py")
    assert resolve.workbench_root(env={}) == REPO
    assert resolve.workbench_root(env={"WORKBENCH_ROOT": str(root)}) == root.resolve()
    assert resolve.workbench_root(root=tmp_path, env={"WORKBENCH_ROOT": str(root)}) == tmp_path.resolve()
    with pytest.raises(resolve.Unresolved):
        resolve.workbench_root(env={"WORKBENCH_ROOT": "relative/path"})
    assert resolve.secret_resolver(env={}) == REPO / "providers" / "secrets" / "resolver.py"
    assert resolve.provider_path("store:runtime", env={"WORKBENCH_ROOT": str(root)}) == root.resolve() / "providers/store/sqlite.py"


def test_cli_prints_the_path_and_uses_the_documented_exit_codes(tmp_path):
    root = workbench(tmp_path, "store/sqlite.py", "scheduler/launchd.py", "scheduler/systemd.py")
    env = {"WORKBENCH_ROOT": str(root), "SCHEDULER_PROVIDER": "systemd"}
    r = cli(["--class", "scheduler:job"], env)
    assert r.returncode == 0 and r.stdout.strip() == str(root.resolve() / "providers" / "scheduler" / "systemd.py")
    r = cli(["--class", "store:runtime", "--json"], env)
    assert r.returncode == 0 and json.loads(r.stdout)["implementation"] == "sqlite"
    r = cli(["--class", "reader:email"], env)
    assert r.returncode == 3 and r.stdout == "" and "MAILBOX_PROVIDER" in r.stderr
    r = cli(["--class", "scheduler:job"], {**env, "SCHEDULER_PROVIDER": "cron"})
    assert r.returncode == 3 and "SCHEDULER_PROVIDER" in r.stderr and "cron" in r.stderr
    r = cli(["--class", "teleporter"], env)
    assert r.returncode == 2 and "unknown class" in r.stderr
    assert cli([], env).returncode == 2 and cli(["--class", "store:runtime", "--list"], env).returncode == 2
    assert cli(["--help"]).returncode == 0
    r = cli(["--class", "store:runtime", "--root", str(REPO)], env)  # --root beats the variable
    assert r.stdout.strip() == str(REPO / "providers" / "store" / "sqlite.py")


def test_cli_list_names_every_class_and_what_resolves(tmp_path):
    root = workbench(tmp_path, "store/sqlite.py", "vcs/github.py", "vcs/gitlab.py", "publisher/one.py",
                     "publisher/old.py", one=("chirp", "flock"))
    r = cli(["--list"], {"WORKBENCH_ROOT": str(root)})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["root"] == str(root.resolve()) and out["root_variable"] == "WORKBENCH_ROOT"
    rows = {row["class"]: row for row in out["classes"]}
    assert set(rows) == set(resolve.LISTED)
    store = rows["store:runtime"]
    assert store["resolves"] == "sqlite" and store["source"] == "only-implementation"
    assert (store["folder"], store["variables"], store["old_name"]) == ("providers/store/", ["STORE_PROVIDER"], "store")
    assert rows["publisher:<platform>"]["platforms"] == {"old": [], "one": ["chirp", "flock"]}
    assert "platforms" not in store and "old_name" not in rows["integration:vcs"]
    assert rows["integration:vcs"]["implementations"] == ["github", "gitlab"]
    assert rows["integration:vcs"]["resolves"] is None and "INTEGRATION_VCS_PROVIDER" in rows["integration:vcs"]["note"]
    assert rows["sender:email"]["implementations"] == [] and rows["sender:email"]["folder"] == "providers/mailer/"


def test_this_checkout_resolves_what_it_ships():
    env = {}
    assert resolve.resolve("store:runtime", env=env)["implementation"] == "sqlite"
    # Two readers ship since package M1 (gmail.py, outlook.py): nothing chooses one, so the class does not resolve until it is named
    # (providers/mailbox/tests/test_mailbox_resolution.py pins the exit 3 and the sentence).
    with pytest.raises(resolve.Unresolved) as several:
        resolve.resolve("reader:email", env=env)
    assert "MAILBOX_PROVIDER" in str(several.value)
    assert resolve.resolve("reader:email", env={"MAILBOX_PROVIDER": "gmail"})["implementation"] == "gmail"
    assert resolve.resolve("integration:vcs", env=env)["implementation"] == "github"
    assert resolve.resolve("scheduler:job", env=env, platform="darwin")["implementation"] == "launchd"
    assert resolve.resolve("scheduler:job", env=env, platform="linux")["implementation"] == "systemd"
    # Every publisher shipped declares at least one platform, and resolves for each platform it declares
    # unless another publisher declares it too.
    publishers = resolve.implementations("publisher:<platform>", env=env)
    assert publishers
    for name in publishers:
        platforms = resolve.served_platforms("publisher:<platform>", name, env=env)
        assert platforms, f"providers/publisher/{name}.py declares no PLATFORMS"
        for platform in platforms:
            if resolve.serving(f"publisher:{platform}", env=env) == [name]:
                assert resolve.resolve(f"publisher:{platform}", env=env)["implementation"] == name
    for cls in resolve.LISTED:  # every listed class is a class
        resolve.variables(cls)


def test_every_class_of_the_environment_contract_is_listed():
    text = (REPO / "contracts" / "environment.md").read_text(encoding="utf-8")
    table = text.split("## Classes", 1)[1].split("\n## ", 1)[0]
    classes = [line.split("|")[1].strip().strip("`") for line in table.splitlines()
               if line.startswith("| `")]
    assert classes and sorted(classes) == sorted(resolve.LISTED)


def test_a_verbs_row_says_when_no_implementation_ships():
    # CT6: the verbs table listed verbs for classes that no provider implements, as if one answered them.
    contract = (REPO / "providers" / "CONTRACT.md").read_text(encoding="utf-8")
    table = contract.split("## Verbs per class", 1)[1].split("\n### ", 1)[0]
    rows = [line for line in table.splitlines() if line.startswith("| `")]
    assert rows
    for row in rows:
        cls = row.split("|")[1].strip().strip("`")
        shipped = bool(resolve.implementations(cls, root=REPO))      # a writer that declares it serves another class is not one of this class
        reserved = row.split("|")[2].strip().startswith("No implementation ships.")
        assert shipped != reserved, cls
    assert 'A row that starts "No implementation ships" is a reserved shape' in contract


# --- calling a provider from code (resolve.call, resolve.invoke) ---------------------------------------------------

STAND_IN = '''#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
import json, os, stat, sys
args = sys.argv[1:]
code = int(os.environ.get("STAND_IN_EXIT", "0"))
if code:
    print("a line\\nthe reason it ended", file=sys.stderr)
    sys.exit(code)
if os.environ.get("STAND_IN_RAW"):
    print(os.environ["STAND_IN_RAW"])
    sys.exit(0)
config = None
if "--config-file" in args:
    path = args[args.index("--config-file") + 1]
    config = {"path": path, "mode": stat.S_IMODE(os.stat(path).st_mode), "text": open(path).read()}
print(json.dumps({"args": args, "config": config, "env": sorted(os.environ)}))
'''


def stand_in_workbench(tmp_path, header=None):
    root = workbench(tmp_path, "vcs/standin.py")
    text = STAND_IN if header is None else STAND_IN.replace("# dependencies = []", header)
    (root / "providers" / "vcs" / "standin.py").write_text(text)
    return root


def test_the_interpreter_follows_the_header(tmp_path):
    bare = tmp_path / "bare.py"
    bare.write_text("#!/usr/bin/env python3\n# /// script\n# dependencies = []\n# ///\n")
    pinned = tmp_path / "pinned.py"
    pinned.write_text('# /// script\n# dependencies = ["keyring==25.7.0"]\n# ///\n')
    assert resolve.interpreter_for(bare) == [sys.executable]
    assert resolve.interpreter_for(pinned) == ["uv", "run"]
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.interpreter_for(tmp_path / "missing.py")
    assert caught.value.kind == "not-configured"


def test_a_script_with_a_lockfile_next_to_it_starts_with_uv_run_locked(tmp_path):
    pinned = tmp_path / "pinned.py"
    pinned.write_text('# /// script\n# dependencies = ["websockets==16.1.1"]\n# ///\n')
    assert resolve.interpreter_for(pinned) == ["uv", "run"]
    (tmp_path / "pinned.py.lock").write_text("version = 1\n")
    assert resolve.interpreter_for(pinned) == ["uv", "run", "--locked"]
    bare = tmp_path / "bare.py"
    bare.write_text("# /// script\n# dependencies = []\n# ///\n")
    (tmp_path / "bare.py.lock").write_text("version = 1\n")
    assert resolve.interpreter_for(bare) == [sys.executable]       # nothing to install, so nothing to lock


def test_the_discord_provider_is_started_with_its_hash_lock():
    script = REPO / "providers" / "messenger" / "discord.py"
    assert (REPO / "providers" / "messenger" / "discord.py.lock").is_file()
    assert resolve.interpreter_for(script) == ["uv", "run", "--locked"]


def test_a_call_returns_the_one_json_object_and_passes_the_arguments(tmp_path):
    root = stand_in_workbench(tmp_path)
    out = resolve.call("integration:vcs", "read-file", ["--repo", "a/b"], root=root, env={"PATH": "/usr/bin:/bin"})
    assert out["args"] == ["read-file", "--repo", "a/b"] and out["config"] is None
    bare = resolve.call("integration:vcs", None, ["commit-files", "--dry-run"], root=root, env={})
    assert bare["args"] == ["commit-files", "--dry-run"]  # no verb: the first argument is the verb


def test_the_configuration_goes_in_a_private_file_removed_afterwards(tmp_path):
    root = stand_in_workbench(tmp_path)
    out = resolve.call("integration:vcs", "list", ["--x"], root=root, config={"provider": "standin"}, env={})
    assert out["args"][:2] == ["list", "--config-file"] and out["args"][-1] == "--x"
    assert out["config"]["mode"] == 0o600 and json.loads(out["config"]["text"]) == {"provider": "standin"}
    assert not Path(out["config"]["path"]).exists()


def test_the_last_non_empty_line_of_stderr_is_kept_beside_the_tail_that_lost_its_line_ends(tmp_path):
    """ATT-1b: a messenger's fetch says a reference is gone by exiting 1 with the word `gone` as the LAST line of stderr; the tail joins the lines, so it cannot say."""
    import types
    script = tmp_path / "p.py"
    script.write_text("# /// script\n# dependencies = []\n# ///\n", encoding="utf-8")
    for stderr, last in (("detail\ngone\n", "gone"), ("gone: not really\nthe platform said 500\n\n", "the platform said 500"), ("", ""), ("   \n\n", ""),
                         ("x" * 500 + "\n", "x" * 200)):
        with pytest.raises(resolve.ProviderCallError) as caught:
            resolve.invoke(str(script), "v", [], run=lambda argv, e=stderr: types.SimpleNamespace(returncode=1, stdout="", stderr=e))
        assert caught.value.stderr_last == last and caught.value.exit_code == 1
        assert " ".join(stderr.split())[-300:] == caught.value.stderr_tail


def test_exit_codes_are_mapped_and_the_tail_is_kept(tmp_path):
    root = stand_in_workbench(tmp_path)
    for code, kind in ((2, "usage"), (3, "not-configured"), (1, "failed"), (7, "failed")):
        with pytest.raises(resolve.ProviderCallError) as caught:
            resolve.call("integration:vcs", "v", [], root=root, env={"STAND_IN_EXIT": str(code)})
        assert (caught.value.kind, caught.value.exit_code) == (kind, code)
        assert caught.value.stderr_tail.endswith("the reason it ended") and len(caught.value.stderr_tail) <= 300


@pytest.mark.parametrize("raw", ["not json", "[1, 2]", ""])
def test_anything_but_one_json_object_is_refused(tmp_path, raw):
    root = stand_in_workbench(tmp_path)
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.call("integration:vcs", "v", [], root=root, env={"STAND_IN_RAW": raw or " "})
    assert caught.value.kind == "failed"


def test_a_given_environment_is_the_whole_environment_of_the_child(tmp_path, monkeypatch):
    root = stand_in_workbench(tmp_path)
    monkeypatch.setenv("CALLER_ONLY_VARIABLE", "x")
    shown = resolve.call("integration:vcs", "v", [], root=root, env={"ONLY_THIS": "1"})["env"]
    assert "ONLY_THIS" in shown and "CALLER_ONLY_VARIABLE" not in shown
    inherited = resolve.call("integration:vcs", "v", [], root=root)["env"]
    assert "CALLER_ONLY_VARIABLE" in inherited  # without env, the caller's environment is inherited


def test_a_class_that_does_not_resolve_is_a_not_configured_error(tmp_path):
    root = workbench(tmp_path)
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.call("integration:vcs", "v", [], root=root, env={})
    assert caught.value.kind == "not-configured" and caught.value.exit_code is None
    with pytest.raises(resolve.ProviderCallError):
        resolve.call("integration:vcs", "v", [], root=root, implementation="other", env={})


def test_a_pinned_header_starts_with_uv_and_a_stand_in_run_replaces_the_start(tmp_path):
    root = stand_in_workbench(tmp_path, header='# dependencies = ["keyring==25.7.0"]')
    seen = []

    def run(argv):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, '{"ok": true}', "")

    assert resolve.call("integration:vcs", "v", ["--a"], root=root, env={}, run=run) == {"ok": True}
    assert seen[0][:2] == ["uv", "run"] and seen[0][2].endswith("standin.py") and seen[0][3:] == ["v", "--a"]


def test_a_start_over_the_timeout_is_a_timeout_error(tmp_path):
    root = stand_in_workbench(tmp_path)
    (root / "providers" / "vcs" / "standin.py").write_text("# dependencies = []\nimport time\ntime.sleep(5)\n")
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.call("integration:vcs", "v", [], root=root, timeout=1, env={})
    assert caught.value.kind == "timeout"


def test_the_command_line_still_resolves_a_class(tmp_path):
    root = stand_in_workbench(tmp_path)
    done = cli(["--class", "integration:vcs", "--root", str(root)])
    assert done.returncode == 0 and done.stdout.strip().endswith("standin.py")


def test_messenger_is_a_class_with_a_platform_parameter_and_telegram_serves_telegram():
    assert resolve.variables("messenger:telegram") == ["MESSENGER_TELEGRAM_PROVIDER", "MESSENGER_PROVIDER"]
    assert resolve.folder("messenger:telegram") == "messenger" and resolve.platform_of("messenger:telegram") == "telegram"
    assert resolve.served_platforms("messenger:<platform>", "telegram", env={}) == ["telegram"]
    got = resolve.resolve("messenger:telegram", env={})
    assert got["implementation"] == "telegram" and got["path"] == str(REPO / "providers" / "messenger" / "telegram.py")
    served = resolve.resolve("messenger:whatsapp", env={})   # MSG-7: whatsapp.py serves whatsapp, with the caller's interpreter
    assert served["implementation"] == "whatsapp" and served["path"] == str(REPO / "providers" / "messenger" / "whatsapp.py")
    with pytest.raises(resolve.Unresolved):   # a platform nobody serves still does not resolve (was whatsapp until MSG-7)
        resolve.resolve("messenger:signal", env={})


def test_whatsapp_cloud_is_a_platform_of_its_own_served_by_a_file_with_a_hyphen_in_its_name():   # MSG-8
    assert resolve.variables("messenger:whatsapp-cloud") == ["MESSENGER_WHATSAPP_CLOUD_PROVIDER", "MESSENGER_PROVIDER"]
    got = resolve.resolve("messenger:whatsapp-cloud", env={})
    assert got["implementation"] == "whatsapp-cloud" and got["path"] == str(REPO / "providers" / "messenger" / "whatsapp-cloud.py")
    assert resolve.served_platforms("messenger:<platform>", "whatsapp-cloud", env={}) == ["whatsapp-cloud"]
    assert resolve.resolve("messenger:whatsapp", env={})["implementation"] == "whatsapp"      # the two do not shadow each other
    assert "whatsapp-cloud" not in resolve.served_platforms("messenger:<platform>", "whatsapp", env={})


def test_whatsapp_twilio_is_a_third_whatsapp_platform_and_the_shared_module_is_no_implementation():   # MSG-9
    assert resolve.variables("messenger:whatsapp-twilio") == ["MESSENGER_WHATSAPP_TWILIO_PROVIDER", "MESSENGER_PROVIDER"]
    got = resolve.resolve("messenger:whatsapp-twilio", env={})
    assert got["implementation"] == "whatsapp-twilio" and got["path"] == str(REPO / "providers" / "messenger" / "whatsapp-twilio.py")
    assert resolve.served_platforms("messenger:<platform>", "whatsapp-twilio", env={}) == ["whatsapp-twilio"]
    assert resolve.resolve("messenger:whatsapp-cloud", env={})["implementation"] == "whatsapp-cloud"   # none shadows another
    for other in ("whatsapp", "whatsapp-cloud", "telegram"):
        assert "whatsapp-twilio" not in resolve.served_platforms("messenger:<platform>", other, env={})
    # a file whose name has an underscore is a module the providers load, never an implementation (providers/resolve.py)
    assert "whatsapp_meta" not in resolve.implementations("messenger:<platform>", env={})


def test_transcriber_speech_is_a_runtime_only_class_served_by_whispercpp():
    assert resolve.variables("transcriber:speech") == ["TRANSCRIBER_SPEECH_PROVIDER", "TRANSCRIBER_PROVIDER"]
    assert resolve.folder("transcriber:speech") == "transcriber" and resolve.platform_of("transcriber:speech") is None
    got = resolve.resolve("transcriber:speech", env={})
    assert got["implementation"] == "whispercpp" and got["path"] == str(REPO / "providers" / "transcriber" / "whispercpp.py")
    assert "transcriber:speech" not in resolve.LISTED   # VD2: no skill requires it, so contracts/environment.md does not list it
    assert resolve.implementations("transcriber:speech", env={}) == ["whispercpp"]
    with pytest.raises(resolve.UnknownClass):
        resolve.variables("transcriber")   # a class is <role>:<target>


def test_renderer_video_is_a_runtime_only_class_whose_default_is_ffmpeg():
    assert resolve.variables("renderer:video") == ["RENDERER_VIDEO_PROVIDER", "RENDERER_PROVIDER"]
    assert resolve.folder("renderer:video") == "renderer" and resolve.platform_of("renderer:video") is None
    got = resolve.resolve("renderer:video", env={})
    assert got["implementation"] == "ffmpeg" and got["source"] == "class-default" and "retired" not in got
    assert got["path"] == str(REPO / "providers" / "renderer" / "ffmpeg.py")
    assert "renderer:video" not in resolve.LISTED   # VD2: no skill requires it, so contracts/environment.md does not list it
    assert resolve.implementations("renderer:video", env={}) == ["ffmpeg"]   # a retired name is never listed, and the underscore modules and hyperframes-image/ are not implementations


def test_the_retired_name_hyperframes_is_read_as_ffmpeg_by_a_caller_and_by_a_variable():
    assert resolve.successor("renderer:video", "hyperframes") == "ffmpeg" and resolve.successor("renderer:video", "ffmpeg") == "ffmpeg"
    assert resolve.successor("sender:email", "hyperframes") == "hyperframes"      # the table is per class
    ffmpeg_path = str(REPO / "providers" / "renderer" / "ffmpeg.py")
    asked = resolve.resolve("renderer:video", env={}, implementation="hyperframes")
    assert asked["implementation"] == "ffmpeg" and asked["path"] == ffmpeg_path and asked["source"] == "configuration" and asked["retired"] == "hyperframes"
    for variable in ("RENDERER_PROVIDER", "RENDERER_VIDEO_PROVIDER"):
        named = resolve.resolve("renderer:video", env={variable: "hyperframes"})
        assert named["implementation"] == "ffmpeg" and named["path"] == ffmpeg_path and named["source"] == "environment"
        assert named["variable"] == variable and named["retired"] == "hyperframes"
    plain = resolve.resolve("renderer:video", env={"RENDERER_PROVIDER": "ffmpeg"})
    assert plain["implementation"] == "ffmpeg" and "retired" not in plain


def test_an_unknown_renderer_name_is_still_refused_and_the_message_lists_no_retired_name():
    with pytest.raises(resolve.Unresolved) as caught:
        resolve.resolve("renderer:video", env={}, implementation="heygen")
    assert "shipped: ['ffmpeg']" in str(caught.value)
    with pytest.raises(resolve.Unresolved):
        resolve.resolve("renderer:video", env={"RENDERER_PROVIDER": "heygen"})


def test_the_retired_names_have_one_table_and_the_runtime_keeps_none():
    found = subprocess.run(["git", "grep", "-n", '"hyperframes": "ffmpeg"', "--", "runtime", "scripts", "providers"], cwd=REPO, capture_output=True, text=True)
    lines = [line for line in found.stdout.splitlines() if not line.startswith(("providers/resolve.py:", "scripts/tests/", "runtime/tests/"))]
    assert lines == []


def test_fetcher_video_is_a_runtime_only_class_served_by_ytdlp():
    assert resolve.variables("fetcher:video") == ["FETCHER_VIDEO_PROVIDER", "FETCHER_PROVIDER"]
    assert resolve.folder("fetcher:video") == "fetcher" and resolve.platform_of("fetcher:video") is None
    got = resolve.resolve("fetcher:video", env={})
    assert got["implementation"] == "ytdlp" and got["source"] == "only-implementation"
    assert got["path"] == str(REPO / "providers" / "fetcher" / "ytdlp.py")
    assert "fetcher:video" not in resolve.LISTED   # no skill requires it, so contracts/environment.md does not list it
    assert resolve.implementations("fetcher:video", env={}) == ["ytdlp"]   # the underscore modules and tests/ are not implementations


# --- starting a long-lived verb (resolve.start) ----------------------------------------------------------------

LONG_LIVED = '''# /// script
# dependencies = []
# ///
import json, os, sys
sys.stdout.buffer.write((json.dumps({"args": sys.argv[1:], "pgid": os.getpgid(0), "sid": os.getsid(0)}) + "\\n").encode())
sys.stdout.buffer.flush()
sys.stderr.write("diagnostic\\n")
sys.stderr.flush()
sys.stdin.buffer.read()
'''


def test_start_runs_the_verb_in_its_own_session_with_three_binary_pipes_and_the_given_arguments(tmp_path):
    import os
    root = stand_in_workbench(tmp_path)
    (root / "providers" / "vcs" / "standin.py").write_text(LONG_LIVED)
    proc = resolve.start("integration:vcs", "listen", ["--platform", "chirp"], root=root, env={"PATH": "/usr/bin:/bin"})
    try:
        said = json.loads(proc.stdout.readline())
        assert said["args"] == ["listen", "--platform", "chirp"]
        assert said["sid"] == proc.pid == said["pgid"] != os.getpgid(0)   # a session of its own: the group is the child's
        assert isinstance(said, dict) and proc.stdin.write(b"") == 0   # binary pipes
    finally:
        proc.stdin.close()
        assert proc.wait(10) == 0
        assert proc.stderr.read() == b"diagnostic\n"   # stderr is a pipe the caller reads, not inherited
        proc.stdout.close()
        proc.stderr.close()


def test_start_picks_the_interpreter_as_call_does_and_passes_the_pipes_and_the_session(tmp_path, monkeypatch):
    seen = []

    class Fake:
        pid = 1

    def popen(argv, **kw):
        seen.append((argv, kw))
        return Fake()

    monkeypatch.setattr(resolve.subprocess, "Popen", popen)
    bare = stand_in_workbench(tmp_path / "a")
    resolve.start("integration:vcs", "listen", ["--x", 3], root=bare, env={"K": "v"})
    pinned = stand_in_workbench(tmp_path / "b", header='# dependencies = ["keyring==25.7.0"]')
    resolve.start("integration:vcs", "listen", [], root=pinned, env={})
    (argv, kw), (argv2, _) = seen
    assert argv[0] == sys.executable and argv[1].endswith("standin.py") and argv[2:] == ["listen", "--x", "3"]
    assert argv2[:2] == ["uv", "run"] and argv2[2].endswith("standin.py") and argv2[3:] == ["listen"]
    assert argv[0] == resolve.interpreter_for(argv[1])[0]
    assert kw["stdin"] == kw["stdout"] == kw["stderr"] == subprocess.PIPE
    assert kw["text"] is False and kw["start_new_session"] is True and kw["close_fds"] is True and kw["env"] == {"K": "v"}


def test_start_names_a_class_that_does_not_resolve_and_a_program_that_cannot_start(tmp_path, monkeypatch):
    root = stand_in_workbench(tmp_path)
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.start("integration:vcs", "listen", [], root=root, implementation="other", env={})
    assert caught.value.kind == "not-configured"

    def refuse(argv, **kw):
        raise PermissionError(13, "denied")

    monkeypatch.setattr(resolve.subprocess, "Popen", refuse)
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.start("integration:vcs", "listen", [], root=root, env={})
    assert caught.value.kind == "failed" and "PermissionError" in caught.value.reason


# --- package IX-2b: the class model:text and the standard input of a call ------------------------------------------

STDIN_ECHO = ("# /// script\n# requires-python = \">=3.9\"\n# dependencies = []\n# ///\nimport json, sys\n"
              "print(json.dumps({\"args\": sys.argv[1:], \"stdin\": sys.stdin.read()}))\n")


def echo_workbench(tmp_path):
    root = workbench(tmp_path, "model/echo.py")
    (root / "providers" / "model" / "echo.py").write_text(STDIN_ECHO)
    return root


def test_model_text_is_a_runtime_only_class_that_resolves_to_chat_http_in_this_checkout():
    assert "model" in resolve.ROLES and "model:text" not in resolve.LISTED
    assert resolve.folder("model:text") == "model" and resolve.variables("model:text") == ["MODEL_TEXT_PROVIDER", "MODEL_PROVIDER"]
    got = resolve.resolve("model:text", root=REPO, env={})
    assert got["implementation"] == "chat-http" and Path(got["path"]) == REPO / "providers" / "model" / "chat-http.py"
    assert got["source"] == "only-implementation"
    with pytest.raises(resolve.Unresolved):                     # a name from the environment is accepted only when shipped
        resolve.resolve("model:text", root=REPO, env={"MODEL_TEXT_PROVIDER": "chat_http"})
    with pytest.raises(resolve.UnknownClass):                   # a bare role is none
        resolve.resolve("model", root=REPO, env={})


def test_a_text_on_stdin_reaches_the_child_and_no_file_is_written_for_it(tmp_path, monkeypatch):
    root = echo_workbench(tmp_path)
    made = []
    monkeypatch.setattr(resolve.tempfile, "mkstemp", lambda *a, **k: made.append(a) or (_ for _ in ()).throw(AssertionError("a temp file")))
    text = "line one\né 中\n" + "x" * 200000                 # more than a pipe buffer, with non-ASCII text
    out = resolve.call("model:text", "complete", ["--dry-run"], root=root, env={}, stdin=text)
    assert out == {"args": ["complete", "--dry-run"], "stdin": text} and made == []
    assert resolve.call("model:text", "complete", [], root=root, env={}, stdin="")["stdin"] == ""


def test_stdin_is_refused_with_a_configuration_and_when_it_is_not_a_text(tmp_path):
    root = echo_workbench(tmp_path)
    for kw in ({"stdin": "x", "config": {"a": 1}}, {"stdin": b"bytes"}, {"stdin": 5}):
        with pytest.raises(resolve.ProviderCallError) as caught:
            resolve.call("model:text", "complete", [], root=root, env={}, **kw)
        assert caught.value.kind == "usage"


def test_a_stand_in_run_gets_the_stdin_only_when_there_is_one(tmp_path):
    root = echo_workbench(tmp_path)
    seen = []

    def old(argv):                       # a stand-in written before stdin existed keeps working
        seen.append(("old", argv))
        return subprocess.CompletedProcess(argv, 0, '{"ok": true}', "")

    def new(argv, stdin):
        seen.append(("new", argv, stdin))
        return subprocess.CompletedProcess(argv, 0, '{"ok": true}', "")

    assert resolve.call("model:text", "complete", [], root=root, env={}, run=old) == {"ok": True}
    assert resolve.call("model:text", "complete", [], root=root, env={}, run=new, stdin="body") == {"ok": True}
    assert [s[0] for s in seen] == ["old", "new"] and seen[1][2] == "body" and len(seen[0]) == 2


def test_vacuity_a_stand_in_that_takes_no_stdin_cannot_be_given_one(tmp_path):
    root = echo_workbench(tmp_path)
    with pytest.raises(TypeError):
        resolve.call("model:text", "complete", [], root=root, env={}, stdin="x", run=lambda argv: subprocess.CompletedProcess(argv, 0, "{}", ""))


def test_the_config_file_is_still_written_when_there_is_no_stdin(tmp_path):
    root = stand_in_workbench(tmp_path)
    out = resolve.call("integration:vcs", "list", [], root=root, config={"a": 1}, env={}, stdin=None)
    assert out["config"]["mode"] == 0o600 and not Path(out["config"]["path"]).exists()


MARK = "Zanzibar"      # planted in the message of an error: nothing that repeats what a program printed may hold it
TOP = "Traceback (most recent call last):\n"
BROKEN = """# /// script
# dependencies = []
# ///
import json, sys
print("reading the account", file=sys.stderr)
def send():
    try:
        json.loads("Zanzibar owes us")
    except ValueError as cause:
        raise RuntimeError("Zanzibar owes us\\nchanged: Zanzibar" + " Zanzibar" * 100) from cause
send()
"""


def test_a_provider_that_breaks_is_said_by_class_files_and_lines(tmp_path):
    """RUN-OUT-3: the reason, the tail and the last line hold no message, and the exit code and the kind are what they were."""
    script = tmp_path / "broken.py"
    script.write_text(BROKEN, encoding="utf-8")
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.invoke(str(script), "send", [])
    e = caught.value
    assert (e.kind, e.exit_code) == ("failed", 1)
    assert MARK not in str(e) + e.reason + e.stderr_tail + e.stderr_last
    assert "RuntimeError at broken.py:11 > broken.py:10" in e.reason and "unexpected error " in e.stderr_tail and "changed:" not in e.stderr_last


def test_what_a_program_printed_keeps_its_own_words_and_no_message_of_a_traceback():
    said = resolve.without_message
    for own in ("", "error: changed: the task is not at the etag\n", "403 not enough permissions"):
        assert said(own) == own
    frame = '  File "/a/b.py", line 2, in f\n    f()\n'
    assert said("reading\n" + TOP + frame + f"KeyError: '{MARK}'\n403 for {MARK}\n") == "reading\nunexpected error KeyError at b.py:2"


def test_a_traceback_whose_lines_a_program_joined_gives_no_word_after_its_header():
    """A child that quotes the end of its own child's traceback on one line: what follows it, on that line or on the next, is the message."""
    joined = f"error: the gate failed: {TOP.strip()} File \"/a/b.py\", line 2, in f KeyError: '{MARK}'\n{MARK}: owes\n"
    assert resolve.without_message(joined) == "error: the gate failed: unexpected error"


def test_a_provider_that_does_not_compile_is_said_by_class_file_and_line(tmp_path):
    """A syntax error is printed with no traceback header."""
    script = tmp_path / "broken.py"
    script.write_text('# /// script\n# dependencies = []\n# ///\nx = "Zanzibar owes us\n', encoding="utf-8")
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.invoke(str(script), "send", [])
    e = caught.value
    assert MARK not in str(e) + e.reason + e.stderr_tail + e.stderr_last
    assert e.reason == "unexpected error SyntaxError at broken.py:4"


def test_a_traceback_that_lost_its_header_is_read_from_its_first_call():
    """Cut at a line start. What came before stays, and a chained traceback behind it is still read."""
    said = resolve.without_message
    frame = '  File "/a/b.py", line 2, in f\n    f()\n'
    assert said(f"reading\n{frame}KeyError: '{MARK}'\n") == "reading\nunexpected error KeyError at b.py:2"
    meanwhile = "\nDuring handling of the above exception, another exception occurred:\n\n"
    assert said(f"{frame}KeyError: '{MARK}'\n{meanwhile}{TOP}{frame}ValueError: {MARK}\n") == "unexpected error KeyError at b.py:2, then ValueError at b.py:2"


def test_a_persons_words_that_quote_a_call_stay_unless_the_quote_is_a_whole_line():
    said = resolve.without_message
    quoted = 'error: refused: the text holds `  File "a.py", line 2`, which is not allowed\n'
    assert said(quoted) == quoted
    assert said('error: refused, the text is:\n  File "a.py", line 2\nand more of it\n') == "error: refused, the text is:\nunexpected error at a.py:2"
    longer = 'error: refused, the text is:\n  File "a.py", line 3 and more\n'      # the line goes on: it is no call
    assert said(longer) == longer


def test_a_missing_module_keeps_its_name_and_no_other_message_does(tmp_path):
    """A person who installs it needs the name."""
    said, frame = resolve.without_message, TOP + '  File "/a/b.py", line 2, in f\n'
    assert said(frame + "ModuleNotFoundError: No module named 'web.sockets_2'\n") == "unexpected error ModuleNotFoundError: No module named 'web.sockets_2' at b.py:2"
    assert said(frame + "ModuleNotFoundError: No module named 'yaml.x'; 'yaml' is not a package\n") == "unexpected error ModuleNotFoundError: No module named 'yaml.x' at b.py:2"
    for line in ("ModuleNotFoundError: Zanzibar owes us", "ModuleNotFoundError: No module named 'Zanzibar owes'", "ModuleNotFoundError: No module named '" + "Zanzibar" * 11 + "'",
                 "ModuleNotFoundError: No module named 'x' Zanzibar", "KeyError: No module named 'Zanzibar'"):
        assert said(frame + line + "\n") == "unexpected error " + line.partition(":")[0] + " at b.py:2", line
    script = tmp_path / "missing.py"
    script.write_text("# /// script\n# dependencies = []\n# ///\nimport a_module_nobody_has\n", encoding="utf-8")
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.invoke(str(script), "send", [])
    assert caught.value.reason == "unexpected error ModuleNotFoundError: No module named 'a_module_nobody_has' at missing.py:4"


def test_a_coloured_traceback_is_read_as_a_plain_one():
    """Python 3.13 colours a traceback when FORCE_COLOR is set."""
    red, off = "\x1b[35m", "\x1b[0m"
    call = f'  File {red}"/a/b.py"{off}, line {red}2{off}, in {red}f{off}\n'
    line = f"\x1b[1;35mKeyError{off}: {red}'{MARK}'{off}\n"
    assert resolve.without_message(TOP + call + line) == "unexpected error KeyError at b.py:2"
    assert resolve.without_message(call + line) == "unexpected error KeyError at b.py:2"
    own = f"{red}error: changed{off}\n"
    assert resolve.without_message(own) == own


def test_the_tail_of_an_answer_that_is_not_json_is_read_too(tmp_path):
    script = tmp_path / "quiet.py"
    script.write_text("# /// script\n# dependencies = []\n# ///\n", encoding="utf-8")
    trace = TOP + f'  File "/a/b.py", line 2, in f\nKeyError: \'{MARK}\'\n'
    with pytest.raises(resolve.ProviderCallError) as caught:
        resolve.invoke(str(script), "send", [], run=lambda argv: subprocess.CompletedProcess(argv, 0, "not json", trace))
    assert caught.value.stderr_tail == "unexpected error KeyError at b.py:2" and MARK not in str(caught.value)


def test_a_provider_that_was_killed_says_so_before_what_it_had_printed(tmp_path):
    """A phone is told an unknown outcome by it (runtime/messaging_failure.py): the provider may have acted before it was stopped."""
    script = tmp_path / "killed.py"
    script.write_text("# /// script\n# dependencies = []\n# ///\n", encoding="utf-8")
    for code, stderr, reason in ((-9, "uploading\n", "exit -9: uploading"), (-9, "", "exit -9"), (137, "uploading\n", "exit 137: uploading")):      # 137: `uv run`
        with pytest.raises(resolve.ProviderCallError) as caught:
            resolve.invoke(str(script), "send", [], run=lambda argv: subprocess.CompletedProcess(argv, code, "", stderr))
        assert (caught.value.reason, caught.value.kind, caught.value.stderr_tail) == (reason, "failed", stderr.strip())
