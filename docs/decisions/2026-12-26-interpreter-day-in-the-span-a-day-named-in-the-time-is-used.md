## 2026-12-26: a day named inside the time span is taken from the model, and no longer asked again (interpreter-day-in-the-span, #968, no model call)

**What was wrong.** In a language with no time table (Spanish, French, German, Italian), a line that names its own day ("tomorrow at 10") was asked again when some other word of it was also in the Portuguese or English tables.

**Decided**, by the maintainer's supervisor on 2026-12-26. When the time span itself holds a day word of `runtime/interpreter_day_words.json`, and the rest of the line holds none, the date the model read is used and shown on the card. The card still waits for the person's yes. This narrows TIME-GUARD (2026-10-21, #505): the line names the day, so code is not choosing its own clock's day, and the card shows the date. A span that is an hour alone ("at 15:00") is asked as before.

**Proof by replay** of step 0a's recorded answers (`dev-cards-v1`, 400 lines, one model, one run, not blind):

| | right | asked | wrong cards | missed | wrong reads | wrong reminder |
|---|---|---|---|---|---|---|
| before | 323 | 59 | 12 | 3 | 2 | 1 |
| after | 346 | 36 | 12 | 3 | 2 | 1 |

**Cost.**

- 3 lines of older recorded sets get worse, from asked to a wrong card: 1 in the replay gate, 1 in each of the two earlier blind sets.
- A wrong day that agrees with the weekday the model itself gave is now on the card: no table can check the day word. The person's yes is what stands between it and the calendar. `test_interpreter_time_guard.py` writes this limit down.

**It merges only together with the new prompt (pull request 1501)**, which is to close the case of a line that has no act.

**Rejected.** Adding time tables for the four languages: far more code than this, for the same lines.

**Narrowed after the code review of PR 1501 (2026-12-26).** The model's day is believed only when the time span names one day, no other day word stands in the rest of the line, and the line holds no length of days and no bare day number after an article. Now asked, as before the repair: a morning written with the word of "tomorrow" ("de la mañana", "por la mañana", "esta mañana"); a second day written as a number after an article with no month after it ("el 30", "le 1er"; the article of a full date, "el 30 de octubre", is that date's own); a length of days ("en dos semanas"); two different days or months in the span. Accepted: a negated day ("no el viernes a las 20:30") needs no list of negations, because the card shows the date and waits for the yes.

**Shown by replay.** 3804 recorded answers of the development sets (17 files), the decision before and after: none moved. The closed sets were not opened. The four rows `sample.ix_test.0365`, `.0386`, `.0441`, `.0497` of the entry golden did not move.

**Seen, not changed (same on `main`).** A line with no word of any table ("Termin mit Ana um 10:00 am Morgen im Kalender Haus") takes the model's day by an older path that never looks for a day word.

**Known limits, each still shown on the card with its date.** Believed although it may be wrong: a second day in words ("el treinta"), "diesen Morgen", "cualquier mañana", a name that is a day word (Dom, Sam, Mai) inside the span, a repetition ("cada viernes"), "am Morgen" or "Freitag zum 30" by the older path. Asked without need: "mañana viernes", "hoy miércoles", "Freitag Morgen", "la semana" elsewhere in the line. A French full date in a line the time engine doubts ("le 30 octobre à 10h00") is asked by that older check, not by this rule.
