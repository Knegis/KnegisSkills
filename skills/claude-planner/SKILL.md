---
name: claude-planner
description: Plan an implementation with Claude Code through independent drafts, mutual critique and a final review. Stop before implementation.
---

# Claude planner

Read [the shared runner guide](../claude-agent/references/runner.md). Use one run directory and three calls.

1. Inspect the requested scope. Write your own draft to a private file outside the selected inputs before reading Claude's proposal. Run `draft` with only the original requirements, constraints, applicable repo instructions and selected files. Do not include your draft.
2. Critique Claude's proposal independently against the code. Run `critique --run RUN` with your original draft as task and no files. The runner includes Claude's draft. Compare both critiques and resolve factual disputes locally.
3. Save a synthesis including scope, design, ordered changes, verification, rollout and open decisions. Run `final --run RUN` with the synthesis and material disagreements as task. Evaluate the response and save the revised plan as plan.md in RUN unless the user requested another location.

Return the plan and location with remaining trade-offs and limits. Stop on missing decisions or failed stages and report what is incomplete. Never start implementation as part of planning.
