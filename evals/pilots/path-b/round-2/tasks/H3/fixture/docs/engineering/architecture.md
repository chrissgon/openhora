# Architecture: Kestrel Couriers delivery service

- Status: approved by Dana Whitlock (lead developer), 2026-09-30

## Parts

| Part | Where | What it does |
|------|-------|--------------|
| Domain | `courier/deliveries.py` | A delivery and its states: `assigned`, `picked_up`, `delivered`, `failed`. Marking a delivery delivered records who signed and when. |
| Storage | `courier/storage.py` | Saves and reads documents by key. In production the keys live in the object store bucket `kestrel-docs`; in tests an in-memory store stands in. |
| API handlers | `courier/api.py` | Plain functions that take a decoded request (a dict) and return a response dict. The web layer that decodes HTTP is in the hosting setup, outside this repository. |
| Daily jobs | run by the host's scheduler | One job today: `purge_old_invoices`, which deletes invoices older than 7 years. |
| Drivers' app | other repository | Calls the API handlers. Works offline and sends its queued calls when the network comes back. |

## Data flow of a delivery

1. Dispatch assigns a delivery to a driver (`assigned`).
2. The driver scans the parcel at the shop (`picked_up`).
3. At the door, the driver marks it delivered with the name of the person who signed (`delivered`), or failed with a reason (`failed`).

## Limits

- The drivers' app sends one request body of at most 10 MB; the host refuses anything larger.
- Requests from the drivers' app carry the driver's id, checked by the web layer before a handler runs.
