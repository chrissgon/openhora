# Skepwise

A skep is a beehive made of straw. People have looked into them for a thousand years and forgotten afterwards what they had seen. Skepwise is for the part afterwards.

It keeps, for each hive: where it stood, which queen it had, what somebody saw, what it was given, which medicine it got, how many mites fell, how much honey came out, and what it weighs. It reminds the keeper of what is due, prints labels, and writes the register that the inspector asks for.

This repository has the program with its command line and everything that we write about it. The screens for the telephone are in another repository; they call these commands and show the answers.

## Start

    python3 -m skepwise --book /tmp/book init "Oda Lund"
    python3 -m skepwise --book /tmp/book apiary add "Orchard wall" --place Dunmarrow
    python3 -m skepwise --book /tmp/book hive add Red A-001
    python3 -m skepwise --book /tmp/book inspect H-001 --queen --brood 6 --food 8

`--book` is the folder with the records, `--today` pretends that it is another day. All commands are in `docs/development/commands.md`.

## Who is who

| Person | Does |
|---|---|
| Elsbeth Raine | the product: decides what it does, keeps 20 hives |
| Tobiah Crewe | the program |
| Nuala Finch | support: reads and answers what customers write |
| Rasmus Iden | help pages, the changelog; helps with support in summer |

## The year

Beekeepers have no weekends from April to July, and neither have we. A version that changes how something works comes out in winter. What is wrong is repaired when it is found.
