## 2026-12-23: an answer about captions copied with its quotes

- The message about a video says: answer "continue". A person who copied it with the quotes got no answer.
- `media_phone_words.read` and `steps.verdict_of` now take off one pair of quotes around the whole answer, with `unquoted`, as the commands and the card words already do. No word list changed.
- A quote on one side, quotes inside a text and two quoted parts stay as they are. A correction copied with its quotes is read without them, so no quote goes into the captions.
- Not changed: a post number in quotes, and the `back` word of a stop rule.
- `QUOTE_PAIRS` and `unquoted` moved to the new leaf module `runtime/quotes.py`; `natural_writes` imports both, so no caller changed. The step engine stays free of any subject: `natural_writes` would have brought other modules with it. The engine test's list of imports gained that one name.
