# UGIA Studio 0.17 — controlled event-driven work items

This is a local persistent event intake/queue and an operator-driven read-only team runner. It is not a GitHub App, webhook server, polling bot, write-capable autonomous agent or automatic PR publisher. No GitHub token, remote API, background listener, deployment or write tool. Events are imported explicitly as reviewed descriptions by the user; remote metadata does not grant authorization. Source types: manual, github_issue, github_pull_request, ci_failure. Choose a stable event revision ID to deduplicate. A duplicate with different text is rejected.

Start Studio, use the configured Python executable if not on PATH. Create an authorized local project and a UTF-8 text file containing a bounded public/private-to-this-device task description (no secrets). Examples:

    python work_cli.py --project my-app enqueue --source github_issue --event-id issue:42 --description-file issue42.txt
    python work_cli.py --project my-app list
    python work_cli.py --project my-app run ITEM_ID
    python work_cli.py --project my-app continue ITEM_ID
    python work_cli.py --project my-app cancel ITEM_ID
    python work_cli.py --project my-app interrupt ITEM_ID
    python work_cli.py --project my-app delete ITEM_ID

Each mutation and execution requires explicit operator consent. Run starts a two-specialist read-only team using existing adaptive local inference and shared index. CLI submits bounded rounds synchronously; stopping CLI submits no further rounds, not necessarily cancellation of an in-progress request. Existing team permissions remain, no build/test execution, edits, MCP or external web access. User can continue/cancel. Only one running queue item globally; other normal work can contend for local inference lease. No background loop.

SQLite agent-work.sqlite3 under data/ is unencrypted; contains explicit task description, IDs, state, time, team binding and final numeric metrics, no persisted model summaries or code observations. Project scope and global 200-row limit; remove terminal rows explicitly. Crash/restart may leave running item whose volatile team expired; mark interrupted explicitly, create a new revision ID for a retry. No silent replay. Manual approval is not authentication against same-user local processes. Existing root instruction/rule trust boundaries apply. Tests verify deduplication, scoping, state transitions and recovery; live inference and event connectors untested.

Further phase 0.17 work: authenticated GitHub integration with event validation and repository allowlist, isolated write worktrees and reviewed diffs/PRs; no automatic issue/comment execution. These require explicit permissions and realistic integration tests. No feature parity claim.
