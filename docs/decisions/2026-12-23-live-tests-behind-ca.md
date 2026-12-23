## 2026-12-23: the live tests run behind a TLS-intercepting egress (LIVE-TESTS-BEHIND-CA; tests only)

**The decision.** Four edits to tests, none to product code.

1. The root `conftest.py` removes `WB_EVAL_EXTRA_CA` from every test except those of a file named `*_docker.py`. A live test on a host behind such an egress needs the setting, because its containers reach the provider only with it. Offline tests stay isolated.
2. `test_through_the_proxy_only_the_providers_are_reached` reads the egress proxy's own answer to the CONNECT for the provider (`%{http_connect}`), not the provider's answer. In a run container that trusts no extra CA the TLS handshake with the provider cannot be verified; the run's key proxy does that. It still fails when the proxy refuses the provider (403), and the three other requests must still reach nothing.
3. `test_what_a_killed_run_leaves_is_reaped_from_its_labels` asserts that `reap_all()` reports removed containers, and no longer that it reports removed networks: `box.reap()`, which it calls first, already removes them, so its own list is empty. The two assertions above, which list what is left, still prove that both are gone.
4. `test_the_version_check_and_the_call_share_one_deadline` uses a version check of 4 s, a deadline of 5 s and a bound of 8 s. With 1.5 s, 2 s and 3 s, a start slower than about 1 s could not be told from two separate deadlines. It costs about 3 s more per run.

**What is given up.** The proxy test no longer proves that an HTTP answer comes back from the provider through the tunnel. No test proves that `reap_all()`'s own network listing removes anything; none did before.

**Rejected.** Turning the extra CA off for the live tests and running them only on a host with no such egress. Making the run container of a `proxy` run trust the CA: a change of the executor for the sake of one test.

**Known limit.** Until the executor runs its check in a process that has not passed it (open pull request 1290), two tests of `test_executor_docker.py` fail with the setting on: the web-run case, which the executor refuses, and the version-control facts case.
