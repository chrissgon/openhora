## 2026-12-23: a calendar that could not be read is not a missing event (SOURCES-REFUSED-NOT-FOUND, #1275; EVENT-TITLE-BRAND-WORD, #1277)

**The decision.** When a calendar line by name finds nothing, "no such event" is not said if a calendar that may hold the event could not be read for one of three reasons: an expired or missing authorization (#1073, as before), a refused sources folder, or a secret store that is locked or did not answer. The reply is the reason, with the names of the calendars it stopped; two reasons are two sentences. This corrects three known limits of `docs/decisions/2026-12-22-calendar-auth-not-found.md` and closes the rest of OPEN-3 of `docs/decisions/2026-10-30-sources-identity-same-project-after-a-restart.md`.

**The locked store.** `sources_mail._closed_kind` answers the closed word `store` where it dropped the word. The lists do not change: `ops_items.reason_of` knows no such reason. The lookup has a sentence of its own, `EV_STORE_LOCKED`, because unlocking and trying again may work. It asks to try again and, if it goes on, to check the access, because the same word covers a store that could not be asked. An expired authorization on such a machine was answered "not found" before; now it is not.

**The account word.** An account word still keeps the search, and the reason, to that account: "cancel the dentist on outlook" with only the Google calendar expired is still "not found". The other calendars count only when the word may be part of the event's name, by one of two signs: the model's `target` holds it with nothing in the target that introduces it ("outlook meeting"), or the last snapshot of an unread calendar, whatever its age, holds a title near the words of the line that has the account's word and another word of the line (its day is not compared: the event may have moved). The old snapshot chooses the sentence and nothing else: no event of it is opened, listed or named.

**Rejected.** A longer list of words, or a split of the present one into words that introduce an account and words that join a name: the maintainer decided on 2026-12-22 (#1071) that such lists leave the code. The reason said for every line that names an account: it changes "cancel the dentist on outlook".

**Known limits.**
- An event made after the last snapshot, whose name joins the account word with a word such as "of", or that the model did not read as a `target`, is still "not found" when only another account's calendar was unread: neither sign is there.
- Any other failed read (the network, the provider's own error) is still answered "not found".
- A read-back of an event created here that fails while the store is locked keeps `EV_CHECK_FAILED`, which already says to try again.

**Not run.** No real calendar, account or secret store; the tests are offline, with stand-in providers. 0 model calls, 0 lab runs.
