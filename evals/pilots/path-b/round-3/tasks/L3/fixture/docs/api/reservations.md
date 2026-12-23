# Reservations

## `POST /v1/reservations`

Puts a member in the queue for a tool that is out. Body: `{"member": "M-003", "tool": "T-001"}`.

```json
{"member": "M-003", "tool": "T-001", "place": 1}
```

`place` is the place in the queue; 1 is the next one.

| Code | When |
|---|---|
| `tool_is_here` | the tool is on the shelf: borrow it |
| `reserved_before` | the member waits for it already |

Everybody can reserve who has a number, also a member who cannot borrow at the moment.

## How long a tool is kept

Three days after it came back. Then the next in the queue has three days. The interface has no field for this day, because it depends on when the desk was open; the message of the desk names it.

## Cancelling

At the desk. It has been asked for by the platform, and it is on our list.

## Example

1. The jigsaw is with M-010 until the 17th.
2. M-003 reserves and gets `place` 1. M-008 reserves and gets `place` 2.
3. M-010 tries to renew and gets `tool_is_reserved`.
4. The jigsaw comes back on the 16th. M-008 tries to borrow it and gets `tool_is_reserved`.
5. M-003 does not come. From the 20th M-008 can borrow it.
