"""The isolation every test of the repository shares: no test reaches the real OS secret store.

The resolver (providers/secrets/resolver.py) reads the keyring package when it is installed, as it is under
`uv run --with keyring`, and the secret store of the machine then answers (a prompt for the key "openhora" on a Mac).
A test must never be the one that asks. So, for the whole test process and for every process a test starts:

1. `PYTHON_KEYRING_BACKEND` is the library's null backend, set when this file is imported (before any test module imports
   the keyring library) and again at the start of every test, so a test that cleared the environment gets it back.
2. A keyring library already loaded in the process gets the null backend as its chosen one, for the length of each test.
3. A child process started with an `env` that a test or the code under test built (a minimal one such as
   `{"PATH": ..., "HOME": ...}` carries no variable of the parent) gets the variable too, unless that env sets it. This is
   done on `subprocess.Popen`, which `subprocess.run`, `check_output` and the rest go through. The caller's dict is copied,
   never changed. It is a property of the test run only: no production code is changed, and nothing outside a test sets it.

4. `XDG_STATE_HOME` is a folder of its own for the test process, made when this file is imported and removed at exit, so that the
   lock file the Microsoft providers take before they write a record (providers/_msgraph.py `record_lock`) is never made in the
   real state folder of the person who runs the tests.

5. The process time zone follows `os.environ["TZ"]` again after every test (`pytest_runtest_teardown` below). A fixture that sets `TZ` and calls
   `time.tzset()` and then fails in its setup leaves the zone changed after `monkeypatch` has put the variable back, because nothing calls
   `tzset()` again; the next test of that worker then computed local time in a zone that the children it started (which read the variable)
   did not have. This is a hook around the teardown, not an autouse fixture: the autouse fixture below requests `monkeypatch`, so
   `monkeypatch` would be torn down after any fixture of ours, and the hook runs after every fixture of the test is torn down,
   `monkeypatch`'s undo included.

This file sits at the root, next to `pytest.ini`, which makes the root the rootdir and so makes pytest load this file
whichever test folder is named on the command line. `scripts/tests/test_test_isolation.py` fails when any test folder
would run without it. "Tests never touch the real secret store" is the rule stated in `contracts/secrets.md`.
"""
import atexit
import os
import shutil
import subprocess
import tempfile
import time

import pytest

NULL_KEYRING_BACKEND = "keyring.backends.null.Keyring"
VARIABLE = "PYTHON_KEYRING_BACKEND"

os.environ[VARIABLE] = NULL_KEYRING_BACKEND

TEST_STATE_HOME = tempfile.mkdtemp(prefix="openhora-test-state-")
os.environ["XDG_STATE_HOME"] = TEST_STATE_HOME
atexit.register(shutil.rmtree, TEST_STATE_HOME, True)


def _with_null_backend(env):
    """A copy of `env` that names the null backend unless it names a backend itself; None (inherit) stays None."""
    if env is None or VARIABLE in env:
        return env
    copy = dict(env)
    copy[VARIABLE] = NULL_KEYRING_BACKEND
    return copy


def _install_popen_env_guard():
    """Wrap `subprocess.Popen.__init__` once per process (a conftest can be imported again by a worker or a re-run)."""
    original = subprocess.Popen.__init__
    if getattr(original, "_null_keyring_guard", False):
        return

    def init(self, *args, **kwargs):
        if kwargs.get("env") is not None:
            kwargs["env"] = _with_null_backend(kwargs["env"])
        elif len(args) > 10 and args[10] is not None:   # Popen(args, bufsize, executable, stdin, stdout, stderr, preexec_fn, close_fds, shell, cwd, env)
            args = (*args[:10], _with_null_backend(args[10]), *args[11:])
        original(self, *args, **kwargs)

    init._null_keyring_guard = True
    init.__wrapped__ = original
    subprocess.Popen.__init__ = init


_install_popen_env_guard()


@pytest.fixture(autouse=True)
def no_test_reaches_the_real_secret_store(monkeypatch):
    monkeypatch.setenv(VARIABLE, NULL_KEYRING_BACKEND)
    monkeypatch.setenv("XDG_STATE_HOME", TEST_STATE_HOME)
    try:
        import keyring.core
        from keyring.backends import null
    except Exception:   # no keyring library here: nothing to isolate in this process
        return
    monkeypatch.setattr(keyring.core, "_keyring_backend", null.Keyring())


@pytest.fixture(autouse=True)
def no_test_inherits_the_extra_ca(monkeypatch, request):
    """WB_EVAL_EXTRA_CA (evals/executor.py, "An extra CA") is exported per command for a person's run; an offline test
    never inherits it, runtime/tests/ included (they reach the executor). A test of the CA mode sets it with
    `monkeypatch`. A live test (a file named `*_docker.py`) keeps it: on a host behind a TLS-intercepting egress its
    containers reach the provider only with it."""
    if not request.path.name.endswith("_docker.py"):
        monkeypatch.delenv("WB_EVAL_EXTRA_CA", raising=False)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(item, nextitem):
    yield  # every fixture of the test is torn down, monkeypatch's undo included
    if hasattr(time, "tzset"):
        time.tzset()  # the process zone follows os.environ["TZ"] again, whatever a failed fixture left


def pytest_report_header(config):
    """A line the guard test (scripts/tests/test_test_isolation.py) looks for to know this file was loaded."""
    return f"secret store: {VARIABLE}={NULL_KEYRING_BACKEND} (conftest.py at the repository root)"
