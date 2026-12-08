# UGIA Team Engine 0.8.0

One Qwen4 model, 2–5 read-only specialists and one coordinator. Up to two simultaneous inference requests using independent llama.cpp slots. The coordinator decomposes the objective into distinct investigations and synthesizes reported results. Specialist tools include bounded literal search, file/line reads, Python/JSON syntax parsing and a lightweight Python AST repository map. No specialist may write, run a shell, launch MCP or delegate. The ordinary Agent Engine remains available for reviewed edits/MCP after synthesis. No automatic execution of conclusions. Root AGENTS.md is recognized along with existing CLAUDE.md and selected skills.

## Start

Normal Windows startup chooses two slots only with >=60 GiB detected installed RAM, >=32K total context and pre-load free RAM at least combined model/projector size +12 GiB. Unknown hardware falls back to one slot. Explicit -ParallelAgents 2 requires the same RAM checks and at least 16K context. -ParallelAgents 1 keeps the original one-slot profile. With two slots the existing context budget is divided (e.g. 32K total, 16K per slot); llama.cpp reports actual n_ctx. No weight duplication. If parallel startup fails, retry one slot, then Stable if Hybrid fails. These heuristics do not guarantee sufficient memory or speed.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -ParallelAgents 1
    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\launch.ps1 -ParallelAgents 2

Choose Equipo multiagente in the UI, project, objective, 2–5 specialists, adaptive or sequential. Optionally select a compatible QA skill first. Agent CLI:
    python agent_cli.py --project my-project --team 3 "Review architecture and QA risks"
    python agent_cli.py --project my-project --team 3 --sequential "Review code"

Each round admits at most the verified configured slots, never above two. Sequential forces one permit. Adaptive reduces to one when live available RAM is below 6 GiB or unknown or after an inference error. Workers can overlap read-only tool work even when inference is serial. No live throughput autotuning yet; compare aggregate task time in actual tests. Context guard uses actual server template/tokenizer, n_ctx and 256-token safety margin, capped output 2048 tokens. Round holds an exclusive model lease against ordinary chat and agent inference, uses explicit slots, disables prompt reuse for specialists and erases slot state afterward. SSD session cache is disabled for multi-slot launch; original single-slot plain-chat persistence remains. Existing disk snapshots are not deleted. MoE cache is shared, not duplicated.

Each worker has 6 steps, coordinator planning and synthesis one call each. Results are in RAM and exportable; runs expire after one hour of inactivity and are not restart-persistent. Stop is cooperative between rounds. The UI can transfer synthesis to the ordinary agent for reviewed work; choose the project again, verify the conclusions. No automatic approvals, write conflicts, remote MCP, new model, dependency or license. Metrics count observed simultaneous HTTP inference calls, not measured GPU utilization or tokens/s. Real simultaneous execution depends on llama.cpp/backend. Use the same prompts/settings, compare sequential and adaptive, verify actual slot logs, RAM, VRAM and quality. Unit tests use fake inference; actual Qwen4 remains unvalidated on Lenovo.
