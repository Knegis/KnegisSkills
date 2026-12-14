---
name: claude-review
description: Get an independent Claude Code review of selected Git changes against the original assignment. Codex verifies each finding without applying fixes.
---

# Claude review

Read [the shared runner guide](../claude-agent/references/runner.md). Identify the requested baseline and scope using Git status and diff. Enumerate exact paths including both sides of renames, deletions and any requested untracked additions. Exclude unrelated changes and disclose omissions. For a branch review enumerate paths between the merge base and HEAD and pass the merge-base commit with `--base`. This pins source and diff to committed objects. For the latest commit use `--base HEAD^`. For staged changes use `--target staged`. By default compare the working tree with HEAD and include staged.diff and unstaged.diff separately. Enumerate both components even if their net diff is empty. Check the target recorded in baseline.json before reporting.

Run `review`. Give Claude the original requirements, constraints, known checks and implementation claims labeled as unverified. Tell it to inspect changes.diff and source/ in the snapshot. Include relevant supporting files. Identify which files are context only. Avoid priming Claude with your own suspected findings.

Read the report, compare each finding with the frozen evidence and current source, and reproduce where feasible. Flag drift. Report confirmed findings by severity with path, line, impact and suggested remedy. Separate disputed items, coverage gaps and unverified checks. Never treat an incomplete run as approval. Do not apply fixes.
