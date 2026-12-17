# Receipt integrity • 17 December 2026

Permission mode — Workspace write. The owner authorized commit, push, pull request and review only. No merge, deployment or production writes. The original session `spooly-20261217-integrity` and the review session `codex-receipt-integrity-20261217-1737` each claimed the six affected files.

Git and GitHub CLI authentication both verified as `blb3d-automation`. The isolated checkout retains its disabled origin push URL. The review session rebased `codex/spooly-receipt-integrity` from `84773eb7` onto upstream `main` at `f487ef7c`. All six file hashes matched before and after the update.

## Changes

- Fulfillment saves good and scrap counts before QC. QC uses recorded counts, respects zero good, and keeps short sales orders out of the shipping queue. Row locks serialize competing requests.
- The existing empty print request still defaults to the order quantity. A scrap report must specify its good count. Negative and all-zero reports are invalid. A printed order without usable counts returns 409 for review. No historical data was inferred or rewritten.
- Inventory failures now stop completion before sales synchronization. The transaction owner must roll back. No new commit or rollback boundary was added to the shared service.
- The isolated integration run uses the two edited modules and the original Phase 2 suite. The unpatched baseline showed 11 passes, two failures and one expected skip.

## Pending for the board

The private board and fault register were unavailable to both sessions. The following items still need posting. Use this report's path and item number as the reference.

1. Receipt integrity front, active. Both corrections passed the disposable tests on branch `codex/spooly-receipt-integrity`. The owner authorized the review workflow. Next, check CI and automated reviews. The owner retains the merge decision.
2. Operations note. Existing printed records with no trustworthy output counts need reconciliation before QC. Determine the actual quantities from independent evidence. No automated backfill is included.
3. Fault register, fulfillment. QC received the ordered quantity for a short run. The controlled rerun received the 22 good units out of 24 ordered. Keep the regression active for release verification.
4. Fault register, operations. Completion continued after an inventory posting failure. The controlled rerun rolled back both simulated failures and posted once on retry. Keep the regression active for release verification.

## Local checks

- Core isolated receipt unit tests — 8 passed with 119 warnings. No database connection required.
- Compose isolation and staged collection — passed, 20 tests collected.
- Git whitespace check — passed.
- Patched PostgreSQL suite - 19 passed, 1 expected skip, 122 warnings in 6.18 seconds. QC received 22 of 24. Both simulated posting failures rolled back. Retry and concurrent submissions each produced one receipt.
- Database restore - passed. One synthetic order, one receipt and one journal matched. Data hash 210c5cd221e5f6987f1628985c56a6fc00d4a20d56ab75de7592c0198c6c16ce. Uploads and instance configuration were outside this run.
- Review rerun of the same disposable suite — 19 passed, one expected compatibility skip. The fresh restore matched one order, one receipt and one journal, with matching source and restore data hashes.
- Core fulfillment endpoints, operation services, scheduling, receipt and journal tests on Windows with disposable PostgreSQL 16 — 382 passed, including the eight isolated cases above.
- Ruff on the four changed Python files, backend compilation and version parity — passed.
- Repository guardrail, workflow, audit and version tests — 32 passed. The 14 blocked-string gate tests passed in Ubuntu after the Windows runner sent a Windows path to Linux Bash.

## Status checks

Pull request checks and automated reviews are pending.
