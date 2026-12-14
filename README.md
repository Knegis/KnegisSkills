# Knegis Skills

A collection of skills developed by Axel and Theo.

## Skills

### Consulting tools

Consulting skills live in [`skills/consultingtools/`](skills/consultingtools/).

- **[House PPTX](skills/consultingtools/house-pptx/)** — Create editable, consulting-grade PowerPoint presentations with configurable branding, an HTML-first design workflow, and quality checks. See the [setup guide](skills/consultingtools/house-pptx/GUIDE.md) to get started.
- **[Deck Studio](skills/consultingtools/deck-studio/)** — Build dense, native, editable PowerPoint slides on your own template or a plain built-in one, via an HTML-first pipeline with a browser workroom for reviewing mockups before any .pptx exists. See the [setup guide](skills/consultingtools/deck-studio/GUIDE.md) to get started.

### Engineering tools

#### Delegate from Codex to Claude Code

These four explicit Codex skills share one Python runner. Install them together as sibling directories under `~/.agents/skills/` or a project's `.agents/skills/`. From this checkout on Windows, the following installs a fresh user copy and stops if a destination already exists.

```powershell
$dest = Join-Path $HOME '.agents/skills'
$skills = Get-ChildItem -Directory skills/claude-*
foreach ($skill in $skills) {
    if (Test-Path -LiteralPath (Join-Path $dest $skill.Name)) { throw "Already installed: $($skill.Name)" }
}
New-Item -ItemType Directory -Force -Path $dest | Out-Null
foreach ($skill in $skills) { Copy-Item -Recurse -LiteralPath $skill.FullName -Destination $dest }
```

| Skill | Example |
|---|---|
| [Claude Agent](skills/claude-agent/SKILL.md) | `$claude-agent Ask Claude why the export test is flaky.` |
| [Claude Review](skills/claude-review/SKILL.md) | `$claude-review Check my changes against the original request.` |
| [Claude Planner](skills/claude-planner/SKILL.md) | `$claude-planner Develop and critique a migration plan with Claude.` |
| [Claude Orchestrator](skills/claude-orchestrator/SKILL.md) | `$claude-orchestrator Split this feature between two Sonnet workers.` |

Requires Python 3.11+, Git and a native Claude Code installation with subscription login. Calls send selected context to Anthropic and use your Claude account. Implementation workers can read the entire tracked checkout. Read the [runner guide](skills/claude-agent/references/runner.md) for permissions, usage, worker lifecycle and retained local artifacts.

Run offline tests with `python -B -m unittest discover -s skills/claude-agent/scripts`. The optional `python -B skills/claude-agent/scripts/smoke_live.py --live` uses real Claude usage with synthetic data.

Claude Agent can browse a read-only copy of tracked and non-ignored untracked files by default. Codex decides when to stop following up. Specify a file list to narrow access. Planning and review still use selected files.

Simple assignments use Sonnet. Standard implementation, planning drafts and critiques default to Opus. Complex assignments, code reviews and final plan reviews default to Fable. See [model selection](skills/claude-agent/references/runner.md#choosing-a-model) for per-worker overrides.

#### Delegate from Claude Code to Codex

- **[Codex Planner](skills/codex-planner/SKILL.md)** — A Claude Code skill that develops an implementation plan with local Codex CLI through independent drafts and mutual critique, then saves the reviewed plan without starting implementation. See the [harness guide](skills/codex-planner/references/harness.md).

- **[Codex Orchestrator](skills/codex-orchestrator/SKILL.md)** — A Claude Code skill for planning engineering tasks and delegating implementation to local Codex CLI workers in isolated Git worktrees, with diff review and verification before integration. Includes a Windows PowerShell harness; see the [setup guide](skills/codex-orchestrator/references/setup.md).

- **[Codex Review](skills/codex-review/SKILL.md)** - A Claude Code skill that supplies the original assignment and implementation context to a read-only local Codex reviewer, freezes the selected changes, and records Claude's evidence-backed assessment without applying fixes. See the [harness guide](skills/codex-review/references/harness.md).
