## 2026-12-28: a new event keeps the words the person gave (runtime, part of issue 1378; limit L61)

For `event-create` decided by the interpreter:

1. The title and the calendar are the model's checked spans, never a closed form's reading of the line. The account stays with `event_lookup.seed_service`.
2. With no time from the model, the line's own reading still says the day (and a time it reads); the rest is asked.
3. When the check asks about the time, code reads the model's time words, never the line: a start and an end with no doubt, the start equal to the model's and nothing about a day or a clock left outside those words, open the card; a day alone or two possible hours ask the hour and keep the day and the title; anything else asks when and keeps the title.

The model's calendar is used only when it is a configured name; else, with one calendar the card is that one's, and with more it is asked (the model may say only the word for a calendar, and no word list tells the two apart). A day alone or two hours are kept only when their day is the model's.

Known limits, each the same on main today for a single hour:

- Words about the time that code does not read, a time zone or a condition ("London time", "if the dentist can"), are dropped from a range; the card shows the zone.
- With no time from the model, an hour that stands inside the model's title is read as the event's hour.

A new event the check believed is read the same way when its time words hold a range, or code's hour is not the model's on the model's own day: with one mark ("9-10am") the check took the END of the range as the start, a fault main had already. With both marks the card holds both hours, else "when is the event" with the title. Counted on the open recorded answers: 204 new events opened by a time, none with another hour of the same day and none with a range, so no card that was right is now asked there. A repetition keeps its own path unless the hour code took is not the range's start.

No new sentence for people; the prompt, the catalog, the protocol and the enabling entry are unchanged.

Rejected: a new prompt (the model already says these words; code ignored them). Opening a card from a start alone that the check doubted: the person would approve a guessed time.

Cost: a line that was refused now gets a question, so in a project with two calendar accounts and no default the first question is which account, also for a line with no title.
