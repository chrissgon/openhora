# Files from scales and tables

    import weights scale.csv
    import inspections table.csv

## What the file looks like

The first line has the names of the columns.

- For weights: `hive`, `day`, `kg`.
- For inspections: `hive`, `day`, and if you have them `queen_seen`, `brood_frames`, `food_kg`, `temper`, `note`.

Between the columns there can be commas or semicolons. Other columns do not matter. The hive is the number, H-001. The day is written like 2026-06-30.

## Numbers with a comma

The program needs a point: 24.8 and not 24,8. If your file has commas, replace them by points in a text program before you import it. Otherwise 24,8 becomes 248.

## Some rows were refused

The program tells you the line and the reason. All other rows are in the book. Repair these rows. A file with weights you can import again as a whole: a day that is in the book already is refused. From a file with inspections take out the rows that went in, otherwise you have them twice.

## My scale writes a reading every hour

The program takes one a day. Most scales can write an average for each day; look for "daily" in its settings.

## Something else than weights and inspections?

Not at the moment. Medicines and honey should be typed in by somebody who was there.
