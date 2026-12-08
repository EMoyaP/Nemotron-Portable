# UGIA Studio 0.12 — reviewed episodic memory

This is human-curated episodic knowledge retrieval with feedback-based lexical ranking, not autonomous learning, embeddings, neural training or model weight changes.

In Agente de proyecto → Gestionar experiencias, create a short title and lesson based on an observed, verified outcome. Save explicitly. No automatic extraction of code, prompts, tool results, secrets, or permissions. Default scope is the selected project's resolved local path; explicit shared scope makes a generic lesson available to other projects. Shared lessons must not contain project-specific/private information. Storage is unencrypted local SQLite (data/agent-experiences.sqlite3). Max 200 lessons, logical retention 180 days; expired rows pruned on save. Delete via UI. Not secure forensic erasure. No cross-project transfer by default.

Enable "Recuperar experiencias locales revisadas" before a new single-agent run. Optionally include shared lessons. Retrieval scores word overlap with title/body and adjusts ranking by smoothed helpfulness from user feedback. At most two relevant lessons, bounded context; lessons may be omitted if prompt budget is tight. No model calls for ranking. Lessons are untrusted historical suggestions, never evidence of current state or permissions. Current files and actual execution results take precedence. At completion, rate a retrieved lesson useful/not useful; feedback is idempotent per run and lesson, and can be changed while run is available. No automated success labeling. No changes to permissions, parallel scheduling, SDKs or model weights. Team specialists do not retrieve this memory yet. Existing checkpoints are separate and do not provide exact resume.

CLI:
    python agent_cli.py --project sample --experience "Review Python tests"
    python agent_cli.py --project sample --experience --shared-experience "Review Python tests"

UI manages lessons and ratings. Tests cover project separation, opt-in, relevance, feedback ranking, deletion and bounds. Actual Qwen4 task quality improvement is not demonstrated; benchmark with and without memory. No extra models or packages.
