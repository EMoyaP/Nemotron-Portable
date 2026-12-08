# UGIA Memory Engine 0.5.0

## What it does

Inspired by the SSD storage principle of MiniMax MFlashKV, not a port of its GPU/NVMe I/O engine. The pinned llama.cpp b12973 server uses one active slot, native prompt-prefix reuse and the documented slot save/restore/erase API. Plain text Chat sessions can checkpoint their KV state to data/kv-cache and recover it after changing conversation or restarting UGIA. The model still receives the current conversation and verifies the token prefix; a snapshot never substitutes for the conversation history. The 20-message history policy is unchanged. Benefits depend on prefix overlap.

- No new Python packages, weights, services or software licenses.
- One active slot preserves the configured context capacity; the additional llama.cpp RAM prompt-cache pool is disabled to avoid reserving up to several extra GiB.
- Disk snapshots are saved only after a plain Chat request without attachments/project files, at >=512 input tokens, at most once per minute per conversation. QA/Code/Work, edits and visual requests do not create new disk snapshots. Previously saved or ordinary Chat history may still contain private text or prior project information.
- Budget: 4 GiB / 8 snapshots, oldest first; skip writing below 8 GiB free disk space. Temporary files can briefly exceed the budget during serialization. Same-model/runtime/settings identity is required; old incompatible snapshots are not restored. Failed restore or save does not prevent normal inference.
- Localhost with a fresh API key per launch. No network upload, no raw device access, no kernel driver. Snapshots contain token/state data and are not encrypted; use only on a trusted single-user PC with OS disk protection. Do not copy or sync the cache. Deleting a chat removes its managed snapshot files; deletion is not forensic secure erasure. Existing chat history remains SQLite.
- The API status endpoint reports saves, restores, failures and reused token counts where llama.cpp reports them. These are process-local counters, not performance promises.

## Usage

Update the UGIA Studio code (keep data, models and studio-config.json). Start the normal Windows launcher. SSD checkpoints are enabled by default for the plain Chat profile. The folder can reside on an SSD/NVMe or a normal drive; speed depends on storage. No redownload is required solely for this feature if the existing b12973 install is working.

Optional profiles from the repository root:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -NoDiskCache
    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -KvQ8
    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -Context 8192 -GpuLayers 0 -NoDiskCache

The first disables disk snapshots; it does not erase existing snapshots. With Studio stopped, delete only data/kv-cache to clear snapshots (not data or models). Q8 KV is experimental and opt-in; it can reduce KV memory usage, but model/backend support and quality must be measured. Revert to the default f16 if inference fails. Do not use the options to bypass organizational security requirements.

## Validation

    python -m unittest discover -s tests -v

Unit tests simulate the llama.cpp slot API; they do not prove compatibility with the actual Qwen4 weights or Windows GPU. On the target Lenovo, compare the default launcher against -NoDiskCache: start with a new chat, submit a long text prompt (>512 tokens), send a short follow-up, switch chats, close and reopen, then return to the original chat. Check data/kv-cache, the local /api/status memory counters, llama.cpp timings, first-token latency, peak RAM/VRAM, disk bytes and output quality. Test text, vision and deletion; verify cold and warm runs with identical prompts. If a slot snapshot is unsupported, the application will continue with normal inference. No real-model benchmark has been run here.

## Limits

This is session/prefix caching, not live paged attention from SSD during each generated token. It cannot replace GPU/CPU compute, active KV allocation or RAM required for weights, and does not by itself increase the configured context window. MFlashKV requires specialized Linux and accelerator/NVMe infrastructure; its 14.2 ms/token benchmark is not transferable to a Windows laptop.

References:
- https://github.com/ggml-org/llama.cpp/blob/b12973/tools/server/README.md
- https://github.com/MiniMax-AI/MFlashKV

## 0.6.0 update

The expert cache is independent of KV snapshots. Snapshot identity now includes the actual expert launch profile and flags; see [MOE-ENGINE.md](MOE-ENGINE.md).
