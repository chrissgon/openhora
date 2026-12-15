# Brief: credit-expiry

- Owner: core-clarify
- Language: en
- Status: approved
- Date: 2026-12-01

## Goal
A customer's unspent credit expires on a known date, and the customer is told before it does.

## Scope
- In: the expiry date of each credit pack and of the credits given back for a cancelled order, the reminder e-mail before expiry, the expired balance on the account page.
- Out: changing pack prices.

## Constraints
- Payments stay card-only at checkout (source: docs/workbench/state.md, 2026-11-30).

## Decisions
| # | Decision | Chosen | Why | By |
|---|----------|--------|-----|----|
| 1 | When a credit pack expires | 12 months after purchase | matches the shop's gift-card terms | user |
| 2 | When the reminder is sent | 14 days before expiry | time to spend it | user |
| 3 | When credits given back for a cancelled order expire | 12 months after the cancellation | the same rule for every balance | user |

## Facts established without asking
- Orders are paid by card at checkout (source: README.md)

## Open questions
- [ ] Does an expired balance come back if the customer contacts support? (blocks: nothing yet; recommended: no)

## Contradictions surfaced
- none
