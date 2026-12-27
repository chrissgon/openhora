## 2026-12-26: A reply to a card is about that card (CARD-CANCEL; #1495)

**What was wrong.** With a question of another request open, a reply to a card could go to that question. "Cancel" on an approval card cancelled the write that was being asked about and left the card open; on a review card it dropped a plan that waited, or reached the planning agent as the answer to its question. A question about a reminder was dropped by a reply to any other card, with nothing said.

**Decided.**

- A reply to a message the bridge's ledger holds is about that card. The pending kinds say, as data in `runtime/turn_order.py` (`of_card`), which cards' replies they read; the questions about a reminder and about a write read none, and the stop of a search reads only the question of a plan. For the operations layer the line's moment holds no open question and no plan, but for the plan whose own question the card is. The other questions stay open.
- A no or a cancel, with the words code already knows, on an open decision that no word decides (a review; a card that did not offer the act) asks "Shall I go ahead?" about the cancel of that card's request: the same right, the same question and the same call as a cancel in words. No model reads it.
- A closed decision, and an older question, are said to be closed, with the sentences there were. A card with nothing to cancel (a file that was sent) has one new sentence, `CARD_NO_CANCEL`.
- A reply to a question card, and to a review that says "answer here", stays its answer, "no" and "yes" included (#1449, #1437); "cancel" on such a review asks about its request.
- A bare word (a line only of yes, no, ok, cancel and courtesy words) with more than one thing open acts only on the question that is the chat's last message, or the one it replies to. Else nothing is done, everything stays open and one sentence says that more than one thing waits and asks for a reply to the message meant (`TWO_WAIT`). It is the rule a decision card and a plan already had. A decision card the machine sent never takes the word while a question of the person's own waits: a yes on a card can approve an effect outside.
- With one question open and no card, nothing changes: a message that asks nothing and comes in between (a progress line, a receipt, a delivered reminder) does not take the word away from it. There is nothing else the word could answer, a reminder can be made or cancelled again, a write still shows its card, and the router's answer is read before anything runs.
- While a search runs, a stop word ("Stop", "Pare" and the others code knows) stops it, whatever else is open, typed or sent as a reply to a message that asks nothing: the search's own message tells the person to send it. A "no" and a "cancel" go to the open question.
- A last message that asked something closed elsewhere since (a card decided on the computer) leaves no question "alone": a bare word gets `TWO_WAIT`, also when only one question waits.
- With the notice of the conversation as the last message, a bare word answers the notice or nothing (`TWO_WAIT`): "sim?" and "sim, cancela" reach no older question.
- A negation with a cancel word ("don't cancel", and the same in the other languages the words are read in) is never a cancel. A cancel sent as a reply to a card of a project that does not list the sender is answered by nothing and made nowhere.
- With the conversation off, a no or a cancel sent as a reply to a card is still read by code, and the cancel it asks for is confirmed by "yes".

This replaces, in `2026-12-26-refusal-reply-a-reply-to-the-card-of-a-refused-pull-request-answers-it.md`, that another choice drops the write question and is offered to the router's question, and that hand-over and video cards are not covered. In `2026-12-26-draft-once-a-line-answers-the-question-it-was-written-for.md` the follow-up about an older question stays for writes only.

**Rejected:** to show the one open question again after any message in between (one more line from the person each time, for no wrong act it stops); a condition in each row (many places, and the next row forgets it); cancelling at once, as the typed command does (a cancel in words asks first, L65); a word on the file's card that discards the file (nobody asked for it).

**Limits.**

- A card that waits since long ago counts. With one question open, that card, and any message after the question, a bare "yes" gets `TWO_WAIT` until the person replies or taps. The order of the two is not kept.
- `TWO_WAIT` comes again for each further bare word; only a reply, a button or a typed command goes on.
- "approve" and "reject" are not bare words of this rule: a question about a reminder beside a card still answers them by asking again, then drops itself.
- "sim?" and "sim, cancela" after a plan that is the last message are no OK (L65): the line goes on as a new one and ends the plan. The older question is not touched.
- While a search runs, "no" and "cancel" go to the open question (or get `TWO_WAIT`); a stop word always stops it. A plan alone that is not the last message is the exception: there a "no" still stops the search, and the plan stays open.
- A line that says more than a bare word ("yes, cancel it") is read by the older question about a reminder or a write, which asks again; it acts on nothing outside.
- A negation and a cancel word in one line are read as no cancel also when the person meant "no, cancel": nothing is cancelled, and the line goes on as a sentence.
- One person has one "Shall I go ahead?" at a time (L65): the question of this cancel takes the place of a plan that waited, and says that the older question no longer waits.
- A sentence sent as a reply to a card is a new line; a question it makes takes the place of an open one of the same kind, as any new line does.
- "reject", which decides a card but is no plain no, sent to the question of the plan that waits is read with that plan, as any sentence: the question is open, so it is never told that it is closed.
- With nothing else open, a reply to a message that is no card is still read by the question about a write that is open, as before.
- A "yes" on a card that no yes decides (a review, a file, an acceptance) goes to the conversation, as it did with no question open.
- A line held for the notice of the conversation (1c) is read later as a line that is no reply.
- A second "yes" sent after the receipt of a plan reaches an older question about a reminder that is alone by then.
- A time or the name of an account is no bare word: it goes to the older question.
- A "no" sent as a reply or said to a review, a document, a file or the question of a run drops an older plan that waits.
- A thank-you can get `TWO_WAIT`.
