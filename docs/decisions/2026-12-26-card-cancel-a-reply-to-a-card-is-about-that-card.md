## 2026-12-26: A reply to a card is about that card (CARD-CANCEL; #1495)

**What was wrong.** With a question of another request open, a reply to a card could go to that question. "Cancel" on an approval card cancelled the write that was being asked about and left the card open; on a review card it dropped a plan that waited, or reached the planning agent as the answer to its question. A question about a reminder was dropped by a reply to any other card, with nothing said.

**Decided.**

- A reply to a message the bridge's ledger holds is about that card. The pending kinds say, as data in `runtime/turn_order.py` (`of_card`), which cards' replies they read; the questions about a reminder and about a write read none, and the stop of a search reads only the question of a plan. For the operations layer the line's moment holds no open question and no plan, but for the plan whose own question the card is. The other questions stay open.
- A no or a cancel, with the words code already knows, on an open decision that no word decides (a review; a card that did not offer the act) asks "Shall I go ahead?" about the cancel of that card's request: the same right, the same question and the same call as a cancel in words. No model reads it.
- A closed decision, and an older question, are said to be closed, with the sentences there were. A card with nothing to cancel (a file that was sent) has one new sentence, `CARD_NO_CANCEL`.
- A reply to a question card, and to a review that says "answer here", stays its answer, "no" and "yes" included (#1449, #1437); "cancel" on such a review asks about its request.
- A bare yes or no with no reply answers the question that was asked last, among the questions the person's own lines raised: a question about a reminder or a write, a plan's "Shall I go ahead?" and the router's question. An older one stays open and is answered by its button or by a reply to it. When the newest cannot take the word, nothing is done. The order is one count in memory, lost on a restart with the questions it orders. Without this, the older question that now stays open took the "yes" meant for the cancel just asked.
- A decision card the machine sends after a question about a reminder or a write never takes that word: the person may be answering the question they were asked, and a yes on a card can approve an effect outside. Nothing is done, both stay open, and the person is told that the line was not understood (`IX_ASK_AGAIN`); this holds for a card changed by a reply too. `PLAN_TWO_OPEN` is not used: it names the plan's question.
- A negation with a cancel word ("don't cancel", and the same in the other languages the words are read in) is never a cancel. A cancel sent as a reply to a card of a project that does not list the sender is answered by nothing and made nowhere.
- With the conversation off, a no or a cancel sent as a reply to a card is still read by code, and the cancel it asks for is confirmed by "yes".

This replaces, in `2026-12-26-refusal-reply-a-reply-to-the-card-of-a-refused-pull-request-answers-it.md`, that another choice drops the write question and is offered to the router's question, and that hand-over and video cards are not covered. In `2026-12-26-draft-once-a-line-answers-the-question-it-was-written-for.md` the follow-up about an older question stays for writes only.

**Rejected:** a condition in each row (many places, and the next row forgets it); cancelling at once, as the typed command does (a cancel in words asks first, L65); a word on the file's card that discards the file (nobody asked for it).

**Limits.**

- While a question about a reminder or a write is open and a card went out after it, no sentence says that two things wait: `IX_ASK_AGAIN` does not tell the person to reply, and another bare yes gets it again. A reply to either message, or its button, acts. This also holds for a card that takes no word (a review, a document), where the word could not have decided it.
- A negation and a cancel word in one line are read as no cancel also when the person meant "no, cancel": nothing is cancelled, and the line goes on as a sentence.
- One person has one "Shall I go ahead?" at a time (L65): the question of this cancel takes the place of a plan that waited, and says that the older question no longer waits.
- A sentence sent as a reply to a card is a new line; a question it makes takes the place of an open one of the same kind, as any new line does.
- "reject", which decides a card but is no plain no, sent to the question of the plan that waits is read with that plan, as any sentence: the question is open, so it is never told that it is closed.
- A question about a write keeps no record of its message: a reply to an older one is read as a line that is no reply.
- A "yes" on a card that no yes decides (a review, a file, an acceptance) goes to the conversation, as it did with no question open.
- A line held for the notice of the conversation (1c) is read later as a line that is no reply.
