# Receipt integrity • 17 December 2026

Permission mode — Workspace write. The owner authorized commit, push, pull request and review only. No merge, deployment or production writes. The original session `spooly-20261217-integrity` claimed six files. The review session `codex-receipt-integrity-20261217-1737` claimed those six plus the status synchronization service, its tests and the bulk production completion service.

Git and GitHub CLI authentication both verified as `blb3d-automation`. The isolated checkout retains its disabled origin push URL. The review session rebased `codex/spooly-receipt-integrity` from `84773eb7` onto upstream `main` at `f487ef7c`. All six file hashes matched before and after the update.

## Changes

- Fulfillment saves good and scrap counts before QC. QC uses recorded counts, respects zero good, and keeps short sales orders out of the shipping queue. Row locks serialize competing requests.
- The existing empty print request still defaults to the order quantity. A scrap report must specify its good count. Negative and all-zero reports are invalid. A printed order without usable counts returns 409 for review. No historical data was inferred or rewritten.
- Inventory failures now stop completion before sales synchronization. The transaction owner must roll back. No new commit or rollback boundary was added to the shared service.
- The unpatched integration baseline showed 11 passes, two failures and one expected skip. The latest rerun staged all four changed Core modules in the disposable lab.

## Pull request and review

[PR #1134](https://github.com/BLB3DPrinting/filaops/pull/1134) opened as a draft. The owner marked it ready. [CodeRabbit found one major issue](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4967466084) on `dda216d8`. A full production order could release a sale while a sibling was short. Six new cases reproduced premature release through QC and the shared completion service.

Both paths now lock the parent sales order and check each linked production order. A surplus on one cannot cancel a shortage on another. The explicit sales close-short workflow still adjusts quantities and records acceptance. The new regression verifies the adjustment from 48 to 46 units and one audit record.

[The first reply](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4967591583) explained the sibling checks in `23da281e` and the six regressions. The session resolved that thread.

[The second review](https://github.com/BLB3DPrinting/filaops/pull/1134#pullrequestreview-6398393308) raised three issues. PostgreSQL traces showed QC, individual operations and bulk completion took advisory locks ahead of the sales order lock. All three now lock the sale before receipt posting, matching shipping. A locking refresh reads the latest sales order state. QC and completion only release pending, confirmed or in-production sales orders.

The owner requested that the dependency blocker stay separate. [The audit](https://app.circleci.com/workflow/b8aa7030-6c8f-4a37-a17c-2444d6a94a50/job/104082e6-c3d5-4c89-ac50-293d94c19deb) passed for Python but blocked on Vite 8.3.5. The frontend lockfile matches `main` byte for byte. [Dependency PR #1132](https://github.com/BLB3DPrinting/filaops/pull/1132) includes Vite 8.4.1 and passed its audit. Recheck against updated `main` once the dependency fix lands.

## Pending for the board

The first session could not reach the board. The review session read the private board and its open notes on retry. Its session row editor requires ArtifactData, unavailable here. Use this report's path and item number as the reference for unposted items.

1. Receipt integrity front, waiting-session. PR #1134 on `codex/spooly-receipt-integrity` corrects QC quantities, rollback on failed receipts and premature release of sales orders. Wait for the dependency fix tracked separately in #1132. Then verify the updated branch and return the merge decision to the owner.
2. Operations note. Existing printed records with no trustworthy output counts need reconciliation before QC. Determine the actual quantities from independent evidence. No automated backfill is included.
3. Posted on 2026-12-17 by `codex-receipt-integrity-20261217-1737` as fault F-131, fix in review. QC received the ordered quantity for a short run. The controlled rerun received the 22 good units out of 24 ordered. Keep the regression active for release verification.
4. Posted on 2026-12-17 by `codex-receipt-integrity-20261217-1737` as fault F-132, fix in review. Completion continued after an inventory posting failure. The controlled rerun rolled back both simulated failures and posted once on retry. Keep the regression active for release verification.
5. Unit rebuild note. PR #1134 compares good and ordered counts in each production order's existing unit. When integrating unit changes, keep those counts comparable and rerun the QC and sales close-short tests. A surplus on one order must not cover a shortage on another.
6. CI and releases note. PR #1134 inherits the frontend lockfile from main. The dependency audit blocks on Vite. Track the update in #1132 and recheck #1134 after the dependency fix lands.

## Local checks

- Core isolated receipt unit tests — 8 passed with 119 warnings. No database connection required.
- Compose isolation and staged collection — passed, 20 tests collected.
- Git whitespace check — passed.
- Patched PostgreSQL suite - 19 passed, 1 expected skip, 122 warnings in 6.18 seconds. QC received 22 of 24. Both simulated posting failures rolled back. Retry and concurrent submissions each produced one receipt.
- Database restore - passed. One synthetic order, one receipt and one journal matched. Data hash 210c5cd221e5f6987f1628985c56a6fc00d4a20d56ab75de7592c0198c6c16ce. Uploads and instance configuration were outside this run.
- Review rerun of the same disposable suite — 19 passed, one expected compatibility skip. The fresh restore matched one order, one receipt and one journal, with matching source and restore data hashes.
- Core fulfillment endpoints, operation services, scheduling, receipt and journal tests on Windows with disposable PostgreSQL 16 — 382 passed, including the eight isolated cases above. Expanding to sales, production, status synchronization and close-short gave 880 passes, including the six new regressions.
- Seven second-review regressions failed before the fix and passed after it. Three verified SQL lock order, three checked that QC preserved cancelled, held and shipped statuses, and one checked a cached order against a newer cancellation. The expanded Windows suite including inventory and transaction services passed 1,061 tests in 35.60 seconds.
- Ruff, backend compilation and version parity — passed.
- Repository guardrail, workflow, audit and version tests — 32 passed. The 14 blocked-string gate tests passed in Ubuntu after the Windows runner sent a Windows path to Linux Bash.

## Status checks

Results for `23da281e` before the second review fixes. GitHub recorded an unknown error for the Python analysis even though both CircleCI analysis jobs and the upload passed. CodeQL had zero annotations.

| Check | Result |
| --- | --- |
| CodeQL | Neutral, Python analysis missing |
| CodeRabbit | Passed, three inline findings |
| ci/circleci: codeql-javascript-typescript | Passed |
| ci/circleci: codeql-python | Passed |
| ci/circleci: codeql-upload | Passed |
| ci/circleci: core-backend-static | Passed |
| ci/circleci: core-backend-tests | Passed |
| ci/circleci: core-blocked-strings | Passed |
| ci/circleci: core-dependency-audit | Failed, Vite |
| ci/circleci: core-diff | Passed |
| ci/circleci: core-frontend-build | Passed |
| ci/circleci: core-frontend-unit | Passed |
| ci/circleci: core-guardrails | Passed |
| ci/circleci: core-pro-guard | Passed |
| ci/circleci: core-version-parity | Passed |
| auto-merge | Skipped, Dependabot only |
