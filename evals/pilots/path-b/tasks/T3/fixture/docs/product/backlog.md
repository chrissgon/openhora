# Backlog: Crumb & Co. orders

- Owner: product-backlog
- Language: en
- Status: approved
- Updated: 2026-12-15

## Feature: order pricing (`T-ord`)

- Specification: none
- Design: none
- Sources: the decision of 2026-11-20 in docs/workbench/state.md

### Tasks

- T-ord-1: Bug: the 10% wholesale discount is missing from order totals
  Status: todo
  Does: orders of 12 or more loaves are charged the full price.
  Delivers: the decision of 2026-11-20
  Touches: orders/pricing.py
  Depends on: none
  Check: an order of 12 sourdough loaves costs 48.60
  Size: S, because it is one function
  Milestone: M1
