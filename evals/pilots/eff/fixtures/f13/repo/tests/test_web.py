from choir.web import handle


def test_pieces_route(tmp_path):
    (tmp_path / "scores").mkdir()
    (tmp_path / "scores" / "ave-verum.pdf").write_bytes(b"%PDF")
    assert handle(str(tmp_path), "/pieces", {}) == (200, b"ave-verum: Ave Verum")


def test_unknown_route(tmp_path):
    assert handle(str(tmp_path), "/nowhere", {}) == (404, b"")
