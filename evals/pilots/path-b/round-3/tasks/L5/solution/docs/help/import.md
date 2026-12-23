# Files from scales and tables

    import weights scale.csv
    import inspections table.csv

## What the file looks like

The first line has the names of the columns.

- For weights: `hive`, `day`, `kg`.
- For inspections: `hive`, `day`, and if you have them `queen_seen`, `brood_frames`, `food_kg`, `temper`, `note`.

Between the columns there can be commas or semicolons. Other columns do not matter. The hive is the number, H-001. The day is written like 2026-06-30.

## Points and commas

You need not change anything: 24.8 and 24,8 are the same for the program.

A number with two signs, like 1.250,5 or 1,250.5, is refused, because it can be read in more than one way. Write it without the sign for the thousands.

## Some rows were refused

The program tells you the line and the reason. All other rows are in the book. Repair these rows. A file with weights you can import again as a whole: a day that is in the book already is refused. From a file with inspections take out the rows that went in, otherwise you have them twice.

## My scale writes a reading every hour

The program takes one a day. Most scales can write an average for each day; look for "daily" in its settings.

## Something else than weights and inspections?

Not at the moment. Medicines and honey should be typed in by somebody who was there.
