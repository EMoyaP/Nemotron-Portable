# UGIA Expert Engine 0.6.0

## Architecture

Uses the native dynamic expert cache of the existing pinned llama.cpp b12973, with no new weights, binaries, packages or license charges. This is separate from the Memory Engine's session KV snapshots.

- SSD: GGUF mapped with --load-mode mmap; --lazy-mode auto enables on-demand reads of eligible tensors as implemented by llama.cpp (not arbitrary SSD-to-GPU expert paging). The OS can fault in mapped host weights; insufficient RAM may cause substantial slowdown.
- RAM: --cpu-moe keeps MoE expert weights in host buffers. Experts for CPU layers are processed on CPU.
- VRAM: selected layers have their non-expert computation/weights offloaded; --moe-cache-mib requests a bounded dynamic GPU cache of the host experts for GPU layers. llama.cpp decides placement and eviction based on recency/frequency, not UGIA or an additional model. Cache misses use the native upload/fallback path. The default CPU-share is 0 for compatibility.
- Active KV remains in fast memory. Plain Chat disk snapshots from Memory Engine are retained; cache identity incorporates the actual startup profile and flags. No new SSD snapshots for QA/Code/Work, edits or requests with attachments.

## Windows profiles

Normal launcher defaults to Auto. On the existing CUDA build, only a successful live nvidia-smi reading for a single GPU with >=4096 MiB free and enabled GPU offload selects Hybrid. At >=6144 MiB free it requests 16 GPU layers and 1024 MiB expert cache; at 4096–6143 MiB free, 8 layers and 512 MiB. These are starting heuristics, not VRAM allocation guarantees; the runtime can reduce/disable caching or fail. An explicit positive -GpuLayers takes precedence; zero always selects CPU. If hybrid startup fails, the process is stopped and the original Stable layer allocation retried, provided the port is free. If the machine cannot run Stable, use CPU with a smaller context.

From the root after updating the branch (keep models/, data/, studio-config.json):

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -MoeProfile Hybrid -ExpertCacheMiB 1024
    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -MoeProfile Stable
    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -MoeProfile CPU -Context 8192

Hybrid still requires the live VRAM check. The requested cache is capped to one quarter of measured free VRAM and 2048 MiB. Multi-GPU and unrecognized hardware use Stable rather than estimating free memory. -KvQ8 remains independent and experimental; default KV f16 is unchanged. -NoDiskCache still disables session snapshots. No new network access, no raw SSD access, no operating-system driver modifications. The existing app's local-only security model is unchanged.

## Measure before increasing budgets

Check data/llm-error-hybrid.log for the actual native MoE cache allocation and any "disabled" or "budget too small" warnings. The /api/status moe fields show the selected launch profile and *requested*, not measured, GPU resources. The native runtime reports cache statistics in its logs. Compare Auto/Hybrid and Stable on the Lenovo using the same model, context, prompt and sampling settings (including reasoning tokens), with warm and cold runs. Measure prompt processing, generated tokens/s, end-to-end time, peak RAM/VRAM, SSD reads and task quality. A startup fallback only handles startup failures; for a runtime error restart with Stable or CPU. A server that starts successfully is not proof of speedup or a populated cache. Larger contexts and excessive GPU offload may require lower budgets.

Profile selection tests run in GitHub Actions on Windows. Actual model, backend, speedup and cache occupancy require real hardware validation. No benchmark or claim that a 32 GB machine can run the current 35 GB weights without paging is made. SSD cannot substitute for GPU compute or RAM bandwidth.

Native reference: https://github.com/ggml-org/llama.cpp/blob/b12973/tools/server/README.md
Implementation: https://github.com/ggml-org/llama.cpp/blob/b12973/src/llama-moe-cache.cpp
