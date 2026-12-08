# Performance review — 0.12.2

Observed source bottleneck: single-agent steps forced cache_prompt=false and erased the slot on each call in SSD-cache mode. Repeated static instructions were re-evaluated. New code keeps a volatile prefix cache for the same single-agent run, rearranges step counters to the end of the prompt, uses explicit slot 0, erases on run transitions, on completion/cancellation or before other inference, and disables reuse if erase fails. No agent KV snapshots on disk. Existing chat snapshot policy and team round erasure remain. Native llama.cpp cache_prompt may reuse only a common prefix; hybrid/SSM support and actual gain require testing. Enabled when local runtime API key exists, opt out with -NoAgentCache. No guarantee of same token output with cache enabled.

Local GET http://127.0.0.1:8765/api/performance records aggregate recent 64 successful agent/team responses in RAM, actual reported prompt/completion/cached tokens and native prompt/decode timing fields where available, request and preflight duration, configured slots and current available RAM. No prompt contents or persistent log. Missing native fields are null, not zero. Not a TTFT measurement, not full task throughput; compare existing benchmark_team.py end-to-end results and correctness.

Optional explicit launcher controls (native b12973 flags verified in upstream server README): -Threads, -BatchThreads, -BatchSize, -MicroBatchSize. Zero leaves upstream defaults; no assumed CPU topology. Microbatch must not exceed logical batch. Start with defaults; test physical-core count versus fewer/more threads, then batch sizes. Restart for each test. -ParallelAgents 1/2, -MoeProfile Stable/Hybrid/CPU, -Context and -KvQ8 remain available. Change one parameter at a time; compare time to task completion, cached tokens, tokens/s, RAM, VRAM and quality. Keep single inference as fallback; team scheduler still memory/error-based, not calibrated speed-aware. No speculative decoding enabled; pinned runtime supports experimental ngram and MTP flags but actual GGUF/backend compatibility and resource cost need validation before adoption.

Example from Studio directory, stop previous instance first:
    powershell -NoProfile -File .\installer\launch.ps1 -ParallelAgents 1 -NoAgentCache
    powershell -NoProfile -File .\installer\launch.ps1 -ParallelAgents 1
    Invoke-RestMethod http://127.0.0.1:8765/api/performance | ConvertTo-Json -Depth 6

Repeat a representative authorized task several times per profile, alternating order and recording failures. Compare both correctness and full task time. Real Lenovo measurements absent; no invented speedup. Team benchmark compares serial/adaptive within a launched configuration, not identical task plans or cold model load. Single-agent cache has unit coverage for ownership, transitions and failed erase, not real GPU validation. No new model/dependency.

Previous 0.12.1 follow-up CI 48107520326 passed Python and JavaScript but failed PowerShell syntax in bootstrap. Rebuilt repair change from last successful source, preserving model revision and fixing the duplicated script segment. New pipeline must pass before installer acceptance.

## 0.14 calibration

Use [CALIBRATION.md](CALIBRATION.md) for controlled synthetic profile comparisons. This complements the existing team benchmark and 0.13 empirical admission. Actual speed and quality on target hardware still need measurement.

0.18: [SPECULATIVE.md](SPECULATIVE.md) documents opt-in text-only experiments and conservative MTP preflight. Compare against same text-only baseline; no measured default change.
