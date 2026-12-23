# 0016 Version numbers

- Status: Accepted
- Date: 23 July 2026

## The question

Tobiah counted differently from Rasmus, and for two days there were two versions 3.3.

## What we decided

Three numbers.

- The **first** goes up when a book has to be taken over into a new form.
- The **second** goes up when something new is there or when a rule has changed.
- The **third** goes up when we have only repaired mistakes.

The number stands in `skepwise/__init__.py` and on top of `docs/changelog.md`, and in both places it is the same.

## What follows

- Repairs do not wait for something new. They come as a version of their own.
- A version with repairs contains nothing new, also no small thing that was nearly ready.
