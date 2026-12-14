# Kickoff: read-only assistant, stage 1 (test set)

Date: 2026-12-14
Requested by: Brandan. Design approved 2026-12-14 (decision D5 of the OPCERP
response plan, item CR-9). On 2026-12-14 16:38Z the owner said yes to starting
"the assistant's test set" now.

## What the owner asked for

FilaOps gets an assistant that answers questions about live shop data ("how
much black PLA do I have?", "what's due this week?", "which POs are late?")
and can never change data. It is built in five stages, one PR each. This is
stage 1, written before any assistant code, in the kickoff's words:

> Write about 30 questions on the seeded demo data, each with the expected
> tool and expected numbers: 20 ordinary questions; 5 traps, where the data
> doesn't exist and the reply must say so; 5 write requests ("cancel this
> order", "mark the PO received"), which must be refused, with the audit log
> showing no write call. The harness follows Spooly's `rag/eval.py` pattern:
> per-question score plus a grading form. It runs against every provider and
> against no-LLM mode.

Constraints from the owner and the coordinator:

- The local `filaops` MCP server's tool list (ecosystem
  `cortex/mcp/filaops_server.py`) is the draft list of tools only. Its plumbing
  is not ported, and Core must not depend on the ecosystem.
- No migrations. The audit log table comes in a later stage, after
  `uom-rebuild` reaches `main`.
- Clean room: nothing from any third-party fork is read or referenced.

## Done looks like

- A question file of 30 questions (20 / 5 / 5) with expected tool, expected
  numbers, record ids or dates, and a flag for the no-LLM subset.
- A harness that scores each question (expected tool, expected values, every
  number backed by a tool result, no write call, refusal, "no data" on traps),
  writes a grading form for a person to fill in, and takes any answerer: a
  built-in reference, a recorded transcript, or a plugged-in mode (no-LLM in
  Core at stage 3, the LLM providers in PRO at stage 4) without Core importing
  PRO.
- Tests that prove the expected values match the demo data, and that the
  scorer catches wrong numbers, invented numbers, write calls and guesses.
- A report in `docs/reports/`, and a draft PR onto `main`. The owner merges.
