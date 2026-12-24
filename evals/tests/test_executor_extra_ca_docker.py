"""Tests of the opt-in extra CA (WB_EVAL_EXTRA_CA) with a real docker daemon, in a host whose egress gateway re-terminates
every TLS connection a container makes (a cloud container). No model is called and every key is a dummy one.

  WB_EVAL_DOCKER_TESTS=1 WB_EVAL_LIVE_TLS=1 WB_EVAL_EXTRA_CA_FILE=<the gateway's root CA, one certificate> \
      uv run --with pytest pytest evals/tests/test_executor_extra_ca_docker.py

WB_EVAL_DOCKER_TESTS=1 is needed for all of them; the tests that reach a real address (a provider's, or the public
sites of the web run) also need
WB_EVAL_LIVE_TLS=1. They need the published run image present (`python3 scripts/image_lock.py pull`) and the CA file named by
WB_EVAL_EXTRA_CA_FILE (the test sets WB_EVAL_EXTRA_CA to it for itself, so it does not rely on the shell's, which the repository's conftest.py keeps
in a `*_docker.py` file).
They build the proxy images on first use and remove everything labelled wb.eval.extra_ca at the end.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("WB_EVAL_DOCKER_TESTS") != "1", reason="set WB_EVAL_DOCKER_TESTS=1 (needs docker)")
LIVE = pytest.mark.skipif(os.environ.get("WB_EVAL_LIVE_TLS") != "1", reason="set WB_EVAL_LIVE_TLS=1 (reaches real addresses)")

_spec = importlib.util.spec_from_file_location("docker_support", Path(__file__).resolve().parent / "docker_support.py")
ds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ds)
ex = ds.load_executor("executor_extra_ca_docker")
LABEL = f"label={ex.LABEL_CA}"
STRONG_MODEL, FLOOR_MODEL = "claude-sonnet-5-5", "openrouter/deepseek/deepseek-v4.1-flash"
CALLS = {  # model -> (the secret's name, the path of a call after the base URL variable, the body)
    STRONG_MODEL: ("CLAUDE_CODE_OAUTH_TOKEN", "/v1/messages",
                   '{"model":"claude-sonnet-5-5","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}'),
    FLOOR_MODEL: ("OPENROUTER_API_KEY", "/chat/completions",
                  '{"model":"deepseek/deepseek-v4.1-flash","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}'),
}


@pytest.fixture
def ca_file():
    path = os.environ.get("WB_EVAL_EXTRA_CA_FILE")
    if not path or not os.path.isfile(path):
        pytest.skip("set WB_EVAL_EXTRA_CA_FILE to the egress gateway's root CA (one certificate)")
    return path


@pytest.fixture
def on(ca_file, monkeypatch):
    """The setting on for this test, ensure() run, and everything labelled removed afterwards."""
    monkeypatch.setenv(ex.EXTRA_CA_ENV, ca_file)
    if ex.published_image() is None:
        pytest.skip("the lock names no published image for this definition and platform")
    yield ex.ensure()
    ex.clean()


def labelled():
    return {kind: ds.docker(*args, "--filter", LABEL, "-q").stdout.split()
            for kind, args in (("containers", ("ps", "-a")), ("networks", ("network", "ls")), ("images", ("image", "ls")))}


def call_status(root, model, run_id, key="dummy-key-for-the-test"):
    """The HTTP status a run gets from its key proxy for one call to the model's provider."""
    secret, path, body = CALLS[model]
    script = (f"curl -s -m 60 -o /dev/null -w '%{{http_code}}' -X POST -H 'content-type: application/json' "
              f"-H 'anthropic-version: 2023-06-01' -d '{body}' \"${ex.route(name=ex.model_entry(model)['route'])['base_url_env']}{path}\"")
    r = ds.inside(ex, root, script, run_id, model, secret, key)
    return r.stdout.strip()


def test_ensure_builds_and_starts_everything_with_the_labels(on):
    n = ex.names()
    assert on["upstream_tls"] == "extra-ca" and len(on["upstream_ca_sha256"]) == 64 and on["image_source"] == "published"
    assert n["proxy"].endswith("-xca" + on["upstream_ca_sha256"][:12])
    running = ds.docker("ps", "--filter", LABEL, "--format", "{{.Names}}").stdout.split()
    assert running == [n["proxy"]]
    for image in (n["proxy_image"], n["keys_image"]):
        assert ds.docker("image", "inspect", image).returncode == 0
        labels = ds.docker("image", "inspect", "--format", "{{json .Config.Labels}}", image).stdout
        assert ex.LABEL_CA in labels and on["upstream_ca_sha256"] in labels
    for network in [n["network"]] + [ex.route_network(name, n) for name in ex.route_names()]:
        assert on["upstream_ca_sha256"] in ds.docker("network", "inspect", "--format", "{{json .Labels}}", network).stdout
    assert ex.ensure()["upstream_ca_sha256"] == on["upstream_ca_sha256"]  # idempotent: probes again, builds nothing


@LIVE
@pytest.mark.parametrize("model", [STRONG_MODEL, FLOOR_MODEL])
def test_a_dummy_key_gets_401_from_the_real_provider_through_the_egress_proxy(on, tmp_path, model):
    root = ds.run_folder(tmp_path)
    meter = tmp_path / "meter"
    meter.mkdir()
    secret = CALLS[model][0]
    run_id = ex.new_run_id()
    ex.hold(run_id, model, {secret: "dummy-key-for-the-test", "PATH": os.environ.get("PATH", "")}, meter_dir=str(meter))
    try:
        assert call_status(root, model, run_id) == "401"
    finally:
        ex.release(run_id)


@LIVE
@pytest.mark.parametrize("model", [STRONG_MODEL, FLOOR_MODEL])
def test_the_same_call_without_the_ca_gets_502(on, tmp_path, model):
    """The key proxy given a CA that is not the gateway's (an explicit cafile wins over the setting) cannot verify the
    provider through the tunnel: 502, the failure the setting exists to remove."""
    if not shutil.which("openssl"):
        pytest.skip("openssl is needed to make a CA that is not the gateway's")
    other = tmp_path / "other-ca.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=not-the-gateway",
                    "-keyout", str(tmp_path / "other-key.pem"), "-out", str(other)], check=True, capture_output=True)
    os.chmod(other, 0o644)
    root = ds.run_folder(tmp_path)
    meter = tmp_path / "meter"
    meter.mkdir()
    secret = CALLS[model][0]
    run_id = ex.new_run_id()
    ex.hold(run_id, model, {secret: "dummy-key-for-the-test", "PATH": os.environ.get("PATH", "")}, meter_dir=str(meter), cafile=str(other))
    try:
        assert call_status(root, model, run_id) == "502"
    finally:
        ex.release(run_id)


@LIVE
def test_the_egress_proxy_still_refuses_a_host_that_is_not_a_provider(on, tmp_path):
    root = ds.run_folder(tmp_path)
    # security-scan: allow shell-string -- the script is a literal of this test file, run inside the container
    argv, name = ex.command(["bash", "-c", "curl -s -m 30 -o /dev/null -w '%{http_connect}' https://example.com; true"], str(root),
                            cwd=str(root / "case"), network="proxy")
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    finally:
        ex.remove(name)
    assert r.stdout.strip() == "403", r.stdout  # the CONNECT is refused by the proxy's filter: the allow list is unchanged


# Four clients of a web run on one public page each: what they read, and what shows that they read it.
WEB_CLIENTS = r'''
echo "curl $(curl -s -m 30 https://example.com | grep -o '<title>[^<]*</title>')"
echo "node $(timeout 30 node -e 'fetch("https://example.com").then(r=>r.text()).then(t=>console.log(t.match(/<title>[^<]*<\/title>/)[0]))')"
echo "git $(timeout 60 git ls-remote https://github.com/git/git.git HEAD)"
echo "chromium $(timeout 60 chromium --headless --no-sandbox --disable-gpu --dump-dom https://example.com 2>/dev/null | grep -o '<title>[^<]*</title>')"
'''
TITLE = "<title>Example Domain</title>"


def web_run(argv):
    """What each client of WEB_CLIENTS printed, by client. Exit codes are not read: Chromium's is 0 when the page fails."""
    r = subprocess.run(argv, capture_output=True, text=True, timeout=240)
    return dict(line.partition(" ")[::2] for line in r.stdout.splitlines())


@LIVE
def test_a_web_run_reaches_an_https_site_with_curl_node_git_and_chromium(on, tmp_path):
    root = ds.run_folder(tmp_path)
    # security-scan: allow shell-string -- the script is a literal of this test file, run inside the container
    argv, name = ex.command(["bash", "-c", WEB_CLIENTS], str(root), cwd=str(root / "case"), network="open")
    try:
        got = web_run(argv)
        assert got["curl"] == got["node"] == got["chromium"] == TITLE, got
        assert got["git"].endswith("HEAD"), got
        # the control: the same run without the policy's mount, where Chromium must refuse the gateway and the others not change
        at = next(i for i, a in enumerate(argv) if a.endswith(f":{ex.EXTRA_CA_POLICY_MOUNT}:ro"))
        without = web_run(argv[:at - 1] + argv[at + 1:])
        assert without["chromium"] == "" and without["curl"] == TITLE, without
    finally:
        ex.remove(name)


def test_clean_leaves_no_labelled_object(on):
    assert any(labelled().values())
    ex.clean()
    assert labelled() == {"containers": [], "networks": [], "images": []}
