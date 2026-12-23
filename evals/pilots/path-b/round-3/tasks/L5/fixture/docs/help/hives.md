# Hives and apiaries

## A new hive

    hive add Red A-001

It gets a number, H-001. You can use the name or the number when you talk to us, the commands need the number.

## Moving a hive

    hive move H-005 A-003 --day 2026-07-18

The book remembers where the hive was and when. Bees are moved in the evening, so on this day the hive still counts for the old place, and from the next day on for the new one.

## A hive has died, was sold, or was united with another

    hive close H-004 --reason dead --day 2026-02-16

Reasons are `dead`, `sold` and `merged`. A closed hive is gone from the list and from the reminders. You can look at it with `hive show H-004` or `hive list --all`.

## Can I delete a hive?

No. Its medicines belong into your register for five years, and the number on a jar leads back to it. Closing is as far away as it gets.

## The same name again

As soon as a hive is closed, you can give its name to another one. The numbers stay different.
