## 2026-12-26: a code run's new version of a text its request did not write waits for the yes (runtime-1486; #1486)

**Decision.** A code run never writes over a text its request did not write. The new version is kept in the run folder and enters the project when the card is released or its pull request approved (`runtime/held_documents.py`). No new stop: a finished code run already opens a card, and the next steps wait for it. A release made by a mode places it too, since the person chose the mode; the old text is kept in `held/before/` and the result names each file.

**Why.** An uncommitted document of the person, ignored by git or not, was replaced before any yes, and no copy was kept. Updating such documents is often the work asked for (10 of 15 large requests of a recorded round), so the new version must be able to enter.

**Rejected.** Holding with no way in (good work lost); putting the files in the change set (sends a private draft in the pull request, and git may ignore them); holding every loose document (the request's own drafts could not be read before the yes); writing at once and keeping a backup (still before the yes).

**Left open.** Document steps still write over the person's text; the same module could serve them.
