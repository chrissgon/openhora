# Counting the shelves

Twice a year, in the first week of February and of August, we count everything. It takes six people one day. This page is the plan.

## The evening before

- Close the web shop at six with the switch, and leave it closed until the counting is done.
- Book every delivery that is in the back room. A box that is not booked and is counted gives a difference; there is always one.
- Print the list: `python3 -m shop product find`. It has everything that is on sale.

## The day

1. Two people per shelf. One counts aloud, one writes. After an hour they change.
2. Only closed boxes on the shelf count. The open shelf (the seventy games people may play) does not: those games were booked out when they were opened.
3. Do not look at what the application says before you have written down your own number. If you know that it should be six, you will find six.
4. Type the numbers: `python3 -m shop stock count TD-0001 7 --by joost`.
5. If a difference is larger than five, a manager looks at the shelf and types it.

## What the differences told us

| Count | Pieces | Difference | What it was |
|---|---|---|---|
| February 2025 | 1,212 | 31 missing | eleven parked orders, a box behind the heater |
| August 2025 | 1,344 | 9 missing | dice sets, open packets |
| February 2026 | 1,391 | 6 too many | returns that were put back and also typed as a delivery |
| August 2026 | 1,460 | 4 missing | pocket games, near the door |

Four pocket games in half a year is nothing to be angry about. They now stand on the shelf beside the counter.

## Afterwards

- Soup. The restaurant in the Ropewalk knows about it.
- Bram gets last night's copy of the database back on another computer (`backups.md`), since everybody is here anyway.
- Nadia gets the value of the shelves: pieces times what we paid. The application does not know what we paid. She has that in her program.
