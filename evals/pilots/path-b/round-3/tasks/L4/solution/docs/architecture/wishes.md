# Wishes: how it is built

*For the first slice, with what the others need from it. Rules: `docs/product/wishes.md`.*

## Module

`smallcoat/wishes.py` holds the rules and all their numbers. `items.py` calls it when a piece comes in, comes back, is fetched or is taken off the shelf. `cli.py` only reads arguments and shapes answers.

| Name | Value | Requirement |
|---|---|---|
| `MOST_OPEN` | 5 for each child | R-03 |
| `SIZES_AHEAD` | 2 | R-04 |
| `OPEN_DAYS_KEPT` | 3 opening days | R-10 |
| `BEHIND_DAYS` | 14 days | R-08 |
| `MOST_LAPSES` | 2 | R-11 |
| `NOT_FOR_WISHES` | shoes, costume | R-28 |

## What is stored

The data file goes to **version 4**. The step from 3 adds the empty list `wishes` and the number `wish` in `next`. Files of the versions 1 to 3 are read as before, a program of version 3 refuses the new file.

A wish: `id`, `family`, `child`, `kind`, `size`, `season`, `condition`, `made`, `since` (from when it waits), `state`, `lapses`, `set_aside_on` (days, for R-08), and `item` while something lies there.

A piece on the shelf: `state` is `set aside`, with `wish` and `until`. `not_for` names wishes that have let it lie.

## States

A piece:

    comes in -> set aside -> taken
        |          |  \-> removed
        v          v
       free  <-- nobody else waits

A wish:

    open -> set aside -> fulfilled
     ^          |
     |          +-- not fetched, first time: open again, waits anew
     |          +-- not fetched, second time: closed
     +--------- piece broken: open, keeps its place
    open or set aside -> withdrawn

## One function for the next one

`place(data, item, day)` finds the next wish for a piece (R-07, R-08) or lets it hang on the rail. It is called from four places: coming in, not fetched, withdrawn, family leaves. The order is: families without anything in the last 14 days first, then the day from which the wish waits, then its number.

`tidy(data, day)` passes on what nobody came for. The commands that look at the shelf or change it call it first, so it does not matter if somebody forgets it. The last day comes from `rooms.next_open_day`, called three times, so closed days are counted in one place only.

## Events

New: `item-set-aside`, `item-not-fetched`, `item-passed-on`, `wish-made`, `wish-ended`. Numbers and codes only (decision 0005).

## What had to change elsewhere

- `items.py`: `take`, `bring`, `bring_back`, `remove`. `on_the_rail` shows free pieces only, so it needs nothing.
- `families.leave` stays as it is. The command calls `wishes.leave`, which deletes the wishes and passes on the pieces (R-29).
- `checkup.py` knows the state `set aside`, and checks that a piece and its wish name each other.

## For the later slices

- Mails (R-15, R-16, R-21) need one place that sends, and `until` and `made`, which are there.
- Taking something off by hand (R-20) is `withdraw` without ending the wish.
- The sums (R-23) come from the events. That is why each step writes one.
