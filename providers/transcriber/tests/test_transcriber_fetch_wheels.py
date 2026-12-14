"""`providers/transcriber/_fetch_wheels.py`, the image's one fetch of librosa and what it imports (package VQ-P8a): a wheel is downloaded from a pinned host
only, its size and sha256 must equal the pin, its members are checked (no `..`, no absolute name, no link, only the folders the pin names for it) and each one's
sha256 against the wheel's own RECORD, all before anything is written. No network: the download is a seam (`open_once`) pointed at a local file. Every wheel is
built here, from invented files. The two changes from the renderer's copy have a test each: the pin's `top` list, and a `.data` folder that is checked and
never written.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import json
import re
import stat
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PROVIDER = HERE.parent

_spec = importlib.util.spec_from_file_location("transcriber_fetch_wheels", PROVIDER / "_fetch_wheels.py")
W = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = W
_spec.loader.exec_module(W)

NAME, VERSION = "demo_pkg", "1.2.3"
URL = "https://files.pythonhosted.org/packages/ab/cd/demo_pkg-1.2.3-cp311-cp311-manylinux2014_x86_64.whl"
DIST = "%s-%s.dist-info" % (NAME, VERSION)


def record_row(path, data):
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return "%s,sha256=%s,%d" % (path, digest, len(data))


def make_wheel(files=None, record=None, extra=(), link=None):
    """The bytes of a wheel with `files` ({member: bytes}) and a RECORD that lists them (or `record`, a replacement text); `extra` are members RECORD does not list."""
    files = files if files is not None else {"%s/__init__.py" % NAME: b"VALUE = 1\n", "%s/data.bin" % NAME: b"\x00\x01\x02", "%s.libs/libx.so" % NAME: b"ELF"}
    files = dict(files, **{DIST + "/METADATA": b"Name: demo\n"})
    rows = [record_row(path, data) for path, data in files.items()] + ["%s/RECORD,," % DIST]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path, data in files.items():
            z.writestr(path, data)
        for path, data in extra:
            z.writestr(path, data)
        if link:
            info = zipfile.ZipInfo(link)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "/etc/passwd")
        z.writestr(DIST + "/RECORD", record if record is not None else "\n".join(rows) + "\n")
    return buf.getvalue()


def entry(data, arch="amd64", **over):
    row = {"name": NAME, "version": VERSION, "arch": arch, "filename": URL.rsplit("/", 1)[1], "url": URL, "size": len(data),
           "sha256": hashlib.sha256(data).hexdigest(), "top": [NAME]}
    row.update(over)
    return row


def pin(rows, hosts=("files.pythonhosted.org",), redirects=()):
    return {"note": "x", "source": "x", "read_on": "2026-12-14", "download_hosts": list(hosts), "redirect_hosts": list(redirects), "wheels": rows}


class Served:
    """A stand-in for the network: `open_once` answers with the bytes of the url's file, and logs every url asked for."""

    def __init__(self, monkeypatch, by_url):
        self.by_url, self.asked = by_url, []
        monkeypatch.setattr(W, "open_once", self.open_once)

    def open_once(self, url):
        self.asked.append(url)
        if url not in self.by_url:
            W.refuse("download_failed")
        return io.BytesIO(self.by_url[url]), None


def run(tmp_path, monkeypatch, rows, machine="x86_64", **pin_args):
    monkeypatch.setattr(W.platform, "machine", lambda: machine)
    path = tmp_path / "wheel-pin.json"
    path.write_text(json.dumps(pin(rows, **pin_args)), encoding="utf-8")
    dest = tmp_path / "site"
    dest.mkdir(exist_ok=True)
    W.wheels(str(path), str(dest))
    return dest


def refused(tmp_path, monkeypatch, rows, capsys, **kw):
    with pytest.raises(SystemExit) as caught:
        run(tmp_path, monkeypatch, rows, **kw)
    assert caught.value.code == 1
    return capsys.readouterr().err.strip().split("refused: ")[-1]


def nothing_written(tmp_path):
    return list((tmp_path / "site").rglob("*")) == []


def test_a_good_wheel_is_unpacked_with_its_modes_and_nothing_else(tmp_path, monkeypatch):
    data = make_wheel()
    served = Served(monkeypatch, {URL: data})
    dest = run(tmp_path, monkeypatch, [entry(data)])
    assert (dest / NAME / "__init__.py").read_bytes() == b"VALUE = 1\n" and (dest / (NAME + ".libs") / "libx.so").read_bytes() == b"ELF"
    assert (dest / DIST / "RECORD").is_file() and served.asked == [URL]
    assert stat.S_IMODE((dest / NAME / "__init__.py").stat().st_mode) == 0o644 and stat.S_IMODE((dest / NAME).stat().st_mode) == 0o755


def test_only_the_wheels_of_the_machines_architecture_are_fetched(tmp_path, monkeypatch):
    amd, arm = make_wheel(), make_wheel({"%s/__init__.py" % NAME: b"VALUE = 2\n"})
    other = URL.replace("x86_64", "aarch64")
    served = Served(monkeypatch, {URL: amd, other: arm})
    dest = run(tmp_path, monkeypatch, [entry(amd), entry(arm, arch="arm64", url=other)], machine="aarch64")
    assert served.asked == [other] and (dest / NAME / "__init__.py").read_bytes() == b"VALUE = 2\n"


def test_a_machine_the_pin_does_not_hold_is_refused(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys, machine="riscv64") == "machine_not_pinned"
    assert nothing_written(tmp_path)


def test_a_size_that_differs_from_the_pin_is_refused_before_anything_is_written(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    for size in (len(data) - 1, len(data) + 1):
        Served(monkeypatch, {URL: data})
        assert refused(tmp_path, monkeypatch, [entry(data, size=size)], capsys) == "size_differs_from_pin"
        assert nothing_written(tmp_path)


def test_a_sha256_that_differs_from_the_pin_is_refused(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data, sha256="0" * 64)], capsys) == "sha256_differs_from_pin"
    assert nothing_written(tmp_path)


def test_a_host_outside_the_pins_is_refused_and_nothing_is_asked_for(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    for bad in ("https://evil.example/demo.whl", "http://files.pythonhosted.org/demo.whl", "https://user@files.pythonhosted.org/demo.whl",
                "https://files.pythonhosted.org.evil.example/d.whl"):
        served = Served(monkeypatch, {bad: data})
        reason = refused(tmp_path, monkeypatch, [entry(data, url=bad)], capsys)
        assert reason in ("url_not_allowed", "redirect_host_not_allowed") and served.asked == [], bad


def test_a_redirect_is_refused_unless_the_pin_names_its_host(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    hop = "https://cdn.example/demo.whl"

    class Redirects(Served):
        def open_once(self, url):
            self.asked.append(url)
            return (None, hop) if url == URL else (io.BytesIO(data), None)
    Redirects(monkeypatch, {})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "redirect_host_not_allowed"
    served = Redirects(monkeypatch, {})
    dest = run(tmp_path, monkeypatch, [entry(data)], redirects=("cdn.example",))
    assert served.asked == [URL, hop] and (dest / NAME / "__init__.py").is_file()


@pytest.mark.parametrize("name", ["%s/../evil.py" % NAME, "/abs/evil.py", "%s\\evil.py" % NAME, "other_pkg/__init__.py", "sitecustomize.py"])
def test_a_member_outside_the_names_the_pin_gives_is_refused(tmp_path, monkeypatch, capsys, name):
    data = make_wheel(extra=[(name, b"x")])
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_member_refused"
    assert nothing_written(tmp_path) and not (tmp_path / "evil.py").exists()


@pytest.mark.parametrize("name", ["/etc/evil.py", "/%s/__init__.py" % NAME, "%s\\evil.py" % NAME, "%s/evil\0.py" % NAME, "%s/../evil.py" % NAME, ""])
def test_a_member_name_that_is_absolute_has_a_backslash_a_nul_or_a_dotdot_is_refused_whatever_the_top_names_say(name):
    """The check of the name does not rest on the check of the top name: a pin that listed an empty or odd top name must still not let these through."""
    info = zipfile.ZipInfo("x")
    info.filename = name                                                    # ZipInfo would cut a NUL at construction; the attribute is what the script reads
    odd = entry(b"x", top=["", NAME, name.split("/", 1)[0], name])
    with pytest.raises(SystemExit) as caught:
        W.check_members(info, odd)
    assert caught.value.code == 1


def test_a_member_under_a_listed_name_passes_the_name_check():
    W.check_members(zipfile.ZipInfo("%s/__init__.py" % NAME), entry(b"x"))


def test_the_top_names_of_the_pin_are_exact_names_not_patterns(tmp_path, monkeypatch):
    files = {"%s/__init__.py" % NAME: b"a = 1\n", "single_module.py": b"b = 2\n", "data_folder/x.txt": b"c\n"}
    data = make_wheel(files)
    Served(monkeypatch, {URL: data})
    dest = run(tmp_path, monkeypatch, [entry(data, top=[NAME, "single_module.py", "data_folder"])])
    assert (dest / "single_module.py").is_file() and (dest / "data_folder" / "x.txt").is_file()
    for member in ("single_module.pyc", "data_folder2/x.txt", "single_module.py.d/x"):
        with pytest.raises(SystemExit):
            W.check_members(zipfile.ZipInfo(member), {"name": NAME, "version": VERSION, "top": [NAME, "single_module.py", "data_folder"]})


def test_a_data_folder_is_checked_against_record_but_never_written(tmp_path, monkeypatch):
    files = {"%s/__init__.py" % NAME: b"a = 1\n", "%s-%s.data/scripts/demo" % (NAME, VERSION): b"#!/bin/sh\n"}
    data = make_wheel(files)
    Served(monkeypatch, {URL: data})
    dest = run(tmp_path, monkeypatch, [entry(data)])
    assert (dest / NAME / "__init__.py").is_file() and not list(dest.glob("*.data")) and not list(dest.rglob("demo"))


def test_a_data_folder_member_that_differs_from_the_record_is_refused(tmp_path, monkeypatch, capsys):
    files = {"%s/__init__.py" % NAME: b"a = 1\n", "%s-%s.data/scripts/demo" % (NAME, VERSION): b"#!/bin/sh\n"}
    rows = [record_row("%s/__init__.py" % NAME, b"a = 1\n"), record_row("%s-%s.data/scripts/demo" % (NAME, VERSION), b"other"),
            record_row(DIST + "/METADATA", b"Name: demo\n"), DIST + "/RECORD,,"]
    data = make_wheel(files, record="\n".join(rows) + "\n")
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_record_mismatch"
    assert nothing_written(tmp_path)


def test_a_link_member_is_refused(tmp_path, monkeypatch, capsys):
    data = make_wheel(link="%s/link.py" % NAME)
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_member_refused"
    assert nothing_written(tmp_path)


def test_a_member_that_differs_from_the_records_hash_is_refused_before_anything_is_written(tmp_path, monkeypatch, capsys):
    files = {"%s/__init__.py" % NAME: b"VALUE = 1\n", "%s/data.bin" % NAME: b"\x00\x01\x02"}
    rows = [record_row("%s/__init__.py" % NAME, b"VALUE = 1\n"), record_row("%s/data.bin" % NAME, b"tampered"),
            record_row(DIST + "/METADATA", b"Name: demo\n"), DIST + "/RECORD,,"]
    data = make_wheel(files, record="\n".join(rows) + "\n")
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_record_mismatch"
    assert nothing_written(tmp_path)


def test_a_member_that_the_record_does_not_list_is_refused(tmp_path, monkeypatch, capsys):
    data = make_wheel(extra=[("%s/unlisted.py" % NAME, b"x = 1\n")])
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_record_mismatch"
    assert nothing_written(tmp_path)


def test_a_wheel_with_no_record_is_refused(tmp_path, monkeypatch, capsys):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("%s/__init__.py" % NAME, b"x")
    data = buf.getvalue()
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [entry(data)], capsys) == "wheel_record_missing"
    assert nothing_written(tmp_path)


def test_an_unfilled_pin_is_refused(tmp_path, monkeypatch, capsys):
    data = make_wheel()
    for edit in ({"sha256": ""}, {"size": 0}, {"url": ""}, {"version": ""}, {"filename": ""}, {"top": "demo_pkg"}, {"top": [""]}):
        Served(monkeypatch, {URL: data})
        assert refused(tmp_path, monkeypatch, [entry(data, **edit)], capsys) == "pin_incomplete", edit
    row = entry(data)
    del row["top"]
    Served(monkeypatch, {URL: data})
    assert refused(tmp_path, monkeypatch, [row], capsys) == "pin_incomplete"


# --- the committed pin -------------------------------------------------------------------------------------------------


EXPECTED = {"numpy", "scipy", "joblib", "llvmlite", "numba", "packaging", "platformdirs", "pooch", "lazy_loader", "decorator", "msgpack", "pycparser",
            "cffi", "typing_extensions", "soundfile", "soxr", "librosa"}


def committed():
    return json.loads((PROVIDER / "wheel-pin.json").read_text(encoding="utf-8"))


def test_the_committed_pin_has_both_architectures_for_every_wheel_and_is_filled():
    pinned = committed()
    assert {w["name"] for w in pinned["wheels"]} == EXPECTED
    for name in EXPECTED:
        rows = [w for w in pinned["wheels"] if w["name"] == name]
        assert sorted(w["arch"] for w in rows) == ["amd64", "arm64"] and len({w["version"] for w in rows}) == 1, name
    assert pinned["download_hosts"] == ["files.pythonhosted.org"] and pinned["redirect_hosts"] == [] and pinned["read_on"] == "2026-12-14"
    assert not W.pin_missing(pinned)


def test_every_pinned_wheel_runs_on_the_images_python_and_glibc():
    for w in committed()["wheels"]:
        assert w["url"].startswith("https://files.pythonhosted.org/packages/") and w["filename"] == w["url"].rsplit("/", 1)[1], w["name"]
        assert re.fullmatch(r"[0-9a-f]{64}", w["sha256"]) and isinstance(w["size"], int) and w["size"] > 1000, w["name"]
        tags = w["filename"][:-4].split("-")[-3:]
        python, abi, platform = tags
        assert python in ("py3", "py2.py3", "cp313", "cp312") and abi in ("none", "cp313", "abi3"), w["filename"]     # Debian trixie's python3 is 3.13 (soxr is an abi3 wheel of 3.12)
        assert abi != "abi3" or python == "cp312", w["filename"]
        assert "musllinux" not in platform and (platform == "any" or ("x86_64" if w["arch"] == "amd64" else "aarch64") in platform), w["filename"]
        for major, minor in re.findall(r"manylinux_(\d+)_(\d+)_", platform):
            assert (int(major), int(minor)) <= (2, 41), w["filename"]                                  # trixie's glibc is 2.41
        assert isinstance(w["top"], list) and w["top"], w["name"]


def test_the_wheels_that_bundle_a_library_under_the_lgpl_are_the_platform_wheels_not_the_pure_ones():
    by = {(w["name"], w["arch"]): w for w in committed()["wheels"]}
    for arch, machine in (("amd64", "x86_64"), ("arm64", "aarch64")):
        assert "manylinux_2_28_" + machine in by[("soundfile", arch)]["filename"] and "-any" not in by[("soundfile", arch)]["filename"]   # libsndfile is inside it
        assert "manylinux" in by[("soxr", arch)]["filename"] and machine in by[("soxr", arch)]["filename"]
    assert {w["version"] for w in committed()["wheels"] if w["name"] == "librosa"} == {"1.0.1"}      # 1.x needs Python 3.12 or newer, which is why the base is trixie


def test_the_scripts_header_says_it_is_a_copy_and_how_it_differs():
    head = (PROVIDER / "_fetch_wheels.py").read_text(encoding="utf-8").split('"""')[1]
    assert "providers/renderer/_fetch_wheels.py" in head and "copy" in head and "`top`" in head and ".data" in head
