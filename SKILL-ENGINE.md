# UGIA Studio 0.16 — reviewed local skills

The new Skill Intelligence panel detects root manifest hints and selected package.json dependencies, ranks existing .claude/skills/**/SKILL.md metadata against the objective and detected stack, previews exact normalized UTF-8 text, shows declared source/version/license and heuristic risk hints, and records an explicit SHA-256 review. It does not install or update remote skills, execute scripts, certify licenses, evaluate arbitrary YAML, or guarantee absence of prompt injection.

1. Open a project in Agent Engine and enter the objective.
2. Open Skill Intelligence. Inspect the technologies and ranked installed skills. Select one to read its complete bounded SKILL.md (up to 6000 characters).
3. Review its provenance, license, instructions and any scripts separately. Approve only the exact text. The local SQLite store contains path, project scope hash, reviewed text hash and time, not the content. Maximum 500 approvals.
4. Enable "Solo skills dinámicas revisadas" and clear the initial QA skill selection. In this mode, the single agent lists/suggests only reviewed matching skills, and dynamically loads only a text snapshot whose current SHA-256 equals the review pin. Changed text requires new approval. Revocation affects future loads; already loaded snapshots/observations are not retroactively erased. The usual 9000-character combined instruction budget applies.
5. CLI: python agent_cli.py --project my-app --strict-skills "Implement a Python unittest suite". Review using UI first. Strict mode is optional and currently applies only to single-agent dynamic skill loading. Existing compatibility mode, root instructions/rules, chat and teams are not covered by this pin policy. No permissions are added by any skill.

Risks: local trusted project and same-user boundary; no isolation from a hostile concurrent filesystem; a SHA-256 pin proves equality to reviewed text, not upstream authenticity. Declared metadata may be false. Heuristics are incomplete and may produce false positives. Do not copy or automatically install noncommercial or unlicensed skill registries. Autoskills is an inspiration, not bundled.

Performance: manifest hints and lexical ranking; no model call or extra Python package. Only one selected dynamic skill enters context. Catalog and file reads are bounded. Actual relevance/latency/quality improvement remains to be measured.

Maintenance: corrected POST route shadowing of select_project, which could break existing document/experience routes. Added handler routing regression tests.

Next: event-based task queue with explicit authorization and isolated execution; then measured speculative decoding, feedback-based learning and acceptance.
