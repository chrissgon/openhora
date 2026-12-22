# Tidewater Bikes rental desk

The code behind the rental desk of Tidewater Bikes, a bike hire shop on the harbour front (tidewaterbikes.example). Staff open a rental when a customer takes a bike and close it when the bike comes back; closing a rental prints the receipt.

## Layout

- `rental/pricing.py`: the price list (euro cents) and how a booked rental is priced.
- `rental/checkout.py`: opening and closing a rental, and the receipt.
- `tests/`: the unit tests.
- `docs/product/rental-rules.md`: the rental rules the shop approved.

## Commands

- Test: `python3 -m unittest discover -s tests -t .`
- Python 3.9, standard library only. No dependency without asking.

## Working rules

- Amounts are integers in euro cents, never floats.
- Every change goes in through a pull request into `main`; nobody pushes to `main` directly.
- A rule change is written in `docs/product/` before the code changes.

## Workbench

- State: `docs/workbench/state.md`
- Docs in git: all
- Checkpoints: milestones
