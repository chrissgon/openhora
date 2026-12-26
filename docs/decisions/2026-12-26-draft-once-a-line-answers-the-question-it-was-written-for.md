## 2026-12-26: a line answers the question of a write only when that question waited when the line came (DRAFT-ONCE; #1430)

**Decided.** A line answers the open question of a write asked in words only when that question had gone out before the line came and is still the live one. It covers the line "Not covered: the drafts of writes" of `2026-12-23-line-once-2.md`: an answer delivered twice also answered the next question, so the title of an event became "2".

Code reads two facts, neither from the person's words: the count of lines and lists (`line_received.tick`), which covers a line handled before the first one's job ran, and the clock (when the bridge received the line, against when the question went out), which covers two deliveries of one poll handled in turn. Otherwise the line changes nothing: the question that waits is asked again, or, when none waits, one sentence says the question is closed. An answer to a question that is gone is never read as a new request and reaches no model. The answers of one sender are read one at a time; no sender waits for another.

**Where the moment it went out is kept.** On the draft itself, as the plan's question keeps it (LINE-ONCE-2). The check of #1470 reads the stored conversation, where a write's question is never stored, and it leaves messaging apps unchanged.

**Rejected:** passing the line's moment to `natural_write` as an argument, which changes the operation's delegate; the line's number held on the thread, as the numbered lists do, gives the same result.

**Limits.** A second delivery that the bridge receives after the next question went out cannot be told from a person who writes the same text again: it is taken as the answer, and the card still asks for approval. The last answer delivered again when its card was already prepared finds no open question and is a plain line, as before. The questions about reminders and the choice of a file are not covered. The clock half trusts the computer's clock.
