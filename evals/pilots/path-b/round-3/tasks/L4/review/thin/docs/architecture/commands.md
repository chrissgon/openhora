# The commands

*The page at the desk uses these, and so do we when something is wrong. A test checks that each command that exists stands in one of these tables.*

## What holds for all of them

    python3 -m smallcoat --data FILE <group> <command> [options]

- The answer is **one JSON object on one line**, and nothing else.
- Exit code 0: it is done, and the file is saved.
- Exit code 1: refused. The answer is `{"error": "<code>", "message": "<sentence>"}`, and the file is as it was. The page shows the sentence. Programs and tests look at the code.
- Exit code 2: the command was typed wrongly.
- **`--date YYYY-MM-DD` is required for everything that depends on the day or that changes something.** The program never looks at the clock.
- A list has the plural as its key (`items`, `rooms`), and each entry has its number.
- Keys are in lower case with underscores. States and codes are words with a hyphen or a space, as in the tables.

## Families

| Command | Options | Answer |
|---|---|---|
| `family join` | `--name --room [--mail] --date` | `family`, `buttons` |
| `family child` | `--family --first-name --born YYYY-MM --size --date` | `family`, `child`, `size` |
| `family size` | `--family --child --size --date` | `family`, `child`, `size` |
| `family show` | `--family` | `family`, `name`, `room`, `buttons`, `children` |
| `family find` | `--name [--first-name]` | `families`: number, name and room, eight at most |
| `family leave` | `--family --date` | `left` |

## Pieces

| Command | Options | Answer |
|---|---|---|
| `item bring` | `--room --kind --size [--season] --condition [--family] --date` | `item`, `worth`, `state`, and `buttons` with a family |
| `item take` | `--item --family --date` | `item`, `state`, `paid`, `buttons` |
| `item back` | `--item --date` | `item`, `state` |
| `item remove` | `--item --why --date` | `item`, `state` |
| `item list` | `--room [--kind] [--size] [--season]` | `room`, `items` |
| `item show` | `--item` | the piece, without families |
| `item label` | `--item [--fault]` | `item`, `label` |

A piece that goes to the shelf has the state `set aside`, and `item bring` and `item back` then have the key `set_aside_for` with the number of the family. `item bring`, `item take`, `item back`, `family leave`, `wish shelf` and `wish withdraw` tidy up first, as `wish tidy` does.

## Wishes

| Command | Options | Answer |
|---|---|---|
| `wish add` | `--family --child --kind --size [--season] [--condition] --date` | `wish`, `state` |
| `wish list` | `--family` | `family`, `wishes` |
| `wish withdraw` | `--wish --date` | `wish`, `state` |
| `wish shelf` | `--room --date` | `room`, `shelf`: what has to go first stands first |
| `wish tidy` | `--date` | `lapsed`, `set_aside`: pieces that nobody came for, and those that lie there for somebody else now |

## Rooms

| Command | Options | Answer |
|---|---|---|
| `room list` | | `rooms` |
| `room month` | `--room --date` | sums of the month of this day |
| `room stock` | `--room --date` | `sizes`, `long_on_the_rail` |
| `room notices` | `--room --date` | `notices`: the texts for the board |
| `room paper` | `--room --file --date` | `done`, `not_done`: a paper list is typed in |

## The file

| Command | Options | Answer |
|---|---|---|
| `file check` | | `version`, `findings`: what does not fit together. An empty list is good |
| `file year` | `--year` | `table` for the yearly meeting |

## Codes of errors

| Code | When |
|---|---|
| `not-there` | no family, child, piece or room with this number or name |
| `no-name`, `bad-mail`, `bad-month` | something is wrong in a form |
| `unknown-kind`, `unknown-size`, `unknown-season`, `unknown-condition`, `unknown-reason` | not in our lists |
| `too-many-children` | more than twelve |
| `not-free` | the piece is not on the rail, or it is with a family |
| `not-taken`, `too-late` | a piece cannot come back |
| `not-enough-buttons` | the balance is too small |
| `set-aside` | the piece lies on the shelf for another family |
| `too-many-wishes` | the child has five open ones |
| `size-too-far` | not the present size of the child and not one of the next two |
| `not-for-wishes` | shoes and costumes |
| `wish-is-done` | the wish is already fulfilled, withdrawn or closed |
| `cannot-read` | a line of a paper list |
| `broken-file` | the file cannot be read, or it is newer than the program |
