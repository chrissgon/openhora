"""Tests of the places of the new page (package C-6 of the new interface): the models of the channel panel (SCREEN-12), the Archive panel (SCREEN-13)
with its New source view, the source panel (SCREEN-14) and the reminders panel (SCREEN-17) (`interface/js/app/models/places.js`), and their mount
(`interface/js/app/mount/places.js`), which puts the route's screen in the base's frame, holds its one read and wires its handlers to the client.

The models are pure, so they run under Node over the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers that
scripts/demo_fixtures.py writes: `projects`, `sources`, `reminders`). Every name, id and count a case checks is read from those fixture files and worked
out here, never typed as a literal (the plan's section 6, rule 3b); the cases of other states change copies of the fixtures' own answers. The mount runs
over the fake document with a desktop or a phone frame, the real read cache and a fake client that records every call: each handler calls the operation
the plan's section 4 names for it (rows 12, 13, 14 and 17), and nothing else. The reads of the routes the service does not have yet (the gaps G-1, G-9
to G-12, G-14 and G-28 to G-31, which the page reads through their mocks until each lands) are answers written here in their designs' shapes, under
fictional names; each part draws them, and a service that lacks one (404 with no sentence) still draws the one sentence of Q-1 there.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_places.py
"""
from __future__ import annotations

import base64
import copy
import json
import re
from pathlib import Path

import pytest
import standin_tree as st
from test_interface_app_drawer import PRESS
from test_interface_blocks import INTERFACE, needs_node, run_node

phrases = st.load("phrases")
delivery = st.load("messaging_delivery")

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
MODELS = INTERFACE / "js" / "app" / "models" / "places.js"
MOUNT = INTERFACE / "js" / "app" / "mount" / "places.js"

NEEDS_NEWER = "This needs a newer openhora service."
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# the files a test chooses in the New source view: the person's input, not the fixtures' data
CHOSEN_NAME = "Spring Prices.csv"
PLAIN_NAME = "Spring-Prices.csv"     # the name the file goes under when it is sent (models/upload-name.js)
CHOSEN_BYTES = b"item,price\nlinen apron,24.00\n"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
SOURCES = fixture("sources")
REMINDERS = fixture("reminders")
PID = PROJECTS["projects"][0]["id"]
SOURCE = SOURCES["sources"][0]
SID = SOURCE["id"]

# The answers of the gap reads, in their designs' shapes (runtime-reads `platforms`, `config-read`, `what-leaves`, `interpreter-status`,
# `reminder-recipients`; the sources' G-28 to G-31 shapes of api.js), with fictional values.
PLATFORM = "telegram"
PLATFORMS = {"platforms": [{
    "platform": PLATFORM, "senders": 2, "state": "paused", "exit_code": None, "paused_reason": "the bot's token was refused", "paused_since": "2026-10-11T08:30:00Z",
    "state_at": "2026-10-11T08:30:00Z", "last_activity_at": "2026-10-11T08:00:00Z", "exit_meaning": None, "notice": "count", "public_https": False,
    "start": {"label": "Start the bridge", "command": "openhora bridge --platform telegram"},
    "mend": {"label": "Check the bridge", "command": "openhora bridge-check --platform telegram"}, "interpreted": True}]}
CONFIG = {
    "profiles": [{"name": "staff", "groups": ["read", "reminders"], "notices": "actionable"}],
    "senders": [{"platform": PLATFORM, "profile": "staff", "default": True, "count": 2}, {"platform": "other", "profile": "staff", "default": True, "count": 5}],
    "groups": {"read": "see the work", "reminders": "set and forget reminders", "decide": "approve and reject decisions"},
    "widening": [{"channel": "messaging", "group": "decide", "means": "A sender could approve a plan.", "sender": {"platform": PLATFORM, "profile": "staff"}}],
}
LEAVES = {"platforms": {PLATFORM: {"leaves": ["the text of a reply"], "never": ["a file of the project"]}},
          "sources": {"file": {"leaves": [], "never": ["the file: it stays here"]}, "notion": {"leaves": ["the words searched"], "never": ["a page not picked"]}}}
INTERPRETER = {"in_force": True, "status_line": "Messages are read by the daily model."}
VERSIONS = {"source": SID, "total": 2, "versions": [
    {"version": 2, "name": "plans-v2.csv", "type": "text/csv", "bytes": 60, "label": "import", "at": "2026-10-10T09:15:00Z", "kept": True},
    {"version": 1, "name": "plans.csv", "type": "text/csv", "bytes": 55, "label": "import", "at": "2026-10-01T09:00:00Z", "kept": False}]}
RECIPIENTS = {"listed": 3, "recipients": [{"ref": "a1b2c3d4e5f6", "shown": "Telegram 1", "profile": "staff"},
                             {"ref": "0f1e2d3c4b5a", "shown": "Telegram 2", "profile": "staff"}]}
CONNECTIONS = {"connections": [{"provider": "google-drive", "connected": True, "command": None},
                               {"provider": "onedrive", "connected": False, "command": {"label": "Connect OneDrive", "command": "openhora connect --source onedrive"}},
                               {"provider": "notion", "connected": True, "command": None}]}
BROWSE = {"provider": "google-drive", "folder": None, "items": [
    {"id": "d-1", "name": "Research", "kind": "folder", "bytes": None, "date": "2026-10-09T10:00:00Z", "reason": None},
    {"id": "d-2", "name": "Price list.csv", "kind": "file", "bytes": 2140, "date": "2026-10-10T10:00:00Z", "reason": None},
    {"id": "d-3", "name": "launch.mov", "kind": "file", "bytes": 310000000, "date": "2026-10-10T11:00:00Z", "reason": "over 26.2 MB"}]}
FOLDER = {"provider": "google-drive", "folder": "d-1", "items": [{"id": "d-5", "name": "Survey.csv", "kind": "file", "bytes": 300, "date": "2026-10-08T10:00:00Z", "reason": None}]}
MISSING = {"status": 404, "word": "not_found", "message": "not_found"}


@pytest.fixture(autouse=True)
def utc(monkeypatch):
    """A time is read in the person's zone: the tests that read one are pinned to UTC, so the machine's zone changes nothing."""
    monkeypatch.setenv("TZ", "UTC")


def day_words(stamp: str) -> str:
    y, m, d = stamp[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]}"


def size_words(n: int) -> str:
    return phrases.size(n)


def models(tmp_path: Path, body: str, **values) -> dict:
    """Run `body` (it sets `out`) with the places' models as `M`; `values` become constants."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in values.items())
    return run_node(tmp_path, f'import * as M from "@JS@/app/models/places.js";\n{consts}const out = {{}};\n{body}\nconsole.log(JSON.stringify(out));\n')


# --- the models ------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_archive_lists_every_source_of_the_read_with_its_type_status_and_day(tmp_path):
    gone = {**SOURCES, "removed": [{"id": "old-prices", "origin": "old.csv", "description": None, "removed_at": "2026-10-09T10:00:00Z"}]}
    out = models(tmp_path, "out.a = M.archiveModel({ sources: S, canWrite: true }); out.none = M.archiveModel({ sources: null });"
                           "out.err = M.archiveModel({ sources: null, error: { status: 404, word: 'not_found', message: 'not_found' } });"
                           "out.fresh = M.archiveModel({ sources: S, canWrite: false, added: [S.sources[0].id] });"
                           "out.gone = M.archiveModel({ sources: G, canWrite: true, removed: 'old-prices', line: 'x' });"
                           "out.stale = M.archiveModel({ sources: S, canWrite: true, removed: 'old-prices' });", S=SOURCES, G=gone)
    a = out["a"]
    assert a["state"] == "ready" and a["canWrite"] is True
    assert [r["id"] for r in a["sources"]] == [s["id"] for s in SOURCES["sources"]], "every source of the read, in its order"
    for row, src in zip(a["sources"], SOURCES["sources"]):
        assert row["type"] == src["type"] and row["status"] == src["status"]
        assert row["date"] == day_words(src["catalog"]["date"]), "the day of the newest version, from the service's own stamp"
        assert row.get("description") == src["description"]
        assert row.get("file") == src["catalog"]["name"]
    assert a["removedList"] == [] and a["removed"] is None and a["added"] is None, "a read with no removed source lists none"
    assert out["gone"]["removedList"] == [{"id": "old-prices", "date": day_words("2026-10-09")}], "the removed sources of the read (G-28), with their day"
    assert out["gone"]["removed"] == "old-prices" and out["gone"]["line"] == "x", "the source removed a moment ago gets its line with Undo"
    assert out["stale"]["removed"] is None, "no Undo line for a source the read no longer lists as removed"
    assert out["none"] is None, "nothing is drawn before the read answered"
    assert out["err"]["state"] == "error" and out["err"]["error"] == NEEDS_NEWER, "a route an older service lacks draws the one sentence of Q-1"
    assert out["fresh"]["added"] == SID and out["fresh"]["sources"][0]["isNew"] is True and out["fresh"]["canWrite"] is False


AWAY = "The folder that holds this project's files could not be read. Nothing was sent."


@needs_node
def test_the_source_panel_shows_every_version_what_leaves_and_when_it_was_last_checked(tmp_path):
    changed = copy.deepcopy(SOURCES)
    changed["sources"][0]["status"] = "changed"
    other = copy.deepcopy(SOURCES)
    other["sources"][0]["type"] = "notion"
    other["sources"][0]["last_checked"] = "2026-10-11T07:45:00Z"
    older = copy.deepcopy(other)
    del older["sources"][0]["last_checked"]
    out = models(tmp_path, "const R = { versions: V, leaves: L };"
                           "out.s = M.sourceModel({ id: ID, sources: S, ...R, canWrite: true, canRemove: true, back: 'Archive' });"
                           "out.c = M.sourceModel({ id: ID, sources: C, ...R, canWrite: true });"
                           "out.n = M.sourceModel({ id: ID, sources: N, ...R });"
                           "out.o = M.sourceModel({ id: ID, sources: O, versionsError: X, leavesError: X });"
                           "out.wait = M.sourceModel({ id: ID, sources: S, leaves: L });"
                           "out.gone = M.sourceModel({ id: 'not-there', sources: S });"
                           "out.edit = M.sourceModel({ id: ID, sources: S, ...R, canWrite: true, memory: { editing: true, draft: 'typed', line: 'refused', openRefused: 'not the one' } });"
                           "out.many = M.versionsNote({ ...V, total: 1203 }, null); out.one = M.versionsNote({ ...V, total: 3 }, null); out.all = M.versionsNote(V, null);"
                           "out.unread = M.versionsNote(null, { status: 409, word: 'refused', message: AWAY, next: null });"
                           "out.pathed = [409, 500, 401, 412].map((status) => M.versionsNote(null, { status, word: 'x', message: 'cannot open /srv/x', next: null }));"
                           "out.said = M.versionsNote(null, { status: 403, word: 'forbidden', message: 'Not from here.', next: null });"
                           "const E = { status: 409, word: 'refused', message: 'cannot open /srv/x', next: null };"
                           "out.failed = M.sourceModel({ id: ID, sources: S, versionsError: E, leaves: L });"
                           "out.later = M.sourceModel({ id: ID, sources: S, versions: V, versionsError: E, leaves: L });"
                           "out.none = M.sourceModel({ id: ID, sources: S, versions: { versions: [], total: 0 }, leaves: L });"
                           "out.barred = M.sourceModel({ id: ID, sources: S, versions: V, leaves: L, canDownload: false });"
                           "const mail = { ...S, sources: S.sources.map((x) => ({ ...x, type: 'mail' })) };"
                           "out.mail = [true, false].map((canReadMail) => M.sourceModel({ id: ID, sources: mail, versions: V, leaves: L, canReadMail }).canOpen);"
                           "out.refusedRaw = M.notSaved({ status: 409, message: '/mail-read is not enabled for this channel' }, V.versions[0]);"
                           "out.stopped = ['TypeError', 0, 200].map((x) => M.notSaved(x === 'TypeError' ? new TypeError('x') : { status: x, message: 'words of the page' }, V.versions[0]));",
                 ID=SID, S=SOURCES, C=changed, N=other, O=older, V=VERSIONS, L=LEAVES, X=MISSING, AWAY=AWAY)
    s, cat = out["s"], SOURCE["catalog"]
    assert out["many"] == "1201 older versions are not listed." and out["one"] == "1 older version is not listed." and out["all"] is None
    assert out["unread"] == AWAY, "versions that could not be read are said, never drawn as the newest alone"
    assert set(out["pathed"]) == {"This could not be read."}, "a sentence that may hold a path is never drawn"
    assert out["said"] == "Not from here." and out["refusedRaw"] == "This could not be read."
    assert out["failed"]["versions"] == [] and out["failed"]["canOpen"] is False and out["failed"]["versionsNote"] == "This could not be read."
    assert len(out["later"]["versions"]) == 2 and out["later"]["canOpen"] is True, "an answer read before stays when a later read fails"
    assert out["none"]["versions"] == [] and out["none"]["versionsNote"] is None, "the read says there is none"
    assert out["barred"]["canOpen"] is False and out["mail"] == [True, False], "no button where the settings would refuse the file"
    assert set(out["stopped"]) == {f"The download of v2 {VERSIONS['versions'][0]['name']} stopped before its end. Try again."}
    assert s["state"] == "ready" and s["id"] == SID and s["type"] == SOURCE["type"] and s["status"] == SOURCE["status"]
    assert s["versionsCount"] == SOURCE["versions"] and s["updated"] == day_words(cat["date"]) and s["description"] == SOURCE["description"]
    assert s["origin"] == SOURCE["origin"] and s["back"] == "Archive" and s["canRemove"] is True
    assert s["newest"] == {"name": cat["name"], "fileType": cat["kind"], "size": size_words(cat["original_bytes"]),
                           "date": f"{day_words(cat['date'])} {cat['date'][:4]} {cat['date'][11:16]}", "warnings": "; ".join(cat["warnings"]) or "none"}
    v2, v1 = VERSIONS["versions"]
    assert s["versions"] == [{"label": f"v2 · {v2['name']} · {day_words(v2['at'])} 2026 09:15", "name": f"v2 {v2['name']}"},
                             {"label": f"v1 · {v1['name']} · {day_words(v1['at'])} 2026 09:00", "name": f"v1 {v1['name']}", "gone": True}], "every version (G-29)"
    assert s["canOpen"] is True, "Open, since a version's file is kept"
    file_leaves = LEAVES["sources"]["file"]
    assert s["leave"] == file_leaves["leaves"] and s["never"] == file_leaves["never"], "what leaves for a file source (G-10)"
    assert s["changed"] is None and s["lastChecked"] is None, "a file source unchanged: no Keep as version, no last-checked line"
    assert out["c"]["changed"] == SOURCE["version"] + 1, "a file changed outside openhora is kept as the next version"
    assert out["n"]["lastChecked"] == "11 Oct 2026 07:45", "a source read from elsewhere says when it was last checked (G-28)"
    assert out["n"]["leave"] == LEAVES["sources"]["notion"]["leaves"]
    # a service that lacks the gap reads: the newest version alone, no Open, and the one sentence where the reads would be
    o = out["o"]
    assert [v["label"] for v in o["versions"]] == [f"v{SOURCE['version']} · {cat['name']} · {o['newest']['date']}"] and o["canOpen"] is False
    assert o["leave"] == [NEEDS_NEWER] and o["never"] == [NEEDS_NEWER] and NEEDS_NEWER in o["lastChecked"]
    assert out["wait"] is None, "nothing is drawn before the versions read answered"
    assert out["gone"]["state"] == "error" and "not-there" in out["gone"]["error"]
    assert out["edit"]["editing"] is True and out["edit"]["description"] == "typed" and out["edit"]["staleLine"] == "refused" and out["edit"]["openRefused"] == "not the one"


@needs_node
def test_the_reminders_panel_lists_the_waiting_and_the_not_sent_with_the_clock_and_the_limits(tmp_path):
    gone = {**REMINDERS["open"][0], "id": max(r["id"] for r in REMINDERS["open"] + REMINDERS["not_sent"]) + 1, "status": "cancelled"}
    out = models(tmp_path, "out.r = M.remindersModel({ reminders: R, canWrite: true });"
                           "out.m = M.remindersModel({ reminders: R, canWrite: true, memory: { forgotten: [G], rowErrors: { [G.id]: 'no' }, saved: 'ok', fresh: R.open[0].id } });"
                           "out.form = M.reminderFormModel({ recipients: T });"
                           "out.none = M.reminderFormModel({ recipients: { recipients: [], listed: 0 } });"
                           "out.unallowed = M.reminderFormModel({ recipients: { recipients: [], listed: 2 } });"
                           "out.reading = M.reminderFormModel({});"
                           "out.one = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 } });"
                           "out.kept = M.reminderFormModel({ recipients: T, kept: { time: '10:00', text: 'x', recipient: T.recipients[1].ref }, clock: { zone: 'BRT', now: '2026-10-18 14:02' } });"
                           "out.offset = M.reminderFormModel({ recipients: T, clock: { zone: '-03', now: '2026-10-18 14:02' } }).zoneLine;"
                           "out.gone = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 }, kept: { time: '10:00', text: 'x', recipient: T.recipients[1].ref } });"
                           "out.old = M.reminderFormModel({ recipientsError: X });"
                           "out.failed = M.reminderFormModel({ recipientsError: { status: 500, word: 'internal', message: '/home/x/store', next: null } });"
                           "out.forbidden = M.reminderFormModel({ recipientsError: { status: 403, word: 'forbidden', message: 'not yours to read', next: null } });"
                           "out.typed = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 }, kept: { time: '10:00', text: 'x', recipient: '' } });"
                           "out.maybeGone = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 }, kept: { time: '10:00', text: 'x', recipient: T.recipients[1].ref }, error: M.MAYBE_SET });"
                           "out.saidGone = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 }, kept: { time: '10:00', text: 'x', recipient: T.recipients[1].ref }, error: 'That person can no longer get a reminder from this project. Nothing was set. Choose the person again.' });"
                           "out.refusedOne = M.reminderFormModel({ recipients: { recipients: T.recipients.slice(0, 1), listed: 1 }, kept: { time: '10:00', text: 'x', recipient: '' }, error: 'refused' });"
                           "out.cancelled = M.remindersModel({ reminders: { ...R, recently_cancelled: [K] }, canWrite: true, memory: { forgotten: [K] } });"
                           "out.refused = M.reminderFormModel({ recipients: T, kept: { time: '10:00', text: 'x', recipient: '' }, error: 'refused' });",
                 R=REMINDERS, G=gone, T=RECIPIENTS, X=MISSING, K={**gone, "cancelled_at": "2026-10-11 11:58", "restore_until": "2026-10-11 12:58"})
    r = out["r"]
    assert [w["id"] for w in r["waiting"]] == [x["id"] for x in REMINDERS["open"]]
    for row, rem in zip(r["waiting"], REMINDERS["open"]):
        assert row["when"] == f"{rem['due']} · {rem['zone']}" and row["text"] == rem["text"]
        assert row["meta"] == f"#{rem['id']} · {rem['status']} · for {rem['for']} · " + ("made on this page" if rem["created_by"] in ("page", "page-lan") else f"made by {rem['created_by']}")
    assert [n["id"] for n in r["notSent"]] == [x["id"] for x in REMINDERS["not_sent"]]
    for row, rem in zip(r["notSent"], REMINDERS["not_sent"]):
        assert row["text"] == f"#{rem['id']} · {rem['text']}" and row["meta"].startswith(f"{rem['status']}: {rem['why']}")
    limits = REMINDERS["limits"]
    assert dict(r["about"]) == {"Clock": REMINDERS["now"], "Zone": REMINDERS["zone"], "Open at most": f"{limits['open']} in the project",
                                "A chat a day": str(limits["per_chat_per_day"]), "Text": f"{limits['text_characters']} characters",
                                "Late window": f"{limits['late_window_hours']} h"}
    m = out["m"]
    assert m["notSent"][0]["id"] == gone["id"] and m["notSent"][0]["error"] == "no", "a reminder forgotten on this page stands under Not sent (G-12)"
    assert m["saved"] == "ok" and m["waiting"][0]["isNew"] is True
    two = [{"value": "a1b2c3d4e5f6", "label": "Telegram 1 (staff)"}, {"value": "0f1e2d3c4b5a", "label": "Telegram 2 (staff)"}]
    assert out["form"] == {"recipients": two, "recipient": ""}, "with two people nobody is chosen for the person"
    assert out["one"] == {"recipients": two[:1], "recipient": "a1b2c3d4e5f6"}, "one person alone is chosen"
    assert out["kept"] == {"recipients": two, "time": "10:00", "text": "x", "recipient": "0f1e2d3c4b5a", "zoneLine": "Times are in BRT. It was 14:02 there when this page last looked."}
    assert out["offset"].startswith("Times are in UTC-03. "), "a zone with no letters says what it is"
    assert out["gone"]["recipient"] == "", "a person kept who left the list is never replaced by the one who is left"
    gone_words = "That person can no longer get a reminder from this project. Choose the person again."
    assert out["gone"]["recipientError"] == gone_words and out["maybeGone"]["recipientError"] == gone_words, "and is said to be gone"
    assert "recipientError" not in out["saidGone"], "the refusal over the button has said it already"
    assert out["typed"]["recipient"] == "" and "recipientError" not in out["typed"], "in a form where something was kept, one person is not chosen for the person"
    assert out["none"]["recipientError"] == "This project has nobody to send a reminder to yet. People are added in the project's settings, with the right to get reminders."
    assert out["unallowed"]["recipientError"] == "Nobody in this project may get a reminder yet. That right is given in the project's settings."
    assert out["refusedOne"]["recipient"] == "" and out["refusedOne"]["error"] == "refused", "after a refusal the one who is left is not chosen for the person"
    assert out["failed"]["recipientError"] == "This could not be read.", "the service's own words of a failed read are not drawn"
    assert out["forbidden"]["recipientError"] == "not yours to read"
    assert out["reading"] == {"recipients": [], "recipient": "", "recipientHelp": "Reading who may get a reminder..."}
    assert out["old"] == {"recipients": [], "recipient": "", "recipientError": NEEDS_NEWER}, "a service that lacks the recipients read: the field says so"
    rows = out["cancelled"]["notSent"]
    assert [r["id"] for r in rows].count(gone["id"]) == 1, "a reminder forgotten here and listed by the read is drawn once"
    assert rows[0]["meta"].startswith("cancelled · Restore until 2026-10-11 12:58"), "the recently cancelled of the read (G-12), with until when Restore holds"
    assert out["refused"]["time"] == "10:00" and out["refused"]["error"] == "refused", "a refused form keeps what was sent"


@needs_node
def test_the_channel_panel_draws_the_platforms_row_its_senders_widening_and_what_leaves(tmp_path):
    out = models(tmp_path, "const R = { platforms: F, config: C, leaves: L, interpreter: I };"
                           "out.c = M.channelModel({ platform: P, projects: A, ...R });"
                           "out.off = M.channelModel({ platform: P, projects: A, ...R, interpreter: { in_force: false } });"
                           "out.other = M.channelModel({ platform: 'mail', projects: A, ...R });"
                           "out.wait = M.channelModel({ platform: P, projects: A, platforms: F, config: C });"
                           "out.noLeaves = M.channelModel({ platform: P, projects: A, ...R, leaves: null, leavesError: X, interpreter: null, interpreterError: X });",
                 P=PLATFORM, A=PROJECTS, F=PLATFORMS, C=CONFIG, L=LEAVES, I=INTERPRETER, X=MISSING)
    c, row = out["c"], PLATFORMS["platforms"][0]
    assert c["state"] == "ready" and c["channel"] == row["state"] and c["lastActivity"] == "11 Oct 2026 08:00" and c["pausedSince"] == "11 Oct 2026 08:30"
    assert c["reason"] == f"Paused: {row['paused_reason']}." and c["noticeMode"] == row["notice"] and c["publicAddress"] == "No"
    assert c["command"] == {"label": row["mend"]["label"], "text": row["mend"]["command"]}, "a paused channel is mended"
    assert c["senders"] == [{"profile": "staff", "senders": 2, "groups": [["read", "see the work"], ["reminders", "set and forget reminders"]]}], \
        "the senders of this platform (G-1), with their profile's groups and what each means"
    assert c["widening"] == [{"group": "decide", "profile": "staff", "meaning": CONFIG["widening"][0]["means"]}]
    assert c["leave"] == LEAVES["platforms"][PLATFORM]["leaves"] and c["never"] == LEAVES["platforms"][PLATFORM]["never"], "what leaves (G-10)"
    assert c["interpreter"] is True and out["off"]["interpreter"] is False, "the interpreter reads it (G-40) while it is in force (G-14)"
    assert out["other"]["state"] == "error" and "sets up no Mail channel" in out["other"]["error"]
    assert out["wait"] is None, "nothing is drawn before every read answered or failed"
    assert out["noLeaves"]["leave"] == [NEEDS_NEWER] and out["noLeaves"]["interpreter"] is True


@needs_node
def test_a_service_without_the_platforms_read_says_what_is_connected_and_what_is_not_in_plain_words(tmp_path):
    running = {**PROJECTS, "messaging": {"platform": PLATFORM, "state": "running", "exit_code": None}}
    stopped = {**PROJECTS, "messaging": [{"platform": "other", "state": "running", "exit_code": None}, {"platform": PLATFORM, "state": "stopped", "exit_code": 3}]}
    out = models(tmp_path, "out.none = M.channelModel({ platform: P, projects: A, platformsError: X });"
                           "out.run = M.channelModel({ platform: P, projects: B, platformsError: X });"
                           "out.stop = M.channelModel({ platform: P, projects: C, platformsError: X });"
                           "out.wait = M.channelModel({ platform: P, projects: null, platformsError: X });"
                           "out.refused = M.channelModel({ platform: P, projects: A, platformsError: { status: 409, word: 'refused', message: 'no' } });",
                 P=PLATFORM, A=PROJECTS, B=running, C=stopped, X=MISSING)
    assert "messaging" not in PROJECTS or PROJECTS.get("messaging") is None
    rest = "The rest of this panel needs a newer version of openhora."
    assert out["run"] == {"state": "older", "platform": PLATFORM, "title": "Telegram", "line": f"Telegram is connected. {rest}"}, "a running app is no failure"
    unknown = "openhora did not start Telegram here, so this page cannot say whether it is connected."
    assert out["none"] == {"state": "error", "platform": PLATFORM, "title": "Telegram", "error": f"{unknown} {rest}"}
    assert out["stop"]["error"] == f"Telegram is not connected: it is not set up, or another program reads its messages. {rest}"
    for text in (out["run"]["line"], out["none"]["error"], out["stop"]["error"]):
        assert "bridge" not in text and "service" not in text, text
    assert out["wait"] is None
    assert out["refused"] == {"state": "error", "platform": PLATFORM, "title": "Telegram", "error": "no"}, "any other refusal is the service's own sentence"


@needs_node
def test_the_pages_sentences_of_what_was_not_delivered_are_the_runtimes(tmp_path):
    since = "2026-09-03T14:05:00Z"
    cases = [(platform, {"code": code, "cause": cause, "since": since, "last": since, "count": count})
             for platform in ("telegram", "whatsapp-cloud") for cause in delivery.CAUSES for count in (1, 3) for code in (None, 131042)]
    out = run_node(tmp_path, r"""
import { CAUSES, deliveryWords } from "@JS@/app/models/delivery.js";
import { stampWords } from "@JS@/app/models/places.js";
const CASES = """ + json.dumps(cases) + r""";
console.log(JSON.stringify({ causes: Object.keys(CAUSES), when: stampWords(CASES[0][1].since), said: CASES.map(([p, e]) => deliveryWords(p, e, stampWords(e.since))),
  unknown: ["a new word", "toString"].map((cause) => deliveryWords("telegram", { ...CASES[0][1], cause }, stampWords(CASES[0][1].since))) }));
""")
    assert sorted(out["causes"]) == sorted(delivery.CAUSES), "the causes are the runtime's"
    assert out["when"] == "3 Sep 2026 14:05"
    for (platform, entry), words in zip(cases, out["said"]):
        assert words == delivery.said(platform, entry).replace("2026-09-03 14:05", out["when"]), (platform, entry)
    unknown = delivery.said("telegram", {**cases[0][1], "cause": "unknown"}).replace("2026-09-03 14:05", out["when"])
    assert out["unknown"] == [unknown, unknown], "a cause the page does not know reads as unknown"


@needs_node
def test_a_channel_says_what_was_not_delivered_with_and_without_the_platforms_read(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "America/Sao_Paulo")      # the sentence says UTC, whatever the person's zone
    row = {"code": 131042, "cause": "payment", "since": "2026-09-03T14:05:00Z", "last": "2026-09-03T15:00:00Z", "count": 3}
    bridge = {"platform": PLATFORM, "state": "running", "exit_code": None}
    lists = [None, {**bridge, "delivery": [row]}, [{"platform": "other", "state": "running", "exit_code": None}, {**bridge, "delivery": [row, {**row, "code": None, "cause": "person"}]}],
             bridge, {**bridge, "delivery": [{**row, "count": "3"}, {**row, "since": None}]}]
    out = models(tmp_path, "const R = { platforms: F, config: C, leaves: L, interpreter: I };"
                           "out.ready = LISTS.map((messaging) => M.channelModel({ platform: P, projects: { ...A, messaging }, ...R }));"
                           "out.older = LISTS.map((messaging) => M.channelModel({ platform: P, projects: { ...A, messaging }, platformsError: X }));"
                           "out.noList = M.channelModel({ platform: P, projects: null, ...R });",
                 P=PLATFORM, A=PROJECTS, F=PLATFORMS, C=CONFIG, L=LEAVES, I=INTERPRETER, X=MISSING, LISTS=lists)
    for name in ("ready", "older"):
        none, one, two, healthy, broken = out[name]
        assert "undelivered" not in none and "undelivered" not in healthy and "undelivered" not in broken, "no key when nothing fails"
        assert len(one["undelivered"]) == 1 and one["undelivered"][0].startswith("Telegram is not delivering messages since 3 Sep 2026 14:05 UTC (3 so far).")
        assert len(two["undelivered"]) == 2 and two["undelivered"][1].startswith("3 messages to one person or more were not delivered since")
    assert out["ready"][1]["channel"] == "paused", "the state is the platforms read's, whatever was not delivered"
    assert "undelivered" not in out["noList"]


@needs_node
def test_what_was_not_delivered_stays_when_the_platforms_or_the_configuration_read_fails(tmp_path):
    row = {"code": 131042, "cause": "payment", "since": "2026-09-03T14:05:00Z", "count": 3}
    projects = {**PROJECTS, "messaging": {"platform": PLATFORM, "state": "running", "exit_code": None, "delivery": [row]}}
    broken = {"status": 500, "word": "internal", "message": "The read broke."}
    out = models(tmp_path, "out.list = M.channelModel({ platform: P, projects: A, platformsError: X });"
                           "out.config = M.channelModel({ platform: P, projects: A, platforms: F, configError: X, leaves: L, interpreter: I });",
                 P=PLATFORM, A=projects, F=PLATFORMS, L=LEAVES, I=INTERPRETER, X=broken)
    for name in ("list", "config"):
        assert out[name]["state"] == "error" and out[name]["error"] == "The read broke.", name
        assert [w.split(" since")[0] for w in out[name]["undelivered"]] == ["Telegram is not delivering messages"], name


@needs_node
def test_a_channel_has_one_name_in_its_row_and_its_title(tmp_path):
    out = models(tmp_path, "out.t = ['telegram', 'whatsapp', 'whatsapp-cloud'].map((p) => M.channelModel({ platform: p, projects: A, platforms: F, config: C, leaves: L, interpreter: I }).title);",
                 A=PROJECTS, F=PLATFORMS, C=CONFIG, L=LEAVES, I=INTERPRETER)
    assert out["t"] == ["Telegram", "WhatsApp", "WhatsApp cloud"]


@needs_node
def test_each_exit_of_an_app_has_its_sentence_and_only_an_unknown_one_shows_its_number(tmp_path):
    out = run_node(tmp_path, r"""
import { appStateWords } from "@JS@/app/models/places.js";
console.log(JSON.stringify([2, 3, 4, 7, null].map((exit_code) => appStateWords("whatsapp-cloud", { state: "stopped", exit_code }))));
""")
    app = "WhatsApp cloud"
    assert out == [f"{app} is not connected: it could not start with its current settings.",
                   f"{app} is not connected: it is not set up, or another program reads its messages.",
                   f"{app} is answered by another copy of openhora.",
                   f"{app} is not connected: it stopped with exit code 7.",
                   f"{app} is not connected: it stopped."]


@needs_node
def test_a_channel_the_configuration_lacks_is_named_and_keeps_what_was_not_delivered(tmp_path):
    row = {"code": 131042, "cause": "payment", "since": "2026-09-03T14:05:00Z", "count": 3}
    projects = {**PROJECTS, "messaging": {"platform": "whatsapp-cloud", "state": "running", "exit_code": None, "delivery": [row]}}
    out = models(tmp_path, "out.m = M.channelModel({ platform: 'whatsapp-cloud', projects: A, platforms: F, config: C, leaves: L, interpreter: I });",
                 A=projects, F=PLATFORMS, C=CONFIG, L=LEAVES, I=INTERPRETER)
    assert out["m"]["error"] == "The configuration of this project sets up no WhatsApp cloud channel."
    assert [w.split(" since")[0] for w in out["m"]["undelivered"]] == ["WhatsApp is not delivering messages"]


@needs_node
def test_the_picker_lists_folders_and_items_and_says_when_its_account_is_not_connected(tmp_path):
    out = models(tmp_path, "out.ready = M.pickerModel({ place: 'drive', connections: C, browse: B, crumbs: ['My Drive'], picked: ['d-2'] });"
                           "out.off = M.pickerModel({ place: 'onedrive', connections: C });"
                           "out.err = M.pickerModel({ place: 'drive', connections: C, browseError: X });"
                           "out.view = M.newSourceModel({ place: 'drive', picker: out.ready, pickedNames: ['Price list.csv'] });",
                 C=CONNECTIONS, B=BROWSE, X=MISSING)
    folder, item, big = BROWSE["items"]
    assert out["ready"]["state"] == "ready" and out["ready"]["crumbs"] == ["My Drive"]
    assert out["ready"]["items"] == [
        {"kind": "folder", "name": folder["name"], "date": day_words(folder["date"])},
        {"kind": "file", "name": item["name"], "date": day_words(item["date"]), "checked": True, "disabled": False, "short": "price-list", "sub": size_words(item["bytes"])},
        {"kind": "file", "name": big["name"], "date": day_words(big["date"]), "checked": False, "disabled": True, "short": "launch", "sub": big["reason"]},
    ], "the listing of source-browse (G-31): a folder to open, an item checked, one the service refuses with its reason"
    assert out["off"] == {"state": "not-connected", "command": CONNECTIONS["connections"][1]["command"]["command"]}
    assert out["err"] == {"state": "error"}
    assert out["view"]["one"] == {"short": "price-list", "description": "", "error": None}, "one item checked: the fields of the one source"


@needs_node
def test_the_helpers_name_short_names_sizes_and_refusals_as_the_service_rules_say(tmp_path):
    files = [{"name": CHOSEN_NAME, "size": 10}, {"name": "spring prices.csv", "size": 10}, {"name": "big.pdf", "size": 30}, {"name": "....txt", "size": 1}]
    out = models(tmp_path, "out.short = M.shortNameOf(N); out.plan = M.addPlan({ files: F, cap: 20 });"
                           "out.one = M.addPlan({ files: [F[0]], one: { short: 'Bad Name', description: ' d ' } });"
                           "out.sizes = [0, 1, 44, 2048, 86016, 2202010].map(M.sizeWords);"
                           "out.e404 = M.errorWords({ status: 404, word: 'not_found', message: 'not_found' });"
                           "out.eproj = M.errorWords({ status: 404, word: 'not_found', message: 'no such project' });"
                           "out.refresh = [M.refreshWords({ imported: true, version: 4 }), M.refreshWords({ changed: false, version: 3 }), M.refreshWords({ changed: true, missing: ['a.pdf'], version: 3 })];"
                           "out.warn = [M.typeWarning('a.csv', 'b.pdf', 4), M.typeWarning('a.pdf', 'b.pdf', 4)];",
                 N=CHOSEN_NAME, F=files)
    assert out["short"] == "spring-prices", "lowercase letters, digits and hyphens, without the extension"
    plan = out["plan"]
    assert plan[0]["refused"] is None and plan[0]["short"] == "spring-prices"
    assert "another file of this add" in plan[1]["refused"], "two files under one short name: the second is refused"
    assert "larger than" in plan[2]["refused"], "a file over the service's limit is refused before it is sent"
    assert "not a short name" in plan[3]["refused"]
    assert "not a short name" in out["one"][0]["refused"], "the one-file form's short name is the person's, checked by the rule"
    assert out["sizes"] == [size_words(n) for n in (0, 1, 44, 2048, 86016, 2202010)]
    assert out["e404"] == NEEDS_NEWER and out["eproj"] == "no such project"
    assert out["refresh"] == ["Version 4 kept.", "No change since version 3.", "Files missing from the sources folder: a.pdf."]
    assert out["warn"][0].startswith("Version 5 will be a CSV file; version 4 is a PDF.") and out["warn"][1] is None


def test_the_models_are_pure_and_the_mount_reaches_the_service_only_through_the_client():
    text = MODELS.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check") and MOUNT.read_text(encoding="utf-8").startswith("// @ts-check")
    imports = re.findall(r"^import .*$", text, re.M)
    assert imports == ['import { byteSize, downloadStopped, olderNotListed, sourceRefusal, READ_FAILED } from "../../format.js";', 'import { routeMissing } from "./gaps.js";', 'import { channelName, deliveryWords, openDelivery } from "./delivery.js";'], \
        "the models import nothing but the pure words of format.js and delivery.js and the pure gap rule of gaps.js: pure functions of the answers"
    for word in ("document.", "window.", "fetch(", "sessionStorage", "localStorage"):
        assert word not in text, f"the models never touch {word}"
    mount = MOUNT.read_text(encoding="utf-8")
    assert not re.search(r'^import .*api\.js";$', mount, re.M) and "fetch(" not in mount, "the mount calls the client the shell gives it (ctx.api), never a route"
    assert "/import" not in mount and "refresh/files" not in mount, "the page never calls the url import or the refresh with a file (R3-13)"


# --- the mount -------------------------------------------------------------------------------------------------------------------------------------

HARNESS = r"""
import "@FAKE@";
import { settle } from "@FAKE@";
import { mount, KINDS } from "@JS@/app/mount/places.js";
import { NEEDS_NEWER, NOTHING_BACK } from "@JS@/app/models/places.js";
import { createReads } from "@JS@/app/reads.js";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import * as R from "@JS@/app/routes.js";
const out = {};
const calls = [];
const fail = {};
const replies = {};
const apiError = (status, word, message) => { const e = new Error(message); e.name = "ApiError"; e.status = status; e.word = word; e.next = null; return e; };
const answer = (name, value) => async (...args) => { calls.push([name, ...args]); if (fail[name]) throw fail[name]; return value; };
const write = (name) => async (...args) => { calls.push([name, ...args]); if (fail[name]) throw fail[name]; return replies[name] ? replies[name](...args) : {}; };
const api = {
  versions: async () => ({ versions: {} }), pending: async () => ({ pending: [] }), pollJob: async (id) => ({ job: id, state: "done" }),
  projects: answer("projects", PROJECTS), sources: (...a) => answer("sources", SOURCES)(...a), reminders: (...a) => answer("reminders", REMINDERS)(...a),
  sourceAdd: write("sourceAdd"), sourceImport: write("sourceImport"), sourceRefresh: write("sourceRefresh"), sourceDescribe: write("sourceDescribe"),
  remind: write("remind"), reminderForget: write("reminderForget"), reminderRestore: write("reminderRestore"),
  // the gap reads and writes (their answers are this file's, in their designs' shapes)
  platforms: answer("platforms", PLATFORMS), configRead: answer("configRead", CONFIG), whatLeaves: answer("whatLeaves", LEAVES),
  interpreterStatus: answer("interpreterStatus", INTERPRETER), reminderRecipients: answer("reminderRecipients", RECIPIENTS),
  sourceVersions: answer("sourceVersions", VERSIONS), sourceConnections: answer("sourceConnections", CONNECTIONS),
  sourceBrowse: async (...args) => { calls.push(["sourceBrowse", ...args]); if (fail.sourceBrowse) throw fail.sourceBrowse; return args[2] && args[2].folder ? FOLDER : BROWSE; },
  sourceVersionFile: async (...args) => { calls.push(["sourceVersionFile", ...args]); if (fail.sourceVersionFile) throw fail.sourceVersionFile; return { blob: new Blob(["plan,month"]), name: "plans-v2.csv" }; },
  sourceAddAndImport: write("sourceAddAndImport"), sourceRemove: write("sourceRemove"), sourceRestore: write("sourceRestore"),
};
const missing = () => apiError(404, "not_found", "not_found");
const backdrop = () => document.createElement("div");
const all = (root) => [...root.walk()];
const buttons = (root, word) => all(root).filter((n) => n.tagName === "BUTTON" && n.textContent.trim() === word);
const byLabel = (root, label) => all(root).find((n) => n.attrs && n.attrs["aria-label"] === label) || null;
function setup(hash, { phone = false, can = () => true } = {}) {
  const frame = phone ? createPhoneFrame({ backdrop }) : createDesktopFrame({ backdrop });
  const before = (frame.el.listeners.keydown || []).length;
  const nav = [];
  const reads = createReads({ api });
  const ctx = { route: R.parse(hash), layout: phone ? "phone" : "desk", reads, api, prefs: {}, service: { state: "ready", command: null, message: null },
    chrome: null, panel: null, projects: [], address: "", frame, handlers: {}, agentLook: undefined,
    go: (h) => nav.push(["go", h]), replace: (h) => nav.push(["replace", h]), close: (to) => nav.push(to === undefined ? ["close"] : ["close", to]), reload: () => {}, can: (op) => can(op) };
  const m = mount(ctx);
  const capture = (frame.el.listeners.keydown || []).slice(before);
  const panel = () => (phone ? (frame.shell.sheet.content() || {}).el || null : frame.overlay.children[0] || null);
  const go = (h) => { ctx.route = R.parse(h); m.update(ctx); };
  const escape = (node) => { for (const fn of capture) fn({ key: "Escape" }); for (const fn of node.listeners.keydown || []) fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }); };
  return { frame, ctx, m, nav, reads, panel, go, escape, redraw: () => m.update(ctx) };
}
const file = (name, text) => ({ name, size: new TextEncoder().encode(text).length, arrayBuffer: async () => new TextEncoder().encode(text).buffer });
const choose = (root, files) => { const input = all(root).find((n) => n.tagName === "INPUT" && n.attrs.type === "file"); input.files = files; (input.listeners.change || []).forEach((fn) => fn({})); };
"""


def mount_run(tmp_path: Path, body: str, sources=SOURCES, reminders=REMINDERS, projects=PROJECTS, **values) -> dict:
    gaps = {"PLATFORMS": PLATFORMS, "CONFIG": CONFIG, "LEAVES": LEAVES, "INTERPRETER": INTERPRETER, "RECIPIENTS": RECIPIENTS, "VERSIONS": VERSIONS,
            "CONNECTIONS": CONNECTIONS, "BROWSE": BROWSE, "FOLDER": FOLDER}
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"PROJECTS": projects, "SOURCES": sources, "REMINDERS": reminders, "PID": PID, "SID": SID,
                                                                       **gaps, **values}.items())
    return run_node(tmp_path, consts + HARNESS + body + "\nconsole.log(JSON.stringify(out));\n")


@needs_node
def test_the_archive_stands_in_the_frames_drawer_and_reads_the_sources_once(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
const p = t.panel();
out.inDrawer = p !== null && t.frame.overlay.attrs.class.includes("is-drawer");
out.text = p.textContent;
out.reads = calls.filter((c) => c[0] === "sources").map((c) => c[1]);
out.newSource = buttons(p, "New source").length;
out.kinds = KINDS;
const row = all(p).find((n) => n.attrs && n.attrs["data-id"] === SOURCES.sources[0].id);
row.click();
out.nav = t.nav.slice();
t.m.dispose();
out.afterDispose = { overlay: t.frame.overlay.children.length, nav: t.nav.length };
""")
    assert out["inDrawer"], "the panel stands in the base's frame, which the screen did not build (D-2)"
    for src in SOURCES["sources"]:
        assert src["id"] in out["text"]
    assert out["reads"] == [PID], "one read of the project's sources, and of nothing else"
    assert out["newSource"] == 1, "New source, since the page may add a source"
    assert out["kinds"] == ["channel", "archive", "source", "reminders"]
    assert out["nav"] == [["go", f"#/p/{PID}/object/source/{SID}"]], "a row opens its source's route"
    assert out["afterDispose"] == {"overlay": 0, "nav": 1}, "the route closing takes the panel away and tells nobody"


@needs_node
def test_new_source_registers_then_imports_the_file_and_returns_to_the_list_with_its_line(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
buttons(t.panel(), "New source")[0].click();
out.view = t.panel().attrs["aria-label"];
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, TEXT)]);
out.short = all(t.panel()).find((n) => n.tagName === "INPUT" && n.attrs.type === "text").value;
buttons(t.panel(), "Add source")[0].click();
await settle(); t.redraw();
out.writes = calls.filter((c) => c[0] !== "sources" && c[0] !== "projects");
out.after = t.panel().attrs["aria-label"];
out.text = t.panel().textContent;
""", NAME=CHOSEN_NAME, TEXT=CHOSEN_BYTES.decode())
    assert out["view"] == "Archive, New source", "New source opens its view in the Archive's panel"
    assert out["short"] == "spring-prices", "the short name is offered from the file's name"
    assert out["writes"] == [
        ["sourceAddAndImport", PID, {"source_id": "spring-prices", "name": CHOSEN_NAME, "content_base64": base64.b64encode(CHOSEN_BYTES).decode()}],
    ], "source-add-and-import (G-30) with the file's bytes, in one request, and nothing else"
    assert out["after"] == "Archive" and "Source added: spring-prices." in out["text"]


@needs_node
def test_add_source_reads_adding_and_is_off_while_the_request_is_in_flight_and_is_restored_after(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
let release;
replies.sourceAddAndImport = () => new Promise((resolve) => { release = resolve; });
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, TEXT)]);
buttons(t.panel(), "Add source")[0].click();
await settle();
const busy = buttons(t.panel(), "Adding...")[0];
out.during = { idle: buttons(t.panel(), "Add source").length, busy: Boolean(busy), disabled: busy ? ("disabled" in busy.attrs) : null,
  aria: busy ? busy.attrs["aria-busy"] : null };
release({});
await settle(); t.redraw();
out.after = { adding: buttons(t.panel(), "Adding...").length, text: t.panel().textContent };
// a refusal restores the label too
replies.sourceAddAndImport = () => { throw apiError(409, "refused", "spring-prices is already a source."); };
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, TEXT)]);
buttons(t.panel(), "Add source")[0].click();
await settle(); t.redraw();
const again = buttons(t.panel(), "Add source")[0];
out.refused = { adding: buttons(t.panel(), "Adding...").length, again: Boolean(again), disabled: again ? ("disabled" in again.attrs) : null };
""", NAME=CHOSEN_NAME, TEXT=CHOSEN_BYTES.decode())
    assert out["during"] == {"idle": 0, "busy": True, "disabled": True, "aria": "true"}, out["during"]
    assert out["after"]["adding"] == 0 and "Source added: spring-prices." in out["after"]["text"], out["after"]
    assert out["refused"] == {"adding": 0, "again": True, "disabled": False}, out["refused"]


@needs_node
def test_upload_new_version_reads_uploading_while_the_request_is_in_flight_and_is_restored_after(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SID).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
const p = () => t.panel();
buttons(p(), "Upload new version")[0].click();
choose(p(), [file("new.csv", "x,y")]);
let release;
replies.sourceImport = () => new Promise((resolve) => { release = resolve; });
buttons(p(), "Upload")[0].click();
await settle();
const busy = buttons(p(), "Uploading...")[0];
out.during = { idle: buttons(p(), "Upload").length, busy: Boolean(busy), disabled: busy ? ("disabled" in busy.attrs) : null, aria: busy ? busy.attrs["aria-busy"] : null };
release({ imported: true, version: 2 });
await settle(); t.redraw();
out.after = { uploading: buttons(p(), "Uploading...").length, kept: p().textContent.includes("Version 2 kept.") };
// a refusal restores the label too
buttons(p(), "Upload new version")[0].click();
choose(p(), [file("again.csv", "x,y")]);
replies.sourceImport = () => { throw apiError(409, "refused", "That file was refused."); };
buttons(p(), "Upload")[0].click();
await settle(); t.redraw();
const again = buttons(p(), "Upload")[0];
out.refused = { uploading: buttons(p(), "Uploading...").length, again: Boolean(again), disabled: again ? ("disabled" in again.attrs) : null };
""")
    assert out["during"] == {"idle": 0, "busy": True, "disabled": True, "aria": "true"}, out["during"]
    assert out["after"] == {"uploading": 0, "kept": True}, out["after"]
    assert out["refused"]["uploading"] == 0 and out["refused"]["again"] is True, out["refused"]


@needs_node
def test_a_service_without_add_and_import_gets_source_add_then_source_import(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
fail.sourceAddAndImport = missing();
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, TEXT)]);
buttons(t.panel(), "Add source")[0].click();
await settle(); t.redraw();
out.writes = calls.filter((c) => !["sources", "projects"].includes(c[0]));
out.text = t.panel().textContent;
""", NAME=CHOSEN_NAME, TEXT=CHOSEN_BYTES.decode())
    content = base64.b64encode(CHOSEN_BYTES).decode()
    assert out["writes"] == [
        ["sourceAddAndImport", PID, {"source_id": "spring-prices", "name": CHOSEN_NAME, "content_base64": content}],
        ["sourceAdd", PID, "spring-prices", "file", CHOSEN_NAME, {}],
        ["sourceImport", PID, "spring-prices", PLAIN_NAME, content],
    ], "a 404 with no sentence (an older service): source-add, then source-import with the file's bytes (the files route); the origin is the person's own name, the file goes under its plain name"
    assert "Source added: spring-prices." in out["text"]


@needs_node
def test_the_source_panels_upload_sends_the_chosen_file_under_its_plain_name(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SID).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
const p = () => t.panel();
buttons(p(), "Upload new version")[0].click();
choose(p(), [file(NAME, "x,y")]);
replies.sourceImport = () => ({ imported: true, version: 2 });
buttons(p(), "Upload")[0].click();
await settle(); t.redraw();
out.writes = calls.filter((c) => c[0] === "sourceImport");
out.uploaded = p().textContent.includes("Version 2 kept.");
""", NAME="Pre\u00e7os (novo).csv")
    assert out["writes"] == [["sourceImport", PID, SID, "Precos-novo.csv", base64.b64encode(b"x,y").decode()]], out["writes"]
    assert out["uploaded"], "the panel says the new version was kept"


@needs_node
def test_an_upload_over_the_services_cap_is_refused_with_the_cap_rounded_down(tmp_path):
    """1,990,000 bytes are "1.9 MB" as a limit and "2.0 MB" as a size."""
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SID).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
buttons(t.panel(), "Upload new version")[0].click();
choose(t.panel(), [{ name: "big.pdf", size: 2000000 }]);
out.text = t.panel().textContent;
""", sources={**SOURCES, "caps": {**SOURCES["caps"], "original_bytes": 1990000}})
    assert f"big.pdf is larger than {phrases.size(1990000, limit=True)}." in out["text"], out["text"]


@needs_node
def test_a_picker_opens_a_folder_checks_an_item_and_adds_it_by_its_provider_and_id(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("OneDrive")).click();
await settle(); t.redraw();
out.onedrive = t.panel().textContent;
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("Google Drive")).click();
await settle(); t.redraw();
out.listing = t.panel().textContent;
byLabel(t.panel(), "Open the folder " + BROWSE.items[0].name).click();
await settle(); t.redraw();
out.inFolder = t.panel().textContent;
const box = all(t.panel()).find((n) => n.tagName === "INPUT" && n.attrs.type === "checkbox" && n.attrs["aria-label"] === FOLDER.items[0].name);
box.checked = true;
(box.listeners.change || []).forEach((fn) => fn({}));
out.short = all(t.panel()).find((n) => n.tagName === "INPUT" && n.attrs.type === "text").value;
buttons(t.panel(), "Add source")[0].click();
await settle(); t.redraw();
out.reads = calls.filter((c) => c[0] === "sourceBrowse").map((c) => c.slice(2));
out.writes = calls.filter((c) => c[0] === "sourceAddAndImport");
out.after = t.panel().attrs["aria-label"];
out.text = t.panel().textContent;
""")
    assert CONNECTIONS["connections"][1]["command"]["command"] in out["onedrive"], "OneDrive not connected: the terminal's command (G-31)"
    for item in BROWSE["items"]:
        assert item["name"] in out["listing"]
    assert BROWSE["items"][2]["reason"] in out["listing"], "an item the service refuses says why"
    assert FOLDER["items"][0]["name"] in out["inFolder"] and "My Drive" in out["inFolder"], "the folder's listing, under its crumbs"
    assert out["short"] == "survey"
    assert out["reads"] == [["google-drive", {}], ["google-drive", {"folder": "d-1"}]], "one listing read per place and folder opened"
    assert out["writes"] == [["sourceAddAndImport", PID, {"source_id": "survey", "provider": "google-drive", "item": "d-5"}]], \
        "the item checked, added by its provider and its id (G-30)"
    assert out["after"] == "Archive" and "Source added: survey." in out["text"]


@needs_node
def test_a_refused_add_keeps_the_file_with_the_services_sentence(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, "a"), file("Other.csv", "b")]);
fail.sourceAddAndImport = apiError(409, "refused", "spring-prices is already a source.");
buttons(t.panel(), "Add 2 sources")[0].click();
await settle(); t.redraw();
out.view = t.panel().attrs["aria-label"];
out.text = t.panel().textContent;
out.imports = calls.filter((c) => c[0] === "sourceImport" || c[0] === "sourceAdd").length;
""", NAME=CHOSEN_NAME)
    assert out["view"] == "Archive, New source", "a file refused keeps the view open"
    assert "spring-prices is already a source." in out["text"], "the service's own sentence under the refused file"
    assert out["imports"] == 0, "nothing is imported into a source the service did not register"


@needs_node
def test_the_source_panel_wires_upload_check_describe_and_remove_to_their_operations(tmp_path):
    other = copy.deepcopy(SOURCES)
    other["sources"].append({**copy.deepcopy(SOURCE), "id": f"{SID}-page", "type": "notion", "origin": "notion:page"})
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SID).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
const p = () => t.panel();
out.back = p().textContent.includes("Back to Archive");
out.title = p().attrs["aria-label"];
buttons(p(), "Upload new version")[0].click();
choose(p(), [file("prices.csv", "x,y")]);
replies.sourceImport = () => ({ imported: true, version: 2 });
buttons(p(), "Upload")[0].click();
await settle(); t.redraw();
out.uploaded = p().textContent.includes("Version 2 kept.");
byLabel(p(), "Edit description").click();
all(p()).find((n) => n.tagName === "TEXTAREA").value = "The price list.";
buttons(p(), "Save")[0].click();
await settle(); t.redraw();
out.saved = p().textContent.includes("Description saved.");
// every version, each kept one with Download: the original file is read, and saved under the name the service gave
out.versions = VERSIONS.versions.every((v) => p().textContent.includes(`v${v.version} · ${v.name}`));
const made = []; const make = document.createElement;
document.createElement = (tag, ...rest) => { const n = make.call(document, tag, ...rest); if (String(tag).toLowerCase() === "a") made.push(n); return n; };
byLabel(p(), `Download v${VERSIONS.versions[0].version} ${VERSIONS.versions[0].name}`).click();
out.saving = [buttons(p(), "Downloading...").length, buttons(p(), "Downloading...").every((b) => b.attrs["aria-disabled"] === "true" && b.attrs.disabled === undefined)];
await settle();
document.createElement = make;
const link = made.find((n) => n.download);
out.link = [link.download, link.target || null, String(link.href).startsWith("blob:")];
fail.sourceVersionFile = apiError(409, "refused", "Version 2 no longer has its file: only the newest versions keep theirs.");
buttons(p(), "Download")[0].click(); await settle();
out.refusedFile = [p().textContent.includes("Version 2 no longer has its file: only the newest versions keep theirs."), buttons(p(), "Download")[0].attrs["aria-disabled"] === undefined];
fail.sourceVersionFile = apiError(200, "internal", "The service answered with bytes this page could not read.");
buttons(p(), "Download")[0].click(); await settle();
out.cut = p().textContent.includes(`The download of v2 ${VERSIONS.versions[0].name} stopped before its end. Try again.`);
fail.sourceVersionFile = null;
out.opened = calls.filter((c) => c[0] === "sourceVersionFile");
out.leaves = LEAVES.sources.file.never.every((w) => p().textContent.includes(w));
// Back to Archive goes to the Archive's route
all(p()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("Back to Archive")).click();
out.backNav = t.nav[t.nav.length - 1];
t.go(out.backNav[1]);
await settle(); t.redraw();
all(p()).find((n) => n.attrs && n.attrs["data-id"] === SID).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
// Remove from Archive (G-28): source-remove, then the Archive, whose line says so with Undo
buttons(p(), "Remove from Archive")[0].click();
await settle();
out.removeNav = t.nav[t.nav.length - 1];
SOURCES.removed = [{ id: SID, origin: "x", description: null, removed_at: "2026-10-11T09:00:00Z" }];
t.go(out.removeNav[1]);
await t.reads.reload("write"); await settle(); t.redraw();
out.removedLine = p().textContent.includes(`${SID} was removed.`);
buttons(p(), "Undo")[0].click();
await settle(); t.redraw();
out.undone = p().textContent.includes(`${SID} is back in the Archive.`);
// a source read from elsewhere: Check for updates is source-refresh with no body
t.go(R.objectHash(PID, "source", ID2));
await settle(); t.redraw();
replies.sourceRefresh = () => ({ refreshed: false, changed: false, version: 1 });
buttons(p(), "Check for updates")[0].click();
await settle(); t.redraw();
out.checked = p().textContent.includes("No change since version 1.");
out.writes = calls.filter((c) => !["sources", "projects", "sourceVersions", "whatLeaves", "sourceVersionFile"].includes(c[0]));
""", sources=other, ID2=f"{SID}-page")
    assert out["back"] and out["title"] == f"Source {SID}", "a source opened from the Archive has Back to Archive"
    assert out["uploaded"] and out["saved"]
    assert out["versions"] and out["leaves"], "every version and what never leaves (G-10)"
    assert [c[:4] for c in out["opened"]] == [["sourceVersionFile", PID, SID, VERSIONS["versions"][0]["version"]]] * 3, "Download reads that version's original file"
    assert out["saving"] == [2, True] and out["link"] == ["plans-v2.csv", None, True], "the file is saved under the service's name, never opened in a tab of the page's origin"
    assert out["refusedFile"] == [True, True] and out["cut"], "the service's own sentence; a download that stopped says so"
    assert out["backNav"] == ["close", f"#/p/{PID}/object/archive/sources"], \
        "Back to Archive goes back by the close rule, never a pushed entry the browser's Back would reopen the source from (B8)"
    assert out["removeNav"] == ["close", f"#/p/{PID}/object/archive/sources"] and out["removedLine"] and out["undone"], \
        "Remove from Archive, then the Archive with its line; Undo restores it"
    assert out["checked"]
    assert out["writes"] == [
        ["sourceImport", PID, SID, "prices.csv", base64.b64encode(b"x,y").decode()],
        ["sourceDescribe", PID, SID, "The price list."],
        ["sourceRemove", PID, SID],
        ["sourceRestore", PID, SID],
        ["sourceRefresh", PID, f"{SID}-page"],
    ], "each control calls the one operation its row names, with what was drawn and typed"


@needs_node
def test_without_the_sources_permissions_no_write_control_is_drawn(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"), { can: (op) => !op.startsWith("source") && !op.startsWith("remind") });
await settle(); t.redraw();
out.archive = buttons(t.panel(), "New source").length;
t.go(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
out.source = ["Upload new version", "Remove from Archive"].map((w) => buttons(t.panel(), w).length);
out.pencil = byLabel(t.panel(), "Edit description");
t.go(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
out.reminders = ["New reminder", "Forget", "Restore"].map((w) => buttons(t.panel(), w).length);
""")
    assert out["archive"] == 0 and out["source"] == [0, 0] and out["pencil"] is None
    assert out["reminders"] == [0, 0, 0], "the page's permissions withhold the reminders' writes: no write control"


@needs_node
def test_the_reminders_forget_restore_and_set_send_their_operations_and_draw_the_answers(tmp_path):
    first = REMINDERS["open"][0]
    missed = REMINDERS["not_sent"][0]
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
const p = () => t.panel();
out.title = p().attrs["aria-label"];
out.text = p().textContent;
const firstText = REMINDERS.open[0].text;
replies.reminderForget = (pid, id) => {
  const gone = REMINDERS.open.find((r) => r.id === id);
  REMINDERS.open = REMINDERS.open.filter((r) => r.id !== id);      // the service's next read no longer lists it as waiting
  return { reminder: { ...gone, status: "cancelled" }, reply: `Reminder ${id} forgotten.` };
};
buttons(p(), "Forget")[0].click();
await settle(); await t.reads.reload("write"); t.redraw();
const notSent = all(p()).find((n) => n.attrs && n.attrs.role === "tabpanel" && n.attrs["aria-label"] === "Not sent");
out.listed = notSent.textContent.includes(`#${FIRST} · ${firstText}`);
replies.reminderRestore = (pid, id) => {
  if (id === MISSED) return { none: true };
  const back = { id: 99, due: "2026-10-01 11:00", zone: "UTC", status: "open", for: "x", text: firstText };
  REMINDERS.open = [back];      // the service's next read lists the new reminder as waiting
  return { reminder: back, reply: "Back as 99." };
};
const restoreOf = (word) => {
  const li = all(p()).filter((n) => n.tagName === "LI").find((n) => n.textContent.includes(word));
  return buttons(li, "Restore")[0];
};
restoreOf(`#${MISSED} ·`).click();
await settle(); t.redraw();
out.nothing = p().textContent.includes(NOTHING_BACK);
restoreOf(`#${FIRST} ·`).click();
await settle(); await t.reads.reload("write"); t.redraw();
out.back = p().textContent.includes("Back as 99.");
buttons(p(), "New reminder")[0].click();
out.form = { error: p().textContent.includes(NEEDS_NEWER), set: buttons(p(), "Set reminder")[0].attrs["aria-disabled"] === "true",
  options: all(p()).filter((n) => n.tagName === "OPTION").map((n) => [n.attrs.value, n.textContent]) };
out.writes = calls.filter((c) => !["reminders", "projects", "reminderRecipients"].includes(c[0]));
""", FIRST=first["id"], MISSED=missed["id"])
    assert out["title"] == "Reminders"
    for rem in REMINDERS["open"]:
        assert rem["text"] in out["text"]
    assert out["listed"], "the reminder forgotten stands under Not sent, where Restore brings it back"
    assert out["nothing"], "a missed reminder answers nothing to bring back: the row says why"
    assert out["back"]
    assert out["form"] == {"error": False, "set": True, "options": [["", "Choose a person"], ["a1b2c3d4e5f6", "Telegram 1 (staff)"], ["0f1e2d3c4b5a", "Telegram 2 (staff)"]]}, \
        "the people of the read by reference; Set reminder stays off until the time and the text are given"
    assert out["writes"] == [["reminderForget", PID, first["id"]], ["reminderRestore", PID, missed["id"]], ["reminderRestore", PID, first["id"]]]


SET_REMINDER = r"""
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
fail.remind = apiError(409, "refused", "the recipient does not hold the group reminders");
buttons(t.panel(), "New reminder")[0].click();
out.missing = t.panel().textContent.includes(NEEDS_NEWER);
const time = all(t.panel()).find((n) => n.tagName === "INPUT");
const text = all(t.panel()).find((n) => n.tagName === "TEXTAREA");
const select = all(t.panel()).find((n) => n.tagName === "SELECT");
time.value = "10:00"; text.value = "Call the supplier."; select.value = TO;
for (const n of [time, text, select]) (n.listeners.input || []).forEach((fn) => fn({}));
const set = buttons(t.panel(), "Set reminder")[0];
set.click();
await settle(); t.redraw();
out.refused = t.panel().textContent.includes("the recipient does not hold the group reminders");
out.kept = (all(t.panel()).find((n) => n.tagName === "TEXTAREA") || {}).textContent;
out.writes = calls.filter((c) => c[0] === "remind");
"""


@needs_node
def test_set_reminder_sends_remind_with_the_recipients_reference_and_a_refusal_keeps_what_was_typed(tmp_path):
    ref = RECIPIENTS["recipients"][1]["ref"]
    out = mount_run(tmp_path, SET_REMINDER, TO=ref)
    assert [len(w[4].pop("press")) for w in out["writes"]] == [32], "and the press id of the button"
    assert out["writes"] == [["remind", PID, "10:00", "Call the supplier.", {"to": ref}]], "remind with the time, the text and the person's reference"
    assert out["refused"] and out["kept"] == "Call the supplier.", "the service's sentence, and the form keeps what was typed"
    assert out["missing"] is False


@needs_node
def test_no_answer_to_set_reminder_says_it_may_be_set_and_reads_the_list_again(tmp_path):
    out = mount_run(tmp_path, SET_REMINDER.replace('apiError(409, "refused", "the recipient does not hold the group reminders")', 'apiError(0, "network", "The service could not be reached.")')
                    + 'out.maybe = t.panel().textContent.includes("No answer came, so the reminder may have been set. Look under Waiting before you set it again.");\n'
                      'out.reads = calls.filter((c) => c[0] === "reminders").length;\n', TO=RECIPIENTS["recipients"][1]["ref"])
    assert out["maybe"] and not out["refused"] and out["kept"] == "Call the supplier." and out["reads"] >= 2, out


@needs_node
def test_a_reminder_set_says_the_day_the_hour_the_zone_and_the_person(tmp_path):
    out = mount_run(tmp_path, SET_REMINDER.replace('fail.remind = apiError(409, "refused", "the recipient does not hold the group reminders");',
                                                   'replies.remind = () => ({ reminder: { id: 41, for: "Telegram 2 (staff)" }, reply: "Reminder #41 set for 2026-10-19 10:00 (BRT)." });')
                    + 'out.said = t.panel().textContent.includes("Reminder #41 set for 2026-10-19 10:00 (BRT). It goes to Telegram 2 (staff).");\n', TO=RECIPIENTS["recipients"][1]["ref"])
    assert out["said"], out


@needs_node
def test_without_the_recipients_read_no_new_reminder_is_offered_and_forget_and_restore_stay(tmp_path):
    first = REMINDERS["open"][0]
    out = mount_run(tmp_path, r"""
fail.reminderRecipients = missing();
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
const p = () => t.panel();
out.buttons = ["New reminder", "Forget", "Restore"].map((w) => buttons(p(), w).length > 0);
out.line = p().textContent.includes("New reminders cannot be set here yet.");
buttons(p(), "Forget")[0].click(); await settle(); t.redraw();
buttons(p(), "Restore")[0].click(); await settle(); t.redraw();
out.writes = calls.filter((c) => !["reminders", "projects", "reminderRecipients"].includes(c[0])).map((c) => c[0]);
const only = setup(R.objectHash(PID, "reminders", "project"), { can: (op) => op !== "remind" });
fail.reminderRecipients = null;
await settle(); only.redraw();
out.withheld = ["New reminder", "Forget", "Restore"].map((w) => buttons(only.panel(), w).length > 0);
""")
    assert out["buttons"] == [False, True, True], "no New reminder, in the head or in the empty list"
    assert out["line"]
    assert out["writes"] == ["reminderForget", "reminderRestore"]
    assert out["withheld"] == [False, True, True], "a policy that withholds only remind leaves Forget and Restore"


@needs_node
def test_the_channel_panel_draws_its_platform_senders_and_what_leaves_from_their_reads(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "channel", PLATFORM));
await settle(); t.redraw();
out.text = t.panel().textContent;
out.reads = calls.map((c) => c[0]);
""", PLATFORM=PLATFORM)
    row = PLATFORMS["platforms"][0]
    for words in (row["paused_reason"], row["mend"]["command"], "staff", CONFIG["widening"][0]["means"], LEAVES["platforms"][PLATFORM]["never"][0],
                  "The interpreter reads this channel's lines."):
        assert words in out["text"], words
    assert NEEDS_NEWER not in out["text"]
    assert sorted(set(out["reads"])) == ["configRead", "interpreterStatus", "platforms", "projects", "whatLeaves"], "the channel's reads, each once"
    assert len(out["reads"]) == len(set(out["reads"]))


@needs_node
def test_a_service_without_the_platforms_read_draws_the_bridge_state_of_the_project_list(tmp_path):
    out = mount_run(tmp_path, r"""
fail.platforms = missing();
const t = setup(R.objectHash(PID, "channel", "telegram"));
await settle(); t.redraw();
out.text = t.panel().textContent;
""", projects={**PROJECTS, "messaging": {"platform": "telegram", "state": "stopped", "exit_code": 4}})
    assert "Telegram is answered by another copy of openhora. The rest of this panel needs a newer version of openhora." in out["text"]
    assert "Try again" in out["text"]


@needs_node
def test_close_goes_to_the_parent_and_an_escape_is_left_to_the_shell(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
byLabel(t.panel(), "Close").click();
out.close = t.nav.slice();
t.nav.length = 0;
t.redraw();
// Escape inside the panel: the shell's Escape (this mount's escape answers false) closes to the parent, so the mount does not
t.escape(t.panel());
out.answer = t.m.escape({ step: "drawer" });
await settle();
out.shellTook = t.nav.slice();
// Back to Archive by Escape is the mount's whole step
t.nav.length = 0;
t.go(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SOURCES.sources[0].id).click();
t.go(t.nav[t.nav.length - 1][1]);
await settle(); t.redraw();
t.nav.length = 0;
t.escape(t.panel());
out.backAnswer = t.m.escape({ step: "drawer" });
await settle();
out.backNav = t.nav.slice();
""")
    assert out["close"] == [["close"]], "Close goes to the route's parent"
    assert out["answer"] is False and out["shellTook"] == [], "a close by Escape is left to the shell, never done twice"
    assert out["backAnswer"] is True and out["backNav"] == [["close", f"#/p/{PID}/object/archive/sources"]], "Escape on a source goes back to the Archive"


@needs_node
def test_on_the_phone_the_panel_opens_in_the_sheet_and_a_new_project_reads_its_own_sources(tmp_path):
    other = "0" * 11 + "1"
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"), { phone: true });
await settle(); t.redraw();
out.inSheet = t.panel() !== null && t.frame.shell.sheet.content().el === t.panel();
t.go(R.objectHash(OTHER, "archive", "sources"));
await settle(); t.redraw();
out.reads = calls.filter((c) => c[0] === "sources").map((c) => c[1]);
""", OTHER=other)
    assert out["inSheet"], "on the phone the panel stands in the shell's bottom sheet"
    assert out["reads"] == [PID, other], "another project's route reads that project's sources"



@needs_node
def test_a_field_with_typed_text_keeps_escape_and_the_panel_stays(tmp_path):
    """B2: in the reminders panel a field holding typed text keeps Escape (the plan's section 2.3): the press stops at the panel, so the panel neither
    closes nor sends the route anywhere, later or now (no close after the shell left the press alone); an empty field lets the panel close."""
    out = mount_run(tmp_path, PRESS + r"""
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
buttons(t.panel(), "New reminder")[0].click();
await settle(); t.redraw();
const panel = t.panel();
const field = all(panel).find((n) => n.tagName === "TEXTAREA");
field.value = "Call the printer about the flyers";
const typed = pressKey(field, "Escape");
await settle();
out.typed = { reached: typed.reached, nav: t.nav.slice(), shown: t.panel() === panel, value: field.value };
field.value = "";
const empty = pressKey(field, "Escape");
out.answer = t.m.escape({ step: "drawer" });
await settle();
out.empty = { reached: empty.reached, nav: t.nav.slice() };
""")
    assert out["typed"] == {"reached": False, "nav": [], "shown": True, "value": "Call the printer about the flyers"}, \
        "a typed field keeps Escape: the panel stays with the text and the route stays"
    assert out["empty"]["reached"] is True and out["answer"] is False and out["empty"]["nav"] == [], \
        "an empty field lets Escape close the panel, and its close is the shell's (this mount's escape answers false)"


ZONED = r"""
import { dayWords, stampWords } from "@JS@/app/models/places.js";
console.log(JSON.stringify({ day: dayWords("2026-10-11T01:30:00Z"), stamp: stampWords("2026-10-11T01:30:00Z"),
  plain: [dayWords("2026-10-11"), stampWords("2026-10-11")], none: [dayWords("soon"), stampWords(null)] }));
"""


@needs_node
def test_a_sources_time_is_in_the_persons_zone(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "America/Sao_Paulo")
    out = run_node(tmp_path, ZONED)
    assert [out["day"], out["stamp"]] == ["10 Oct", "10 Oct 2026 22:30"]


@needs_node
def test_a_date_with_no_time_is_never_moved(tmp_path, monkeypatch):
    for zone in ("America/Sao_Paulo", "Pacific/Kiritimati"):
        monkeypatch.setenv("TZ", zone)
        out = run_node(tmp_path, ZONED)
        assert out["plain"] == ["11 Oct", "11 Oct 2026"] and out["none"] == ["", ""]


MANY = {"source": SID, "total": 5, "versions": [{"version": n, "name": "plans.csv", "type": "csv", "bytes": 9, "label": "import", "at": "2026-10-01T09:00:00Z", "kept": True}
                                                  for n in (5, 4, 3, 2, 1)]}


@needs_node
def test_a_download_keeps_what_was_opened_and_an_answer_that_comes_late_is_dropped(tmp_path):
    out = mount_run(tmp_path, r"""
const waits = []; const asked = [];
api.sourceVersions = answer("sourceVersions", MANY);
api.sourceVersionFile = (p, id, v, o) => new Promise((done, fail_) => { asked.push({ v, signal: o && o.signal }); waits.push({ done, fail_ }); });
const made = []; const make = document.createElement;
document.createElement = (tag, ...rest) => { const n = make.call(document, tag, ...rest); if (String(tag).toLowerCase() === "a") made.push(n); return n; };
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
const p = () => t.panel();
const hidden = () => all(p()).filter((n) => n.tagName === "LI" && n.hidden).length;
buttons(p(), "Upload new version")[0].click();
buttons(p(), "Show all 5")[0].click();
byLabel(p(), "Download v1 plans.csv").click();
out.busy = [hidden(), buttons(p(), "Show all 5").length, all(p()).find((n) => n.attrs && String(n.attrs.class).includes("wb-blk-pl-upload")).hidden];
buttons(p(), "Downloading...")[0].click();
byLabel(p(), "Download v2 plans.csv").click();
out.oneAtATime = asked.map((a) => a.v);
t.go(R.objectHash(PID, "archive", "sources")); await settle();
t.go(R.objectHash(PID, "source", SID)); await settle(); t.redraw();
out.aborted = asked[0].signal.aborted;
out.fresh = buttons(p(), "Downloading...").length;
waits[0].done({ blob: new Blob(["x"]), name: "a-v1.csv" }); await settle();
out.saved = made.filter((n) => n.download).length;
buttons(p(), "Download")[0].click();
waits[1].fail_(apiError(412, "not_accepted", "run accept-config /srv/x")); await settle();
out.waits = p().textContent;
""", MANY=MANY)
    assert out["busy"] == [0, 0, False], "the older versions and the open upload stay as they were while a file is read"
    assert out["oneAtATime"] == [1], "one download at a time"
    assert out["aborted"] is True and out["fresh"] == 0 and out["saved"] == 0, "the answer of a panel that was left saves nothing"
    assert "/srv/x" not in out["waits"] and "accept-config" not in out["waits"]


# --- after review 1 of the versions (PAGE-HALVES) ----------------------------------------------------------------------------------------

WAITS = "This project's settings wait to be accepted. Until then its agents do not work."
MAIL_SOURCES = {**SOURCES, "sources": [{**SOURCE, "type": "mail"}]}


@needs_node
def test_a_download_refused_with_412_says_the_project_waits_only_when_the_answer_means_it(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
const press = async (error) => { fail.sourceVersionFile = error; buttons(t.panel(), "Download")[0].click(); await settle(); return all(t.panel()).find((n) => String(n.attrs && n.attrs.class).includes("wb-blk-pl-openerr")).textContent; };
out.plain = await press(apiError(412, "not_configured", "the folder /srv/x is not set"));
out.command = await press(Object.assign(apiError(412, "not_accepted", "run accept-config /srv/x"), { next: "accept-config /srv/x" }));
t.ctx.service = { state: "not-accepted", accepted: false, command: null, message: null };
out.listed = await press(apiError(412, "not_accepted", "run accept-config /srv/x"));
""")
    assert out["plain"] == "This could not be read.", "a 412 with no command, of a project listed as accepted, is not a project that waits (W2-191)"
    assert out["command"] == WAITS and out["listed"] == WAITS


@needs_node
def test_the_two_rights_of_the_page_are_asked_before_a_download_is_offered(tmp_path):
    out = mount_run(tmp_path, r"""
const count = async (can, sources) => {
  api.sources = answer("sources", sources);
  const t = setup(R.objectHash(PID, "source", SID), { can });
  await settle(); t.redraw();
  return all(t.panel()).filter((n) => n.tagName === "BUTTON" && n.textContent.trim() === "Download").length > 0;
};
out.both = await count(() => true, MAIL);
out.noFile = await count((op) => op !== "source-version-file", SOURCES);
out.noMail = await count((op) => op !== "mail-read", MAIL);
out.fileOfAFile = await count((op) => op !== "mail-read", SOURCES);
""", MAIL=MAIL_SOURCES)
    assert out == {"both": True, "noFile": False, "noMail": False, "fileOfAFile": True}


@needs_node
def test_a_saved_files_address_stays_until_the_next_one_and_a_refusal_reads_the_list_again(tmp_path):
    out = mount_run(tmp_path, r"""
const made = []; const gone = [];
URL.createObjectURL = () => { made.push(`blob:${made.length}`); return made[made.length - 1]; };
URL.revokeObjectURL = (u) => { gone.push(u); };
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
const press = async () => { buttons(t.panel(), "Download")[0].click(); await settle(); };
await press();
out.first = [...gone];
await press();
out.second = [...gone];
const reads = () => calls.filter((c) => c[0] === "sourceVersions").length;
const before = reads();
fail.sourceVersionFile = apiError(409, "refused", "Version 2 no longer has its file: only the newest versions keep theirs.");
await press();
out.again = reads() - before;
""")
    assert out["first"] == [], "the address is not given back at once: the browser is still saving"
    assert out["second"] == ["blob:0"]
    assert out["again"] == 1, "a file cleaned meanwhile loses its Download"


@needs_node
def test_the_description_opened_with_the_pencil_stays_open_when_the_panel_is_drawn_again(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
byLabel(t.panel(), "Edit description").click();
buttons(t.panel(), "Download")[0].click();
await settle(); t.redraw();
out.open = all(t.panel()).find((n) => String(n.attrs && n.attrs.class).includes("wb-blk-pl-edit")).hidden === false;
""")
    assert out["open"] is True


@needs_node
def test_a_late_read_of_the_versions_says_loading_under_the_sources_title(tmp_path):
    out = mount_run(tmp_path, r"""
let done;
api.sourceVersions = () => new Promise((ok) => { done = ok; });
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
t.go(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
out.late = [t.panel().attrs["aria-label"], all(t.panel()).find((n) => n.tagName === "H2").textContent, t.panel().textContent.includes("Loading..."), t.panel().textContent.includes("Remove from Archive")];
done(VERSIONS); await settle(); t.redraw();
out.read = [t.panel().textContent.includes("Loading..."), t.panel().textContent.includes("Remove from Archive")];
""")
    assert out["late"] == [f"Source {SID}", SID, True, False], "the panel opened before never stays under the source's address"
    assert out["read"] == [False, True]


@needs_node
def test_the_source_panel_of_a_project_that_waits_says_the_pages_sentence_with_no_path_or_command(tmp_path):
    out = mount_run(tmp_path, r"""
const waits = () => Object.assign(apiError(412, "not_accepted", "the settings /srv/x (sha256 abc123) wait: run accept-config /srv/x"), { next: "accept-config /srv/x" });
fail.sources = waits();
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
out.read = t.panel().textContent;
delete fail.sources;
const u = setup(R.objectHash(PID, "source", SID));
await settle(); u.redraw();
fail.sourceRefresh = waits(); fail.sourceRemove = waits(); fail.sourceDescribe = waits();
const changed = [];
buttons(u.panel(), "Remove from Archive")[0].click(); await settle();
changed.push(u.panel().textContent);
byLabel(u.panel(), "Edit description").click();
const area = all(u.panel()).find((n) => n.tagName === "TEXTAREA"); area.value = "other words"; (area.listeners.input || []).forEach((fn) => fn({}));
buttons(u.panel(), "Save")[0].click(); await settle();
changed.push(u.panel().textContent);
out.writes = changed;
""")
    for text in (out["read"], *out["writes"]):
        assert WAITS in text and "/srv/x" not in text and "accept-config" not in text and "abc123" not in text


@needs_node
def test_a_press_on_a_rows_download_leaves_the_panel_in_place_and_a_refusal_is_brought_into_view(tmp_path):
    out = mount_run(tmp_path, r"""
const { FakeNode } = await import("@FAKE@");
const cls = (n) => (n.attrs && n.attrs.class) || "";
globalThis.getComputedStyle = (n) => ({ overflowY: cls(n).includes("wb-blk-pl-body") ? "auto" : "visible" });
Object.assign(FakeNode.prototype, { scrollHeight: 1400, clientHeight: 800, getBoundingClientRect() { return cls(this).includes("wb-blk-pl-openerr") ? { left: 0, top: 20, bottom: 40 } : { left: 0, top: 100, bottom: 900 }; } });
let held;
api.sourceVersionFile = () => new Promise((done, fail_) => { held = { done, fail_ }; });
api.sourceVersions = answer("sourceVersions", MANY);
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
const body = () => all(t.panel()).find((n) => cls(n).includes("wb-blk-pl-body"));
buttons(t.panel(), "Show all 5")[0].click();
body().scrollTop = 500;
byLabel(t.panel(), "Download v1 plans.csv").click();
out.pressed = body().scrollTop || 0;
body().scrollTop = 500;
held.done({ blob: new Blob(["x"]), name: "a-v1.csv" }); await settle();
out.saved = body().scrollTop || 0;
body().scrollTop = 500;
byLabel(t.panel(), "Download v1 plans.csv").click();
body().scrollTop = 500;
held.fail_(apiError(409, "refused", "Version 1 no longer has its file: only the newest versions keep theirs.")); await settle();
out.refused = body().scrollTop;
""", MANY=MANY)
    assert out["pressed"] == 500 and out["saved"] == 500, "the panel stands where the press was made"
    assert out["refused"] == 500 - (100 - 20) - 8, "the refusal above is brought into view"


@needs_node
def test_a_failed_read_of_the_versions_draws_the_panel_and_try_again_reads_all_three(tmp_path):
    out = mount_run(tmp_path, r"""
fail.sourceVersions = apiError(500, "internal", "boom");
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
out.drawn = [t.panel().textContent.includes("Loading..."), buttons(t.panel(), "Remove from Archive").length];
fail.sources = apiError(500, "internal", "boom");
const u = setup(R.objectHash(PID, "source", SID));
await settle(); u.redraw();
const count = () => ["sources", "sourceVersions", "whatLeaves"].map((name) => calls.filter((c) => c[0] === name).length);
const before = count();
buttons(u.panel(), "Try again")[0].click(); await settle();
out.again = count().map((n, i) => n - before[i]);
""")
    assert out["drawn"] == [False, 1], "a failed read of the versions is said in the panel, never waited for"
    assert out["again"] == [1, 1, 1]


@needs_node
def test_a_failed_read_of_the_versions_is_not_said_as_the_panels_failure_while_another_read_is_out(tmp_path):
    out = mount_run(tmp_path, r"""
fail.sourceVersions = apiError(500, "internal", "boom");
api.whatLeaves = () => new Promise(() => {});
const t = setup(R.objectHash(PID, "source", SID));
await settle(); t.redraw();
out.drawn = [t.panel().textContent.includes("Loading..."), buttons(t.panel(), "Try again").length];
""")
    assert out["drawn"] == [True, 0]
