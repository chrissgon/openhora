# How we test

*Paavo Rintala. Short, because it has to be read by people who help for one weekend.*

## Two sorts of tests

1. **As the desk does it** (`tests/test_families.py`, `tests/test_items.py`): call a command on a file of its own, look at the answer. `tests/helpers.py` has what you need. Rules of the service are tested like this. If we change the inside, these tests stay.
2. **The small modules** (`tests/test_parts.py`): sizes, days, labels. Called directly.

## What a new command needs

- One test in which everything goes well.
- One test for each code of error that it can give.
- The first and the last value at which something is still allowed, and the next one, at which it is not. Most of our faults sat there.
- If it depends on days: a test over a closed day. Millgate is closed for three opening days in a row in March 2026, and that is a gift for tests.
- A look at the file afterwards, if the command may only change some things.
- That an older data file still works.

## What we do not test

- The sentences of error messages. They are for people, and people improve them.
- The page at the desk. Greta tries it by hand, with a list.

## Running them

    python3 -m unittest discover -s tests -t .

They take less than a second. If one of yours takes longer, it is doing something that it should not.
