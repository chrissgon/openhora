"""Tests of the files of the local interface (interface/): what the page's own files call and load, the rules they keep
about the token and the markup, and the vendored libraries' hashes. The files are static: nothing here starts a server
or a browser. The service's own rules are tested in test_service.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_files.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import standin_tree as st
from interface_css import css_paths, interface_css
# Every pinned hash of the test suite is in scripts/tests/pinned_hashes.json, with what it hashes and why it is pinned.
PINNED_HASHES = json.loads((Path(__file__).resolve().parents[2] / "scripts" / "tests" / "pinned_hashes.json").read_text(encoding="utf-8"))["pins"]

service = st.load("service")

INTERFACE = st.REPO / "interface"
VENDOR = INTERFACE / "vendor"
CLIENT = INTERFACE / "js" / "api.js"
SUFFIXES = (".html", ".css", ".js")
SCHEME = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")
LITERAL_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
# OH-3: the one colour literal of the stylesheets, the brand pair of the library's one primary token (light, then dark).
BRAND_PAIR = "light-dark(#6B4429, #C99A6E)"
BRAND_LINE = re.compile(r"^[ \t]*--pui-theme: " + re.escape(BRAND_PAIR) + r";[^\n]*$", re.M)
CLOSED_LINES = re.compile(r"^[ \t]*--wb-(?:(?:link|kind-doing): light-dark\(#[0-9A-F]{6}, #[0-9A-F]{6}\)|select(?:-halo)?: #[0-9A-F]{6});[^\n]*openhora only[^\n]*$", re.M)  # the design system's closed list


def own_files():
    """The page's own html, css and js files: everything under interface/ that is not vendored."""
    return sorted(p for p in INTERFACE.rglob("*") if p.is_file() and p.suffix in SUFFIXES and VENDOR not in p.parents)


def vendored_files():
    return sorted(p for p in VENDOR.rglob("*") if p.is_file() and p.suffix in SUFFIXES)


def rel(path: Path) -> str:
    return str(path.relative_to(st.REPO))


def inside_interface(target: Path) -> bool:
    root = os.path.realpath(INTERFACE)
    real = os.path.realpath(target)
    return real == root or real.startswith(root + os.sep)


def resolves(source: Path, reference: str) -> bool:
    """True when a relative reference from `source` names an existing file inside interface/."""
    path = reference.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return True  # a hash link to the same page
    target = (source.parent / path)
    return inside_interface(target) and target.is_file()


def call_text(source: str, start: int) -> str:
    """The text of the call whose opening parenthesis is at `start`, up to its matching closing one."""
    depth = 0
    for i in range(start, len(source)):
        if source[i] == "(":
            depth += 1
        elif source[i] == ")":
            depth -= 1
            if depth == 0:
                return source[start:i + 1]
    return source[start:]


# --- the client and the service's routes -------------------------------------------------------------------------------


def client_calls():
    """Every call `send("<METHOD>", <path>, ...)` of the client: [(method, path template, whole call text)]."""
    source = CLIENT.read_text(encoding="utf-8")
    out = []
    for found in re.finditer(r'\bsend\(\s*"(GET|POST)"\s*,\s*(["`])([^"`]*)\2', source):
        out.append((found.group(1), found.group(3), call_text(source, source.index("(", found.start()))))
    return source, out


def shape(path: str) -> tuple:
    """A path as its segments, each parameter (`{p}` of a route, `${...}` of the client) as a star."""
    return tuple("*" if re.fullmatch(r"\{\w+\}|\$\{.*\}", part) else part for part in path.split("/"))


GAP_MARK = re.compile(r"^// A route the service does not have yet: (G-\d+)(?: \(.*\))?\.$", re.M)


def gap_functions(source: str) -> dict:
    """The client's functions marked as a route the service does not have yet: {name: (gap id, method, path template)}. The mark is the comment line
    right above the function's doc comment (the mock rule of api.js)."""
    out = {}
    for mark in GAP_MARK.finditer(source):
        rest = source[mark.end():]
        found = re.match(r"\s*/\*\*.*?\*/\s*export function (\w+)\(", rest, re.S)
        assert found, f"the mark {mark.group(0)!r} is not right above a function's doc comment"
        body = rest[found.end():rest.find("\n}\n", found.end())]
        call = re.search(r'\bsend\(\s*"(GET|POST)"\s*,\s*(["`])([^"`]*)\2', body)
        assert call, f"{found.group(1)} sends no request"
        out[found.group(1)] = (mark.group(1), call.group(1), call.group(3))
    return out


def test_every_route_the_interface_files_call_is_a_route_of_the_service():
    # every call but those of the functions marked as a route the service does not have yet (their own test: test_interface_mocks.py, which also
    # checks that no marked function names a route the service has, so a gap that lands loses its mark)
    source, calls = client_calls()
    gaps = {(method, template) for _gap, method, template in gap_functions(source).values()}
    calls = [c for c in calls if (c[0], c[1]) not in gaps]
    prefix = re.search(r'const PREFIX = "([^"]+)"', source)
    assert prefix and prefix.group(1) == service.PREFIX, "the client's prefix is the service's"
    assert len(calls) >= 20, "the client's calls were not found: did the form of `send(...)` change?"
    routes = [(r["method"], shape(r["pattern"]), r) for r in service.ROUTES]
    seen = set()
    for method, template, text in calls:
        found = [r for m, s, r in routes if m == method and s == shape(template)]
        assert found, f"api.js calls {method} {template}, which is not a route of the service"
        route = found[0]
        seen.add((method, route["pattern"]))
        if re.search(r"\bquery\s*:", text):
            assert method == "GET" and not route["own"] and route["take"] != (), \
                f"api.js sends a query to {method} {template}, a route that takes none"
        for part in re.findall(r"\$\{([^}]*)\}", template):
            assert re.fullmatch(r"enc\(\w+\)", part), f"a path part of {template} is not encoded with enc(): {part}"
    assert ("GET", "/projects") in seen and ("GET", "/jobs/{id}") in seen, "the project list and the job route are called"


def test_the_client_sends_the_token_only_as_a_bearer_header_and_a_post_as_json():
    source = CLIENT.read_text(encoding="utf-8")
    assert "`Bearer ${token}`" in source and '"Content-Type"] = "application/json"' in source
    assert 'credentials: "omit"' in source and 'cache: "no-store"' in source
    assert not re.search(r"\btoken\b[^\n]*(?:url|query)\b", source.replace("const token = getToken();", "")), \
        "the token is not put in the url or the query"
    for name in ("token.js", "api.js"):
        assert "console." not in (INTERFACE / "js" / name).read_text(encoding="utf-8"), f"{name} logs nothing"


# --- nothing from another host -----------------------------------------------------------------------------------------


def references(path: Path, text: str):
    """What a file of the page loads or links: [(kind, reference)]."""
    out = []
    if path.suffix == ".html":
        out += [("html attribute", m.group(2)) for m in re.finditer(r'\b(src|href|action|poster|data)\s*=\s*"([^"]*)"', text)]
        out += [("html attribute", m.group(2)) for m in re.finditer(r"\b(src|href|action|poster|data)\s*=\s*'([^']*)'", text)]
        for block in re.findall(r'<script[^>]*type\s*=\s*"importmap"[^>]*>(.*?)</script>', text, re.S):
            imports = json.loads(block).get("imports", {})
            out += [("import map entry", v) for v in imports.values()]
    if path.suffix == ".css":
        out += [("css import", m.group(1)) for m in re.finditer(r'@import\s+(?:url\()?\s*["\']?([^"\')\s;]+)', text)]
        out += [("css url", m.group(1)) for m in re.finditer(r'url\(\s*["\']?([^"\')]+)', text)]
    if path.suffix == ".js":
        # an import statement never follows a hyphen: the operation name "source-import" in a string (permissions.js) is not one
        out += [("js import", m.group(1)) for m in re.finditer(r'(?<!-)\bimport\s*(?:[^"\';()]*?\sfrom\s*)?["\']([^"\']+)["\']', text)]
        out += [("js export from", m.group(1)) for m in re.finditer(r'\bexport\s[^"\';]*?\sfrom\s*["\']([^"\']+)["\']', text)]
        out += [("js dynamic import", m.group(1)) for m in re.finditer(r'\bimport\(\s*["\']([^"\']+)["\']', text)]
        out += [("js fetch", m.group(1)) for m in re.finditer(r'\bfetch\(\s*["\'`]([^"\'`]+)', text)]
        out += [("js worker or socket", m.group(1)) for m in re.finditer(r'\bnew\s+(?:WebSocket|EventSource)\(\s*["\'`]([^"\'`]+)', text)]
        # a Worker's path is read from the document (index.html, at the root of the interface and of the board copy), not from the module that names it (R2-m6)
        out += [("js worker", m.group(1)) for m in re.finditer(r'\bnew\s+(?:Worker|SharedWorker)\(\s*["\'`]([^"\'`]+)', text)]
    return out


def test_the_interface_files_load_nothing_from_another_host():
    files = own_files()
    assert {p.name for p in files} >= {"index.html", "base.css", "longform.css", "blocks.css", "screens.css", "main.js", "routes.js", "api.js"}, "the page's files are there"
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://|(?<![:\w])//[A-Za-z0-9.-]+\.[A-Za-z]", text), \
            f"{rel(path)} names a host: the page's own files load nothing from another host"
        for kind, reference in references(path, text):
            assert not SCHEME.match(reference), f"{rel(path)}: {kind} {reference!r} is not a relative path"
            if kind in ("js import", "js export from", "js dynamic import"):
                assert reference.startswith(("./", "../")), f"{rel(path)}: {kind} {reference!r} is a bare name (no import map is possible)"
                assert resolves(path, reference), f"{rel(path)}: {kind} {reference!r} is not a file inside interface/"
            elif kind == "js worker":
                assert reference.startswith("./"), f"{rel(path)}: {kind} {reference!r} is not a path from the document"
                assert resolves(INTERFACE / "index.html", reference), f"{rel(path)}: {kind} {reference!r} is not a file inside interface/, read from index.html's folder"
            elif kind == "js fetch":
                assert reference.startswith(("/api/", "./", "../")) or reference == "/api", f"{rel(path)}: fetch of {reference!r}"
            elif kind in ("html attribute", "css import", "css url", "import map entry"):
                assert resolves(path, reference), f"{rel(path)}: {kind} {reference!r} is not a file inside interface/"
    # The vendored libraries are not read line by line (they are not ours), but they must not load a script or fetch
    # from another host, and what they import by a path stays in their folder.
    other_host = re.compile(r"""<script[^>]*\ssrc\s*=\s*["']?(?:https?:)?//|\bfetch\(\s*["'`](?:https?:)?//|\bnew\s+(?:Worker|WebSocket|EventSource)\(\s*["'`](?:https?:|wss?:)?//|@import\s+(?:url\()?\s*["']?(?:https?:)?//""")
    for path in vendored_files():
        text = path.read_text(encoding="utf-8")
        assert not other_host.search(text), f"{rel(path)} loads from another host"
        for match in re.finditer(r"^import\s[^\n]*?from\s*['\"]([^'\"]+)['\"]", text, re.M):
            assert match.group(1).startswith("./") and resolves(path, match.group(1)), f"{rel(path)} imports {match.group(1)}"


# --- the vendored files and their hashes -------------------------------------------------------------------------------

ROW = re.compile(r"^\| `([^`]+)` \| (\d+) \| `([0-9a-f]{64})` \|$", re.M)


def vendored_folders():
    return sorted(p for p in VENDOR.iterdir() if p.is_dir())


def test_the_vendored_files_match_the_hashes_their_readmes_record():
    folders = vendored_folders()
    assert len(folders) >= 2, "two libraries are vendored, each in a folder of its own"
    for folder in folders:
        readme = folder / "README.md"
        assert readme.is_file(), f"{rel(folder)} has no README.md"
        text = readme.read_text(encoding="utf-8")
        if folder.name == "fonts":      # C-13: the brand typefaces; each family has its own version in the table, and the licence is the SIL OFL 1.1
            assert re.search(r"^- Package: ", text, re.M) and re.search(r"^- Licence: SIL OFL 1\.1", text, re.M), f"{rel(readme)} says its source and licence"
        else:
            assert re.search(r"^- Package: ", text, re.M) and re.search(r"^- Version: \*\*[0-9][^*]*\*\*", text, re.M) \
                and re.search(r"^- Licence: MIT", text, re.M), f"{rel(readme)} says its package, exact version and licence"
        rows = ROW.findall(text)
        assert rows, f"{rel(readme)} records no hash"
        recorded = {name: (int(size), digest) for name, size, digest in rows}
        assert len(recorded) == len(rows), f"{rel(readme)} lists a file twice"
        present = {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()} - {"README.md"}
        assert present == set(recorded), \
            f"{rel(folder)}: files without a recorded hash {sorted(present - set(recorded))}, hashes without a file {sorted(set(recorded) - present)}"
        for name, (size, digest) in recorded.items():
            data = (folder / name).read_bytes()
            assert len(data) == size, f"{rel(folder / name)} has {len(data)} bytes; its README records {size}"
            assert hashlib.sha256(data).hexdigest() == digest, f"{rel(folder / name)} is not the file its README records"
        assert any(name.upper().startswith("LICENSE") for name in recorded), f"{rel(folder)} holds the licence text"


# --- the page's markup and the token -----------------------------------------------------------------------------------

FORBIDDEN_IN_MODULES = (
    (r"\blocalStorage\b", "localStorage"), (r"\bdocument\.cookie\b", "document.cookie"), (r"\binnerHTML\b", "innerHTML"),
    (r"\bouterHTML\b", "outerHTML"), (r"\binsertAdjacentHTML\b", "insertAdjacentHTML"), (r"\bdocument\.write", "document.write"),
    (r"\bnew\s+Function\b", "new Function"), (r"[?&]token\b", "a token in a query"),
    (r"\beval\s*\(", "eval("),  # security-scan: allow dynamic-eval -- a pattern that forbids a call of the page's modules; nothing runs it
    (r"\btoken=", "token= in a url"), (r"""setAttribute\(\s*["']style["']""", "an inline style"), (r"\.cssText\b", "cssText"),
    (r"\bindexedDB\b", "indexedDB"),
)

# The modules that may touch sessionStorage: the token's (js/token.js) and the five preferences' (js/app/prefs.js, world-layout NFR-9).
PREFS = INTERFACE / "js" / "app" / "prefs.js"
TOKEN = INTERFACE / "js" / "token.js"
SESSION_STORAGE_MODULES = {TOKEN, PREFS}
PREF_KEYS = ("openhora.pref.mode", "openhora.pref.bubbles", "openhora.pref.daylight", "openhora.pref.sound", "openhora.pref.seasons")
TOKEN_KEY = "openhora.token"      # world-layout NFR-9 (the plan's D-6): the token's one key, from the switch on
OLD_TOKEN_KEY = "workbench.session.credential"   # the old page's key: never read again (Q-53, no legacy)


def test_the_page_sets_no_inline_script_and_no_token_in_a_url_or_storage_other_than_session():
    html = (INTERFACE / "index.html").read_text(encoding="utf-8")
    for tag in re.findall(r"<script\b[^>]*>", html):
        assert re.search(r'\ssrc\s*=\s*"\./', tag), f"index.html has a script with no relative src (an inline script is refused by the policy): {tag}"
    for block in re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.S):
        assert not block.strip(), "index.html has inline script text"
    assert not re.search(r"<style\b|\sstyle\s*=|\son[a-z]+\s*=", html), "index.html has an inline style or an event attribute"
    for path in own_files():
        if path.suffix != ".js":
            continue
        text = path.read_text(encoding="utf-8")
        for pattern, name in FORBIDDEN_IN_MODULES:
            assert not re.search(pattern, text), f"{rel(path)} uses {name}"
        if path not in SESSION_STORAGE_MODULES:
            assert "sessionStorage" not in text, f"{rel(path)}: only the token module and the preferences module touch sessionStorage"
        assert OLD_TOKEN_KEY not in text, f"{rel(path)} names the old page's token key: the token lives under {TOKEN_KEY} only (D-6)"
    token = TOKEN.read_text(encoding="utf-8")
    assert "sessionStorage" in token and "document.cookie" not in token
    keys = re.findall(r"""["'`](openhora\.[^"'`]*|workbench\.[^"'`]*)["'`]""", token)
    assert keys == [TOKEN_KEY], f"{rel(TOKEN)} names the keys {keys}; NFR-9 gives the token the one key {TOKEN_KEY}"
    assert re.search(r'^const KEY = "openhora\.token";', token, re.M), "the token module reaches sessionStorage through its one constant"
    # NFR-9: besides the token, sessionStorage holds the five preferences of the settings popover, each under its own `openhora.pref.` key, and
    # js/app/prefs.js is the one module that writes them. It names no other key, reads and writes only through its table of keys, and never the token.
    prefs = PREFS.read_text(encoding="utf-8")
    keys = re.findall(r"""["'`](openhora\.[^"'`]*|workbench\.[^"'`]*)["'`]""", prefs)
    assert sorted(set(keys)) == sorted(PREF_KEYS) and all(key.startswith("openhora.pref.") for key in keys), \
        f"{rel(PREFS)} names the keys {sorted(set(keys))}; NFR-9 allows it the five openhora.pref. keys only"
    calls = re.findall(r"\.(?:getItem|setItem|removeItem|key)\(\s*([^,)]*)", prefs)
    assert calls and all(re.fullmatch(r"KEYS(?:\.\w+|\[\w+\])", arg.strip()) for arg in calls), \
        f"{rel(PREFS)} reaches sessionStorage only through its table of keys: {calls}"
    assert not re.search(r"\bclear\(\)|token\.js|getToken|setToken|clearToken", re.sub(r"^\s*//.*$", "", prefs, flags=re.M)), \
        f"{rel(PREFS)} never clears the storage and never touches the token"
    # Text of the service is put in the page as text: the builder never takes markup, and refuses a style or an event attribute.
    dom = (INTERFACE / "js" / "dom.js").read_text(encoding="utf-8")
    assert "textContent" in dom and "FORBIDDEN" in dom


# The old page's files, deleted at the switch (X-1, the plan's section 7.1): none of them may come back beside the new page.
OLD_PAGE = ("js/main.js", "js/router.js", "js/data.js", "js/model.js", "js/floor-model.js", "js/world-model.js", "js/seats.js", "js/swipe.js", "js/three.js",
            "js/mode.js", "js/language.js", "js/owl-words.js", "js/views", "js/floor", "js/scene", "css/frame.css", "css/token.css", "css/city.css",
            "css/building.css", "css/floor.css", "css/lobby.css", "css/control.css", "css/office.css", "scene.css", "vendor/three", "app.html")


def test_the_page_is_one_policy_safe_html_document_with_the_library_and_its_own_modules():
    html = (INTERFACE / "index.html").read_text(encoding="utf-8")
    assert 'name="viewport"' in html and "<title>" in html
    assert re.search(r'href="\./vendor/[a-z]+/[a-z]+\.css"', html)
    scripts = re.findall(r"<script\b[^>]*\ssrc=\"([^\"]+)\"", html)
    assert scripts == ["./js/app/main.js"], f"the page loads one module, the new page's shell (the switch, X-1): {scripts}"
    assert '<div id="app"' in html, "the shell starts on the page's own element"
    assert not (INTERFACE / "package.json").exists() and not (INTERFACE / "node_modules").exists(), "no build step, no package"
    linked = [path.name for path in css_paths()]
    assert linked == ["base.css", "longform.css", "blocks.css", "screens.css"], \
        "the page's stylesheets are linked in the cascade's order: the shared one, the long-form modules' rules, then the blocks' and the screens'"
    assert sorted(path.name for path in (INTERFACE / "css").glob("*.css")) == sorted(linked), "every stylesheet of interface/css is linked, and nothing else is there"
    assert re.findall(r'<link rel="stylesheet" href="([^"]+)">', html)[-1] == "./css/screens.css", "the screens' stylesheet is the page's last"
    assert not (INTERFACE / "style.css").exists(), "the one stylesheet was split by screen: no file of that name is left behind"
    left = [name for name in OLD_PAGE if (INTERFACE / name).exists()]
    assert left == [], f"the old page's files are deleted at the switch: {left}"
    css = interface_css()
    assert "prefers-reduced-motion" in css and "16px" in css
    assert not LITERAL_COLOUR.search(CLOSED_LINES.sub("", BRAND_LINE.sub("", css))), "the stylesheets set no colour of their own but the brand pair and the closed list"


# --- what the page calls, who sends a write, and when it reads -------------------------------------------------------------------


# The writes of the client are derived from api.js itself (B-1, the plan's D-3 and R3-06): every exported function whose body sends a POST. A POST that
# only reads goes on this list, with its reason, and only the page-switch package that adds that function adds it here.
POST_READS: dict[str, str] = {}
# Today's writes the guard named by hand before it was derived (16), and the 10 POST functions of G-3 that A-4 added (test_interface_app_client.py):
# the derived set must hold every one of them.
KNOWN_WRITES = {"answer", "release", "approve", "reject", "request", "route", "cancel", "retry", "handOver", "verdict", "setMode", "setModel", "giveConsent",
                "say", "sync", "dispatch"}
G3_WRITES = {"profileSet", "profileAccept", "profileReject", "sourceAdd", "sourceImport", "sourceRefresh", "sourceDescribe", "remind", "reminderForget",
             "reminderRestore"}
MOUNTS = INTERFACE / "js" / "app" / "mount"
LONGFORM = INTERFACE / "js" / "longform"


def client_writes() -> set[str]:
    """The names of the client's exported functions whose body calls `send("POST"`, less the POSTs that only read (POST_READS)."""
    source = CLIENT.read_text(encoding="utf-8")
    out = set()
    for part in re.split(r"(?m)^(?=export )", source):
        found = re.match(r"export (?:async )?function (\w+)", part)
        if found and re.search(r'\bsend\(\s*"POST"', part):
            out.add(found.group(1))
    return out - set(POST_READS)


def may_write(path: Path) -> bool:
    """The files that may send a write of the client (D-3): the new page's mounts and the kept long-form modules (the client their environment hands them)."""
    return path.parent == MOUNTS or path.parent == LONGFORM


def test_every_client_function_the_page_names_exists_and_only_the_mounts_and_the_long_forms_write():
    exported = set(re.findall(r"^export (?:async )?function (\w+)", CLIENT.read_text(encoding="utf-8"), re.M))
    writes = client_writes()
    assert KNOWN_WRITES <= writes and G3_WRITES <= writes, f"the derived writes miss {sorted((KNOWN_WRITES | G3_WRITES) - writes)}"
    assert set(POST_READS) <= exported and all(reason.strip() for reason in POST_READS.values()), "every POST that only reads is a function of api.js, with its reason"
    named: dict[str, set[str]] = {}
    outside: dict[str, set[str]] = {}
    for path in own_files():
        if path.suffix != ".js" or path == CLIENT:
            continue
        # every name read off a client, called or passed as a value (`reads.use(key, api.projects)`), in the code without its comments
        for name in re.findall(r"\bapi\.(\w+)\b", strip_js(path.read_text(encoding="utf-8"))):
            named.setdefault(name, set()).add(rel(path))
            if not may_write(path):
                outside.setdefault(name, set()).add(rel(path))
    assert {"projects", "pending", "versions", "status", "agents", "costs", "approve", "say"} <= set(named), "the page reads its chrome's answers and sends the card's and the team's writes"
    for name, files in named.items():
        assert name in exported or name in ("onAuthFailure", "onWrite"), f"{sorted(files)} name api.{name}, which api.js does not export"
    wrong = {name: sorted(files) for name, files in outside.items() if name in writes}
    assert not wrong, f"only js/app/mount/*.js and js/longform/*.js send a write of the client (D-3): {wrong}"


def test_no_module_takes_a_write_out_of_the_client_by_name_by_destructuring_or_by_a_computed_name():
    # The rule above reads `api.<name>`; a write imported by name, destructured, taken as a value or picked by a computed name would escape it.
    writes = client_writes()
    for path in own_files():
        if path.suffix != ".js" or path == CLIENT:
            continue
        raw = path.read_text(encoding="utf-8")
        for names in re.findall(r"import\s*\{([^}]*)\}\s*from\s*[\"'][./]*api\.js[\"']", raw):
            assert not ({n.strip().split(" as ")[0] for n in names.split(",")} & writes), f"{rel(path)} imports a write of the client by name"
        if may_write(path):
            continue
        text = strip_js(raw)
        for names in re.findall(r"(?:const|let|var)\s*\{([^}]*)\}\s*=\s*(?:\w+\.)?api\b", text):
            assert not ({n.strip().split(":")[0].strip() for n in names.split(",")} & writes), f"{rel(path)} destructures a write out of the client"
        assert not re.search(r"\bapi\s*\[", text), f"{rel(path)} picks an operation of the client by a computed name"


def test_the_page_is_kept_current_by_the_watcher_and_asks_nothing_while_hidden():
    # The watcher (watch.js, tested with a fake clock in test_interface_watch.py) reads the change signal every second while the document is visible;
    # the page's read cache (js/app/reads.js) builds it over its signal and its reload, and the shell gives it the document's visibility and the timers.
    main = (INTERFACE / "js" / "app" / "main.js").read_text(encoding="utf-8")
    reads = (INTERFACE / "js" / "app" / "reads.js").read_text(encoding="utf-8")
    assert 'import { coalesce, createWatcher } from "../watch.js";' in reads and "createWatcher({ ...timers, read: signal, reload })" in reads
    assert re.search(r"hidden: \(\) => Boolean\(doc\.hidden\)", main), "the watcher is told whether the document is hidden"
    assert 'doc.addEventListener("visibilitychange", onVisibility)' in main and "watcher.visibilityChanged()" in main
    assert 'api.onWrite(() => { if (reads) reads.reload("write"); });' in main, "any write the page sends is answered by a reload at once"
    watch = (INTERFACE / "js" / "watch.js").read_text(encoding="utf-8")
    assert "setInterval" not in watch and not re.search(r"\bfetch\(|import .* from \"\./(api|app)", watch), "the watcher reads and keeps time only through what it is given"
    assert "const EVERY_MS = 1000;" in watch and "const SAFETY_MS = 30000;" in watch


def test_no_module_polls_on_its_own():
    # The one clock of the page is the watcher's. The time-lapse's player runs its own clock while a replay plays, over the replay it already read:
    # the interval's body reads nothing from the service.
    for path in sorted((INTERFACE / "js").rglob("*.js")):
        text = path.read_text(encoding="utf-8")
        if path == MOUNTS / "replay.js":
            body = text[text.index("setInterval("):]
            body = body[:body.index("}, replays.TICK_MS);")]
            assert not re.search(r"\bapi\.|\breads\.|\bfetch\(", body), "the replay's clock advances the replay it holds and reads nothing"
            continue
        assert "setInterval" not in strip_js(text), f"{rel(path)} keeps a timer of its own: the page reads through the watcher"


def test_the_modules_keep_no_state_in_a_global_and_the_token_stays_in_the_token_module():
    # the token module, the client (which reads it), the shell (which checks it and forgets it), the entry gate's mount (which keeps the token the person
    # pastes, B-1) and the demo's boot module (the fictional token of the demo copy, which has no service; R4-D1)
    allowed = {"interface/js/token.js", "interface/js/api.js", "interface/js/app/main.js", "interface/js/app/mount/entry.js", "interface/demo/boot.js"}
    for path in own_files():
        if path.suffix != ".js":
            continue
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\bwindow\.__|\bglobalThis\.\w+\s*=", text), f"{rel(path)} keeps state in a global"
        if rel(path) not in allowed:
            assert not re.search(r"\b(?:getToken|setToken|clearToken)\(", strip_js(text)), f"{rel(path)} touches the token"


def string_literals(source: str) -> list[str]:
    """The text of every string and template literal of a module, its comments left out (a template's `${}` parts are dropped)."""
    out: list[str] = []
    i, n = 0, len(source)
    while i < n:
        if source.startswith("//", i):
            i = source.find("\n", i)
            i = n if i < 0 else i
        elif source.startswith("/*", i):
            i = source.find("*/", i)
            i = n if i < 0 else i + 2
        elif source[i] in "\"'`":
            quote, j, text = source[i], i + 1, []
            while j < n and source[j] != quote:
                if source[j] == "\\":
                    text.append(source[j:j + 2])
                    j += 2
                elif quote == "`" and source.startswith("${", j):
                    depth, j = 1, j + 2
                    while j < n and depth:
                        depth += {"{": 1, "}": -1}.get(source[j], 0)
                        j += 1
                    text.append("${}")
                else:
                    text.append(source[j])
                    j += 1
            out.append("".join(text))
            i = j + 1
        else:
            i += 1
    return out


def test_every_hash_the_app_links_to_is_built_by_the_route_module():
    # js/app/routes.js is the one place that writes a hash of the page (world-layout REQ-18, the plan's section 2.1): no other module of js/app/ spells
    # one, so that every link the app draws is a form `routes.parse` reads back (test_interface_app_routes.py checks the round trip).
    routes = INTERFACE / "js" / "app" / "routes.js"
    assert string_literals('const a = "#/p"; // "#/x"\n/* "#/y" */ const b = `#/p/${id}/agent`;') == ["#/p", "#/p/${}/agent"]
    for path in sorted((INTERFACE / "js" / "app").rglob("*.js")):
        if path == routes:
            continue
        spelled = [text for text in string_literals(path.read_text(encoding="utf-8")) if text.startswith("#/") or "#/" in text]
        assert spelled == [], f"{rel(path)} spells a hash of the page instead of building it with routes.js: {spelled}"


# The exact-content guards of the new page's approvals, one file per approval path (the plan's section 7.3), each owned by its C package. The switch
# only checks that every one is there; what each pins is in the file.
APPROVAL_GUARDS = ("test_interface_app_approvals_card.py", "test_interface_app_approvals_consent.py", "test_interface_app_approvals_profile.py",
                   "test_interface_app_approvals_longform.py")


def test_every_exact_content_guard_of_the_new_pages_approvals_is_there():
    tests = Path(__file__).resolve().parent
    missing = [name for name in APPROVAL_GUARDS if not (tests / name).is_file()]
    assert missing == [], f"an approval path of the page lost its exact-content guard: {missing}"
    for name in APPROVAL_GUARDS:
        assert re.search(r"^def test_", (tests / name).read_text(encoding="utf-8"), re.M), f"{name} holds no test"


# --- a function that is called must be declared, imported or global (WP-9.15a: the Floor's Close called a function a refactor had deleted) ---

# The globals a page module may call without declaring them: the language's, the browser's. A name that is not here and not declared in
# the file is a call to nothing.
KNOWN_GLOBALS = frozenset("""
Array Boolean Date Error Event Map Number Object Promise RangeError RegExp Set String Symbol TypeError Uint8Array Float32Array Float64Array
Uint16Array Uint32Array Int32Array Int8Array Uint8ClampedArray ImageData ArrayBuffer WeakMap WeakSet BigInt Intl JSON Math Reflect Proxy
AbortController CustomEvent Response KeyboardEvent MouseEvent MutationObserver ResizeObserver IntersectionObserver URL URLSearchParams Image TextEncoder TextDecoder
fetch setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame requestIdleCallback queueMicrotask structuredClone
parseInt parseFloat isNaN isFinite encodeURIComponent decodeURIComponent atob btoa getComputedStyle matchMedia
if for while switch catch function async return typeof await new import super delete void yield do else DOMException
""".split())

_CALL = re.compile(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(")
_WORD = re.compile(r"(?<![\w$])([A-Za-z_$][\w$]*)(?![\w$])")


def strip_js(source: str) -> str:
    """The code of a module with its comments removed, its strings and regular expressions emptied, and each template literal reduced to the
    code of its `${}` parts: what is left is only what can name something."""
    out: list[str] = []
    i, n = 0, len(source)

    def scan_template(at: int) -> int:
        nonlocal out
        at += 1
        while at < n and source[at] != "`":
            if source[at] == "\\":
                at += 2
            elif source.startswith("${", at):
                depth, start = 1, at + 2
                at = start
                while at < n and depth:
                    depth += {"{": 1, "}": -1}.get(source[at], 0)
                    at += 1
                out.append(" (" + strip_js(source[start:at - 1]) + ") ")
            else:
                at += 1
        return at + 1

    while i < n:
        c = source[i]
        if source.startswith("//", i):
            i = source.find("\n", i)
            i = n if i < 0 else i
        elif source.startswith("/*", i):
            i = source.find("*/", i)
            i = n if i < 0 else i + 2
        elif c in "\"'":
            j = i + 1
            while j < n and source[j] != c:
                j += 2 if source[j] == "\\" else 1
            out.append('""')
            i = j + 1
        elif c == "`":
            i = scan_template(i)
        elif c == "/" and re.search(r"[(,=:\[!&|?{};]\s*$|^\s*$|\breturn\s*$", "".join(out)[-40:]):
            j, in_class = i + 1, False
            while j < n and (source[j] != "/" or in_class):
                if source[j] == "\\":
                    j += 1
                elif source[j] == "[":
                    in_class = True
                elif source[j] == "]":
                    in_class = False
                j += 1
            out.append("/r/")
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def undeclared_calls(source: str) -> list[str]:
    """Names that the module calls and never mentions otherwise (not declared, imported, a parameter, a property or a known global)."""
    code = strip_js(source)
    calls, others = set(), set()
    for match in _WORD.finditer(code):
        name, start = match.group(1), match.start(1)
        before = code[:start].rstrip()
        if before.endswith(".") or before.endswith("..."):
            if before.endswith("...") and not code[match.end():].lstrip().startswith("("):
                others.add(name)
            continue
        after = code[match.end():]
        if after.lstrip().startswith("(") and not before.endswith(("function", "function*", "get", "set")):
            depth, k = 0, match.end() + len(after) - len(after.lstrip())
            while k < len(code):
                depth += {"(": 1, ")": -1}.get(code[k], 0)
                k += 1
                if depth == 0:
                    break
            if code[k:].lstrip().startswith("{"):      # a definition: method shorthand, `if (...) {`, `for (...) {`
                others.add(name)
            else:
                calls.add(name)
        else:
            others.add(name)
    return sorted(calls - others - KNOWN_GLOBALS)


def test_the_scan_for_calls_to_nothing_finds_one_and_passes_what_is_declared():
    bad = 'import { a } from "./a.js";\nconst viewer = createViewer({ onClose: () => closeViewer() });\n'
    assert undeclared_calls(bad) == ["closeViewer", "createViewer"]
    good = '''import { createViewer } from "./v.js";
function closeViewer() { go(); }
const go = () => {};
export function make({ onClose }, items) {
  const text = `${items.map((x) => fmt(x)).join(",")} and ${onClose()}`;
  for (const item of items) { if (item) { run(item); } }
  return { start() { setTimeout(run, 0); }, run(x) { return /["']\\//.test(x); } };
  function fmt(x) { return String(x); }
  function run(x) { return x; }
}
const viewer = createViewer({ onClose: () => closeViewer() });
'''
    assert undeclared_calls(good) == []


def test_no_module_of_the_page_calls_a_function_it_does_not_declare_import_or_get_from_the_browser():
    found = {rel(path): names for path in own_files() if path.suffix == ".js" for names in [undeclared_calls(path.read_text(encoding="utf-8"))] if names}
    assert found == {}, f"called and never declared, imported or known as a global: {found}"


# --- OH-3: the brand colour, the favicon, the mark and the product's name --------------------------------------------------------

FAVICON = INTERFACE / "favicon.svg"
MARK = INTERFACE / "brand" / "openhora-mark.svg"
# The first path of each drawing, and the hash of the file as the page ships it (the maintainer's drawing with its provenance
# metadata block removed and nothing else changed). A new drawing changes these two lines on purpose (their values are in scripts/tests/pinned_hashes.json).
FAVICON_FIRST_PATH = "M40 76 Q26 40 34 16 Q62 30 80 52Z"
FAVICON_SHA256 = PINNED_HASHES["interface_favicon_svg"]
MARK_FIRST_PATH = "M44 70 Q30 40 36 22 Q60 34 74 50Z"
MARK_SHA256 = PINNED_HASHES["interface_mark_svg"]


def test_the_brand_pair_is_the_one_primary_token_and_is_set_once_at_root():
    css = interface_css()
    lines = BRAND_LINE.findall(css)
    assert len(lines) == 1, "the brand pair is set on one line"
    assert re.findall(r"--pui-theme\s*:[^;]*;", css) == [f"--pui-theme: {BRAND_PAIR};"], "the primary token is declared once, with the pair, light then dark"
    root = re.search(r"^:root \{\n(.*?)^\}", css, re.S | re.M)
    assert root and lines[0].strip() in root.group(1), "the pair is set in the :root block, beside the other tokens"
    assert not re.search(r"--pui-(?!theme\b|radius\b)[a-z-]+\s*:", root.group(1)), "no other token of the library is set at :root by the page but the radius (R-12: 0.625 rem)"
    assert re.search(r"--pui-radius: 0\.625rem;", root.group(1)), "R-12: the corners are 0.625 rem (10 px)"
    comment = css[:css.index(lines[0].strip())].rsplit("/*", 1)[-1]
    assert "brand" in comment.lower() and "*/" in comment, "a comment above the line names it the brand pair"
    colours = LITERAL_COLOUR.findall(css)
    assert sorted(colours) == sorted(["#6B4429", "#C99A6E", "#1A56C4", "#A8C7FA", "#0092CD", "#07B6F0", "#1D3FA0", "#FFFFFF"]), f"the brand pair and the closed list are the only colour literals: {colours}"
    assert len(CLOSED_LINES.findall(css)) == 4, "the link, the doing kind, and the selection blue with its halo"
    # the old scene's owl modules (scene/owl.js, views/token-owl.js), the one exception to this, are deleted with the old page (X-1)
    for path in sorted((INTERFACE / "js").rglob("*.js")):
        assert not re.search(r"6B4429|C99A6E", path.read_text(encoding="utf-8"), re.I), f"{rel(path)} holds a copy of the brand colour: it reads the token"


def svg_text_without_namespaces(path: Path) -> str:
    return re.sub(r'\sxmlns(?::\w+)?="[^"]*"', "", path.read_text(encoding="utf-8"))


def first_path(path: Path) -> str:
    root = ET.parse(path).getroot()
    found = next(e for e in root.iter() if e.tag.endswith("}path") or e.tag == "path")
    return found.attrib["d"]


def test_the_favicon_is_the_simplified_mark_and_the_two_drawings_carry_nothing_but_drawing():
    assert first_path(FAVICON) == FAVICON_FIRST_PATH, "interface/favicon.svg is the simplified mark"
    assert first_path(MARK) == MARK_FIRST_PATH, "interface/brand/openhora-mark.svg is the full mark"
    assert hashlib.sha256(FAVICON.read_bytes()).hexdigest() == FAVICON_SHA256
    assert hashlib.sha256(MARK.read_bytes()).hexdigest() == MARK_SHA256
    for path in (FAVICON, MARK):
        text = path.read_text(encoding="utf-8")
        assert ET.parse(path).getroot().tag.endswith("}svg"), f"{rel(path)} is one SVG document"
        assert not re.search(r"<metadata|base64|c2pa", text, re.I), f"{rel(path)} carries no provenance block, not even its namespace"
        bare = svg_text_without_namespaces(path)
        assert not re.search(r"<script|<foreignObject|<style|<image|<use\b|\bhref\b|\bxlink:|data:|https?://|\son[a-z]+\s*=", bare, re.I), \
            f"{rel(path)} holds nothing but shapes: no script, no link, no external host, no embedded data"
        assert len(path.read_bytes()) < 4096, f"{rel(path)} is a small drawing"
    html = (INTERFACE / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<link rel="icon" type="image/svg\+xml" href="\./favicon\.svg">', html)
    assert service.TYPES[".svg"] == "image/svg+xml", "the service serves the drawings, and /favicon.ico answers with the favicon"


def test_the_mark_file_is_named_in_one_module_that_builds_an_img_and_nowhere_else():
    named = [rel(p) for p in own_files() if "openhora-mark.svg" in p.read_text(encoding="utf-8")]
    assert named == ["interface/js/brand.js"], f"only the brand module names the mark file: {named}"
    brand = (INTERFACE / "js" / "brand.js").read_text(encoding="utf-8")
    assert 'const MARK_SRC = "./brand/openhora-mark.svg";' in brand and (INTERFACE / "brand" / "openhora-mark.svg").is_file()
    assert re.search(r'h\("img",\s*\{[^}]*\bsrc: MARK_SRC\b[^}]*\balt\b[^}]*\}', brand, re.S) and 'alt = "openhora"' in brand, "the mark is an <img> whose alt text is the product's name by default"
    assert not re.search(r"innerHTML|data:|createElementNS|insertAdjacentHTML", brand), "never markup from a string, never a data: URI"
    # the new page's entry gate is the one place that shows the mark (the old top bar and token prompt are deleted with the old page, X-1): its mount
    # hands the screen the brand module's image, and the gate names the product beside it, so the image has an empty alt
    importers = sorted(rel(p) for p in own_files() if p.suffix == ".js" and re.search(r'from "[./]*brand\.js"', p.read_text(encoding="utf-8")))
    assert "interface/js/app/mount/entry.js" in importers, importers
    entry = (INTERFACE / "js" / "app" / "mount" / "entry.js").read_text(encoding="utf-8")
    assert 'markImage(size, "")' in entry


def test_the_page_is_named_openhora_and_the_entry_gates_heading_names_the_product():
    html = (INTERFACE / "index.html").read_text(encoding="utf-8")
    assert "<title>openhora</title>" in html and "Workbench" not in html
    gate = (INTERFACE / "js" / "screens" / "entry_gate.js").read_text(encoding="utf-8")
    assert 'title: "Paste the openhora service token"' in gate and 'wordmark: "openhora"' in gate, "the heading and the wordmark text name the product"
    assert "Paste the service token" not in gate


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed: the modules are checked only by their text")
def test_every_module_of_the_page_parses_under_node_check():
    node = shutil.which("node")
    files = sorted((INTERFACE / "js").rglob("*.js"))
    assert len(files) >= 80, "the page's modules were found"

    def check(path: Path):
        done = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, timeout=60)
        return rel(path), done.returncode, done.stderr.strip()

    with ThreadPoolExecutor(max_workers=8) as pool:
        failed = [r for r in pool.map(check, files) if r[1] != 0]
    assert failed == [], f"node --check fails on: {failed}"


def test_a_worker_path_is_read_from_the_document_and_must_name_a_file_of_the_page():
    # R2-m6: the literal of `new Worker(...)` resolves against index.html's folder, so a path that is right from the module and wrong from the page is caught
    source = 'const w = new Worker("./js/app/paint-worker.js", { type: "module" });\nconst s = new SharedWorker(`./js/nowhere.js`);\nconst c = new Worker(url);'
    found = [r for k, r in references(Path("x.js"), source) if k == "js worker"]
    assert found == ["./js/app/paint-worker.js", "./js/nowhere.js"], "a Worker built from a variable has no literal to check"
    assert resolves(INTERFACE / "index.html", found[0]) and not resolves(INTERFACE / "index.html", found[1])
    assert not resolves(INTERFACE / "js" / "app" / "paint-service.js", found[0]), "read from the module's own folder the same literal is wrong: the guard reads from the document"
    page = (INTERFACE / "js" / "app" / "paint-service.js").read_text(encoding="utf-8")
    assert {r for k, r in references(INTERFACE / "js" / "app" / "paint-service.js", page) if k == "js worker"} == {"./js/app/paint-worker.js"}


def test_no_file_of_the_demo_starts_a_worker():
    # boards sit one folder down from index.html, and the guard reads a Worker's path from index.html's folder: they use the inline service
    for path in sorted((INTERFACE / "demo").rglob("*.js")):
        assert not re.search(r"\bnew\s+(?:Worker|SharedWorker)\(", path.read_text(encoding="utf-8")), f"{rel(path)} starts a Worker"
