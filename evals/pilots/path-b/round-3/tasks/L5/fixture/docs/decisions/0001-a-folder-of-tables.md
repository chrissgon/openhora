# 0001 A book is a folder of tables

- Status: Accepted
- Date: 14 November 2024

## The question

Version 2 kept everything in one database file. When something was wrong with it, we could not help on the telephone, and the keepers could do nothing at all.

## What we decided

A book is a folder with CSV files, one for each kind of record, and a small `book.json`.

## Why

- Everybody can open it, also in twenty years, also without us.
- Copying a folder is a backup that people understand.
- A keeper has a few thousand rows. No computer notices.

## What follows

- The files are a promise. A column keeps its name and its meaning. A new column goes to the end, and the program reads a file that does not have it yet.
- A repair of the program never rewrites the records of a keeper by itself. If records are wrong because of us, we tell the keeper which ones and how to put them right.
