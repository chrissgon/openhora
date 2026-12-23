"""scripts/cloud_lab.sh, offline: a copy of the script with its constant paths pointed into a temporary folder, run with fake
`id`, `uname`, `docker`, `dockerd`, `runuser`, `getent` and the other commands it calls first in PATH. Nothing here starts a
daemon, makes a user, installs a file or reaches a network.

The fake `runuser` does what `runuser -l <user> -w <names> -c <command>` does with the environment: it starts from a cleared one
and keeps the named variables alone, then runs the command, so a test sees what the battery user would see.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "cloud_lab.sh"
PLANTED = "planted-value-that-must-not-appear"
CERT = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"
BASE_A, BASE_B = "debian@sha256:" + "a" * 64, "debian@sha256:" + "b" * 64
LAB = ["CLAUDE_CODE_OAUTH_TOKEN", "OPENROUTER_API_KEY", "EXA_API_KEY"]
INTERPRETER = ["CLAUDE_CODE_OAUTH_TOKEN", "WB_RUNTIME_KEY_OPENROUTER_API_KEY"]
KEY_NAMES = set(LAB + INTERPRETER + ["CLAUDE_OAUTH_API_KEY"])

FAKES = {
    "uname": 'echo "${FAKE_UNAME:-Linux}"',
    "id": """case "$*" in
  -u) echo "${FAKE_UID:-0}" ;;
  "-u evalrun") echo "${FAKE_BATTERY_UID:-1001}" ;;
  "-nG evalrun") echo "${FAKE_GROUPS:-evalrun docker}" ;;
  *) [[ -f "$FAKE_STATE/user" ]] ;;
esac""",
    "getent": 'echo "evalrun:x:1001:1001::$FAKE_HOME:/bin/bash"',
    "useradd": 'echo "$@" >> "$FAKE_STATE/useradd"; touch "$FAKE_STATE/user"',
    "uv": ":",
    "install": ":",
    "chown": ":",
    "setsid": 'exec "$@"',
    "git": """if [[ "$1" == clone ]]; then
  [[ ! -e "$FAKE_STATE/clone-fails" ]] || { mkdir -p "${@: -1}"; exit 1; }
  to="${@: -1}"; mkdir -p "$to/scripts" "$to/evals"; echo 'echo hooks >> "$FAKE_STATE/hooks"' > "$to/scripts/install-hooks.sh"
  : > "$to/evals/executor.py"; echo clone >> "$FAKE_STATE/clones"
elif [[ "$*" == *set-url* && -e "$FAKE_STATE/set-url-fails" ]]; then exit 1
elif [[ "$*" == *get-url* ]]; then echo https://git.example/repo; fi""",
    "docker": """printf '%s\\n' "$*" >> "$FAKE_STATE/docker"
[[ "$1" != info ]] || [[ -f "$FAKE_STATE/up" ]] || exit 1
if [[ "$1" == build ]]; then cat >/dev/null 2>&1 || true; [[ ! -e "$FAKE_STATE/build-fails" ]] || exit 1; fi""",
}

RUNUSER = f"""#!{sys.executable}
import json, os, sys
argv = sys.argv[1:]
with open(os.path.join(os.environ["FAKE_STATE"], "runuser"), "a", encoding="utf-8") as f:
    f.write(json.dumps(argv) + "\\n")
names = argv[argv.index("-w") + 1].split(",")
env = {{n: os.environ[n] for n in names if n in os.environ}}
env.update(HOME=os.environ["FAKE_HOME"], PATH=os.environ["PATH"], FAKE_STATE=os.environ["FAKE_STATE"])
os.execvpe("bash", ["bash", "-c", argv[argv.index("-c") + 1]], env)  # security-scan: allow shell-string -- the fake runs the command the script under test built
"""


class Box:
    def __init__(self, tmp):
        self.repo, self.home, self.state, self.bin = tmp / "repo", tmp / "home", tmp / "state", tmp / "bin"
        for folder in (self.repo / "scripts", self.repo / "providers" / "one", self.repo / "providers" / "two", self.state, self.bin):
            folder.mkdir(parents=True)
        self.ca, self.pidfile, self.proc = tmp / "ca.crt", tmp / "docker.pid", tmp / "proc"
        self.containerd_pidfile = tmp / "containerd.pid"
        self.ca.write_text(CERT)
        text = SCRIPT.read_text(encoding="utf-8")
        for name, value in (("CA", self.ca), ("DOCKER_PID", self.pidfile), ("CONTAINERD_PID", self.containerd_pidfile),
                            ("DOCKERD_LOG", tmp / "dockerd.log"), ("PROC", self.proc)):
            lines = [line for line in text.splitlines() if line.startswith(name + "=")]
            assert len(lines) == 1, name
            text = text.replace(lines[0], f"{name}={value}")
        self.script = self.repo / "scripts" / "cloud_lab.sh"
        self.script.write_text(text, encoding="utf-8")
        (self.repo / "scripts" / "image_lock.py").write_text("")
        for folder, base in (("one", BASE_A), ("two", BASE_B)):
            (self.repo / "providers" / folder / "Dockerfile").write_text(f"FROM {base}\n")
        for name, body in FAKES.items():
            self._tool(name, "#!/usr/bin/env bash\n" + body + "\n")
        self._tool("runuser", RUNUSER)
        # The daemon starts from a cleared environment, so its fake holds its paths itself. It records which pid files it finds
        # and the names it was given.
        self._tool("dockerd", f"""#!/usr/bin/env bash
for f in "{self.pidfile}" "{self.containerd_pidfile}"; do [[ -e "$f" ]] && printf 'present ' || printf 'absent '; done >> "{self.state}/dockerd"
echo >> "{self.state}/dockerd"
env | cut -d= -f1 > "{self.state}/dockerd-env"
touch "{self.state}/up"
""")
        self.env = {"PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp), "FAKE_STATE": str(self.state), "FAKE_HOME": str(self.home)}

    def _tool(self, name, text):
        path = self.bin / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    def run(self, *argv, **env):
        return subprocess.run(["bash", str(self.script), *argv], env={**self.env, **env}, capture_output=True, text=True,
                              timeout=60)

    def log(self, name):
        path = self.state / name
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def calls(self):
        return [json.loads(line) for line in self.log("runuser")]

    def passed(self):
        argv = self.calls()[-1]
        return argv[argv.index("-w") + 1].split(",")


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


@pytest.fixture
def ready(box):
    """A container where setup has run, as `run` needs it: the battery user's clone exists."""
    (box.home / "openhora").mkdir(parents=True)
    return box


def keys():
    return {"CLAUDE_OAUTH_API_KEY": PLANTED + "-account", "OPENROUTER_API_KEY": PLANTED + "-router",
            "EXA_API_KEY": PLANTED + "-search"}


def test_help_prints_the_header_and_nothing_else(box):
    done = box.run("--help")
    assert done.returncode == 0
    assert "Usage: bash scripts/cloud_lab.sh setup" in done.stdout
    assert done.stdout.rstrip().endswith("never push or publish it.")
    assert "set -euo" not in done.stdout


def test_no_argument_is_a_usage_error(box):
    done = box.run()
    assert done.returncode == 2 and "Usage:" in done.stderr


@pytest.mark.parametrize("env", [{"FAKE_UID": "1001"}, {"FAKE_UNAME": "Darwin"}])
def test_only_root_on_linux_runs_it(box, env):
    done = box.run("setup", **env)
    assert done.returncode == 2 and "as root in a Linux" in done.stderr
    assert box.log("docker") == []


@pytest.mark.parametrize("content", [None, CERT + CERT, "not a certificate\n"])
def test_the_ca_file_holds_exactly_one_certificate(box, content):
    box.ca.unlink()
    if content is not None:
        box.ca.write_text(content)
    for argv in (["setup"], ["run", "--", "true"]):
        done = box.run(*argv)
        assert done.returncode == 2 and "exactly one certificate" in done.stderr
    assert box.calls() == []


@pytest.mark.parametrize("argv, message", [
    (["build"], "unknown mode"),
    (["setup", "extra"], "takes no argument"),
    (["run", "--key", "lab", "--", "true"], "unknown option"),
    (["run", "true"], "unknown option"),
    (["run", "--keys", "all", "--", "true"], "lab or interpreter"),
    (["run", "--keys"], "lab or interpreter"),
    (["run", "--"], "no command"),
])
def test_usage_errors_exit_2_and_run_nothing(ready, argv, message):
    done = ready.run(*argv)
    assert done.returncode == 2 and message in done.stderr
    assert ready.calls() == []


def test_run_before_setup_says_so(box):
    done = box.run("run", "--", "true")
    assert done.returncode == 2 and "run setup first" in done.stderr


def test_run_without_keys_passes_no_key(ready):
    done = ready.run("run", "--", "env", **keys())
    assert done.returncode == 0, done.stderr
    assert not KEY_NAMES & set(ready.passed())
    assert PLANTED not in done.stdout + done.stderr
    assert "WB_EVAL_EXTRA_CA=" + str(ready.ca) in done.stdout.splitlines()


@pytest.mark.parametrize("group, names", [("lab", LAB), ("interpreter", INTERPRETER)])
def test_a_key_set_goes_by_name_and_its_value_is_never_written(ready, group, names):
    done = ready.run("run", "--keys", group, "--", "true", **keys())
    assert done.returncode == 0, done.stderr
    assert [n for n in ready.passed() if n in KEY_NAMES] == names
    assert PLANTED not in done.stdout + done.stderr
    assert PLANTED not in "\n".join(ready.log("runuser"))


def test_the_battery_user_gets_the_values_under_the_names_the_lab_reads(ready):
    check = ('test "$CLAUDE_CODE_OAUTH_TOKEN" = "$1-account" && test "$WB_RUNTIME_KEY_OPENROUTER_API_KEY" = "$1-router" '
             '&& test -z "${OPENROUTER_API_KEY:-}${CLAUDE_OAUTH_API_KEY:-}"')
    done = ready.run("run", "--keys", "interpreter", "--", "bash", "-c", check, "check", PLANTED, **keys())  # security-scan: allow shell-string -- a fixed check string of this test
    assert done.returncode == 0, done.stderr


def test_an_argument_with_spaces_and_quotes_arrives_as_one(ready):
    done = ready.run("run", "--", "printf", "[%s]\\n", "a b", "c'd", "$HOME", "")
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == ["[a b]", "[c'd]", "[$HOME]", "[]"]


def test_setup_passes_no_key_and_prepares_the_user_once(box):
    for _ in range(2):
        done = box.run("setup", **keys())
        assert done.returncode == 0, done.stderr
        assert PLANTED not in done.stdout + done.stderr
        assert not KEY_NAMES & set(box.passed())
    assert box.log("useradd") == ["-m -s /bin/bash -u 1001 -G docker evalrun"]
    assert box.log("clones") == ["clone"]
    assert len(box.log("dockerd")) == 1  # the daemon answered the second time


def test_the_battery_users_docker_adds_the_ca_bases_to_a_build_alone(box):
    assert box.run("setup").returncode == 0
    built = [line for line in box.log("docker") if line.startswith("build ")]
    assert [line.split()[3] for line in built] == ["openhora-ca-base:" + "a" * 12, "openhora-ca-base:" + "b" * 12]
    wrapper = box.home / "bin" / "docker"
    (box.state / "docker").unlink()
    for argv in (["build", "-t", "x", "."], ["ps", "-a"]):
        assert subprocess.run(["bash", str(wrapper), *argv], env=box.env, timeout=60).returncode == 0
    contexts = " ".join(f"--build-context {base}=docker-image://openhora-ca-base:{base[-64:][:12]}" for base in (BASE_A, BASE_B))
    assert box.log("docker") == [f"build {contexts} -t x .", "ps -a"]
    assert "ENV" not in "".join((box.home / "ca-base" / "pip.conf").read_text())


def process(box, pid, program):
    """What the script reads of a live process: its program's name under PROC."""
    folder = box.proc / str(pid)
    folder.mkdir(parents=True)
    (folder / "comm").write_text(program + "\n")


@pytest.mark.parametrize("content", ["4001\n", "", "not a number\n"])
def test_pid_files_of_no_process_are_removed_before_dockerd_starts(box, content):
    box.pidfile.write_text(content)
    box.containerd_pidfile.write_text(content)
    done = box.run("setup")
    assert done.returncode == 0, done.stderr
    assert box.log("dockerd") == ["absent absent "]


def test_an_id_a_restart_gave_to_another_program_does_not_keep_a_pid_file(box):
    box.pidfile.write_text("41\n")
    box.containerd_pidfile.write_text("42\n")
    process(box, 41, "containerd")
    process(box, 42, "sleep")
    assert box.run("setup").returncode == 0
    assert box.log("dockerd") == ["absent absent "]


def test_the_pid_file_of_a_live_daemon_of_that_name_is_left(box):
    box.pidfile.write_text("41\n")
    box.containerd_pidfile.write_text("42\n")
    process(box, 41, "dockerd")
    process(box, 42, "containerd")
    assert box.run("setup").returncode == 0
    assert box.log("dockerd") == ["present present "]


def test_a_daemon_that_answers_is_not_started_and_its_pid_files_are_not_read(box):
    (box.state / "up").touch()
    box.pidfile.write_text("999999999\n")
    box.containerd_pidfile.write_text("999999999\n")
    assert box.run("setup").returncode == 0
    assert box.log("dockerd") == [] and box.pidfile.exists() and box.containerd_pidfile.exists()


def test_the_daemon_is_started_with_no_key_in_its_environment(box):
    done = box.run("setup", HTTPS_PROXY="http://127.0.0.1:1", NO_PROXY="localhost", **keys())
    assert done.returncode == 0, done.stderr
    names = set(box.log("dockerd-env"))
    assert {"PATH", "HOME", "HTTPS_PROXY", "NO_PROXY"} <= names
    assert not names & (KEY_NAMES | {"FAKE_STATE"})


@pytest.mark.parametrize("fault", ["clone-fails", "set-url-fails"])
def test_a_setup_stopped_while_it_cloned_clones_and_installs_the_hooks_again(box, fault):
    (box.state / fault).touch()
    assert box.run("setup").returncode != 0
    assert not (box.home / "openhora").exists() and box.log("hooks") == []
    (box.state / fault).unlink()
    done = box.run("setup")
    assert done.returncode == 0, done.stderr
    assert (box.home / "openhora").is_dir() and box.log("hooks") == ["hooks"]


@pytest.mark.parametrize("env, message", [({"FAKE_BATTERY_UID": "1002"}, "another uid"),
                                          ({"FAKE_GROUPS": "evalrun dockers"}, "not in the docker group")])
def test_an_existing_battery_user_must_be_the_one_setup_makes(box, env, message):
    (box.state / "user").touch()
    done = box.run("setup", **env)
    assert done.returncode == 2 and message in done.stderr
    assert box.log("clones") == []


def test_a_base_that_does_not_build_names_the_docker_hub_credential(box):
    (box.state / "build-fails").touch()
    done = box.run("setup")
    assert done.returncode == 2 and "auth.docker.io" in done.stderr
    assert not (box.home / "bin" / "docker").exists()
