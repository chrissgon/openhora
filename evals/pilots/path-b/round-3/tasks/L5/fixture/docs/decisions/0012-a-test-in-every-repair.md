# 0012 A test in every repair

- Status: Accepted
- Date: 3 July 2025

## The question

The label with the wrong month was repaired twice in one year.

## What we decided

Every mistake that a customer reports and that we repair gets a test. The test fails before the repair and passes afterwards. The number of the report stands in the name of the test or in its description, so that one can find out years later why it is there.

## What follows

- A report that is no mistake gets no change in the program. If somebody could take the behaviour for a mistake again, a test that holds it is welcome.
- If an old test says something else than the rule, the test is wrong. Change it, and say so.
