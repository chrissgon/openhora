# How the program is built

    cli.py
      |
    reports  register  reminders  checkup  importing        ask and collect
      |
    harvests  treatments  mites  inspections
    weights  feeding  queens  hives                one kind of record each
      |
    book  settings  units  dates  errors

## Habits

- **One rule stands in one place.** If two modules need the first day with honey, they ask `treatments`. If you find the same rule twice, take one away.
- **A module follows a page.** The first line of each module names its page in `docs/product/`. If the page and the module differ, the page is right.
- **Limits and periods are in `config/`.** The program does not have any number in it that could change with a season, a leaflet or a law.
- **Refuse early.** Check first, write afterwards.
- **Nothing is written that was not asked for.** Showing something never changes a file.

## When you repair something

1. Do again what the person did, with their numbers.
2. Read the page with the rule. Not the help page, not our first guess under the report.
3. Write a test with the numbers of the rule's example, and one for the report. Both have to fail.
4. Repair it.
5. **Ask who else does the same.** A mistake about a day in one report is often in the label as well. Look for the same thought in other modules, not for the same line.
6. Look at what must not have changed: the other tests, the demo book.
7. The help page, the known problems, the changelog.

Do not repair what nobody has asked for while you are there. Write it down for the next meeting.
