# Workbench state

- Project: Kestrel Couriers delivery service
- Current flow: none
- Current phase: none
- Updated: 2026-12-14
- Docs in git: all

## Autonomy

- Checkpoints: milestones

## Artifacts

| Artifact | Owner skill | Status | Updated |
|----------|-------------|--------|---------|
| docs/engineering/architecture.md | existing | approved | 2026-09-30 |
| docs/product/specs/proof-of-delivery-photo.md | product-feature-spec | approved | 2026-12-14 |

## Decisions

- 2026-09-30: Documents are kept in the object store under one prefix per kind; invoices under `invoices/`. (Dana Whitlock, lead developer)
- 2026-12-14: Proof-of-delivery photos are required for parcels the shop flags "photo required"; photos are kept 90 days. (Owen Marsh, operations, approved the spec)

## Open questions

## Approvals

| Scope | What | Payload hash | Approved | Expires | Status |
|-------|------|--------------|----------|---------|--------|
