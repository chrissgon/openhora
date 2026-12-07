# Inputs the router plans first

When the skill you route to needs a document that does not exist, and another installed skill writes it, the routing block carries a `Plan:` line (step 5). This table says which inputs count. Only a row below is planned; an input of a skill that has no row here is reported as missing and nothing more.

| Skill | Needed input | Not planned when |
|-------|--------------|------------------|
| biz-gtm | docs/business/icp.md | — |
| mkt-social-copy | docs/brand/voice.md | — |
| mkt-engage | docs/brand/voice.md | the request sets up, renews or pauses automatic replies (procedure A), or the run is a runtime task |
| product-roadmap | docs/product/prd.md | the request edits an existing docs/product/roadmap.md |

The owner of the input is not repeated here: it is the row of [owners.md](owners.md) for that path.
