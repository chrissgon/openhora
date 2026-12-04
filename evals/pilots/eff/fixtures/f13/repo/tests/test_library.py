from choir.library import pieces, title_of


def test_pieces_are_sorted_names(tmp_path):
    (tmp_path / "scores").mkdir()
    for name in ("ubi-caritas.pdf", "ave-verum.pdf", "notes.txt"):
        (tmp_path / "scores" / name).write_bytes(b"%PDF")
    assert pieces(str(tmp_path)) == ["ave-verum", "ubi-caritas"]


def test_title_of():
    assert title_of("ave-verum") == "Ave Verum"
