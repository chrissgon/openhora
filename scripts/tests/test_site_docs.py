"""Offline tests of the Docs page of the website (site/docs.html): the page must be what site/tools/build_docs.py builds from docs/project-settings.md,
so nobody copies the guide by hand, and the page must be listed everywhere a page is listed (the menu of every page, the sitemap, llms.txt, the css build).
The planted cases use temporary copies; the real files are never edited. Nothing calls a model or the network.

If a test here fails on a real change, run (from the repository root):
  python3 site/tools/build_docs.py --write

Run: .venv/bin/python -m pytest scripts/tests/test_site_docs.py
"""
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "site" / "tools" / "build_docs.py"
SOURCE = REPO / "docs" / "project-settings.md"
PAGE = REPO / "site" / "docs.html"
FIX = "python3 site/tools/build_docs.py --write"
# the files the checks read; a change to one of them selects this test (scripts/select_tests.py names a test that holds the path in a string)
READ = ("docs/project-settings.md", "site/docs.html", "site/tools/build_docs.py", "site/sitemap.xml", "site/llms.txt", "site/tools/build_css.py", "site/assets/css/docs.css")


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=REPO)


def load():
    spec = importlib.util.spec_from_file_location("build_docs", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_file_the_checks_read_exists():
    assert [p for p in READ if not (REPO / p).is_file()] == []


def test_the_page_is_what_the_tool_builds_from_the_guide():
    r = run(TOOL, "--check")
    assert r.returncode == 0, f"site/docs.html is stale against docs/project-settings.md. Fix: {FIX}\n{r.stderr}"


def test_a_planted_change_of_the_guide_fails_the_check(tmp_path):
    src = tmp_path / "project-settings.md"
    src.write_text(SOURCE.read_text(encoding="utf-8").replace("## 4. Change the limits", "## 4. Change the limits again", 1), encoding="utf-8")
    r = run(TOOL, "--source", src, "--source-dir", REPO / "docs", "--check")
    assert r.returncode == 1
    assert "differs" in r.stderr and "build_docs.py --write" in r.stderr


def test_a_hand_edit_of_the_page_fails_the_check(tmp_path):
    page = tmp_path / "docs.html"
    page.write_text(PAGE.read_text(encoding="utf-8").replace("<h2", "<h2 data-x=\"1\"", 1), encoding="utf-8")
    r = run(TOOL, "--page", page, "--check")
    assert r.returncode == 1 and "differs" in r.stderr


def test_write_makes_the_check_pass_and_touches_only_the_block(tmp_path):
    page = tmp_path / "docs.html"
    original = PAGE.read_text(encoding="utf-8")
    page.write_text(re.sub(r"(<!-- docs:begin project-settings -->).*(<!-- docs:end project-settings -->)", r"\1\n\2", original, flags=re.S), encoding="utf-8")
    assert run(TOOL, "--page", page, "--check").returncode == 1
    assert run(TOOL, "--page", page, "--write").returncode == 0
    assert run(TOOL, "--page", page, "--check").returncode == 0
    assert page.read_text(encoding="utf-8") == original


def test_a_relative_link_to_a_missing_file_is_refused(tmp_path):
    src = tmp_path / "project-settings.md"
    src.write_text("# T\n\nSee [x](../no/such/file.md).\n", encoding="utf-8")
    r = run(TOOL, "--source", src, "--source-dir", REPO / "docs", "--check")
    assert r.returncode == 2 and "no/such/file.md" in r.stderr


def test_the_guide_has_no_construct_the_converter_does_not_know():
    # the converter refuses what it cannot render; the real guide must pass
    assert run(TOOL, "--stdout").returncode == 0


def test_the_converter_renders_the_markdown_of_the_guide():
    m = load()
    html = m.render("# Title\n\nA **bold** and `code <b>` and [a link](../runtime/README.md).\n\n1. one\n\n   ```sh\n   echo <x>\n   ```\n2. two\n\n| A | B |\n|---|---|\n| 1 | 2 |\n", REPO / "docs")
    assert '<h1 id="title">Title</h1>' in html
    assert "<strong>bold</strong>" in html and "<code>code &lt;b&gt;</code>" in html
    assert 'href="https://github.com/chrissgon/openhora/blob/main/runtime/README.md"' in html
    assert "<ol>" in html and html.count("<li>") == 2
    assert '<pre><code class="language-sh">echo &lt;x&gt;\n</code></pre>' in html
    assert "<th>A</th>" in html and "<td>2</td>" in html


def test_no_markup_of_the_guide_reaches_the_page_unescaped():
    m = load()
    assert "<script>" not in m.render("# T\n\n<script>alert(1)</script> `<i>`\n", REPO / "docs")


def pages():
    return sorted((REPO / "site").glob("*.html"))


def test_every_page_lists_docs_in_its_menu_and_its_footer():
    bad = []
    for p in pages():
        html = p.read_text(encoding="utf-8")
        links = re.findall(r'<li><a href="/docs"[^>]*>Docs</a></li>', html)
        if len(links) != 2:
            bad.append(f"{p.name}: {len(links)} Docs links (want 2: header and footer)")
    assert bad == []


def test_the_docs_page_marks_itself_current_and_no_other_page_does():
    for p in pages():
        html = p.read_text(encoding="utf-8")
        current = 'href="/docs" aria-current="page"' in html
        assert current == (p.name == "docs.html"), p.name


def test_the_page_is_in_the_sitemap_llms_txt_and_the_css_build():
    assert "<loc>https://openhora.dev/docs</loc>" in (REPO / "site" / "sitemap.xml").read_text(encoding="utf-8")
    assert "(https://openhora.dev/docs)" in (REPO / "site" / "llms.txt").read_text(encoding="utf-8")
    assert '"docs"' in (REPO / "site" / "tools" / "build_css.py").read_text(encoding="utf-8")


def test_the_page_states_its_canonical_url_and_its_title():
    html = PAGE.read_text(encoding="utf-8")
    assert '<link rel="canonical" href="https://openhora.dev/docs">' in html
    assert "<title>Docs · openhora</title>" in html
