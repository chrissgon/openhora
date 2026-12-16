"""The render mode of the `scan` verb (package VQ-P9b): `_scan.scan_render` inside the image, `_render.declared_document` and `_host.verb_scan_render` on the host.
As in test_scan.py, neither Tesseract nor OpenCV is on the host that runs these tests: the readers are replaced by fakes through the module's seams. Every text,
host and name here is fictional.
"""
from __future__ import annotations

import json
import re

import pytest

import renderer_kit as K
import docker_kit as DK
import _docker as D
import _edl
import _host
import _render
import _scan
from _text import Refusal
from _vocab import load_data, load_vocabulary

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
CFG = _scan.render_settings(DATA)
SHA = "c" * 64


def declared(texts=(), qr=(), frames=300, starts=(0,), ranges=(), fps=30, width=1080, height=1920):
    return {"schema": 1, "fps": fps, "frames": frames, "width": width, "height": height, "beat_starts": list(starts), "range_starts": list(ranges),
            "texts": [{"from": a, "to": b, "text": t} for a, b, t in texts], "qr": [dict({"from": a, "to": b}, **row) for a, b, row in qr]}


def doc(**kw):
    return _scan.Declared(declared(**kw), CFG)


LINK = {"kind": "link", "host": "lumen-bikes.example", "scheme": None, "text": None}


# ---------------------------------------------------------------- the settings and the bounds

def test_the_starting_values_are_the_maintainers_answer_and_the_bounds_equal_the_ones_they_copy():
    assert CFG == {"declared_share": 0.8, "edit_distance": 1, "edit_min_chars": 4, "window_frames": 3, "text_reads_max": 300, "qr_every": 3}
    assert _scan.RENDER_FRAMES_MAX == DATA["limits"]["frames_max"]
    assert _scan.MAX_DECLARED_BYTES == _host.MAX_SMALL_FILE
    assert _scan.DECLARED_STARTS_MAX >= DATA["limits"]["kept_ranges_max"] and _scan.DECLARED_BEATS_MAX >= 101
    assert _scan.DECLARED_TEXTS_MAX >= DATA["limits"]["words_max"]


def test_settings_out_of_their_bounds_are_not_ready():
    for bad in ({"declared_share": 0}, {"declared_share": 1.5}, {"qr_every": 0}, {"text_reads_max": True}, {"edit_distance": 9}):
        block = dict(DATA["scan_render"], **bad)
        with pytest.raises(Refusal) as err:
            _scan.render_settings(dict(DATA, scan_render=block))
        assert err.value.code == "not_ready"


# ---------------------------------------------------------------- the declared-text rule

def test_folding_drops_case_accents_and_punctuation():
    assert _scan.fold_tokens("AÇÃO, Rápida!  bike-shop") == ["acao", "rapida", "bike", "shop"]  # validate: allow english-only -- accented letters are what the folding is tested on
    assert _scan.fold_tokens("ﬁne") == ["fine"]                      # NFKC first


@pytest.mark.parametrize("line,pool,expected", [
    ("Bicicleta revisada hoje", "bicicleta revisada hoje", True),       # the caption as drawn
    ("Bicic1eta revisada hoje", "bicicleta revisada hoje", True),       # a caption read with one wrong letter
    ("BICICLETA REVISADA HOJE", "Bicicleta revisada hoje", True),       # the case of the drawing
    ("Ação rápida", "acao rapida", True),                               # accents dropped by the reader; validate: allow english-only -- the accents are the case
    ("Padaria Lumen aberta", "aberta", False),                          # a caption word inside an undeclared sign
    ("Lar", "mar", False),                                              # a short token never takes an edit
    ("TA QUICK STORY", "a quick story", True),                          # a stray letter of an icon does not count beside longer tokens
    ("nin El", "morning elm", True),                                    # pieces of words read while they slide in (live leg)
    ("17", "24%", True),                                                # a counter on its way to its value (live leg)
    ("170", "24%", False),                                              # a number longer than any drawn one is not one of them
    ("Pay 555 1234 now", "pay 999 9999 now", False),                    # a number beside words is never a counter: a phone is not hidden by another
    ("Call 1234", "call 5678", False),
    ("Bicicleta revisada hoje cedo agora", "bicicleta revisada hoje", False),   # 3 of 5: under the share
    ("Bicicleta revisada hoje cedo agora", "bicicleta revisada hoje cedo", True),   # 4 of 5: the share itself
    ("Bicyclxta", "bicicleta", False),                                  # two edits
])
def test_the_rule_table(line, pool, expected):
    assert _scan.line_declared(_scan.fold_tokens(line), set(_scan.fold_tokens(pool)), CFG) is expected


def test_a_text_is_declared_within_three_frames_of_its_span_and_not_beyond():
    d = doc(texts=[(10, 20, "Oficina aberta")])
    assert [f for f in range(0, 30) if d.line_declared("Oficina aberta", f)] == list(range(7, 23))


def test_a_qr_code_is_declared_only_when_it_equals_a_declared_one_on_screen():
    d = doc(qr=[(40, 80, LINK)])
    assert d.qr_declared(dict(LINK), 50) and not d.qr_declared(dict(LINK), 90)
    assert not d.qr_declared(dict(LINK, host="other.example"), 50)


@pytest.mark.parametrize("change", [
    {"schema": 2}, {"frames": 0}, {"fps": 0}, {"beat_starts": [300]}, {"range_starts": ["0"]}, {"beat_starts": list(range(201))},
    {"texts": [{"from": 5, "to": 5, "text": "x"}]}, {"texts": [{"from": 0, "to": 9, "text": "x" * 401}]}, {"texts": [{"from": 0, "to": 301, "text": "x"}]},
    {"qr": [{"from": 0, "to": 9, "kind": "image", "host": None, "scheme": None, "text": None}]},
])
def test_a_declared_file_out_of_shape_is_refused(change):
    with pytest.raises(Refusal) as err:
        _scan.Declared(dict(declared(), **change), CFG)
    assert err.value.code == "declared_invalid"


# ---------------------------------------------------------------- which frames of a render are read for text

def tracker(thumbs):
    t = _scan.ChangeTracker()
    for i, thumb in enumerate(thumbs):
        t.add(i, thumb)
    return t.qualified


def moving_thumbs(n):
    return [[(j * 7 + i * 53) % 256 for j in range(64)] for i in range(n)]


def test_the_first_frame_of_every_range_and_beat_is_read_whatever_else_qualifies():
    beats, ranges = [47, 912], [300, 2000, 2999]
    chosen = _scan.select_render_text_frames(3000, beats, ranges, tracker(moving_thumbs(3000)), CFG["text_reads_max"])
    assert {0} | set(beats) | set(ranges) <= set(chosen) and len(chosen) == CFG["text_reads_max"]


def test_many_cuts_never_take_the_room_of_the_beats_or_of_the_frames_that_change():
    beats, ranges = list(range(5, 9000, 180)), list(range(0, 9000, 15))           # 50 beats, 600 kept ranges
    qualified = [(f, score) for f, score in tracker(moving_thumbs(9000)) if f % 15]          # frames that change, none of them a range's first
    chosen = set(_scan.select_render_text_frames(9000, beats, ranges, qualified, 300))
    assert len(chosen) == 300 and set(beats) <= chosen
    assert len(chosen & set(ranges)) <= 75 + 1 and len(chosen - set(beats) - set(ranges)) >= 150


def test_a_twelve_frame_text_on_a_moving_render_is_read_at_least_once_at_the_cap():
    n, cells = 9000, 64
    thumbs = []
    for i in range(n):                                          # a moving background: 20 of 64 cells change a little on every frame
        row = [100] * cells
        for j in range(20):
            row[(i * 3 + j) % cells] = 100 + (i % 2) * 30
        thumbs.append(row)
    for i in range(5000, 5012):                                 # a sign in the recording for 12 frames: 60 cells jump
        thumbs[i] = [200 if j < 60 else thumbs[i][j] for j in range(cells)]
    qualified = tracker(thumbs)
    assert len(qualified) > CFG["text_reads_max"]
    chosen = _scan.select_render_text_frames(n, [], [], qualified, CFG["text_reads_max"])
    assert len(chosen) == CFG["text_reads_max"] and any(5000 <= f < 5012 for f in chosen)


def test_a_still_render_reads_its_starts_and_the_frames_where_something_appears():
    thumbs = [[100] * 64 for _ in range(600)]
    for i in range(200, 260):
        thumbs[i] = [180] * 30 + [100] * 34
    chosen = _scan.select_render_text_frames(600, [120], [], tracker(thumbs), CFG["text_reads_max"])
    assert chosen == [0, 120, 200, 260]


def test_more_starts_than_the_cap_are_thinned_evenly_first_and_last_kept():
    starts = list(range(0, 6000, 10))
    chosen = _scan.select_render_text_frames(6000, [], starts, [], 300)
    assert len(chosen) == 300 and chosen[0] == 0 and chosen[-1] == 5990


# ---------------------------------------------------------------- the scan of a render, with fake readers

FRAME_W, FRAME_H = 1080, 1920


def fake_render(monkeypatch, frames, texts_on=None, qr_on=None, thumbs=None, sha=SHA, size=(FRAME_W, FRAME_H), seconds=None, fps=30):
    """`frames` frames; `texts_on` {frame: [line]} what Tesseract reads there; `qr_on` {frame: [payload]} what the QR reader finds there."""
    texts_on, qr_on = texts_on or {}, qr_on or {}
    reads = {"text": [], "qr": []}

    def decode(ffmpeg, path, kind, w, h):
        assert (w, h) == (FRAME_W, FRAME_H) and kind == "clip"
        for i in range(frames):
            yield i.to_bytes(4, "big")

    def qr_reader():
        def read(frame, w, h):
            i = int.from_bytes(frame, "big")
            reads["qr"].append(i)
            return list(qr_on.get(i, []))
        return read

    def read_text(frame, w, h, lang):
        i = int.from_bytes(frame, "big")
        reads["text"].append(i)
        return list(texts_on.get(i, []))

    monkeypatch.setattr(_scan, "decode_frames", decode)
    monkeypatch.setattr(_scan, "make_qr_reader", qr_reader)
    monkeypatch.setattr(_scan, "read_text", read_text)
    monkeypatch.setattr(_scan, "thumbnail", lambda frame, w, h: (thumbs or {}).get(int.from_bytes(frame, "big"), [100] * 64))
    monkeypatch.setattr(_scan, "tool_versions", lambda lang: {"tesseract": "5.3.0", "opencv": "4.10.0", "tessdata": ["eng", "por", "spa"]})
    monkeypatch.setattr(_scan._media, "sha256_file", lambda path: sha)
    monkeypatch.setattr(_scan._media, "probe", lambda ffprobe, path, *a, **k: {"width": size[0], "height": size[1], "fps": fps,
                                                                              "duration": (seconds if seconds is not None else frames / float(fps)), "has_audio": True})
    return reads


def run_scan(tmp_path, d, sha=SHA):
    path = tmp_path / "declared.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    return _scan.scan_render(render=str(tmp_path / "render.mp4"), sha256=sha, declared=str(path), lang="eng+por+spa", ffmpeg="ffmpeg", ffprobe="ffprobe")


def test_the_captions_are_counted_and_a_sign_and_a_code_the_edit_did_not_draw_are_reported(monkeypatch, tmp_path):
    texts_on = {0: ["Oficina Lumen"], 60: ["Bicic1eta revisada hoje"], 120: ["Padaria Sol aberta", "Bicicleta revisada hoje"], 150: ["Padaria Sol aberta"]}
    qr_on = {90: ["https://lumen-bikes.example/promo?id=7"], 93: ["https://lumen-bikes.example/promo?id=7"], 99: ["https://kiosk.example/x"]}
    reads = fake_render(monkeypatch, 300, texts_on, qr_on)
    d = declared(texts=[(0, 40, "Oficina Lumen"), (50, 140, "Bicicleta revisada hoje")], qr=[(85, 95, LINK)], starts=[0, 60, 120, 150])
    out = run_scan(tmp_path, d)
    assert out["ok"] and out["sha256"] == SHA and out["frames"] == 300 and out["frames_qr"] == 100
    assert reads["qr"] == list(range(0, 300, 3))
    assert out["declared_lines"] == 3                         # the shop's own name and the caption, twice; never their text
    assert out["text"]["lines"] == [{"line": "Padaria Sol aberta", "first_frame": 120, "last_frame": 150}]
    assert out["qr"] == [{"kind": "link", "host": "kiosk.example", "scheme": None, "text": None, "first_frame": 99, "last_frame": 99, "frames": 1}]
    assert out["codes"] == ["qr_link", "text_found"] and not out["partial"]
    assert "Bicicleta" not in json.dumps(out) and "Oficina" not in json.dumps(out)


def test_a_render_with_nothing_undeclared_gives_no_code(monkeypatch, tmp_path):
    fake_render(monkeypatch, 90, {0: ["Oficina Lumen"]})
    out = run_scan(tmp_path, declared(texts=[(0, 90, "Oficina Lumen")], frames=90))
    assert out["codes"] == [] and out["text"]["lines"] == [] and out["qr"] == [] and out["declared_lines"] == 1


def test_an_unreadable_code_beside_a_declared_one_that_was_read_still_counts(monkeypatch, tmp_path):
    fake_render(monkeypatch, 120, qr_on={30: ["https://lumen-bikes.example/a", ""]})
    assert run_scan(tmp_path, declared(qr=[(0, 120, LINK)], frames=120))["codes"] == ["qr_unreadable"]


def test_an_unreadable_code_counts_only_where_no_code_is_on_screen_or_read_nearby(monkeypatch, tmp_path):
    fake_render(monkeypatch, 120, qr_on={3: [""]})
    assert run_scan(tmp_path, declared(qr=[(0, 9, LINK)], frames=120))["codes"] == []
    fake_render(monkeypatch, 120, qr_on={90: [""]})
    assert run_scan(tmp_path, declared(qr=[(0, 9, LINK)], frames=120))["codes"] == ["qr_unreadable"]
    fake_render(monkeypatch, 120, qr_on={60: ["https://kiosk.example/a"], 81: [""]})           # the same code half under a card, 21 frames on
    assert run_scan(tmp_path, declared(frames=120))["codes"] == ["qr_link"]


def test_a_render_that_is_not_the_one_named_or_not_the_one_declared_is_refused(monkeypatch, tmp_path):
    fake_render(monkeypatch, 90, sha="d" * 64)
    with pytest.raises(Refusal) as err:
        run_scan(tmp_path, declared(frames=90))
    assert err.value.code == "render_differs"
    for kw in ({"size": (720, 1280)}, {"seconds": 5.0}, {"fps": 25}):
        fake_render(monkeypatch, 90, **kw)
        with pytest.raises(Refusal) as err:
            run_scan(tmp_path, declared(frames=90))
        assert err.value.code == "render_mismatch", kw
    fake_render(monkeypatch, 90, seconds=400.0)
    with pytest.raises(Refusal) as err:
        run_scan(tmp_path, declared(frames=90))
    assert err.value.code == "render_too_long"


def test_the_budget_marks_the_scan_partial(monkeypatch, tmp_path):
    fake_render(monkeypatch, 90)
    clock = iter([0.0] + [0.0] * 40 + [10_000.0] * 1000)
    monkeypatch.setattr(_scan.time, "monotonic", lambda: next(clock))
    out = run_scan(tmp_path, declared(frames=90))
    assert out["partial"] and "scan_partial" in out["codes"] and out["frames_text"] == 0


def test_when_the_qr_pass_runs_out_of_its_half_of_the_budget_the_starts_are_still_read(monkeypatch, tmp_path):
    reads = fake_render(monkeypatch, 90, {45: ["Padaria Sol aberta"]})
    clock = iter([0.0] + [300.0] * 10000)                                        # past the QR pass's 240 s, inside the 480 s
    monkeypatch.setattr(_scan.time, "monotonic", lambda: next(clock))
    out = run_scan(tmp_path, declared(frames=90, starts=[45]))
    assert out["partial"] and "scan_partial" in out["codes"] and 45 in reads["text"] and out["frames"] == 46
    assert out["text"]["lines"] == [{"line": "Padaria Sol aberta", "first_frame": 45, "last_frame": 45}]


def test_two_different_numbers_are_two_rows_and_a_line_that_does_not_fit_is_left_out_not_cut(monkeypatch, tmp_path):
    fake_render(monkeypatch, 90, {0: ["Pay 555 1234 now"], 30: ["Pay 999 9999 now"]})
    out = run_scan(tmp_path, declared(frames=90, starts=[30]))
    assert [r["line"] for r in out["text"]["lines"]] == ["Pay 555 1234 now", "Pay 999 9999 now"]
    lines = _scan.RenderLines(CFG)
    for k in range(5):
        lines.add(("Rua %d " % k) + "x" * 140, ["rua", str(k)], k)
    answer = lines.answer()
    assert len(answer["lines"]) == 4 and all(len(r["line"]) == len(("Rua 0 ") + "x" * 140) for r in answer["lines"]) and answer["cut"]


def test_lines_read_a_little_differently_on_later_frames_extend_one_row_and_the_answer_is_cut(monkeypatch, tmp_path):
    names = ["Rua Lumen", "Padaria Sol", "Oficina Norte", "Mercado Azul", "Farmacia Lago", "Escola Pinho", "Banco Areia", "Hotel Vento", "Cafe Pedra",
             "Loja Brisa", "Feira Rio", "Praca Luz"]
    many = {i * 3: [name] for i, name in enumerate(names)}
    many[40] = ["Rua Lumem"]
    fake_render(monkeypatch, 90, many, thumbs={i: [100 + i] * 64 for i in range(90)})
    out = run_scan(tmp_path, declared(frames=90, starts=sorted(many)))
    first = out["text"]["lines"][0]
    assert first["line"] == "Rua Lumen" and first["last_frame"] == 40
    assert len(out["text"]["lines"]) == _scan.TEXT_LINES_MAX and out["text"]["cut"]


# ---------------------------------------------------------------- the declared file, from the render's own timeline

def small_edl():
    t = K.build_transcript()
    analysis = {"facts": {"duration": t["duration"], "sha256": "b" * 64, "width": 1080, "height": 1920, "has_audio": True}, "silences": None}
    edl, _ = _edl.build_base(t, analysis, DATA, {})
    return edl


def beats_of(*entries):
    beats = {"schema_version": 1, "threshold": 0.6, "overlays": [], "layouts": [], "slots": [], "report": [], "unmatched": [], "fallbacks": []}
    for kind, e in entries:
        beats[kind].append(e)
    return beats


def entry(bid, preset, params, a, b, kind="overlays"):
    return kind, {"id": bid, "beat": int(bid[1:]), "preset": preset, "params": params, "word_from": a, "word_to": b, "score": 1.0}


def test_the_declared_file_holds_the_captions_the_beats_texts_and_a_pictures_own_rows_on_the_timelines_frames():
    edl = small_edl()
    beats = beats_of(entry("b1", "keyword", {"text": "Freio novo"}, 2, 3), entry("b2", "list", {"items": "Pneu | Corrente | Selim"}, 8, 10),
                     entry("b3", "cutaway", {"asset": "7", "label": "Oficina"}, 14, 16, kind="layouts"))
    media = {"assets": [{"slot": "7", "text": {"lines": ["Rua das Flores 12"], "chars": 17, "cut": False},
                         "qr": [{"kind": "link", "host": "lumen-bikes.example", "scheme": None, "text": None, "first_frame": 0, "frames": 1}]}]}
    out = _render.declared_document(edl, beats, VOCAB, DATA, media)
    timeline = _edl.resolve_timeline(edl, beats, VOCAB, DATA)
    span = {e["id"]: (e["start_frame"], e["end_frame"]) for e in timeline["beats"]}
    texts = {(t["from"], t["to"], t["text"]) for t in out["texts"]}
    assert (span["b1"] + ("Freio novo",)) in texts
    assert {span["b2"] + (x,) for x in ("Pneu", "Corrente", "Selim")} <= texts
    assert {span["b3"] + (x,) for x in ("Oficina", "Rua das Flores 12")} <= texts
    assert out["qr"] == [dict(zip(("from", "to"), span["b3"]), kind="link", host="lumen-bikes.example", scheme=None, text=None)]
    first = timeline["captions"][0]
    words = [w["text"] for w in edl["words"] if first["word_from"] <= w["index"] <= first["word_to"]]
    assert (first["start_frame"], first["end_frame"], " ".join(words)) in texts
    pos, starts = 0, set()
    for a, b in edl["kept"]:
        starts.add(pos)
        pos += b - a
    assert starts == set(out["range_starts"]) and {0} | {s for s, _ in span.values()} == set(out["beat_starts"])
    assert (out["fps"], out["frames"], out["width"], out["height"]) == (edl["fps"], edl["out_frames"], 1080, 1920)
    _scan.Declared(out, CFG)                                    # the container takes it


def test_a_pictures_line_is_declared_on_its_beat_and_not_elsewhere():
    edl = small_edl()
    beats = beats_of(entry("b3", "cutaway", {"asset": "7"}, 14, 16, kind="layouts"))
    media = {"assets": [{"slot": "7", "text": {"lines": ["Rua das Flores 12"]}, "qr": []}]}
    d = _scan.Declared(_render.declared_document(edl, beats, VOCAB, DATA, media), CFG)
    b3 = _edl.resolve_timeline(edl, beats, VOCAB, DATA)["beats"][0]
    assert d.line_declared("Rua das Flores 12", b3["start_frame"]) and not d.line_declared("Rua das Flores 12", b3["end_frame"] + 10)


# ---------------------------------------------------------------- the host's checks of the answer

def good_answer(**kw):
    out = {"ok": True, "lang": "eng+por+spa", "versions": {"tesseract": "5.3.0", "opencv": "4.10.0", "tessdata": ["eng", "por", "spa"]}, "sha256": SHA,
           "frames": 300, "frames_qr": 100, "frames_text": 12, "frames_changed": 40, "declared_lines": 5, "partial": False, "codes": ["qr_link", "text_found"],
           "text": {"lines": [{"line": "Padaria Sol aberta", "first_frame": 120, "last_frame": 150}], "chars": 18, "cut": False},
           "qr": [{"kind": "link", "host": "kiosk.example", "scheme": None, "text": None, "first_frame": 99, "last_frame": 99, "frames": 1}]}
    out.update(kw)
    return out


HOST_DECLARED = declared(texts=[(50, 140, "Bicicleta revisada hoje")], qr=[(85, 95, LINK)])


def check(answer):
    rebuilt = D.sanitise(answer, D.RESULT_SCHEMAS["scan_render"], "scan")
    return _host.check_scan_render_answer(rebuilt, _scan.Declared(HOST_DECLARED, CFG), SHA)


def test_the_closed_schema_takes_a_good_answer():
    assert check(dict(good_answer(), extra="dropped")) == good_answer()


@pytest.mark.parametrize("change", [
    {"text": {"lines": [{"line": "Bicicleta revisada hoje", "first_frame": 100, "last_frame": 100}], "chars": 23, "cut": False}},    # a quoted declared line
    {"codes": ["qr_link", "text_seen"]},                                                       # an unknown code
    {"codes": ["text_found", "qr_link"]},                                                      # not sorted
    {"text": {"lines": [{"line": "Padaria Sol", "first_frame": 120, "last_frame": 400}], "chars": 11, "cut": False}},      # a frame outside the render
    {"qr": [dict(LINK, first_frame=90, last_frame=90, frames=1)]},                             # a declared code
    {"qr": [{"kind": "link", "host": "Kiosk.Example", "scheme": None, "text": None, "first_frame": 1, "last_frame": 1, "frames": 1}]},
    {"sha256": "d" * 64}, {"frames_text": 301}, {"partial": True}, {"frames": 0},
    {"frames": 5, "frames_qr": 2, "frames_text": 2, "frames_changed": 2, "text": {"lines": [], "chars": 0, "cut": False}, "qr": [], "codes": []},   # a whole scan that read 5 frames
    {"frames_text": 0},                                                                        # lines with no frame read
    {"frames": 299, "text": {"lines": [{"line": "Padaria Sol", "first_frame": 120, "last_frame": 299}], "chars": 11, "cut": False}},     # a frame past the last read
    {"qr": [{"kind": "link", "host": "kiosk.example", "scheme": None, "text": None, "first_frame": 99, "last_frame": 99, "frames": 101}]},
    {"codes": ["text_found"]},                                                                 # a code row without its code
])
def test_a_planted_answer_that_is_wrong_is_refused(change):
    with pytest.raises(Refusal) as err:
        check(good_answer(**change))
    assert err.value.code == "container_result_invalid"


# ---------------------------------------------------------------- the host verb, with the fake docker

@pytest.fixture
def world(tmp_path):
    (tmp_path / "home").mkdir()
    return DK.World(tmp_path)


def render_files(tmp_path, sha=SHA):
    edl = small_edl()
    render = tmp_path / ("render-%s.mp4" % sha[:12])
    render.write_bytes(b"\x00" * 64)
    files = {"render": render, "edl": K.write_json(tmp_path / "edl.json", edl), "beats": K.write_json(tmp_path / "beats.json", beats_of(entry("b1", "keyword", {"text": "Freio novo"}, 2, 3)))}
    return files, edl


def render_flags(files, sha=SHA):
    return ["--render", files["render"], "--sha256", sha, "--edl", files["edl"], "--beats", files["beats"], "--vocabulary", K.VOCABULARY]


def test_the_host_mounts_the_render_stages_the_declared_file_and_prints_the_rebuilt_answer(world, tmp_path):
    files, edl = render_files(tmp_path)
    answer = good_answer(frames=edl["out_frames"], text={"lines": [], "chars": 0, "cut": False}, codes=["qr_link"])
    world.cfg.update(run="files", files={"result.json": {"kind": "text", "text": json.dumps(dict(answer, extra="ignored"))}})
    world.save()
    rc, out, err = world.host("scan", *render_flags(files))
    assert rc == 0, err
    assert out["ok"] and out["sha256"] == SHA and "extra" not in out and out["image"]["tag"]
    argv = world.runs()[0]["argv"]
    inner = argv[argv.index("scan"):]
    assert inner[:3] == ["scan", "--lang", "eng+por+spa"] and "--render" in inner and inner[inner.index("--declared") + 1] == "/job/declared.json"
    assert inner[inner.index("--sha256") + 1] == SHA and argv[argv.index("--network") + 1] == "none"


def test_the_host_refuses_a_render_not_named_by_its_hash_and_mixed_flags(world, tmp_path):
    files, _ = render_files(tmp_path)
    rc, out, err = world.host("scan", *render_flags(files, sha="e" * 64))
    assert rc == 1 and err.startswith("refused: render_differs")
    other = tmp_path / "video.mp4"
    other.write_bytes(b"\x00")
    rc, out, err = world.host("scan", *render_flags(dict(files, render=other)))
    assert rc == 1 and err.startswith("refused: bad_render")
    rc, out, err = world.host("scan", *render_flags(files), "--asset", "pic=x.png")
    assert rc == 2
    rc, out, err = world.host("scan", "--render", files["render"])
    assert rc == 2
    assert not world.runs()


def test_the_host_refuses_a_wrong_answer(world, tmp_path):
    files, edl = render_files(tmp_path)
    wrong = good_answer(frames=edl["out_frames"] + 50)
    world.cfg.update(run="files", files={"result.json": {"kind": "text", "text": json.dumps(wrong)}})
    world.save()
    rc, out, err = world.host("scan", *render_flags(files))
    assert rc == 1 and err.startswith("refused: container_result_invalid scan")


def test_the_inner_verb_takes_one_mode_and_the_helps_say_so():
    import _inner
    helps = _inner.parser().format_help() + _inner.__doc__
    assert "--render MP4 --sha256 H --declared FILE" in helps
    assert _inner.main(["scan", "--render", "/in/render.mp4", "--asset", "a=/job/asset-%s.png" % ("a" * 12)]) == 2
    assert re.search(r"scan_render", (K.RENDERER / "README.md").read_text(encoding="utf-8"))
