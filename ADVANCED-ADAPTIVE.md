# AdvancedAdaptive — experimental single-GPU calibration

UGIA Studio 0.24.6. Baseline reported on Lenovo Windows 11 / RTX 5060 Laptop
8151 MiB / 63.7 GiB RAM / Qwen4-35B-A3B Q4 / b12973 CUDA12: 6.736 tok/s,
414.81 s for a 12-call agent task, three approved file edits. Post-run VRAM
3670 MiB and RAM available 23.9 GiB are NOT peak measurements.

Goal: measure the fastest stable configuration, not guarantee 20–25 tok/s.
No overclocking, power-limit changes, model downloads, model changes, network
inference or speculative decoding. Preserve the existing three model files.
Do not update bootstrap or reinstall weights for this test.

## Start only one instance at a time

Close the existing Studio normally. Use the actual installed/source directory
and its existing studio-config.json and configured Python. Check the three
weight hashes with diagnose.ps1 -CheckHashes if not already verified. Do not
copy model files or create a second model directory.

Baseline:
    powershell -NoProfile -File .\installer\launch.ps1 -MoeProfile Hybrid -Context 16384 -GpuLayers 16 -ExpertCacheMiB 1024 -ParallelAgents 1 -NoDiskCache

First candidate:
    powershell -NoProfile -File .\installer\launch.ps1 -MoeProfile AdvancedAdaptive -Context 16384 -GpuLayers 24 -ExpertCacheMiB 1024 -ParallelAgents 1 -NoDiskCache

Candidate matrix (layers / expert cache MiB): 16/1024 baseline,
24/1024, 32/1024, 16/2048, 16/3072. Compare one variable at a time; stop if
headroom deteriorates. Only combine the best measured individual settings
after validating the individual candidates. Never exceed 32 layers / 3072 MiB
in this experiment. AdvancedAdaptive refuses insufficient startup resources;
startup gate is a heuristic, not runtime protection. No silent fallback.

## Operator supervision required

Monitor RAM available, dedicated GPU used/free, GPU temperature and utilization
throughout startup and text/vision inference (approximately 1 s samples, not
guaranteed peak capture). Use nvidia-smi query-gpu and Windows memory counters.
Stop the workload and close the tested instance if dedicated VRAM reaches
7000 MiB or free VRAM drops below 1150 MiB, available RAM drops below 12 GiB,
GPU temperature reaches 80 C, or there is sustained paging, allocation failure,
driver error or instability. GPU thresholds are conservative experimental
operating targets, not OEM thermal limits. Observe CPU temperature and
throttling with trusted existing telemetry if available; missing thermal data
must be reported, not invented. This release does not implement a runtime
watchdog or automatically restart the model. The supervising operator must be
able to stop a run; if not, do not attempt advanced candidates.

Use existing calibrate.py run --repeat 2 --output unique-report.json for each
candidate; same context, quantization, vision projector, power mode and
workloads. Measure cold start separately from warmed tests. Keep all six
exact-checked text cases, native decode/prompt rates and request latency.
For each candidate additionally run the same synthetic image recognition
task and verify the answer, and record peak sampled RAM/VRAM/temperature.
Test representative agent editing on a fresh isolated workspace with visible
write approvals, never auto-approve, and verify physical file contents and
finished state. Do not substitute text-only tests for multimodal validation.
Compare reports using calibrate.py compare. Rank only passing candidates with
adequate sampled headroom; report exact effective launch parameters, p50
decode rate, end-to-end times and errors. Prefer lowest median total latency,
not highest VRAM use. Retain the baseline if no stable improvement is measured.

Rollback: close experimental Studio normally, relaunch baseline command.
No persistent hardware config change or automatic profile promotion in 0.24.6.


## 0.24.7 — calibrate actual MoE cache routing

Reuse MIT-licensed llama.cpp b12973's official moe-cache-tune.py, vendored
with modifications in vendor/llama-moe-tune/ (exact upstream revision
59b716523f1ba73be12a9f0f51eb4c072b7fa523; see LICENSE). Run only from
the configured Windows Studio root with both Studio and model closed,
supervised by the operator. Uses existing weights and projector; no
downloads, no external inference.

    python moe_tune.py --gpu-layers 16 --max-mib 2048 --load-mode mmap --confirm-supervised

Use the configured Python from studio-config.json if necessary.
The adapted tuner caps both measured cache sizes (not just predictions),
samples GPU/RAM during each server process and aborts its owned process if
a sample violates the limits or telemetry fails. Sampled limits cannot
guarantee that short transients stay within limits. Startup and inference
HTTP calls are bounded (HTTP socket timeout is not a strict wall deadline).
The mmap warmup is a local sequential read before the server starts;
still requires supervision. CPU temperature/paging and other workloads
remain operator-supervised. No automatic adoption.
Uses fresh report directory under data/moe-calibration; raw synthetic
routing traces, logs and samples stay local. Keep disk space available.
The official routine performs two generations per candidate, six
candidate configurations and may repeat slow runs; this is a substantial
benchmark, not a quick smoke test. Use --max-mib 3072 only after the
smaller cap passes safely. Try --load-mode none separately if RAM allows.

Use measured or predicted recommendations only as hypotheses. If a
recommended cache is not a multiple of 64 MiB, round down and remeasure.
For example (illustrative, not measured on Lenovo):

    powershell -NoProfile -File .\installer\launch.ps1 -MoeProfile AdvancedAdaptive -Context 16384 -GpuLayers 16 -ExpertCacheMiB 1536 -ExpertCpuShare 0.95 -ExpertLoadMode mmap -ParallelAgents 1 -NoDiskCache

The requested share and load mode are included in launch metadata.
Do not promote until the exact-text, multimodal and physical-agent acceptance
tests pass and measured latency improves. --n-cpu-moe is a separate future
experiment, not changed here. No claim of 20–25 tokens/s.
