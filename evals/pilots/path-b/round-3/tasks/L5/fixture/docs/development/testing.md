# Tests

    python3 -m unittest discover -s tests -t .

They need a second.

## Where a test belongs

A file for each module. `tests/helper.py` has a small book in memory: three hives in two apiaries, a fixed day, and `self.refused(code, call, ...)`.

## The numbers

Take them from the example on the rule's page. If the test says 15 July and the page says 15 July, everybody can see that they belong together. If they differ, one of them is wrong, and according to `AGENTS.md` it is the test.

## A report

The number of the report is in the name of the test or in its description (decision 0012):

    def test_r187_best_before_counts_from_the_harvest(self):

One test for each report that led to a repair. If two people reported the same mistake, one test may name both.

## Edges

Most of our mistakes were a day or a comma. So:

- the last day on which something is not possible, and the first on which it is;
- the day on which a hive is moved, and the day after;
- the first of a month, the first of January;
- a closed hive;
- records in the wrong order;
- a comma.

## What we do not test

The words of the messages. The screens have their own, in `config/sentences.json`; a test looks whether each code has one.
