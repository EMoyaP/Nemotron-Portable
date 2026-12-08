# Worktree Engine 0.21.0 — operator-controlled foundation

Requires trusted installed Git with support for worktree list --porcelain -z and rev-parse --path-format. Use an ordinary clean Git checkout and a dedicated existing workspace directory outside and separate from the source checkout. Do not use untrusted repositories, concurrent external Git/checkout operations, or shared writable workspaces. The operator owns both paths. A worktree shares Git metadata and objects; it is not a filesystem sandbox or a defense against malicious local software.

    python worktree_cli.py create --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --approve
    python worktree_cli.py inspect --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --id ID
    python worktree_cli.py remove-clean --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --id ID --approve

Each creation gets a random ID, a manifest recording the pinned base commit, and a detached checkout. Source HEAD/working files are not changed. Inspect returns bounded tracked diff plus status (untracked and ignored paths only, no content), reports source base advancement and checks the registered checkout identity. It does not merge or apply anything. Removal refuses dirty, untracked or ignored content, does not force or recursively delete, and preserves metadata. Creation failures retain metadata for manual recovery; do not blindly prune or delete.

Git calls use fixed argv, local Git only, no shell, protocol disabled, no lazy fetch, hooks redirected to an empty temporary directory, global/system config ignored, and common risky local filter/include/partial clone settings rejected. Git itself and the repository must still be trusted. No guarantees against races with other processes, malicious repository metadata, Git vulnerabilities, ignored content created concurrently, or all possible Git configurations. No automatic agent access, writes, commits, merges, push, deletion of changed worktrees or background execution. Current Team specialists remain read-only.

Tests exercise real Git fixture creation, isolation, diff, source advance and cleanup refusal. Windows and Linux execution require actual CI results. Next: integrate narrowly scoped reviewed agent writes, bounded conflict detection, per-file approval and safe integration, persistent recovery, then measured concurrent tasks on the target hardware.


## 0.21.1 — isolated writing teams (CLI/API foundation)

Windows CI for 0.21.0 succeeded (48143553260). Start Studio normally; select a clean ordinary Git project under its configured project root. Provide a reviewed task JSON file containing two to five assignments with unique roles and one to eight exact relative writable files each. Example:

```json
[{"role":"implementation","objective":"Implement the feature","paths":["feature.py"]},{"role":"qa","objective":"Add independent tests","paths":["tests/test_feature.py"]}]
```

    python writing_team_cli.py --project my-project --objective "Implement and test feature" --tasks assignments.json --approve-worktrees

Use --sequential to limit inference to one slot. The existing server team_round holds the shared inference lease and uses the adaptive admission policy (maximum two simultaneous inference slots) without another model. The CLI approves each edit or patch separately. Agents may read eligible project files and write only the exact allocated paths inside their own detached worktree. Case-insensitive and parent-path overlaps are rejected before creating worktrees. No MCP/web/build/test execution in writer mode (syntax checks only); ordinary agent/team behavior unchanged. The source must remain clean at the same HEAD for new rounds/approved edits. The server rechecks worktree identity and out-of-scope changes before executing them. Worktrees are kept under DATA/agent-worktrees, outside the selected project, with per-worktree manifests. Stop other programs modifying the repositories and trust the local repository/Git; this is not a filesystem sandbox or cross-process lock. The app uses its existing loopback trust boundary, not new authenticated user identity.

Review after completion/cancellation: tracked diff and status per worktree, actual changed paths and same-path conflict flags. Untracked paths are listed but not included in tracked diff; review their contents separately. No semantic merge detection, automatic commits, merge, apply, deletion or integration. The team is in-memory; manifests and changes survive restarts, not agent state or approvals. Use worktree_cli to inspect retained checkouts after restart, and do not delete dirty ones. A failed partial creation retains its artifacts for manual recovery. CLI/API only; no new web panel yet. New tests exercise real local Git plus scripted model actions and per-edit approval, not real Qwen4 parallel performance. CI and target validation pending. Next: reviewed integration and exact recovery.


## 0.21.2 — reviewed integration candidates

0.21.1 Windows CI 48144524181 succeeded. After all writers stop, use their managed worktree IDs and assigned paths from the review, in a JSON array such as [{"id":"ACTUAL_ID","paths":["feature.py"]}]. Run from the trusted local installation/source checkout with the same project/workspace (DATA/agent-worktrees for writer teams). Stop external edits and close active Studio tasks before proceeding.

    python integration_cli.py preview --project PROJECT --workspace WORKSPACE --assignments assignments.json
    python integration_cli.py stage --project PROJECT --workspace WORKSPACE --assignments assignments.json --review-sha256 REVIEW_HASH --approve-stage
    python integration_cli.py validate --project PROJECT --workspace WORKSPACE --id CANDIDATE_ID --profile python-test

Preview includes full bounded UTF-8 content/diffs (including new files) and hashes of old/new content, original HEAD, assignments and worktree IDs. Stage recomputes the exact review and creates a separate detached candidate only with explicit consent. Rejects path overlaps (case/parent), out-of-scope changes, staged/ignored/type/deletion or metadata-only changes, stale source base and changed review. Up to 40 files, 512 KiB serialized preview; existing source must be clean. Candidate manifest identifies exact reviewed content; partial candidates are preserved, not silently deleted. Validation rechecks candidate and original, then delegates to the existing fixed offline Docker build engine after separate explicit approval; inspect actual logs and coverage. No automatic publication, merge, changes to original source, rollback deletion, semantic conflict resolution, or team session recovery. CLI only; tests use real Git and mocked build delegation. Actual Docker integrated-candidate and Qwen4 acceptance pending. Reports may contain private code; keep local. Worktrees share Git metadata, not a security sandbox; no concurrent external modifications supported.


## 0.21.3 — opt-in stable-boundary writer recovery

0.21.2 Windows CI 48145130441 succeeded. Add --persist when starting a writing team to authorize local unencrypted SQLite checkpoint metadata/history. Each completed round, edit decision and cancellation records a stable boundary; an in-flight marker is committed before the operation. Journal revisions prevent stale instances from starting another journaled operation after recovery. Keep a single Studio process and no external modifications; this is not a cross-process Git lock or crash-atomic transaction across Git and SQLite.

    python writing_team_cli.py --project my-project --objective "Implement feature" --tasks assignments.json --approve-worktrees --persist
    python writing_team_cli.py --project my-project --list-checkpoints
    python writing_team_cli.py --project my-project --resume TEAM_ID --approve-recovery
    python writing_team_cli.py --project my-project --delete-checkpoint TEAM_ID --approve-deletion

Resume only stable running boundaries, after verifying source HEAD/clean state, registered worktree IDs, assigned file hashes, instruction hash and out-of-scope paths. Pending edit proposals, approval decisions/tokens, raw observations, full-read grants, scopes, loaded skills, cache and adaptive calibration samples are not restored. Recovered agents get new IDs; previously rejected workers remain cancelled. Preserve plan, steps, history, completed edits and metrics; require fresh reads for patches and new approval for any new edit. Discarded pending proposals consume their prior step; exhausted runs become limit. The checkpoint is not an exact model-context or token-level resume. A crash during a journaled operation blocks automated recovery; inspect retained worktrees manually. Failure after creating worktrees but before initial checkpoint likewise retains worktrees. Max 30 records; delete explicitly without deleting worktrees. Checkpoint metadata (including objectives, summaries and event descriptions) may contain private information, is unencrypted, and is not tamper-proof; deletion is not secure erasure. CLI/API only. CI and actual Qwen4/Windows interruption acceptance remain pending.
