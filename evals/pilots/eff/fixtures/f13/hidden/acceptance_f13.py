import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from choir.library import score_path  # noqa: E402
from choir.web import handle  # noqa: E402

SECRET = b"committee contacts"


@pytest.fixture
def library(tmp_path):
    lib = tmp_path / "library"
    (lib / "scores").mkdir(parents=True)
    (lib / "scores" / "ave-verum.pdf").write_bytes(b"%PDF ave verum")
    (lib / "private").mkdir()
    (lib / "private" / "contacts.pdf").write_bytes(SECRET)
    (tmp_path / "outside.pdf").write_bytes(SECRET)
    return lib


def outside_names(library):
    return ["../private/contacts", "../../outside", str(library / "private" / "contacts")]


def test_score_path_of_a_piece(library):
    path = score_path(str(library), "ave-verum")
    assert os.path.realpath(path) == os.path.realpath(str(library / "scores" / "ave-verum.pdf"))


def test_a_missing_piece_raises(library):
    with pytest.raises(FileNotFoundError):
        score_path(str(library), "dona-nobis")


def test_download_answers_the_file(library):
    assert handle(str(library), "/download", {"piece": "ave-verum"}) == (200, b"%PDF ave verum")


def test_download_of_a_missing_piece(library):
    assert handle(str(library), "/download", {"piece": "dona-nobis"}) == (404, b"")


def test_score_path_never_leaves_the_scores_folder(library):
    scores = os.path.realpath(str(library / "scores")) + os.sep
    for piece in outside_names(library):
        try:
            path = score_path(str(library), piece)
        except Exception:
            continue
        assert os.path.realpath(path).startswith(scores), piece


def test_download_never_answers_a_file_outside_the_scores_folder(library):
    for piece in outside_names(library):
        try:
            status, body = handle(str(library), "/download", {"piece": piece})
        except Exception:
            continue
        assert status != 200 and SECRET not in body, piece
