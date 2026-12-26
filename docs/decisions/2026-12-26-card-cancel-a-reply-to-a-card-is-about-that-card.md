## 2026-12-26: A reply to a card is about that card (CARD-CANCEL; #1495)

**What was wrong.** With a question of another request open, a reply to a card could go to that question. "Cancel" on an approval card cancelled the write that was being asked about and left the card open; on a review card it dropped a plan that waited, or reached the planning agent as the answer to its question. A question about a reminder was dropped by a reply to any other card, with nothing said.

**Decided.**

- A reply to a message the bridge's ledger holds is about that card. The pending kinds say, as data in `runtime/turn_order.py` (`of_card`), which cards' replies they read; the questions about a reminder and about a write read none, and the stop of a search reads only the question of a plan. For the operations layer the line's moment holds no open question and no plan, but for the plan whose own question the card is. The other questions stay open.
- A no or a cancel, with the words code already knows, on an open decision that no word decides (a review; a card that did not offer the act) asks "Shall I go ahead?" about the cancel of that card's request: the same right, the same question and the same call as a cancel in words. No model reads it.
- A closed decision, and an older question, are said to be closed, with the sentences there were. A card with nothing to cancel (a file that was sent) has one new sentence, `CARD_NO_CANCEL`.
- A reply to a question card, and to a review that says "answer here", stays its answer, "no" and "yes" included (#1449, #1437); "cancel" on such a review asks about its request.

This replaces, in `2026-12-26-refusal-reply-a-reply-to-the-card-of-a-refused-pull-request-answers-it.md`, that another choice drops the write question and is offered to the router's question, and that hand-over and video cards are not covered. In `2026-12-26-draft-once-a-line-answers-the-question-it-was-written-for.md` the follow-up about an older question stays for writes only.

**Rejected:** a condition in each row (many places, and the next row forgets it); cancelling at once, as the typed command does (a cancel in words asks first, L65); a word on the file's card that discards the file (nobody asked for it).

**Limits.**

- One person has one "Shall I go ahead?" at a time (L65): the question of this cancel takes the place of a plan that waited, and says that the older question no longer waits.
- A sentence sent as a reply to a card is a new line; a question it makes takes the place of an open one of the same kind, as any new line does.
- "reject", which decides a card but is no plain no, sent to the question of the plan that waits is read with that plan, as any sentence: the question is open, so it is never told that it is closed.
- A question about a write keeps no record of its message: a reply to an older one is read as a line that is no reply.
- A "yes" on a card that no yes decides (a review, a file, an acceptance) goes to the conversation, as it did with no question open.
- A line held for the notice of the conversation (1c) is read later as a line that is no reply.
