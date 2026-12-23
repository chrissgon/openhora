# What runs at night

The office computer runs a few commands every night. They stand in one list, on this page and on the computer. If a job is not on this
page, it does not run.

| Time | Job | Writes in the database |
|---|---|---|
| 02:10 | low stock list, mailed to Joost | no |
| 02:20 | tomorrow's events, mailed to the clubs | no |
| 02:30 | backup (`backups.md`), takes up to twenty minutes | no |
| 02:50 | the list of what we owe the clubs, mailed to Nadia | no |
| 03:00 | `credit expire`: writes off store credit that has ended | yes |
| 03:10 | exports of the day before: sales, payments and store credit | no |
| 03:20 | copy of the exports to Nadia's folder | no |

## Rules

- One job per place, places are ten minutes apart, on the full ten minutes. Two jobs never start together.
- **A job that writes in the database runs after the backup and before the exports.** After the backup, so that we can go back to the
  evening before if it does something stupid. Before the exports, so that Nadia's files of that night already know about it.
- Nothing starts before 02:00 (the web shop is busiest at eleven in the evening, and people in this town play late) and nothing after
  03:30, because the computer updates itself at 04:00.
- A job is one command of the application. No scripts with logic of their own: a rule that lives in a script is a rule nobody finds.
- A job may run twice without harm. After a power cut, Bram starts the whole list again by hand, and it must not matter.
- A job that fails sends an e-mail to Bram with what it printed. Exit code 0 is good, everything else is a failure.

## Times that changed

- The clubs' list moved from 02:40 to 02:50 in May 2026, because the backup had become slower.
- 02:40 stays empty: the backup is not always finished by then.

## When a night was missed

Look at the log on the computer. Start what was missed in the order of the list. The exports take a date, so a missed day can be made
later: `--from` and `--to` with that day.
