## 2026-12-26: A reply to the card of a refused pull request answers it (REFUSAL-REPLY; #1437)

**What was wrong.** The card of a refused pull request says "Answer here", and on a messaging app a plain reply to it went to the conversation as a new request: only `/answer` with the number answered. While a question about a write was open, a reply to a card was also taken as the answer to that question.

**Decided.**

- A reply to that card answers its review, as a reply to the card of a review with notes does (#1449), unless it says another of the card's choices (its first line counts only when a mail signature or a quote, and nothing else, follows it; the whole text is what is stored). Which reviews say "answer here" is read from the stored keys (`refusal_note.asks`), never from the words of the card; a review stored with no phrase is as before.
- Another choice, for every such review: a decision said with its number, the card's own release and cancel words, and a cancel the language tables already know ("cancel request 1", or a line that is one of their `cancel` words and nothing else, "never mind" and "stop" among them). A cancel word counts only when a mail signature or a quote, or nothing, follows it; near forms such as "cancel it" or "please cancel request 1" stay answers, because no word was added. "release anyway", "libera" and "reject" stay answers where no table knows them: no word was added.
- A reply to a question card, or to a review that asks for an answer, is never offered to an open question about a write. An answer leaves that question waiting; another choice drops it and goes to the conversation, where it is still offered to an open question of the router about another request (an issue of its own). A hand-over card and a video's cards are not covered. A store that cannot be read leaves the reply to the write question, as before.
- With `notices: count` the card's short text does not say "answer here", and a reply answers it all the same (#1449).
- A typed `/progress` on a messaging app leaves out the type and the place of an error nobody expected and says where the page is.

This replaces what `2026-12-24-refusal-note-3-the-reason-whole-on-a-messaging-app.md` left in #1437 about the reply and about `/progress`. What it says of `pending` and `task` asked in words stays in #1437. No sentence was added or changed.
