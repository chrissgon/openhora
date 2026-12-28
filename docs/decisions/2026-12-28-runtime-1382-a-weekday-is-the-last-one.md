## 2026-12-28: in a list of e-mails a weekday is the last such day (runtime 1382; issue 1382)

The two forms of the second part, where the model gives the days of a list, missed their bar on new lines, and neither is merged. What is repaired is the weekday alone, in code, with no word added.

**Decided.**

- In a list of e-mails a weekday is the last such day, today included: e-mails have already come.
- A weekday the line calls the next one stays the coming one. The time engine says so; code holds no word for it.
- The calendar list takes the coming weekday, as before.

**Stays as before.** "Yesterday" and "last Friday" are asked. "Last week" shows this week. The engine reads no weekday in Spanish, German, French or Italian, so such a day is asked.

**Not changed.** The search of one message by its day, which a write such as archive uses, has its own reading: "de sexta" finds the last Friday, "sexta" alone can be read as the coming date and then finds nothing.

**Cost.** A form the engine does not tell apart from the bare weekday, such as "two Fridays ago" in one word, is read as the last one; before it was read as the coming one.

**Known limits.** A date typed beside the weekday with no year ("sexta 09/10") is not read: the last Friday is shown, before it was the coming one. "Since Friday" shows Friday alone, as before.

**Rejected.** New words for past days and periods in code; the two forms of the model giving the days.
