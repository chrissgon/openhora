"""Tracks: one sound file for one voice part of one song."""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Tuple

from ..errors import BadFile, NotFound, PlanLimit
from ..plans import MAX_SINGERS, NAMES, ORDER
from . import limits

EVERYBODY = "Everybody"


@dataclass(frozen=True)
class Track:
    piece_id: str
    part: str
    kind: str
    seconds: int
    size: int
    uploaded_by: str
    uploaded_at: datetime


def kind_of(first_bytes):
    """Look at the file itself: names lie. Returns 'mp3', 'wav' or None."""
    if first_bytes[:4] == b"RIFF" and first_bytes[8:12] == b"WAVE":
        return "wav"
    if first_bytes[:3] == b"ID3":
        return "mp3"
    if len(first_bytes) >= 2 and first_bytes[0] == 0xFF and first_bytes[1] & 0xE6 == 0xE2:
        return "mp3"
    return None


def check_file(first_bytes, seconds, size):
    """Say what is wrong with a file, in a sentence that helps, or return its kind."""
    kind = kind_of(first_bytes)
    if kind not in limits.KINDS:
        raise BadFile("This file is neither MP3 nor WAV. Most recorders can export one of the two.")
    if size > limits.MAX_MEGABYTES * 1024 * 1024:
        raise BadFile(
            f"This file is larger than {limits.MAX_MEGABYTES} MB. An MP3 of the same track is much smaller."
        )
    if seconds > limits.MAX_MINUTES * 60:
        raise BadFile(
            f"A track can last up to {limits.MAX_MINUTES} minutes. Upload longer pieces movement by movement."
        )
    return kind


class Tracks:
    """All tracks of one choir."""

    def __init__(self, plan):
        self.plan = plan
        self._tracks: Dict[Tuple[str, str], Track] = {}

    def songs(self):
        return sorted({piece_id for piece_id, _ in self._tracks})

    def parts(self, piece_id):
        return sorted(part for piece, part in self._tracks if piece == piece_id)

    def get(self, piece_id, part):
        try:
            return self._tracks[(piece_id, part)]
        except KeyError:
            raise NotFound("There is no track for this part yet.") from None

    def for_singer(self, piece_id, part):
        """The singer's own part, else the track for everybody."""
        for wanted in (part, EVERYBODY):
            if (piece_id, wanted) in self._tracks:
                return self._tracks[(piece_id, wanted)]
        raise NotFound("There is no track for this part yet.")

    def add(self, track):
        """Add a track, or replace the one for the same song and part."""
        self._check_room(track)
        self._tracks[(track.piece_id, track.part)] = track
        return track

    def _check_room(self, track):
        if not self.plan.has_practice_tracks:
            raise PlanLimit("Your plan does not have practice tracks yet. You can add them under 'Plan'.", fits=None)
        if (track.piece_id, track.part) in self._tracks:
            return
        songs = self.songs()
        if track.piece_id not in songs and len(songs) >= limits.SONGS[self.plan.key]:
            raise PlanLimit(
                f"On {self.plan.name}, {limits.SONGS[self.plan.key]} songs can have tracks at the same time. "
                "Take the tracks off a song that you no longer sing, or change the plan.",
                fits=self._next_plan(),
            )
        if len(self.parts(track.piece_id)) >= limits.PARTS_PER_SONG:
            raise PlanLimit(f"A song can have up to {limits.PARTS_PER_SONG} tracks.", fits=None)

    def _next_plan(self):
        index = ORDER.index(self.plan.key) + 1
        return ORDER[index] if index < len(ORDER) else None

    def remove_song(self, piece_id):
        for key in [key for key in self._tracks if key[0] == piece_id]:
            del self._tracks[key]


def table_of_limits():
    """The line for each plan, as the page 'Plan' in the application shows it."""
    return [(NAMES[key], MAX_SINGERS[key], limits.SONGS[key]) for key in ORDER]
