"""Offline tests of the website as Cloudflare publishes it: scripts/build_site.py, cloudflare/_headers against netlify.toml while both exist, and wrangler.jsonc.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_build_site.py
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
# the files the checks read; a change to one of them selects this test (scripts/select_tests.py names a test that holds the path in a string)
READ = ("scripts/build_site.py", "scripts/build_demo.py", "cloudflare/_headers", "wrangler.jsonc", "netlify.toml", "site/README.md", ".gitignore")
ADDED = {"/*": {"strict-transport-security": "max-age=31536000"},      # Netlify sends it by itself
         "/*/LICENSE": {"content-type": "text/plain; charset=utf-8"}}      # Netlify gives such a file this type by itself


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build_site = load("build_site")


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("built") / "site"
    build_site.build(out)
    return out


def cloudflare_rules(text):
    """[(pattern, {header: value})] of a _headers file."""
    rules = []
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        assert len(line) <= 2000, "Cloudflare's limit for a line"
        if not line[0].isspace():
            rules.append((line.strip(), {}))
        else:
            name, value = line.strip().split(": ", 1)
            assert name.lower() not in rules[-1][1], f"{name} twice in {rules[-1][0]}"
            rules[-1][1][name.lower()] = value
    assert len(rules) <= 100, "Cloudflare's limit for the rules"
    return rules


def netlify_rules(text):
    rules = []
    for table in re.split(r"(?m)^\s*\[\[headers\]\]\s*$", text)[1:]:
        values = dict(re.findall(r'(?m)^\s*([A-Za-z][A-Za-z-]*)\s*=\s*"((?:[^"\\]|\\.)*)"\s*$', table))
        rules.append((values.pop("for"), {k.lower(): v for k, v in values.items()}))
    return rules


def sent(rules, path):
    """The headers a path gets: every rule that matches adds its own, and one set twice is joined with a comma (Cloudflare's documentation)."""
    out = {}
    for pattern, headers in rules:
        if re.fullmatch(".*".join(map(re.escape, pattern.split("*"))), path):
            for name, value in headers.items():
                out[name] = f"{out[name]}, {value}" if name in out else value
    return out


def test_every_file_the_checks_read_exists():
    assert [p for p in READ if not (REPO / p).is_file()] == []


def test_every_path_gets_the_headers_netlify_sends_and_only_the_two_it_sends_by_itself_are_added(site):
    here = cloudflare_rules((REPO / "cloudflare/_headers").read_text(encoding="utf-8"))
    there = netlify_rules((REPO / "netlify.toml").read_text(encoding="utf-8"))
    assert len(there) == 3 and "content-security-policy" in there[0][1], "the reading of netlify.toml found its tables"
    paths = ["/" + p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()] + ["/", "/proof", "/demo/", "/demo", "/no-such-page", "/demo/no/such"]
    for path in paths:
        assert sent(here, path) == {**sent(there, path), **sent(list(ADDED.items()), path)}, path
    assert sent(here, "/demo/")["x-robots-tag"] == "noindex" and "x-robots-tag" not in sent(here, "/proof")


def test_only_the_test_address_is_kept_out_of_search_results_whole():
    """Tried with the server program of wrangler 4.177.0: the rule matches https://<name>.<account>.workers.dev and not openhora.dev."""
    rules = cloudflare_rules((REPO / "cloudflare/_headers").read_text(encoding="utf-8"))
    assert [(p, h) for p, h in rules if not p.startswith("/")] == [("https://:version.:subdomain.workers.dev/*", {"x-robots-tag": "noindex"})]


def test_a_planted_difference_is_seen():
    text = (REPO / "cloudflare/_headers").read_text(encoding="utf-8")
    there = netlify_rules((REPO / "netlify.toml").read_text(encoding="utf-8"))
    wanted = {**sent(there, "/demo/"), **ADDED["/*"]}
    assert sent(cloudflare_rules(text), "/demo/") == wanted
    for changed in (text.replace("X-Robots-Tag: noindex", "X-Robots-Tag: none"), text.replace("/demo/*\n", "/demo/*\n  Referrer-Policy: same-origin\n"),
                    text.replace("img-src 'self' data:", "img-src *")):
        assert changed != text and sent(cloudflare_rules(changed), "/demo/") != wanted


def test_what_is_published_is_the_public_part_of_the_site_the_demo_and_the_headers(site):
    files = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    assert {"index.html", "404.html", "proof.html", "robots.txt", "sitemap.xml", "llms.txt", "_headers", "demo/index.html", "demo/demo/boot.js", "assets/js/site.js",
            "fonts/LICENSE-inter.txt", "fonts/inter-400.woff2"} <= files
    outside = {f for f in files if not f.startswith("demo/")}
    assert [f for f in outside if re.search(r"(^|/)(tests|tools|src)/|README|\.(py|mjs|md|toml)$", f)] == []
    tracked = subprocess.run(["git", "ls-files", "site"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split()
    left = {f[len("site/"):] for f in tracked} - outside
    assert left and all(re.match(r"(tests|tools|assets/css/src)/|README\.md$|fonts/README\.md$", f) for f in left), sorted(left)
    for name in outside - {"_headers"}:
        assert (site / name).read_bytes() == (REPO / "site" / name).read_bytes(), name


def test_no_page_and_no_style_names_a_file_that_is_left_out(site):
    named = re.compile(r"""(?:href|src|data-src|content)="(/[^"#?]*)|url\(["']?([^"')]+)""")
    for page in [*site.glob("*.html"), *site.glob("assets/css/*.css")]:
        for whole, relative in named.findall(page.read_text(encoding="utf-8")):
            if relative.startswith(("data:", "#", "%23")):
                continue
            path = site / whole.lstrip("/") if whole else (site / relative.lstrip("/") if relative.startswith("/") else page.parent / relative)
            assert path.is_file() or path.with_name(path.name + ".html").is_file() or (path / "index.html").is_file(), f"{page.name}: {whole or relative}"


def test_a_new_kind_of_name_or_a_link_is_refused_until_somebody_says_whether_it_is_public(tmp_path):
    (tmp_path / "index.html").write_text("x")
    (tmp_path / ".hidden").write_text("x")
    assert [p.as_posix() for p in build_site.public(tmp_path)] == ["index.html"]
    (tmp_path / "notes.md").write_text("x")
    with pytest.raises(ValueError, match="notes.md is of no kind"):
        build_site.public(tmp_path)
    (tmp_path / "notes.md").unlink()
    (tmp_path / "drafts").mkdir()
    with pytest.raises(ValueError, match="drafts is of no kind"):
        build_site.public(tmp_path)
    (tmp_path / "drafts").rmdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "key.txt").symlink_to(tmp_path / ".hidden")
    with pytest.raises(ValueError, match="is a link"):
        build_site.public(tmp_path)


def test_the_command_replaces_its_own_build_and_no_other_folder(tmp_path):
    run = lambda *more: subprocess.run([sys.executable, str(REPO / "scripts" / "build_site.py"), "--out", str(tmp_path / "out"), *more], capture_output=True, text=True)      # noqa: E731
    first = run()
    assert first.returncode == 0 and json.loads(first.stdout)["files"] > 100, first.stderr
    (tmp_path / "out" / "old.html").write_text("x")
    assert run().returncode == 1 and (tmp_path / "out" / "old.html").exists()
    assert run("--replace").returncode == 0 and not (tmp_path / "out" / "old.html").exists()
    (tmp_path / "out" / "_headers").unlink()
    assert run("--replace").returncode == 1 and (tmp_path / "out" / "index.html").exists(), "a folder that is not an earlier build is never removed"


def test_the_settings_publish_the_folder_that_is_built_and_no_program():
    text = (REPO / "wrangler.jsonc").read_text(encoding="utf-8")
    said = json.loads(re.sub(r"(?m)(^|\s)//.*$", "", text))
    assert "main" not in said, "files only: no code runs, so no limit of requests a day applies"
    assert said["assets"] == {"directory": "./site-dist", "html_handling": "auto-trailing-slash", "not_found_handling": "404-page"}
    assert "/site-dist/" in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    guide = (REPO / "site/README.md").read_text(encoding="utf-8")
    assert "python3 scripts/build_site.py --out site-dist --replace" in guide and f"`{said['name']}`" in guide
    assert re.search(r"npx --yes wrangler@\d+\.\d+\.\d+ deploy", guide), "the version of the tool is exact"
    watched = re.search(r"Include paths: `([^`]+)`", guide).group(1).split(", ")
    for changed in ("site/index.html", "interface/js/app/main.js", "scripts/build_site.py", "scripts/build_demo.py", "cloudflare/_headers", "wrangler.jsonc"):
        assert any(re.fullmatch(".*".join(map(re.escape, w.split("*"))), changed) for w in watched), changed
    for other in ("runtime/ops.py", "docs/inventory.md", "README.md", "scripts/validate.py"):
        assert not any(re.fullmatch(".*".join(map(re.escape, w.split("*"))), other) for w in watched), other
