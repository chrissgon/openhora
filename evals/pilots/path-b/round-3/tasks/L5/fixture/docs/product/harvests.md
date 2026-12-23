# Honey

## A harvest

One hive, one day, a weight in kg, and if somebody has measured it the water in per cent. More than 200 kg from one hive is a slip. Honey with at most 18.0 per cent of water is ripe.

A harvest during a treatment or in the withdrawal period is refused (`treatments.md`).

## The batch

Every harvest is a batch of its own, because every hive has its own flowers and its own medicines. The number of the batch is printed on the jar, and if something is wrong with a jar, the number leads back to the hive.

- It is made of the year, the day of the year with three digits, and a letter: `2026-205-a`.
- **The letter is the next one that is free on this day, in the whole book.** Two hives harvested on the same day are `2026-205-a` and `2026-205-b`. It does not matter in which order the days are typed in.
- No two harvests get the same number.
- **A number that was given is never changed,** whatever happens. It may stand on a jar in somebody's kitchen.

After `z` the program refuses with `too_many_batches`. Nobody has 27 hives and does everything on one day; if somebody does, we want to meet them.

## The label

Name of the keeper, place, weight of the jar (125, 250, 500 or 1000 g), batch, best before. The place is where the hive stood when the honey was taken, because this is where the flowers were. Best before is the month of the harvest plus 24 months.

The texts at the bottom are required, among them the one about children under twelve months. It is not possible to switch them off, and we were asked.
