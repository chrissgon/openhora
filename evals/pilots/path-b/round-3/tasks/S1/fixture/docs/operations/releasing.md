# Releasing

Teodor puts a new version on the tablet before the hall opens. It takes ten minutes. This page is the list he goes through.

## The number

Three numbers, `hall/__init__.py`:

- the first one changes when the store of the old version can no longer be read (it has never happened since 2.0);
- the second one changes when customers or the desk get something new; the last one starts at 0 again;
- the third one changes when something was put right.

`python3 -m hall version` prints it. The note in `docs/releases/` names the same number.

## The note

One file for each second number, such as `docs/releases/2.6.md`. Corrections are added to it at the end. It is read by the desk,
by Perrin for the tablet and by Hanne. It says, in this order or another:

1. what is new, in words the desk uses;
2. from which day customers notice it, with the date;
3. new commands, options and fields, by name, for the tablet;
4. what happens to rentals and bookings that exist already;
5. what is new in the files for the bookkeeper.

It is not a place for how we built it.

## Before

- All tests pass.
- The product page, the help page and the code say the same numbers. Read them next to each other.
- The store is not rewritten. A record of an older version is read as it is.
- Copy the store of the evening before to the spare tablet.

## After

- Make a quote and cancel it.
- Print a receipt of last month and compare it with the paper.
- Tell the shift what is new. Do not rely on the note.

## Going back

Put the version of yesterday on the tablet again and the store of last night. Then type in what was written since. This
happened once, with 2.3.
