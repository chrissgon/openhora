## 2026-12-23: measurement change, infrastructure (WEB-BROWSER)

a web run behind the extra CA mounts a Chromium managed policy that names that certificate (WEB-BROWSER); without WB_EVAL_EXTRA_CA the docker command is unchanged

- Kind: infrastructure: the transport to the provider, the opt-in extra CA, in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `51bd3fb02e890f03ffeeffb738879e2cb578eed75b8584fdcc7ce06a7c55afec`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.
- Chromium reads none of the variables of the web run (`2026-12-23-r2-extra-ca-web-runs.md`), so it refused the gateway and loaded no https page. The executor writes `{"CACertificates": [<the one certificate>]}` beside the CA copy and mounts it read-only at `/etc/chromium/policies/managed/`, for a `open` run with the setting only. TLS verification stays on.
- Rejected: turning verification off in the browser (a run could then be given any page as the real one); a policy or a certificate store built into the image (it would change the definition hash and put one host's root into every run).
