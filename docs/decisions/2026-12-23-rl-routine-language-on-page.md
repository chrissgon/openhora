## 2026-12-23: the page shows a routine's language when it approves it (RL; issue #899)

Corrects one sentence of `2026-12-23-l2-routine-language.md`, "today's page sends nothing and draws no language line, so it refuses a routine with a language until it does": the page now draws the line and approves such a routine. No rule on the server changed; its refusal has a new sentence.

- The preview draws `Language` with the tag as the service gives it, after the model, only when the content has a non-empty string there.
- The approval sends as `language_shown` the value of the drawn answer, kept beside its hash, never read again at the press.
- A `language` that is not a non-empty string draws no line and sends nothing, so the service refuses the approval.
