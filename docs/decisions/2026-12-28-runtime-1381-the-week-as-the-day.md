## 2026-12-28: "this week" given as the day of an event is read as in the line (runtime, part of issue 1381)

The model may put "this week" (the closed words of `runtime/recurrence.py`) in `day` or inside `target`. The reply was that the day could not be read, while leaving the words out worked. Now a week is read there too: a weekly series opens the card of the week's one, a daily series lists its days, and for an event that is no series the search is narrowed to the seven days from today. Several events that fit are listed; none in the week is the sentence that nothing with that name was found on that day (`EV_NAME_NONE_DAY`; no new sentence, and no sentence says "week").

Week words that are part of the event's own name are not read as a week. A change of the TIME of an event said with "this week" is still asked again, as before: the time reader doubts the whole line, so the change that works here is a change of name.

A day span that names a week while the rest of the line names another day is still asked. When the model names no week at all for an event that is no series, the window stays 30 days, as before, and the card shows the date.
