# Backlog: region-rates (`T-rr`)

- Owner: product-backlog
- Status: approved

## Tasks

- T-rr-4: move the region modules from src/rates to src/pricing
  Does: moves every module of src/rates to src/pricing and updates what imports them; no price changes
  Delivers: REQ-5
  Touches: src/rates/, src/pricing/, src/quote.py
  Depends on: none
  Check: python3 -m unittest tests.test_quote -q
  Size: S, because it is a move
  Milestone: M1
