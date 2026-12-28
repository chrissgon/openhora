"""Offline tests of the opt-in extra CA of evals/executor.py (WB_EVAL_EXTRA_CA, the module docstring's "An extra CA"):
the file checks, the copy, the names and labels, the builds, the probe, hold(), command(), clean(), and the proof that with
the setting unset every docker call is the one the executor made before. A fake docker answers; no docker is called.

Run: uv run --with pytest pytest evals/tests/test_executor_extra_ca.py
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "executor.py"
GOLDEN = Path(__file__).resolve().parent / "goldens" / "executor_argv_extra_ca_off.json"
GATE_ENTRY = {"aliases": [], "adapter": "h", "price_source": "https://example.test/price", "run_token_budget": 4321}
MODELS = {"strong": {**GATE_ENTRY, "pass_env": ["CLAUDE_CODE_OAUTH_TOKEN"], "route": "anthropic", "provider_pin": None, "upstream_models": ["strong-1"]},
          "floor": {**GATE_ENTRY, "pass_env": ["OPENROUTER_API_KEY"], "route": "openrouter", "provider_pin": "deepinfra",
                    "upstream_models": ["vendor/floor-1"]}}
HOSTS = ["api.anthropic.com", "openrouter.ai"]
RUN = "0123456789abcdef"
BASE_FROM = "alpine:3.22@sha256:5291449c3df73caf6ed85e649dec1b9e818b39a5d8c871e97afc13e9cd5e8fa8"


def load(name="executor_extra_ca"):
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode, before = True, sys.dont_write_bytecode
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def certificate(seed="a"):
    body = base64.b64encode(hashlib.sha256(seed.encode()).digest() * 4).decode()
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(body[i:i + 64] for i in range(0, len(body), 64)) + "\n-----END CERTIFICATE-----\n"


def block(label, body="QUJD"):
    """A PEM block of the given type, built here so that this file holds no literal private key marker."""
    return "-----BEGIN " + label + "-----\n" + body + "\n-----END " + label + "-----\n"


class Daemon:
    """docker as the executor sees it: images and networks that exist, the repo digests an image lists, containers that
    run (with their labels), and the answer of the probe. Every call is recorded, without the environment."""

    def __init__(self, present=(), digests=None, probe=None, running=(), architecture="aarch64"):
        self.present, self.digests, self.calls = set(present), digests or {}, []
        self.probe = probe if probe is not None else {h: {"system": "verify", "ca": "ok"} for h in HOSTS}
        self.running, self.labels, self.dockerfiles = list(running), {}, {}
        self.architecture = architecture

    def __call__(self, *args, env=None, check=True, timeout=1800):
        self.calls.append(list(args))
        out, err, code = "", "", 0
        if args[0] == "info":
            out = ("29.0\n" if "{{.ServerVersion}}" in args else self.architecture + "\n")
        elif args[:2] == ("image", "inspect"):
            image = args[-1]
            if image not in self.present:
                code, err = 1, "No such image"
            elif "{{json .RepoDigests}}" in args:
                out = json.dumps(self.digests.get(image, [])) + "\n"
            elif "{{json .Config.Labels}}" in args:
                out = json.dumps(self.labels.get(image)) + "\n"
            else:
                out = "sha256:" + "f" * 64 + "\n"
        elif args[0] == "build":
            tag = args[args.index("-t") + 1]
            self.present.add(tag)
            folder = args[-1]
            if os.path.isfile(os.path.join(folder, "Dockerfile")):
                self.dockerfiles[tag] = open(os.path.join(folder, "Dockerfile")).read()
            for i, a in enumerate(args):
                if a == "--label":
                    self.labels.setdefault(tag, {})[args[i + 1].split("=", 1)[0]] = args[i + 1].split("=", 1)[1]
        elif args[0] == "run" and "--entrypoint" in args:
            out = json.dumps(self.probe) + "\n"
        elif args[0] == "ps":
            out = "".join(f"{name} {sha}\n" for name, sha in self.running)
        elif args[0] == "logs":
            err = "keyproxy: listening on port 8890\n"
        elif args[0] == "inspect" or args[:2] == ("network", "inspect"):
            code, err = 1, "No such object"
        return subprocess.CompletedProcess(["docker", *args], code, out, err)

    def named(self, *first):
        return [c for c in self.calls if tuple(c[:len(first)]) == first]


def write_lock(module, tmp_path, with_image=True):
    images = {}
    if with_image:
        images[module.definition_hash()] = {"index_digest": "sha256:" + "c" * 64, "platforms": {
            p: {"manifest_digest": d, "config_digest": "sha256:" + "d" * 64}
            for p, d in {"linux/arm64": "sha256:" + "a" * 64, "linux/amd64": "sha256:" + "b" * 64}.items()}}
    path = tmp_path / "image-lock.json"
    path.write_text(json.dumps({"repository": "ghcr.io/example/wb-eval", "images": images}))
    module.LOCK_FILE = str(path)
    return module.published_image()


def setup_module_for(tmp_path, monkeypatch, with_image=True, **daemon):
    """A fresh executor module with a gate file, a lock that publishes the image (or none), a fake docker, an arm64 host and
    the CA setting on a certificate file. Returns (module, daemon, path of the live CA file)."""
    ex = load()
    (tmp_path / "gate.json").write_text(json.dumps({"models": MODELS}))
    ex.GATE_FILE = str(tmp_path / "gate.json")
    ex._NATIVE["platform"] = "linux/arm64"
    monkeypatch.setattr(ex.sys, "platform", "linux")  # a Linux host: macOS refuses the setting, which one test checks
    published = write_lock(ex, tmp_path, with_image)
    present = {published["ref"]} if published else set()
    fake = Daemon(present=present, digests={published["ref"]: [published["ref"]]} if published else {}, **daemon)
    ex.docker = fake
    monkeypatch.setattr(ex.tempfile, "tempdir", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    os.chmod(tmp_path / "tmp", 0o755)
    live = tmp_path / "egress-ca.pem"
    live.write_text(certificate("one"))
    monkeypatch.setenv(ex.EXTRA_CA_ENV, str(live))
    return ex, fake, live


@pytest.fixture
def on(tmp_path, monkeypatch):
    return setup_module_for(tmp_path, monkeypatch)


# --- with the setting unset, everything the executor does is what it did before ------------------------------------------


def scenario(ex, tmp_path):
    """The docker calls and argv the executor makes with no extra CA, for the published image and for a local build, and for a
    held run, a plain run on each network and names(). Values that vary are replaced by placeholders."""
    (tmp_path / "gate.json").write_text(json.dumps({"models": MODELS}))
    ex.GATE_FILE = str(tmp_path / "gate.json")
    ex._NATIVE["platform"] = "linux/arm64"
    out = {}

    def norm(calls):
        text = json.dumps(calls).replace(ex.definition_hash(), "<DEFINITION>").replace(ex.names()["tag"], "<TAG>").replace(str(tmp_path), "<TMP>").replace(ex.ROOT, "<REPO>").replace(f"{os.getuid()}:{os.getgid()}", "<UID>")
        return json.loads(text)
    write_lock(ex, tmp_path, True)      # a lock of its own: the committed one changes with every published image
    out["names"] = norm(ex.names())
    for label, with_image in (("ensure_published", True), ("ensure_local", False)):
        published = write_lock(ex, tmp_path, with_image)
        fake = Daemon(present={published["ref"]} if published else set(), digests={published["ref"]: [published["ref"]]} if published else {})
        ex.docker = fake
        fake.calls.clear()
        out[label] = {"return": ex.ensure(), "calls": norm(fake.calls)}
        out[label]["return"] = norm(out[label]["return"])
    write_lock(ex, tmp_path, False)
    fake = Daemon()
    ex.docker = fake
    meter = tmp_path / "meter"
    meter.mkdir()
    for label, model, env in (("hold_strong", "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "fake-k"}), ("hold_floor", "floor", {"OPENROUTER_API_KEY": "fake-k"})):
        fake.calls.clear()
        out[label] = {"return": norm(ex.hold(RUN, model, env, meter_dir=str(meter))), "calls": norm(fake.calls)}
        ex.release(RUN)
        out[label]["calls"] = norm(fake.calls)
    root = tmp_path / "eval-run"
    (root / "case").mkdir(parents=True)
    for network in ("none", "proxy", "open"):
        argv, name = ex.command(["true"], str(root), network=network, run_id=RUN)
        out["command_" + network] = norm(argv)
    argv, _ = ex.command(["true"], str(root), network="proxy", run_id=RUN, env={"CLAUDE_CODE_OAUTH_TOKEN": "k"},
                         pass_names=["CLAUDE_CODE_OAUTH_TOKEN"], model="strong")
    out["command_held"] = norm(argv)
    fake.calls.clear()
    ex.clean()
    out["clean"] = norm(fake.calls)
    return out


def test_with_the_setting_unset_every_docker_call_is_the_one_made_before(tmp_path, monkeypatch):
    """The golden was recorded from the executor as it was before the extra CA. The only new calls are the two label
    inspections of ensure() and, in clean(), the look for what carries the label; everything else, byte for byte (names,
    ensure, hold, release, command)."""
    ex = load()
    monkeypatch.setattr(ex.sys, "platform", "linux")  # the golden was recorded on a Linux host
    got = scenario(ex, tmp_path)
    golden = json.loads(GOLDEN.read_text())
    label_look = ["image", "inspect", "--format", "{{json .Config.Labels}}"]
    for key in ("ensure_published", "ensure_local"):
        looks = [c for c in got[key]["calls"] if c[:4] == label_look]
        assert [c[-1] for c in looks] == ["wb-eval-proxy:<TAG>", "wb-eval-keys:<TAG>"], key  # the two, by name
        got[key]["calls"] = [c for c in got[key]["calls"] if c[:4] != label_look]
    standard = len(golden["clean"])  # clean() also looks for what carries the label (it removes nothing more when nothing does)
    assert got["clean"][:standard] == golden["clean"]
    assert all("label=wb.eval.extra_ca" in " ".join(c) for c in got["clean"][standard:] if c[0] in ("ps", "network", "image") and c[:2] != ["network", "rm"])
    got["clean"] = golden["clean"]
    assert got == golden


def test_a_changed_key_proxy_is_built_again_beside_the_published_run_image(tmp_path):
    """A machine that ran the definition before has its proxies' images and the run image. The key proxy's file changed and the lock names
    the same run image (image_lock.py --same-image-as): the two proxies are built from this checkout, and the run image is neither
    built nor pulled."""
    ex = load()
    ex._NATIVE["platform"] = "linux/arm64"  # the fake daemon is arm64, whatever docker this machine has
    published = write_lock(ex, tmp_path)
    now = ex.names()
    before = {"wb-eval-keys:28d1b2ea586f", "wb-eval-proxy:28d1b2ea586f"}
    assert not before & {now["keys_image"], now["proxy_image"]}
    ex.docker = daemon = Daemon(present={published["ref"], *before}, digests={published["ref"]: [published["ref"]]})
    assert ex.ensure()["image_digest"] == published["manifest_digest"]
    built = [(c[c.index("-t") + 1], os.path.basename(c[-1])) for c in daemon.calls if c[0] == "build"]
    assert sorted(built) == [(now["keys_image"], "keyproxy"), (now["proxy_image"], "proxy")] and not [c for c in daemon.calls if c[0] == "pull"]


# --- the file ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("why, content", [
    ("a directory", None),
    ("a private key", block("PRIVATE KEY")),
    ("a certificate and a private key", certificate() + block("PRIVATE KEY")),
    ("no certificate block", "just some text\n"),
    ("two certificates", certificate("a") + certificate("b")),
    ("over 64 KiB", certificate() + "# " + "x" * 70000 + "\n"),
    ("a body that is not base64", "-----BEGIN CERTIFICATE-----\n!!!!\n-----END CERTIFICATE-----\n"),
    ("another block type", block("X509 CRL")),
])
def test_a_file_that_is_not_one_certificate_is_refused_and_the_message_names_the_variable(on, tmp_path, why, content):
    ex, fake, live = on
    if content is None:
        live.unlink()
        live.mkdir()
    else:
        live.write_text(content)
    with pytest.raises(ex.ExecutorError) as e:
        ex.ensure()
    assert ex.EXTRA_CA_ENV in str(e.value), why
    assert not [c for c in fake.calls if c[0] in ("build", "network", "run")]  # before anything is built


def test_a_missing_file_is_refused_and_an_empty_setting_is_no_setting(on, monkeypatch):
    ex, fake, live = on
    live.unlink()
    with pytest.raises(ex.ExecutorError, match=ex.EXTRA_CA_ENV):
        ex.ensure()
    monkeypatch.setenv(ex.EXTRA_CA_ENV, "")
    assert ex.extra_ca_requested() is False
    monkeypatch.delenv(ex.EXTRA_CA_ENV)
    assert ex.extra_ca_requested() is False
    monkeypatch.setenv(ex.EXTRA_CA_ENV, "/x")
    assert ex.extra_ca_requested() is True


def test_macos_refuses_it_before_anything_is_built(on, monkeypatch):
    ex, fake, _ = on
    monkeypatch.setattr(ex.sys, "platform", "darwin")
    with pytest.raises(ex.ExecutorError, match="macOS"):
        ex.ensure()
    assert fake.calls == []


# --- the copy ---------------------------------------------------------------------------------------------------------------


def test_one_copy_named_by_its_hash_is_what_names_and_hold_use_and_the_live_file_is_not_read_again(on, tmp_path):
    ex, fake, live = on
    sha = hashlib.sha256(live.read_bytes()).hexdigest()
    environment = ex.ensure()
    copy = Path(ex.extra_ca_state()["path"])
    assert copy.name == f"extra-ca-{sha}.pem" and copy.read_bytes() == live.read_bytes() and (copy.stat().st_mode & 0o777) == 0o644
    assert copy.parent.parent == tmp_path / "tmp" and environment["upstream_ca_sha256"] == sha
    before = ex.names()
    live.write_text(certificate("rewritten"))
    assert ex.names() == before  # the live file is not read again
    meter = tmp_path / "meter"
    meter.mkdir()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
    mounts = [c[c.index("-v") + 1] for c in fake.named("run") if "-v" in c and f"wb-eval-keys-{RUN}" in c]
    assert mounts[0].startswith(os.path.realpath(copy) + ":")
    with pytest.raises(ex.ExecutorError, match="the CA changed"):  # a second ensure() sees the rewritten file
        ex.ensure()


def test_a_live_file_whose_hash_differs_from_a_running_xca_proxy_is_refused_with_the_clean_then_resume_message(on):
    ex, fake, live = on
    tag = ex.names(standard=True)["tag"]
    fake.running = [(f"wb-eval-proxy-{tag}-xca" + "0" * 12, "0" * 64)]
    with pytest.raises(ex.ExecutorError) as e:
        ex.ensure()
    assert "run `python3 evals/executor.py clean`, then `--resume` the open event (or start the next one)" in str(e.value)
    assert not [c for c in fake.calls if c[0] in ("build", "network")]
    sha = hashlib.sha256(live.read_bytes()).hexdigest()
    fake.running = [(f"wb-eval-proxy-{tag}-xca" + sha[:12], sha)]
    ex.ensure()  # the same CA: fine


def _count_ensure(ex, monkeypatch):
    """The calls of ensure() from here on, which still run it."""
    calls, real = [], ex.ensure

    def counted(env=None):
        calls.append(env)
        return real(env)

    monkeypatch.setattr(ex, "ensure", counted)
    return calls


@pytest.mark.parametrize("first", ["names", "hold", "command"])
def test_the_first_use_of_the_ca_in_a_process_with_no_ensure_runs_it_once_with_its_checks(on, tmp_path, monkeypatch, first):
    ex, fake, live = on
    calls = _count_ensure(ex, monkeypatch)
    meter = tmp_path / "meter"
    meter.mkdir()
    use = {"names": lambda: ex.names(), "command": lambda: ex.command(["true"], str(tmp_path), network="none"),
           "hold": lambda: ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))}[first]
    use()
    assert len(calls) == 1  # once: the names() inside ensure() does not call it again
    assert len([c for c in fake.named("run") if "--entrypoint" in c]) == 1  # the probe ran
    use_again = ex.names()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
    assert len(calls) == 1 and use_again["tag"].endswith(hashlib.sha256(live.read_bytes()).hexdigest()[:12])
    assert ex.names(standard=True)["image"]  # the standard names are always there


def test_a_refused_ensure_at_the_first_use_refuses_with_its_own_message_again_and_again_and_starts_nothing(tmp_path, monkeypatch):
    ex, fake, live = setup_module_for(tmp_path, monkeypatch, probe={h: {"system": "verify", "ca": "bad"} for h in HOSTS})
    calls = _count_ensure(ex, monkeypatch)
    meter = tmp_path / "meter"
    meter.mkdir()
    for attempt in (1, 2):  # the CA was taken before the probe refused it: that never counts as ensured
        with pytest.raises(ex.ExecutorError, match="does not verify the provider"):
            ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
        assert len(calls) == attempt
    assert not fake.named("network", "create") and not [c for c in fake.named("run") if "-d" in c]


def test_with_the_setting_unset_no_use_calls_ensure(tmp_path, monkeypatch):
    ex, fake, live = setup_module_for(tmp_path, monkeypatch)
    monkeypatch.delenv(ex.EXTRA_CA_ENV)
    calls = _count_ensure(ex, monkeypatch)
    meter = tmp_path / "meter"
    meter.mkdir()
    ex.names()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
    ex.command(["true"], str(tmp_path), network="none")
    assert calls == []


# --- the names and the labels -----------------------------------------------------------------------------------------------


def test_every_name_but_the_run_image_carries_the_xca_suffix_and_the_proxy_and_networks_the_label(on):
    ex, fake, live = on
    standard = ex.names(standard=True)
    ex.ensure()
    sha = ex.extra_ca_state()["sha256"]
    n = ex.names()
    suffix = f"-xca{sha[:12]}"
    assert n["image"] == standard["image"]  # the published run image keeps its name
    for key in ("proxy_image", "network", "proxy", "keys_image", "tag"):
        assert n[key] == standard[key] + suffix
    assert ex.route_network("openrouter", n) == ex.route_network("openrouter", standard) + suffix
    label = f"wb.eval.extra_ca={sha}"
    for call in fake.named("network", "create"):
        assert label in call and call[-1].endswith(suffix)
    started = [c for c in fake.named("run") if "-d" in c and n["proxy"] in c]
    assert len(started) == 1 and label in started[0]
    assert len(fake.named("network", "create")) == 1 + len(ex.route_names())


def test_ensure_returns_the_two_keys_only_with_the_setting(on, monkeypatch, tmp_path):
    ex, fake, live = on
    environment = ex.ensure()
    assert environment["upstream_tls"] == "extra-ca" and environment["upstream_ca_sha256"] == ex.extra_ca_state()["sha256"]
    assert len(environment["upstream_ca_sha256"]) == 64
    monkeypatch.delenv(ex.EXTRA_CA_ENV)
    plain = ex.ensure()
    assert "upstream_tls" not in plain and "upstream_ca_sha256" not in plain


# --- the builds -------------------------------------------------------------------------------------------------------------


def test_the_base_has_the_ca_appended_its_label_and_its_tag_and_each_proxy_builds_on_it_from_its_unchanged_folder(on):
    ex, fake, live = on
    definition = ex.definition_hash()
    ex.ensure()
    sha = ex.extra_ca_state()["sha256"]
    base = f"wb-eval-xca-base:{BASE_FROM.rsplit('@sha256:', 1)[1][:12]}-{sha[:12]}"
    text = fake.dockerfiles[base]
    assert text.startswith(f"FROM {BASE_FROM}\n") and ">> /etc/ssl/certs/ca-certificates.crt" in text and f"LABEL wb.eval.extra_ca={sha}" in text
    builds = {c[c.index("-t") + 1]: c for c in fake.named("build")}
    n = ex.names()
    assert set(builds) == {base, n["proxy_image"], n["keys_image"]}
    for image, folder in ((n["proxy_image"], ex.DEFINITION + "/proxy"), (n["keys_image"], ex.KEYPROXY)):
        call = builds[image]
        assert call[call.index("--build-context") + 1] == f"{BASE_FROM}=docker-image://{base}"
        assert call[-1] == folder and f"wb.eval.extra_ca={sha}" in call
    assert ex.definition_hash() == definition  # nothing under evals/container/ moved
    assert fake.named("build")[0][-1] != ex.DEFINITION  # the run image is never built


def test_a_second_ensure_builds_nothing_again(on):
    ex, fake, live = on
    ex.ensure()
    fake.calls.clear()
    ex.ensure()
    assert not fake.named("build")


def test_it_is_refused_when_the_lock_names_no_published_image_and_the_run_image_is_not_built(tmp_path, monkeypatch):
    ex, fake, live = setup_module_for(tmp_path, monkeypatch, with_image=False)
    with pytest.raises(ex.ExecutorError, match="published"):
        ex.ensure()
    assert not fake.named("build")


# --- the probe --------------------------------------------------------------------------------------------------------------


def probes(fake):
    return [c for c in fake.calls if c[0] == "run" and "--entrypoint" in c]


def test_the_probe_runs_in_the_key_proxy_image_with_only_the_ca_copy_mounted_and_no_variable(on):
    ex, fake, live = on
    ex.ensure()
    (call,) = probes(fake)
    n = ex.names()
    assert call[call.index("--entrypoint") + 1] == "python3" and n["keys_image"] in call
    assert "-e" not in call and "--network" not in call and "-v" in call
    assert call[call.index("-v") + 1] == f"{os.path.realpath(ex.extra_ca_state()['path'])}:/extra-ca.pem:ro"
    assert call[-2 - len(HOSTS) + 1:] == ["/extra-ca.pem", *sorted(HOSTS)]


def test_a_provider_that_verifies_against_the_system_store_refuses(on):
    ex, fake, live = on
    fake.probe = {"api.anthropic.com": {"system": "ok", "ca": "skipped"}, "openrouter.ai": {"system": "verify", "ca": "ok"}}
    with pytest.raises(ex.ExecutorError, match="verifies against the system store here.*do not set WB_EVAL_EXTRA_CA"):
        ex.ensure()
    assert not fake.named("network", "create")


def test_a_verification_error_then_the_ca_verifying_goes_on(on):
    ex, fake, live = on
    assert ex.ensure()["upstream_tls"] == "extra-ca"


def test_a_verification_error_then_the_ca_failing_refuses(on):
    ex, fake, live = on
    fake.probe = {"api.anthropic.com": {"system": "verify", "ca": "ok"}, "openrouter.ai": {"system": "verify", "ca": "verify"}}
    with pytest.raises(ex.ExecutorError, match="the extra CA does not verify the provider"):
        ex.ensure()
    assert not fake.named("network", "create")


@pytest.mark.parametrize("step", ["system", "ca"])
def test_a_dns_error_or_a_timeout_at_either_step_refuses_and_is_never_read_as_a_reterminated_connection(on, step):
    ex, fake, live = on
    bad = "error: gaierror: [Errno -2] Name or service not known"
    fake.probe = {"api.anthropic.com": {"system": "verify", "ca": "ok"},
                  "openrouter.ai": ({"system": bad, "ca": "skipped"} if step == "system" else {"system": "verify", "ca": "error: timeout: timed out"})}
    with pytest.raises(ex.ExecutorError, match="gaierror|timed out"):
        ex.ensure()


def test_a_probe_with_no_answer_refuses(on):
    ex, fake, live = on
    fake.probe = {}
    with pytest.raises(ex.ExecutorError, match="probe"):
        ex.ensure()


def test_the_probe_runs_again_at_every_ensure_call_so_it_guards_each_resume(on):
    ex, fake, live = on
    ex.ensure()
    ex.ensure()
    assert len(probes(fake)) == 2


def test_the_probe_script_itself_tells_a_verification_failure_from_another_error():
    """The script that runs in the image, run here against a closed local port: an error that is not a verification
    failure is reported as such (never as "verify")."""
    ex = load()
    r = subprocess.run([sys.executable, "-I", "-c", ex.PROBE_SCRIPT, "/nonexistent.pem", "localhost.invalid"], capture_output=True, text=True, timeout=60)
    answer = json.loads(r.stdout.strip().splitlines()[-1])
    assert answer["localhost.invalid"]["system"].startswith("error:") and answer["localhost.invalid"]["ca"] == "skipped"


# --- standard mode ----------------------------------------------------------------------------------------------------------


def test_a_labelled_image_under_a_standard_tag_is_refused_in_standard_mode(on, monkeypatch):
    ex, fake, live = on
    monkeypatch.delenv(ex.EXTRA_CA_ENV)
    n = ex.names()
    fake.present |= {n["proxy_image"], n["keys_image"]}
    fake.labels[n["keys_image"]] = {"wb.eval.extra_ca": "ab" * 32}
    with pytest.raises(ex.ExecutorError, match="wb.eval.extra_ca"):
        ex.ensure()
    assert not fake.named("network", "create")
    fake.labels.clear()
    ex.ensure()  # an unlabelled standard image is fine


# --- hold() and command() ---------------------------------------------------------------------------------------------------


def key_proxy_start(fake):
    return next(c for c in fake.named("run") if f"wb-eval-keys-{RUN}" in c)


def test_hold_gives_the_key_proxy_the_ca_copy_keeps_the_egress_and_sets_no_upstream(on, tmp_path):
    ex, fake, live = on
    ex.ensure()
    meter = tmp_path / "meter"
    meter.mkdir()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
    call = key_proxy_start(fake)
    copy = os.path.realpath(ex.extra_ca_state()["path"])
    assert f"{copy}:/etc/keyproxy/upstream-ca.pem:ro" in call and "--cafile=/etc/keyproxy/upstream-ca.pem" in call
    assert f"HTTPS_PROXY=http://{ex.names()['proxy']}:8888" in call
    assert not [a for a in call if a.startswith("--upstream=")]


def test_an_explicit_cafile_or_upstream_or_no_egress_wins_over_the_setting(on, tmp_path):
    ex, fake, live = on
    ex.ensure()
    meter = tmp_path / "meter"
    meter.mkdir()
    other = tmp_path / "stand-in-ca.pem"
    other.write_text(certificate("stand-in"))
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter), cafile=str(other), upstream="https://stand-in:1", egress=False)
    ex.release(RUN)
    call = key_proxy_start(fake)
    assert f"{os.path.realpath(other)}:/etc/keyproxy/upstream-ca.pem:ro" in call and "--upstream=https://stand-in:1" in call
    assert not [a for a in call if a.startswith("HTTPS_PROXY=")]
    fake.calls.clear()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter), egress=False)  # a stand-in reached directly: no CA
    ex.release(RUN)
    assert "--cafile=/etc/keyproxy/upstream-ca.pem" not in key_proxy_start(fake)
    fake.calls.clear()
    ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter), upstream="https://stand-in:1")
    assert "--cafile=/etc/keyproxy/upstream-ca.pem" not in key_proxy_start(fake)


# --- a web run behind the extra CA ------------------------------------------------------------------------------------------


def _web_run(ex, tmp_path, network):
    argv, _ = ex.command(["true"], str(tmp_path), network=network, run_id=RUN)
    return argv


def test_only_a_web_run_mounts_the_copy_and_gets_the_variables(on, tmp_path, monkeypatch):
    ex, fake, live = on
    argv = _web_run(ex, tmp_path, "open")  # the first use: ensure() runs here
    copy = os.path.realpath(ex.extra_ca_state()["path"])
    assert f"{copy}:{ex.EXTRA_CA_RUN_MOUNT}:ro" in argv and str(live) not in " ".join(argv)
    for key in ("NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE", "GIT_SSL_CAINFO", "PIP_CERT"):
        assert f"{key}={ex.EXTRA_CA_RUN_MOUNT}" in argv
    assert "--network" not in argv  # no key is held here: the default network, as without the CA
    policy = ex.extra_ca_state()["path"][:-len(".pem")] + ".policy.json"
    assert f"{os.path.realpath(policy)}:{ex.EXTRA_CA_POLICY_MOUNT}:ro" in argv
    for network in ("none", "proxy"):
        other = " ".join(_web_run(ex, tmp_path, network))
        assert ex.EXTRA_CA_RUN_MOUNT not in other and ex.EXTRA_CA_POLICY_MOUNT not in other


def test_a_web_run_with_a_held_key_is_on_its_own_open_network_and_trusts_the_copy(on, tmp_path):
    ex, fake, live = on
    meter = tmp_path / "meter"
    meter.mkdir()
    env = {"CLAUDE_CODE_OAUTH_TOKEN": "k"}
    ex.hold(RUN, "strong", env, network="open", meter_dir=str(meter))
    assert not [c for c in fake.named("network", "create") if "--internal" in c and ex.run_names(RUN)["network"] in c]
    argv, _ = ex.command(["true"], str(tmp_path), env=env, network="open", model="strong", run_id=RUN,
                         pass_names=["CLAUDE_CODE_OAUTH_TOKEN"])
    assert argv[argv.index("--network") + 1] == ex.run_names(RUN)["network"]
    assert f"SSL_CERT_FILE={ex.EXTRA_CA_RUN_MOUNT}" in argv


def test_with_the_setting_unset_a_web_run_mounts_no_ca(on, tmp_path, monkeypatch):
    ex, fake, live = on
    monkeypatch.delenv(ex.EXTRA_CA_ENV)
    argv = " ".join(_web_run(ex, tmp_path, "open"))
    assert ex.EXTRA_CA_RUN_MOUNT not in argv and "SSL_CERT_FILE" not in argv
    assert ex.EXTRA_CA_POLICY_MOUNT not in argv and "policy" not in argv


def test_the_chromium_policy_names_the_one_certificate_and_a_changed_one_is_written_again(on, tmp_path):
    ex, fake, live = on
    _web_run(ex, tmp_path, "open")
    ca = ex.extra_ca_state()
    path = Path(ex.extra_ca_policy(ca))
    body = "".join(certificate("one").strip().splitlines()[1:-1])
    want = {"CACertificates": [body]}
    assert json.loads(path.read_text()) == want and "\n" not in body
    assert path.stat().st_mode & 0o777 == 0o644
    for spoil in (lambda: path.write_text('{"CACertificates": ["AAAA"]}'), lambda: path.chmod(0o666), path.unlink):
        spoil()
        _web_run(ex, tmp_path, "open")
        assert json.loads(path.read_text()) == want and path.stat().st_mode & 0o777 == 0o644
    path.unlink()
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text(json.dumps(want))
    path.symlink_to(elsewhere)  # a link is replaced by a file of ours, never followed
    _web_run(ex, tmp_path, "open")
    assert not path.is_symlink() and json.loads(path.read_text()) == want
    assert sorted(p.name for p in path.parent.iterdir()) == sorted([path.name, Path(ca["path"]).name])  # no draft is left


def test_a_changed_copy_is_refused_before_a_web_run_mounts_it(on, tmp_path):
    ex, fake, live = on
    ex.ensure()
    Path(ex.extra_ca_state()["path"]).write_bytes(b"another")
    with pytest.raises(ex.ExecutorError, match="changed since ensure"):
        ex.command(["true"], str(tmp_path), network="open")


# --- clean() ----------------------------------------------------------------------------------------------------------------


def test_clean_removes_the_labelled_containers_networks_and_images_of_every_hash_and_the_standard_set(on):
    ex, fake, live = on
    ex.ensure()
    fake.calls.clear()
    ex.clean()
    standard = ex.names(standard=True)
    assert ["rm", "-f", standard["proxy"]] in fake.calls
    assert ["network", "rm", standard["network"]] in fake.calls
    assert ["ps", "--filter", "label=wb.eval.extra_ca", "-q"] in fake.calls and ["ps", "-a", "--filter", "label=wb.eval.extra_ca", "-q"] in fake.calls
    assert ["network", "ls", "--filter", "label=wb.eval.extra_ca", "-q"] in fake.calls
    assert ["image", "ls", "--filter", "label=wb.eval.extra_ca", "-q"] in fake.calls
    order = [c[0] for c in fake.calls]
    assert order.index("ps") < order.index("network", order.index("ps"))  # containers before networks


def test_clean_needs_no_ensure_and_no_file_in_either_mode(on):
    ex, fake, live = on
    live.unlink()
    ex.clean()  # the setting names a missing file and ensure() never ran: clean still works
    assert ["rm", "-f", ex.names(standard=True)["proxy"]] in fake.calls


# --- the folder and the copy are the caller's alone -----------------------------------------------------------------------


def ca_folder(tmp_path):
    return tmp_path / "tmp" / "wb-eval-extra-ca"


def test_a_folder_that_is_a_symlink_is_refused(on, tmp_path):
    ex, fake, live = on
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    ca_folder(tmp_path).symlink_to(elsewhere)
    with pytest.raises(ex.ExecutorError, match="real directory"):
        ex.ensure()
    assert not list(elsewhere.iterdir()) and not fake.named("build")


@pytest.mark.parametrize("mode", [0o775, 0o757, 0o777])
def test_a_folder_the_group_or_others_can_write_in_is_refused(on, tmp_path, mode):
    ex, fake, live = on
    folder = ca_folder(tmp_path)
    folder.mkdir()
    os.chmod(folder, mode)
    with pytest.raises(ex.ExecutorError, match="not writable by the group or others"):
        ex.ensure()
    assert not fake.named("build")


def test_a_folder_owned_by_someone_else_is_refused(on, tmp_path, monkeypatch):
    ex, fake, live = on
    ca_folder(tmp_path).mkdir()
    monkeypatch.setattr(ex.os, "getuid", lambda: os.stat(ca_folder(tmp_path)).st_uid + 1)
    with pytest.raises(ex.ExecutorError, match="owned by you"):
        ex.ensure()


def test_a_planted_copy_with_the_right_name_and_other_content_is_replaced_never_trusted(on, tmp_path):
    ex, fake, live = on
    sha = hashlib.sha256(live.read_bytes()).hexdigest()
    folder = ca_folder(tmp_path)
    folder.mkdir(mode=0o755)
    (folder / f"extra-ca-{sha}.pem").write_text(certificate("planted"))
    ex.ensure()
    assert (folder / f"extra-ca-{sha}.pem").read_bytes() == live.read_bytes()


def test_a_copy_swapped_after_ensure_is_caught_before_hold_and_the_probe_mounts_it(on, tmp_path):
    ex, fake, live = on
    ex.ensure()
    copy = Path(ex.extra_ca_state()["path"])
    copy.write_text(certificate("swapped"))
    meter = tmp_path / "meter"
    meter.mkdir()
    with pytest.raises(ex.ExecutorError, match="changed since ensure"):
        ex.hold(RUN, "strong", {"CLAUDE_CODE_OAUTH_TOKEN": "k"}, meter_dir=str(meter))
    assert not [c for c in fake.named("run") if f"wb-eval-keys-{RUN}" in c]
    with pytest.raises(ex.ExecutorError, match="changed since ensure"):
        ex.ensure()  # the copy is checked before the probe too (the same process's hash is kept)


def test_a_probe_that_times_out_has_its_container_removed_by_name(on):
    ex, fake, live = on
    inner = fake.__call__

    def docker(*args, env=None, check=True, timeout=1800):
        if args[0] == "run" and "--entrypoint" in args:
            fake.calls.append(list(args))
            raise subprocess.TimeoutExpired(["docker", *args], timeout)
        return inner(*args, env=env, check=check, timeout=timeout)
    ex.docker = docker
    with pytest.raises(ex.ExecutorError, match="timed out"):
        ex.ensure()
    name = next(c for c in fake.calls if "--entrypoint" in c)[3]
    assert name.startswith("wb-eval-probe-") and ["rm", "-f", name] in fake.calls
