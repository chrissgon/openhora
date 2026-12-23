## 2026-12-22: an expired calendar authorization is not a missing event (CALENDAR-AUTH-NOT-FOUND, #1073)

**The decision.** When a calendar line by name finds nothing and a calendar that was in the search could not be read because its authorization expired or is missing (the provider's exit 3), the reply is that reason, naming only the calendars that failed this way, and never "no such event". "Try again in a moment" is not said for an expired account either, but it is still said when the read-back of an event created here also failed on an account that is not expired. This closes the calendar-authorization part of OPEN-3 of `docs/decisions/2026-10-30-sources-identity-same-project-after-a-restart.md`.

**The sentence.** `NW_ITEMS_REFUSED_AUTH`, which the lists already say for the same fact. No new phrase key.

**A found event adds no line.** An event found in a calendar that answered, or in a snapshot still accepted (under 26 hours), gets its card or list as before, with nothing said about the expired calendar (decided by the supervisor, 2026-12-22). Any other read failure keeps its reply, word for word. No read is added: each source is still read at most once for a line.

**Known limits, each for a backlog item of its own.**
- A title that holds another account's brand word ("Cancel my outlook meeting", held only by an expired Google calendar, with an Outlook calendar readable) is searched in the named account only, so "not found" is still said. It was so before this change.
- A locked secret store also exits 3; its word is dropped, so the reply stays "not found".
- A snapshot over 26 hours whose sources folder is refused is still answered "not found" (the other part of OPEN-3).
- A recurring event found in an accepted snapshot, with the account expired, still answers `EV_CHECK_FAILED`, "try again in a moment" (`event_series.reply`).
- A found event whose card cannot be prepared because the account expired answers `FAIL_NOT_AUTHORIZED`, which sends the person to the page, while this sentence says the computer (OPEN-2).

**Not run.** No real calendar or account; the tests are offline, with stand-in providers.
