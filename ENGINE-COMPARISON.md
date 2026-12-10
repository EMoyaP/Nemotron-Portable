# Windows experimental engine comparison (llama.cpp / PolyStrata / Extensa)

The 0.24.5 real Lenovo reference reported 6.736 tok/s and 414.81 s for the
12-call web task, 3 approved writes. Objective: >=40 tok/s measured in coding
work, without losing correct tool use, safety or existing vision capability.

This stage adds a read-only synthetic compatibility/latency probe, not a
production provider adapter. Studio currently depends on llama.cpp native
slot, tokenizer, template and cache operations. Do not point Studio at another
server by just changing its port. Do not pretend missing endpoints succeeded.
The UI/navigation and stable launcher are unchanged.

## Installation on the Lenovo (operator/Codex)

Use the actual existing UGIA Studio folder and preserve models, data, settings
and the known working llama.cpp. Close it before loading another engine.
Inspect CPU feature support, NVIDIA driver, CUDA, disk space and actual model
hashes first. Do not upgrade driver/toolkit or install unreviewed executables
without reporting what is required. Install engines separately, under a
dedicated engines directory; no automatic downloads at Studio launch.
Pin and record exact upstream release/commit, verify checksums where published.
Run one server at a time, loopback only, strong unique local API key,
no cloud API or tunnel. After provisioning, test offline.

### PolyStrata

Official https://github.com/simplexai-labs/PolyStrata
and docs/AI_SETUP.md, docs/models/qwen4.md. Inspect the existing first GGUF
with START-HERE.bat --inspect <first-shard> before setup. Confirm both shards
and existing mmproj are supported, and inspect what additional tokenizer,
vision or runtime files are required. Use --custom-gguf or --gguf-dir if
supported by the pinned release. Do not re-download or duplicate existing
GGUFs. Do not assume UD-Q4_K_M is equivalent to the published UD-Q4_K_XL
benchmarks. Use --no-start for installation; review actual CLI arguments and
generated config before starting, bind 127.0.0.1 port 8086, context 16384.
Start with quality-preserving defaults, then separately test cold expert
compression, embedded MTP and supported optimized modes. Keep evidence of
quantization, effective settings and any added weights; do not silently
lower quality. CUDA13 driver compatibility needs checking.

### Extensa

Official https://github.com/dialectmaterial/extensa. Current upstream uses
raw Safetensors RadixArk/Qwen4-35B-A3B-NVFP4 (~44 GB) plus optional
RadixArk/Qwen4-35B-A3B-Dflash2 (~2 GB), not the existing GGUF. New weights
are necessary for that comparison; verify available disk and model licenses,
size and hashes first. Do not delete the baseline. If new weight downloads
are not approved, stop after engine build/check and report the blocker.

Use the upstream pinned Windows native build instructions (MSVC x64,
CUDA Toolkit compatible with Blackwell, Ninja, PCRE2, Python). Run native
unit tests. Start only after verifying prerequisites; first context 16384,
loopback 8087, --api-key-file <protected local file>, --model-name
extensa-qwen4, int8 KV baseline, conservative VRAM headroom supported by
that release. Compare with and without DFlash2, not with two servers loaded.
Check vision API support in the installed version, not inferred from source
directory names. If absent, label the engine text-only and retain llama.cpp
for vision. Never silently substitute external inference.

## Common probe

From Studio source, run with configured Python. Supply key interactively
or in UGIA_COMPARE_API_KEY for the invocation only; never commit the key.
Use the exact model ID advertised by /v1/models. Example commands:

    python engine_compare.py --engine llama.cpp --model qwen4-local --output llama.json --confirm-idle-supervised
    python engine_compare.py --engine polystrata --model ACTUAL_ID --output polystrata.json --confirm-idle-supervised
    python engine_compare.py --engine extensa --model extensa-qwen4 --output extensa.json --confirm-idle-supervised

Use --text-only only if no vision support; such a report is not full modality
acceptance. The probe sends fixed synthetic prompts, checks literal text,
plan/schema, edit shape, Python syntax/definitions (no code execution),
forced synthetic tool call (no tool execution), and synthetic green square.
It records total response time, reported usage, wall throughput and native
decode/prompt rates if available. Missing native rates stay null. The 300 s
socket timeout is not a hard end-to-end deadline. No automatic retries or
provider promotion. It is not a GPU watchdog.

Monitor during every run: RAM available >=12 GiB; VRAM used <7000 MiB and
free >=1150 MiB; GPU temperature <80 C; no sustained paging, OOM or driver
errors. These are conservative experimental limits, not vendor thresholds.
If the engine cannot respect these conditions, stop it and mark the trial
ineligible. Measure startup separately, identical 16K context, same power
mode and workload; record sampled maxima and CPU/GPU usage. For 40 tok/s
gate report sustained native decode on a fixed coding workload, with wall
throughput separately; do not equate reported native metrics and TTFT.
Run the same real Agent Engine web task once a provider adapter is validated,
using a fresh workspace, explicit approvals, physical file checks and a
finished state. Probe alone is not proof of working Agent Engine integration.

Next stage: backend abstraction with capability checks for tokenizer,
context budgeting, cancellation, structured responses, vision, cache and
tool calling; preserve explicit write approvals and fail closed for absent
native capabilities. Only select a validated provider in Studio settings.
