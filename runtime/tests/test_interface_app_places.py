"""Tests of the places of the new page (package C-6 of the new interface): the models of the channel panel (SCREEN-12), the Archive panel (SCREEN-13)
with its New source view, the source panel (SCREEN-14) and the reminders panel (SCREEN-17) (`interface/js/app/models/places.js`), and their mount
(`interface/js/app/mount/places.js`), which puts the route's screen in the base's frame, holds its one read and wires its handlers to the client.

The models are pure, so they run under Node over the demo fixtures (`interface/demo/fixtures/`, the real operations' answers that
scripts/demo_fixtures.py writes: `projects`, `sources`, `reminders`). Every name, id and count a case checks is read from those fixture files and worked
out here, never typed as a literal (the plan's section 6, rule 3b); the cases of other states change copies of the fixtures' own answers. The mount runs
over the fake document with a desktop or a phone frame, the real read cache and a fake client that records every call: each handler calls the operation
the plan's section 4 names for it (rows 12, 13, 14 and 17), and nothing else; a part whose read the service lacks draws the one sentence of Q-1.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_places.py
"""
from __future__ import annotations

import base64
import copy
import json
import re
from pathlib import Path

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "demo" / "fixtures"
MODELS = INTERFACE / "js" / "app" / "models" / "places.js"
MOUNT = INTERFACE / "js" / "app" / "mount" / "places.js"

NEEDS_NEWER = "This needs a newer openhora service."
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# the files a test chooses in the New source view: the person's input, not the fixtures' data
CHOSEN_NAME = "Spring Prices.csv"
CHOSEN_BYTES = b"item,price\nlinen apron,24.00\n"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
SOURCES = fixture("sources")
REMINDERS = fixture("reminders")
PID = PROJECTS["projects"][0]["id"]
SOURCE = SOURCES["sources"][0]
SID = SOURCE["id"]


def day_words(stamp: str) -> str:
    y, m, d = stamp[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]}"


def size_words(n: int) -> str:
    if n < 1024:
        return f"{n} {'byte' if n == 1 else 'bytes'}"
    value, units, unit = n / 1024, ["KiB", "MiB", "GiB"], 0
    while value >= 1024 and unit < 2:
        value, unit = value / 1024, unit + 1
    return f"{round(value) if value >= 10 else round(value * 10) / 10:g} {units[unit]}"


def models(tmp_path: Path, body: str, **values) -> dict:
    """Run `body` (it sets `out`) with the places' models as `M`; `values` become constants."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in values.items())
    return run_node(tmp_path, f'import * as M from "@JS@/app/models/places.js";\n{consts}const out = {{}};\n{body}\nconsole.log(JSON.stringify(out));\n')


# --- the models ------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_archive_lists_every_source_of_the_read_with_its_type_status_and_day(tmp_path):
    out = models(tmp_path, "out.a = M.archiveModel({ sources: S, canWrite: true }); out.none = M.archiveModel({ sources: null });"
                           "out.err = M.archiveModel({ sources: null, error: { status: 404, word: 'not_found', message: 'not_found' } });"
                           "out.fresh = M.archiveModel({ sources: S, canWrite: false, added: [S.sources[0].id] });", S=SOURCES)
    a = out["a"]
    assert a["state"] == "ready" and a["canWrite"] is True
    assert [r["id"] for r in a["sources"]] == [s["id"] for s in SOURCES["sources"]], "every source of the read, in its order"
    for row, src in zip(a["sources"], SOURCES["sources"]):
        assert row["type"] == src["type"] and row["status"] == src["status"]
        assert row["date"] == day_words(src["catalog"]["date"]), "the day of the newest version, from the service's own stamp"
        assert row.get("description") == src["description"]
        assert row.get("file") == src["catalog"]["name"]
    assert a["removedList"] == [] and a["removed"] is None and a["added"] is None, "no removed list before its read (G-28)"
    assert out["none"] is None, "nothing is drawn before the read answered"
    assert out["err"]["state"] == "error" and out["err"]["error"] == NEEDS_NEWER, "a route an older service lacks draws the one sentence of Q-1"
    assert out["fresh"]["added"] == SID and out["fresh"]["sources"][0]["isNew"] is True and out["fresh"]["canWrite"] is False


@needs_node
def test_the_source_panel_shows_its_newest_version_and_says_what_the_service_cannot_read_yet(tmp_path):
    changed = copy.deepcopy(SOURCES)
    changed["sources"][0]["status"] = "changed"
    other = copy.deepcopy(SOURCES)
    other["sources"][0]["type"] = "notion"
    out = models(tmp_path, "out.s = M.sourceModel({ id: ID, sources: S, canWrite: true, back: 'Archive' });"
                           "out.c = M.sourceModel({ id: ID, sources: C, canWrite: true });"
                           "out.n = M.sourceModel({ id: ID, sources: N });"
                           "out.gone = M.sourceModel({ id: 'not-there', sources: S });"
                           "out.edit = M.sourceModel({ id: ID, sources: S, canWrite: true, memory: { editing: true, draft: 'typed', line: 'refused' } });",
                 ID=SID, S=SOURCES, C=changed, N=other)
    s, cat = out["s"], SOURCE["catalog"]
    assert s["state"] == "ready" and s["id"] == SID and s["type"] == SOURCE["type"] and s["status"] == SOURCE["status"]
    assert s["versionsCount"] == SOURCE["versions"] and s["updated"] == day_words(cat["date"]) and s["description"] == SOURCE["description"]
    assert s["origin"] == SOURCE["origin"] and s["back"] == "Archive"
    assert s["newest"] == {"name": cat["name"], "fileType": cat["kind"], "size": size_words(cat["original_bytes"]),
                           "date": f"{day_words(cat['date'])} {cat['date'][:4]} {cat['date'][11:16]}", "warnings": "; ".join(cat["warnings"]) or "none"}
    assert [v["label"] for v in s["versions"]] == [f"v{SOURCE['version']} · {cat['name']} · {s['newest']['date']}"], "the newest version alone (G-29)"
    assert s["canOpen"] is False, "no Open before the version files can be read (G-29)"
    assert s["leave"] == [NEEDS_NEWER] and s["never"] == [NEEDS_NEWER], "what leaves is not read yet (G-10)"
    assert s["changed"] is None and s["lastChecked"] is None, "a file source unchanged: no Keep as version, no last-checked line"
    assert out["c"]["changed"] == SOURCE["version"] + 1, "a file changed outside openhora is kept as the next version"
    assert NEEDS_NEWER in out["n"]["lastChecked"], "a source read from elsewhere says its last check is not known (G-28), never 'Not checked yet'"
    assert out["gone"]["state"] == "error" and "not-there" in out["gone"]["error"]
    assert out["edit"]["editing"] is True and out["edit"]["description"] == "typed" and out["edit"]["staleLine"] == "refused"


@needs_node
def test_the_reminders_panel_lists_the_waiting_and_the_not_sent_with_the_clock_and_the_limits(tmp_path):
    gone = {**REMINDERS["open"][0], "id": max(r["id"] for r in REMINDERS["open"] + REMINDERS["not_sent"]) + 1, "status": "cancelled"}
    out = models(tmp_path, "out.r = M.remindersModel({ reminders: R, canWrite: true });"
                           "out.m = M.remindersModel({ reminders: R, canWrite: true, memory: { forgotten: [G], rowErrors: { [G.id]: 'no' }, saved: 'ok', fresh: R.open[0].id } });"
                           "out.form = M.reminderFormModel();"
                           "out.refused = M.reminderFormModel({ sent: { time: '10:00', text: 'x', recipient: '' }, error: 'refused' });",
                 R=REMINDERS, G=gone)
    r = out["r"]
    assert [w["id"] for w in r["waiting"]] == [x["id"] for x in REMINDERS["open"]]
    for row, rem in zip(r["waiting"], REMINDERS["open"]):
        assert row["when"] == f"{rem['due']} · {rem['zone']}" and row["text"] == rem["text"]
        assert row["meta"] == f"#{rem['id']} · {rem['status']} · for {rem['for']} · made by {rem['created_by']}"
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
    assert out["form"] == {"recipients": [], "recipientError": NEEDS_NEWER}, "no recipient is read yet (G-11): the field says so"
    assert out["refused"]["time"] == "10:00" and out["refused"]["error"] == "refused", "a refused form keeps what was sent"


@needs_node
def test_the_channel_panel_says_the_bridge_state_and_that_its_details_need_a_newer_service(tmp_path):
    platform = "telegram"
    running = {**PROJECTS, "messaging": {"platform": platform, "state": "running", "exit_code": None}}
    stopped = {**PROJECTS, "messaging": [{"platform": "other", "state": "running", "exit_code": None}, {"platform": platform, "state": "stopped", "exit_code": 3}]}
    out = models(tmp_path, "out.none = M.channelModel({ platform: P, projects: A }); out.run = M.channelModel({ platform: P, projects: B });"
                           "out.stop = M.channelModel({ platform: P, projects: C }); out.wait = M.channelModel({ platform: P, projects: null });",
                 P=platform, A=PROJECTS, B=running, C=stopped)
    assert "messaging" not in PROJECTS or PROJECTS.get("messaging") is None
    assert out["none"] == {"state": "error", "platform": platform, "error": f"This service started no {platform} bridge. {NEEDS_NEWER}"}
    assert out["run"]["error"] == f"The {platform} bridge runs under this service. {NEEDS_NEWER}"
    assert out["stop"]["error"].startswith(f"The {platform} bridge of this service stopped with exit code 3: ") and out["stop"]["error"].endswith(NEEDS_NEWER)
    assert out["wait"] is None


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
    assert not re.search(r"^import ", text, re.M), "the models import nothing: pure functions of the answers"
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
};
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
    go: (h) => nav.push(["go", h]), replace: (h) => nav.push(["replace", h]), close: () => nav.push(["close"]), reload: () => {}, can: (op) => can(op) };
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
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"PROJECTS": projects, "SOURCES": sources, "REMINDERS": reminders, "PID": PID, "SID": SID, **values}.items())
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
    assert out["reads"] == [PID], "one read of the project's sources"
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
        ["sourceAdd", PID, "spring-prices", "file", CHOSEN_NAME, {}],
        ["sourceImport", PID, "spring-prices", CHOSEN_NAME, base64.b64encode(CHOSEN_BYTES).decode()],
    ], "source-add, then source-import with the file's bytes (the files route), and nothing else"
    assert out["after"] == "Archive" and "Source added: spring-prices." in out["text"]


@needs_node
def test_a_refused_add_keeps_the_file_with_the_services_sentence(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
buttons(t.panel(), "New source")[0].click();
all(t.panel()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("This computer")).click();
choose(t.panel(), [file(NAME, "a"), file("Other.csv", "b")]);
fail.sourceAdd = apiError(409, "refused", "spring-prices is already a source.");
buttons(t.panel(), "Add 2 sources")[0].click();
await settle(); t.redraw();
out.view = t.panel().attrs["aria-label"];
out.text = t.panel().textContent;
out.imports = calls.filter((c) => c[0] === "sourceImport").length;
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
const before = calls.length;
buttons(p(), "Remove from Archive")[0].click();
out.remove = { line: p().textContent.includes(NEEDS_NEWER), calls: calls.length - before };
// Back to Archive goes to the Archive's route
all(p()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("Back to Archive")).click();
out.backNav = t.nav[t.nav.length - 1];
// a source read from elsewhere: Check for updates is source-refresh with no body
t.go(R.objectHash(PID, "source", ID2));
await settle(); t.redraw();
replies.sourceRefresh = () => ({ refreshed: false, changed: false, version: 1 });
buttons(p(), "Check for updates")[0].click();
await settle(); t.redraw();
out.checked = p().textContent.includes("No change since version 1.");
out.writes = calls.filter((c) => !["sources", "projects"].includes(c[0]));
""", sources=other, ID2=f"{SID}-page")
    assert out["back"] and out["title"] == f"Source {SID}", "a source opened from the Archive has Back to Archive"
    assert out["uploaded"] and out["saved"]
    assert out["remove"] == {"line": True, "calls": 0}, "Remove from Archive has no operation yet (G-28): the sentence, and no call"
    assert out["backNav"] == ["go", f"#/p/{PID}/object/archive/sources"]
    assert out["checked"]
    assert out["writes"] == [
        ["sourceImport", PID, SID, "prices.csv", base64.b64encode(b"x,y").decode()],
        ["sourceDescribe", PID, SID, "The price list."],
        ["sourceRefresh", PID, f"{SID}-page"],
    ], "each control calls the one operation its row names, with what was drawn and typed"


@needs_node
def test_without_the_sources_permissions_no_write_control_is_drawn(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "archive", "sources"), { can: (op) => !op.startsWith("source") && !op.startsWith("remind") });
await settle(); t.redraw();
out.archive = buttons(t.panel(), "New source").length;
t.go(R.objectHash(PID, "source", SID));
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
out.form = { error: p().textContent.includes(NEEDS_NEWER), set: buttons(p(), "Set reminder")[0].attrs.disabled !== undefined };
out.writes = calls.filter((c) => !["reminders", "projects"].includes(c[0]));
""", FIRST=first["id"], MISSED=missed["id"])
    assert out["title"] == "Reminders"
    for rem in REMINDERS["open"]:
        assert rem["text"] in out["text"]
    assert out["listed"], "the reminder forgotten stands under Not sent, where Restore brings it back"
    assert out["nothing"], "a missed reminder answers nothing to bring back: the row says why"
    assert out["back"]
    assert out["form"] == {"error": True, "set": True}, "no recipient is read yet (G-11): the field says so and Set reminder stays off"
    assert out["writes"] == [["reminderForget", PID, first["id"]], ["reminderRestore", PID, missed["id"]], ["reminderRestore", PID, first["id"]]]


@needs_node
def test_set_reminder_sends_remind_with_the_form_and_a_refusal_keeps_what_was_typed(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "reminders", "project"));
await settle(); t.redraw();
// the form as a person fills it once a recipient is listed (the recipients' read, G-11, is not built yet: the value is set on the field)
fail.remind = apiError(409, "refused", "the recipient does not hold the group reminders");
buttons(t.panel(), "New reminder")[0].click();
const time = all(t.panel()).find((n) => n.tagName === "INPUT");
const text = all(t.panel()).find((n) => n.tagName === "TEXTAREA");
const select = all(t.panel()).find((n) => n.tagName === "SELECT");
time.value = "10:00"; text.value = "Call the supplier."; select.value = "telegram:1";
for (const n of [time, text, select]) (n.listeners.input || []).forEach((fn) => fn({}));
const set = buttons(t.panel(), "Set reminder")[0];
set.click();
await settle(); t.redraw();
out.refused = t.panel().textContent.includes("the recipient does not hold the group reminders");
out.kept = all(t.panel()).find((n) => n.tagName === "TEXTAREA").textContent;
out.writes = calls.filter((c) => c[0] === "remind");
""")
    assert out["writes"] == [["remind", PID, "10:00", "Call the supplier.", {"to": "telegram:1"}]], "remind with the time, the text and the recipient"
    assert out["refused"] and out["kept"] == "Call the supplier.", "the service's sentence, and the form keeps what was typed"


@needs_node
def test_the_channel_panel_draws_the_bridge_state_and_reads_only_the_project_list(tmp_path):
    out = mount_run(tmp_path, r"""
const t = setup(R.objectHash(PID, "channel", "telegram"));
await settle(); t.redraw();
out.text = t.panel().textContent;
out.reads = calls.map((c) => c[0]);
""", projects={**PROJECTS, "messaging": {"platform": "telegram", "state": "stopped", "exit_code": 4}})
    assert "The telegram bridge of this service stopped with exit code 4: another bridge serves the platform." in out["text"]
    assert NEEDS_NEWER in out["text"]
    assert set(out["reads"]) == {"projects"}, "the channel reads the project list's messaging, nothing else"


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
// an Escape the shell does not take (a field kept it): the panel closed, so the mount sends the route to its parent
t.redraw();
t.escape(t.panel());
await settle();
out.fieldKept = t.nav.slice();
// Back to Archive by Escape is the mount's whole step
t.nav.length = 0;
t.go(R.objectHash(PID, "archive", "sources"));
await settle(); t.redraw();
all(t.panel()).find((n) => n.attrs && n.attrs["data-id"] === SOURCES.sources[0].id).click();
t.go(t.nav[t.nav.length - 1][1]);
t.nav.length = 0;
t.escape(t.panel());
out.backAnswer = t.m.escape({ step: "drawer" });
await settle();
out.backNav = t.nav.slice();
""")
    assert out["close"] == [["close"]], "Close goes to the route's parent"
    assert out["answer"] is False and out["shellTook"] == [], "a close by Escape is left to the shell, never done twice"
    assert out["fieldKept"] == [["close"]]
    assert out["backAnswer"] is True and out["backNav"] == [["go", f"#/p/{PID}/object/archive/sources"]], "Escape on a source goes back to the Archive"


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
