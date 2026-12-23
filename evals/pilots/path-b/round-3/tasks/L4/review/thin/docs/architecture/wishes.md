# How wishes are built

`smallcoat/wishes.py` has the wishes and their states: open, set aside, fulfilled, withdrawn, closed. `smallcoat/shelf.py` decides which wish gets a piece.

| Constant | Value |
|---|---|
| OPEN_FOR_EACH_CHILD | 5 |
| SIZES_AFTER | 2 |
| DAYS_BEHIND | 30 |
| DAYS_ON_THE_SHELF | 7 |
| TIMES_NOT_FETCHED | 2 |

The file has version 4. The step from version 3 adds an empty list of wishes and the next number. Nothing else changes.

A piece has the new state `set aside`. While it has this state, only the family for which it lies there can take it. `item bring`, `item take`, `item back`, `wish shelf`, `wish withdraw` and `family leave` tidy up first, so nobody has to call `wish tidy` by hand.

In a wish there are the number of the family, the child, kind, size, season, condition and state. There is no name in it. The events have only numbers too.
