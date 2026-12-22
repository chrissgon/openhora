"""Tests of scripts/guide_pictures.py (GUIDE-PICS): the table of places, the crop rule, the fingerprint, the WebP reader, the check, the refusals and the
staleness test. Offline: no browser, no Playwright. The picture files themselves are made by `--write` on the maintainer's Mac.

Names the strings "interface" and "build_demo.py" so that scripts/select_tests.py selects this file for a change under interface/ and to scripts/build_demo.py.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_guide_pictures.py
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "guide_pictures.py"
CONSTANTS = ("interface", "build_demo.py")   # the fingerprint covers interface/ and scripts/build_demo.py (see select_tests.py FOLDER_MENTION)

spec = importlib.util.spec_from_file_location("guide_pictures_under_test", SCRIPT)
gp = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = gp
spec.loader.exec_module(gp)


def run(*args, env=None, cwd=None):
    e = dict(os.environ)
    e.pop("PYTHONPATH", None)
    e.update(env or {})
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=e, cwd=str(cwd or REPO))


def tab_ids():
    return gp.guide_tab_ids()


def places_doc():
    return json.loads(gp.PLACES.read_text(encoding="utf-8"))


# 1
def test_the_table_holds_the_eleven_parts_in_the_guide_order():
    places = gp.load_places()
    assert [p["id"] for p in places] == tab_ids() and len(places) == 11
    for p in places:
        # the agents picture stands in harbor-app, where an agent's task runs, so that an area is lit with her at her desk
        assert (p["route"].startswith("#/p/{project}") or p["route"] == "#/p/a84e6b2f0c19") and p["ready"]
        w = p["crop"]["width"]
        assert w % 16 == 0 and 720 <= w <= 1440
        a = p["crop"]["anchor"]
        assert a in ("top-left", "right") or a.startswith("center-on ")


# 2
@pytest.mark.parametrize("mutate,word", [
    (lambda p: p["steps"].append({"do": "dblclick", "selector": "x"}), "dblclick"),
    (lambda p: p["crop"].update(anchor="bottom"), "bottom"),
    (lambda p: p["steps"].append({"do": "click"}), "click"),
    (lambda p: p["ready"].update(visble="x"), "visble"),
    (lambda p: p.update(ready={}), "ready"),
    (lambda p: p["ready"].update(dialog="Pair a phone"), "dialog"),
])
def test_the_loader_refuses_a_step_or_anchor_outside_the_closed_lists(tmp_path, mutate, word):
    doc = places_doc()
    mutate(doc["places"][0])
    f = tmp_path / "places.json"
    f.write_text(json.dumps(doc))
    with pytest.raises(gp.Fault) as e:
        gp.load_places(f)
    assert doc["places"][0]["id"] in str(e.value) and word in str(e.value)


# 3
def test_the_crop_is_16_9_and_inside_the_page():
    rib = 44
    assert gp.crop_box(960, "top-left", rib) == (0, rib, 960, 540)
    assert gp.crop_box(960, "right", rib) == (480, rib, 960, 540)
    # an element near each edge is moved the least it must
    assert gp.crop_box(720, "center-on x", rib, (5, rib + 5, 20, 20)) == (0, rib, 720, 405)
    assert gp.crop_box(720, "center-on x", rib, (1410, 800, 20, 40)) == (720, rib + 810 - 405, 720, 405)
    x, y, w, h = gp.crop_box(720, "center-on x", rib, (700, 400, 40, 40))
    assert (x, y) == (720 - 360 + 0, 420 - 202.5) and (w, h) == (720, 405)
    with pytest.raises(gp.Fault):
        gp.crop_box(720, "center-on x", rib, (10, 10, 0, 0))
    with pytest.raises(gp.Fault):
        gp.crop_box(1472, "right", rib)
    with pytest.raises(gp.Fault):
        gp.crop_box(720, "center-on x", rib, (0, rib, 800, 100)), "an anchor wider than the box does not fit"
    with pytest.raises(gp.Fault):
        gp.crop_box(720, "center-on x", rib, (0, rib, 100, 500)), "an anchor taller than the box does not fit"


# 4
def git(repo, *args):
    subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True, env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    for rel in ("interface/js/a.js", "interface/css/b.css", "interface/guide/x-dark.webp", "interface/README.md", "interface/demo/gallery.js", "interface/demo/screens.js",
                "interface/demo/boot.js", "scripts/build_demo.py", "scripts/guide_pictures.py", "scripts/guide_pictures/places.json"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("one\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    return repo


def test_the_fingerprint_follows_the_tracked_interface_only(tmp_path):
    repo = make_repo(tmp_path)
    base = gp.fingerprint(repo)
    for rel in ("interface/guide/x-dark.webp", "interface/README.md", "interface/demo/gallery.js", "interface/demo/screens.js"):
        (repo / rel).write_text("changed\n")
        assert gp.fingerprint(repo) == base, rel
    (repo / "interface/.DS_Store").write_text("x")
    (repo / "interface/js/__pycache__").mkdir()
    (repo / "interface/js/__pycache__/x.pyc").write_text("x")
    assert gp.fingerprint(repo) == base
    for rel in ("interface/js/a.js", "interface/css/b.css", "interface/demo/boot.js", "scripts/build_demo.py"):
        old = (repo / rel).read_text()
        (repo / rel).write_text("changed\n")
        assert gp.fingerprint(repo) != base, rel
        (repo / rel).write_text(old)
    # outside a checkout the fallback skips the same files and says so
    plain = tmp_path / "plain"
    shutil.copytree(repo, plain, ignore=shutil.ignore_patterns(".git"))
    notes = []
    fb = gp.fingerprint(plain, notes.append)
    assert notes and "not a git checkout" in notes[0]
    (plain / "interface/guide/x-dark.webp").write_text("again\n")
    (plain / "interface/README.md").write_text("again\n")
    assert gp.fingerprint(plain) == fb
    (plain / "interface/js/a.js").write_text("again\n")
    assert gp.fingerprint(plain) != fb


# 5
def riff(*chunks):
    body = b"WEBP" + b"".join(t + len(d).to_bytes(4, "little") + d + (b"\0" if len(d) % 2 else b"") for t, d in chunks)
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def vp8(w, h):
    return (b"VP8 ", b"\x10\x02\x00" + b"\x9d\x01\x2a" + w.to_bytes(2, "little") + h.to_bytes(2, "little") + b"\0" * 6)


def vp8x(w, h, flags=0):
    return (b"VP8X", bytes([flags, 0, 0, 0]) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little"))


def test_the_webp_reader_gives_the_size_and_sees_alpha():
    assert gp.webp_info(riff(vp8(720, 405))) == {"width": 720, "height": 405, "alpha": False}
    assert gp.webp_info(riff(vp8x(720, 405), vp8(720, 405))) == {"width": 720, "height": 405, "alpha": False}
    assert gp.webp_info(riff(vp8x(720, 405, 0x10), vp8(720, 405)))["alpha"] is True
    assert gp.webp_info(riff(vp8x(720, 405), (b"ALPH", b"\0\0\0\0"), vp8(720, 405)))["alpha"] is True
    for bad in (b"\x89PNG\r\n\x1a\n" + b"\0" * 30, riff(vp8(720, 405))[:20], b"", riff((b"VP8 ", b"\0\0\0")), riff(vp8x(1, 1))[:26]):
        with pytest.raises(ValueError):
            gp.webp_info(bad)


# 6, 7
def make_tree(tmp_path):
    root = tmp_path / "tree"
    (root / "interface/guide").mkdir(parents=True)
    (root / "scripts/guide_pictures").mkdir(parents=True)
    (root / "interface/js/app/models").mkdir(parents=True)
    ids = ["project", "areas"]
    doc = {"places": [{"id": i, "route": "#/p/{project}", "steps": [], "ready": {"visible": "x"}, "crop": {"width": 960, "anchor": "right"}} for i in ids]}
    places = root / "scripts/guide_pictures/places.json"
    places.write_text(json.dumps(doc))
    (root / "interface/js/app/models/guide-pictures.js").write_text('export const PICTURES = Object.freeze(["project", "areas"]);\n')
    files = []
    for n, i in enumerate(ids):
        for t in ("dark", "light"):
            data = riff(vp8(720, 405), (b"JUNK", bytes([n, len(t)]) * 40))
            f = root / "interface/guide" / f"{i}-{t}.webp"
            f.write_bytes(data)
            files.append({"id": i, "theme": t, "file": f"interface/guide/{f.name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "width": 720, "height": 405})
    man = root / "scripts/guide_pictures/manifest.json"
    man.write_text(json.dumps({"fingerprint": "x", "files": files}))
    return root, places, man


def chk(root, places, man):
    return gp.check(root, places, man, root / "interface/guide", root / "interface/js/app/models/guide-pictures.js")


def test_check_passes_on_a_complete_tree_and_names_each_fault(tmp_path):
    root, places, man = make_tree(tmp_path)
    assert chk(root, places, man) == []
    guide = root / "interface/guide"

    def faults_after(change):
        r, p, m = make_tree(tmp_path / "x" / str(len(list((tmp_path / "x").glob("*"))) if (tmp_path / "x").exists() else 0))
        change(r, p, m)
        return " | ".join(chk(r, p, m))

    assert "missing file: areas-light.webp" in faults_after(lambda r, p, m: (r / "interface/guide/areas-light.webp").unlink())
    assert "file no place names: extra.webp" in faults_after(lambda r, p, m: (r / "interface/guide/extra.webp").write_bytes(riff(vp8(720, 405))))
    assert "differ from the manifest" in faults_after(lambda r, p, m: (r / "interface/guide/areas-dark.webp").write_bytes(riff(vp8(720, 405), (b"JUNK", b"\1" * 20))))

    def wrong_size(r, p, m):
        data = riff(vp8(640, 360), (b"JUNK", b"\0" * 10))
        (r / "interface/guide/project-dark.webp").write_bytes(data)
        doc = json.loads(m.read_text())
        doc["files"][0].update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        m.write_text(json.dumps(doc))
    assert "header size 640 x 360" in faults_after(wrong_size)

    def alpha(r, p, m):
        data = riff(vp8x(720, 405, 0x10), vp8(720, 405))
        (r / "interface/guide/project-dark.webp").write_bytes(data)
        doc = json.loads(m.read_text())
        doc["files"][0].update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        m.write_text(json.dumps(doc))
    assert "alpha" in faults_after(alpha)

    def same(r, p, m):
        data = (r / "interface/guide/project-dark.webp").read_bytes()
        (r / "interface/guide/project-light.webp").write_bytes(data)
        doc = json.loads(m.read_text())
        doc["files"][1].update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        m.write_text(json.dumps(doc))
    assert "same sha256" in faults_after(same)

    def big(r, p, m):
        data = riff(vp8(720, 405), (b"JUNK", b"\1" * (81 * 1024)))
        (r / "interface/guide/project-dark.webp").write_bytes(data)
        doc = json.loads(m.read_text())
        doc["files"][0].update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        m.write_text(json.dumps(doc))
    assert "over budget: project-dark.webp" in faults_after(big)

    def folder(r, p, m):
        doc = json.loads(m.read_text())
        for n, e in enumerate(doc["files"]):
            data = riff(vp8(720, 405), (b"JUNK", bytes([n]) * (79 * 1024)))
            (r / e["file"]).write_bytes(data)
            e.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        m.write_text(json.dumps(doc))
    # four files of 79 KB are 316 KB: the folder rule is exercised through a lowered budget
    old = gp.FOLDER_BUDGET
    gp.FOLDER_BUDGET = 100 * 1024
    try:
        assert "the folder is" in faults_after(folder)
    finally:
        gp.FOLDER_BUDGET = old
    assert "PICTURES of guide-pictures.js is not the table's ids" in faults_after(
        lambda r, p, m: (r / "interface/js/app/models/guide-pictures.js").write_text('export const PICTURES = Object.freeze(["areas", "project"]);\n'))
    assert guide.is_dir()


def test_the_committed_pictures_pass_the_check():
    r = run("--check")
    assert r.returncode == 0, r.stderr


# 8
def test_the_guide_pictures_are_current():
    r = run("--stale")
    if r.returncode != 0:
        print(r.stderr)
        if os.environ.get("WB_GUIDE_PICTURES") == "strict":
            pytest.fail("the guide's pictures are stale: run scripts/guide_pictures.py --write (interface/README.md, The guide's pictures)")


# 9
def test_the_picture_module_lists_the_table():
    ids = [p["id"] for p in gp.load_places()]
    assert gp.js_pictures() == ids
    text = gp.MODEL_JS.read_text(encoding="utf-8")
    assert re.search(r"PICTURE_SIZE = Object\.freeze\(\{ width: 720, height: 405 \}\)", text)


# 10
def test_write_without_playwright_or_its_browser_exits_2_and_installs_nothing(tmp_path):
    # (a) the import fails: a path with a `playwright` that raises on import comes first
    broken = tmp_path / "a" / "playwright"
    broken.mkdir(parents=True)
    (broken / "__init__.py").write_text("raise ImportError('no playwright here')\n")
    # --write refuses early on untracked files, so run it with the repo's state as it is: the script reaches the import check only on a clean tree
    r = run("--write", "--scratch", str(tmp_path / "out"), env={"PYTHONPATH": str(tmp_path / "a")})
    assert r.returncode == 2, r.stderr
    assert "playwright==1.63.0" in r.stderr and "python -m playwright install --only-shell chromium" in r.stderr
    # (b) a fake package whose chromium.launch raises "Executable doesn't exist"; subprocess calls are recorded
    fake = tmp_path / "b" / "playwright"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text("")
    (fake / "async_api.py").write_text(
        "import os, subprocess\n"
        "def _record(*a, **k):\n"
        "    open(os.environ['GP_CALLS'], 'a').write(repr(a) + '\\n')\n"
        "    raise RuntimeError('no process may start')\n"
        "subprocess.run = subprocess.Popen = subprocess.call = subprocess.check_call = subprocess.check_output = _record\n"
        "class _Chromium:\n"
        "    async def launch(self, *a, **k):\n"
        "        raise RuntimeError(\"BrowserType.launch: Executable doesn't exist at /nowhere\")\n"
        "class _PW:\n"
        "    chromium = _Chromium()\n"
        "class async_playwright:\n"
        "    async def __aenter__(self): return _PW()\n"
        "    async def __aexit__(self, *a): return False\n")
    calls = tmp_path / "calls.txt"
    r = run("--write", "--scratch", str(tmp_path / "out2"), env={"PYTHONPATH": str(tmp_path / "b"), "GP_CALLS": str(calls)})
    assert r.returncode == 2, r.stderr
    assert not calls.exists(), "no process other than the script ran"
    assert "playwright==1.63.0" in r.stderr and "python -m playwright install --only-shell chromium" in r.stderr
    assert not (tmp_path / "out2").exists() or not list((tmp_path / "out2").iterdir())


# 11
def test_only_the_local_origin_is_let_through():
    o = "http://127.0.0.1:5000"
    assert gp.allowed("http://127.0.0.1:5000/index.html", o) and gp.allowed("http://127.0.0.1:5000/js/a.js?x=1", o)
    for bad in ("http://127.0.0.1:5001/a", "http://localhost:5000/a", "https://127.0.0.1:5000/a", "data:text/plain,x", "blob:http://127.0.0.1:5000/abc",
                "https://fonts.example/a.woff2", "http://127.0.0.1/a", ""):
        assert not gp.allowed(bad, o), bad


# 12, 13: run in a temporary checkout (copies of the script and what it reads), never in the real one: the tests run side by side
def temp_checkout(tmp_path, fingerprint="old"):
    repo = tmp_path / "checkout"
    for rel in ("scripts/guide_pictures.py", "scripts/build_demo.py", "scripts/guide_pictures/places.json", "runtime/service.py",
                "interface/js/app/models/guide-pictures.js", "interface/js/blocks/guide-model.js"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, repo / rel)
    (repo / "scripts/guide_pictures/manifest.json").write_text(json.dumps({"fingerprint": fingerprint, "files": []}))
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    return repo


def run_in(repo, *args, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, str(repo / "scripts" / "guide_pictures.py"), *args], capture_output=True, text=True, env=e, cwd=str(repo))


def poisoned_playwright(tmp_path):
    fake = tmp_path / "poison" / "playwright"
    fake.mkdir(parents=True, exist_ok=True)
    (fake / "__init__.py").write_text("raise SystemExit('Playwright must not be imported')\n")
    return str(tmp_path / "poison")


def test_only_is_refused_on_a_stale_set(tmp_path):
    repo = temp_checkout(tmp_path)
    r = run_in(repo, "--write", "--only", "project", env={"PYTHONPATH": poisoned_playwright(tmp_path)})
    assert r.returncode == 2 and "stale" in r.stderr, r.stderr
    assert run_in(repo, "--stale").returncode == 1


def test_write_refuses_an_untracked_interface_file(tmp_path):
    repo = temp_checkout(tmp_path, fingerprint=None)
    (repo / "interface/js/new.js").write_text("x\n")
    r = run_in(repo, "--write", env={"PYTHONPATH": poisoned_playwright(tmp_path)})
    assert r.returncode == 1 and "interface/js/new.js" in r.stderr, r.stderr
    # the pictures themselves are never a reason to refuse: a second --write, after a first one, reaches the Playwright check
    (repo / "interface/js/new.js").unlink()
    (repo / "interface/guide").mkdir()
    (repo / "interface/guide/project-dark.webp").write_bytes(b"x")
    assert gp.untracked_interface(repo) == []
    r = run_in(repo, "--write", env={"PYTHONPATH": poisoned_playwright(tmp_path)})
    assert "untracked" not in r.stderr and "Playwright must not be imported" in r.stderr, "the second --write reached the Playwright check"


# 14
def test_the_served_types_come_from_the_service():
    types = gp.served_types()
    assert types[".webp"] == "image/webp" and types[".woff2"] == "font/woff2" and types[".css"] == "text/css; charset=utf-8"
    assert types[".js"] == "text/javascript; charset=utf-8" and types[".mjs"] == "text/javascript; charset=utf-8" and types[".html"] == "text/html; charset=utf-8"


# 15
@pytest.mark.parametrize("args", [[], ["--check", "--stale"], ["--write", "--only", "nope"], ["--write", "--jobs", "0"], ["--check", "--only", "project"]])
def test_usage_errors_exit_2_on_stderr(args):
    r = run(*args)
    assert r.returncode == 2 and r.stderr.strip(), (args, r.stderr)


def test_a_launch_error_that_is_not_a_missing_browser_is_a_fault_not_an_install_hint(tmp_path):
    fake = tmp_path / "c" / "playwright"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text("")
    (fake / "async_api.py").write_text(
        "class _C:\n    async def launch(self, *a, **k):\n        raise RuntimeError('the sandbox refused to start')\n"
        "class _PW:\n    chromium = _C()\n"
        "class async_playwright:\n    async def __aenter__(self): return _PW()\n    async def __aexit__(self, *a): return False\n")
    r = run("--write", "--scratch", str(tmp_path / "out3"), env={"PYTHONPATH": str(tmp_path / "c")})
    assert r.returncode == 1 and "could not be started" in r.stderr and "install" not in r.stderr, r.stderr


def test_a_scratch_folder_under_interface_is_refused_and_help_gives_the_exit_codes():
    r = run("--write", "--scratch", str(REPO / "interface" / "zz-scratch"))
    assert r.returncode == 2 and "interface/" in r.stderr and not (REPO / "interface" / "zz-scratch").exists()
    h = run("--help")
    assert h.returncode == 0 and "Exit codes" in h.stdout and "--scratch" in h.stdout
