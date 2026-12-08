# UGIA Studio 0.9 — execution, context, checkpoints

## Isolated test runner (opt-in)

The ordinary Agent Engine can propose the fixed python-unittest test profile. It must be reviewed and approved. No arbitrary shell, no installation of Docker, no image pull, no remote daemon, no host execution fallback. Requires an already installed, trusted local Linux Docker engine and a locally available approved Python image pinned by digest. Configure UGIA_TEST_IMAGE in your environment before launching Studio; use the verified digest of your existing image, in the form python@sha256:<64 lowercase hex characters>. The image must already exist locally. No credentials, ports, Docker socket or network access inside container. Docker Desktop licensing depends on its terms and organization; no claim that its use is always free.

The runner copies eligible bounded project files to a temporary directory after confirming the approved manifest hash, mounts it read-only, runs unittest discover -s tests -v with non-root user, read-only root filesystem, 2 CPU limit, 1 GiB memory, 128 processes, bounded output and 120 s process timeout. It attempts force removal by unique name on completion/timeout. If cleanup is not confirmed it reports failure. A zero-test or missing test summary is not marked passed. The reported count comes from unittest output, not an independent attestation. Local Docker/Linux-container isolation is not a guarantee against engine vulnerabilities. Review the full snapshot manifest; filename exclusions are not secret detection. No host repository writes. Test frameworks requiring additional dependencies or writable project files are not yet supported; missing imports are test failures, not successes. The native runtime is not installed or tested here. Specialists still cannot execute tests or mutate files.

## Context

Root AGENTS.md, CLAUDE.md and selected skill compatibility are retained. The agent can list skill descriptions and load one bounded skill on demand, and request scope for a file. Nested AGENTS.md and CLAUDE.md on ancestor paths plus simple paths frontmatter in .claude/rules are recognized. Supported glob subset: literal paths, *, ?, ** as a full segment; no brace expansion, negation, inline YAML arrays or full Claude semantics. Rules are instruction data, not permissions. For an edit whose path has scoped instructions the engine requires the current scope to have been loaded. The latest scope and active dynamic skill are included in prompt; character budgets remain bounded. LSP/tree-sitter and large-scale code graph are pending. Team specialists may load scope/skills but cannot change project files.

## Checkpoints

In Agente de proyecto choose Guardar checkpoint and explicitly confirm local storage, or run CLI with --checkpoint. Stores objective, plan, summary and recent action metadata in local SQLite; up to 30 records, 30 days logical retention (pruned on save). No raw tool results, pending approvals or execution tokens. Content may still be sensitive, not encrypted. Recover goal/summary into a new agent run, inspect current project, reselect skill as needed, and confirm every new action. It is not exact resumption or rollback. Delete via UI. SQLite deletion is not forensic erasure. No automatic storage of team runs; existing export remains available.

## Validation

Automated tests mock Docker calls and verify command constraints, approval, digest invalidation, no-host-fallback, scoped rules and checkpoint storage. Real container isolation and actual Qwen4 behavior must be tested on Lenovo; never enable a new execution profile merely because unit tests pass. No extra inference model or Python package required.

## Evaluation starter

Team metrics now include reported prompt/completion tokens, inference calls with usage and elapsed round time. With Studio running, explicitly compare modes on an authorized disposable project:

    python benchmark_team.py --project sample --objective "Review the API error handling" --count 2 --repeat 2 --output comparison.json

The output is local and can contain private summaries. Review correctness and evidence manually; independent plans may vary. No automatic tuning, quality score, GPU sampling or claim of equivalence. The benchmark is not executed during CI.
