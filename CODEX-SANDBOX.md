# 0.22.4 — native Codex sandbox acceptance gate

Reuse actual native Codex sandbox, not another host sandbox. The command interface is verified against pinned source 6f5a69928844c06c5b5d48c710336edbd9ac12c9: codex-rs/cli/src/lib.rs and debug_sandbox.rs.

Operator-only probe, NOT a terminal. Independently provision a trusted compatible native Codex bundle and helpers, verify provenance and SHA-256, use a disposable offline test host without secrets or production access. No automatic download, installation, elevation, login or telemetry guarantee. The launcher runs outside child sandbox. Actual released binary compatibility not established.

From source checkout, use an existing dedicated acceptance directory outside OS temp:

    python codex_sandbox_probe.py --codex ABSOLUTE_CODEX_PATH --sha256 VERIFIED_BINARY_HASH --acceptance-directory DEDICATED_DIRECTORY --approve-fixed-fixtures --output codex-sandbox-report.json

Fresh CODEX_HOME, fixed :workspace policy, only fixed Python canaries. Checks inside writes, outside sibling writes, and loopback connectivity to live listener; independently verifies file effects. Outside read is observed, not necessarily denied. No arbitrary commands, user projects, HTTP/UI route, or unsandboxed fallback. Fixture folders retained. Timeout or missing result blocks acceptance. Existing bounded runner kills immediate process only, not guaranteed child tree; inspect retained processes on disposable host. Hash covers executable, not all helpers or source provenance. Results identify actual hash/version, not independently verified source commit mapping. Tests simulate process results; actual Codex not run in CI. A passing fixture is not a security certification and cannot enable terminal. Next real Windows probe, full process/child cleanup, secret access, local/external network and policy tests. Docker remains supported execution path.
