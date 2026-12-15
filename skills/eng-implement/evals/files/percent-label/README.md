# fernleaf-pricing

The label functions of the Fernleaf UI shop: `app/format.ts`.

## Labels

- A price is written from a whole number of cents with a dot and two decimals: `1250` is `12.50`.
- A percentage is written from a ratio: `0.5` is `50 %`. It is a whole number, rounded to the nearest, halves up, followed by a space and the percent sign.
- A ratio above zero that would round to `0 %` is written `<1 %`, never `0 %`. A ratio of exactly zero is `0 %`.
- Every label is plain text; no currency symbol and no thousands separator.
