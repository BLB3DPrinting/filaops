# Codex Instructions

Read and follow `AGENT_POLICY.md`. It is the shared source of truth for this
repository.

Codex-specific commit attribution:

```text
Co-authored-by: Codex <codex@openai.com>
Agent-Session: [session-id]
```
## Audit & Token Governance Rules
- **NO SUBAGENT SWARMS:** Do not spawn parallel subagents or background workers unless explicitly instructed in the prompt. Execute all file reads, tests, and static checks sequentially in the primary thread.
- **NO SPECULATIVE FULL-REPO DUMPS:** Never `cat` or read entire directories blindly. Use `rg` (ripgrep) and targeted file reads (`sed -n` or line ranges) to inspect specific routes, services, and components.
- **CHECKPOINT AFTER EVERY SLICE:** Update `codebase-analysis-progress.md` at the end of each module audit with: `[Status]`, `[Verified Bugs]`, `[UI/Backend Contract Mismatches]`, and `[Recommended Fix]`.
- **READ-ONLY BY DEFAULT:** Do not modify application source files or open PRs during an audit pass unless explicitly told to enter `FIX MODE`.
