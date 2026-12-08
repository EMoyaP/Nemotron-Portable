# UGIA Studio 0.18 — bounded speculative decoding experiments

Based on exact pinned llama.cpp b12973 documentation and code:
- https://github.com/ggml-org/llama.cpp/blob/b12973/docs/speculative.md
- https://github.com/ggml-org/llama.cpp/blob/b12973/tools/server/README.md
- https://github.com/ggml-org/llama.cpp/blob/b12973/src/models/qwen4exp.cpp
- https://github.com/ggml-org/llama.cpp/blob/b12973/src/llama-arch.cpp

Normal launch defaults to explicit --spec-type none and retains normal vision and resource profiles. The opt-in experiment accepts NgramSimple, NgramMapK and MTP. Text-only mode uses one slot, omits mmproj, disables disk/agent KV cache and reports vision unavailable. Baseline comparisons must also use -TextOnly; restart between profiles. No extra model downloaded. The legacy -ExperimentalNgram switch now explicitly selects the isolated text-only NgramSimple mode.

    powershell -NoProfile -File .\installer\launch.ps1 -TextOnly -MoeProfile Stable -SpeculativeMode Off
    python calibrate.py run --output baseline-text.json

Close Studio; then:

    powershell -NoProfile -File .\installer\launch.ps1 -TextOnly -MoeProfile Stable -SpeculativeMode NgramSimple
    python calibrate.py run --output ngram-text.json

Repeat with NgramMapK. Compare only reports from same hardware/model/runtime and same text-only setting. Exact synthetic answers required before ranking. Actual coding task acceptance and latency still need measurement.

MTP preflight: gguf_probe.py inspects bounded little-endian GGUF v3 headers across configured model shards, not weights. Requires qwen4exp architecture, block_count, positive nextn_predict_layers, and expected per-head NextN tensor names (eh_proj, enorm, hnorm, hc_head_norm, hc_head_down, hc_head_up). This is only a conservative candidate check, not certification of weights, tensor shapes, full architecture support or GPU/backend compatibility. It may reject compatible variants. No MTP auto-activation.

    python gguf_probe.py --require-mtp path-to-shard-1.gguf path-to-shard-2.gguf
    powershell -NoProfile -File .\installer\launch.ps1 -TextOnly -MoeProfile Stable -SpeculativeMode MTP -DraftTokens 2

If preflight or experimental startup fails, no silent fallback to a profile mislabeled as MTP; restart baseline and review local logs. Draft context consumes extra memory even without separate model. Actual target hardware and GGUF availability were not tested. No claimed acceleration, no second model, no always-on speculation. Existing normal launch stays available.

CI tests synthetic GGUF headers, missing head names, inconsistent shards, bounds and calibration metadata. Does not load Qwen4 or demonstrate real speculative acceptance. Before making any mode default: measure repeated real coding tasks, correctness, wall time, native acceptance if reported, RAM/VRAM, temperatures, vision and stability; use baseline when inconclusive.
