"""Recordings that singers send in, and the comments on them. Decision 0018."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Dict, Optional

from ..errors import BadFile, NotAllowed, NotFound
from . import limits


@dataclass(frozen=True)
class Recording:
    id: str
    member_id: str
    piece_id: str
    seconds: int
    sent_at: datetime
    comment: str = ""
    commented_by: Optional[str] = None
    #: The sound is gone, the comment stays.
    deleted: bool = False

    @property
    def deleted_after(self):
        return self.sent_at + timedelta(days=limits.KEEP_RECORDINGS_DAYS)


def may_record(member, today):
    """Nothing is asked of adults. For a child the leader must have noted a guardian's agreement."""
    return not member.is_child(today) or member.recording_consent_on is not None


class Recordings:
    def __init__(self, roles):
        self.roles = roles
        self._recordings: Dict[str, Recording] = {}

    def send(self, recording, member, today):
        if member.id != recording.member_id:
            raise NotAllowed("You can only send your own recording.")
        if not may_record(member, today):
            raise NotAllowed(
                "Sending recordings is off for members under 16. Your choir leader can switch it on "
                "after a guardian has agreed."
            )
        if recording.seconds > limits.RECORDING_MAX_MINUTES * 60:
            raise BadFile(f"A recording can last up to {limits.RECORDING_MAX_MINUTES} minutes.")
        self._recordings[recording.id] = recording
        return recording

    def _get(self, recording_id):
        try:
            return self._recordings[recording_id]
        except KeyError:
            raise NotFound("This recording does not exist any more.") from None

    def may_hear(self, recording_id, listener_id):
        """The singer, the choir leader and the deputies. Nobody else, whatever their part."""
        recording = self._get(recording_id)
        return listener_id == recording.member_id or self.roles.may(listener_id, "hear-recording")

    def hear(self, recording_id, listener_id):
        recording = self._get(recording_id)
        if not self.may_hear(recording_id, listener_id):
            raise NotAllowed("Only the singer, the choir leader and the deputies can hear a recording.")
        if recording.deleted:
            raise NotFound("The sound was deleted. The comment is still here.")
        return recording

    def comment(self, recording_id, by, text):
        self.roles.require(by, "comment")
        self._recordings[recording_id] = replace(self._get(recording_id), comment=text.strip(), commented_by=by)
        return self._recordings[recording_id]

    def delete(self, recording_id, by):
        """Only the singer can delete a recording before its time."""
        recording = self._get(recording_id)
        if by != recording.member_id:
            raise NotAllowed("Only the singer can delete a recording.")
        self._recordings[recording_id] = replace(recording, deleted=True)

    def clean_up(self, now):
        """The nightly round: delete the sound of everything that is older than the limit."""
        gone = []
        for key, recording in self._recordings.items():
            if not recording.deleted and now >= recording.deleted_after:
                self._recordings[key] = replace(recording, deleted=True)
                gone.append(key)
        return sorted(gone)
