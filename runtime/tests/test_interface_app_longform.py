"""Tests of the long-form panel's model and mount (package C-7 of the new interface): `interface/js/app/models/longform.js` and
`interface/js/app/mount/longform.js`, SCREEN-16 at `#/p/<id>/object/{instructions,held-files,routines,videos}/project` (FLOW-26).

The model is pure, so it runs under Node over answers made by the real runtime: the instructions' answer is `runtime/instructions.py` `state` of a
scratch project, a held file is `runtime/attachments.py` `public` of a stored row, and the routines' answers are the operations' own on the stand-in
tree (`test_ops_flows.world`). The demo has no fixture for these routes (the plan's section 6: the long forms answer `not_mocked` there), so the names,
ids and hashes a case checks are read from those answers, never typed.

The mount runs under Node over the kit's fake document, in a computer frame and a phone frame it is given (`screens/frame.js`), with the real read
cache (`js/app/reads.js`) over a fake client whose answers have the real operations' keys (one case checks those keys against the runtime's answers).
Each handler sends the operation of the plan's section 4 row 16 and nothing else; the videos are the kept modules (`js/longform/`) in the same panel;
a transport that does not carry the long forms draws each form's own sentence (connections-control decision 28). The hash-bound writes have their own
guard file, `test_interface_app_approvals_longform.py`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_longform.py
"""
from __future__ import annotations

import hashlib
import json

import standin_tree as st
from test_interface_app_drawer import PRESS
from test_interface_blocks import INTERFACE, needs_node, run_node
from test_ops_flows import ops, world  # noqa: F401  (the stand-in tree's fixture, for the routines' real answers)
from test_ops_routines import make

att = st.load("attachments")
standing = st.load("instructions")

JS_APP = INTERFACE / "js" / "app"
MOUNT = JS_APP / "mount" / "longform.js"
MODEL = JS_APP / "models" / "longform.js"
PID = "a1b2c3d4e5f6"      # a project id of the service's form (12 hex), invented


# --- answers of the real runtime ------------------------------------------------------------------------------------------------------------------


def instructions_answer(folder, text: str | None) -> dict:
    """`instructions` of a scratch project: the file written with `text`, or absent when it is None."""
    folder.mkdir(parents=True, exist_ok=True)
    if text is not None:
        target = folder / standing.PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return standing.state(str(folder))


def held_row(ident: str, name: str, kind: str, size: int, target: str | None, status: str = "held", **extra) -> dict:
    """A held file as the operation `attachments` lists it: `public` of a stored row (which carries the sender's id, never shown)."""
    row = {"id": ident, "platform": "telegram", "profile": extra.pop("profile", "default"), "name": name, "declared_type": None, "kind": kind,
           "sha256": "0" * 64, "bytes": size, "target": target, "label": extra.pop("label", "import"), "direct": 0, "status": status,
           "code": extra.pop("code", None), "source_id": extra.pop("source_id", None), "version": extra.pop("version", None),
           "created_at": extra.pop("created_at", "2026-12-01T09:00:00.000000Z"), "decided_at": None, "ref_sha256": None, "sender": "4040404040"}
    return att.public(row, extra.pop("forwarded", None))


def attachments_answer() -> dict:
    held = [held_row("h1", "price-list.pdf", "pdf", 86_016, "price-list"),
            held_row("h2", "shop-front.jpeg", "jpeg", 2_202_009, None, profile="staff")]
    recent = [held_row(f"r{n}", f"old-{n}.pdf", "pdf", 1000 + n, f"old-{n}", status=status, source_id=f"old-{n}", version=n, code="too_big")
              for n, status in enumerate(["added", "refused", "discarded", "expired", "added", "discarded"], start=1)]
    return {"held": held, "recent": recent, "today": {"files": 2, "bytes": 2_288_025}, "limits": {}}


# The routines' answers the mount's cases use: the keys of the operation's own (`test_the_routines_answers_of_the_cases_have_the_operations_keys`).
HASH_A = "a" * 64
HASH_B = "b" * 64
TEMPLATE = "c" * 64
WARNING = "Each run of this agent on its fixed model is released without its review, though the model has no evidence for these skills."
WARNING_SHA = hashlib.sha256(WARNING.encode("utf-8")).hexdigest()      # the warning's own hash: the page computes it from the text it drew


def routine(ident: int, name: str, state: str, **extra) -> dict:
    out = {"id": ident, "name": name, "flow": extra.pop("flow", "weekly-report"), "params": {}, "schedule": extra.pop("schedule", {"every": "day", "at": "08:00"}),
           "model": "example-model-a", "consent": 0, "providers": [], "window_seconds": None, "state": state, "approved_sha256": None, "approved_at": None,
           "approved_by": None, "resumed_at": None, "created_at": "2026-12-01T09:00:00.000000Z", "updated_at": "2026-12-01T09:00:00.000000Z",
           "last_fire": extra.pop("last_fire", None), "sha256": extra.pop("sha256", HASH_A),
           "content": {"version": 2, "schedule": {"every": "day", "at": "08:00", "window_seconds": 86400},
                       "flow": {"name": "weekly-report", "template_sha256": TEMPLATE, "params": {}}, "skills": {"mkt-social-copy": "4.0"},
                       "image": "sha256:" + "5" * 64, "scripts": [], "model": "example-model-a", "consent": {"given": False}, "providers": []},
           "current": extra.pop("current", False), "model_word": "example-model-a"}
    out.update(extra)
    return out


def preview_of(row: dict, sha: str, consent: bool = False) -> dict:
    """The answer of `routines` with an id: the row, its fires and what approving it needs."""
    out = {**{k: v for k, v in row.items() if k != "last_fire"}, "sha256": sha, "fires": []}
    out["approve"] = {"sha256": sha, "consent_needed": consent, "warning": WARNING if consent else None, "warning_sha256": WARNING_SHA if consent else None,
                      "command": f"openhora routine-approve --id {row['id']} --sha256 {sha}"}
    return out


ROUTINES = [routine(1, "morning", "draft"), routine(2, "weekly", "active", current=True, last_fire={"slot": "2026-12-14T09:30", "status": "created", "reason": None}),
            routine(3, "held", "paused", current=True), routine(4, "gone", "cancelled")]
FLOWS = {"flows": [{"flow": "weekly-report", "title": "Weekly report"}, {"flow": "survey", "title": "Survey", "params": [{"name": "f", "type": "file"}]},
                   {"flow": "broken", "error": "the flow file does not load"}]}
MEDIA = {"recordings": [{"media": "9f8e7d6c5b4a39281706", "created_at": "2026-12-10T10:00:00Z", "size": 52_428_800, "task": None}],
         "used_bytes": 52_428_800, "quota_bytes": 10_737_418_240}
STATUS = {"requests": [], "tasks": [], "pending": [], "held": []}


def state_of(tmp_path, kind: str, *, layout: str = "desk", allowed: list | None = None, refuse: dict | None = None, **answers) -> dict:
    """The scenario the fake client serves: the answers by read (the instructions of a scratch project by default), the writes it refuses."""
    base = {"instructions": instructions_answer(tmp_path / "project", "Write in plain English.\n"), "attachments": attachments_answer(),
            "routines": {"routines": ROUTINES}, "routine": {"1": preview_of(ROUTINES[0], HASH_A)}, "flows": FLOWS, "status": STATUS, "media": MEDIA}
    base.update(answers)
    return {"pid": PID, "kind": kind, "layout": layout, "allowed": allowed, "refuse": refuse or {}, "answers": base}


# --- the Node harness ---------------------------------------------------------------------------------------------------------------------------

HARNESS = r"""
import "@FAKE@";
import { waitFor } from "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createReads } from "@JS@/app/reads.js";
import * as routes from "@JS@/app/routes.js";
import { mount, NOT_HERE, CHANGED, NO_CONSENT, CREATED, DISCARD } from "@MOUNT@";
import { NOT_MOCKED } from "@JS@/app/models/longform.js";
const S = @STATE@;
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
const reply = (name, value) => { const r = S.refuse[name]; if (r) throw new ApiError(...r); return clone(value); };
const log = (name, fn) => async (...args) => { calls.push([name, ...args.map(clone)]); return fn(...args); };
const api = {
  projects: async () => ({ projects: [] }), versions: async () => ({ versions: {} }), pending: async () => ({ pending: [] }),
  pollJob: async (id) => ({ job: id, state: "done" }),
  instructions: log("instructions", () => reply("instructions", S.answers.instructions)),
  // the service's compare-and-set: a base that is not the file's sha256 now is refused, and nothing is written
  instructionsSet: log("instructionsSet", (p, text, base) => {
    const now = S.answers.instructions.sha256 || "none";
    if (base !== now) throw new ApiError(409, "refused", `docs/workbench/instructions.md changed since you read it (its sha256 is now ${now}, not ${base}): read it again and repeat the change; nothing was written`);
    const out = reply("instructionsSet", { written: true });
    if (S.written) S.answers.instructions = S.written;
    return out;
  }),
  attachments: log("attachments", () => reply("attachments", S.answers.attachments)),
  attachmentAdd: log("attachmentAdd", () => reply("attachmentAdd", { added: true, reply: "Added." })),
  attachmentDiscard: log("attachmentDiscard", () => reply("attachmentDiscard", {})),
  routines: log("routines", (p, o) => (o && o.id !== undefined ? reply("routine", S.answers.routine[String(o.id)]) : reply("routines", S.answers.routines))),
  flows: log("flows", () => reply("flows", S.answers.flows)),
  routineApprove: log("routineApprove", (p, id, sha) => {
    const now = S.answers.routine[String(id)].approve.sha256;
    if (sha !== now) throw new ApiError(409, "refused", `the routine's content has the hash ${now} now, not ${sha}: nothing was approved`);
    return reply("routineApprove", {});
  }),
  routineChange: log("routineChange", () => reply("routineChange", {})),
  routinePause: log("routinePause", () => reply("routinePause", {})),
  routineResume: log("routineResume", () => reply("routineResume", {})),
  routineCancel: log("routineCancel", () => reply("routineCancel", {})),
  routineCreate: log("routineCreate", () => reply("routineCreate", {})),
  status: log("status", () => reply("status", S.answers.status)),
  mediaList: log("mediaList", () => reply("mediaList", S.answers.media)),
  artifacts: log("artifacts", () => reply("artifacts", { artifacts: [] })),
  videoChecklist: log("videoChecklist", () => reply("videoChecklist", { items: [] })),
};
const reads = createReads({ api });
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const frame = S.layout === "phone" ? createPhoneFrame({ backdrop }) : createDesktopFrame({ backdrop });
let hash = `#/p/${S.pid}/object/${S.kind}/project`;
let allowed = S.allowed;
const closes = [];
const ctx = () => ({ route: routes.parse(hash), layout: S.layout, reads, api, prefs: {}, service: { state: "ready", command: null, message: null },
  chrome: null, panel: null, projects: [], address: "127.0.0.1:8765", frame, handlers: {}, agentLook: undefined,
  go() {}, replace() {}, close: () => closes.push(hash), reload() {}, can: (op) => allowed === null || allowed.includes(op) });
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 0)); };
let m = mount(ctx());
let hold = false;      // true: the reads change and the page is not drawn again yet (the shell draws after the answers, on the next turn)
reads.subscribe(() => { Promise.resolve().then(() => { if (!hold) m.update(ctx()); }); });
const go = async (next) => { hash = next; m.update(ctx()); await settle(); };
const panel = () => (S.layout === "phone" ? (frame.shell.sheet.content() || { el: null }).el : frame.overlay.children[0] || null);
const textOf = (node) => (node ? node.textContent : "");
const buttons = (root) => [...root.walk()].filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).filter((b) => b.textContent === word);
const press = (root, word) => { const b = named(root, word)[0]; if (!b) throw new Error(`no button ${word} in ${textOf(root)}`); b.click(); };
const closeButton = (root) => buttons(root).find((b) => b.attrs["aria-label"] === "Close");
const rowOf = (root, name) => [...root.walk()].find((n) => n.tagName === "LI" && n.querySelector("b") && n.querySelector("b").textContent === name) || null;
const type = (node, value) => { node.value = value; (node.listeners.input || []).forEach((fn) => fn({ target: node })); };
const sent = (name) => calls.filter((c) => c[0] === name).map((c) => c.slice(1));
const dialogOf = () => [...frame.el.walk()].find((n) => n.tagName === "DIALOG" && n.open) || null;
await settle();
"""


def node(tmp_path, scenario: dict, body: str, mount_path=MOUNT) -> dict:
    script = HARNESS.replace("@STATE@", json.dumps(scenario)).replace("@MOUNT@", mount_path.as_uri())
    return run_node(tmp_path, script + body)


# --- the model, over the real runtime's answers --------------------------------------------------------------------------------------------------

MODEL_RUN = r"""
import "@FAKE@";
import * as model from "@JS@/app/models/longform.js";
import { panelStateOf } from "@JS@/app/models/panel-state.js";
const A = @ANSWERS@;
const loaded = (value) => ({ value, error: null, loaded: true });
const out = {
  forms: ["instructions", "held-files", "routines", "videos", "reminders", "board", null].map((k) => model.formOf(k)),
  present: model.instructionsModel({ state: loaded(A.present), answer: A.present }),
  presentBase: model.instructionsBase(A.present),
  absent: model.instructionsModel({ state: loaded(A.absent), answer: A.absent }),
  absentBase: model.instructionsBase(A.absent),
  sent: model.instructionsModel({ state: loaded(A.present), answer: A.present, text: "my text", refused: "refused because" }),
  failed: panelStateOf({ state: "ready" }, [{ value: undefined, error: { status: 0, word: "network", message: "The service did not answer.", next: null }, loaded: true }]),
  held: model.heldModel({ state: loaded(A.attachments), notes: { h1: "The service refused it." } }),
  heldFailed: panelStateOf({ state: "ready" }, [{ value: undefined, error: { status: 500, word: "internal", message: "", next: null }, loaded: true }]),
  routines: model.routinesModel({ state: loaded(A.listed), preview: model.routinePreview(A.one), canWrite: true }),
  preview: model.routinePreview(A.one),
  noPreview: model.routinePreview({ ...A.one, approve: undefined }),
  named: model.routineNamed(loaded(A.listed), A.listed.routines[0].name).id,
  flows: model.routineFlows(A.flows),
  fields: [
    model.routineFields({ name: " morning ", flow: "f", every: "day", at: " 08:00 ", weekday: "1", minutes: "60", model: "", providers: "", params: "" }),
    model.routineFields({ name: "w", flow: "f", every: "week", at: "09:30", weekday: "3", minutes: "60", model: "auto", providers: "a, b", params: "x=1, y=2" }),
    model.routineFields({ name: "m", flow: "f", every: "minutes", at: "", weekday: "", minutes: "30", model: "", providers: "", params: "" }),
  ],
  covered: model.contentLines({ ...A.one.content, scripts: [{ script: "scripts/fetch.py", sha256: "f".repeat(64), destinations: ["api.example.com"], lock_sha256: null, image_definition: "x" }], instructions: "9".repeat(64) }),
  bare: model.contentLines({ ...A.one.content, scripts: [] }),
  spoken: model.contentLines({ ...A.one.content, language: "pt-BR" }),
  unlimited: model.routinePreview({ ...A.one, content: { ...A.one.content, no_money_limit: true } }).covers,
  unreadable: ["", 5, null, ["pt-BR"]].map((language) => model.contentLines({ ...A.one.content, language })),
  paused: [model.stateWords({ ...A.listed.routines[0], state: "paused", current: true, problem: undefined }),
    model.stateWords({ ...A.listed.routines[0], state: "paused", current: false, problem: undefined })],
  notMocked: [model.notMocked({ value: undefined, error: { status: 404, word: "not_mocked", message: "x", next: null }, loaded: true }),
    model.notMocked({ value: undefined, error: { status: 404, word: "not_found", message: "x", next: null }, loaded: true })],
};
console.log(JSON.stringify(out));
"""


def run_model(tmp_path, answers: dict) -> dict:
    return run_node(tmp_path, MODEL_RUN.replace("@ANSWERS@", json.dumps(answers)))


def routines_answers(world_) -> tuple[dict, dict]:  # noqa: F811
    made = make(world_)
    make(world_, name="evening", every="minutes", minutes=30, at=None)
    return ops.routines_read(world_["path"]), ops.routines_read(world_["path"], made["id"])


@needs_node
def test_the_model_draws_the_real_answers_and_never_a_hash(tmp_path, world):  # noqa: F811
    listed, one = routines_answers(world)
    present = instructions_answer(tmp_path / "with", "Write in plain English.\nNever promise a delivery date.\n")
    absent = instructions_answer(tmp_path / "without", None)
    attachments = attachments_answer()
    out = run_model(tmp_path, {"present": present, "absent": absent, "attachments": attachments, "listed": listed, "one": one, "flows": FLOWS})

    assert out["forms"] == ["instructions", "held", "routines", "videos", None, None, None], "the four long forms, and no other object kind"
    assert out["present"] == {"state": "ready", "text": present["text"], "refused": None}
    assert out["presentBase"] == present["sha256"] and out["absentBase"] == "none", "a Save's base is the answer's sha256, or the word for no file"
    assert out["absent"] == {"state": "ready", "text": "", "refused": None}
    assert out["sent"] == {"state": "ready", "text": "my text", "refused": "refused because"}, "the text sent and its refusal are drawn"
    assert out["failed"] == {"kind": "failed", "text": "This could not be read.", "retry": True}, "a read that failed before any answer draws no form"

    held = out["held"]
    assert held["state"] == "ready" and [f["id"] for f in held["files"]] == [r["id"] for r in attachments["held"]]
    first, picture = held["files"]
    assert first["name"] == attachments["held"][0]["name"] and first["what"] == "(pdf, 86.0 KB)"
    assert first["line"].startswith("From telegram. Adding it makes the new source price-list.") and "deleted on 2026-12-08" in first["line"]
    assert first["line"].endswith("The service refused it."), "a refusal goes after the file's line"
    assert "never added as a source" in picture["line"] and "profile staff" in picture["line"], "a picture is only saved; the profile is named"
    assert len(held["decisions"]) == 5 and held["decisions"][0] == "old-1.pdf: added as old-1, version 1" and held["decisions"][1] == "old-2.pdf: refused (too_big)"
    assert "4040404040" not in json.dumps(held), "a row never carries the sender's id"
    assert out["heldFailed"] == {"kind": "failed", "text": "This could not be read.", "retry": True}

    rows = out["routines"]["routines"]
    names = [r["name"] for r in listed["routines"]]
    assert [r["name"] for r in rows] == names and all(r["draft"] for r in rows) and not any(r["paused"] for r in rows)
    assert rows[0]["schedule"] == f"every day at {listed['routines'][0]['schedule']['at']}" and rows[1]["schedule"] == "every 30 minutes"
    assert rows[0]["state"] == "draft: not approved" and rows[0]["lastFire"] == "Not fired yet."
    preview = out["preview"]
    assert preview["name"] == one["name"] and preview["flow"] == one["flow"] and preview["model"] == one["model_word"] and preview["warning"] is None
    covers = dict(preview["covers"])
    assert covers["Skills"] == ", ".join(f"{k} {v}" for k, v in one["content"]["skills"].items()) and covers["Consent"] == "not given"
    assert covers["Eval image"] == one["content"]["image"] and covers["Fixed arguments"] == "none"
    assert "language" not in one["content"] and "Language" not in covers, "a routine with no language of its own draws no line"
    assert ["Limit in money", "none, as you chose. On a paid key, the limits of paid keys stay."] in out["unlimited"], "told before the approval"
    assert "Limit in money" not in dict(out["bare"]) and len(out["unlimited"]) == len(out["bare"]) + 1
    words = [k for k, _ in out["spoken"]]
    assert words[words.index("Model") + 1] == "Language" and dict(out["spoken"])["Language"] == "pt-BR", "the tag as the service gives it, after the model"
    assert [k for lines in out["unreadable"] for k, _ in lines if k == "Language"] == [], "a language that is not a non-empty string draws no line"
    covered, bare = dict(out["covered"]), dict(out["bare"])
    assert covered["Scripts"] == "scripts/fetch.py (sends to api.example.com)" and bare["Scripts"] == "none", "a project script and its destinations are drawn"
    assert covered["Standing instructions"].startswith("the project's instructions file as it is now"), "the instructions are covered by their file"
    assert ("instructions" in one["content"]) or bare["Standing instructions"].startswith("none;")
    assert "9" * 64 not in json.dumps(out["covered"]) and "f" * 64 not in json.dumps(out["covered"]), "no hash of the content's parts is drawn"
    at = f"every day at {listed['routines'][0]['schedule']['at']}"
    assert out["paused"][0] == f"paused; resumed, it fires at its next slot ({at}); the slots passed while paused are not made up"
    assert out["paused"][1].startswith("paused; its content changed since you approved it") and at in out["paused"][1]
    drawn = json.dumps([out["routines"], preview])
    assert one["sha256"] not in drawn and one["approve"]["sha256"] not in drawn, "the content's hash is never drawn (decision 31)"
    assert out["noPreview"] is None, "a routine that waits for no approval has no preview"
    assert out["named"] == listed["routines"][0]["id"]
    assert out["flows"] == [{"flow": "weekly-report", "title": "Weekly report"}], "a flow that takes a file or does not load is not offered"
    assert out["fields"] == [{"name": "morning", "flow": "f", "every": "day", "at": "08:00"},
                             {"name": "w", "flow": "f", "every": "week", "at": "09:30", "weekday": 3, "model": "auto", "providers": ["a", "b"], "params": ["x=1", "y=2"]},
                             {"name": "m", "flow": "f", "every": "minutes", "minutes": 30}]
    assert out["notMocked"] == [True, False]


def skeleton(value):
    if isinstance(value, dict):
        return {k: skeleton(v) for k, v in value.items()}
    if isinstance(value, list):
        return [skeleton(value[0])] if value else []
    return None


def test_the_routines_answers_of_the_cases_have_the_operations_keys(world):  # noqa: F811
    listed, one = routines_answers(world)
    real_row = {k for row in listed["routines"] for k in row}
    assert set(ROUTINES[0]) == real_row, "a listed routine of the cases has the keys of the operation's"
    case = preview_of(ROUTINES[0], HASH_A)
    assert set(case) == set(one) and set(case["approve"]) == set(one["approve"]) and set(case["content"]) == set(one["content"])
    assert set(case["content"]["flow"]) == set(one["content"]["flow"])
    assert set(held_row("x", "a.pdf", "pdf", 1, "a")) == set(att.public({})), "a held file of the cases has the keys of `public`"


# --- the mount ----------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_instructions_open_in_the_drawer_from_their_read_and_save_sends_the_text(tmp_path):
    scenario = state_of(tmp_path, "instructions")
    answer = scenario["answers"]["instructions"]
    after = instructions_answer(tmp_path / "after", "Write in plain English. Be brief.\n")
    out = node(tmp_path, scenario, r"""
const p = panel();
const opened = { place: frame.overlay.attrs.class, region: p.attrs["aria-label"], text: p.querySelector("textarea").textContent,
  reads: calls.map((c) => c[0]), buttons: buttons(p).map((b) => b.textContent || b.attrs["aria-label"]) };
type(p.querySelector("textarea"), "Write in plain English. Be brief.");
S.written = @AFTER@;
press(p, "Save");
await settle();
console.log(JSON.stringify({ opened, sent: sent("instructionsSet"), now: panel().querySelector("textarea").textContent, same: panel() === p,
  error: textOf(panel().querySelector(".wb-blk-pl-error")), closes }));
""".replace("@AFTER@", json.dumps(after)))
    o = out["opened"]
    assert o["place"] == "wb-scr-overlay is-drawer" and o["region"] == "Instructions" and o["text"] == answer["text"]
    assert o["reads"] == ["instructions"], "the instructions' route reads the instructions and nothing else"
    assert o["buttons"] == ["Close", "Save"]
    assert out["sent"] == [[PID, "Write in plain English. Be brief.", answer["sha256"]]], "Save sends the text and the base read with the text drawn"
    assert out["now"] == after["text"] and out["same"] and out["error"] == "" and out["closes"] == [], "after the Save the field shows the file as written"


@needs_node
def test_a_refused_save_keeps_the_text_with_the_reason_and_a_save_the_page_may_not_send_is_not_sent(tmp_path):
    reason = "docs/workbench/instructions.md changed since you read it: read it again and repeat the change; nothing was written"
    refused = node(tmp_path, state_of(tmp_path, "instructions", refuse={"instructionsSet": [409, "refused", reason]}), r"""
const p = panel();
type(p.querySelector("textarea"), "My own words.");
press(p, "Save");
await settle();
console.log(JSON.stringify({ sent: sent("instructionsSet").length, text: panel().querySelector("textarea").textContent,
  error: textOf(panel().querySelector(".wb-blk-pl-error")) }));
""")
    assert refused == {"sent": 1, "text": "My own words.", "error": reason}, "the refusal is the service's sentence, under the person's own text"
    withheld = node(tmp_path, state_of(tmp_path, "instructions", allowed=["instructions"]), r"""
const p = panel();
type(p.querySelector("textarea"), "My own words.");
press(p, "Save");
await settle();
console.log(JSON.stringify({ sent: sent("instructionsSet").length, error: textOf(panel().querySelector(".wb-blk-pl-error")) }));
""")
    assert withheld["sent"] == 0 and withheld["error"].startswith("This page may not change the instructions"), "a write the page may not send is not sent"


@needs_node
def test_discard_asks_first_and_cancel_sends_nothing(tmp_path):
    scenario = state_of(tmp_path, "held-files")
    held = scenario["answers"]["attachments"]["held"]
    out = node(tmp_path, scenario, r"""
const name = S.answers.attachments.held[0].name;
const id = S.answers.attachments.held[0].id;
press(rowOf(panel(), name), "Discard");
await settle();
const asked = { sent: sent("attachmentDiscard"), title: textOf(dialogOf()).includes(DISCARD.title),
  lead: textOf(dialogOf()).includes(DISCARD.lead(name)), layers: m.layers(),
  leadClass: [...dialogOf().walk()].some((n) => n.tagName === "P" && n.attrs && n.attrs.class === "wb-blk-lead" && n.textContent.includes(DISCARD.lead(name))) };
const escaped = m.escape({ step: "dialog", kind: "dialog" });
await settle();
const afterEscape = { escaped, open: dialogOf() !== null, sent: sent("attachmentDiscard"), layers: m.layers() };
press(rowOf(panel(), name), "Discard");
await settle();
press(dialogOf(), DISCARD.safe);
await settle();
const afterCancel = { open: dialogOf() !== null, sent: sent("attachmentDiscard") };
press(rowOf(panel(), name), "Discard");
await settle();
press(dialogOf(), DISCARD.act);
await settle();
console.log(JSON.stringify({ asked, afterEscape, afterCancel, discarded: sent("attachmentDiscard"), open: dialogOf() !== null, id }));
""")
    assert out["asked"] == {"sent": [], "title": True, "lead": True, "layers": [{"kind": "dialog"}], "leadClass": True}, out["asked"]
    assert out["afterEscape"] == {"escaped": True, "open": False, "sent": [], "layers": []}, out["afterEscape"]
    assert out["afterCancel"] == {"open": False, "sent": []}, out["afterCancel"]
    assert out["discarded"] == [[PID, held[0]["id"]]] and out["open"] is False, out


@needs_node
def test_a_held_file_says_it_was_forwarded_in_the_words_of_the_messaging_card(tmp_path):
    """CW7, closing FWD-CARD's "Not done": only a true `forwarded` adds a sentence, the e-mail one for the platform `email`, before what adding the file makes."""
    words = json.loads((INTERFACE.parent / "runtime" / "phrases_parts" / "fwd-card.en.json").read_text(encoding="utf-8"))["table"]
    rows = [held_row("a", "a.pdf", "pdf", 10, "a", forwarded=True), dict(held_row("b", "b.pdf", "pdf", 10, "b", forwarded=True), platform="email"),
            held_row("c", "c.pdf", "pdf", 10, "c", forwarded=False), held_row("d", "d.pdf", "pdf", 10, "d"),
            {k: v for k, v in held_row("e", "e.pdf", "pdf", 10, "e").items() if k != "forwarded"}]
    out = run_node(tmp_path, r"""
import { heldFile } from "@JS@/app/models/longform.js";
console.log(JSON.stringify(""" + json.dumps(rows) + r""".map((row) => heldFile(row).line)));
""")
    other, mail = words["ATT_FORWARDED"], words["ATT_FORWARDED_EMAIL"]
    assert out[0].startswith(f"From telegram. {other} Adding it makes "), out[0]
    assert out[1].startswith(f"From email. {mail} Adding it makes "), out[1]
    for line in out[2:]:
        assert line.startswith("From telegram. Adding it makes ") and "forwarded" not in line, line


@needs_node
def test_the_held_files_add_and_discard_by_id_and_a_picture_is_never_added(tmp_path):
    scenario = state_of(tmp_path, "held-files", refuse={"attachmentDiscard": [409, "refused", "The file was already discarded."]})
    held = scenario["answers"]["attachments"]["held"]
    out = node(tmp_path, scenario, r"""
const p = panel();
const opened = { region: p.attrs["aria-label"], reads: calls.map((c) => c[0]), text: textOf(p) };
press(rowOf(p, S.answers.attachments.held[0].name), "Add as a source");
await settle();
press(rowOf(panel(), S.answers.attachments.held[1].name), "Add as a source");
await settle();
const picture = textOf(rowOf(panel(), S.answers.attachments.held[1].name));
press(rowOf(panel(), S.answers.attachments.held[1].name), "Discard");
await settle();
press(dialogOf(), "Discard");
await settle();
console.log(JSON.stringify({ opened, added: sent("attachmentAdd"), discarded: sent("attachmentDiscard"), picture,
  refusal: textOf(rowOf(panel(), S.answers.attachments.held[1].name).querySelector(".wb-blk-pl-file-l")) }));
""")
    assert out["opened"]["region"] == "Held files" and out["opened"]["reads"] == ["attachments"]
    assert held[0]["name"] in out["opened"]["text"] and "4040404040" not in out["opened"]["text"]
    assert out["added"] == [[PID, held[0]["id"]]], "Add sends the file's id; a picture's Add sends nothing"
    assert "This picture is never added as a source" in out["picture"]
    assert out["discarded"] == [[PID, held[1]["id"]]] and out["refusal"].endswith("The file was already discarded."), "a refusal is put after the file's line"


@needs_node
def test_the_routines_list_their_brakes_and_preview_and_create_a_draft(tmp_path):
    consented = preview_of(ROUTINES[0], HASH_A, consent=True)
    scenario = state_of(tmp_path, "routines", routine={"1": consented},
                        allowed=["routine-approve", "routine-change", "routine-create", "give-consent", "routines", "flows"])
    out = node(tmp_path, scenario, r"""
const p = panel();
const opened = { region: p.attrs["aria-label"], reads: calls.map((c) => c[0]).sort(), rows: [...p.walk()].filter((n) => n.tagName === "LI").map((n) => n.querySelector("b").textContent),
  morning: named(rowOf(p, "morning"), "Review and approve").length, weekly: buttons(rowOf(p, "weekly")).map((b) => b.textContent),
  held: buttons(rowOf(p, "held")).map((b) => b.textContent) };
press(rowOf(p, "weekly"), "Pause");
await settle();
press(rowOf(panel(), "weekly"), "Cancel");
await settle();
press(rowOf(panel(), "held"), "Resume");
await settle();
const resume = { sent: sent("routineResume").length, line: textOf(rowOf(panel(), "held")) };
press(rowOf(panel(), "morning"), "Review and approve");
await settle();
const preview = panel().querySelector(".wb-blk-pl-preview");
const shown = { text: textOf(preview), read: sent("routines").filter((c) => c[1] && c[1].id !== undefined).map((c) => c[1].id) };
press(preview, "Give this routine's consent");
await waitFor(() => sent("routineChange").length === 1, () => calls);      // the mount hashes the warning first
await settle();
// the consent changes the content: the service gives the new content and its hash, which the preview draws for a second, separate click
S.answers.routine["1"] = @AFTER@;
await reads.reload("write");
await settle();
press(panel().querySelector(".wb-blk-pl-preview"), "Approve this content");
await settle();
const approved = { sent: sent("routineApprove"), preview: Boolean(panel().querySelector(".wb-blk-pl-preview")) };
// New routine: the fields as typed
const form = panel().querySelector("details");
const inputs = [...form.walk()].filter((n) => n.tagName === "INPUT");
inputs[0].value = "evening";
const selects = [...form.walk()].filter((n) => n.tagName === "SELECT");
const offered = [...selects[0].walk()].filter((n) => n.tagName === "OPTION").map((o) => o.attrs.value);
selects[0].value = "weekly-report";
selects[1].value = "minutes";
inputs[3].value = "30";
press(form, "Create the routine (a draft)");
await settle();
console.log(JSON.stringify({ opened, paused: sent("routinePause"), cancelled: sent("routineCancel"), resume, shown, consent: sent("routineChange"),
  approved, offered, created: sent("routineCreate"), said: textOf(panel().querySelector("details")) }));
""".replace("@AFTER@", json.dumps(preview_of(ROUTINES[0], HASH_B))))
    o = out["opened"]
    assert o["region"] == "Routines" and o["reads"] == ["flows", "routines"]
    assert o["rows"] == ["morning", "weekly", "held"], "a cancelled routine is not listed"
    assert o["morning"] == 1 and o["weekly"] == ["Cancel", "Pause"] and o["held"] == ["Cancel", "Resume"]
    assert out["paused"] == [[PID, 2]] and out["cancelled"] == [[PID, 2]], "Pause and Cancel are brakes, sent by the routine's id"
    assert out["resume"]["sent"] == 0 and "This page may not resume routines" in out["resume"]["line"]
    s = out["shown"]
    assert s["read"] == [1], "Review reads the routine's own answer, by its id"
    assert "Approve morning" in s["text"] and WARNING in s["text"] and "Fixed arguments" in s["text"]
    assert HASH_A not in s["text"] and HASH_A[:12] not in s["text"], "the content's hash is never drawn"
    assert out["consent"] == [[PID, 1, {"consent": True, "warning_sha256": WARNING_SHA}]], "the consent sends the hash of the warning text drawn"
    assert out["approved"] == {"sent": [[PID, 1, HASH_B, None]], "preview": False}, "the approval is a second click, on the new content drawn"
    assert out["offered"] == ["weekly-report"], "New routine offers the flows that take no file"
    assert out["created"] == [[PID, {"name": "evening", "flow": "weekly-report", "every": "minutes", "minutes": 30}]]
    assert "Created as a draft" in out["said"]


@needs_node
def test_the_new_routine_form_hints_its_rules_and_sends_nothing_for_a_name_the_service_refuses(tmp_path):
    scenario = state_of(tmp_path, "routines", allowed=["routine-approve", "routine-change", "routine-create", "routines", "flows"])
    out = node(tmp_path, scenario, r"""
const p = panel();
const form = p.querySelector("details");
const hints = textOf(form);
const inputs = [...form.walk()].filter((n) => n.tagName === "INPUT");
const selects = [...form.walk()].filter((n) => n.tagName === "SELECT");
selects[0].value = "weekly-report";
selects[1].value = "minutes";
inputs[3].value = "30";
const tries = [];
for (const typed of ["Evening report", "evening report", "-evening", "evening-report"]) {
  inputs[0].value = typed;
  press(form, "Create the routine (a draft)");
  await settle();
  tries.push({ typed, sent: sent("routineCreate").length, text: textOf(panel().querySelector("details")) });
}
console.log(JSON.stringify({ hints, tries }));
""")
    assert "Lowercase words joined by hyphens, for example weekly-report." in out["hints"]
    assert "Left empty, the routine runs on the project's default model; on auto it needs the providers it may use" in out["hints"]
    assert [x["sent"] for x in out["tries"]] == [0, 0, 0, 1], "a name with a capital, a space or a leading hyphen sends nothing; a valid name sends once"
    for x in out["tries"][:3]:
        assert x["text"].count("Lowercase words joined by hyphens, for example weekly-report.") == 2, "the rule is the hint and the sentence shown"
    assert "Created as a draft" in out["tries"][3]["text"]


@needs_node
def test_the_videos_are_the_kept_modules_in_the_same_panel_and_another_form_takes_its_place(tmp_path):
    out = node(tmp_path, state_of(tmp_path, "videos"), r"""
const p = panel();
const section = p.querySelector(".wb-vd-sec");
const dialog = frame.el.querySelector(".wb-cr-dialog");
const opened = { region: p.attrs["aria-label"], kept: Boolean(section), shown: section ? !section.hidden : false, list: textOf(p.querySelector(".wb-vd-list")),
  dialogInFrame: Boolean(dialog), dialogInPanel: Boolean(p.querySelector(".wb-cr-dialog")), reads: [...new Set(calls.map((c) => c[0]))].sort(),
  layers: m.layers() };
await go(`#/p/${S.pid}/object/instructions/project`);
const after = { same: panel() === p, region: panel().attrs["aria-label"], kept: Boolean(panel().querySelector(".wb-vd-sec")), text: panel().querySelector("textarea").textContent };
console.log(JSON.stringify({ opened, after }));
""")
    o = out["opened"]
    assert o["region"] == "Videos" and o["kept"] and o["shown"], "the Videos tab is the kept module's section, in the panel"
    assert "Recording 9f8e7d6c" in o["list"], "the kept module reads and lists the recordings itself"
    assert o["dialogInFrame"] and not o["dialogInPanel"], "the caption review stands in the frame, so that its Escape closes it and not the panel"
    assert {"mediaList", "status"} <= set(o["reads"]) and o["layers"] == []
    a = out["after"]
    assert a["same"] and a["region"] == "Instructions" and not a["kept"] and a["text"], "another long form takes the same panel"


@needs_node
def test_where_the_transport_does_not_carry_the_long_forms_each_shows_its_own_sentence(tmp_path):
    word = [404, "not_mocked", "The demo has no answer for this route."]
    for kind, read in (("instructions", "instructions"), ("held-files", "attachments"), ("routines", "routines"), ("videos", "mediaList")):
        out = node(tmp_path, state_of(tmp_path, kind, refuse={read: word}), r"""
const p = panel();
console.log(JSON.stringify({ text: textOf(p), buttons: buttons(p).map((b) => b.textContent || b.attrs["aria-label"]), kept: Boolean(p.querySelector(".wb-vd-sec")),
  sentences: NOT_MOCKED }));
""")
        form = {"held-files": "held"}.get(kind, kind)
        assert out["sentences"][form] in out["text"], f"{kind}: the panel's own sentence"
        assert word[2] not in out["text"] and not out["kept"], f"{kind}: never the transport's message, nor the kept module"
        assert out["buttons"] == ["Close", "Try again"], f"{kind}: no write control"


@needs_node
def test_close_and_escape_close_the_route_once_and_dispose_takes_the_panel_away_quietly(tmp_path):
    out = node(tmp_path, state_of(tmp_path, "instructions"), r"""
closeButton(panel()).click();
const pending = m.escape({ step: "drawer", kind: "drawer" });
await settle();
const closed = { closes: closes.length, place: frame.overlay.hidden };
// a second mount: the panel's own Escape takes the press, and the shell's Escape step for the drawer is the panel's, so the route closes once
m.dispose();
m = mount(ctx());
await settle();
(panel().listeners.keydown || []).forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const taken = m.escape({ step: "drawer", kind: "drawer" });
await settle();
const escaped = { taken, closes: closes.length };
m.dispose();
m = mount(ctx());
await settle();
const elsewhere = m.escape({ step: "drawer", kind: "drawer" });
const before = calls.length;
m.dispose();
await reads.reload("write");
await settle();
console.log(JSON.stringify({ pending, closed, escaped, elsewhere, disposed: { closes: closes.length, overlay: frame.overlay.children.length, hidden: frame.overlay.hidden,
  readAfter: calls.length - before } }));
""")
    assert out["pending"] is True and out["closed"] == {"closes": 1, "place": True}, "Close closes the route once, after the press's own turn"
    assert out["escaped"] == {"taken": True, "closes": 2}, "the panel's Escape closes the route once: the shell's step finds it taken"
    assert out["elsewhere"] is False, "an Escape the panel did not take is the shell's to close"
    assert out["disposed"] == {"closes": 2, "overlay": 0, "hidden": True, "readAfter": 0}, "dispose takes the panel away, tells nobody and reads nothing more"


@needs_node
def test_on_the_phone_the_panel_opens_in_the_sheet_at_full(tmp_path):
    out = node(tmp_path, state_of(tmp_path, "routines", layout="phone"), r"""
console.log(JSON.stringify({ holds: Boolean(panel()), region: panel() ? panel().attrs["aria-label"] : null, position: frame.shell.sheet.position() }))
""")
    assert out == {"holds": True, "region": "Routines", "position": "full"}


@needs_node
def test_a_read_that_failed_draws_the_failure_and_try_again_reads_again(tmp_path):
    out = node(tmp_path, state_of(tmp_path, "held-files", refuse={"attachments": [500, "internal", "The store could not be read."]}), r"""
const p = panel();
const failed = textOf(p);
delete S.refuse.attachments;
press(p, "Try again");
await settle();
console.log(JSON.stringify({ failed, reads: sent("attachments").length, now: textOf(panel()) }));
""")
    assert "This could not be read." in out["failed"] and "The store could not be read." not in out["failed"] and out["reads"] == 2
    assert "price-list.pdf" in out["now"]



@needs_node
def test_typed_instructions_keep_escape_and_the_panel_stays_open(tmp_path):
    """B2: the instructions' field holding typed text keeps Escape (the plan's section 2.3): the press stops at the panel, which neither closes nor sends
    the route to the building, and the text stays; with the field empty, Escape closes the panel and the route once."""
    script = PRESS + HARNESS.replace("@STATE@", json.dumps(state_of(tmp_path, "instructions"))).replace("@MOUNT@", MOUNT.as_uri())
    out = run_node(tmp_path, script + r"""
const p = panel();
const area = p.querySelector("textarea");
type(area, "Write in plain English. Never use jargon.");
const typed = pressKey(area, "Escape");
await settle();
const kept = { reached: typed.reached, closes: closes.slice(), shown: panel() === p && !frame.overlay.hidden, text: area.value };
area.value = "";
const empty = pressKey(area, "Escape");
const taken = m.escape({ step: "drawer", kind: "drawer" });
await settle();
console.log(JSON.stringify({ kept, empty: { reached: empty.reached, taken, closes: closes.length } }));
""")
    assert out["kept"] == {"reached": False, "closes": [], "shown": True, "text": "Write in plain English. Never use jargon."}, \
        "typed instructions keep Escape: the panel and the text stay"
    assert out["empty"] == {"reached": True, "taken": True, "closes": 1}, "an empty field lets Escape close the panel and the route once"