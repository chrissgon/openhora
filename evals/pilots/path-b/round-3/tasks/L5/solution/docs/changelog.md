# What is new

For everybody who uses Skepwise. The newest version stands on top.

## 3.4.1, 12 November 2026

This version contains only repairs. Thank you to everybody who has written to us.

**Repaired**

- After a medicine the program allowed honey one day too early, on the last day of the withdrawal period. Now it is the day after it: plates out on 30 June, 14 days, honey from 15 July on.
- Mites per day were too low, because the program divided by one day too many. 84 mites from 3 to 10 August are 12.0 a day and not 10.5.
- Numbers with a decimal comma were imported ten times too large (24,8 as 248), in files with weights and with inspections. A comma and a point are the same now. A number with two signs is refused.
- The register of medicines left out hives that are closed.
- The register and the label showed the place where the hive stands today, and not the one of that day.
- The report of the year counted all honey of a hive for the apiary where it stands today. Now the day of the harvest decides.
- Two hives that were harvested on the same day got the same batch number. The letter counts for the whole book now.
- `gain` did not subtract the feed.
- The report in pounds could be wrong by some tenths, because it was rounded too early.
- The last inspection was the one that was entered last. Now it is the one with the latest day.
- Queens from 2020 and from 2026 on had no colour. 2026 is white.

**On the help pages**

- The page about mites still named 30 mites a day as the limit for summer. It is 10, as the program has said since version 3.2.0.

**Please look at your records**

- **Honey after a medicine**, all versions before this one. If you took honey on the very day that the program named as the first one, it was still the last day of the withdrawal period. This honey is not for people. Keep it apart, do not sell it or give it away, and ask your vet or your inspector. `treatments` shows the right day for each treatment now.
- **Mites on the board**, all versions before this one. The numbers were too low, and some hives that needed a treatment got only "watch" or "none". Nothing has to be entered again: `mites list` shows the right numbers and the right advice. Look at your last counts, and count again if you are not sure.
- **Files with decimal commas**, weights since 3.1.0 and inspections since 3.3.0. Weights and food can be ten times too large in your book, and other rows were refused. The program does not change your records. Make a copy of your book, delete the wrong rows in `weights.csv` or `inspections.csv` with a table program, and import the file again.
- **Registers** that were written with 3.4.0 lack the closed hives. If you have given one to an inspector, write it again and send the complete one.
- **Batches** of several hives on one day can have the same number. Numbers that were given stay as they are, because they stand on jars. Write down which jars came from which hive if you still know it.
- **Labels and registers of hives that were moved** can show the wrong place. The batch number is right.
- **Reports of the year** for hives that were moved, and reports in pounds: ask for them again if you have passed them on.
- **Gain** in a time with feeding was too high. Ask for it again before you decide about more feed.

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
