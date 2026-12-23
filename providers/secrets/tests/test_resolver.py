"""Tests for the secret resolver (no real secret store: a fake object stands in for keyring).

Run: uv run --with pytest pytest providers/secrets/tests
"""
from __future__ import annotations

import atexit
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "resolver.py"
ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("workbench_secret_resolver_test", SCRIPT)
res = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = res
spec.loader.exec_module(res)

SENTINEL = "zz-not-a-real-value-41"


class FakeStore:
    def __init__(self, values=None, fail=False):
        self.values, self.fail, self.asked = values or {}, fail, []

    def get_password(self, service, username):
        self.asked.append((service, username))
        if self.fail:
            raise RuntimeError("locked")
        return self.values.get(username)


def test_environment_wins_then_aliases_then_store():
    store = FakeStore({"github": "from-store"})
    assert res.resolve("VCS_GITHUB_TOKEN", environ={"VCS_GITHUB_TOKEN": "a", "GITHUB_TOKEN": "b"}, store=store) \
        == ("a", "environment (VCS_GITHUB_TOKEN)")
    assert res.resolve("VCS_GITHUB_TOKEN", environ={"VCS_GITHUB_TOKEN": "  ", "GITHUB_TOKEN": "b"}, store=store) \
        == ("b", "environment (GITHUB_TOKEN)")
    assert store.asked == []
    assert res.resolve("VCS_GITHUB_TOKEN", environ={}, store=store) == ("from-store", "secret store")
    assert store.asked == [("openhora", "github")]


class ServiceStore:
    """A secret store that keeps its values per (service, username), as the real one does, and records each question."""

    def __init__(self, values=None, fail_for=()):
        self.values, self.fail_for, self.asked = values or {}, set(fail_for), []

    def get_password(self, service, username):
        self.asked.append((service, username))
        if service in self.fail_for:
            raise RuntimeError("locked")
        return self.values.get((service, username))


def test_the_service_is_openhora_and_no_legacy_service_exists():
    assert res.SERVICE == "openhora"
    assert not hasattr(res, "LEGACY_SERVICE") and not hasattr(res, "LEGACY_LABEL")


def test_a_secret_found_under_the_new_service_is_read_from_it_alone():
    store = ServiceStore({("openhora", "github"): "new-value"})
    assert res.resolve("VCS_GITHUB_TOKEN", environ={}, store=store) == ("new-value", "secret store")
    assert store.asked == [("openhora", "github")]
    assert res.resolve_detail("VCS_GITHUB_TOKEN", environ={}, store=store) == ("new-value", "secret store", "openhora")


def test_a_secret_held_only_under_the_old_service_is_missing_and_the_store_is_asked_for_openhora_only():
    store = ServiceStore({("ai-workbench", "github"): "old-value"})
    assert res.resolve("VCS_GITHUB_TOKEN", environ={}, store=store) is None
    assert store.asked == [("openhora", "github")]
    assert res.resolve_detail("VCS_GITHUB_TOKEN", environ={}, store=store) is None


def test_a_value_that_is_blank_under_the_new_service_is_missing():
    store = ServiceStore({("openhora", "github"): "   ", ("ai-workbench", "github"): "old-value"})
    assert res.resolve_detail("VCS_GITHUB_TOKEN", environ={}, store=store) is None


def test_a_locked_store_is_not_found():
    locked = ServiceStore({("openhora", "github"): "value"}, fail_for={"openhora"})
    assert res.resolve("VCS_GITHUB_TOKEN", environ={}, store=locked) is None
    assert res.resolve_detail("VCS_GITHUB_TOKEN", environ={}, store=ServiceStore()) is None


def test_the_environment_answer_has_no_service():
    store = ServiceStore({("openhora", "github"): "new-value"})
    assert res.resolve_detail("VCS_GITHUB_TOKEN", environ={"VCS_GITHUB_TOKEN": "env"}, store=store) \
        == ("env", "environment (VCS_GITHUB_TOKEN)", None)
    assert store.asked == []


def test_report_says_which_service_answered_and_never_carries_a_value():
    store = ServiceStore({("ai-workbench", "github"): SENTINEL, ("openhora", "notion"): SENTINEL})
    rows = {r["name"]: r for r in res.report(environ={"LINKEDIN_CLIENT_SECRET": SENTINEL}, store=store)}
    assert rows["VCS_GITHUB_TOKEN"]["found"] is False and rows["VCS_GITHUB_TOKEN"]["service"] is None
    assert rows["NOTION_TOKEN"]["found"] and rows["NOTION_TOKEN"]["service"] == "openhora"
    assert rows["LINKEDIN_CLIENT_SECRET"]["found"] and rows["LINKEDIN_CLIENT_SECRET"]["service"] is None
    assert rows["LINKEDIN_CLIENT_ID"]["found"] is False and rows["LINKEDIN_CLIENT_ID"]["service"] is None
    assert SENTINEL not in json.dumps(list(rows.values()))


def test_cli_check_and_list_never_say_legacy(monkeypatch, capsys):
    store = ServiceStore({("ai-workbench", "github"): SENTINEL, ("openhora", "notion"): SENTINEL})
    monkeypatch.setattr(res, "_keyring", lambda: store)
    monkeypatch.setattr(res, "REGISTRY", dict(res.REGISTRY))
    for name in res.REGISTRY:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert res.main(["--check", "VCS_GITHUB_TOKEN"]) == 3
    capsys.readouterr()
    assert res.main(["--check", "NOTION_TOKEN"]) == 0
    assert json.loads(capsys.readouterr().out)["service"] == "openhora"
    assert res.main(["--list", "--json"]) == 0
    listed = {r["name"]: r for r in json.loads(capsys.readouterr().out)}
    assert listed["VCS_GITHUB_TOKEN"]["found"] is False and listed["NOTION_TOKEN"]["service"] == "openhora"
    assert res.main(["--list"]) == 0
    text = capsys.readouterr().out
    assert "(legacy)" not in text and SENTINEL not in text


def test_the_command_that_stores_a_secret_names_the_new_service_only():
    assert res.how_to_set(res.REGISTRY["NOTION_TOKEN"]).endswith("keyring set openhora notion")
    assert "ai-workbench" not in res.how_to_set(res.REGISTRY["VCS_GITHUB_TOKEN"])
    assert "keyring set openhora <username>" in res.__doc__ and "keyring set ai-workbench" not in res.__doc__


def test_store_is_skipped_when_not_allowed_or_unavailable():
    store = FakeStore({"linkedin-client-secret": "x"})
    assert res.resolve("LINKEDIN_CLIENT_SECRET", allow_store=False, environ={}, store=store) is None
    assert store.asked == []
    assert res.resolve("LINKEDIN_CLIENT_SECRET", environ={}, store=None) is None
    assert res.resolve("LINKEDIN_CLIENT_SECRET", environ={}, store=FakeStore(fail=True)) is None


def test_unregistered_names_are_refused():
    with pytest.raises(res.NotRegistered):
        res.resolve("HOME", environ={"HOME": "/root"})


def test_report_never_carries_a_value():
    env = {name: SENTINEL for name in res.REGISTRY}
    rows = res.report(environ=env, store=None)
    assert {r["name"] for r in rows} == set(res.REGISTRY)
    assert all(r["found"] for r in rows)
    assert SENTINEL not in json.dumps(rows)


# A child process gets its own empty home and config folders, never the person's: the password-manager mapping file (S16) is looked for
# under XDG_CONFIG_HOME, else under HOME, and a file there must not make a test start the real tool.
EMPTY_HOME = tempfile.mkdtemp(prefix="wb-resolver-home-")
atexit.register(shutil.rmtree, EMPTY_HOME, ignore_errors=True)


def run(*args, env=None):
    base = {"PATH": os.environ["PATH"], "HOME": EMPTY_HOME, "XDG_CONFIG_HOME": EMPTY_HOME}
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          env={**base, **(env or {})}, timeout=60)


def test_cli_check_and_list_print_no_value():
    found = run("--check", "LINKEDIN_CLIENT_SECRET", env={"LINKEDIN_CLIENT_SECRET": SENTINEL})
    assert found.returncode == 0 and SENTINEL not in found.stdout + found.stderr
    assert json.loads(found.stdout)["source"] == "environment (LINKEDIN_CLIENT_SECRET)"
    listed = run("--list", env={name: SENTINEL for name in res.REGISTRY})
    assert listed.returncode == 0 and SENTINEL not in listed.stdout + listed.stderr
    assert run("--check", "NOT_A_SECRET").returncode == 2
    assert run("--bogus").returncode == 2


def table_cells(secret):
    """The row contracts/secrets.md must carry for a registry entry, cell by cell."""
    def tick(items):
        return ", ".join(f"`{x}`" for x in items) or "none"
    return [f"`{secret.name}`", tick(secret.aliases), secret.purpose, secret.permission, tick(secret.readers),
            f"`{secret.store_username}`" if secret.store_username else "none",
            secret.set_local or "`keyring set`", secret.note or "none"]


def contract_table():
    """The rows of the table under "## Registry" in contracts/secrets.md, as lists of cells."""
    text = (ROOT / "contracts" / "secrets.md").read_text(encoding="utf-8")
    section = text.split("\n## Registry\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines]


def test_every_reader_exists():
    for secret in res.REGISTRY.values():
        for reader in secret.readers:
            assert (ROOT / reader.split()[0]).exists(), reader


def test_the_contract_table_equals_the_registry_cell_by_cell():
    header, rule, *rows = contract_table()
    assert len(header) == 8 and set("".join(rule)) == {"-"}
    assert [row[0] for row in rows] == [f"`{name}`" for name in res.REGISTRY], "one row per secret, in the registry's order"
    for row, secret in zip(rows, res.REGISTRY.values()):
        assert len(row) == len(header), secret.name
        for title, cell, expected in zip(header, row, table_cells(secret)):
            assert cell == expected, f"contracts/secrets.md, {secret.name}, column {title!r}"


def test_the_core_registry_names_no_adapter():
    """Principles 1 and 2: an adapter's secrets are registered by the adapter, never listed here."""
    for secret in res.REGISTRY.values():
        assert not any(reader.startswith(("adapters/", "evals/")) for reader in secret.readers), secret.name
    source = SCRIPT.read_text(encoding="utf-8")
    contract = (ROOT / "contracts" / "secrets.md").read_text(encoding="utf-8")
    for text in (source, contract):
        assert not [line for line in text.splitlines() if "adapters/" in line and "adapters/<harness>/" not in line]


@pytest.fixture
def registry(monkeypatch):
    """A copy of the registry that a test may merge into."""
    monkeypatch.setattr(res, "REGISTRY", dict(res.REGISTRY))
    return res.REGISTRY


DEMO = {"name": "DEMO_MODEL_KEY", "purpose": "a demo key", "permission": "none", "readers": ["a/reader.sh"],
        "store_username": "demo"}


def test_register_merges_entries_given_from_outside(registry):
    core = dict(registry)
    assert res.register([DEMO], origin="demo") == ["DEMO_MODEL_KEY"]
    assert {k: registry[k] for k in core} == core, "what the core registers is untouched"
    store = FakeStore({"demo": "from-store"})
    assert res.resolve("DEMO_MODEL_KEY", environ={"DEMO_MODEL_KEY": "e"}, store=store) == ("e", "environment (DEMO_MODEL_KEY)")
    assert res.resolve("DEMO_MODEL_KEY", environ={}, store=store) == ("from-store", "secret store")
    assert "DEMO_MODEL_KEY" in {row["name"] for row in res.report(environ={}, store=None)}


def test_a_name_registered_twice_joins_its_readers_and_must_agree_on_the_lookup(registry):
    res.register([DEMO, {**DEMO, "purpose": "said again", "readers": ["b/reader.py", "a/reader.sh"]}])
    assert registry["DEMO_MODEL_KEY"].readers == ("a/reader.sh", "b/reader.py")
    assert registry["DEMO_MODEL_KEY"].purpose == "a demo key"
    with pytest.raises(ValueError, match="already registered"):
        res.register([{**DEMO, "store_username": "elsewhere"}])
    with pytest.raises(ValueError, match="already registered"):
        res.register([{**DEMO, "name": "LINKEDIN_CLIENT_SECRET"}])  # a core secret cannot be pointed at another store entry
    assert registry["LINKEDIN_CLIENT_SECRET"].store_username == "linkedin-client-secret"


@pytest.mark.parametrize("entries", [
    "not a list", ["not an object"], [{"name": "X_KEY"}], [{**DEMO, "extra": 1}], [{**DEMO, "name": "lower_case"}],
    [{**DEMO, "name": "1_KEY"}], [{**DEMO, "readers": "a/reader.sh"}], [{**DEMO, "aliases": [3]}], [{**DEMO, "note": 3}],
])
def test_a_malformed_registry_is_refused_whole(registry, entries):
    before = dict(registry)
    with pytest.raises(ValueError):
        res.register([{**DEMO, "name": "GOOD_KEY"}] + entries if isinstance(entries, list) else entries)
    assert registry == before, "nothing is merged from a registry with a bad entry"


def test_register_file_reads_the_secrets_list_of_a_manifest(registry, tmp_path):
    manifest = tmp_path / "adapter.json"
    manifest.write_text(json.dumps({"harness": "demo", "secrets": [DEMO]}), encoding="utf-8")
    assert res.register_file(manifest) == ["DEMO_MODEL_KEY"]
    (tmp_path / "none.json").write_text(json.dumps({"harness": "demo"}), encoding="utf-8")
    assert res.register_file(tmp_path / "none.json") == []
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    for bad in (tmp_path / "broken.json", tmp_path / "absent.json"):
        with pytest.raises(ValueError, match="cannot be read"):
            res.register_file(bad)


def test_cli_registry_flag_merges_before_list_and_check(tmp_path):
    manifest = tmp_path / "adapter.json"
    manifest.write_text(json.dumps({"secrets": [DEMO]}), encoding="utf-8")
    assert run("--check", "DEMO_MODEL_KEY").returncode == 2, "not registered until a caller hands the file over"
    found = run("--registry", str(manifest), "--check", "DEMO_MODEL_KEY", env={"DEMO_MODEL_KEY": SENTINEL})
    assert found.returncode == 0 and SENTINEL not in found.stdout + found.stderr
    listed = run("--registry", str(manifest), "--list", "--json", env={"DEMO_MODEL_KEY": SENTINEL})
    assert listed.returncode == 0 and SENTINEL not in listed.stdout
    assert [r["name"] for r in json.loads(listed.stdout)][-1] == "DEMO_MODEL_KEY"
    assert run("--registry").returncode == 2
    assert run("--registry", str(manifest)).returncode == 2
    assert run("--registry", str(tmp_path / "absent.json"), "--list").returncode == 2


def test_the_pull_request_token_has_a_row_of_its_own_and_the_everyday_token_lost_that_permission():
    """WP-4.11 of the platform plan: open-pr reads VCS_GITHUB_PR_TOKEN (store username github-pr), and the
    everyday token's row no longer names the pull-request permission."""
    everyday, own = res.REGISTRY["VCS_GITHUB_TOKEN"], res.REGISTRY["VCS_GITHUB_PR_TOKEN"]
    assert own.store_username == "github-pr" and own.aliases == () and everyday.store_username == "github"
    assert "Pull requests: Read and write" in own.permission and "Pull requests" not in everyday.permission
    assert "pull request" not in everyday.purpose and own.purpose == "open a pull request (open-pr); nothing else"
    assert own.readers == ("providers/vcs/github.py", "runtime/effects.py")
    store = FakeStore({"github": "everyday", "github-pr": "own"})
    assert res.resolve("VCS_GITHUB_PR_TOKEN", environ={"VCS_GITHUB_TOKEN": "x", "GITHUB_TOKEN": "y"}, store=store) \
        == ("own", "secret store")


def test_the_subprocess_helper_never_reaches_a_mapping_under_the_real_home(tmp_path, monkeypatch):
    """The reviewer's probe: a fake home with a 0600 mapping for several registered names, a recording FAKE `op` first on the PATH and
    XDG_CONFIG_HOME unset. The child resolver of `run` must see neither: zero calls."""
    from fake_op import FakeOp
    op = FakeOp(tmp_path / "bin")
    op.answer("*", stdout=SENTINEL)
    home = tmp_path / "home"
    (home / ".config" / "openhora").mkdir(parents=True)
    mapping = home / ".config" / "openhora" / "password-manager.json"
    names = ("VCS_GITHUB_TOKEN", "NOTION_TOKEN", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_CLIENT_ID")
    mapping.write_text(json.dumps({"backend": "1password", "references": {n: "op://Example Vault/item/credential" for n in names}}),
                       encoding="utf-8")
    mapping.chmod(0o600)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{op.folder}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    for name in (*names, "GITHUB_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    for args in (("--list",), ("--list", "--json"), *(("--check", n) for n in names)):
        done = run(*args)
        assert SENTINEL not in done.stdout + done.stderr, args
    assert op.calls() == []


@pytest.mark.parametrize("reads", ["report", "credentials_status"])
def test_a_name_registered_while_the_registry_is_read_does_not_stop_the_reading(monkeypatch, tmp_path, reads):
    """The service answers requests in threads: one lists the secrets while another registers a model's key (ops_core._own_key). The name
    is added here in the middle of the reading, at the first secret read, so no thread and no luck is needed (issue #1393)."""
    monkeypatch.setattr(res, "REGISTRY", dict(res.REGISTRY))
    before, name = list(res.REGISTRY), "EXAMPLE_REGISTERED_MEANWHILE"
    step = {"report": "resolve_state", "credentials_status": "_from_directory"}[reads]
    real, read = getattr(res, step), []

    def and_registers(*args, **kwargs):
        read.append(args[0])
        if len(read) == 1:
            res.register([{"name": name, "purpose": "invented", "permission": "none", "readers": ["a test"]}], origin="a test")
        return real(*args, **kwargs)
    monkeypatch.setattr(res, step, and_registers)
    folder = tmp_path / "credentials"
    folder.mkdir(mode=0o700)
    environ = {"OPENHORA_CREDENTIALS_DIR": str(folder), "XDG_CONFIG_HOME": str(tmp_path)}
    if reads == "report":
        assert [row["name"] for row in res.report(environ, store=None)] == before
    else:
        assert res.credentials_status(environ)["state"] == "ok" and len(read) == len(before)
    assert name in res.REGISTRY
