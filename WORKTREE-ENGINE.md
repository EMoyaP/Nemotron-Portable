# Worktree Engine 0.21.0 — operator-controlled foundation

Requires trusted installed Git with support for worktree list --porcelain -z and rev-parse --path-format. Use an ordinary clean Git checkout and a dedicated existing workspace directory outside and separate from the source checkout. Do not use untrusted repositories, concurrent external Git/checkout operations, or shared writable workspaces. The operator owns both paths. A worktree shares Git metadata and objects; it is not a filesystem sandbox or a defense against malicious local software.

    python worktree_cli.py create --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --approve
    python worktree_cli.py inspect --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --id ID
    python worktree_cli.py remove-clean --project PATH_TO_PROJECT --workspace PATH_TO_SEPARATE_WORKSPACE --id ID --approve

Each creation gets a random ID, a manifest recording the pinned base commit, and a detached checkout. Source HEAD/working files are not changed. Inspect returns bounded tracked diff plus status (untracked and ignored paths only, no content), reports source base advancement and checks the registered checkout identity. It does not merge or apply anything. Removal refuses dirty, untracked or ignored content, does not force or recursively delete, and preserves metadata. Creation failures retain metadata for manual recovery; do not blindly prune or delete.

Git calls use fixed argv, local Git only, no shell, protocol disabled, no lazy fetch, hooks redirected to an empty temporary directory, global/system config ignored, and common risky local filter/include/partial clone settings rejected. Git itself and the repository must still be trusted. No guarantees against races with other processes, malicious repository metadata, Git vulnerabilities, ignored content created concurrently, or all possible Git configurations. No automatic agent access, writes, commits, merges, push, deletion of changed worktrees or background execution. Current Team specialists remain read-only.

Tests exercise real Git fixture creation, isolation, diff, source advance and cleanup refusal. Windows and Linux execution require actual CI results. Next: integrate narrowly scoped reviewed agent writes, bounded conflict detection, per-file approval and safe integration, persistent recovery, then measured concurrent tasks on the target hardware.
