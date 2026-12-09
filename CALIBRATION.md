# Hardware Intelligence 0.14 — local calibration

The 0.13 team scheduler already uses measured rounds for concurrency. This release adds a reproducible single-slot inference suite. Fixed synthetic JSON copy, retrieval and formatting cases; exact response checks; no project data, web, code execution or new model. Each case is manually requested by CLI, uses the local model on slot 0 with cache_prompt disabled, validates actual context, and erases volatile slot state before/after. Only run while Studio is idle; this interrupts volatile chat/agent KV reuse. Disk snapshots are not modified by the benchmark. Standard launcher required. Report stores aggregate timings, token counts where supplied, exact-check result, slot context and non-secret launch/hardware metadata, not generated text.

Start a profile, run the suite twice per case (default), close Studio and restart with a changed profile. Use the Python executable from studio-config.json if python is not on PATH. Examples from the installed Studio directory:

    powershell -NoProfile -File .\installer\launch.ps1 -ParallelAgents 1 -MoeProfile Stable
    python calibrate.py run --output stable.json

Then close that Studio instance, start the next profile and run:

    powershell -NoProfile -File .\installer\launch.ps1 -ParallelAgents 1 -MoeProfile Hybrid
    python calibrate.py run --output hybrid.json
    python calibrate.py compare stable.json hybrid.json

Run in separate consoles, with the same power mode and hardware; avoid background workloads. Try threads, batch sizes, context, KV type and optional experimental ngram one at a time. Launch metadata reports requested settings and chosen fallback profile, not independently measured VRAM allocations or verified model-file integrity. Run diagnose.ps1 -CheckHashes if needed. No automatic reboot/restart or configuration application. The comparison rejects failed/incomplete reports and mismatched model/runtime/hardware metadata, ranks sum of per-case median request seconds; lower is better. Same-machine execution and comparable temperatures/power still need operator verification. Short synthetic workloads are not a coding benchmark, do not prove general quality, and do not measure true parallel throughput or first-token latency. Use benchmark_team.py and representative application tasks for those comparisons. No performance number or recommended profile until measurements exist.

Validation uses mocked API results and ranking tests. Real Qwen4/Lenovo benchmark remains pending.


0.24.6: See [ADVANCED-ADAPTIVE.md](ADVANCED-ADAPTIVE.md) for the opt-in AdvancedAdaptive candidate and supervised Lenovo calibration. Baseline remains unchanged. Actual speed and stability must be measured on target hardware. No automatic promotion or runtime watchdog yet.
