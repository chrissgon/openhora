"""The image's definition: manifest and .dockerignore equal, the hash covers the pin, the refusal of a null pin before any docker call, and the
build's own download script against a loopback server. Offline."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

import fetcher_kit as K
import _fetcher_image
import ytdlp

SCRIPT = K.FETCHER / "_fetch_tool.py"


def test_the_manifest_and_the_dockerignore_list_the_same_files():
    manifest = _fetcher_image.manifest(str(K.FETCHER))
    ignore = (K.FETCHER / ".dockerignore").read_text().split("\n")
    allowed = [line[1:] for line in ignore if line.startswith("!")]
    assert ignore[0] == "*" and sorted(allowed) == sorted(manifest["files"]) and manifest["folders"] == []
    for name in manifest["files"]:
        assert (K.FETCHER / name).is_file(), name


def test_the_definition_covers_the_manifests_files_and_the_effective_pin(tmp_path):
    folder = tmp_path / "f"
    shutil.copytree(K.FETCHER, folder, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    base = _fetcher_image.definition_hash(str(folder))
    assert _fetcher_image.image_tag(str(folder)) == "openhora-fetcher:" + base[:12]
    original = (folder / "tool-pin.json").read_text()
    pin = json.loads(original)
    (folder / "tool-pin.json").write_text(json.dumps(dict(pin, version="2099.02.02")))
    assert _fetcher_image.definition_hash(str(folder)) != base
    (folder / "tool-pin.json").write_text(original)
    assert _fetcher_image.definition_hash(str(folder)) == base
    (folder / "_fetcher_inner.py").write_text((folder / "_fetcher_inner.py").read_text() + "\n# edit\n")
    assert _fetcher_image.definition_hash(str(folder)) != base
    host_only = folder / "ytdlp.py"
    before = _fetcher_image.definition_hash(str(folder))
    host_only.write_text(host_only.read_text() + "\n# edit\n")
    assert _fetcher_image.definition_hash(str(folder)) == before, "a host-only file changes no image"


def test_the_manifest_and_the_dockerignore_list_the_wheel_pin_and_editing_it_changes_the_hash(tmp_path):
    assert "wheel-pin.json" in _fetcher_image.manifest(str(K.FETCHER))["files"]
    assert "!wheel-pin.json" in (K.FETCHER / ".dockerignore").read_text().split("\n")
    folder = tmp_path / "f"
    shutil.copytree(K.FETCHER, folder, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    base = _fetcher_image.definition_hash(str(folder))
    pin = json.loads((folder / "wheel-pin.json").read_text())
    (folder / "wheel-pin.json").write_text(json.dumps(dict(pin, read_on="2099-01-01")))
    assert _fetcher_image.definition_hash(str(folder)) != base


def filled(edit=None):
    pin = json.loads(json.dumps(K.WHEEL_PIN))
    if edit:
        edit(pin)
    return pin


def set_entry(index, **kw):
    return lambda pin: pin["wheels"][index].update(kw)


def test_the_wheel_pin_check_accepts_a_synthetic_filled_pin_and_the_real_shapes():
    assert _fetcher_image.wheel_pin_missing(filled()) == [] and _fetcher_image.wheel_pin_problem(filled()) == ""
    native = [("curl_cffi", "0.1.0", "cp310-abi3"), ("cffi", "2.1.1", "cp311-cp311")]
    for name, version, tag in native:
        def edit(pin, name=name, version=version, tag=tag):
            pin["wheels"] = [{"name": name, "version": version, "arch": arch, "size": 5, "sha256": "ab" * 32,
                              "filename": "%s-%s-%s-manylinux2014_%s.manylinux_2_17_%s.whl" % (name, version, tag, m, m),
                              "url": "https://files.example/p/a/b/%s-%s-%s-manylinux2014_%s.manylinux_2_17_%s.whl" % (name, version, tag, m, m)}
                             for arch, m in (("amd64", "x86_64"), ("arm64", "aarch64"))]
        assert _fetcher_image.wheel_pin_problem(filled(edit)) == "", name


@pytest.mark.parametrize("edit", [
    set_entry(0, name="bad name"), set_entry(0, version="1"), set_entry(0, version="1.2.3.4.5"), set_entry(0, arch="riscv"),
    set_entry(0, filename="other-1.2.3-cp310-abi3-manylinux_2_17_x86_64.whl"), set_entry(0, filename="asterlane_kit-1.2.3-cp310-abi3-manylinux_2_17_x86_64.zip"),
    set_entry(0, filename="asterlane_kit-1.2.3-cp312-abi3-manylinux_2_17_x86_64.whl"), set_entry(0, filename="asterlane_kit-1.2.3-cp39-cp39-manylinux_2_17_x86_64.whl"),
    set_entry(0, filename="asterlane_kit-1.2.3-cp310-abi3-manylinux_2_37_x86_64.whl"), set_entry(0, filename="asterlane_kit-1.2.3-cp310-abi3-manylinux_2_17_aarch64.whl"),
    set_entry(0, filename="asterlane_kit-1.2.3-cp310-abi3-musllinux_1_2_x86_64.whl"), set_entry(0, filename="asterlane_kit-1.2.3-cp310-abi3-any.whl"),
    set_entry(2, filename="plain_kit-4.5-py3-none-manylinux_2_17_x86_64.whl"),
    set_entry(0, url="http://files.example/packages/ab/cd/asterlane_kit-1.2.3-cp310-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"),
    set_entry(0, url="https://other.example/packages/ab/cd/asterlane_kit-1.2.3-cp310-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"),
    set_entry(0, url="https://files.example/packages/ab/cd/elsewhere.whl"),
    set_entry(0, size=0), set_entry(0, size=64 * 1024 * 1024 + 1), set_entry(0, size=True), set_entry(0, sha256="AB" * 32), set_entry(0, sha256="ab"),
    lambda pin: pin.update(download_hosts=["Files.Example"]), lambda pin: pin.update(redirect_hosts=["bad host"]), lambda pin: pin.update(wheels=[]),
    lambda pin: pin["wheels"].pop(1), lambda pin: pin["wheels"].append(dict(pin["wheels"][2])), set_entry(1, version="9.9.9"),
    lambda pin: pin["wheels"][0].update(extra=1)])
def test_the_wheel_pin_check_refuses_each_rule_broken_once(edit):
    pin = filled(edit)
    assert _fetcher_image.wheel_pin_problem(pin) != ""


def test_a_wheel_pin_with_nulls_lists_what_is_missing():
    pin = filled(lambda p: (p.update(read_on=None, download_hosts=[]), p["wheels"][1].update(sha256=None, size=0)))
    assert _fetcher_image.wheel_pin_missing(pin) == ["read_on", "download_hosts", "wheels[1].size", "wheels[1].sha256"]
    assert _fetcher_image.wheel_pin_missing(filled(lambda p: p.update(redirect_hosts=[]))) == [], "no redirect is a valid pin"


def test_the_committed_wheel_pin_is_all_null_or_valid():
    pin = _fetcher_image.wheel_pin(str(K.FETCHER))
    missing = _fetcher_image.wheel_pin_missing(pin)
    if missing:
        assert pin["read_on"] is None and pin["download_hosts"] == []
        assert all(w[k] is None for w in pin["wheels"] for k in ("version", "filename", "url", "size", "sha256"))
    else:
        assert _fetcher_image.wheel_pin_problem(pin) == "" and pin["download_hosts"] == ["files.pythonhosted.org"] and pin["redirect_hosts"] == []
    assert {(w["name"], w["arch"]) for w in pin["wheels"]} == {("curl_cffi", "amd64"), ("curl_cffi", "arm64"), ("cffi", "amd64"), ("cffi", "arm64"),
                                                                ("certifi", "any"), ("pycparser", "any")}


def test_a_null_wheel_pin_refuses_before_any_docker_call_and_a_malformed_one_is_pin_refused(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch)
    null = json.loads((K.FETCHER / "wheel-pin.json").read_text())
    null = dict(null, wheels=[dict(w, version=None) for w in K.WHEEL_PIN["wheels"]])
    (world.folder / "wheel-pin.json").write_text(json.dumps(null))
    for argv in (["--check"], ["build", "--confirmed"], ["build", "--dry-run"]):
        code, out, err = K.run_main(argv)
        assert (code, out) == (3, {"ok": False, "code": "pin_not_filled"}) and "wheels[0].version" in err, argv
    assert world.calls() == []
    (world.folder / "wheel-pin.json").write_text(json.dumps(filled(set_entry(0, size=0, sha256="zz"))))
    (world.folder / "wheel-pin.json").write_text(json.dumps(filled(set_entry(0, sha256="zz"))))
    for argv in (["--check"], ["build", "--confirmed"], ["build", "--dry-run"]):
        assert K.run_main(argv)[:2] == (2, {"ok": False, "code": "pin_refused"}), argv
    assert world.calls() == []


def test_pin_show_reports_the_wheel_pin(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch)
    code, out, _ = K.run_main(["pin-show"])
    assert code == 0 and out["wheels"] == {"filled": True, "missing": [], "problem": ""}
    null = dict(K.WHEEL_PIN, read_on=None)
    (world.folder / "wheel-pin.json").write_text(json.dumps(null))
    code, out, _ = K.run_main(["pin-show"])
    assert out["wheels"]["filled"] is False and out["wheels"]["missing"] == ["read_on"] and out["filled"] is True and world.calls() == []


def test_the_committed_pin_is_filled_from_the_releases_metadata():
    pin = _fetcher_image.effective_pin(str(K.FETCHER))
    assert pin["tool"] == "yt-dlp" and pin["asset"] == "yt-dlp" and pin["js_runtime"] is None
    assert _fetcher_image.pin_missing(pin) == [] and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) and pin["redirect_hosts"]


def test_build_and_check_refuse_a_null_pin_before_any_docker_call(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch, pin=False)
    for argv in (["--check"], ["build", "--confirmed"], ["build", "--dry-run"]):
        code, out, _ = K.run_main(argv)
        assert (code, out) == (3, {"ok": False, "code": "pin_not_filled"}), argv
    assert world.calls() == []


def test_build_needs_the_word_of_the_person_and_a_dry_run_prints_the_command_without_docker(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch, image=False)
    assert K.run_main(["build"])[:2] == (2, {"ok": False, "code": "bad_arguments"})
    code, out, _ = K.run_main(["build", "--dry-run"])
    assert code == 0 and out["dry_run"] is True and out["command"][:2] == ["docker", "build"] and world.calls() == []
    command = " ".join(out["command"])
    assert "TOOL_SHA256=" + K.PIN["sha256"] in command and "TOOL_REDIRECT_HOSTS=objects.example" in command and "DEFINITION_HASH=" + out["definition"] in command


def test_build_records_the_image_and_check_then_passes_and_refuses_a_stale_or_replaced_one(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch, image=False)
    assert K.run_main(["--check"])[:2] == (3, {"ok": False, "code": "image_not_built"})
    world.install_image()
    world.save()
    code, out, _ = K.run_main(["--check"])
    assert code == 0 and out["tool"] == K.PIN["version"]
    world.install_image(definition="0" * 64)
    world.save()
    assert K.run_main(["--check"])[:2] == (3, {"ok": False, "code": "image_not_built"})
    world.install_image()
    (world.state / "fetcher" / "image.json").write_text(json.dumps({"image_id": "sha256:other"}))
    world.save()
    assert K.run_main(["--check"])[:2] == (3, {"ok": False, "code": "image_not_built"})


def test_a_remote_daemon_and_a_stopped_one_are_not_configured(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch, context="tcp://remote.example:2375")
    code, out, _ = K.run_main(["--check"])
    assert (code, out) == (3, {"ok": False, "code": "docker_not_local"})
    world.cfg.update(context="unix:///var/run/docker.sock", down=True)
    world.save()
    assert K.run_main(["--check"])[:2] == (3, {"ok": False, "code": "docker_not_running"})


def test_the_verbs_line_names_the_verbs_and_the_pin_show_verb_fetches_nothing(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch, pin=False)
    assert ytdlp.VERBS == ("pin-show", "pin-latest", "pin-raise", "build", "reap", "fetch", "measure")
    code, out, _ = K.run_main(["pin-show"])
    assert code == 0 and out["filled"] is False and "sha256" in out["missing"] and world.calls() == []


def test_reap_needs_the_marker_and_removes_old_run_folders_only(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch)
    old, fresh = world.ref / ".fetch-aaaaaaaaaaaa", world.ref / ".fetch-bbbbbbbbbbbb"
    for folder in (old, fresh):
        folder.mkdir()
    os.utime(old, (1, 1))
    code, out, _ = K.run_main(["reap", "--root", str(world.refs)])
    assert code == 0 and out["folders_removed"] == 1 and not old.exists() and fresh.exists()
    plain = tmp_path / "plain"
    plain.mkdir()
    assert K.run_main(["reap", "--root", str(plain)])[:2] == (2, {"ok": False, "code": "out_refused"})


# --- the build's download script, against a loopback server ------------------------------------------------------------------------------


Server = K.Server


PAYLOAD = b"print('a pinned tool')\n" * 50
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


def download(tmp_path, url, size=len(PAYLOAD), sha=DIGEST, hosts="127.0.0.1"):
    dest = tmp_path / "yt-dlp"
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), url, str(size), sha, hosts, str(dest)], capture_output=True, text=True,
                          env={"FETCHER_TEST": "1", "PATH": os.environ["PATH"]})
    return done, dest


@pytest.fixture
def server():
    made = []

    def start(routes):
        s = Server(routes)
        made.append(s)
        return s
    yield start
    for s in made:
        s.stop()


def test_the_download_checks_size_and_sha256_and_writes_the_file_read_only(tmp_path, server):
    s = server({"/a": (200, {}, PAYLOAD)})
    done, dest = download(tmp_path, "http://127.0.0.1:%d/a" % s.port)
    assert done.returncode == 0 and dest.read_bytes() == PAYLOAD and (dest.stat().st_mode & 0o777) == 0o555
    for size, sha, why in ((len(PAYLOAD) - 1, DIGEST, "size_differs"), (len(PAYLOAD) + 1, DIGEST, "size_differs"), (len(PAYLOAD), "0" * 64, "sha256_differs")):
        done, dest2 = download(tmp_path, "http://127.0.0.1:%d/a" % s.port, size=size, sha=sha)
        assert done.returncode == 1 and why in done.stderr


def test_exactly_one_redirect_to_a_listed_host_is_followed(tmp_path, server):
    s = server({"/a": (302, {"Location": "http://127.0.0.1:PORT/b"}, b""), "/b": (200, {}, PAYLOAD)})
    done, dest = download(tmp_path, "http://127.0.0.1:%d/a" % s.port)
    assert done.returncode == 0 and dest.read_bytes() == PAYLOAD


def test_a_second_redirect_is_refused(tmp_path, server):
    s = server({"/a": (302, {"Location": "/b"}, b""), "/b": (301, {"Location": "/c"}, b""), "/c": (200, {}, PAYLOAD)})
    done, dest = download(tmp_path, "http://127.0.0.1:%d/a" % s.port)
    assert done.returncode == 1 and "second_redirect" in done.stderr and not dest.exists()


def test_a_redirect_to_another_host_or_scheme_is_refused(tmp_path, server):
    s = server({"/a": (302, {"Location": "http://localhost:PORT/b"}, b""), "/b": (200, {}, PAYLOAD),
                "/c": (302, {"Location": "https://other.example/x"}, b""), "/d": (302, {"Location": "ftp://127.0.0.1/x"}, b"")})
    for path in ("/a", "/c", "/d"):
        done, dest = download(tmp_path, "http://127.0.0.1:%d%s" % (s.port, path))
        assert done.returncode == 1 and "redirect_host_not_allowed" in done.stderr or "url_not_allowed" in done.stderr, path
        assert not dest.exists()


def test_a_plain_http_url_is_refused_outside_the_test_mode_and_a_bad_status_is_a_failed_download(tmp_path, server):
    s = server({"/a": (200, {}, PAYLOAD), "/missing": (404, {}, b"no")})
    dest = tmp_path / "yt-dlp"
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "http://127.0.0.1:%d/a" % s.port, str(len(PAYLOAD)), DIGEST, "127.0.0.1", str(dest)],
                          capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
    assert done.returncode == 1 and "url_not_allowed" in done.stderr
    done, _ = download(tmp_path, "http://127.0.0.1:%d/missing" % s.port)
    assert done.returncode == 1 and "download_failed" in done.stderr


def test_the_dockerfile_passes_the_pin_to_the_script_and_never_uses_pip():
    text = (K.FETCHER / "Dockerfile").read_text()
    assert "pip" not in re.sub(r"#.*", "", text).lower().replace("pipe", "")
    assert '"${TOOL_URL}" "${TOOL_SIZE}" "${TOOL_SHA256}" "${TOOL_REDIRECT_HOSTS}" /opt/fetcher/yt-dlp' in text
    assert "FROM debian@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587" in text and "DEBIAN_SNAPSHOT=20261006T000000Z" in text
    code = re.sub(r"#.*", "", text)
    assert code.index("_fetch_tool.py wheels /opt/fetcher/wheel-pin.json") > code.index('/opt/fetcher/yt-dlp') and code.index("wheels /opt/fetcher/wheel-pin.json") < code.index("COPY . /opt/fetcher/")
    assert "--expect-wheels /opt/fetcher/wheel-pin.json" in text and "python3-cffi-backend" not in text and "python3-certifi" not in text
    assert "ffmpeg python3 ca-certificates" in text and 'ENTRYPOINT ["python3", "-I", "/opt/fetcher/_fetcher_inner.py"]' in text and "USER 10001:10001" in text


# --- the voice separator's pin (VQ-P7c) --------------------------------------------------------------------------------------------------


def separator_filled(edit=None):
    pin = json.loads(json.dumps(_fetcher_image.separator_pin(str(K.FETCHER))))
    if edit:
        edit(pin)
    return pin


def test_the_manifest_and_the_dockerignore_list_the_separator_pin_and_editing_it_changes_the_hash(tmp_path):
    assert "separator-pin.json" in _fetcher_image.manifest(str(K.FETCHER))["files"]
    assert "!separator-pin.json" in (K.FETCHER / ".dockerignore").read_text().split("\n")
    folder = tmp_path / "f"
    shutil.copytree(K.FETCHER, folder, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    base = _fetcher_image.definition_hash(str(folder))
    pin = json.loads((folder / "separator-pin.json").read_text())
    (folder / "separator-pin.json").write_text(json.dumps(dict(pin, read_on="2099-01-01")))
    assert _fetcher_image.definition_hash(str(folder)) != base


def test_the_committed_separator_pin_is_the_one_the_maintainer_accepted_and_is_valid():
    pin = _fetcher_image.separator_pin(str(K.FETCHER))
    assert _fetcher_image.separator_pin_missing(pin) == [] and _fetcher_image.separator_pin_problem(pin) == ""
    assert pin["tool"] == "deep-filter" and pin["version"] == "0.5.6" and pin["read_on"] == "2026-12-14" and pin["redirect_hosts"] == ["release-assets.githubusercontent.com"]
    assert pin["assets"]["amd64"] == {"asset": "deep-filter-0.5.6-x86_64-unknown-linux-musl", "size": 36417296,
                                     "url": "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-unknown-linux-musl",
                                     "sha256": "70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da"}
    assert pin["assets"]["arm64"] == {"asset": "deep-filter-0.5.6-aarch64-unknown-linux-gnu", "size": 39238496,
                                     "url": "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-aarch64-unknown-linux-gnu",
                                     "sha256": "14e02a1c0028f3ca0bdf83b62b3336e56ba0556894ef295a95e8573f06557166"}
    assert "MIT" in pin["licence"] and "Apache-2.0" in pin["licence"] and "no licence of their own" in pin["licence"] and "training data" in pin["licence"]
    assert "hashed by the supervisor" in pin["source"] and "no digest" in pin["source"]


@pytest.mark.parametrize("edit", [
    lambda p: p.update(version="0.5"), lambda p: p.update(redirect_hosts=["Bad Host"]), lambda p: p["assets"].pop("arm64"), lambda p: p["assets"].update(riscv={}),
    lambda p: p["assets"]["amd64"].update(extra=1), lambda p: p["assets"]["amd64"].update(url="http://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/"
                                                                                   + p["assets"]["amd64"]["asset"]),
    lambda p: p["assets"]["amd64"].update(url="https://elsewhere.example/v0.5.6/" + p["assets"]["amd64"]["asset"]),
    lambda p: p["assets"]["amd64"].update(url="https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.5/" + p["assets"]["amd64"]["asset"]),
    lambda p: p["assets"]["arm64"].update(size=0), lambda p: p["assets"]["arm64"].update(size=1 << 40), lambda p: p["assets"]["arm64"].update(sha256="zz"),
    lambda p: p["assets"]["arm64"].update(asset="deep-filter-other")])
def test_the_separator_pin_check_refuses_each_rule_broken_once(edit):
    assert _fetcher_image.separator_pin_problem(separator_filled(edit)) != ""


def test_a_separator_pin_with_nulls_lists_what_is_missing():
    pin = separator_filled(lambda p: (p["assets"]["arm64"].update(sha256=None, size=0), p.update(read_on=None)))
    assert _fetcher_image.separator_pin_missing(pin) == ["read_on", "assets.arm64.size", "assets.arm64.sha256"]
    assert _fetcher_image.separator_pin_missing(separator_filled(lambda p: p["assets"].pop("amd64"))) == ["assets.amd64.asset", "assets.amd64.url", "assets.amd64.size", "assets.amd64.sha256"]


def test_build_and_check_refuse_a_null_or_malformed_separator_pin_before_any_docker_call(tmp_path, monkeypatch):
    world = K.World(tmp_path, monkeypatch)
    (world.folder / "separator-pin.json").write_text(json.dumps(separator_filled(lambda p: p["assets"]["arm64"].update(sha256=None))))
    for argv in (["--check"], ["build", "--confirmed"], ["build", "--dry-run"]):
        code, out, err = K.run_main(argv)
        assert (code, out) == (3, {"ok": False, "code": "pin_not_filled"}) and "separator.assets.arm64.sha256" in err, argv
    (world.folder / "separator-pin.json").write_text(json.dumps(separator_filled(lambda p: p["assets"]["arm64"].update(sha256="zz"))))
    for argv in (["--check"], ["build", "--confirmed"], ["build", "--dry-run"]):
        assert K.run_main(argv)[:2] == (2, {"ok": False, "code": "pin_refused"}), argv
    assert world.calls() == []


def test_pin_show_reports_the_separator_pin(tmp_path, monkeypatch):
    K.World(tmp_path, monkeypatch)
    code, out, _ = K.run_main(["pin-show"])
    assert code == 0 and out["separator"] == {"filled": True, "missing": [], "version": "0.5.6", "problem": ""}


def separator_download(tmp_path, pin, arch, server_port=None):
    pin_path = tmp_path / "separator-pin.json"
    pin_path.write_text(json.dumps(pin))
    dest = tmp_path / "deep-filter"
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "separator", str(pin_path), arch, str(dest)], capture_output=True, text=True,
                          env={"FETCHER_TEST": "1", "PATH": os.environ["PATH"]})
    return done, dest


def test_the_separator_of_each_architecture_is_downloaded_checked_and_an_unpinned_architecture_is_refused(tmp_path, server):
    other = b"another binary\n" * 40
    s = server({"/amd": (302, {"Location": "http://127.0.0.1:PORT/amd2"}, b""), "/amd2": (200, {}, PAYLOAD), "/arm": (200, {}, other)})
    pin = {"tool": "deep-filter", "version": "0.5.6", "redirect_hosts": ["127.0.0.1"],
           "assets": {"amd64": {"asset": "a", "url": "http://127.0.0.1:%d/amd" % s.port, "size": len(PAYLOAD), "sha256": DIGEST},
                      "arm64": {"asset": "b", "url": "http://127.0.0.1:%d/arm" % s.port, "size": len(other), "sha256": hashlib.sha256(other).hexdigest()}}}
    done, dest = separator_download(tmp_path, pin, "amd64")
    assert done.returncode == 0 and dest.read_bytes() == PAYLOAD and (dest.stat().st_mode & 0o777) == 0o555
    dest.chmod(0o755)
    dest.unlink()
    done, dest = separator_download(tmp_path, pin, "arm64")
    assert done.returncode == 0 and dest.read_bytes() == other
    dest.chmod(0o755)
    dest.unlink()
    for arch in ("s390x", "", "AMD64"):
        done, dest = separator_download(tmp_path, pin, arch)
        assert done.returncode == 1 and "arch_not_pinned" in done.stderr and not dest.exists(), arch
    pin["assets"]["arm64"]["sha256"] = "0" * 64
    done, dest = separator_download(tmp_path, pin, "arm64")
    assert done.returncode == 1 and "sha256_differs_from_pin" in done.stderr and not dest.exists()
    pin["assets"]["arm64"].update(sha256=hashlib.sha256(other).hexdigest(), size=len(other) + 1)
    done, dest = separator_download(tmp_path, pin, "arm64")
    assert done.returncode == 1 and "size_differs_from_pin" in done.stderr


def test_the_dockerfile_downloads_the_separator_of_the_build_architecture_and_the_self_check_runs_it():
    text = (K.FETCHER / "Dockerfile").read_text()
    code = re.sub(r"#.*", "", text)
    assert "ARG TARGETARCH" in code and '_fetch_tool.py separator /opt/fetcher/separator-pin.json "${TARGETARCH}" /opt/fetcher/deep-filter' in code
    assert code.index("COPY separator-pin.json") < code.index("_fetch_tool.py separator") < code.index("COPY . /opt/fetcher/")
    assert "--expect-separator /opt/fetcher/separator-pin.json" in code and "pip" not in code.lower().replace("pipe", "")
    assert "deep-filter 0.5.6" in text and "DeepFilterNet3" in text and "separator-pin.json" in text.split("FROM ")[0], "the comment block says what is pinned and how"
