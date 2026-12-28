# Backlog: tally (`T-ta`)

- Owner: product-backlog
- Status: approved

## Tasks

- T-ta-2: count the refunds of a statement
  Does: adds `refunds(amounts)` to src/report.py, which returns how many amounts are below zero
  Delivers: REQ-2
  Touches: src/report.py, tests/test_report.py
  Depends on: none
  Check: python3 -m unittest tests.test_report -q
  Size: S, because one function
  Milestone: M1
