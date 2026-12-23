# How we write help pages

## Who reads them

Somebody who stands in a garden with one free hand. Or somebody who is annoyed, late in the evening. Nobody reads a page from the beginning to the end.

## A page

- The title says what somebody wants to do, or the question as they ask it.
- First the command or the button, then the explanation.
- The most frequent case first. Exceptions have a heading of their own.
- One example with numbers for everything that is calculated. **The numbers are those of the rule's page** in `docs/product/`, so that they can be compared. If you work out your own, ask somebody to do it again.
- What the program does not do and why, if people ask for it often.

## What does not belong on it

- How it is built.
- What will come later.
- What it did in an older version. For this there is the changelog.
- **A way around a mistake that is repaired.** While the mistake is there, the page may tell it. Afterwards it does harm: people who read it do the same thing twice.

## Pages that hang together

The same number often stands on more than one page: on the page itself, on that with the questions, on that of a month, in the course. If you change one, search all of `docs/help/` and `docs/course/` for the number and for the word.

## Before it goes out

Read it aloud. If you have to breathe in the middle of a sentence, make two.
