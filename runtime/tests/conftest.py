"""Two rules for the tests of the runtime. The first: nothing a test does to the process outlives it.

The service, `ops.stop_runs` and the lab's `session()` end by setting a STOPPING flag, a module-level event that a
later `run_group` reads as "no child starts any more" (it then answers as a timeout). Run in one process in file order,
the tests that clear it happen to follow the ones that set it; split across workers (pytest-xdist), a test lands behind
any other. So each test ends with the flag clear, in the two modules that hold one. The second is at the end of this file.
"""
import importlib
import os
import sys
from pathlib import Path

import pytest

STOPPING_OWNERS = ("ops_runs", "workbench_eval_execution")


def clear_stopping_flags():
    """Clear the STOPPING flag of each module that holds one and is loaded."""
    for name in STOPPING_OWNERS:
        flag = getattr(sys.modules.get(name), "STOPPING", None)
        if hasattr(flag, "clear"):
            flag.clear()


@pytest.fixture(autouse=True)
def a_stopping_flag_does_not_outlive_its_test():
    yield
    clear_stopping_flags()


@pytest.fixture(autouse=True)
def no_test_reaches_the_real_secret_store(monkeypatch, tmp_path):
    """A message of the runtime that tells a locked secret store from a missing key asks the store for a name nothing stores
    (runtime/secret_state.py). No test may reach the real keyring or the real credentials directory: the keyring library, when it
    is installed, gets its null backend, and the answer kept between two tests is dropped."""
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setenv("OPENHORA_CREDENTIALS_DIR", str(tmp_path / "no-credentials-directory"))   # never the home folder's real one
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "no-state-directory"))   # never the person's real state folder (SERVICE-STARTS: the shells remember there which projects they read)
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "no-config-directory"))   # never the person's real password-manager mapping file (S16)
    monkeypatch.delenv("WB_EVAL_CONTAINER", raising=False)
    monkeypatch.setenv("OPENHORA_UPKEEP_CONTAINERS", "off")   # the sweep of orphan containers never reaches the real docker from a test
    kept = getattr(sys.modules.get("secret_state"), "forget", None)
    if kept is not None:
        kept()
    yield


# The page's client answers from its mocks (interface/js/mocks/index.js, the mock rule) until each route goes live. Every test of the runtime runs
# Node with OPENHORA_MOCKS=off, set here for the whole session (a fixture of a wider scope runs Node before any function fixture), so a test of a
# real route proves the real request; a test of the mocks turns them on for its own run only (test_interface_mocks.py).
os.environ["OPENHORA_MOCKS"] = "off"
os.environ["OPENHORA_MOCK_ACTIVITY"] = "off"   # and the mock world's activity driver off (WP-12), so a test that turns the mocks on sees a world that moves only when it writes


# The Python 3.9 job (.github/workflows/checks.yml) tests what the scheduler starts with the system interpreter. The
# test_interface_*.py files drive Node over JavaScript, CSS and HTML, and Python's version changes nothing for them, so
# that job sets WB_SKIP_JS_ONLY_TESTS=1 and they are not collected there; every other job and a plain run collect
# them. A file that loads a Python module of the runtime (standin_tree's load(), a script of scripts/, a sys.path
# entry) is not JS-only and is always collected, so a new interface test that exercises Python stays on 3.9.
PYTHON_MARKERS = ("st.load(", "load_script(", "sys.path.insert", "spec_from_file_location")


def pytest_ignore_collect(collection_path, config):
    if os.environ.get("WB_SKIP_JS_ONLY_TESTS") != "1":
        return None
    path = Path(str(collection_path))
    if path.parent == Path(__file__).resolve().parent and path.name.startswith("test_interface_") and path.suffix == ".py":
        text = path.read_text(encoding="utf-8")
        if not any(marker in text for marker in PYTHON_MARKERS):
            return True
    return None


@pytest.fixture(autouse=True)
def the_time_facts_of_the_natural_writes_do_not_outlive_their_test():
    """`natural_writes._facts` keeps the engine's answers by the content of the language tables; no test inherits another's (LIVE-2)."""
    yield
    module = sys.modules.get("natural_writes")
    if module is not None:
        module.clear_facts()


@pytest.fixture(autouse=True)
def the_route_has_its_key(monkeypatch):
    """The gate asks whether the route has its key before it admits a call (runtime/turn_gate.py). No test holds one and the model is a stand-in, so every test starts with "it has"; a test of the
    key itself replaces `interpreter_route.has_key` again (test_conversation_reasons.py keeps the real one)."""
    runtime = str(Path(__file__).resolve().parents[1])
    if runtime not in sys.path:
        sys.path.insert(0, runtime)
    monkeypatch.setattr(importlib.import_module("interpreter_route"), "has_key", lambda route_id, root=None: True)


@pytest.fixture(autouse=True)
def the_conversation_is_accepted(monkeypatch):
    """The owner of a test's project has accepted the conversation (package 1b): no record is asked for and `accept-config` lists no item of it, so the tests written before it run as they did. The
    rule in the code is not weaker for this: test_conversation_setting.py takes the three back (`monkeypatch.undo` is not needed: it keeps the real ones)."""
    runtime = str(Path(__file__).resolve().parents[1])
    if runtime not in sys.path:
        sys.path.insert(0, runtime)
    conversation = importlib.import_module("conversation")
    monkeypatch.setattr(conversation, "accepted", lambda ctx, row: True)
    real = conversation.choice_off
    monkeypatch.setattr(conversation, "choice_off", lambda ctx, sender: "store" in ctx and real(ctx, sender))      # a hand-made context with no store has made no choice
    monkeypatch.setattr(conversation, "items", lambda cfg, record, secret="", row=None: [])
    monkeypatch.setattr(conversation, "told", lambda ctx, sender, row, received: True)      # 1c: every sender of a test has had the notice; test_conversation_notice.py takes it back


@pytest.fixture(autouse=True)
def a_sender_who_only_talks_is_not_read(monkeypatch):
    """Since package 1c the interpreter reads a sender who holds `talk` without `interpret`. The tests written before it use such a sender to reach the planning agent, which the code still does for a
    project the interpreter cannot read; they run as they did. The worlds of the entry replay (entry_kit.open_world, used by test_conversation_notice.py and test_conversation_setting.py) take the
    real rule back, so the rule in the code is proven there."""
    runtime = str(Path(__file__).resolve().parents[1])
    if runtime not in sys.path:
        sys.path.insert(0, runtime)
    interpret = importlib.import_module("ops_interpret")
    operations = importlib.import_module("operations")
    real = interpret.enabled
    monkeypatch.setattr(interpret, "enabled", lambda ctx, channel, sender: operations.holds("interpret", interpret.CHANNEL, ctx["cfg"]["channels"], sender) and real(ctx, channel, sender))
