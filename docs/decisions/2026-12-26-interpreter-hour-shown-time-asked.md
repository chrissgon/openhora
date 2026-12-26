## 2026-12-26: an hour the line does not show is asked, and a weekly event starts on its weekday (interpreter-hour-shown; #968)

**Decision.** Two repairs of the time in `runtime/interpreter.py`. No prompt, no model call, no sentence changes.

1. When code has no reading of the time span at all, the model's hour is believed only if the span shows it by its shape: a clock with minutes that is that hour and minute, or a whole number that is that hour (1 to 12 on both halves of the day), once the model's own day is taken out. A time from now is shown too, when a number of the span is that many hours (under 24) or minutes (up to 120) after now, within a minute. Else the time is asked. The checks of the moment (passed, more than 366 days, clock change) come first, so their reasons are as before.
2. A weekly event whose line names one weekday, while code read the hour alone, starts on that weekday at that hour, after now.

**Why.** In a language with no time table, a line with a day and no hour got an hour the model made up (00:00 or 09:00). "Every Thursday at 8" written with a plural the engine does not read got the next 8:00, and the event was then refused as a repetition that cannot be made.

**Rejected.** A list of words for hours (no word lists). Believing the model's hour and showing it on the card (the person may approve an hour nobody said).

**Proof.** The recorded answers of the development set of 400 lines, replayed with no call: 323 right, 59 asked, 12 wrong cards, 3 missed, 2 wrong reads, 1 wrong reminder (before: 317 right, 18 wrong cards, 59 asked). No recorded `REPLAY` literal of the tests moved.

**Limits, all in the direction of asking.**
- An hour in words with no table ("noon" in such a language, "halb 4") is asked.
- A time from now in such a language is asked when it has no number in digits ("in an hour"), or is in another unit (days, weeks), or is over 120 minutes written in minutes.
- An hour equal to the model's day number, on a span that names no day ("9 Uhr" for the 9th), is asked.
- A number that is no hour ("2 persons" inside the span) can still pass as one, or as a count of hours or minutes from now.
- A line that holds a word of the Portuguese or English tables is asked before this rule, as it was.
- "every Thursday" said on a Thursday is asked, as it was.
