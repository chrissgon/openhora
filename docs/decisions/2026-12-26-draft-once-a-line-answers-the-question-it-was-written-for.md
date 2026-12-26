## 2026-12-26: a line answers the question of a write only when that question waited when the line came (DRAFT-ONCE; #1430)

**Decided.** The question of a write asked in words takes only a line that was written for it. It covers the line "Not covered: the drafts of writes" of `2026-12-23-line-once-2.md`: an answer delivered twice also answered the next question, so the title of an event became "2".

Code reads the times, never the person's words beyond an exact repetition and a word that stops. A draft holds when its question was made (before the send) and when its send ended well.

1. A line received at or before the question was made never answers it. The count of lines and lists (`line_received.tick`) says the same for a line handled before the first one's job ran.
2. A line received while the send was still ending (the person can read the message before the platform confirms it) answers it, unless it repeats, trimmed and exact, a line the draft already took: that one is a second delivery.
3. A line received after the send ended well answers it.
4. A question whose send failed was not shown: no line answers it, and the next line of that person gets the question again, unless it is a word that stops (rule 5). Asked again, it is made anew: a line that came before that does not answer it. A send that then ends well counts.
5. A word that stops (no, cancel) is about the whole request: it cancels the draft that goes on from the one open when it came, whatever the times. It cancels no other request.

A time later than now is ignored (the clock was set back). A line that does not answer changes nothing: the question that waits is asked again, or, when none waits, one sentence says the question is closed; it reaches no model as that answer. A line that came before the question was made, and repeats nothing, goes on as a new one: a complete write request replaces the question, as it does at any time, and any other line leaves it waiting. A line that surely came before the question is stored in the conversation as written; one that could be an answer, that the draft already took, or that came while the send had failed, stays a neutral word. The answers of one sender are read one at a time; no sender waits for another.

**Where the moments are kept.** On the draft itself, as the plan's question keeps its own (LINE-ONCE-2). The check of #1470 reads the stored conversation, where a write's question is never stored, and it leaves messaging apps unchanged. The plan's question already counts only a good send (`ask_plan` drops the plan otherwise), so nothing of it changes.

**Rejected:** passing the line's moment to `natural_write` as an argument, which changes the operation's delegate; the line's number held on the thread, as the numbered lists do, gives the same result.

**Limits.**
- A second delivery that the bridge receives after the next question went out cannot be told from a person who writes the same text again: it is taken as the answer, and the card still asks for approval.
- A new request received in the same poll as the answer, that the open question could read as its answer (a title takes any short text), gets the open question again and has to be sent again.
- The last answer delivered again when its card was already prepared finds no open question. When both came together, the person reads that the question is closed beside a card that waits; later, it is a plain line, as before.
- A reply gesture on an older question of a write answers the newest one: these questions keep no record of their message. A follow-up.
- A stop word handled after the next question was made, and received before it, finds no draft it can know it was written for: the question is asked again.
- A send that delivered the question and was reported as failed gets it asked again; if it repeats, "cancela" or the ten minutes end it.
- One person's lines wait for each other while a send of theirs is still ending, up to the send's time limit; nobody else waits.
- After a failed send, the next request, and any line already waiting behind it, is used up by the repeated question and has to be sent again.
- A different line that comes between the making of a question and its delivery answers it; an unclear answer followed at once by the right one gets the question again.
- The times are the computer's clock. Two processes serving one chat do not share the drafts. The questions about reminders and the choice of a file are not covered.
