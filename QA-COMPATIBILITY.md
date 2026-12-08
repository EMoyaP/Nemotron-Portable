# UGIA Studio · Claude Code compatibility (0.4.0)

This is a first compatibility layer, not a Claude Code replacement. It uses no Anthropic API or cloud inference.

## QA mode

Copy an authorized project folder into data/projects (or NEMOTRON_PROJECTS). Keep CLAUDE.md, .claude/ and .mcp.json. Open QA / Claude Code, discover projects, inspect the inventory, select a skill and optional reference files, then use QA mode. Project root and one immediate subdirectory level are discovered. Global rules and CLAUDE.md are included; path-conditioned rules are detected but not applied. The skill frontmatter reader supports simple scalar name and description. No auto-discovery of user-level ~/.claude, nested CLAUDE.md, plugins, @imports, slash commands, agents or hooks execution. Agents and commands are inventoried only. The context is capped at 42,000 characters; reduce it rather than silently truncating. Scripts are not run.

## MCP stdio

The panel imports project .mcp.json entries with command/args/env. The client uses newline-delimited JSON-RPC, initialize/initialized, tools/list (bounded pagination) and tools/call for 2025-11-25 and compatible handshake-era revisions. Start an installed server only after the user reviews and approves the launch; a new approval is needed for each tool invocation, with a single-use token expiring in five minutes. The exact executable/arguments/environment are held in memory. Environment variable substitution supports ${VAR} only. No shell is invoked by the client. On Windows use node.exe plus an installed script, python.exe plus a script, or a native executable; .cmd/.bat wrappers are not supported. The server process is not a security sandbox, can launch children, can use network and access host-user files. Only trusted, company-approved servers should be used. Do not copy company credentials to personal hardware. Configured environment names are shown without values; do not put credentials in command args. Server results are not automatically fed back or executed; the user may explicitly paste them as data. Remote HTTP/SSE, OAuth, resources/prompts, notifications, sampling and autonomous tool loops are not implemented. Some servers require persistent sessions; this client starts a fresh process for each approved operation.

## QA acceptance

For Bruno CLI or Playwright, install the authorized local MCP server exposing the relevant tools, then inspect its catalog and approve specific calls. The graph of knowledge can be queried through a compatible stdio MCP server; no graph is included. Direct terminal execution, actual QA framework integration and company SSO are pending. No claim of equivalent quality to Claude Code. Validate with the same test tasks, expected results, real evidence and traceability. The test fixture exercises real stdio JSON-RPC against a local simulated server, not Jira, Zephyr, Confluence, Bruno or Playwright. Run python -m unittest discover -s tests -v.

## 0.8 update

Root AGENTS.md is included by the context builder. Team Engine supports independent read-only specialists, optional selected QA skill, and synthesis. It never automatically launches MCP or writes files. Existing single agent can use approved MCP. Nested scoped instructions, automatic hooks and HTTP/OAuth are still pending.

## 0.9 update

The Agent Engine can inspect simple nested instructions and path-conditioned rules using scope, and load a bounded skill dynamically. This is a limited subset, not complete Claude Code compatibility. No automatic hooks or remote MCP.
