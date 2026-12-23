## 2026-12-23: one script prepares a cloud container for the lab (CLOUD-SETUP)

Decision of the maintainer, 2026-12-23, translated from Portuguese: "Adjust it so that we can run any kind of test in the cloud, not only on my Mac".

- **What.** `scripts/cloud_lab.sh setup` prepares a fresh container (dockerd, the battery user with uid 1001 and its own clone, the published eval image) and `scripts/cloud_lab.sh run` runs one command as that user. It replaces most of the written procedure of `evals/README.md`, and closes two gaps of it: git refuses to clone root's checkout as another user, and `uv` lives in root's home.
- **The wrapper.** The provider images that download over https do not build behind the gateway. The battery user's `~/bin/docker` adds `--build-context` for each pinned Debian base on `build`, pointing it at the same base plus the gateway's CA. No Dockerfile, definition hash, tag or provider changes. `ensure()` already does the same for its proxies.
- **`/etc/pip.conf`, never `ENV PIP_CERT`.** A run would see the variable.
- **Rejected: a CA setting in each provider.** It changes every provider for one host.
- **Keys.** By name only, and only for `run --keys`.
- **A restart of the machine.** `setup` is run again. It removes the pid files of dockerd and containerd unless their id belongs to a process of that name, since a restart gives low ids again. The daemon starts from a cleared environment, with the proxy variables alone, so it holds no key.
- **Limits.** `setup` does not refresh an existing clone. An image built this way trusts the gateway and is never pushed or published. The battery user holds no git credential and no identity, so evidence is pushed from root's checkout.
