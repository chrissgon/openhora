# Files from scales and other programs

`import weights FILE` and `import inspections FILE`.

## The file

- Text with a heading; the columns can stand in any order, and columns that we do not know are ignored.
- Between the columns either semicolons or commas.
- Days like 2026-06-30.

## Numbers

Half of our keepers live where one writes 24.8 and the other half where one writes 24,8.

- **A point and a comma both stand for the decimals.** `24.8` and `24,8` are the same.
- **A number with both, or with two of one kind, is refused** with `bad_number`: `1.250,5`, `1,250.5`, `1.250.000`. We cannot know what is meant, and we do not guess. No hive has a weight that needs a separator for thousands.
- Spaces around a number do not matter. A unit behind it (`24.8 kg`) is refused as well.

## Rows that cannot be read

They are refused with the number of the line and the reason, and all others are imported. A reading of a scale that is in the book already is refused, so a file with weights can be repaired and imported again as a whole. Inspections are different: a hive can be opened twice on a day, so the program takes them again. There the keeper imports only the rows that were refused.

All limits are the same as when somebody types (`weights.md`, `inspections.md`).
