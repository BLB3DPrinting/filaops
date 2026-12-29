# Report: zero-value journal entries

**Permission mode:** auto (claude.ai cloud session). Branch `claude/zero-value-journal`, from `origin/main` @ `9e1b1d4`.
**Kickoff:** `docs/kickoffs/2026-12-29-zero-value-journals.md`.
Aeonyx session, recall and file-claim steps were not run: the tool isn't available in this session.

## What changed

- `TransactionService._create_journal_entry` leaves out lines that round to zero cents, and returns `None` when no debit or no credit is left. Callers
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
| Unbalanced entries are still refused | `test_entries_that_do_not_balance_are_still_refused` |

## Not changed

An entry whose lines round differently can still be out by one cent. That tolerance was there before.
The check comparison covers CHECK constraints, not indexes, defaults or column types.

## Pending for the board

The board's address isn't available in this session.

1. Row, inventory and accounting front: pull request open for zero-value journal entries, state `waiting-owner`, waits on review and merge.

## Local run

`python -m pytest -q`, Python 3.12, Postgres 16: 8190 passed, 7 skipped. `main` on the same machine: 8182 passed, 7 skipped.

Status checks on the final commit are in a comment on the pull request.
