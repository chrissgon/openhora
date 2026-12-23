# 0020 Numbers live in one file

- Status: Accepted
- Date: 19 February 2026

## The question

When we raised the price of a bench in 2025, the receipt said 3 euros, the sign on the wall 2 euros 50, and the program calculated with 2 euros 50 for two weeks.

## What we decided

A number that is a rule of the council stands in `config/library.json`. The program reads it there. Messages, receipts, signs and the interface get it from the program. No number of this kind is written in the code or typed in a template.

When a rule ends, its numbers leave the file. A number that is still there will be used by somebody.

## What follows

- The papers in `docs/` say the numbers in words. Nobody fills them in automatically, so whoever changes the file changes the papers too. `docs/policy/README.md` has the list.
- A test looks at the numbers that people see, and not at the file.
