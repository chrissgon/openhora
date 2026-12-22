# Kestrel Couriers: delivery service

The delivery service of Kestrel Couriers, a same-day parcel courier for shops in the city (kestrelcouriers.example). This repository holds the domain code behind the dispatch screen and the API the drivers' phone app calls. The drivers' app itself lives in another repository.

## Layout

- `courier/deliveries.py`: deliveries, their states and proof of delivery.
- `courier/storage.py`: where documents (today: invoices) are stored.
- `courier/api.py`: the request handlers the drivers' app calls.
- `tests/`: the unit tests.
- `docs/engineering/architecture.md`: how the service is put together.
- `docs/product/specs/`: feature specifications.

## Commands

- Test: `python3 -m unittest discover -s tests -t .`
- Python 3.9, standard library only in this repository; ask before adding a dependency.

## Working rules

- Times are stored in UTC.
- Two developers work on this repository and take tasks one at a time.

## Workbench

- State: `docs/workbench/state.md`
- Docs in git: all
- Checkpoints: milestones
