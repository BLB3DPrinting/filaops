# Report: one way of working across sessions

Permission mode: default (desktop session, Claude Code). Kickoff:
`docs/kickoffs/2026-11-29-agent-policy-status-board.md`.

## What changed

`AGENT_POLICY.md` gains one section, "Working Across Sessions", placed after
"Non-Negotiable Workflow". It sets five steps for every session (start,
before code, finish, report, end) and six rules for the board. Nothing else in
the file changed.

The FilaOps Status Board itself was created on 2026-11-28 as a private page
with a database. Its address is not in this repository, which is public; it
is in the Core project's agent memory.

## Not in this change

- The ecosystem repository has its own agent instructions. It needs the same
  section; a session there has to add it.
- "Non-Negotiable Workflow" step 8 still speaks of an agent merging when the
  task includes merge authority. The owner's standing rule is that the human
  merges. That line was left as it is and is for the owner to settle.
- "Aeonyx Session Protocol" was left as it is. The owner said on 2026-11-28
  that Aeonyx "doesnt seem to be functioning"; whether the board replaces part
  of that protocol is his call.

## Not verified

- No session other than the one that built the board has yet read or written
  it, so the steps are untested by a second session.
- `/ship` was not run. Under this repository's permission rules a session
  cannot reply on review threads, so that part of its loop may be refused.

## Status checks

No checks had run when this was written: the branch had not been pushed.
