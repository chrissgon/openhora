## 2026-12-26: A reply to the card of a refused pull request answers it (REFUSAL-REPLY; #1437)

**What was wrong.** The card of a refused pull request says "Answer here", and on a messaging app a plain reply to it went to the conversation as a new request: only `/answer` with the number answered. While a question about a write was open, a reply to a card was also taken as the answer to that question.

**Decided.**

- A reply to that card answers its review, as a reply to the card of a review with notes does (#1449), unless it says another of the card's choices. Which reviews say "answer here" is read from the stored keys (`refusal_note.asks`), never from the words of the card; a review stored with no phrase is as before.
- A reply that answers a card is never the answer to an open question about a write. The question keeps waiting.
- A typed `/progress` on a messaging app leaves out the type and the place of an error nobody expected and says where the page is.

This replaces what `2026-12-24-refusal-note-3-the-reason-whole-on-a-messaging-app.md` left in #1437 about the reply and about `/progress`. What it says of `pending` and `task` asked in words stays in #1437. No sentence was added or changed.
