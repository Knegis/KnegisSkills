---
name: claude-agent
description: Get a read-only second opinion from Claude Code across a Git repository. Codex verifies evidence and decides when to finish the investigation.
---

# Claude agent

Use [the runner guide](references/runner.md). Default to `chat` for investigations. Use `ask` for a single independent answer. Omit the files field so Claude can follow references across the repository. Check sharing scope first. For narrower authorization, supply exact paths. Keep the project read-only.

Give Claude the original question, constraints and relevant instructions. Request file and line evidence. For an independent opinion withhold your hypothesis until the first response.

After each answer, check the evidence against the code. Codex decides whether another exchange can resolve a meaningful gap. For example, challenge a conflicting explanation with a counterexample or ask Claude to trace a missing caller. Use `chat --run RUN` with the new task and relevant earlier facts. Reuse the initial model and snapshot. If the code changed materially, start a fresh investigation and identify the change.

Stop as soon as the answer is sufficiently supported, further exchanges repeat prior arguments, or progress needs unavailable evidence or a user decision. Respect user limits on cost, time and turns. Do not continue merely to reach agreement. Report the conclusion, evidence, remaining disagreements and what could not be verified.
