# UGIA Studio 0.15 — reviewed persistent document memory

This is bounded lexical retrieval of reviewed public documentation excerpts, not a full-document vector database, automatic crawler or semantic GraphRAG. No embeddings, extra model or external dependency. Database: data/agent-documents.sqlite3 (unencrypted, project scope is hash of resolved local project path; not a security sandbox).

## Workflow

1. Configure optional approved public documentation reader as described in CODE-WEB-ENGINE.md and INTEGRATIONS-0.13.md. Start a single-agent run. Review each web_read request before authorizing the fetch.
2. After retrieval, use "Revisar documentación de esta ejecución" in the agent panel. Inspect actual URL, excerpt, reader, timestamp and hash. Save only material you are allowed to retain. The explicit save is separate from network approval. No automatic storage of fetched pages, search queries, private project files, model output or user conversation. Public text may still contain sensitive information or malicious instructions.
3. In a subsequent run in the same project, enable "Consultar documentación pública guardada del proyecto". The agent can use doc_lookup to retrieve relevant excerpts. No network access for this action. Current-run evidence is preferred; up to two total results. Saved passages are historical and untrusted; cite URL and fetch date and verify fresh evidence if version-sensitive.
4. "Biblioteca documental" lists saved documents for selected project, displays content and allows explicit deletion. No cross-project sharing. Existing observations in an active run are not erased by deleting a database row. No guarantee of forensic deletion.

CLI: python agent_cli.py --project my-app --documents --review-documents "Review Python test conventions using previously reviewed documentation and consult public docs if needed"
Flags apply to single-agent mode. At end, review each fetched excerpt and type YES to retain. No external API or automatic download.

## Bounds and freshness

100 saved URLs per project, 500 total. Maximum 2600 characters per original fetched excerpt; at most 900 characters per saved retrieval result; only most relevant overlapping window. 7 days marks historical excerpt stale; 90 days excludes it from retrieval. Expired records pruned on later save or manually deleted. Same URL updated only by explicit approval of a fetched excerpt with current-or-newer timestamp; verified excerpt SHA-256 binds user review and detects accidental content modification, not publisher authenticity. URL and timestamp retained. No full web page or document-version guarantees; operator must verify source. Local retrieval works without network. Does not grant new permissions, create cross-project memory or bypass approved web calls. User may choose not to retrieve saved text.

## Performance

Bounded SQLite queries and rare-term lexical weighting use CPU only. Reduces repeat web reads and allows focused excerpts rather than entire pages; no speedup claimed without actual task tests. Database storage is logically bounded by row limits, not an exact file-size guarantee. The native code graph remains independent. No automatic vector indexing, semantic embeddings, persistent full-page corpus, external MCP service or browser integration bundled. Tests cover scoping, freshness, hashes, deduplication, snippets, opt-in and approval separation; actual real Qwen4 and external readers remain untested.

Next: skill management/recommendations, reviewed install flow, license and integrity metadata, then isolated event-driven work and MTP experiments.
