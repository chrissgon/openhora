# Hive scales

## Readings

One reading a day and hive, in kg, between 5 and 250. A second one for the same day is refused; a scale that sends one every hour is averaged by its own program.

## What the bees brought in

`gain` compares two readings. What interests a keeper is not how much heavier the box has become but what the bees have done. So we take out what the keeper has done:

> gain = last reading − first reading + honey that was taken − feed that was given

What happens on the day of the first reading counts as before it, what happens on the day of the last reading counts as in between.

Example: 31.0 kg on 1 September, 41.5 kg on 30 September, no honey taken, 12 kg of syrup given. The hive is 10.5 kg heavier, but the gain is −1.5 kg: the bees have eaten more than they brought in.

The answer also shows the parts: `difference_kg`, `honey_kg`, `feed_kg`, `gain_kg`.

## What we leave out

Water that evaporates from the syrup, supers that are put on or taken off empty, snow on the roof. If one of them matters, the keeper sees a jump and knows why. We write this on the help page and do not calculate with it.
