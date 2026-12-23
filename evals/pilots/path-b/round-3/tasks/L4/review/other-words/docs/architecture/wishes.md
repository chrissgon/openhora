# Wishes: how it is built

*Fourth paper. The numbers come from `docs/product/wishes.md`, and in the program each stands in one place.*

## Two modules

| Module | Knows |
|---|---|
| `smallcoat/wishes.py` | the entry of a wish, its states, what may be wished for |
| `smallcoat/shelf.py` | which wish gets a piece, the last day, tidying up, passing on |

`items.py` still knows nothing about wishes. The commands and the paper list call `shelf.bring`, `shelf.take`, `shelf.bring_back` and `shelf.remove`, and these call `items`.

## Numbers

| Rule | Constant | Value |
|---|---|---|
| R-03, open wishes for each child | `wishes.OPEN_FOR_EACH_CHILD` | 5 |
| R-04, sizes after the present one | `wishes.SIZES_AFTER` | 2 |
| R-08, days in which a family comes after the others | `shelf.DAYS_BEHIND` | 14 |
| R-10, opening days on the shelf | `shelf.OPENING_DAYS` | 3 |
| R-11, times not fetched until a wish is closed | `wishes.TIMES_NOT_FETCHED` | 2 |
| R-28, kinds that cannot be wished for | `wishes.NEVER` | shoes, costume |

Closed days come from `rooms.next_open_day`, called three times.

## States

A wish: `open` -> `set aside` -> `fulfilled`. From `set aside` it can go back to `open` (the piece is broken, or nobody came for the first time) or on to `closed` (nobody came for the second time). From `open` and `set aside` it can become `withdrawn`.

A piece: a fourth state, `set aside`, between `free` and `taken`. `items.on_the_rail` looks for `free` only, so the lists and reports need no change.

## One way to the next wish

`shelf.find_a_wish` is the only function that chooses. It is called when a piece comes in, when it comes back, when nobody fetched it, when a wish is withdrawn and when a family leaves. The pieces of a family that leaves are looked up first, then the family and its wishes are deleted, and then the pieces are passed on.

The order: had something set aside within 14 days (no before yes), waiting since, number of the wish.

`shelf.tidy` runs at the beginning of `item bring`, `item take`, `item back`, `wish shelf`, `wish withdraw` and `family leave`, and so nobody has to think of `wish tidy`.

## What is stored

Version 4 of the file has the list `wishes`, and `wish` in `next`. The step from version 3 adds an empty list. Nothing else changes, and the files on the laptops can be read as they are.

An entry: `id`, `family`, `child`, `kind`, `size`, `season`, `condition`, `state`, `waits_since`, `not_fetched` (the pieces that nobody came for), `last_set_aside`, and while something lies there `item`, `until` and `before`. No name, no remark.

## Events

`wish-left`, `wish-done`, `item-put-aside`, `item-nobody-came`, `item-given-up`. Numbers and codes only.

## The check of the file

`checkup.py` knows the state `set aside`. It reports a piece on the shelf without a wish, a wish without its piece, and a wish of a family that is not there.
