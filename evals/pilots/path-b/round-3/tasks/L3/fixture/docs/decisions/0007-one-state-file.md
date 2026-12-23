# 0007 One state file

- Status: Accepted
- Date: 17 September 2020

## The question

The spreadsheet of the desk had been open on two computers at the same time, and one Saturday of loans was gone. Piet offered to write a small program.

## What we decided

The state of the library is one JSON file on the computer of the desk. One program reads and writes it, one command at a time. Every evening a copy goes to the computer of the school.

- 200 tools and 500 loans a year fit into a file that a person can read. When something is strange, Piet opens it with an editor and looks.
- A database would be better at things that we do not do.
- The file is written beside the old one and then takes its place. A power cut costs one command and not one day.

## What follows

- What happened stays in the file: loans, charges and payments are never removed. A mistake is corrected by a new line.
- The program must be able to read a file that was written by an older version. A field that is not there has the meaning it had before the field existed. Nobody converts a file by hand.
