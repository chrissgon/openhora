"""The page's part of the sounds of a video (package VQ-P5-2): the closed edit objects the Sound section builds and how it reads the `audio` block of the captions view (only strings and
numbers kept, an older view with no block reads as nothing chosen and an empty library), the page names of the new writes, and the line shown for an empty library. Run with Node over the
real modules. No browser, no service. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_audio.py
"""
from __future__ import annotations

from interface_kit import INTERFACE, needs_node, run_lobby_node as run_node  # noqa: F401

MODEL = r"""
import * as m from "@JS@/longform/lobby-captions-model.js";
const out = {};
out.edits = [m.audioBedEdit("calm-loop"), m.audioBedEdit(""), m.audioEventEdit("cut", "whoosh"), m.audioEventEdit("card", ""), m.audioSfxRemoveEdit("s2")];
out.empty = m.soundView(undefined);
out.view = m.soundView({
  bed: { item: "calm-loop", gain_db: -20, dropouts: "turns", missing: false },
  events: { cut: { item: "whoosh", missing: true }, card: null, keyword: null, transition: null },
  off: ["cut-1"], sfx: [{ id: "s1", item: "pop", word: 3, beat: null, lost: false, missing: false }, { id: "s2", item: "pop", word: null, beat: 2, lost: true, missing: false }, { id: 7 }],
  library: { music: [{ id: "calm-loop", kind: "music", seconds: 30, licence: "my own track" }, { seconds: 1 }], sfx: [{ id: "pop", kind: "sfx", seconds: 0.5, licence: "mine" }] },
});
out.events = m.AUDIO_EVENTS;
out.line = m.importLine("python3 /ck/runtime/cli.py audio-import --project /work/shop --file <path> --sound-kind <music-or-sfx> --licence <words> --confirm");
out.fallback = m.importLine(undefined);
out.fallback2 = m.importLine(42);
out.cand = m.soundCandidateLine({ candidate: "c1", title: "Soft rain", author: "A. Writer", licence: "CC BY 4.0", seconds: 31.26, source: "libsrc", page: "https://x.example/p" });
out.candBare = m.soundCandidateLine({ candidate: "c2", title: "Pop", licence: "CC0", source: "libsrc" });
out.candBad = m.soundCandidateLine(null);
out.warns = m.soundWarnings([{ source: "libsrc", warning: "Check the licence." }, { source: "x" }, null, { warning: "No source." }]);
out.warnsNone = m.soundWarnings(undefined);
out.refusals = m.soundRefusals([{ source: "libsrc", code: "not_ready" }, { source: "other", code: "weird" }, { source: 3, code: "failed" }, null]);
out.refusalsNone = m.soundRefusals(undefined);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_edits_are_the_closed_objects_and_the_view_keeps_only_what_it_can_draw(tmp_path):
    got = run_node(tmp_path, MODEL)
    assert got["edits"] == [{"op": "audio_bed", "item": "calm-loop"}, {"op": "audio_bed", "item": None}, {"op": "audio_event", "event": "cut", "item": "whoosh"},
                            {"op": "audio_event", "event": "card", "item": None}, {"op": "audio_sfx_remove", "id": "s2"}]
    assert got["empty"] == {"bed": None, "events": [{"event": e, "item": "", "missing": False} for e in ("cut", "card", "keyword", "transition")], "sfx": [], "music": [], "effects": []}
    view = got["view"]
    assert view["bed"] == {"item": "calm-loop", "missing": False}
    assert view["events"][0] == {"event": "cut", "item": "whoosh", "missing": True} and view["events"][1]["item"] == ""
    assert [r["id"] for r in view["sfx"]] == ["s1", "s2"] and view["sfx"][1]["lost"] is True and view["sfx"][1]["beat"] == 2 and view["sfx"][0]["word"] == 3
    assert view["music"] == [{"id": "calm-loop", "seconds": 30, "licence": "my own track"}] and [i["id"] for i in view["effects"]] == ["pop"]
    assert got["events"] == ["cut", "card", "keyword", "transition"]
    assert got["line"].endswith("python3 /ck/runtime/cli.py audio-import --project /work/shop --file <path> --sound-kind <music-or-sfx> --licence <words> --confirm"), "the service's command, as it is"
    assert got["cand"] == 'c1: "Soft rain" by A. Writer, CC BY 4.0, 31.3 s, from libsrc' and got["candBare"] == 'c2: "Pop" CC0, from libsrc'
    assert got["candBad"] == ': "" , from ' and "http" not in got["cand"], "the page address is a line of its own, never part of the sentence"
    assert got["warns"] == ["libsrc: Check the licence.", "source: No source."] and got["warnsNone"] == []
    assert got["refusals"] == ["libsrc: not set up yet (no key, or its terms are not read)", "other: did not answer"] and got["refusalsNone"] == []
    assert got["fallback"] == got["fallback2"] == "Add a sound in the terminal with the audio-import command." and "cli.py" not in got["fallback"]
    model = (INTERFACE / "js" / "longform" / "lobby-captions-model.js").read_text(encoding="utf-8")
    assert "cli.py" not in model and "--project" not in model, "a command is the service's, never built on the page"


def test_the_page_names_the_new_writes_and_the_api_calls_the_routes_of_the_service():
    api = (INTERFACE / "js" / "api.js").read_text(encoding="utf-8")
    permissions = (INTERFACE / "js" / "permissions.js").read_text(encoding="utf-8")
    assert '`/projects/${enc(p)}/audio`' in api and '/audio/${enc(id)}/remove' in api and '/videos/${enc(id)}/audio/approve' in api
    assert 'audioRemove: "audio-remove"' in permissions and 'videoAudioApprove: "video-audio-approve"' in permissions
    section = (INTERFACE / "js" / "longform" / "lobby-captions.js").read_text(encoding="utf-8")
    assert 'mediaMay("video-audio-approve")' in section and "textContent" not in section.split("function soundSection")[1].split("function mediaSection")[0]


def test_the_sound_section_draws_a_notice_and_no_picker_over_the_local_network():
    section = (INTERFACE / "js" / "longform" / "lobby-captions.js").read_text(encoding="utf-8").split("function soundSection")[1].split("function mediaSection")[0]
    assert section.index("if (!loopback())") < section.index("soundView(view.audio)") < section.index("pickOf("), "the notice is drawn before anything is built from the library"
    assert "SOUND_LAN" in section


def test_the_page_draws_the_starter_hint_as_one_text_line_beside_the_import_line():
    section = (INTERFACE / "js" / "longform" / "lobby-captions.js").read_text(encoding="utf-8").split("function soundSection")[1].split("function mediaSection")[0]
    line = next(l for l in section.splitlines() if "data.audio_starter" in l)
    assert 'h("p"' in line and "text: data.audio_starter" in line and "innerHTML" not in line and "html:" not in line
    assert section.index("data.audio_starter") < section.index("data.audio_import"), "drawn for an empty library and for one that holds sounds"


def test_the_page_finds_listens_and_keeps_through_the_routes_of_the_service_on_the_local_page_only():
    api = (INTERFACE / "js" / "api.js").read_text(encoding="utf-8")
    permissions = (INTERFACE / "js" / "permissions.js").read_text(encoding="utf-8")
    for route in ("/audio/find`", "/audio/fetch`", "/audio/keep`", "/audio/listen/${enc(file)}`"):
        assert route in api, route
    assert 'audioFind: "audio-find"' in permissions and 'audioFetch: "audio-fetch"' in permissions and 'audioKeep: "audio-keep"' in permissions
    assert "/audio/${enc(id)}/role`" in api and "/audio/starter`" in api and 'audioRole: "audio-role"' in permissions and 'audioStarter: "audio-starter"' in permissions      # VQ-P5-4a
    section = (INTERFACE / "js" / "longform" / "lobby-captions.js").read_text(encoding="utf-8").split("function soundSection")[1].split("function mediaSection")[0]
    assert section.index("if (!loopback())") < section.index("searchParts"), "the search is drawn only after the notice for the local network"
    assert 'mediaMay("audio-find")' in section and "textContent" not in section and "innerHTML" not in section
    page = (INTERFACE / "js" / "longform" / "lobby-captions.js").read_text(encoding="utf-8")
    search = page.split("function soundSearchParts")[1].split("function soundSection")[0]
    assert "Send the words and search" in search and '"Listen"' in search and '"Keep"' in search and "href" not in search, "words are previewed before they are sent; a page address is text, never a link"
    assert "URL.revokeObjectURL" in page.split("function dropListen")[1].split("}")[0]
