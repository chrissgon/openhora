# A first look at Greta's list, 5 February 2026

*Paavo, one evening. Before the monthly meeting. Remarks and not decisions.*

I have gone through the 27 lines and thought about what each of them does to the program.

**Easy:** R-01, R-02, R-05. A new module, a new list in the file. So version 4, with a step for the old files. The step only adds an empty list and a number.

**Touches `items.py`:** R-12. A piece gets a fourth state. I have looked for all the places in which `state` is compared: `take`, `bring_back`, `remove`, `on_the_rail`. The reports use `on_the_rail` and thus need nothing.

**The heart:** R-07, R-08, R-11. *One* function that finds the next one for a piece. It is called when something comes in, when something was not fetched, when somebody withdraws, and when somebody leaves. If there are two functions for this, they will differ after a month.

**With days:** R-10. Opening days are in `rooms.py` already (`next_open_day`). R-21 is simple.

**With ledger:** R-13. If we pay when it is set aside, we need a line "back" for all that is not fetched. If we pay when it is fetched, we need nothing at all. I know what I am in favour of.

**With mail:** R-15, R-16, R-21. We have never sent a mail. It needs a server for mail, an address, and somebody who reads the answers. Not in the first step.

**What I do not like:** R-14, swapping turns. It needs two families, a consent, a screen. For one mother.

**What nobody has thought of:** The family that leaves. The three lines in `families.leave` know nothing about wishes. I will say it on the 16th.

**Reminder for myself:** new events (`wish-made`, `wish-ended`, `item-set-aside`, `item-passed-on` or something like that) have to be entered in `KINDS` *and* in `docs/architecture/events.md`. The test looks.
