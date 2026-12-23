# Tools

## `GET /v1/tools`

All tools that are not gone.

```json
{"tools": [
  {"tool": "T-001", "name": "Cordless drill 18 V (A)", "category": "drilling", "owner": "own", "state": "ready", "available": true}
]}
```

## `GET /v1/tools/{tool}`

One of them.

| Field | Means |
|---|---|
| `tool` | the number on the label |
| `name` | what it is called |
| `category` | `drilling`, `sawing`, `sanding`, `painting`, `fixing`, `measuring`, `climbing`, `garden`, `building`, `cleaning`, `moving`, `household`, `cycling`, `large` |
| `owner` | `own` is ours; `vale` belongs to the Vale Machinery Ring and has the late fee of the contract; ours have none |
| `state` | `ready`, `repair` or `gone` |
| `available` | true when it is on the shelf and can be borrowed |

A tool can be `available` and still be kept for somebody who has reserved it. Then borrowing it answers with `tool_is_reserved`.

## What we do not give

The value of a tool, where it stands, and who has it. If a member asks the last question, the answer is the due day.

## How often to ask

The list changes about thirty times on a day on which we are open, and hardly on others. Every five minutes is more than enough. Please do not ask for each tool one by one: the list has everything.
