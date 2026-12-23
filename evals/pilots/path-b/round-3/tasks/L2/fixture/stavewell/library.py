"""The music library: pieces, copies, and who has which copy at home."""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from .errors import Conflict, NotFound


@dataclass
class Piece:
    id: str
    title: str
    composer: str = ""
    voicing: str = "SATB"
    copies: int = 0
    minutes: Optional[float] = None
    tags: List[str] = field(default_factory=list)
    #: Copy number -> member id
    lent: Dict[int, str] = field(default_factory=dict)

    @property
    def in_cupboard(self):
        return self.copies - len(self.lent)


class Library:
    def __init__(self, pieces=()):
        self._pieces = {piece.id: piece for piece in pieces}

    def __iter__(self):
        return iter(sorted(self._pieces.values(), key=lambda p: p.title.lower()))

    def get(self, piece_id):
        try:
            return self._pieces[piece_id]
        except KeyError:
            raise NotFound("This piece is not in your library.") from None

    def add(self, piece):
        if piece.id in self._pieces:
            raise Conflict("There is already a piece with this number.")
        self._pieces[piece.id] = piece
        return piece

    def search(self, text):
        """Every word has to appear in the title, the composer or a tag. Case does not matter."""
        words = text.lower().split()
        found = []
        for piece in self:
            haystack = " ".join([piece.title, piece.composer, *piece.tags]).lower()
            if all(word in haystack for word in words):
                found.append(piece)
        return found

    def lend(self, piece_id, copy_number, member_id):
        piece = self.get(piece_id)
        if not 1 <= copy_number <= piece.copies:
            raise NotFound(f"{piece.title} has copies 1 to {piece.copies}.")
        if copy_number in piece.lent:
            raise Conflict(f"Copy {copy_number} is already with somebody.")
        piece.lent[copy_number] = member_id

    def take_back(self, piece_id, copy_number):
        self.get(piece_id).lent.pop(copy_number, None)

    def with_member(self, member_id):
        """Everything that a member still has at home. The question of the last week of every season."""
        out = []
        for piece in self:
            for number, holder in sorted(piece.lent.items()):
                if holder == member_id:
                    out.append((piece.title, number))
        return out


def programme_minutes(pieces, applause_seconds=20):
    """How long a concert lasts, with a little applause after each piece. Pieces without a length are named."""
    known = [p for p in pieces if p.minutes is not None]
    unknown = [p.title for p in pieces if p.minutes is None]
    total = sum(p.minutes for p in known) + len(pieces) * applause_seconds / 60
    return round(total), unknown


def due_back(concert: date, days=14):
    """The day by which copies should be in the cupboard again."""
    return date.fromordinal(concert.toordinal() + days)
