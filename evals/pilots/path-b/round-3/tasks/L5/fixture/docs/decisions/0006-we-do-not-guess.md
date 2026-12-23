# 0006 We do not guess

- Status: Accepted
- Date: 30 January 2025

## The question

A file says `1.250`. Is that one and a quarter, or one thousand two hundred and fifty? A date says 05/06. May or June? A medicine is called "thymol stuff".

## What we decided

If something can only be read in one way under our rules, we read it. If it can be read in two ways, we refuse it and say why.

Our rules for numbers are in `docs/product/import.md`: one point or one comma is the decimal sign, always. So `1.250` is one and a quarter. Two signs in one number are refused.

## Why

A wrong number that nobody notices is worse than a missing one. A missing one is noticed on the same evening.
