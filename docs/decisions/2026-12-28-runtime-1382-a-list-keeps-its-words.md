## 2026-12-28: a list of e-mails keeps the words of the sender, the subject and the day to itself (runtime 1382, part 2a; issue 1382)

The maintainer's decision is that no list of words grows: a simple model should understand the days without one. The work is in two parts; this is the one that needs no model.

**Decided.**

- The words of the verified `target` and `day` spans leave the line before code reads a count, a kind or an account. Words of a sender, a subject or a day were read as a number of messages or as a calendar.
- A target that is only the name of the account the line names stays in the line: it is that account.
- A line the interpreter read as `agenda` that corrects no plan is the calendar, whatever noun the line holds. A correction still reads the noun.
- A list of e-mails takes its day only from the `day` span, never from the rest of the line, in the call and in the question. The calendar list is read as before.
- The line added under an answer to `/ask` written as a reminder is gone, with its sentence.

**Cost.** A correction of a list of e-mails whose decision holds no `day` keeps the days of the plan it corrects, also when the line says another day.

**Not changed here.** A weekday still means the next one and a past day is still asked, until the second part, where the model gives the days.

**Rejected.** New words for past days and periods in code.
