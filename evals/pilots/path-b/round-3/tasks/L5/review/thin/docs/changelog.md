# What is new

For everybody who uses Skepwise. The newest version stands on top.

## 3.4.1, 12 November 2026

This version contains only repairs.

**Repaired**

- Honey was allowed one day too early after a medicine. Now it is the day after the withdrawal period: plates out on 30 June, 14 days, honey from 15 July on.
- The mites on a board were divided by one day too many. In on 3 August and out on 10 August is 7 days.
- A comma in a file from a scale or a table was thrown away, and 24,8 became 248. A comma is now the same as a point.
- Hives that are closed were missing in the register of medicines.
- The register, the label and the report of the year took the place where a hive stands today. Now it is the place where it stood at the time.
- Two hives with honey on the same day got the same batch number. Now each gets a letter of its own.
- `gain` did not subtract the feed.
- The last inspection was the one that was entered last. Now it is the one with the latest day.
- The report in pounds could be wrong by some tenths, because each line was rounded before adding up.
- Queens born in 2020 or since 2026 had no colour.

## 3.4.0, 14 September 2026

**New**

- A register of medicines: `register` writes the file that the inspector asks for, for any period.
- Closing a hive asks for the reason: dead, sold or merged. The report of the year counts the hives that have died.

**Better**

- `hive list --all` also shows closed hives.

## 3.3.1, 2 July 2026

**Repaired**

- The label showed the day of printing plus 24 months instead of the harvest plus 24 months.

**Please look at your records**

- Labels that were printed between 11 May and 1 July 2026 on another day than the harvest may show a date that is one month too late. Print them again with `label`. The batch number stays the same.

## 3.3.0, 11 May 2026

**New**

- Labels for jars with 125, 250, 500 and 1000 g.
- Inspections can be imported from a table.

## 3.2.0, 19 January 2026

**New**

- Counting mites with washed bees, beside the board.
- The program says what to do about a number: nothing, watch, or treat.

**Changed**

- The limits for mites on the board now depend on the season. In June, July and August the program says "treat" from 10 mites a day; before it was 30.

## 3.1.1, 24 November 2025

**Repaired**

- `gain` counted honey that was taken as if the bees had lost it. It is added again now.

## 3.1.0, 3 November 2025

**New**

- Readings of hive scales, one a day, by hand or from a file.
- `gain` shows what the bees brought in between two days.

## 3.0.2, 8 September 2025

**Repaired**

- The reminder to take out plates and strips came one day after the last day of the treatment.

## 3.0.1, 2 April 2025

**Better**

- `checkup` lists records that deserve a second look: jumps on the scale, old queens, light hives in autumn.

**Repaired**

- A name of a hive with an umlaut stopped the list.

## 3.0.0, 12 February 2025

**New**

- Reminders: inspections, plates that have to come out, honey that may be taken again.
- A book is a folder now. A book from version 2 is taken over with the first command.

**Changed**

- Hives can be moved between apiaries, and the book remembers where they were.
