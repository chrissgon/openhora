## 2026-12-28: a list of e-mails keeps the words of the sender, the subject and the day to itself (runtime 1382, part 2a; issue 1382)

The maintainer's decision is that no list of words grows: a simple model should understand the days without one. The work is in two parts; this is the one that needs no model.

**Decided.**

- The words of the verified `target` and `day` spans leave the line before code reads a count, a kind or an account. Words of a sender, a subject or a day were read as a number of messages or as a calendar.
- A target that is only the name of the account the line names stays in the line: it is that account.
- A target that holds a mail noun stays in the line: the noun says the kind, and the word for "last" beside it says the count.
- A line the interpreter read as `agenda` that corrects no plan is the calendar, whatever noun the line holds. A correction still reads the noun.
- A list of e-mails takes its day from the `day` span, else from the line without the words of the target. The question names the days of the call and reads the line no more. The calendar list is read as before.
- The line added under an answer to `/ask` written as a reminder is gone, with its sentence.

**Cost.** A day word inside a target that stays in the line (it holds a mail noun) can still be read as the day of the list; the question shows it before the yes.

**Corrected before the merge.** The first text took the day of a list of e-mails from the `day` span alone. A correction with no slot then kept the old day, and a new line with a day and no slot listed everything.

**Not changed here.** A weekday still means the next one and a past day is still asked, until the second part, where the model gives the days.

**Rejected.** New words for past days and periods in code.
