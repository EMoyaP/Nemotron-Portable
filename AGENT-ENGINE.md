# UGIA Agent Engine 0.7 — first controlled runtime

An in-process, standard-library Python agent for local llama.cpp, sharing the existing Studio backend. No new packages, runtime downloads or cloud inference. This version deliberately uses the existing permission mechanisms instead of bundling OpenCode or Codex before their offline model integration and sandbox are validated.

## Usage

Start Studio normally, open **Agente de proyecto**, choose an authorized project within data/projects, enter an objective and start. Optionally select a QA skill in the existing QA panel and tick the use-skill checkbox. The browser requests one step at a time; the server enforces the step budget (2–12). First action must be a plan. The model can list/search/read bounded UTF-8 project files, parse Python/JSON without executing them, propose a new text file, replace a small fully read file or patch one unique exact text fragment in a larger file, and discover or invoke configured MCP stdio tools. The model gets the actual tool results for follow-up reasoning. Each write and each MCP operation pauses for explicit approval. Decline stops the run. Closing the UI does not undo approved operations. Stop is cooperative, not interruption of an ongoing inference or MCP call.

CLI while the local backend is running (port 8765):
    python agent_cli.py --projects
    python agent_cli.py --project my-project "Inspect the code and propose fixes"
    python agent_cli.py --project my-project --skill .claude/skills/documentaQA/SKILL.md "Review documentation"

Logs can be exported from the agent panel. Runs are in RAM, up to 6, expire after an hour of inactivity; not resumed after backend restart. Audit lists actions, not full tool output. Recent observations are bounded and omissions are indicated to the model. The context budget is character-based, not a model tokenizer; reduce instructions if needed. No automatic KV disk snapshots for agent inference. Model completion is not proof of task success. Python/JSON syntax checks do not run the project or its tests.

## Safety and limitations

Only select trusted single-user local projects. Project files and MCP results are untrusted inputs; model instructions never authorize actions. New paths use the existing text-file edit allowlist; hidden files, traversal, known sensitive filename patterns, links and reparse points are excluded from generic tools. This is not a comprehensive secret scanner or an operating-system sandbox. Claude project instructions are loaded via the existing selected-skill compatibility path. An approved MCP server is executable code with your OS user's permissions, can access external systems and credentials, and is not sandboxed. Review full diffs and MCP configurations/arguments before approval. Imported project configs cannot start processes without approval. Use no company data or credentials on an unapproved device. Do not run Studio in an untrusted multi-user environment. A rejected operation stops the agent. External concurrent edits remain unsupported. No arbitrary shell, automated Git commits, test execution outside approved MCP, HTTP/OAuth MCP, hooks, nested scoped rules, persistent agent sessions, parallel agents or LSP yet.

## Validation

Tests exercise the runtime with simulated inference and tools; they do not prove Qwen4 reliably selects actions or reproduces Claude Code/Codex. Validate with the actual GGUF and authorized projects on the target Windows laptop. Compare task completion, accuracy, time, tool calls, safety and rework. Use a disposable project and check proposed/approved modifications, denial, invalid actions, cancellation, and MCP results. The existing model, memory and expert profiles are unchanged.

## 0.9 update

The agent supports `test` (approved isolated Python unittest only), `scope`, `skills`, `load_skill` and explicit checkpoint storage. See [EXECUTION-CONTEXT.md](EXECUTION-CONTEXT.md) for restrictions; this is not a general shell or exact persistent run resumption.

## 0.10 update

Use explicit empty-project creation and up to 48 steps (default 12); repo_query, expanded text extensions, web_search/web_read with per-request approval. See [CODE-WEB-ENGINE.md](CODE-WEB-ENGINE.md). No new execution permissions for specialists.
