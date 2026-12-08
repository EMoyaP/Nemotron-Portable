# Maintenance audit — UGIA Studio 0.12.1 (2026-12-08)

Baseline: branch ugia-studio, 6d828d530dbea0f5687ec6f686637b87a207f3c0; Windows CI 48105931013 completed successfully. Reviewed installer, runtime, file policies, compatibility loader, build isolation, memory, attachments, CI and roadmap. This is a focused source review, not penetration testing or an executed installation.

## Corrected

1. Direct chat project reads/file picker and legacy writes now share generic path and secret-name exclusions, text allowlist, 64 KiB limit and link/reparse rejection with agents. Previously the direct reader and editor had differing restrictions.
2. Claude metadata/project access now rejects traversal, Windows device paths, links/reparse points, unexpected hidden paths and known secret-name patterns. Explicit .claude and .mcp.json are supported. Bounded metadata traversal and reads. These checks are filename/path safeguards, not secret scanning or protection against a hostile concurrent local filesystem.
3. Single agent now checks actual slot 0 context with the runtime's template/tokenizer, shares preflight with teams, and rejects length-truncated actions. 256-token safety margin, not exact guarantee for every chat template. Ordinary chat/vision context budgeting still needs work.
4. CI now installs the same hash-locked pypdf wheel as the installer and calls pip check, with an added PDF parsing test. Existing Windows CI only compiled/setup and tested code; it did not install the optional PDF package. Actual installation, model loading and Docker smoke tests are still not part of this CI.
5. Repair preserves the existing coherent GGUF revision by default; -RefreshModel is an explicit opt-in to a moving upstream revision. New installation still resolves upstream revision from Hugging Face and verifies LFS SHA-256. No atomic three-file model upgrade; backup before explicit model refresh.
6. Added local diagnose.ps1 with RAM/free space, NVIDIA info where available, model revision/file checks and optional full weight hash check, Python/pypdf checks and no network calls. It does not execute inference, check sandbox security or establish performance.

## Requirements reviewed

- Python 3.13.17 Windows installer: official release exists. Python 3.13.18 is a later source-only security release; do not assume installed 3.13.17 contains its fixes. Evaluate migration to a maintained binary series separately; keep current installer pin for this maintenance patch.
- pypdf 7.2.0 locked wheel SHA-256 5edb9b033dd55cecead9303370e6854c1a3b979669bde1c46024cde0228405b1 matches PyPI. 7.3.0 has been published; no unverified hash/version change in this patch. Review upgrade and security advisories, retest PDF extraction.
- llama.cpp b12973 CPU ZIP, CUDA 12.4 ZIP and CUDA runtime ZIP digests match GitHub release API metadata. No runtime upgrade without testing expert-cache and slot flags.
- Current target Windows x64, recommended 64 GiB RAM / 8 GiB NVIDIA VRAM, 50 GiB free starting estimate, 200 GB full-suite planning reserve. Minimum installer 32 GiB not proof that model fits. Actual GGUF sizes checked per download, actual context and speed depend on device. No GPU model benchmark yet.
- Optional Docker Linux backend with approved locally cached immutable images/dependencies; optional trusted SearXNG; stdio MCP servers installed separately. None automatically provisioned by this patch. Docker Desktop terms may require a license. No new inference model or Python dependency.

Sources: https://pypi.org/project/pypdf/7.2.0/ ; https://pypi.org/project/pypdf/7.3.0/ ; https://www.python.org/downloads/release/python-31317/ ; https://www.python.org/downloads/release/python-31318/ ; https://github.com/ggml-org/llama.cpp/releases/tag/b12973 .

## Outstanding before 1.0, prioritized

P0 real Windows acceptance: install/repair offline update, text+vision with actual GGUF, one/two-slot speed and quality, validate cache behavior and resource pressure. Exercise Docker recipes with approved real images and assert positive test counts/results, not just exit status. Test actual web provider. CI mocks cannot establish these.
P0 local trust boundary: backend trusts loopback origin/Host; no full multi-user auth. MCP stdio executes with host permissions; no OS sandbox, process-tree isolation or complete permission policy. Review untrusted inputs including PDFs for resource-exhaustion risks. No corporate data on an unapproved device.
P1 agent reliability: actual token budgets for ordinary chat and vision, context compaction, resumable sessions, verified task completion, durable audit and worktree conflicts. Use a representative application/QA regression suite.
P1 build completeness: pinned dependency provisioning, safe artifact extraction and verification, more stacks, larger projects; 64 KiB source cap currently excludes large legitimate lockfiles. Do not silently relax bounds. No direct unrestricted shell.
P2 memory: reviewed lessons currently use lexical ranking; no autonomous learning or weight training. Validate usefulness, data retention and per-run provenance.
P2 integrations: remote MCP/OAuth after credential security and endpoint policy; actual Tree-sitter/LSP and semantic retrieval; speculative/MTP profiles only after real hardware benchmarks.

No certification of functional parity with Claude Code/Codex. No local machine access or hardware benchmark performed by this review.

## CI follow-up

Initial 0.12.1 run 48107099074: 96/98 unit tests passed; two Windows metadata tests failed because bounded binary reads no longer normalized CRLF. Restored universal newline normalization after bounded UTF-8 decoding and added explicit CRLF regression coverage. New pipeline required before claiming validation.

Second pipeline 48107520326 passed Python/JS but failed bootstrap PowerShell parsing. 0.12.2 reconstructs bootstrap from 0.12.0 and applies revision-preserving repair with literal replacements. See PERFORMANCE.md. Validation pending.
