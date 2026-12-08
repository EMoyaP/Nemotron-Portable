# UGIA Studio 0.10 — Code Intelligence and Web Knowledge

## Build new projects

Use Agente de proyecto → Crear proyecto vacío, select it, describe your desired architecture/language/framework, and choose a step budget (12, 24, 48). CLI:
    python agent_cli.py --new-project my-app --steps 48 "Create a small REST API in Go with tests and README"

Files remain UTF-8 text, <=64 KiB per file, explicit individual approvals, current path rules, no hidden files or binary writes. New extensions and known build filenames support more stacks (C#, Go, Rust, Kotlin, Swift, Dart, PHP, Ruby, C/C++, JS/TS and others). Code generation depends on the local model; not every language/technology or SDK is supported. A project may need more than one agent run. No dependency installation, SDK auto-download, arbitrary terminal, deployment or universal compiler. Only the existing optional reviewed isolated Python unittest profile is wired for real execution. The code index and static checks do not prove build success.

## Code Intelligence

repo_map detects file language and build manifests; repo_query ranks paths, symbols and source terms and adds local import neighbors. Python AST, heuristic symbols for other languages; local Python and relative JS/TS import edges when unambiguous. Bounded in-memory index: <=600 eligible files / 8 MiB, source vocabulary from first 12K characters per file; refresh after 15 seconds and invalidate after approved edit. Existing safe-file restrictions apply. This is a lightweight lexical code graph, not Tree-sitter/LSP, a full call graph, embeddings, or semantic compiler. Unresolved/ambiguous imports are omitted; reread actual files before modifying. Specialists can use the index in parallel; still read-only.

## Optional connected mode

Default OFF, no new model or paid API required. Configure a trusted SearXNG instance with JSON format enabled. SearXNG is open-source; instances and upstream engines may impose costs, limits or unavailable results. UGIA does not install or operate the service automatically. See https://docs.searxng.org/dev/search_api.html.

From PowerShell before starting Studio (examples, use only a service you own or explicitly trust):
    $env:UGIA_SEARCH_URL = 'http://127.0.0.1:8888/search'
    $env:UGIA_DOC_HOSTS = 'docs.python.org,developer.mozilla.org,go.dev,doc.rust-lang.org,learn.microsoft.com'
    .\installer\launch.ps1

A public trusted HTTPS SearXNG /search endpoint can be configured instead. The loopback HTTP exception is only for the exact configured search endpoint (127.0.0.1, explicit nonprivileged port). Public documentation is fetched only over HTTPS from exact allowlisted hosts. No redirects, URL credentials, arbitrary query strings on document fetches, cookies, or ambient proxies. Public DNS addresses are validated and connection is pinned with normal TLS hostname checks. Responses <=512 KiB; excerpts and results bounded. HTML stripping is basic, not a browser or prompt-injection guarantee. Sites that require JS, authentication, PDFs, or redirects may be unavailable.

The main agent can propose web_search when knowledge is missing and web_read for a source. Each exact query or URL requires human approval, expires after five minutes, and counts toward a four-request budget. Search result snippets are untrusted; cite original URLs and verify versions. Specialists have no network tools. User must review requests for private code, identifiers and secrets; no automatic project upload. Even public queries are sent to the search provider and potentially its upstream services; IP address and query can be logged. Keep the feature disabled on private/corporate projects without permission. Disable by removing both environment variables before restart:
    Remove-Item Env:UGIA_SEARCH_URL,Env:UGIA_DOC_HOSTS -ErrorAction SilentlyContinue
Local model inference remains local.

## Tests and limitations

Unit tests mock web network requests and verify approval, URL restrictions, private-address rejection, configuration change and source extraction; they do not prove live provider compatibility or security against every attack. Test real SearXNG on the intended device before use. Local code graph tests validate known relationships, not general program comprehension. No real model build benchmark or parity with Claude Code/Codex established. No upstream code copied.

## 0.11 update

The new [Universal Build Engine](BUILD-ENGINE.md) provides 13 optional fixed offline recipes for seven families; build and tests require approved local images/dependencies. Generation remains broader than actual executable support.
