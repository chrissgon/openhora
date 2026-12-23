# How the program came to be

*Paavo Rintala. For whoever wonders why something is the way it is.*

## Spring 2023: a sheet of paper

Millgate opened with a table on paper: name, brought, taken. After five weeks nobody could work out any more how many buttons somebody had. Fenna asked whether I could "do something with a computer, but something small".

## April 2023: the first version

One evening, 90 lines. Families, pieces, and a ledger in which each line stands for itself. The balance has been a sum since the first day. At that time I thought that was elegant. Today I know that it has saved us four times.

One file, because one file can be copied, looked at and put on a stick. I have been asked every year since then whether we need "a real database". We have 640 families. No.

## Autumn 2023: the field for remarks

Somebody wanted a field for remarks, I built it in ten minutes. It took half a year until somebody read what stood in it. Since then I ask with each new field: *who will be hurt by this one day?* Sunita asks it as well. She is quicker.

## June 2024: events, and a damaged Sunday

I wanted to know what came and went in a month, and wrote a list of events. In doing so I changed the file by hand, with a small program that I ran once. On the laptop at Millgate the old version was still running. It read the new file, did not know the list, and saved it without it. Eleven pieces were gone.

Since then: a version in the file, a step for each change, and an old program refuses a new file. I have not run anything by hand since.

## August 2025: three rooms

Each family got a room, each piece got a room, and the days on which a room is open came into the program. I had thought of the days as something for the notice on the door. By now the closed days, the sums and the notices are built on them, and I am glad that they stand in one place.

## What I would do differently

- `items.py` calls the ledger. It should be somebody else who brings the two together.
- I would write the day into each command from the beginning. In the first version the program looked at the clock, and one could not test anything that happens "after 14 days".
- Fewer states and more events. But the desk thinks in states: it hangs there, or it is gone.

## What I am proud of

That one can explain the whole thing in an evening. If that is ever no longer the case, please throw something out.
