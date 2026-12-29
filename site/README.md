# The public website

Static files, no build step for the pages. Beside the pages: `robots.txt`, `sitemap.xml` and `llms.txt`. `netlify.toml` (repository root) publishes this folder. The one generated part is `site/demo/`, the demo
of the Interface page: the deploy builds it from `interface/` with `python3 scripts/build_demo.py --out site/demo`, and it is git-ignored.

## Look at it

    python3 scripts/build_demo.py --out site/demo --replace
    python3 -m http.server 8813 --directory site

`/proof` works on Netlify because it serves `proof.html`; a plain static server needs `/proof.html`.

## Publishing

Netlify serves openhora.dev today (`netlify.toml`). The site is moving to Cloudflare; until the domain has moved, both are set up here and `scripts/tests/test_build_site.py` checks that they send the same headers on every path.

At Cloudflare the site is a Worker with static files and no program (`wrangler.jsonc`, `cloudflare/_headers`). It is built on Cloudflare's side from `main`; there is no secret in this repository and no workflow. These are the settings of the project `openhora` there, and they live only in its dashboard:

- Repository: this one alone. Production branch: `main`. Builds for other branches: off.
- Build command: `python3 scripts/build_site.py --out site-dist --replace`
- Deploy command: `npx --yes wrangler@4.177.0 deploy`
- Include paths: `site/*, interface/*, scripts/build_site.py, scripts/build_demo.py, cloudflare/*, wrangler.jsonc`
- Exclude paths: `site/tests/*, site/tools/*, site/README.md`

A change to the version of the tool is made in both places. `build_site.py` leaves out what is for contributors (the tests, the tools, this file, the source of the styles), which Netlify serves today, and refuses a new kind of file until somebody says whether it is public.

    python3 scripts/build_site.py --out site-dist --replace                                        # what is published
    npx --yes wrangler@4.177.0 dev --local                                                          # serve it here, with the headers, the redirects and the 404 page
    python3 scripts/compare_sites.py --old https://openhora.dev --new https://<test address>        # path by path: status, type and headers

## The facts are generated

Every number, date, model list and band the pages state sits in a block between `<!-- facts:begin <name> -->` and `<!-- facts:end <name> -->`. Nothing
inside a block is edited by hand. The blocks are written from the two sources of the published bands and from counts of this checkout:

    python3 site/tools/build_proof_json.py       # docs/inventory.md and evals/eval-gate.json -> assets/data/proof.json
    python3 site/tools/build_facts.py --write    # proof.json and tools/count_facts.py -> every block of every page

Run both, in this order, in the pull request that regenerates `docs/inventory.md` (`python3 evals/eval_status.py inventory --write`), and whenever a skill,
agent, adapter, flow or pack is added or removed (the counts of the home page). `python3 site/tools/build_facts.py --check` and
`python3 site/tools/build_proof_json.py --check` say what is stale; `scripts/tests/test_site_facts.py` runs both in CI, so the `tests` check fails when the
inventory or the gate file changes and the site is not rebuilt. The pages stay static HTML: no script is needed to read the numbers. The dial and the
figures of the home page draw one ring and one figure for each lab model of the gate file, in its order, however many there are, and `assets/js/proof.js`
draws a row for each of them.

## The Docs page is generated

`docs.html` shows the settings guide, `docs/project-settings.md`. Everything between `<!-- docs:begin project-settings -->` and `<!-- docs:end project-settings -->` is written by a tool and never edited by hand; the rest of the page (head, menu, footer) is by hand. After any change of the guide:

    python3 site/tools/build_docs.py --write

`--check` says whether the page is behind the guide, and `scripts/tests/test_site_docs.py` runs it in CI, so the `tests` check fails when the guide changes and the page does not. A relative link of the guide becomes a link to that file on `main`; a link to a file that is not in the checkout is refused. The tool renders the Markdown the guide uses and refuses, with the line number, what it knows it would render wrong (a quote, an image, italic, a rule, an autolink, a backslash escape, a list marked `1)`); HTML in the guide is shown as text.

## Search engines and language models

`robots.txt` lets every crawler in and names `sitemap.xml`, which lists the canonical URL of each of the seven pages (not `/demo/`, not the 404 page). Home carries one JSON-LD block (`WebSite` and `SoftwareSourceCode`) that states only what the page states. `/demo/` is kept out of search results by the header `X-Robots-Tag: noindex` in `netlify.toml`, not by `robots.txt`: a crawler that may not fetch a page cannot read its noindex. `llms.txt` (the llmstxt.org format) is written by hand and only quotes the pages. A page's link carries its title and its meta description, and a differentiator's link carries its heading on Home. Every other text is a sentence of a page, and never a figure from a facts block. `site/tests/website.test.mjs` fails when a page it quotes changes, and `tools/check_links.py` checks its GitHub links. A new page is added to the menu and the footer of every page (the nav list of each `*.html`), to `sitemap.xml`, to `llms.txt`, to `PAGES` of `tools/build_css.py` and to `PAGES` and `ROUTES` in the test. Verifying the domain in Search Console and submitting the sitemap are done by the maintainer, outside the repository.

## Check it

    node --test site/tests/website.test.mjs

Needs Node 24, Python 3 and Chromium or Chrome (set `CHROMIUM` to its path when it is not at `/usr/bin/chromium` or the macOS Chrome path). Nothing is
installed. The tests build the demo into a temporary folder, serve the site and that demo with the headers of `netlify.toml`, and run the pages at
1280 and 375 px in light and dark. `.github/workflows/site.yml` runs them, with pinned versions, on a pull request that changes the site and every day; it is not a required check.

Other tools: `python3 site/tools/check_links.py` lists the GitHub links of the pages and of `llms.txt` that point at a missing path; `python3 site/tools/build_css.py` rebuilds the
per-page stylesheets from `assets/css/src/site.css`; `python3 site/tools/build_proof_json.py` rebuilds `assets/data/proof.json` from the band and model tables of
`docs/inventory.md`; `python3 site/tools/count_facts.py` counts the facts the pages state (skills, guard assertions, skills that carry the external-content line).
