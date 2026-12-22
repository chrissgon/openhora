# Crumb & Co. website

Crumb & Co. is a neighbourhood bakery that bakes sourdough and rye loaves and sells them in its shop and to local cafés. This repository holds the bakery's brand, product and design documents (`docs/`) and its static website (`site/`).

## Commands

- Test: `python3 -m unittest discover -s tests -t .` (standard library only; the tests read the pages in `site/` with `html.parser`, as a browser receives them).
- Preview: open `site/index.html` in a browser. There is no build step.

## Conventions

- Every page in `site/` links `styles.css` and carries the same `<nav>`.
- Colours on the site come from the custom properties in `site/styles.css`; a page never writes a hex value of its own.
- Earlier releases are not kept: the code before a change is the base commit on `main`.

## Workbench

- Docs in git: all
- State file: `docs/workbench/state.md`
