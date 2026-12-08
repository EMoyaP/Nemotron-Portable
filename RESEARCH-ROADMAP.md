# Research and roadmap review — 2026-12-08

GitHub public API snapshot (stars, not benchmarks or votes for quality):
- OpenCode, 231798, MIT — https://github.com/anomalyco/opencode : scoped tools/permissions, sessions and subagents.
- Codex, 137635, Apache-2.0 — https://github.com/openai/codex : AGENTS.md scope, delegation, execution sandbox and approvals.
- OpenHands, 95142, MIT — https://github.com/OpenHands/OpenHands : separation of agent and isolated runtime, agent canvas.
- Cline, 72118, Apache-2.0 — https://github.com/cline/cline : plan/act, approvals, checkpoints.
- Goose, 57436, Apache-2.0 — https://github.com/aaif-goose/goose : extensible tool/model providers and MCP.
- Aider, 50402, Apache-2.0 — https://github.com/Aider-AI/aider : compact repo map, selective code context and git-centric changes.

No upstream code copied or bundled. Use these as architectural references; exact feature and license checks required before adopting libraries. Source details:
https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/permissions.mdx
https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/multi_agents_spec.rs
https://github.com/openai/codex/blob/main/codex-rs/core/src/agents_md.rs
https://github.com/Aider-AI/aider/blob/main/aider/website/docs/repomap.md
https://github.com/OpenHands/OpenHands

## Review of previous 0.8 improvements

1. Agent teams: first read-only delegation and consolidation implemented; write-capable agents require isolated worktrees, conflict detection and real sandbox. Keep one model.
2. Context: root AGENTS.md and bounded Python AST map implemented; tokenizer-based team inference budget. Next path-scoped/nested instructions, progressive skill loading, tree-sitter/LSP and ranked map. No blanket loading of hidden files.
3. Persistence: durable agent event log and resume need opt-in retention/redaction; current export only. Cline checkpoints and OpenCode sessions are references.
4. MCP: keep existing individually reviewed STDIO. Remote Streamable HTTP/OAuth needs credential vault, endpoint allowlist, origin/redirect checks, explicit scopes, protocol compliance and offline policy. Do not silently enable internet access.
5. Execution: sandbox first, using Windows Sandbox or approved container/VM; resource/time/network limits, temporary worktree, no host credential inheritance. No arbitrary shell until tested. OpenHands and Codex reference patterns. Git worktrees separate changes but are not security sandboxes.
6. Evaluation: compare real Qwen4 single vs multi-agent on representative repo/QA tasks; measure successful completion, correct tools, approval boundaries, actual latency, total tokens, peak RAM/VRAM and conflict rate. Add regression corpus before speed autotuning.
7. Consider integrating OpenCode/Codex/Goose adapters instead of duplicating all features only after testing local tool reliability, offline startup, license and isolation.

Acceptance is functional equivalence on representative tasks, not claimed model intelligence parity or popularity. Priority: isolated runner + persistent safe sessions, then scoped instructions/LSP, remote MCP opt-in, benchmark-driven admission, write-capable worktree agents.

## 0.9 progress

Implemented first isolated runner (requires preinstalled local Docker and approved image digest), simple path scope/skill discovery, explicit SQLite checkpoint recovery into new tasks. Kept shared-model read-only teams. Pending: native Docker execution tests, full Git worktree workflow and sandboxed terminal, exact resume, tree-sitter/LSP, HTTP/OAuth, throughput-based tuning, actual Qwen4 benchmarks. No upstream code copied.

Evaluation starter now records usage/time from actual local requests and provides an explicit comparison driver. This is not a measured benchmark result.

## 0.10 progress

Aider-inspired bounded repo map and lexical retrieval with deterministic local import links, expanded language support and optional public documentation lookup via explicitly configured SearXNG. No upstream code bundled. Full AST/LSP beyond Python, isolated multi-stack build/test and benchmarks remain pending.

## 0.11 progress

Universal Build Engine adds reviewed, digest-pinned local Docker recipes for seven toolchain families. Offline caches provisioned by operator. No upstream code copied. CI mocks container commands; actual multistack smoke builds, exact resume, worktrees, remote MCP and real model evaluations remain pending.

0.12 adds opt-in local user-curated experience retrieval and feedback ranking; no automatic learning or upstream code bundled. Validate quality with paired tasks before expanding memory automation.
