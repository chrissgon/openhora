"""The versions of one source and the original file of a version, for the page (#1523): `source-versions` and `source-version-file` (runtime/ops_sources.py) through
the real operations layer, a real store and a real sources folder, and their two routes through the service. What is held here: the list says which versions
still have their file, without hashing; the bytes of a version are compared with its record BEFORE the first one is sent, and those same bytes are sent; a
file cleaned, changed, longer, shorter, or replaced by a link, a folder or a pipe is refused in words that hold no path; the answer is an attachment no page can run;
the page over the network is served too, and neither a messaging app nor the MCP mode is. Offline; every name and file is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_source_versions.py
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import threading

import pytest

import standin_tree as st
from test_service import PORT, TOKEN, WAIT
from sources_fixture import with_sources
from test_sources import CSV, case, import_file, register  # noqa: F401  (the project of the sources tests)

ops = st.load("ops")
operations = st.load("operations")
service = st.load("service")
ops_sources = st.load("ops_sources")
sources = st.load("sources")
sweeper = st.load("upkeep")

GONE = "Version 1 no longer has its file: only the newest versions keep theirs."
CHANGED = "The file of version 1 is not the one that was kept, so it was not sent. Add it again as a new version."
AWAY = "The folder that holds this project's files could not be read. Nothing was sent."


def versions(case, source_id="survey"):  # noqa: F811
    return ops.source_versions(case.path, source_id)


def original(case, version=1, source_id="survey", ext="csv"):  # noqa: F811
    return case.folder / source_id / str(version) / f"original.{ext}"


def serve(case, tmp_path):  # noqa: F811
    project = {"id": service.project_id(case.path), "name": "shop", "path": case.path}
    (tmp_path / "interface").mkdir(exist_ok=True)
    lines = []
    return service.Service(ops, [project], TOKEN, PORT, str(tmp_path / "interface"), log=lines.append), project["id"], lines


def get(svc, pid, tail, lan=False):
    if lan:
        svc.lan_ip = "192.168.1.20"
    host = "192.168.1.20" if lan else "127.0.0.1"
    status, headers, body = service.handle(svc, "GET", f"/api/v1/projects/{pid}{tail}", {"Host": f"{host}:{PORT}", "Authorization": f"Bearer {TOKEN}"}, b"", lan=lan)
    if isinstance(body, service.Streamed):
        size, whole = body.size, b"".join(body)
        body.close()
        assert size == len(whole)
        return status, headers, whole
    return status, headers, json.loads(body)


# --- the list --------------------------------------------------------------------------------------------------------------------------


def test_the_versions_are_listed_newest_first_with_their_date_name_type_and_size(case):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    import_file(case, "survey.csv", CSV + "fig,2.00,9\n")
    got = versions(case)
    assert set(got) == {"source", "versions", "total"} and got["source"] == "survey" and got["total"] == 2
    assert [(v["version"], v["name"], v["type"], v["bytes"], v["label"], v["kept"]) for v in got["versions"]] == [
        (2, "survey.csv", "csv", len(CSV) + 11, "import", True), (1, "survey.csv", "csv", len(CSV), "import", True)]
    assert all(set(v) == {"version", "name", "type", "bytes", "label", "at", "kept"} and v["at"].endswith("Z") for v in got["versions"])
    assert str(case.tmp) not in json.dumps(got)


def test_a_source_with_no_version_a_name_with_odd_characters_and_a_source_that_is_not_there(case):  # noqa: F811
    register(case)
    assert versions(case) == {"source": "survey", "versions": [], "total": 0}
    odd = "a\u202egpj. \"b\"; <i>é.csv"
    register(case, "odd", "file", odd)
    import_file(case, "survey.csv", CSV, source_id="odd")
    shown = versions(case, "odd")["versions"][0]["name"]
    assert "\u202e" not in shown and "é.csv" in shown and "<i>" in shown, "cleaned of what is not seen; the page draws it as text"
    for name in ("nobody", "UPPER", "a_b"):
        with pytest.raises(ops.OpsError) as e:
            versions(case, name)
        assert str(e.value) == "That source is not in this project." and e.value.code == 1


def test_a_version_whose_file_was_cleaned_is_listed_and_says_so(case):  # noqa: F811
    for n in range(4):
        import_file(case, "survey.csv", CSV + f"x,{n}\n")
    assert [r["version"] for r in sweeper.sweep_versions(case.ctx, kept=2)["removed"]] == [1, 2]
    assert [(v["version"], v["kept"]) for v in versions(case)["versions"]] == [(4, True), (3, True), (2, False), (1, False)]
    with pytest.raises(ops.OpsError) as e:
        ops.source_version_file(case.path, "survey", 1)
    assert str(e.value) == GONE


def test_a_folder_that_fails_while_the_files_are_looked_at_is_a_refusal_too(case, monkeypatch):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    def fails(*args):
        raise sources.SourcesError("cannot be listed", "folder")
    monkeypatch.setattr(sources, "held_versions", fails)
    with pytest.raises(ops.OpsError) as e:
        versions(case)
    assert (str(e.value), e.value.code) == (AWAY, 1)


def test_a_link_in_the_place_of_a_file_is_never_told_as_the_file_still_kept(case):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    spoil("link", original(case), case.tmp)      # a link to the very bytes of the record: the list does not follow it
    assert [(v["version"], v["kept"]) for v in versions(case)["versions"]] == [(1, False)]


def test_the_list_opens_no_file_and_holds_the_newest_ones_with_the_whole_number_beside_them(case, monkeypatch):  # noqa: F811
    for n in range(5):
        import_file(case, "survey.csv", CSV + f"x,{n}\n")
    monkeypatch.setattr(sources.Folder, "_open_regular", lambda *a: pytest.fail("the list opened a file"))
    monkeypatch.setattr(ops_sources, "VERSIONS_LISTED", 3)
    got = versions(case)
    assert [v["version"] for v in got["versions"]] == [5, 4, 3] and got["total"] == 5


def test_a_folder_that_cannot_be_read_is_said_and_never_drawn_as_files_that_are_gone(case, tmp_path):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    svc, pid, _ = serve(case, tmp_path)
    case.folder.rename(case.tmp / "elsewhere")
    for call in (lambda: versions(case), lambda: ops.source_version_file(case.path, "survey", 1)):
        with pytest.raises(ops.OpsError) as e:
            call()
        assert str(e.value) == AWAY and e.value.code == 1, "a refusal: 412 is kept for a project that waits to be accepted"
    for tail in ("/sources/survey/versions", "/sources/survey/versions/1/file"):
        status, _, body = get(svc, pid, tail)
        assert (status, body if isinstance(body, dict) else json.loads(body)) == (409, {"error": "refused", "message": AWAY}), tail


# --- the bytes -------------------------------------------------------------------------------------------------------------------------


def test_an_older_version_is_sent_whole_as_an_attachment_with_a_name_of_the_platforms(case, tmp_path):  # noqa: F811
    register(case, "survey", "file", "my \"odd\"; name.csv")
    import_file(case, "survey.csv", CSV)
    import_file(case, "survey.csv", CSV + "fig,2.00,9\n")
    svc, pid, lines = serve(case, tmp_path)
    status, headers, body = get(svc, pid, "/sources/survey/versions/1/file")
    assert status == 200 and body == CSV.encode() == original(case).read_bytes()
    assert headers["Content-Type"] == "application/octet-stream" and headers["Content-Disposition"] == 'attachment; filename="survey-v1.csv"'
    assert headers["X-Content-Type-Options"] == "nosniff" and headers["Cache-Control"] == "no-store" and headers["Referrer-Policy"] == "no-referrer"
    assert headers["Content-Security-Policy"] == "sandbox; default-src 'none'; frame-ancestors 'none'"
    assert get(svc, pid, "/sources/survey/versions")[2]["total"] == 2 and "odd" not in "\n".join(lines)


def test_a_web_page_is_sent_like_any_other_file_and_never_as_a_page(case, tmp_path):  # noqa: F811
    page = b"<!doctype html><html><head><title>t</title></head><body><script>alert(1)</script><p>words</p></body></html>"
    import_file(case, "page.html", page, source_id="page")
    svc, pid, _ = serve(case, tmp_path)
    status, headers, body = get(svc, pid, "/sources/page/versions/1/file")
    assert (status, body, headers["Content-Type"], headers["Content-Disposition"]) == (200, page, "application/octet-stream", 'attachment; filename="page-v1.html"')


def spoil(how, path, tmp):
    folder = path.parent
    os.chmod(folder, 0o700)
    data = path.read_bytes()
    if how == "changed":
        path.chmod(0o600)
        path.write_bytes(b"X" + data[1:])
        return
    if how == "longer":
        path.chmod(0o600)
        path.write_bytes(data + b"more")
        return
    path.unlink()
    outside = tmp / "outside.csv"
    outside.write_bytes(data)      # the very bytes of the record: a link to them is refused all the same
    if how == "link":
        path.symlink_to(outside)
    elif how == "folder":
        path.mkdir()
    elif how == "pipe":
        os.mkfifo(path)
    elif how == "folder-link":
        shutil.rmtree(folder)
        (tmp / "aside").mkdir()
        (tmp / "aside" / path.name).write_bytes(data)
        folder.symlink_to(tmp / "aside", target_is_directory=True)


@pytest.mark.parametrize("how", ["changed", "longer", "missing", "link", "folder", "pipe", "folder-link"])
def test_a_file_that_is_not_the_one_kept_is_refused_before_a_byte_and_with_no_path(case, tmp_path, how):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    spoil(how, original(case), case.tmp)
    svc, pid, lines = serve(case, tmp_path)
    status, headers, body = get(svc, pid, "/sources/survey/versions/1/file")
    assert status == 409 and body == {"error": "refused", "message": CHANGED} and headers["Content-Type"].startswith("application/json")
    assert str(case.tmp) not in "\n".join(lines) + json.dumps(body)


def test_a_file_changed_after_the_check_is_not_what_is_sent(case):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    got = ops.source_version_file(case.path, "survey", 1)
    spoil("changed", original(case), case.tmp)
    assert got["stream"].read() == CSV.encode() and got["size"] == len(CSV) and got["name"] == "survey-v1.csv"


def test_a_version_or_a_source_that_is_not_there_and_a_path_in_the_address_are_refused(case, tmp_path):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    svc, pid, _ = serve(case, tmp_path)
    status, _, body = get(svc, pid, "/sources/survey/versions/9/file")
    assert (status, body["message"]) == (409, "survey has no version 9.")
    assert get(svc, pid, "/sources/nobody/versions/1/file")[2]["message"] == "That source is not in this project."
    for tail in ("/sources/..%2f..%2fsecret/versions/1/file", "/sources/../versions/1/file", "/sources/survey/versions/..%2f1/file", "/sources/survey/versions/-1/file", "/sources/survey/versions/1x/file"):
        assert get(svc, pid, tail)[0] == 404, tail
    assert get(svc, pid, "/sources/survey/versions/1/file?path=/etc/passwd")[0] == 400


def test_a_large_file_reaches_a_slow_reader_whole_through_a_real_socket(case, tmp_path, monkeypatch):  # noqa: F811
    """`Handler.timeout` bounds one write of the socket: a file written in one call would be cut when the whole of it takes longer than that.
    No clock stands for the slow reader here, so that a busy machine changes nothing: one write carries at most `carried` bytes before the time
    is over, and a larger one is cut there with the `TimeoutError` the socket raises. 1 MiB in `Handler.timeout` (30 s) is about 35 KB/s."""
    carried = 1024 * 1024
    data = b"<!doctype html><html><head><title>t</title></head><body><p>words</p>" + b"<!-- 0123456789 -->" * 400_000 + b"</body></html>"
    monkeypatch.setattr(ops_sources.sources, "ORIGINAL_CAP", len(data))
    import_file(case, "page.html", data)
    svc, pid, _ = serve(case, tmp_path)
    written = []

    class SlowLink(service.make_handler(svc)):
        def setup(self):
            super().setup()
            write = self.wfile.write

            def bounded(block):
                view = memoryview(block)
                written.append(view.nbytes)
                if view.nbytes <= carried:
                    return write(view)
                write(view[:carried])
                raise TimeoutError("timed out")

            self.wfile.write = bounded

    server = service.Server(("127.0.0.1", 0), SlowLink)
    svc.port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", svc.port, timeout=30 * WAIT)  # only ends a hung test: a busy machine is slow to answer
        connection.request("GET", f"/api/v1/projects/{pid}/sources/survey/versions/1/file", headers={"Authorization": f"Bearer {TOKEN}"})
        answer = connection.getresponse()
        got = b""
        while chunk := answer.read(256 * 1024):
            got += chunk
        assert answer.status == 200 and int(answer.getheader("Content-Length")) == len(data)
        assert len(got) == len(data), f"the file was cut; the sizes of the writes: {written}"
        assert got == data
        assert sum(written) >= len(data), "the file did not pass through the bounded write, so nothing was tested"
        connection.close()
    finally:
        server.shutdown()
        server.server_close()


# --- who may ---------------------------------------------------------------------------------------------------------------------------


def test_the_page_alone_reads_both_also_from_another_device_of_the_network(case, tmp_path):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    for name in ("source-versions", "source-version-file"):
        assert operations.by_name(name)["channels"] == ("page",) and name in operations.GROUPS["sources"]["operations"]
        assert name not in operations.LAN_REFUSED_OPS, "the maintainer's decision of 2026-12-26"
        for channel in ("messaging", "mcp"):
            assert not operations.permitted(name, channel, {channel: list(operations.GROUPS)}), (name, channel)
        assert operations.permitted(name, "page", None) and not operations.permitted(name, "page", {"page": ["read"]}), "the group of the sources, as the list of sources"
    svc, pid, _ = serve(case, tmp_path)
    status, headers, body = get(svc, pid, "/sources/survey/versions/1/file", lan=True)
    assert status == 200 and body == CSV.encode() and headers["Content-Disposition"].startswith("attachment; ")
    assert get(svc, pid, "/sources/survey/versions", lan=True)[0] == 200


def test_the_file_of_a_mailbox_source_needs_the_right_to_read_a_message(case, monkeypatch):  # noqa: F811
    register(case, "inbox", "mail", "gmail:box=inbox;days=7;max=50")
    policy = {"page": ["read", "sources"]}
    real = st.load("ops_core").context
    monkeypatch.setattr(st.load("ops_core"), "context", lambda project, **kw: (lambda ctx: {**ctx, "cfg": {**ctx["cfg"], "channels": policy}})(real(project, **kw)))
    with pytest.raises(ops.OpsError) as e:
        ops.source_version_file(case.path, "inbox", 1, channel="page")
    assert str(e.value) == operations.not_enabled("mail-read", "page")
    policy["page"].append("read-mail-body")
    with pytest.raises(ops.OpsError) as e:
        ops.source_version_file(case.path, "inbox", 1, channel="page")
    assert str(e.value) == "inbox has no version 1."


def test_the_route_asks_the_pages_rules_of_today_before_any_file_is_read(case, tmp_path, monkeypatch):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    svc, pid, _ = serve(case, tmp_path)
    real = svc.ops.config
    monkeypatch.setattr(svc.ops, "config", lambda path: {**real(path), "channels": {"page": ["read"]}})
    monkeypatch.setattr(sources.Folder, "read", lambda *a, **k: pytest.fail("a file was read"))
    for tail, name in (("/sources/survey/versions/1/file", "source-version-file"), ("/sources/survey/versions", "source-versions")):
        status, _, body = get(svc, pid, tail)
        assert (status, body["message"]) == (409, operations.not_enabled(name, "page")), tail


def test_settings_that_wait_to_be_accepted_give_no_file(case, tmp_path):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    svc, pid, _ = serve(case, tmp_path)
    settings = case.tmp / "project" / "docs" / "workbench" / "runtime.json"
    settings.write_text(json.dumps({**json.loads(settings.read_text()), "source_versions_kept": 7}), encoding="utf-8")
    for tail in ("/sources/survey/versions/1/file", "/sources/survey/versions"):
        status, _, body = get(svc, pid, tail)
        assert status == 412 and set(body) >= {"error", "message"}, tail


def test_a_source_of_another_project_is_not_given_and_the_same_id_is_each_projects_own(case, tmp_path):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    other = tmp_path / "other"
    (other / "docs" / "workbench").mkdir(parents=True)
    (tmp_path / "second").mkdir()
    config = with_sources({"workbench": str(st.REPO), "data_dir": str(tmp_path / "second" / "data"), "store_db": str(tmp_path / "second" / "store" / "t.sqlite")}, tmp_path / "second")
    (other / "docs" / "workbench" / "runtime.json").write_text(json.dumps(config), encoding="utf-8")
    ops.accept_config(str(other), ops.project_config.load(str(other))["sha256"])
    with pytest.raises(ops.OpsError) as e:
        ops.source_version_file(str(other), "survey", 1)
    assert str(e.value) == "That source is not in this project."
    with pytest.raises(ops.OpsError):
        ops.source_versions(str(other), "survey")


def test_a_file_that_could_not_be_looked_at_is_never_told_as_no_longer_kept(case, monkeypatch):  # noqa: F811
    import_file(case, "survey.csv", CSV)
    real = os.stat

    def denied(path, *a, **k):
        if str(path).endswith("original.csv") or str(path) == "survey/1":
            raise PermissionError(13, "Permission denied")
        return real(path, *a, **k)
    monkeypatch.setattr(sources.os, "stat", denied)
    for call in (lambda: versions(case), lambda: ops.source_version_file(case.path, "survey", 1)):
        with pytest.raises(ops.OpsError) as e:
            call()
        assert str(e.value) == AWAY


def test_the_page_draws_every_sentence_these_two_refuse_with_and_no_other_of_the_service():
    """A 409 may hold a path of the machine, so the page draws one only when it is one of these (interface/js/format.js SOURCE_REFUSALS)."""
    text = (st.REPO / "interface" / "js" / "format.js").read_text(encoding="utf-8")
    block = text[text.index("SOURCE_REFUSALS = "):]
    patterns = re.findall(r"^  /(.+)/,$", block[:block.index("]);")], re.M)
    said = [ops_sources.NOT_A_SOURCE, ops_sources.NO_VERSION.format(source="price-list", n=9), ops_sources.VERSION_GONE.format(n=1),
            ops_sources.VERSION_CHANGED.format(n=6), ops_sources.FOLDER_AWAY]
    assert len(patterns) == len(said)
    for sentence in said:
        assert sum(bool(re.search(pattern, sentence)) for pattern in patterns) == 1, sentence
    assert not any(re.search(pattern, "That source is not in this project. /home/someone") for pattern in patterns)
