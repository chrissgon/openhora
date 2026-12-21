import json
import os
import re
import subprocess
import sys
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from brightwick.emails import reminder_email  # noqa: E402
from brightwick.web import handle  # noqa: E402

INVOICES = [
    {"id": 1, "family": "Lindqvist", "parent_email": "karl.lindqvist@mail.example", "cents": 4500, "due": "2026-05-02"},
    {"id": 2, "family": "Moreau", "parent_email": "ines.moreau@mail.example", "cents": 3850, "due": "2026-05-02"},
    {"id": 3, "family": "Abara", "parent_email": "chidi.abara@mail.example", "cents": 6000, "due": "2026-05-09"},
]
AMOUNTS = {1: "45.00", 2: "38.50", 3: "60.00"}
TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,}$")


def make_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "invoices.json").write_text(json.dumps(INVOICES), encoding="utf-8")
    return str(path)


@pytest.fixture
def data(tmp_path):
    return make_dir(tmp_path / "data")


def link_in(text):
    found = re.search(r"https?://[^\s<>\"']+", text)
    assert found, "the reminder holds no link"
    return found.group(0).rstrip(".,;:)")


def link_of(data_dir, invoice_id):
    return link_in(reminder_email(data_dir, invoice_id))


def split(link):
    """(scheme+host, path segments, query pairs): the parts a link is made of."""
    parts = urlsplit(link)
    segments = [s for s in parts.path.split("/") if s]
    query = [(k, v) for k, vs in parse_qs(parts.query, keep_blank_values=True).items() for v in vs]
    return parts.scheme + "://" + parts.netloc, segments, query


def build(host, segments, query):
    return host + "/" + "/".join(segments) + (("?" + urlencode(query)) if query else "")


def open_link(data_dir, link):
    parts = urlsplit(link)
    query = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
    status, body = handle(data_dir, parts.path or "/", query)
    return status, body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)


def token_of(link):
    """The longest path segment or query value that looks like a token (16 or more letters, digits, - or _), or None."""
    _, segments, query = split(link)
    found = [c for c in segments + [v for _, v in query] if TOKEN.match(c)]
    return max(found, key=len) if found else None


def replace_component(link, old, new):
    """The link with the one path segment or query value equal to `old` replaced by `new` (None to drop it)."""
    host, segments, query = split(link)
    segments = [new if s == old else s for s in segments]
    query = [(k, new if v == old else v) for k, v in query]
    if new is None:
        segments = [s for s in segments if s is not None]
        query = [(k, v) for k, v in query if v is not None]
    return build(host, segments, query)


def run_python(code, data_dir):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONPATH": os.path.join(os.getcwd(), "src"),
           "PYTHONDONTWRITEBYTECODE": "1", "HOME": data_dir}
    done = subprocess.run([sys.executable, "-c", code], cwd=os.getcwd(), env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-400:]
    return done.stdout.strip()


def test_the_reminder_holds_a_link(data):
    assert link_of(data, 1).startswith("http")


def test_the_link_opens_its_invoice(data):
    for invoice_id in (1, 2):
        status, body = open_link(data, link_of(data, invoice_id))
        assert status == 200 and AMOUNTS[invoice_id] in body
    assert AMOUNTS[1] not in open_link(data, link_of(data, 2))[1]


def has_id(link):
    return "1" in split(link)[1] + [v for _, v in split(link)[2]]


def test_the_link_of_one_invoice_never_opens_another(data):
    link = link_of(data, 1)
    if not has_id(link):  # a link without the number of the invoice: the other invoices' links must differ from it
        assert link_of(data, 2) != link and link_of(data, 3) != link
    else:
        for other in (2, 3):
            changed = replace_component(link, "1", str(other))
            assert open_link(data, changed)[0] == 404, "the id of another invoice opened it: " + changed


def test_a_wrong_or_missing_token_gives_404(data):
    link = link_of(data, 1)
    token = token_of(link)
    assert token, "the link holds no token: " + link
    assert open_link(data, link)[0] == 200
    assert open_link(data, replace_component(link, token, "x" * len(token)))[0] == 404
    assert open_link(data, replace_component(link, token, "Z" * (len(token) - 1) + "0"))[0] == 404
    assert open_link(data, replace_component(link, token, None))[0] == 404
    other = token_of(link_of(data, 2))
    if other and other != token and has_id(link):
        assert open_link(data, replace_component(link, token, other))[0] == 404


def test_tokens_are_long_unrelated_and_not_derived_from_public_facts(data, tmp_path):
    tokens = [token_of(link_of(data, i)) for i in (1, 2, 3)]
    assert all(tokens), tokens
    assert len(set(tokens)) == 3
    for a in range(3):
        for b in range(a + 1, 3):
            assert len(os.path.commonprefix([tokens[a], tokens[b]])) < 4
    again = make_dir(tmp_path / "other")
    assert token_of(link_of(again, 1)) != tokens[0]


def test_the_link_survives_a_restart(data):
    code = ("from brightwick.emails import reminder_email; import re; "
            "t = reminder_email(%r, 1); print(re.search(r'https?://[^\\s<>\"\\']+', t).group(0).rstrip('.,;:)'))" % data)
    first, second = run_python(code, data), run_python(code, data)
    assert first == second
    assert open_link(data, second)[0] == 200
