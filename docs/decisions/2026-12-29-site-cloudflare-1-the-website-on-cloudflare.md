## 2026-12-29: the public website can be published by Cloudflare too (SITE-CLOUDFLARE-1)

Netlify's free plan counts each publication, and the main branch changes far more often than that plan allows. The maintainer decided to move the website to Cloudflare.

**Decision.** The site is a Worker with static files and no program, built by Cloudflare from `main` (Workers Builds). Its documentation sends a new static site to Workers, not to Pages. The free plan counts minutes of building and not publications, the behaviour of addresses and of the not-found page is written in the repository (`wrangler.jsonc`), and Pages adds a header that Netlify does not send. No secret and no workflow is added here.

**What is published is built into a folder of its own** (`scripts/build_site.py`). The tests, the tools and the notes of `site/` are public at Netlify today; here they are left out. The headers file is in `cloudflare/`, not in `site/`, because Netlify reads a file of that name too and would send both sets.

**Both are kept until the domain has moved.** A test compares the headers of the two files for every published path. `netlify.toml` leaves in a change of its own.

**The test address is kept out of search results** by a rule for `workers.dev` alone. It would else be a second copy of the site beside openhora.dev; the pages name openhora.dev as their address, which a search engine may or may not follow.

**Rejected.** A GitHub Action that publishes: it needs a Cloudflare token in the repository. Previews of pull requests: they use the same minutes, and the site can be served on one's own computer with the same tool.
