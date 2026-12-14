---
name: claude-orchestrator
description: Delegate implementation to one to three local Claude Code workers in isolated Git worktrees. Codex owns decomposition, verification and integration.
---

# Claude orchestrator

Read [the shared runner guide](../claude-agent/references/runner.md). Confirm the entire tracked checkout may be exposed to Claude. Inspect the intended base, project instructions, constraints and tests. Use a clean checkout. Preserve dirty work and never stash it automatically.

Partition the feature into independent assignments with disjoint exact owned files, shared interface contracts and acceptance tests. Serialize dependent work in subsequent runs on an integrated base. Run `implement` with the workers request. For status or cancellation use the runner commands and the printed run path.

Require all workers complete. Inspect each numbered status.json, tree and changes.patch against the recorded base, including additions, deletes and file modes. Independently validate the changes in an integration worktree at that base using `git apply --check` then `git apply` with all patch paths. Run relevant project tests and review the combined diff. Claude cannot run commands. Resolve conflicts yourself within scope.

Integrate verified changes into the requested checkout only when authorized and still on the same base with no overlapping edits. Check patches again before application. Do not commit, merge or push without authorization. Report worker outcomes, tests, limitations and retained worktree paths. Preserve failed or unreviewed work. After verified integration clean up only your own disposable trees following the runner guide.
