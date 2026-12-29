## 2026-12-28: a written date of a list of e-mails is the last such day (runtime 1382; issue 1382)

A date with no year was read as the coming one, so a list of e-mails showed a day that has not come, and a message named by its day was reported as not there.

**Decided.** One function, `event_lookup.list_day`, reads the day of a list and of a message named by its day. The reading the calendar's writes use is not changed.

- E-mails: a date with no year is the last such day, today included. A date written with slashes and a year, or as YYYY-MM-DD, is that date.
- A weekday beside one date must be that date's own weekday, else the day is asked: code never chooses between the two.
- A year the engine does not read, four digits right after the date past signs and at most one word of up to three letters ("12 de outubro de 2025", "October 12, 2025", "09/10 de 2025"), that is not the year of the date read, makes the day a question: showing another year would be a wrong answer with no sign. E-mails only; digits and lengths, no word of a language.
- Two dates read in a list of e-mails are asked: "from A to B" and "A and B" differ only by words.
- The calendar list takes the coming date, as before. Only a weekday beside a date changes there.
- A line that says "next" keeps the reading it had.
- A weekday alone, in the search of one message too, is the last such day.

This replaces the "Not changed" part of the entry `2026-12-28-runtime-1382-a-weekday-is-the-last-one.md` and, for a date typed beside the weekday, its "Known limits".

**Known limits.**

- A year before the date ("2025, 12 de outubro"), further after it, or outside the words the model marks as the day, is not seen: the last such day is shown.
- A number from 1900 to 2099 of something else right after the date, past a short word ("12/10 ata 2025"), is taken for its year and asked.
- Two days of which only one is written as a date ("9 e 10 de outubro", "de 9 a 12 de outubro") show that one, as before.
- "Since", "from ... on" and their forms show one day, as before.
- When the model marks only the weekday or only the date as the day, the two are not compared.
- A year of two digits apart from the date ("12 de maio de 25") is not seen: the last such day is shown.
- A day word beside a date ("hoje e 09/10") shows the day of the day word alone, as before.
- A mailbox holds a limited number of days, so a day of last year can list nothing.

**Rejected.** Changing the reading the calendar's writes use; choosing the year that makes the weekday right; new words in code.
