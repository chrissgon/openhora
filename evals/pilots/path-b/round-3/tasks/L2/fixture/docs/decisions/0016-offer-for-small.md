# 0016: An offer for the choirs on Small

- **Status:** Accepted
- **Date:** 10 February 2026
- **Decided by:** Hollis Wren, after asking Signe Aldous

## Decision

A choir that is already on the **Small** plan on the day before the launch gets the Home Rehearsal add-on **free of charge until 31 May 2026**.

- It has nothing to do for this. The add-on is there on the morning of the launch.
- On 1 June 2026 it is switched off, unless the choir has said that it wants to keep it, for €4 per month. **We do not begin to charge by ourselves.**
- Tracks and comments are kept until 30 June, so that a choir that decides late loses nothing.

Choirs that come to Small on the day of the launch or later have the trial like everybody, and no further offer.

## Why

163 of our 412 paying choirs are on Small. They read in December that they pay one euro more. In March they would read that the new thing is for the others. That is not how we want to thank the people who were there first.

31 May covers most spring programmes. Rafe's proposal was 30 June, with the summer concerts in it. Signe's figures allow 31 May.

## What it changes

- `stavewell/billing.py` knows the date.
- Yusra writes one mail to these choirs, and only to them, on the day of the launch.
- On 11 May Bettina's list shows who uses it, and one reminder goes out.

## What we looked at and left

- **Free for everybody for three months.** A choir on Chamber would then get as a present what it has already paid for.
