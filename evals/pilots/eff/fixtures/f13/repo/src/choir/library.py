"""The choir's library of sheet music: PDF files in the `scores` folder of the library folder."""

import os


def pieces(library_dir):
    """The names of the pieces in the library, sorted: `ave-verum` for `scores/ave-verum.pdf`."""
    folder = os.path.join(library_dir, "scores")
    return sorted(name[:-4] for name in os.listdir(folder) if name.endswith(".pdf"))


def title_of(piece):
    """The title shown for a piece's name: `Ave Verum` for `ave-verum`."""
    return " ".join(word.capitalize() for word in piece.split("-"))
