# The commands

    python3 -m skepwise [--book FOLDER] [--today DAY] COMMAND ...

Every command prints one JSON object. Exit code 0: done. 2: refused, and the object has `error` (a code), `message` (for us), and sometimes details. A command that is refused writes nothing. The screens of the telephone use the same commands, so a field that is here once stays, with its name and its meaning.

`HIVE` is a number like H-001. A `--day` that is left out is today. Weights are in kg.

## Book, apiaries, hives

| Command | Answer |
|---|---|
| `version` | `version` |
| `init KEEPER` | `book`, `keeper` |
| `apiary add NAME [--place TEXT]` | the apiary |
| `apiary list` | `apiaries` |
| `hive add NAME APIARY [--day]` | the hive |
| `hive move HIVE APIARY [--day]` | the hive |
| `hive close HIVE --reason dead\|sold\|merged [--day]` | the hive |
| `hive show HIVE` | the hive |
| `hive list [--all]` | `hives` |
| `queen HIVE YEAR [--marked] [--origin] [--day]` | the queen |

**The hive:** `hive`, `name`, `apiary` (where it stands now), `since`, `closed`, `reason`, `queen`, `last_inspection` (a day or null), `honey_from` (the first day with honey again when it has to wait today, or null).

**The queen:** `born`, `age`, `marked`, `colour`, `origin`.

## What was done and seen

| Command | Answer |
|---|---|
| `inspect HIVE [--day] [--queen] [--brood N] [--food KG] [--temper] [--note]` | the inspection |
| `inspections HIVE` | `inspections`, the latest first |
| `treat HIVE PRODUCT [--first] [--last] [--amount] [--reason]` | the treatment, with `honey_from` |
| `treatments HIVE` | `treatments` |
| `mites board HIVE MITES --first DAY [--last DAY]` | the count, with `per_day`, `limit`, `advice` |
| `mites wash HIVE MITES BEES [--day]` | the count, with `percent`, `limit`, `advice` |
| `mites list HIVE` | `counts` |
| `feed HIVE KIND KG [--day]` | the feed |
| `weigh HIVE KG [--day]` | the reading |
| `gain HIVE --from DAY --to DAY` | `difference_kg`, `honey_kg`, `feed_kg`, `gain_kg` |

## Honey

| Command | Answer |
|---|---|
| `harvest HIVE KG [--day] [--water PERCENT]` | the harvest, with `ripe` and `batch` |
| `harvests [--year YEAR]` | `harvests` |
| `label HARVEST [--grams 125\|250\|500\|1000]` | `batch`, `text` |

## Looking back and forward

| Command | Answer |
|---|---|
| `reminders` | `day`, `reminders`: each with `hive`, `kind`, `due` |
| `checkup` | `day`, `look_at`: each with `hive`, `kind` |
| `report YEAR [--unit kg\|lb]` | `apiaries` (each with `harvests` and `honey`), `honey`, `best_hive`, `inspections`, `treatments`, `hives_lost` |
| `register --from DAY --to DAY --out FILE` | `file`, `treatments` (how many rows) |
| `import weights\|inspections FILE` | `imported`, `refused`: each with `line`, `error`, `message` |
| `syrup LITRES [--ratio 1:1\|3:2]` | `water_litres`, `sugar_kg`, `syrup_litres`, `syrup_kg` |

## Codes

| Code | When |
|---|---|
| `no_book`, `book_exists` | the folder has no book, or has one already |
| `no_such_apiary`, `no_such_hive`, `no_such_product`, `no_such_harvest` | as they say |
| `hive_is_closed` | nothing new for a closed hive |
| `name_is_taken`, `is_there_already` | a second open hive with the same name; a move to where it stands |
| `bad_date`, `day_in_the_future`, `bad_days` | a day that does not exist, has not come yet, or a last day before the first |
| `bad_number`, `bad_weight`, `bad_count`, `bad_food`, `bad_frames`, `bad_water`, `bad_amount`, `bad_jar` | a number that cannot be |
| `bad_name`, `bad_reason`, `bad_origin`, `bad_year`, `bad_temper`, `bad_kind`, `bad_ratio`, `bad_unit`, `bad_file` | a word that we do not know |
| `too_few_bees` | a wash with fewer than 100 |
| `weighed_before`, `no_reading` | two readings on one day; none on a day that `gain` needs |
| `withdrawal` | no honey yet; `honey_from` says when |
| `too_many_batches` | more than 26 harvests on one day |
