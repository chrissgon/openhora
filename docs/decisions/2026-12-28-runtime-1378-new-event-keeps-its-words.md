## 2026-12-28: a new event keeps the words the person gave (runtime, part of issue 1378; limit L61)

For `event-create` decided by the interpreter:

1. The title and the calendar are the model's checked spans, never a closed form's reading of the line. The account stays with `event_lookup.seed_service`.
2. With no time from the model, the line's own reading still says the day (and a time it reads); the rest is asked.
3. When the check asks about the time, code reads the model's time words, never the line: a start and an end with no doubt, the start equal to the model's and nothing about a day or a clock left outside those words, open the card; a day alone or two possible hours ask the hour and keep the day and the title; anything else asks when and keeps the title.

No new sentence for people; the prompt, the catalog, the protocol and the enabling entry are unchanged.

Rejected: a new prompt (the model already says these words; code ignored them). Opening a card from a start alone that the check doubted: the person would approve a guessed time.

Cost: a line that was refused now gets a question, so in a project with two calendar accounts and no default the first question is which account, also for a line with no title.
