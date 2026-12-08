# UGIA Studio 0.13 — integrations and measured efficiency

Independently written patterns from upstream projects. No external binaries, source code, models or licenses bundled. No automatic installation, background GitHub listener or cloud service.

## Codebase Memory MCP

Upstream: https://github.com/DeusData/codebase-memory-mcp (MIT). Native Windows support, persistent graph, Tree-sitter/Hybrid LSP, 17 tools per upstream README. Upstream default may index/watch automatically; do not install hooks or grant access to confidential projects without review. Obtain an approved release executable, verify publisher provenance/hash and inspect its runtime configuration. Use binary-only installation path if needed; avoid automatic agent configuration. Disable watch/auto-index in upstream config when not wanted, following docs/CONFIGURATION.md. UGIA does not sandbox this host executable.

    python integration_setup.py --codebase-memory "C:\tools\codebase-memory-mcp.exe" --sha256 <verified-executable-sha256>

This only prints a config snippet. Manually merge into selected project's .mcp.json preserving entries. New optional UGIA-specific ugia_sha256 validates executable at review and approval; no transitive dependency attestation or protection against hostile local concurrent changes. Use mcp_list then reviewed mcp_call (index_repository, search_graph, check_index_coverage as actually announced). Read schemas and scope carefully; never assume index completeness. Existing client starts fresh stdio session per approved operation, not a long-lived daemon integration. External compatibility/real indexing untested. External tool not granted to specialists.

Native fallback improved independently: shared thread-safe graph within one team, content-hash reuse of AST/lexical parsing after refresh, reverse-import impact and candidate test files. In-memory, still bounded, not full Tree-sitter or semantic graph. Disk scanning still occurs on refresh; actual speed gain unmeasured.

## Hardware/admission

Inspired by https://github.com/midudev/canirun.ai. Repository license not verified; no source reused. /api/performance includes logical CPU count, architecture, RAM and configured slots. Adaptive team admission compares two measured rounds at each concurrency if available, using comparable average prompt/output lengths and completed calls per wall second. Two slots only when observed gain is >=15% after calibration; otherwise serial. Memory/error guard remains first. Small sample heuristic; not controlled benchmark and may never calibrate on short runs. No automatic hardware profile restart, model download, or guessed tokens/sec.

## Firecrawl Local (optional)

Upstream https://github.com/firecrawl/firecrawl/tree/main/apps/local ; repository AGPL-3.0. No redistribution/embedding; separately installed local service. Read exact local configuration docs. Configure FIRECRAWL_CLOUD=off on server (default can fall back to cloud), bind loopback only, do not enable allow-private. Run trusted firecrawl-local serve per upstream docs; UGIA assumes service on selected port is genuine, cannot independently enforce server cloud/redirect/subresource settings. Optional browser adds load; consider browser never when resource constrained. Do not configure this integration on sensitive networks unless authorized. Direct original reader remains default. Example in separate PowerShell before starting Studio:

    $env:UGIA_FIRECRAWL_PORT='3002'
    $env:UGIA_DOC_HOSTS='docs.python.org,developer.mozilla.org'

web_read approval shows selected service/URL; only fixed local POST /v2/scrape markdown route, public host/DNS check, response cap, discard explicitly cloud-labelled or redirected results, no fallback on failure. Server may fetch redirects/subresources before UGIA can reject output. No automatic crawl, map, cloud search or upload. doc_lookup reuses approved excerpts within current run only, not persistent documentation database. Local mode uses SearXNG for separate optional search. Actual service interoperability untested.

## Skills and autonomy

Autoskills https://github.com/midudev/autoskills LICENSE CC BY-NC 4.0: no code or skill registry copied. Native skill_suggest ranks existing project-local descriptions against query; user/operator installs vetted skills separately. No registry download or automatic installation. Load remains bounded.

DeepSeek https://github.com/DeepSeek-ai/dsh-superagent-prototype (MIT) is a research prototype; event-driven GitHub work items remain a future feature. Require explicit event allowlist, per-repository authorization, deduplication, isolated worktrees, reviewed PR publication, credential handling and resource budgets first. No webhook listener or autonomous task queue added in this release.

## Speculation and learning

Pinned llama.cpp b12973 documents --spec-type ngram-simple; launcher -ExperimentalNgram is explicit opt-in, no new model. Compare task time and output quality, restart without flag on problems. MTP requires verified model/backend support and measurement; not activated. Experience Engine unchanged; no neural training. No hardware autotuning or learning claims beyond measured admission heuristic.

CI covers synthetic graph, skill, pin, approval routing and scheduler cases. External services, Qwen4, speedups and speculative decoding on actual device require real validation. This is a partial implementation of the revised roadmap, not completion of all planned versions.

0.15 update: [DOCUMENT-MEMORY.md](DOCUMENT-MEMORY.md) adds opt-in reviewed persistent excerpts; direct/Firecrawl retrieval still individually approved and external integration still requires operator configuration.
