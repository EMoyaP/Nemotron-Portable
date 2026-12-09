# Codex upstream evaluation and integration roadmap

Reviewed upstream: https://github.com/openai/codex/tree/6f5a69928844c06c5b5d48c710336edbd9ac12c9
License: Apache-2.0 (upstream LICENSE verified). No upstream source copied or Rust binary bundled in 0.22.2. Independent Python/JS implementation inspired by architectural separation. Before importing code or building binaries, pin revision, audit dependencies and licenses, preserve copyright/license/NOTICE and mark modifications where required. Do not equate public harness with proprietary models or desktop/cloud services.

| Upstream component (pinned tree) | Observed pattern | UGIA action |
| --- | --- | --- |
| codex-rs/file-search/src/lib.rs | Ignore-aware walker, ranked matching, session updates and cancellation | 0.22.2 bounded literal path search; evaluate native search as optional accelerator and proper scoped ignore handling |
| codex-rs/exec-server/README.md | Separate file and process RPC, handles, bounded streams | 0.22.2 separate explorer endpoints; next editor, terminal streaming, cancellation and scoped process permissions |
| codex-rs/app-server/README.md | Typed protocol, approval IDs, request cancellation, session interfaces | Adopt lifecycle/event IDs, interruption, explicit reviews, durable sessions and separate frontend |
| codex-rs/model-provider-info/src/lib.rs | Configurable providers, local OSS routes using Responses API | Evaluate optional Codex harness locally against pinned llama.cpp/Qwen4; actual API/tool/schema compatibility required |
| Windows sandbox (referenced by app-server) | OS-specific enforcement, not a path-check substitute | Evaluate supported Windows isolation and security tests before enabling host commands |

Prefer proven upstream components where their API, license, offline behavior, security, package cost and target benchmark justify reuse. No unconditional fork or additional LLM. Codex local-provider support does not prove compatibility with the current llama.cpp Chat Completions setup; test Responses API, tool calls, cancellation, local-only traffic and quality before selecting an alternate harness. Keep present engine as baseline. No cloud auth, automatic downloads or model replacement by default. Priority: editor and reviewed terminal; then app-server adapter proof of concept, native search, and Windows sandbox validation. No throughput/quality claims without actual measurements.


0.22.3 reviewed `codex-rs/apply-patch/src/lib.rs` at the pinned upstream revision: parser, verified invocation, change representation and applied delta are distinct. UGIA continues its independent single-file prepare/review/apply implementation with a content precondition for manual edits. Evaluate actual upstream multi-file patch reuse after sandbox and compatibility tests; no upstream code copied in this revision.


## Reuse-first rule (0.22.4)
Prefer actual upstream modules, executable interfaces or maintained libraries before equivalent custom functionality. Document pinned interface, license, dependencies, security acceptance and measured benefit. Implement adapter glue or missing capabilities only. Do not equate inspiration with reuse. Fixed-fixture native Codex sandbox adapter now available for source-checkout acceptance; see CODEX-SANDBOX.md. No host terminal enabled. Next actual binary acceptance and Responses API compatibility with pinned llama.cpp, before adopting upstream agent harness.


0.22.5: pinned llama.cpp b12973 (59b716523f1ba73be12a9f0f51eb4c072b7fa523) exposes native Responses and input-token-count routes. Reuse these directly. Added fixed local contract probes; actual Qwen4 and upstream Codex harness compatibility pending. See CODEX-RESPONSES.md.


0.22.6: native App Server stdio acceptance client using pinned RPC contract, private configuration, fixed local Responses provider and ephemeral read-only thread. Optional synthetic text turn in independently isolated disposable host only. No upstream source copied, no production engine switch. See CODEX-APPSERVER.md. Reuse-first rule retained.


0.22.7 selects official release rust-v0.169.0 for real-executable CI (not the previously inspected main commit). Pin public archive SHA-256 and exercise the upstream App Server in isolated Linux with synthetic Responses. Native CI and target acceptance pending. See CODEX-NATIVE-CI.md.


0.22.7 native CI passed: official 0.169.0 App Server completed a synthetic local turn (run 48164401819). 0.22.8 extends real-executable CI to native filesystem and process RPCs, using container external isolation only. No replacement filesystem or command execution engine added. Production and native Windows sandbox acceptance pending.


0.22.8 native filesystem/process CI 48165131547 passed. 0.22.9 decouples configured model alias from probe fixture, keeping native Codex provider config and existing inference baseline. Model independence and reuse-first are permanent; future provider registry and native lifecycle checks remain open.


0.23.0: pinned release and newer inspected main both reject interactive WindowsRestrictedToken command RPCs. Reuse native Codex process service for trusted manual Windows terminal where acceptance supports it; never expose unsandboxed agent execution. Separate protected agent backend, evaluate maintained native APIs if upstream lacks capabilities. See WINDOWS-PARITY.md; new native Windows and Linux lifecycle CI pending.


0.23.1 reuses upstream native feature flags to prevent curated plugin synchronization in isolated acceptance probes. Reviewed release features/src/lib.rs and core-plugins/src/manager.rs. Windows cleanup regression fix; no duplicate plugin manager, no new production permissions.


0.23.2 reuses upstream PTY creation, input and resize RPCs rather than a new terminal backend. Native 0.23.1 lifecycle CI passed on Windows and Linux. Child-observed dimensions and SIGINT fixture added; actual new CI pending. No production permission change.


0.23.2 native Windows/Linux PTY resize and Ctrl+C CI passed. 0.23.3 extends upstream native terminate/timeout acceptance to three-generation process trees. No replacement process manager added; new actual CI pending.


0.23.4: native 0.23.3 Linux descendant CI passed; Windows failed fixture readiness before terminate, not a proven upstream termination defect. Fix cross-platform marker encoding/parser and preserve diagnostics. Keep original Codex process service and all acceptance gates. Actual rerun pending.


0.23.4 native Windows/Linux CI 48242995689 and installer 48242995719 passed. Windows descendant fixtures observed all three processes gone after terminate and timeout. 0.23.5 adds an actual manual terminal panel with native-confirmed external PowerShell/CMD window rooted in authorized workspace, fixed argv and filtered environment; no arbitrary HTTP shell input, no agent access and no claim of embedded terminal or sandbox. Eight mocked unit tests. New CI and interactive Windows acceptance pending. See MANUAL-TERMINAL.md.


0.23.6 — 0.23.5 Windows CI 48244750743 passed. Implement actual read-only integrated execution output in collapsible terminal panel: only last approved single-agent isolated build/test result, bounded 16384 chars, output controls stripped, workspace-scoped browser display, no output persistence or new model tools, no raw command input. This is final buffered output, not live streaming or an interactive embedded shell. Preserve native manual PowerShell/CMD. Reuse xterm.js 5.5.0 MIT distribution (reference baseline, not latest), pin npm tarball SHA-512 from public package-lock evidence, download/verify/extract only exact JS/CSS/license at build time, bundle via existing static installer glob; no install scripts, CDN, runtime download or Node dependency for users. Source checkout without assets falls back to plain text. CI verifies asset provisioning and compilation; actual browser/desktop interaction still pending. Six new unit tests. Future interactive embedded terminal needs dedicated desktop authorization/transport, connection loss and cleanup acceptance; never expose unrestricted HTTP shell input or remove agent isolation.


0.23.7 — 0.23.6 Windows installer CI 48245539132 and all seven Linux container family jobs 48245539124 passed, including verified offline xterm assets. Add source-checkout-only single-owner incremental native PTY client adapter codex_pty_channel.py reusing the existing upstream RPC correlation and output bounds. Ordered base64 frames (max 4096 bytes per stream), no duplicate bytes, bounded polling, input/resize validation, final exit only after all buffered bytes consumed, explicit idempotent native close. Real fixed interactive fixture requires readiness output before input, two sequential input/output rounds, child-observed resize, exact byte reconstruction and connection reuse. Additional explicit PTY close fixture; four simulated regression tests. No browser route or arbitrary shell launch, no new production permissions/dependencies, no model inference, no packaging of this CI adapter as a production service. Linux externally isolated; Windows trusted fixed unsandboxed fixture. Actual CI pending. Still need dedicated native operator session authorization and transport, browser renderer input/byte integration, disconnect and process-tree cleanup acceptance before interactive embedded terminal on real projects. Existing panel remains read-only build/test output and external native consoles.


0.23.8 — 0.23.7 native Windows/Linux CI 48246469618 and installer 48246469568 passed. New final native acceptance stage starts a fixed three-generation PTY tree, independently observes three active PIDs, closes the client stdin pipe (EOF) without terminate RPC, and checks that all three become inactive within five seconds, before the 15-second native timeout and before fallback transport cleanup. Verify startup within five seconds; report inactive zombies separately from reaped/missing PIDs. Do not mask failures with the existing Stdio.close fallback; this remains a fixed disposable CI fixture only, not a guarantee of abrupt host kill, detached descendants, browser disconnect, or sandbox enforcement. Four additional regression tests cover EOF observation, surviving descendant, initial activity and strict PTY marker parsing. New actual CI pending. No new browser endpoint, agent privilege, production terminal, model or hardware dependency. Next: dedicated local operator authorization, lease/session lifecycle and separately authenticated renderer transport; actual target desktop tests remain required.


0.23.9 — 0.23.8 actual native Windows/Linux CI 48251435990 passed. Windows PTY EOF test observed all three fixed PIDs gone in 0.026 s without terminate RPC or fallback cleanup; fixture timing is not a general performance guarantee. Installer run 48251435975 was still running when inspected. Add reusable in-process TerminalSession lease, source-checkout acceptance only: trusted caller resolves workspace, requests explicit confirmation before channel creation, revalidates workspace, issues random 256-bit capability bound to workspace, enforces single RPC owner, monotonic idle/absolute expiry, explicit authenticated heartbeat (polls do not renew), and revokes before native close. No raw RPC dispatch or browser route. Cleanup failure is explicit; owner must invoke expiry periodically and clean transport on error. Test synthetic approval only, actual native dialog integration pending. Nine unit tests; native fixed PTY tree lease-expiry check verifies all three PIDs inactive, cross-workspace request and expired credential denied, and connection reuse. Real CI pending. No production authorization claim, no automatic watchdog yet, no general command execution or native agent sandbox validation. Next wire a dedicated operator-only local session owner and renderer transport, with actual desktop authorization, independent watchdog and browser disconnect tests. No new runtime dependencies or hardware changes.


0.24.0 — 0.23.9 native Windows/Linux CI 48251812685 and installer 48251812697 succeeded. Add source-checkout-only TerminalSupervisor: dedicated single-owner worker, bounded 16-item typed request queue, independent monotonic session-expiry checks even without client traffic, credential handoff only to trusted caller, explicit shutdown/join and cleanup-failure reporting. Inflight ambiguous timeout stops session rather than replaying terminal input; queued cancelled requests are skipped. Six unit tests. Native fixed three-generation PTY test leaves client completely idle and independently verifies automatic expiry, all three PIDs inactive, stale input denied and connection reuse. Actual CI pending. No new HTTP route, no arbitrary command execution, no real native desktop authorization or browser connection yet. The worker is cooperative, not a hard watchdog against blocked native RPCs; the trusted transport owner must still handle failed cleanup. Existing 16 KiB fixture output cap, fixed process runtime and CI transport remain. Next: renderer bridge with dedicated desktop authorization, production transport limits and actual desktop acceptance; model catalog and code/preview panels remain scheduled. No extra inference model or hardware dependency.
