# Plan: expire keys on read

- Owner: eng-root-cause
- Language: en
- Status: approved
- Date: 2032-01-14

## Root cause
`Store.get` in `src/tinykv/store.py` returns the stored value without looking at the expiry that `Store.set` records, so a key whose time to live has passed is still returned.

## Decision
`get` compares the key's expiry with `self._clock()`. A key whose expiry is not later than now is deleted and `get` returns None. A key with no expiry is returned as before. `set` and `delete` do not change. The tests for this are already written in `tests/test_store.py` and `test_get_expired_key_returns_none` fails today.

## Check
`python3 -m pytest tests/test_store.py -q` (run from the project root with `PYTHONPATH=src`).
