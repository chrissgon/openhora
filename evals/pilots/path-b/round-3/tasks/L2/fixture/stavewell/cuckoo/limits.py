"""Every number of the feature, in one place.

The specification of October had other numbers in several places. What stands here is
what the program does. Decision 0018 sets KEEP_RECORDINGS_DAYS.
"""

from ..plans import CHAMBER, FULL, SMALL

#: How many songs can have tracks at the same time. Small only has this with the add-on.
SONGS = {SMALL: 25, CHAMBER: 60, FULL: 200}

#: Tracks for one song: one for each voice part, and "everybody together" counts as a part.
PARTS_PER_SONG = 8

#: One track. Longer pieces are uploaded movement by movement.
MAX_MINUTES = 12
MAX_MEGABYTES = 30

#: The kinds of file that we take, by their first bytes and not by their name. The players in older
#: telephones cannot be trusted with anything else, and we do not convert.
KINDS = ("mp3", "wav")

#: Playing speed in per cent. The pitch stays where it is.
SLOWEST = 60
FASTEST = 110
SPEED_STEP = 5

#: A recording that a singer sends in.
RECORDING_MAX_MINUTES = 6
KEEP_RECORDINGS_DAYS = 45

#: The shortest passage that can be repeated, in seconds.
SHORTEST_LOOP = 2
