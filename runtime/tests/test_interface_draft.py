"""The page's part of the draft of a video (package VQ-P11-2): the label under the draft, the "Render it" button, the notice and no draft over the local network, the call of the new write and
its name in the permissions. The pure part is run with Node over the real module; the structure of the dialog is read from its source. No browser, no service. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_draft.py
"""
from __future__ import annotations

from test_interface_lobby import INTERFACE, needs_node, run_node  # noqa: F401

MODEL = r"""
import * as m from "@JS@/views/lobby-captions-model.js";
const out = {};
out.label = m.DRAFT_LABEL;
out.lan = m.DRAFT_LAN;
out.edit = [m.canEdit("draft"), m.canEdit("review"), m.canEdit("gate"), m.canEdit(null), m.canEdit("done")];
out.line = [m.draftLine({ seconds: 8, size: 3145728 }), m.draftLine({ seconds: "x", size: -1 }), m.draftLine(null), m.draftLine({ seconds: 12.34 })];
console.log(JSON.stringify(out));
"""


def source(*names):
    return (INTERFACE / "js" / "/".join(names)).read_text(encoding="utf-8")


@needs_node
def test_the_label_the_edit_modes_and_the_line_of_the_draft(tmp_path):
    got = run_node(tmp_path, MODEL)
    assert got["label"] == "draft: smaller and faster than the final video; changes are asked here"
    assert "127.0.0.1" in got["lan"]
    assert got["edit"] == [True, True, True, False, False]
    assert got["line"] == ["8 s, 3.0 MiB", "", "", "12.3 s"]


def test_the_dialog_draws_a_video_with_the_label_and_a_render_it_button_and_no_draft_over_the_network():
    page = source("views", "lobby-captions.js")
    section = page.split("function draftSection")[1].split("async function renderAgain")[0]
    assert '"video"' in section and "DRAFT_LABEL" in section and "aria-label" in section
    load = page.split("async function loadDraft")[1].split("function revokeStill")[0]
    assert load.index("if (!loopback())") < load.index("env.api.videoWatch") and "DRAFT_LAN" in load, "the notice is drawn before anything of the draft is asked"
    assert 'button("Render it", renderIt' in page
    foot = page.split("function footer()")[1].split("function draw()")[0]
    assert "loopback()" in foot.split('"Render it"')[0].rsplit("if (", 1)[1]
    assert "textContent" not in section


def test_render_it_reads_then_approves_the_hash_it_read_then_answers_and_runs():
    body = source("views", "lobby-captions.js").split("async function renderIt")[1].split("function draftSection")[0]
    assert body.index("videoDraftApprove(project(), task)") < body.index("videoDraftApprove(project(), task, read.draft.sha256)") < body.index('"continue"') < body.index("videoRun")
    assert 'modeNow() !== "draft"' in body and "loopback()" in body


def test_the_api_and_the_permissions_name_the_new_write_and_the_list_names_the_draft_state():
    assert '/videos/${enc(id)}/draft/approve' in source("api.js") and 'videoDraftApprove: "video-draft-approve"' in source("permissions.js")
    assert "Look at the draft" in source("views", "lobby-video-model.js") and "Look at the draft" in source("views", "lobby-videos.js")
