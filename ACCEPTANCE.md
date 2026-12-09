# Acceptance candidate — UGIA Studio 0.20.0 (not 1.0 certification)

The 1.0 milestone requires real acceptance, not only mocked unit tests. This candidate adds a fixed public synthetic Python coding suite with four cases (bug fix, feature, QA data validation, robustness), five independent unittest checks each. Compare UGIA Studio, Claude Code and Codex with the same initial fixtures, task text and verifier image. No external API or paid tokens are invoked by the harness. Run other assistants separately with authorized accounts, only public synthetic data, and record versions and time honestly.

## Protocol

1. Standard local Python and trusted, locally cached immutable Python Docker image (UGIA_TEST_IMAGE); no host execution of candidate code, no automatic pulls. See EXECUTION-CONTEXT.md. Docker Linux engine must be available. Review every verification. No CI assertion of real Docker runtime from mocked tests.
2. Create a fresh fixture for each system, case and trial, inside the authorized project root for Studio. Example:

    python acceptance_suite.py init bugfix data/projects/benchmark-ugia-bugfix-1

3. Give each assistant exactly TASK.md, same starting candidate.py, no reference solution or oracle, same permitted task budget and correction policy. Start timing when the task is submitted; stop when the assistant reports completion. Record failures/timeouts too. Do not cherry-pick or reveal tests to the model. The suite is public and not a hidden adversarial benchmark.
4. Verify the resulting candidate.py only; the fixed oracle is staged outside the candidate project, and the isolated read-only snapshot includes only the candidate and trusted tests. No candidate-provided test files, configuration, install or network. Example (replace version/time labels with real values):

    python acceptance_suite.py verify bugfix data/projects/benchmark-ugia-bugfix-1 --system ugia --system-version 0.20.0 --trial 1 --elapsed-seconds 120 --output ugia-bugfix-1.json

The time above is a syntax example, not a measured result. The operator must explicitly approve. Exit 0 plus all five individually reported ok tests, exact count, no timeout/truncation required. Untrusted Python executes within the existing Docker boundary; a malicious candidate could manipulate Python/test output. This suite is for cooperative coding evaluation, not adversarial proof. Manual review required. No claim of perfect sandbox or tamperproof signed reports.
5. Run all four cases for each system twice (24 total trials for three systems). Use equal resource conditions where applicable; record local vs cloud environment and permission differences in a separate experiment log. Include every trial. Compare individual JSON reports using compare with explicit file list. It rejects mismatched image, suite, oracle, incomplete/duplicate trials and inconsistent passed fields. Outputs per-case passes and median operator elapsed time only for common successful trials. No global performance rank, pricing or parity claim. Scores are based on operator-provided version/time and locally verified test reports, not independently authenticated evidence.

## Remaining 1.0 gates

- Actual Windows install/repair and offline model load on target Lenovo, correct text/vision and shutdown/resource release.
- Controlled synthetic calibration, representative QA/API/UI tasks and this suite on actual Qwen4; separate competitor trials and quality reviews; use comparable conditions.
- Actual Docker builds across supported families; artifact export, SDK/dependency setup and regression against real projects.
- Codebase Memory/Firecrawl interoperability, secure local authentication, process-tree isolation for MCP, permissions, adversarial input review.
- End-to-end task cancellation, exact resume, data recovery and isolated concurrent writes; no stable release until verified.

CI executes first-party reference implementations against the fixed tests and mocks the candidate-verification orchestration. It does not execute untrusted candidate code, run actual Qwen4 or competitor assistants, or certify Windows installation. Therefore this is version 0.20.0, a 1.0 acceptance candidate, not version 1.0. Multimodal generation remains a separate development milestone and must not be declared completed based on this suite.

CI follow-up: first Windows pipeline 48130294685 ran 153 tests, with one failure in fixture encoding. Explicit UTF-8 bytes now preserve fixture and oracle hashes across Windows/Linux; test checks exact bytes. New pipeline required.

0.20.0 corrected CI 48130520111 passed all 153 tests and installer compilation. 0.20.1 adds real Linux container smoke coverage, see [CONTAINER-VALIDATION.md](CONTAINER-VALIDATION.md). Check actual workflow results before claiming successful real execution. Target Windows and model/competitor acceptance gates remain open.


0.20.4 all seven Linux Docker smoke family jobs and Windows validation/installer succeeded (48135143469, 48135143652). 0.20.5 adds an explicitly authorized offline target Docker acceptance report from source checkout; see BUILD-ENGINE.md. Do not mark the Windows/Lenovo acceptance gate passed from Linux CI or mocked Windows tests. Confirm actual backend separately if WSL2 is required; report is not backend attestation. Model, artifact export, security/recovery and competitor gates remain unchanged.


0.20.5 Windows CI 48142840831 and Linux Docker CI 48142841041 succeeded. 0.21.0 adds real local Git fixture tests for worktree foundations; does not yet satisfy the isolated concurrent agent writes or recovery gate. See WORKTREE-ENGINE.md.


0.21.0 Windows CI 48143553260 passed. 0.21.1 implements isolated worktree writer teams with scripted-inference real Git regression fixtures. CI pending. This is not yet a complete concurrent write/integration acceptance or target model benchmark; review integration, recovery, actual Qwen4 inference and security gates remain open.


0.21.1 Windows CI 48144524181 passed. 0.21.2 adds real Git integration candidate fixtures and mocked build delegation; actual integrated-candidate Docker, target Qwen4, safe source publication/reversal and exact recovery gates remain open. No stable certification.


0.21.2 Windows CI 48145130441 passed. 0.21.3 adds stable-boundary writer recovery regression fixtures using real Git and scripted inference; actual crash/power-loss testing, exact model-context recovery and target acceptance remain open. No stable certification.


0.21.3 Windows CI 48155802120 passed. 0.22.0 adds external workspace direct-agent filesystem tests with mocked native folder selection. Actual interactive Windows picker, direct Qwen4 coding on Lenovo and workspace security acceptance still required. Git delivery/reversal remains deferred.


0.22.0 Windows CI 48157999464 failed one of 213 tests (temporary root registry mismatch). 0.22.1 corrects fixture and adds recent folder and chat scope tests. New CI pending; actual Windows interactive and target model acceptance still open.


0.22.1 Windows CI 48158847246 succeeded. 0.22.2 adds filesystem explorer fixtures; CI and interactive Windows acceptance pending. Upstream Codex integration not yet validated. No new model.


0.22.2 Windows CI 48159758202 succeeded. 0.22.3 adds manual editor regression fixtures for stale writes, creation, approval and CRLF. New CI and interactive target validation pending. No new model.


0.22.3 Windows CI 48160537195 and Docker CI 48160537190 passed. 0.22.4 adds eight simulated native-sandbox probe regression tests; actual upstream executable and Windows isolation not yet verified. No terminal release or security certification.


0.22.4 Windows CI 48161428542 passed. 0.22.5 adds nine simulated Responses contract/SSE parser tests, no actual target inference. Native endpoint source verified; real Qwen4 protocol, Codex harness, sandbox and performance gates remain open.


0.22.5 Windows CI 48162728995 passed. 0.22.6 adds nine simulated App Server RPC regression tests. No real native executable, target inference or OS sandbox certification; production switch remains blocked. New CI pending.


0.22.6 Windows CI 48163624262 passed. 0.22.7 adds native Codex release interoperability CI and three fixture unit tests. Distinguish genuine executable from synthetic provider and actual target model; no security certification. New CI pending.


0.22.7 native Linux CI 48164401819 passed (one synthetic Responses request, exact text, zero rejected requests). 0.22.8 adds seven mocked native tools contract tests and actual native fs/process CI with fixed fixtures, external Docker isolation only. New CI pending. No actual model, native host sandbox, production terminal or security certification.


0.22.8 Windows CI 48165131541 and native Codex CI 48165131547 passed: five file operations, exit codes 0 and 7, two streamed output events and immediate process cleanup. Not native host sandbox or model certification. 0.22.9 adds six model-policy tests and initial UI changes; new CI and real interactive Windows acceptance pending. Advertised aliases not capability evidence.


0.22.9 Windows CI 48167238635 and native Linux CI 48167238608 passed. 0.23.0 adds six lifecycle unit tests and actual native lifecycle jobs for Linux and Windows. Windows fixed commands deliberately test ordinary-user process control, not the WindowsRestrictedToken sandbox. New CI pending. Parity, real model, PTY, process-tree cleanup, native sandbox and interactive desktop acceptance remain open.


0.23.1 — Windows CI correction: 0.23.0 installer/validation run 48168291601 passed; native run 48168291610 Linux lifecycle passed, Windows fixed-command lifecycle failed during TemporaryDirectory cleanup with WinError 32 on codex-home/.tmp/plugins-clone-*/.git/index.lock. The original report was not emitted, so individual Windows process checks cannot be marked successful. Upstream release d32063f96c2dff1dc96af839b3952abb6acfeda4 has plugins enabled by default (features/src/lib.rs) and gates curated repo sync on plugins_enabled (core-plugins/src/manager.rs, maybe_start_curated_repo_sync_for_config). Explicitly disable plugins, remote_plugin and recommended_plugins in the synthetic probe configuration, on both platforms. This is a fixed-fixture policy only, not a feature removal in the product. Retry transient fixture-directory removal failures, report process closure and directory deletion separately, retain a failed report even when cleanup fails. No killing unrelated processes, ignoring locks, or claiming external network isolation from config. Two cleanup regression tests added; actual Windows rerun pending. Native PTY/resize/Ctrl+C, descendant cleanup and protected autonomous execution remain acceptance gates.


0.23.2 — 0.23.1 native Windows and Linux lifecycle CI 48241979917 succeeded. Windows report verifies stdin/EOF, explicit termination (exit 1, observed fixture PID gone), native timeout (exit 124, observed PID gone), session reuse, process closure and directory deletion. General 0.23.1 Windows installer validation was still running when inspected. Extend actual Codex 0.169.0 fixtures with native command/exec tty=true (80x24), command/exec/resize (100x35), terminal input and child-observed terminal dimensions, and separate Ctrl+C via command/exec/write sending byte 0x03, requiring actual child SIGINT handler marker and exit 42. A successful RPC ack or forced termination alone is insufficient. Verify connection reuse afterwards. Three additional mocked regression tests. Linux remains externally isolated; Windows uses trusted fixed ordinary-user commands, not native sandbox. PTY output can include terminal sequences; checks inspect fixed markers only. New actual CI pending. No UI terminal, arbitrary commands, process-tree guarantee, native Windows agent sandbox, or real model inference enabled.


0.23.3 — 0.23.2 native CI 48242332152 succeeded on Windows and Linux, including child-observed 80x24 to 100x35 resize, Ctrl+C SIGINT handler (exit 42), post-PTY reuse and cleanup. General installer CI 48242332003 was still running when inspected. Add fixed three-generation process-tree fixtures for explicit terminate and native timeout, requiring observed parent/child/grandchild active before stop and no active fixture PID after final response. Linux proc stat distinguishes inactive zombies from reaped/missing PIDs, report both separately; Windows uses native process state observation. All test processes are finite-lived, no detached flags or arbitrary input, no fallback kill of unrelated processes. Four additional simulated regression tests. This is evidence for ordinary descendants under the specified CI policy only, not a guarantee of all process trees, detached children, connection loss, PTY cleanup, or agent sandbox. Linux Docker isolation and Windows trusted fixed unsandboxed command policy remain distinct. New native CI pending. No production terminal yet.


0.23.4 — native run 48242647147 for 0.23.3 passed Linux including descendant tests; Windows passed all earlier single-process and PTY checks but failed tree_terminate with 'Fixture exited before readiness.' No terminate RPC had been sent at that stage, so the result does not establish a native process-tree termination failure. The original fixture child used text print (Windows CRLF) while the readiness parser required LF only. This is a plausible cross-platform fixture defect, not independently established as the sole cause by the original log. Write the fixed PID marker as binary ASCII/LF, accept exactly one LF or CRLF-terminated marker, retain full-match and distinct-positive-PID checks, and report safe bounded early-exit diagnostics (exit code, byte counts, CRLF and marker-prefix flags, no raw process output). Three additional regression tests cover fragmented CRLF, fixture compilation and early-exit diagnostics. Keep all actual native stop requirements and OS process observation unchanged; no bypass, fallback termination or success for unobserved descendants. Actual Windows rerun pending; general 0.23.3 installer CI 48242647048 was still running when inspected. UI terminal postponed until evidence supports it. Native agent isolation remains a separate release gate.


0.23.4 native Windows/Linux CI 48242995689 and installer 48242995719 passed. Windows descendant fixtures observed all three processes gone after terminate and timeout. 0.23.5 adds an actual manual terminal panel with native-confirmed external PowerShell/CMD window rooted in authorized workspace, fixed argv and filtered environment; no arbitrary HTTP shell input, no agent access and no claim of embedded terminal or sandbox. Eight mocked unit tests. New CI and interactive Windows acceptance pending. See MANUAL-TERMINAL.md.


0.23.6 — 0.23.5 Windows CI 48244750743 passed. Implement actual read-only integrated execution output in collapsible terminal panel: only last approved single-agent isolated build/test result, bounded 16384 chars, output controls stripped, workspace-scoped browser display, no output persistence or new model tools, no raw command input. This is final buffered output, not live streaming or an interactive embedded shell. Preserve native manual PowerShell/CMD. Reuse xterm.js 5.5.0 MIT distribution (reference baseline, not latest), pin npm tarball SHA-512 from public package-lock evidence, download/verify/extract only exact JS/CSS/license at build time, bundle via existing static installer glob; no install scripts, CDN, runtime download or Node dependency for users. Source checkout without assets falls back to plain text. CI verifies asset provisioning and compilation; actual browser/desktop interaction still pending. Six new unit tests. Future interactive embedded terminal needs dedicated desktop authorization/transport, connection loss and cleanup acceptance; never expose unrestricted HTTP shell input or remove agent isolation.


0.23.7 — 0.23.6 Windows installer CI 48245539132 and all seven Linux container family jobs 48245539124 passed, including verified offline xterm assets. Add source-checkout-only single-owner incremental native PTY client adapter codex_pty_channel.py reusing the existing upstream RPC correlation and output bounds. Ordered base64 frames (max 4096 bytes per stream), no duplicate bytes, bounded polling, input/resize validation, final exit only after all buffered bytes consumed, explicit idempotent native close. Real fixed interactive fixture requires readiness output before input, two sequential input/output rounds, child-observed resize, exact byte reconstruction and connection reuse. Additional explicit PTY close fixture; four simulated regression tests. No browser route or arbitrary shell launch, no new production permissions/dependencies, no model inference, no packaging of this CI adapter as a production service. Linux externally isolated; Windows trusted fixed unsandboxed fixture. Actual CI pending. Still need dedicated native operator session authorization and transport, browser renderer input/byte integration, disconnect and process-tree cleanup acceptance before interactive embedded terminal on real projects. Existing panel remains read-only build/test output and external native consoles.


0.23.8 — 0.23.7 native Windows/Linux CI 48246469618 and installer 48246469568 passed. New final native acceptance stage starts a fixed three-generation PTY tree, independently observes three active PIDs, closes the client stdin pipe (EOF) without terminate RPC, and checks that all three become inactive within five seconds, before the 15-second native timeout and before fallback transport cleanup. Verify startup within five seconds; report inactive zombies separately from reaped/missing PIDs. Do not mask failures with the existing Stdio.close fallback; this remains a fixed disposable CI fixture only, not a guarantee of abrupt host kill, detached descendants, browser disconnect, or sandbox enforcement. Four additional regression tests cover EOF observation, surviving descendant, initial activity and strict PTY marker parsing. New actual CI pending. No new browser endpoint, agent privilege, production terminal, model or hardware dependency. Next: dedicated local operator authorization, lease/session lifecycle and separately authenticated renderer transport; actual target desktop tests remain required.


0.23.9 — 0.23.8 actual native Windows/Linux CI 48251435990 passed. Windows PTY EOF test observed all three fixed PIDs gone in 0.026 s without terminate RPC or fallback cleanup; fixture timing is not a general performance guarantee. Installer run 48251435975 was still running when inspected. Add reusable in-process TerminalSession lease, source-checkout acceptance only: trusted caller resolves workspace, requests explicit confirmation before channel creation, revalidates workspace, issues random 256-bit capability bound to workspace, enforces single RPC owner, monotonic idle/absolute expiry, explicit authenticated heartbeat (polls do not renew), and revokes before native close. No raw RPC dispatch or browser route. Cleanup failure is explicit; owner must invoke expiry periodically and clean transport on error. Test synthetic approval only, actual native dialog integration pending. Nine unit tests; native fixed PTY tree lease-expiry check verifies all three PIDs inactive, cross-workspace request and expired credential denied, and connection reuse. Real CI pending. No production authorization claim, no automatic watchdog yet, no general command execution or native agent sandbox validation. Next wire a dedicated operator-only local session owner and renderer transport, with actual desktop authorization, independent watchdog and browser disconnect tests. No new runtime dependencies or hardware changes.


0.24.0 — 0.23.9 native Windows/Linux CI 48251812685 and installer 48251812697 succeeded. Add source-checkout-only TerminalSupervisor: dedicated single-owner worker, bounded 16-item typed request queue, independent monotonic session-expiry checks even without client traffic, credential handoff only to trusted caller, explicit shutdown/join and cleanup-failure reporting. Inflight ambiguous timeout stops session rather than replaying terminal input; queued cancelled requests are skipped. Six unit tests. Native fixed three-generation PTY test leaves client completely idle and independently verifies automatic expiry, all three PIDs inactive, stale input denied and connection reuse. Actual CI pending. No new HTTP route, no arbitrary command execution, no real native desktop authorization or browser connection yet. The worker is cooperative, not a hard watchdog against blocked native RPCs; the trusted transport owner must still handle failed cleanup. Existing 16 KiB fixture output cap, fixed process runtime and CI transport remain. Next: renderer bridge with dedicated desktop authorization, production transport limits and actual desktop acceptance; model catalog and code/preview panels remain scheduled. No extra inference model or hardware dependency.


0.24.1 — 0.24.0 native CI 48287397489 and Windows installer CI 48287397287 passed. Prioritize Codex-style workspace layout: real nonmodal right-hand file dock alongside the existing project/thread navigation and central chat; reuse the current explorer listing/search/preview and reviewed manual editor (no replacement engine or new API). Existing logo and light/dark palette retained, collapsible desktop navigation with local preference, workspace/thread header and active-thread indicator, responsive overlay on narrower screens. File selection stays visible alongside chat on desktop; mobile attachment returns to composer. Workspace switching invalidates stale explorer requests and reloads the authorized project. Manual edit and diff approval remain modal and digest-checked; terminal remains existing read-only result panel and external manual consoles. New CI pending; no browser screenshots or interactive desktop acceptance claimed. Next: independently authorized xterm/Codex production bridge remains a release gate; visible model catalog and safe runtime reload, integrated editor/diff and application preview remain scheduled. No new runtime dependencies or hardware requirements.
