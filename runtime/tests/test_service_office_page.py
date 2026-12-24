"""The page of the local interface, served by the real service (eng-integration-tests): the page (`index.html`, the new page since the switch, X-1)
is served with the page's policy, and every stylesheet it links, every module of its shell (`js/app/**`) and every file of the office's art it draws the
agents with (`js/office/`) with the content type the service gives the page's other files. The service is started the way the terminal starts it
(`service.serve` through `run_serve`), over the repository's own `interface/` folder, and read with raw HTTP on its own port. No browser here: the page
drawn from this service is looked at by the package's report. The walk of every module the shell imports is in test_interface_app_shell.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_service_office_page.py
"""
from __future__ import annotations

import re
import socket

import pytest

import standin_tree as st
from test_service import WAIT, Standin, run_serve, service

INTERFACE = st.REPO / "interface"
POLICY = "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; frame-ancestors 'none'"   # test_service.py asserts the same line
SHEET = re.compile(r'<link rel="stylesheet" href="\./([^"]+)">')
APP_FILES = sorted(p.relative_to(INTERFACE).as_posix() for p in (INTERFACE / "js" / "app").rglob("*.js"))
OFFICE_FILES = sorted(p.relative_to(INTERFACE).as_posix() for p in (INTERFACE / "js" / "office").rglob("*.js"))


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    base = tmp_path_factory.mktemp("office-service")
    project = base / "alpha"
    project.mkdir()
    holder = run_serve(Standin(base / "data"), [str(project)], service.Server, interface_dir=str(INTERFACE))
    yield holder
    assert holder.finish() == 0


def get(run, path):
    """One raw GET (no token: the page's files need none): (status, headers, body)."""
    with socket.create_connection(("127.0.0.1", run.service.port), timeout=WAIT) as s:
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{run.service.port}\r\nConnection: close\r\n\r\n".encode())
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = {k.lower(): v for k, v in (line.split(": ", 1) for line in lines[1:])}
    return int(lines[0].split()[1]), headers, body


def test_the_service_serves_the_page_its_stylesheets_and_its_shells_modules_with_the_page_policy(run):
    status, headers, body = get(run, "/index.html")
    assert status == 200 and headers["content-security-policy"] == POLICY and headers["content-type"].startswith("text/html")
    page = body.decode("utf-8")
    assert body == (INTERFACE / "index.html").read_bytes() and './js/app/main.js' in page and "./js/main.js" not in page, "the new page, not the old one"
    sheets = SHEET.findall(page)
    assert sheets[1:] == ["css/base.css", "css/longform.css", "css/blocks.css", "css/screens.css"] and sheets[0].startswith("vendor/perfectui/")
    main = get(run, "/js/app/main.js")
    assert main[0] == 200 and main[1]["content-type"].startswith("text/javascript")
    assert len(APP_FILES) >= 40, "the shell, its route, layer, preference, read and world modules, its models and its mounts"
    for path in sheets + APP_FILES:
        got_status, got_headers, got_body = get(run, "/" + path)
        assert got_status == 200 and got_body == (INTERFACE / path).read_bytes(), path
        expected = main[1]["content-type"] if path.endswith(".js") else "text/css; charset=utf-8"
        assert got_headers["content-type"] == expected, path
        assert got_headers["cache-control"] == "no-store" and got_headers["x-content-type-options"] == "nosniff", path


def test_the_office_art_the_page_draws_with_is_served_and_the_old_pages_files_are_not(run):
    # js/office/ holds what the page draws the agents and the city with (the art, the look and hash of an agent, the stage, the walkers, the building and
    # city drawing the live interface added); the old office's scene, walkers and words left with the old page (X-1) and are not there
    assert {"js/office/hash.js", "js/office/look.js"} <= set(OFFICE_FILES)
    assert len([p for p in OFFICE_FILES if p.startswith("js/office/art/")]) >= 14, "the seven files of the art and the seven of its decor"
    assert not {"js/office/scene.js", "js/office/office.js"} & set(OFFICE_FILES), "the old page's scene stays gone"
    for path in OFFICE_FILES:
        got_status, got_headers, got_body = get(run, "/" + path)
        assert got_status == 200 and got_body == (INTERFACE / path).read_bytes() and got_headers["content-type"].startswith("text/javascript"), path
    for gone in ("/js/main.js", "/js/views/office.js", "/js/office/scene.js", "/css/office.css", "/scene.css", "/vendor/three/three.module.js", "/app.html"):
        assert get(run, gone)[0] == 404, f"{gone} left with the old page"
