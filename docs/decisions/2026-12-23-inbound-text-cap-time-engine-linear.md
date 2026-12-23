## 2026-12-23: The time engine reads a long line in time that grows with the line, not with its square (INBOUND-TEXT-CAP, the engine's slice; #1070)

**Decision.** The time engine (`runtime/natural_time.py`, and `understand` of `runtime/natural.py`) keeps every reading and loses its quadratic paths, except the one under "Left". No text is cut and there is no hidden limit. The size limit on a person's text, its number and its sentence stay open in #1070: they are the maintainer's.

**The cause.** No regular expression was slow by itself. For EACH time phrase of the line the engine read the whole line again (the word before it, the connector before it, a topic word before a weekday, the blanks that hide it from the next stage) or went over EVERY other phrase (does one overlap it, does one touch it), and `parse` built the reading of every day with every hour, compared each with all the others, and then kept four.

**The repair.**

- The words and the ends of the hits are sorted lists built once for a line (`_Around`); a question about a place looks at the nearest one and at the gap beside it (`_reaches_back`, `_reaches_on`).
- "Which phrase stands right before this place" is matched on the line written backwards (`_before`), so it reads only what touches the place.
- Overlap is a mark for each character (`_apart`); the hidden phrases are blanked in one pass of the stage; the tokens a phrase covers are found in one sweep (`_covered`).
- `parse` stops adding days once the four readings it offers are there. A reading with no day is still built for every hour, since one that has passed today makes the answer a confirmation.
- `understand` takes out each phrase that names a week ("next week", "semana que vem") and reads the line that is left again. It called itself for each one, so a line that repeats the phrase took 6.4 s at 5,000 characters and raised `RecursionError` at 10,000. It is now a loop, and when the same phrase with the same words after it comes again and again, the middle copies are taken out together (`_Weeks`): a number of copies set from the longest phrase of the tables (14 with the shipped ones) is still read one by one on each side, more words than any check of a turn looks across. `next week next week` takes 0.8 s at 10,000 characters and 3.0 s at 40,000.

**Measured** (seconds, one container, `natural.understand` on a `/remind` line, before and after):

| Line made of | 1,000 | 5,000 | 10,000 | 40,000 characters |
|---|---|---|---|---|
| plain words | 0.01 → 0.01 | 0.06 → 0.05 | 0.07 → 0.11 | 0.27 → 0.37 |
| only digits | 0.01 → 0.01 | 0.03 → 0.03 | 0.04 → 0.05 | 0.13 → 0.20 |
| only spaces | 0.01 → 0.01 | 0.03 → 0.05 | 0.07 → 0.08 | 0.23 → 0.33 |
| almost-dates, `10 of 10 of` | 0.02 → 0.02 | 0.08 → 0.08 | 0.12 → 0.10 | 0.64 → 0.54 |
| almost-dates, `10 de 10 de` | 0.01 → 0.02 | 0.05 → 0.06 | 0.15 → 0.14 | 0.40 → 0.53 |
| hours, `at 9am or 3:15 pm` | 0.04 → 0.02 | 0.61 → 0.07 | 1.77 → 0.11 | 21.0 → 0.59 |
| hours, `as 9h ou 13:30` | 0.04 → 0.02 | 0.66 → 0.08 | 2.43 → 0.17 | 43.1 → 0.59 |
| dates, `on friday 25 october` | 0.02 → 0.02 | 0.28 → 0.07 | 1.35 → 0.15 | 26.3 → 0.40 |
| dates, `na sexta dia 25 de outubro` | 0.02 → 0.02 | 0.26 → 0.08 | 1.50 → 0.15 | 21.9 → 0.42 |
| `13.30 13.30` | 0.05 → 0.02 | 0.85 → 0.11 | 3.70 → 0.22 | 66.0 → 0.88 |
| `10/12 10/12` | 0.07 → 0.02 | 0.80 → 0.08 | 4.52 → 0.22 | 78.2 → 0.83 |

The first five kinds never were quadratic: their two numbers differ by the noise of the machine. The worst line was one of many different dates, each with an hour: 10.5 s at 2,000 characters before, 0.56 s at 40,000 after. A line with no `/remind` (`how` of `bare`) costs the same.

**One difference, and it is not a reading.** Where the old engine raised an exception on a date that came after the first four readings (31 December 9999 at midnight; an impossible date in a line with "30 minutes before"), the line is now answered with the question that offers those four. Within the first four it raises as before; on a line with two such dates the kind of the exception may be another. A test holds the first two cases, each after the four readings and alone.

**How "the same reading" was checked.** The old and the new modules side by side: `find`, `parse`, `doubts`, `recurring`, `leftover_doubt` and `natural.understand`, over the 42,553 texts of the repository's corpora and tests, 29,027 seeded random lines (some with altered language tables) and 3,197 lines that repeat week phrases. There was no other difference. An independent review compared 131,942 more lines of its own and found none. The repository keeps a small version, `runtime/tests/test_natural_time_linear.py`: seeded lines against plain helpers that go over everything, and a count of the work (lines of code run and characters read, never seconds) at 1,000 and 4,000 characters.

**Rejected.** Cutting the text or a limit inside the engine (a policy, and not this slice's). A cache of the readings (it hides the cost of the first one).

**Left.** A line with many week phrases that are NOT the same words each time (`next week friday 1 next week friday 2 ...`, two phrases in turn, or `next next week week`, whose phrases form as the inner ones go) is still read again once for each: 1.4 s at 2,000 characters, 5.2 s at 4,000, 17.6 s at 8,000. Each turn may stop the reading (a line that repeats, a line with no day left) or correct a word, so skipping one could change an answer. It no longer raises.
