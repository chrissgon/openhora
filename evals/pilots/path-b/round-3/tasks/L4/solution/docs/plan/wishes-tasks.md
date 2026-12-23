# Plan: wishes

*After `docs/how-we-plan.md`. What needs what stands in `docs/notes/2026-02-12-what-needs-what.md`, the slices in `docs/notes/2026-02-18-slices.md`. R-09, R-14, R-17 and R-27 have fallen away and are not in here.*

First slice: 11 days of the 12 that we have.

### T1: A piece can lie on the shelf

- Covers: R-12
- Needs: nothing
- Slice: 1
- Days: 1
- Done when: a piece that is set aside is not in the list of the room, and another family is refused with `set-aside`

### T2: Leaving a wish

- Covers: R-01, R-02, R-28
- Needs: nothing
- Slice: 1
- Days: 2
- Done when: `wish add` gives a number, refuses shoes and costumes, and a file of version 3 can still be opened

### T3: How many and how large

- Covers: R-03, R-04
- Needs: T2
- Slice: 1
- Days: 1
- Done when: the sixth open wish of a child and a size three steps ahead are refused

### T4: Seeing one's wishes

- Covers: R-05
- Needs: T2
- Slice: 1
- Days: 0.5
- Done when: `wish list` shows each wish with its state, and no place

### T5: A piece finds its wish

- Covers: R-07, R-08
- Needs: T1, T2
- Slice: 1
- Days: 2
- Done when: `item bring` names the family that has waited longest, and one that had something 13 days ago comes after the others

### T6: The last day

- Covers: R-10
- Needs: T5
- Slice: 1
- Days: 0.5
- Done when: a piece set aside at Millgate on 7 March 2026 is kept until 21 March 2026

### T7: Passing on

- Covers: R-11
- Needs: T6
- Slice: 1
- Days: 1.5
- Done when: `wish tidy` gives a piece to the next wish, and a wish is closed after the second time

### T8: Withdrawing, and a family that leaves

- Covers: R-06, R-29
- Needs: T7
- Slice: 1
- Days: 1
- Done when: in both cases the piece on the shelf goes to the next one, and no wish of the family that left is in the file

### T9: Fetching and paying

- Covers: R-13
- Needs: T5
- Slice: 1
- Days: 0.5
- Done when: the balance changes with `item take` and not before

### T10: The shelf for the team, and the page of help

- Covers: R-19
- Needs: T6
- Slice: 1
- Days: 1
- Done when: `wish shelf` shows the piece with the earliest last day on top and no names, and Idris has tried out the page of help for the desk

### T11: Slips for the shelf

- Covers: R-18
- Needs: T10
- Slice: 2
- Days: 1
- Done when: the small printer prints family number, piece and last day

### T12: Taking something off by hand

- Covers: R-20
- Needs: T7, T10
- Slice: 2
- Days: 1
- Done when: the team can take a piece off the shelf with one of three reasons, and it goes to the next wish

### T13: Everything at the desk

- Covers: R-26
- Needs: T2
- Slice: 2
- Days: 1
- Done when: somebody without a mail address has left a wish, looked at it and withdrawn it at the desk in Fenlow

### T14: The mail in the evening

- Covers: R-15
- Needs: T5
- Slice: 2
- Days: 3
- Done when: a family with two pieces on the shelf gets one mail at 18:00 that names both

### T15: The reminder

- Covers: R-16
- Needs: T6, T14
- Slice: 2
- Days: 1
- Done when: a mail goes out in the morning of the last day, and none if the piece has been fetched

### T16: Half a year

- Covers: R-21
- Needs: T14
- Slice: 2
- Days: 1.5
- Done when: a wish ends six months after it was made, unless the family has kept it, and the question went out two weeks before

### T17: What has come of it

- Covers: R-23
- Needs: T5
- Slice: 3
- Days: 2
- Done when: the sums by room and size show "fewer than 5" for small numbers

### T18: What is wished for most

- Covers: R-24
- Needs: T17
- Slice: 3
- Days: 1
- Done when: the notice for the board names three sizes and no family

### T19: Proposals when a child has grown

- Covers: R-22
- Needs: T3
- Slice: 3
- Days: 1.5
- Done when: after "Has grown" the page proposes the kinds that the child had wished for

### T20: More than one room

- Covers: R-25
- Needs: T5, T10
- Slice: 3
- Days: 2.5
- Done when: a wish for Millgate and Quayside finds a piece in either of the two, and only one
