"""Offline tests of scripts/compare_sites.py: two small servers on this computer stand in for the two addresses.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_compare_sites.py
"""
import http.server
import importlib.util
import json
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("compare_sites", REPO / "scripts" / "compare_sites.py")
compare_sites = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_sites)
build_site = compare_sites.build_site
FILES = {"index.html": "home", "proof.html": "proof", "404.html": "lost", "llms.txt": "words", "assets/a.js": "1", "demo/index.html": "demo"}
TYPES = {".html": "text/html; charset=UTF-8", ".txt": "text/plain; charset=utf-8", ".js": "application/javascript; charset=UTF-8"}


@pytest.fixture
def world(tmp_path, monkeypatch):
    source = tmp_path / "source"
    for name, text in {**FILES, "README.md": "for contributors", "tests/t.mjs": "t"}.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_text(text)

    def build(out):
        for name, text in FILES.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(text)
        (out / "_headers").write_text("/*")
    monkeypatch.setattr(build_site, "SITE", source)
    monkeypatch.setattr(build_site, "build", build)
    servers = []

    def serve(new, **change):
        """An address: `new` as Cloudflare answers, else as Netlify does. change: {path: (status, headers to change, body)}."""
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                path, status, body, headers = self.path, 200, None, {"Referrer-Policy": "same-origin", "Server": "new" if new else "old"}
                files = dict(FILES) if new else {**FILES, "README.md": "for contributors", "tests/t.mjs": "t"}
                name = path.lstrip("/")
                if name.endswith("/") or not name:
                    name += "index.html"
                elif new and name.endswith(".html"):
                    status, headers["Location"] = 307, path[:-len("index.html")] if path.endswith("index.html") else path[:-len(".html")]
                elif name not in files and name + ".html" in files:
                    name += ".html"
                if name == "demo" or path == "/proof/":
                    status, headers["Location"] = (307 if new else 301), "/demo/" if name == "demo" else "/proof"
                if path == "/Proof" and not new:
                    status, headers["Location"] = 301, "/proof"
                if status == 200 and name not in files:
                    status, name = 404, "404.html"
                if status in (200, 404):
                    body = files[name]
                    headers["Content-Type"] = TYPES.get(Path(name).suffix, "text/plain")
                if new and "Content-Type" in headers:
                    headers["Content-Type"] = headers["Content-Type"].replace("application/javascript", "text/javascript").replace("UTF-8", "utf-8")
                if path in change:
                    status, more, text = change[path]
                    headers.update(more)
                    body = text if text is not None else body
                self.send_response(status)
                for key, value in headers.items():
                    if value is not None:
                        self.send_header(key, value)
                self.end_headers()
                self.wfile.write((body or "").encode())
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}"
    yield serve
    for server in servers:
        server.shutdown()
        server.server_close()


def test_what_the_two_do_in_their_own_way_is_no_difference(world, capsys):
    assert compare_sites.main(["--old", world(False), "--new", world(True)]) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["different"] == said["other_bytes"] == 0 and said["paths"] >= 16


@pytest.mark.parametrize("path, change, words", [
    ("/proof", (200, {"Referrer-Policy": None}, None), "/proof: referrer-policy: same-origin -> none"),
    ("/demo/", (200, {"X-Robots-Tag": "noindex"}, None), "/demo/: x-robots-tag: none -> noindex"),
    ("/proof", (200, {"Speculation-Rules": '"/cdn-cgi/speculation"'}, None), "/proof: speculation-rules: none -> "),
    ("/llms.txt", (200, {"Content-Type": "text/html"}, None), "/llms.txt: type text/plain; charset=utf-8 -> text/html"),
    ("/no-such-page", (200, {}, "home"), "/no-such-page: status 404 -> 200"),
    ("/README.md", (200, {}, "x"), "/README.md: status 200, and it should be 404"),
    ("/proof.html", (307, {"Location": "https://elsewhere.example/proof"}, None), "/proof.html: status 307 to /proof"),
    ("/demo", (307, {"Location": "/"}, None), "/demo: redirects to /, not /demo/"),
    ("/assets/a.js", (200, {}, "2"), "/assets/a.js: the new address serves other bytes than this checkout")])
def test_each_kind_of_difference_is_said_and_fails(world, capsys, path, change, words):
    assert compare_sites.main(["--old", world(False), "--new", world(True, **{path: change})]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2 and lines[0].startswith(words), lines


def test_the_noindex_of_the_test_address_is_no_difference_and_its_absence_is_one():
    test, site = "openhora.name.workers.dev", "openhora.dev"
    assert (compare_sites.robots(test, "noindex"), compare_sites.robots(test, "noindex, noindex")) == (compare_sites.robots(site, ""), compare_sites.robots(site, "noindex")) == ("", "noindex")
    assert compare_sites.robots(test, "") not in ("", "noindex") and compare_sites.robots("workers.dev.example", "noindex") == "noindex"


def test_an_address_that_does_not_answer_and_a_wrong_one(world, capsys):
    assert compare_sites.main(["--old", world(False), "--new", "http://127.0.0.1:9"]) == 1 and "compare_sites:" in capsys.readouterr().err
    for wrong in ("openhora.dev", "https://openhora.dev/proof", "file:///etc"):
        with pytest.raises(SystemExit) as stopped:
            compare_sites.main(["--old", wrong, "--new", "https://a.example"])
        assert stopped.value.code == 2
