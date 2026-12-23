# Plan: three rooms with one file

*Paavo, August 2025. Finished on 28 September 2025. Kept as an example of how a list should look.*

What it does stands in `docs/decisions/0002-one-file.md`. The requirements had the letter Z at that time.

### T1: Each family has a room

- Covers: Z-01
- Needs: nothing
- Slice: 1
- Days: 1
- Done when: an old data file opens, and every family in it belongs to Millgate

### T2: Rooms with their days

- Covers: Z-02, Z-03
- Needs: T1
- Slice: 1
- Days: 1.5
- Done when: `room list` shows the three rooms with their hours

### T3: A piece belongs to a room

- Covers: Z-04
- Needs: T2
- Slice: 1
- Days: 1
- Done when: a piece that comes in at Quayside does not hang in the list of Millgate

### T4: The list of a room

- Covers: Z-05
- Needs: T3
- Slice: 1
- Days: 1
- Done when: the desk finds a piece by kind and size within ten seconds

### T5: Closed days

- Covers: Z-06
- Needs: T2
- Slice: 2
- Days: 0.5
- Done when: the next open day after Christmas is right for each room

### T6: The month for each room

- Covers: Z-07
- Needs: T3
- Slice: 2
- Days: 1.5
- Done when: the three monthly sums together are the sum of the association

### T7: What has hung there for too long

- Covers: Z-08
- Needs: T4
- Slice: 2
- Days: 0.5
- Done when: the list for the charity shop shows what has hung there for more than 120 days

## What we learned

- Z-04 and Z-05 were one task at first, with four days. After six evenings nobody knew whether it was finished. Two tasks, and it was done in a week.
- T5 could have come earlier. Nobody had written down what needs what. Now we write it down beforehand.
- Z-09 (the van) was in the list until the end, although it had fallen away in July. Somebody began to build it.
