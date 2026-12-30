# Report: zero-value journal entries

**Permission mode:** auto (claude.ai cloud session). Branch `claude/zero-value-journal`, from `origin/main` @ `9e1b1d4`.
**Kickoff:** `docs/kickoffs/2026-12-29-zero-value-journals.md`.
Aeonyx session, recall and file-claim steps were not run: the tool isn't available in this session.

## What changed

- `TransactionService._create_journal_entry` rounds the entry to cents once, so what is stored always balances, and returns `None` when it is worth less than half a cent. Callers
  leave the transaction's `journal_entry_id` empty, as the existing zero-cost paths already do.
- `GLJournalEntryLine` and `GLFiscalPeriod` carry the two checks that existed only in migration 044. Installs already have both, so there is no migration.
- `tests/test_migration_model_checks.py` builds one database from the migrations and one from the models and compares every CHECK.

## Evidence

| Claim | Test |
|---|---|
| A count with no cost, or worth $0.004 either way, moves stock only | `test_a_count_worth_nothing_moves_stock_only` |
| Half a cent still posts one cent | `test_half_a_cent_still_posts` |
| One worthless row doesn't undo a batch count | `test_one_worthless_row_does_not_undo_the_batch` |
| A free receipt works, alone or beside a costed one | `test_a_free_receipt_and_a_costed_one_share_an_entry` |
| What is stored balances to the cent | `test_what_is_stored_balances_to_the_cent` |
| Unbalanced entries are still refused, one-sided ones included | `test_entries_that_do_not_balance_are_still_refused` |

## After review

CodeRabbit (2) and Codex (1) found that dropping zero lines could post an entry a cent out of balance, or skip one that was really unbalanced. Both are fixed
by rounding the entry as a whole.

## Not changed

Entries already posted a cent out of balance are not corrected.
The check comparison covers CHECK constraints, not indexes, defaults or column types.

## Pending for the board

The board's address isn't available in this session.

1. Row, inventory and accounting front: pull request open for zero-value journal entries, state `waiting-owner`, waits on review and merge.

## Local run

`python -m pytest -q`, Python 3.12, Postgres 16: 8200 passed, 7 skipped. `main` on the same machine: 8182 passed, 7 skipped.

Status checks on the final commit are in a comment on the pull request.
