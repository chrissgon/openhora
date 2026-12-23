# Hive scales

    weigh H-007 31.0 --day 2026-09-01

One reading for each day. If your scale writes a file, see [Files from scales and tables](import.md).

## What have the bees brought in?

    gain H-007 --from 2026-09-01 --to 2026-09-30

You need a reading for both days. The program compares them, adds the honey that you have taken in between (you took it, but the bees brought it), and subtracts the feed that you have given (you brought it, and not the bees).

**Example:** 31.0 kg on 1 September, 41.5 kg on 30 September, and 12 kg of syrup in between. The hive has become 10.5 kg heavier, but `gain_kg` is −1.5: the bees have eaten more than they found.

Honey and feed only count if you have entered them. The answer shows both.

## A jump in the numbers

- A new super with frames: plus 5 to 8 kg.
- Rain on a wooden roof: plus 1 to 2 kg.
- A swarm: minus 2 to 3 kg, in ten minutes, usually while you are having lunch.
- The scale stands on grass: anything.

## What is normal?

In May and June a strong hive brings in 1 to 3 kg on a good day. In winter it loses half a kilogram to one kilogram a week.
