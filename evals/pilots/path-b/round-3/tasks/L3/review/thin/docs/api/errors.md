# Codes

When something does not work, the answer has a status and this body:

```json
{"error": "tool_not_available", "message": "T-001 is not on the shelf", "tool": "T-001"}
```

`error` is a code from this page. `message` is for a log and may change. The other fields are details.

| Status | Means |
|---|---|
| 400 | the request makes no sense |
| 404 | there is no such tool, member, loan or path |
| 405 | the path does not know this method |
| 409 | a rule says no |

## Codes that we send

| Code | Status | When | Details |
|---|---|---|---|
| `bad_request` | 400 | a field is missing, or the body is not JSON | |
| `bad_date` | 400 | a day that does not exist | |
| `no_such_tool`, `no_such_member`, `no_such_loan`, `no_such_path` | 404 | as they say | the number |
| `membership_ended` | 409 | the contribution is not paid | `paid_until` |
| `tool_late` | 409 | one of our tools at the home of the member is more than two days late and has to come back first | `loan` |
| `paused` | 409 | the member has a pause because a tool came back late | `paused_until`, the last day of it |
| `damage_due` | 409 | more than 2500 cents for damage are open | `damage_due_cents` |
| `too_many_tools` | 409 | the member has as many tools as allowed | `allowed` |
| `tool_not_available` | 409 | the tool is out or in repair | `tool` |
| `tool_is_reserved` | 409 | the tool is kept for another member, or somebody waits for it | `tool` |
| `renewed_before` | 409 | a loan can be renewed once | `loan` |
| `too_late_to_renew` | 409 | the due day has passed | `loan` |
| `loan_is_closed` | 409 | the tool is back already | `loan` |
| `tool_is_here` | 409 | no reservation for a tool on the shelf | `tool` |
| `reserved_before` | 409 | the member waits already | `tool` |

## No longer sent

These codes were part of version 1. We do not send them any more, and we shall never use them for something else.

| Code | Last sent | Why |
|---|---|---|
| `deposit_missing` | never outside of tests | there were no deposits any more when the interface began |
| `too_far_ahead` | 31 May 2024 | reservations for a day were given up |
| `fees_due` | 28 February 2027 | there are no late fees for our own tools any more, and open ones stop nobody |

## Your sentences

The app makes its own sentences from the codes. Please do not show `message`. If you meet a code that you do not know, show: "It does not work at the moment. Please ask the desk."
