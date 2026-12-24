## 2026-12-24: The reason of a refusal reaches a person whole on a messaging app (REFUSAL-NOTE-3; #1391)

**What was wrong.** The short answer about the state cut every note at 80 characters, so a person on a messaging app read what happened to a refused post and not what to do. The card of a refused pull request, and `task` and `pending` asked from a phone, gave the reason in English whatever the language. `status` and `progress` did not use the language of the reader's profile.

**Decided.**

- The short answer says a note whole when it is a sentence of a refusal, for the three newest failed tasks (the highest ids). Three of the longest sentence fit in the shortest message of the providers (1600 characters), as the test holds. Any other note is cut as before.
- On a messaging app the note of an error nobody expected leaves out the type and the place, which help only on the page and in the terminal, and says where the page is.
- The note of a write to the person's own accounts stays reduced in that answer for everybody, a reader of mail too: the conversation keeps the answer, and the MCP mode reads it.
- The card of a refused pull request says the reason in the language when it is drawn. Its hash is made of the stored text, so no card changes its hash.
- `task`, `pending`, `status` and `progress` use the language of the profile of who reads. The MCP mode still gets the stored text from `task` and `pending`.
- `progress` now says the sentence alone, as `status` already did, to the MCP mode too: the step, the code and the field of the refusal are in `task`.
- The short answer about the state is told on a messaging app only to a sender who may read `status`. One path, an answer of the router with nothing to propose, did not ask, so a sender who only talks read the titles and the start of the notes.

**What stays, in #1437.** `pending` or `task` with a number, asked in words on a messaging app, is written as a list of fields, each cut at 120 characters: the person reads the start of the reason of a refused pull request there, and no reason for a task. The card and the short answer about the state say it whole. The reason of a refused pull request ends with "Answer here", and on a messaging app a plain reply to that card is read as a new line: only the typed `/answer` with the number answers it. A typed `/progress` still shows the type and the place of an error nobody expected.

**What stays besides.** The frame of the text of `progress` ("Stuck:", "Requests:") is English, as before. A note of another step keeps its words and its cut.
