## 2026-12-23: A line that names a week more than 20 times is asked the day (INBOUND-TEXT-CAP, the week phrases' slice; #1070)

**Decision.** `understand` of `runtime/natural.py` takes out each phrase that names a week ("next week", "semana que vem") and reads the whole line that is left again. It now does so for at most 20 phrases (`MAX_WEEKS`). Past that the answer is the question that already exists, "which day next week?", and never a reading. A line with 20 or fewer reads as before. The limit of 8,000 characters on a person's text is another slice.

**What counts.** At each turn, the phrases taken out so far and those that stand in the line. A count of the line at the start alone would miss a phrase that forms only when an inner one is taken out (`next next week week`). A line that is said to repeat before the count is reached is still a routine's.

**The question ends.** The answer to it is added to the line the draft keeps, and that line is read again: with more phrases than the bound left in it, the person would be asked the same thing for ever. So past the bound the draft's line holds no week phrase and no day: the day is the one the person is about to answer, and the days of the line would otherwise stand beside it and could push it out of the four readings offered. A comma stands where each was, so that the words on its two sides never form a new phrase. The same holds for a line with no day at all, which is asked at its first turn and kept its other phrases, and for the phrases that form when the hour of the line gives way to the hour of the answer (`next 9am week`), or its day to the day of the answer (`next tomorrow week`). Up to the bound those lines are kept word for word, as before.

**What went out.** `_Weeks`, which took out together the copies of one phrase said again and again, with its three tests. It acted only on lines past the bound, and those are now faster without it.

**Measured** (seconds, one container, `natural.understand`, before and after; the phrases follow `tomorrow at 9am`):

| Line | 1,000 | 2,000 | 4,000 | 8,000 | 40,000 characters |
|---|---|---|---|---|---|
| `next week friday 1 next week friday 2 ...` | 0.31 → 0.03 | 1.13 → 0.02 | 4.27 → 0.03 | 21.3 → 0.06 | not run → 0.28 |
| `next week semana que vem ...` | 0.28 → 0.00 | 0.96 → 0.01 | 4.34 → 0.02 | 18.9 → 0.04 | not run → 0.18 |
| `next week next week ...` (the case of `_Weeks`) | 0.09 → 0.00 | 0.20 → 0.01 | 0.37 → 0.02 | 1.13 → 0.04 | 3.0 (its own entry) → 0.18 |
| `next next ... week week ...` | 0.33 → 0.11 | 1.37 → 0.22 | 4.93 → 0.44 | not run → 1.01 | not run → 4.44 |

The last shape is the slowest of these: its phrases form one at a time, so the line is read 20 times.

**Left.** A line with up to 20 phrases is still read once for each, as before, so what costs one reading costs 20: with 8,000 characters of `1/2 1/2 ...` or `1 1 1 ...` after 20 phrases a reviewer measured 2 to 4 s (`main`: the same), and with a character that folds to 18 (U+FDFA) 26 s (`main`: 21 s). The second is the length of the folded text, not the number of weeks: one reading of it takes 1.7 s with no week in the line. A date given with an hour as the answer (`30/10 at 3pm`) is not taken by the question about the day, with one phrase or with thirty; that is older than this slice and is not changed. An answer that itself names a week more than 20 times is asked the day again.

**How "a line below the bound reads the same" was checked.** The code of `main` and the new one side by side, on `understand` and on one answer to what it asked: 11,440 generated lines with 0 to 20 phrases (12,000 generated, the other 560 past the bound) and the 10,530 texts of the corpora and tests of the runtime. No difference. The repository keeps a small version: seeded lines read with the bound and with none, in `runtime/tests/test_natural_time_linear.py`.

**Rejected.** The bound as a count at the start (above). Keeping the days of the line in the draft: the answer would be one day among many.
