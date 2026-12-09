# 0.22.6 — upstream App Server experiment

Reuse the actual Codex App Server via its stdio JSON-lines RPC, not a duplicate agent engine. Reviewed pinned upstream 6f5a69928844c06c5b5d48c710336edbd9ac12c9: cli/src/main.rs, app-server-protocol/src/protocol/v1.rs and v2/{config,thread,turn,item,permissions}.rs, config/src/config_toml.rs and model-provider-info/src/lib.rs. This is a source-checkout-only acceptance client, not a production Studio integration. No binary bundled, downloaded, installed or elevated.

Use a disposable test host with no secrets, real projects or production access and external network egress blocked independently (loopback allowed). Provision trusted native Codex and helpers, verify provenance and SHA-256. Start a dedicated authenticated llama.cpp with the existing Qwen4 alias qwen4-local, measured slot context, no other clients. Do not point at active Studio; it does not share the Studio inference lease. First run the native Responses probe on the target separately and inspect the sandbox acceptance evidence.

    python codex_appserver_probe.py --codex ABSOLUTE_CODEX_PATH --sha256 VERIFIED_BINARY_HASH --acceptance-directory DEDICATED_DIRECTORY --context 8192 --approve-fixed-fixtures --confirm-disposable-offline-host --output codex-appserver-report.json

Use the actual measured context, not 8192 blindly. Prompt for the dedicated local model API key, never a cloud token. Fresh CODEX_HOME, fixed loopback provider, Responses HTTP not WebSocket, no OpenAI auth, analytics/feedback/apps/web search disabled in config, strict config loading. Verify effective provider and read-only thread policy. Ephemeral synthetic thread, no selected environments. Default performs no turn. Optional --run-fixed-turn adds one fixed text-only turn; run only after independent disposable-host isolation checks. It is not a guarantee of tool prevention: read-only/never disallows escalation, not all read-only commands; unexpected requests/tool items stop the probe, not retroactively undo operations. No approvals answered, no arbitrary prompts or paths exposed in browser, no production fallback.

Bounded stdout JSON lines, event and deadline limits; small synchronous pipe writes are not independently time-bounded. Stderr discarded and raw RPC content not retained. Immediate-process cleanup only, not full descendant cleanup. Configuration checks do not prove network enforcement, source provenance, sandbox security or no telemetry; independent host controls are mandatory. No actual Codex executable or Qwen4 run in CI; tests simulate upstream RPC. A successful fixed turn establishes only synthetic text interoperability on that host. Next real native binary test, tool schemas, approvals/cancellation, child cleanup and quality benchmark before production adapter. Keep existing UGIA engine/Docker baseline.


0.22.7 adds separate CI using an actual release binary with synthetic provider. The earlier probe remains unchanged and is not a production client. See CODEX-NATIVE-CI.md for release identity and isolation details.


0.22.9: --model accepts exact local runtime alias (default qwen4-local for backward-compatible fixed fixture). Other model capabilities are not established. See MODEL-ARCHITECTURE.md.


0.23.1 local fixed-fixture config disables upstream plugin sync via [features] plugins=false, remote_plugin=false, recommended_plugins=false. Source gate verified at the official release commit. This does not certify external network isolation, and does not change UGIA production MCP or skills.
