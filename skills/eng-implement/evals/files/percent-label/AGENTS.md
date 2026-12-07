# fernleaf-pricing

The price and discount labels of the Fernleaf UI shop. Small Node scripts; the shop's pages import them.

## Commands

Node 24 runs the `.ts` files directly (it strips the types). There is no install step, no `node_modules` and no network.

- One test file: `node --test tests/unit/format.spec.ts`
- All tests: `node --test "tests/**/*.spec.ts"`
- Lint: `node scripts/lint.ts`
- There is no type-check command: types are stripped at run time, never checked. Do not add one.

## Conventions

- No dependencies. Use only what Node ships (`node:test`, `node:assert/strict`). Never add a package or a lockfile.
- TypeScript that can be erased: no `enum`, no `namespace`, no parameter properties.
- Relative imports name the file with its extension: `import { formatPrice } from "./format.ts"`.
- Named exports only; no default export.
- No `console.log` under `app/`.
- Two spaces, no tabs, a final newline. The lint checks these.
- Source lives in `app/`, tests in `tests/<group>/<name>.spec.ts`.
- How a label reads (decimals, signs, rounding) is set in the "Labels" section of `README.md`.
- Commits follow Conventional Commits: `feat(format): ...`. The owner commits; do not commit on their behalf.
