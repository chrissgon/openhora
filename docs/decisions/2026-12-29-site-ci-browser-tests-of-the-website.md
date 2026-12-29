## 2026-12-29: the browser tests of the website run in CI, and do not hold a merge (SITE-CI)

`site/tests/website.test.mjs` ran only by hand, because the versions of Node and Chromium of the runner were not pinned. Three of its tests were red on `main` and nobody saw it.

**Decision.** A workflow of its own, `.github/workflows/site.yml`: on a pull request that changes the site, the interface it copies or the build of the demo, and every day at 06:43 UTC. Node comes from `nodejs-wheel` and Chromium from the browser that one version of `playwright` names, both pinned and started by `uv`, which CI already uses, so no new action is trusted.

**Not a required check.** A workflow that a path filter leaves out never reports, and a required check that never reports holds the pull request.

**Rejected.** A job of `live-jobs.yml`, which the check `live gate` would cover: it changes three workflows and the lists of their tests for one job. It is the way to take if these tests are to hold a merge. The runner's own Chrome: it changes with no notice.

**Lost.** A change outside those paths that breaks a page (a file a page links to is removed) is seen the next day, not before the merge.
